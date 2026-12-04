"""
============================================================
PRINTER ASSISTANT - INTEGRAÇÃO TRELLO (API + JSON)
============================================================
Importa cartões do quadro Trello (via API oficial somente leitura
ou via arquivo/texto JSON exportado do Trello) e extrai
automaticamente os dados para a Etiqueta de Destino:
  - Operação / Motivo (SUBSTITUIÇÃO, ADIÇÃO, RETORNO, etc.)
  - Cliente (ex.: SICREDI VANGUARDA)
  - Destino / Agência / Cidade (ex.: UA 77 - UBATUBA)
  - Chamado (ex.: 140461)
  - Equipamento (ex.: MX611)
  - Campos personalizados adicionais (Endereço, OBS, CNPJ...)
============================================================
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


TRELLO_API_BASE = "https://api.trello.com/1"


class TrelloError(Exception):
    """Erro controlado na comunicação ou leitura de dados do Trello."""
    pass


# ============================================================
# UTILITÁRIOS DE NORMALIZAÇÃO
# ============================================================

def _sem_acentos(texto: str) -> str:
    if not texto:
        return ""
    nfkd = unicodedata.normalize("NFKD", str(texto))
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _normalizar_chave(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _sem_acentos(texto).lower()).strip()


def extrair_board_id(valor: str) -> str:
    """
    Aceita tanto o shortLink puro ('CXoYkSd2') quanto uma URL completa
    ('https://trello.com/b/CXoYkSd2/novo-equipamentos-a-fazer').
    """
    bruto = str(valor or "").strip()
    if not bruto:
        return ""
    m = re.search(r"trello\.com/b/([A-Za-z0-9]+)", bruto, flags=re.IGNORECASE)
    if m:
        return m.group(1)
    # Remove barras ou sufixos .json caso o usuário cole parcialmente
    bruto = bruto.split("?")[0].split("#")[0].rstrip("/")
    if bruto.lower().endswith(".json"):
        bruto = bruto[:-5]
    if "/" in bruto:
        bruto = bruto.rsplit("/", 1)[-1]
    return bruto.strip()


# ============================================================
# EXTRAÇÃO DE CAMPOS PERSONALIZADOS DO TRELLO
# ============================================================

def _montar_mapa_custom_fields(custom_fields: Any) -> Dict[str, Dict[str, Any]]:
    """
    Converte a lista 'customFields' do quadro Trello em um dicionário:
      id_campo -> { "name": str, "type": str, "options": { id_opt: texto } }
    """
    mapa: Dict[str, Dict[str, Any]] = {}
    if not isinstance(custom_fields, list):
        return mapa

    for cf in custom_fields:
        if not isinstance(cf, dict):
            continue
        cf_id = str(cf.get("id") or "").strip()
        if not cf_id:
            continue
        opcoes: Dict[str, str] = {}
        for opt in cf.get("options") or []:
            if not isinstance(opt, dict):
                continue
            opt_id = str(opt.get("id") or "").strip()
            val = opt.get("value")
            if isinstance(val, dict):
                txt = str(val.get("text") or "").strip()
            else:
                txt = str(val or "").strip()
            if opt_id and txt:
                opcoes[opt_id] = txt

        mapa[cf_id] = {
            "name": str(cf.get("name") or "").strip(),
            "type": str(cf.get("type") or "").strip().lower(),
            "options": opcoes,
        }
    return mapa


def _extrair_custom_fields_cartao(
    card: Dict[str, Any],
    cf_defs: Dict[str, Dict[str, Any]],
) -> Dict[str, str]:
    """
    Lê 'customFieldItems' de um cartão Trello e devolve {nome_campo: valor_str}.
    """
    resultado: Dict[str, str] = {}
    itens = card.get("customFieldItems") or []
    if not isinstance(itens, list):
        return resultado

    for item in itens:
        if not isinstance(item, dict):
            continue
        cf_id = str(item.get("idCustomField") or "").strip()
        definicao = cf_defs.get(cf_id, {})
        nome = definicao.get("name") or item.get("name") or cf_id
        if not nome:
            continue

        valor_str = ""
        id_value = item.get("idValue")
        if id_value:
            valor_str = definicao.get("options", {}).get(str(id_value), "")

        if not valor_str:
            val = item.get("value")
            if isinstance(val, dict):
                for chave_v in ("text", "number", "date", "checked"):
                    if chave_v in val and val[chave_v] is not None:
                        valor_str = str(val[chave_v]).strip()
                        break
            elif val is not None:
                valor_str = str(val).strip()

        if valor_str:
            resultado[nome.strip()] = valor_str

    return resultado


def _buscar_campo(campos: Dict[str, str], *aliases: str) -> str:
    """Busca um valor em campos personalizados comparando sem acentos/caixa."""
    alvos = [_normalizar_chave(a) for a in aliases]
    for k, v in campos.items():
        kn = _normalizar_chave(k)
        for alvo in alvos:
            if kn == alvo or kn.startswith(alvo + " ") or alvo in kn:
                if str(v).strip():
                    return str(v).strip()
    return ""


# ============================================================
# PARSER INTELIGENTE DE TÍTULO + CAMPOS -> ETIQUETA DE DESTINO
# ============================================================

_MODELO_REGEX = re.compile(
    r"\b("
    r"(?:M[SX]|C[SX]|X|B|MB|XM|XC)\s?\d{3,4}[A-Za-z]{0,4}|"
    r"GX\s?\d{4}[A-Za-z]{0,3}|"
    r"iR(?:A|C|ADV)?[\s-]?\d{3,4}[A-Za-z0-9]*|"
    r"L\d{4}[A-Za-z]{0,3}|"
    r"MFC[\s-]?[A-Za-z0-9]+|DCP[\s-]?[A-Za-z0-9]+|HL[\s-]?[A-Za-z0-9]+"
    r")\b",
    flags=re.IGNORECASE,
)

_OPERACOES_PADRAO: List[Tuple[str, str]] = [
    (r"\bsubstitu\w*\b|\btroca\b", "SUBSTITUIÇÃO"),
    (r"\badi[cç][aã]o\b|\badicionar\b|\bimplanta\w*\b", "ADIÇÃO"),
    (r"\bretorno\b|\bdevolu\w*\b|\brecolh\w*\b", "RETORNO"),
    (r"\bloca[cç][aã]o\b", "LOCAÇÃO"),
    (r"\bbackup\b|\bemprest\w*\b", "BACKUP"),
    (r"\bmanuten\w*\b|\breparo\b|\brevis\w*\b", "MANUTENÇÃO"),
    (r"\bnovo\b|\bnova\b|\binstala\w*\b", "INSTALAÇÃO"),
]


def _detectar_operacao(titulo: str) -> str:
    t_norm = _sem_acentos(titulo).lower()
    for padrao, rotulo in _OPERACOES_PADRAO:
        if re.search(padrao, t_norm, flags=re.IGNORECASE):
            return rotulo
    return "EXPEDIÇÃO"


def _limpar_numero_chamado(valor: str) -> str:
    digitos = re.sub(r"\D+", "", str(valor or ""))
    return digitos


def _extrair_chamado(titulo: str, campos: Dict[str, str]) -> str:
    # 1. Campo personalizado 'Chamado' (evita valor placeholder "1" se o título tiver chamado real)
    campo_ch = _buscar_campo(campos, "chamado", "os", "ticket", "protocolo")
    dig_campo = _limpar_numero_chamado(campo_ch)

    # 2. Título: "CH 140461", "Ch. 140235", "Ch140185", "ch 140374"
    m_ch = re.search(
        r"\b(?:ch(?:amado)?\.?\s*[:#-]?\s*)(\d[\d\.]{3,8})\b",
        titulo,
        flags=re.IGNORECASE,
    )
    dig_titulo = _limpar_numero_chamado(m_ch.group(1)) if m_ch else ""

    if not dig_titulo:
        # Número isolado de 5 a 7 dígitos (ex: "GX7010 Futuro - 140241")
        m_num = re.search(r"(?<![A-Za-z0-9])(\d{5,7})(?![A-Za-z0-9])", titulo)
        if m_num:
            dig_titulo = m_num.group(1)

    if len(dig_campo) >= 4:
        return dig_campo
    if len(dig_titulo) >= 4:
        return dig_titulo
    return dig_campo or dig_titulo


def _extrair_equipamento(titulo: str, campos: Dict[str, str]) -> str:
    campo_eq = _buscar_campo(campos, "equipamento", "modelo", "maquina")
    if campo_eq:
        return campo_eq.upper().strip()

    # Se o título diz "POR UMA MX611" / "POR MX611", prioriza o modelo de destino
    m_por = re.search(r"\bpor\s+(?:uma\s+|um\s+)?([A-Za-z]{1,4}\s?\d{3,4}[A-Za-z]{0,3})\b", titulo, flags=re.IGNORECASE)
    if m_por:
        return re.sub(r"\s+", "", m_por.group(1)).upper()

    encontrados = _MODELO_REGEX.findall(titulo)
    if encontrados:
        return re.sub(r"\s+", "", encontrados[-1]).upper()
    return ""


def _limpar_segmento(seg: str) -> str:
    s = seg.strip(" -–—:/|,;.")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _extrair_cliente_e_destino(
    titulo: str,
    campos: Dict[str, str],
    chamado: str,
    equipamento: str,
) -> Tuple[str, str]:
    """
    Separa Cliente (Linha 2) e Destino/Agência/Cidade (Linha 3) a partir
    do título do cartão + campos personalizados ('Cliente', 'Endereço').

    Exemplos reais testados:
      - 'CH 140461 -SICREDI VANGUARDA - UA 77 - UBATUBA- SUBSTITUIÇÃO DE UMA X656 POR UMA MX611'
        -> ('SICREDI VANGUARDA', 'UA 77 - UBATUBA')
      - 'Substituição ch 140374 - Sicredi Encantado - Cidade Alta MX611'
        -> ('SICREDI ENCANTADO', 'CIDADE ALTA')
      - 'Ch. 140235 PROMIL - BOA VIAGEM/CE substituição MX511'
        -> ('PROMIL', 'BOA VIAGEM/CE')
      - 'Substituição Inbetta, Neo - Ch140185'
        -> ('INBETTA', 'NEO')
      - 'Adição - Futuro SP - Verbin (GX 7010)'
        -> ('FUTURO SP', 'VERBIN')
      - 'GX7010 Futuro - 140241'
        -> ('FUTURO', '')
    """
    cliente_cf = _buscar_campo(campos, "cliente", "razao social", "empresa")
    endereco_cf = _buscar_campo(campos, "endereco", "destino", "cidade", "agencia", "unidade")

    texto = str(titulo or "").strip()

    # Remove frases de operação longas ("SUBSTITUIÇÃO DE UMA X656 POR UMA MX611", "Revisar equipamento", etc.)
    texto = re.sub(
        r"\bsubstitui[cç][aã]o\s+de\s+.*$",
        "",
        texto,
        flags=re.IGNORECASE,
    )
    texto = re.sub(
        r"\bretorno\s+de\s+m[aá]quina\s+de\s+",
        "",
        texto,
        flags=re.IGNORECASE,
    )
    texto = re.sub(
        r"/\s*revisar\s+equipamento\.?",
        "",
        texto,
        flags=re.IGNORECASE,
    )

    # Remove referências de chamado (ex: CH 140461, Ch. 140235, Ch140185, 140241)
    texto = re.sub(
        r"\b(?:ch(?:amado)?\.?\s*[:#-]?\s*)\d[\d\.]{2,8}\b",
        "",
        texto,
        flags=re.IGNORECASE,
    )
    if chamado and len(chamado) >= 4:
        texto = re.sub(rf"\b{re.escape(chamado)}\b", "", texto)

    # Remove palavras de operação isoladas
    texto = re.sub(
        r"\b(?:substitui[cç][aã]o|substituicao|adi[cç][aã]o|adicao|retorno|loca[cç][aã]o|locacao|troca|backup)\b",
        "",
        texto,
        flags=re.IGNORECASE,
    )

    # Remove parênteses contendo apenas modelos de equipamento, ex: "(GX 7010)"
    texto = re.sub(
        r"\(\s*" + _MODELO_REGEX.pattern + r"\s*\)",
        "",
        texto,
        flags=re.IGNORECASE,
    )
    # Remove códigos de modelo soltos
    texto = _MODELO_REGEX.sub("", texto)
    if equipamento:
        texto = re.sub(rf"\b{re.escape(equipamento)}\b", "", texto, flags=re.IGNORECASE)

    # Quebra por hífen (com ou sem espaço antes/depois, preservando palavras compostas com cuidado)
    # Normaliza separadores " -", "- ", " – ", " — "
    partes_brutas = re.split(r"(?:\s+[-–—]\s*|\s*[-–—]\s+)", texto)
    partes = [_limpar_segmento(p) for p in partes_brutas]
    partes = [p for p in partes if p and len(p) >= 2]

    cliente = ""
    destino = ""

    if len(partes) >= 2:
        cliente = partes[0]
        destino = " - ".join(partes[1:])
    elif len(partes) == 1:
        unico = partes[0]
        if "," in unico:
            sub = [_limpar_segmento(x) for x in unico.split(",") if _limpar_segmento(x)]
            if len(sub) >= 2:
                cliente = sub[0]
                destino = " - ".join(sub[1:])
            else:
                cliente = unico
        else:
            cliente = unico

    # Se não conseguiu extrair cliente do título, usa o campo personalizado
    if not cliente and cliente_cf:
        cliente = cliente_cf

    # Caso especial: título teve "MÁQUINA DE CRACHÁ" como primeiro segmento e Cliente real é "PUC"
    if cliente_cf and cliente:
        cf_norm = _normalizar_chave(cliente_cf)
        dest_norm = _normalizar_chave(destino)
        cli_norm = _normalizar_chave(cliente)
        if cf_norm and cf_norm == dest_norm and cf_norm != cli_norm:
            cliente, destino = destino, cliente

    # Se destino ficou vazio mas o campo Endereço/Destino foi preenchido, sugere-o
    if not destino and endereco_cf:
        destino = endereco_cf
    elif not destino and cliente_cf:
        # Se o campo personalizado 'Cliente' tem mais detalhe que o cliente extraído (ex: "Sicredi ubatuba")
        cf_norm = _normalizar_chave(cliente_cf)
        cli_norm = _normalizar_chave(cliente)
        if cf_norm and cf_norm != cli_norm and cli_norm in cf_norm:
            resto = cf_norm.replace(cli_norm, "").strip()
            if resto:
                destino = resto

    return cliente.upper().strip(), destino.upper().strip()


def normalizar_cartao(
    card: Dict[str, Any],
    listas_map: Dict[str, str],
    cf_defs: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Transforma um cartão bruto do Trello em um dicionário pronto para
    listagem na interface e preenchimento da Etiqueta de Destino.
    """
    titulo = str(card.get("name") or "").strip()
    id_lista = str(card.get("idList") or "").strip()
    nome_lista = listas_map.get(id_lista, "")

    campos = _extrair_custom_fields_cartao(card, cf_defs)
    operacao = _detectar_operacao(titulo)
    chamado = _extrair_chamado(titulo, campos)
    equipamento = _extrair_equipamento(titulo, campos)
    cliente, destino = _extrair_cliente_e_destino(titulo, campos, chamado, equipamento)

    etiquetas = []
    for lbl in card.get("labels") or []:
        if isinstance(lbl, dict) and lbl.get("name"):
            etiquetas.append(str(lbl["name"]).strip())

    return {
        "id": str(card.get("id") or ""),
        "titulo": titulo,
        "lista": nome_lista,
        "id_lista": id_lista,
        "url": str(card.get("shortUrl") or card.get("url") or ""),
        "descricao": str(card.get("desc") or "").strip(),
        "etiquetas": etiquetas,
        "campos": campos,
        # Campos já sugeridos para a Etiqueta de Destino
        "operacao": operacao,
        "cliente": cliente,
        "destino": destino,
        "chamado": chamado,
        "equipamento": equipamento,
        "endereco": _buscar_campo(campos, "endereco"),
        "obs": _buscar_campo(campos, "obs", "observacao"),
        "cnpj": _buscar_campo(campos, "cnpj"),
        "cliente_campo": _buscar_campo(campos, "cliente"),
    }


