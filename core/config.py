"""
============================================================
ASSISTENTE DE IMPRESSORAS - CONFIGURAÇÕES DO SISTEMA
============================================================
Gerencia as configurações de IPs padrão e exceções para
as etiquetadoras térmicas: Produção, RMA e Ativo Patrimonial.
============================================================
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = BASE_DIR / "config.json"
TRELLO_SECRET_FILE = BASE_DIR / "trello_secret.json"
_CHAVES_SECRETAS_TRELLO = ("trello_api_key", "trello_token")

CONFIG_PADRAO = {
    # 1. Produção (Consumíveis 50x30mm - 2 colunas)
    "producao_ip_padrao": "192.168.14.111",
    "producao_ip_excecao": "192.168.14.151",
    "producao_usar_excecao": False,
    "producao_altura_mm": 30.0,
    "producao_gap_mm": 2.5,

    # 2. RMA / UST (Unidade de Imagem 100x150mm)
    "rma_ip_padrao": "192.168.14.151",
    "rma_ip_excecao": "192.168.14.111",
    "rma_usar_excecao": False,

    # 3. Ativo Patrimonial (100x150mm)
    "ativo_ip_padrao": "192.168.14.151",
    "ativo_ip_excecao": "192.168.14.111",
    "ativo_usar_excecao": False,

    # 4. Etiqueta de Destino (150x100mm paisagem na Etiqueta Grande)
    "destino_ip_padrao": "192.168.14.151",
    "destino_ip_excecao": "192.168.14.111",
    "destino_usar_excecao": False,
    "grande_gap_mm": 2.0,

    # 5. Histórico de IPs manuais
    "ips_recentes": [],

    # 6. Base de Dados Unificada de Part Numbers (Gestor CPA na rede W:)
    "caminho_base_pn": r"W:\TEC\Banco de Dados_Gestor de Part Number",

    # 7. Integração Trello (Etiqueta de Destino)
    "trello_api_key": "",
    "trello_token": "",
    "trello_board_id": "CXoYkSd2",
    "trello_lista_padrao": "Pronto Aguardando Log./Emissão de Nota",
}

def carregar_ips_recentes():
    """Retorna a lista de IPs inseridos manualmente recentemente."""
    config = carregar_config()
    recentes = config.get("ips_recentes", [])
    if isinstance(recentes, list):
        return [str(ip).strip() for ip in recentes if ip]
    return []

def salvar_ip_recente(ip):
    """Adiciona um IP ao topo do histórico de IPs recentes (sem duplicatas)."""
    if not ip or not isinstance(ip, str):
        return
    ip_limpo = ip.strip()
    if not ip_limpo:
        return
    config = carregar_config()
    recentes = config.get("ips_recentes", [])
    if not isinstance(recentes, list):
        recentes = []
    if ip_limpo in recentes:
        recentes.remove(ip_limpo)
    recentes.insert(0, ip_limpo)
    config["ips_recentes"] = recentes[:15]
    salvar_config(config)

def _carregar_segredos_trello():
    """Lê credenciais sensíveis do Trello do arquivo local ignorado pelo Git."""
    if not TRELLO_SECRET_FILE.exists():
        return {}
    try:
        with open(TRELLO_SECRET_FILE, "r", encoding="utf-8") as f:
            dados = json.load(f)
            if isinstance(dados, dict):
                return {k: str(dados.get(k) or "").strip() for k in _CHAVES_SECRETAS_TRELLO}
    except Exception as e:
        print(f"[CONFIG] Erro ao ler trello_secret.json: {e}")
    return {}


def _salvar_segredos_trello(segredos):
    """Grava API Key e Token do Trello exclusivamente em trello_secret.json."""
    try:
        payload = {k: str(segredos.get(k) or "").strip() for k in _CHAVES_SECRETAS_TRELLO}
        with open(TRELLO_SECRET_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[CONFIG] Erro ao salvar trello_secret.json: {e}")
        return False


def carregar_config():
    """Lê as configurações salvas de config.json + credenciais locais de trello_secret.json."""
    if not CONFIG_FILE.exists():
        # Os segredos entram antes de salvar: salvar_config() regrava o
        # trello_secret.json e apagaria as credenciais se viessem vazias.
        config = CONFIG_PADRAO.copy()
        config.update(_carregar_segredos_trello())
        salvar_config(config)
        return config

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            dados = json.load(f)
        config = CONFIG_PADRAO.copy()
        config.update(dados)

        # Migração automática: se houver segredos antigos no config.json, move para trello_secret.json
        segredos_no_config = {
            k: str(dados.get(k) or "").strip()
            for k in _CHAVES_SECRETAS_TRELLO
            if str(dados.get(k) or "").strip()
        }
        segredos_arquivo = _carregar_segredos_trello()
        for k, v in segredos_arquivo.items():
            if v:
                config[k] = v

        if segredos_no_config:
            combinados = {
                k: config.get(k) or segredos_no_config.get(k, "")
                for k in _CHAVES_SECRETAS_TRELLO
            }
            if _salvar_segredos_trello(combinados):
                config.update(combinados)
                salvar_config(config)

        return config
    except Exception as e:
        print(f"[CONFIG] Erro ao ler config.json: {e}")
        config = CONFIG_PADRAO.copy()
        config.update(_carregar_segredos_trello())
        return config


def salvar_config(config):
    """Grava configurações em config.json mantendo credenciais do Trello isoladas em trello_secret.json."""
    try:
        copia_publica = dict(config)
        segredos = {k: str(copia_publica.get(k) or "").strip() for k in _CHAVES_SECRETAS_TRELLO}

        # Nunca grava API Key nem Token dentro do config.json
        for k in _CHAVES_SECRETAS_TRELLO:
            copia_publica[k] = ""

        if any(segredos.values()) or TRELLO_SECRET_FILE.exists():
            _salvar_segredos_trello(segredos)

        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(copia_publica, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[CONFIG] Erro ao salvar config.json: {e}")
        return False

def obter_altura_producao_mm():
    """Retorna a altura física configurada (em mm) da etiqueta de Produção (padrão 30 mm)."""
    config = carregar_config()
    try:
        val = float(str(config.get("producao_altura_mm", 30.0)).replace(",", "."))
        if 15.0 <= val <= 80.0:
            return val
    except (TypeError, ValueError):
        pass
    return 30.0


def obter_gap_mm(categoria="producao"):
    """Retorna o GAP configurado em milímetros para 'producao' (50x30) ou 'grande' (100x150)."""
    config = carregar_config()
    cat = str(categoria or "producao").lower().strip()
    if cat in ("producao", "consumiveis", "pequena", "50x38", "50x30"):
        padrao = 2.5
        chave = "producao_gap_mm"
    else:
        padrao = 2.0
        chave = "grande_gap_mm"
    try:
        val = float(str(config.get(chave, padrao)).replace(",", "."))
        if 0.5 <= val <= 15.0:
            return val
    except (TypeError, ValueError):
        pass
    return padrao


def resolver_ip(ip_solicitado=None, tipo="producao"):
    """
    Retorna o IP efetivo a ser utilizado para o envio da impressão.
    
    Se a opção de EXCEÇÃO da categoria estiver marcada, retorna o IP de Exceção.
    Caso contrário, retorna o IP Padrão configurado.
    """
    config = carregar_config()
    tipo_limpo = str(tipo).lower().strip()

    # Roteamento 1: Produção / Consumíveis
    if tipo_limpo in ("producao", "consumiveis"):
        if config.get("producao_usar_excecao", False):
            return config.get("producao_ip_excecao") or "192.168.14.151"
        return config.get("producao_ip_padrao") or "192.168.14.111"

    # Roteamento 2: RMA / UST
    if tipo_limpo in ("rma", "ust_etiqueta"):
        if config.get("rma_usar_excecao", False):
            return config.get("rma_ip_excecao") or "192.168.14.151"
        return config.get("rma_ip_padrao") or "192.168.14.151"

    # Roteamento 3: Ativo Patrimonial (inclui alias legado 'relatorio')
    if tipo_limpo in ("ativo", "patrimonio", "relatorio"):
        if config.get("ativo_usar_excecao", False):
            return config.get("ativo_ip_excecao") or "192.168.14.151"
        return config.get("ativo_ip_padrao") or "192.168.14.151"

    # Roteamento 4: Etiqueta de Destino (150x100mm paisagem)
    if tipo_limpo in ("destino", "etiqueta_destino", "envio", "trello"):
        if config.get("destino_usar_excecao", False):
            return config.get("destino_ip_excecao") or "192.168.14.111"
        return config.get("destino_ip_padrao") or config.get("ativo_ip_padrao") or "192.168.14.151"

    # Interceptação de segurança para código legado chamando o IP .111 diretamente
    if ip_solicitado == "192.168.14.111" and config.get("producao_usar_excecao", False):
        return config.get("producao_ip_excecao", "192.168.14.151")

    return ip_solicitado or config.get("producao_ip_padrao", "192.168.14.111")