# ============================================================
# PARSE DE JSON EXPORTADO (QUADRO OU CARTÃO ÚNICO)
# ============================================================

def parsear_json_trello(dados: Any) -> Dict[str, Any]:
    """
    Interpreta um objeto JSON carregado da API do Trello ou de um arquivo
    exportado do Trello (quadro completo, cartão único ou lista de cartões).

    Retorna:
      {
        "quadro": str,
        "listas": List[str],
        "cartoes": List[Dict[str, Any]],
      }
    """
    if isinstance(dados, str):
        try:
            dados = json.loads(dados)
        except json.JSONDecodeError as erro:
            raise TrelloError(f"JSON inválido do Trello:\n{erro}") from erro

    listas_map: Dict[str, str] = {}
    ordem_listas: List[str] = []
    cf_defs: Dict[str, Dict[str, Any]] = {}
    cartoes_brutos: List[Dict[str, Any]] = []
    nome_quadro = "Importação JSON"

    if isinstance(dados, dict):
        if "cards" in dados and isinstance(dados["cards"], list):
            # Formato de Quadro Completo (API ou Exportar como JSON)
            nome_quadro = str(dados.get("name") or "Quadro Trello").strip()
            for lst in dados.get("lists") or []:
                if not isinstance(lst, dict):
                    continue
                if lst.get("closed"):
                    continue
                lid = str(lst.get("id") or "").strip()
                lname = str(lst.get("name") or "").strip()
                if lid and lname:
                    listas_map[lid] = lname
                    ordem_listas.append(lname)

            cf_defs = _montar_mapa_custom_fields(dados.get("customFields"))
            cartoes_brutos = [
                c for c in dados["cards"]
                if isinstance(c, dict) and not c.get("closed")
            ]
        elif "name" in dados:
            # Formato de Cartão Único (ex: trello.com/c/...json)
            nome_quadro = "Cartão Individual"
            if isinstance(dados.get("list"), dict):
                lid = str(dados["list"].get("id") or dados.get("idList") or "")
                lname = str(dados["list"].get("name") or "")
                if lid and lname:
                    listas_map[lid] = lname
                    ordem_listas.append(lname)
            cf_defs = _montar_mapa_custom_fields(dados.get("customFields"))
            cartoes_brutos = [dados]
        else:
            raise TrelloError(
                "Formato JSON não reconhecido. Exporte o quadro ou cartão pelo Trello em formato JSON."
            )
    elif isinstance(dados, list):
        # Lista pura de cartões (ex: retorno de /boards/{id}/cards)
        nome_quadro = "Lista de Cartões JSON"
        cartoes_brutos = [
            c for c in dados
            if isinstance(c, dict) and not c.get("closed")
        ]
    else:
        raise TrelloError("Conteúdo JSON inválido para importação do Trello.")

    # Ignora cartões cujas listas estejam arquivadas (quando temos mapa de listas)
    cartoes_normalizados: List[Dict[str, Any]] = []
    for c in cartoes_brutos:
        if listas_map and c.get("idList") and str(c.get("idList")) not in listas_map:
            continue
        cartoes_normalizados.append(normalizar_cartao(c, listas_map, cf_defs))

    return {
        "quadro": nome_quadro,
        "listas": ordem_listas,
        "cartoes": cartoes_normalizados,
    }


def carregar_arquivo_json_trello(caminho: str | Path) -> Dict[str, Any]:
    """Lê um arquivo .json exportado do Trello e devolve listas + cartões."""
    p = Path(caminho)
    if not p.exists():
        raise TrelloError(f"Arquivo não encontrado:\n{p}")
    try:
        conteudo = p.read_text(encoding="utf-8-sig")
    except Exception as erro:
        raise TrelloError(f"Não foi possível ler o arquivo JSON:\n{erro}") from erro
    return parsear_json_trello(conteudo)


# ============================================================
# CLIENTE API OFICIAL DO TRELLO (SOMENTE LEITURA)
# ============================================================

def buscar_quadro_trello_api(
    board_id_ou_url: str,
    api_key: str,
    token: str,
    timeout: float = 15.0,
) -> Dict[str, Any]:
    """
    Consulta a API oficial do Trello (somente leitura) e retorna
    o nome do quadro, listas abertas e todos os cartões abertos com
    seus Campos Personalizados preenchidos.
    """
    board_id = extrair_board_id(board_id_ou_url)
    api_key = str(api_key or "").strip()
    token = str(token or "").strip()

    if not board_id:
        raise TrelloError("Informe o ID ou URL do quadro Trello nas Configurações.")
    if not api_key or not token:
        raise TrelloError(
            "API Key e Token do Trello ainda não foram configurados.\n\n"
            "Configure em ⚙ Configurações → aba Trello, ou use o botão "
            "'Importar JSON' para carregar um arquivo exportado do Trello."
        )

    try:
        import requests
    except ImportError as erro:
        raise TrelloError("Biblioteca 'requests' não está instalada.") from erro

    auth = {"key": api_key, "token": token}

    try:
        resp_board = requests.get(
            f"{TRELLO_API_BASE}/boards/{board_id}",
            params={
                **auth,
                "fields": "name,shortUrl",
                "lists": "open",
                "list_fields": "id,name,closed",
                "cards": "open",
                "card_fields": "id,name,desc,idList,shortUrl,labels,closed,dateLastActivity",
                "card_customFieldItems": "true",
                "customFields": "true",
            },
            timeout=timeout,
        )
    except requests.RequestException as erro:
        raise TrelloError(
            f"Falha de conexão ao acessar a API do Trello.\n"
            f"Verifique a internet ou use 'Importar JSON'.\n\n{erro}"
        ) from erro

    if resp_board.status_code == 401:
        raise TrelloError(
            "Autenticação recusada pelo Trello (401).\n"
            "Verifique se a API Key e o Token estão corretos e não expiraram."
        )
    if resp_board.status_code == 404:
        raise TrelloError(
            f"Quadro '{board_id}' não encontrado ou sem permissão de acesso (404).\n"
            "Verifique o ID/URL do quadro e se a conta do Token tem acesso a ele."
        )
    if resp_board.status_code >= 400:
        raise TrelloError(
            f"Erro HTTP {resp_board.status_code} ao consultar o Trello:\n"
            f"{resp_board.text[:300]}"
        )

    try:
        dados = resp_board.json()
    except ValueError as erro:
        raise TrelloError(f"Resposta inválida da API do Trello:\n{erro}") from erro

    # Fallback defensivo: se o endpoint do quadro não trouxer customFields ou customFieldItems
    if "customFields" not in dados:
        try:
            r_cf = requests.get(
                f"{TRELLO_API_BASE}/boards/{board_id}/customFields",
                params=auth,
                timeout=timeout,
            )
            if r_cf.status_code == 200:
                dados["customFields"] = r_cf.json()
        except Exception:
            pass

    cards = dados.get("cards") or []
    if cards and not any("customFieldItems" in c for c in cards):
        try:
            r_cards = requests.get(
                f"{TRELLO_API_BASE}/boards/{board_id}/cards/open",
                params={
                    **auth,
                    "fields": "id,name,desc,idList,shortUrl,labels,closed,dateLastActivity",
                    "customFieldItems": "true",
                },
                timeout=timeout,
            )
            if r_cards.status_code == 200:
                dados["cards"] = r_cards.json()
        except Exception:
            pass

    return parsear_json_trello(dados)
