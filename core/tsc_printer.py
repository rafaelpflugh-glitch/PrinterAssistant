"""
============================================================
PRINTER ASSISTANT - COMUNICAÇÃO E MANUTENÇÃO TSC (TSPL2)
============================================================
Centraliza:
  - Cabeçalho TSPL2 blindado e determinístico (evita perda de
    configuração / descalibração de GAP entre jobs diferentes);
  - Envio TCP RAW limpo (sem caractere EOT \x04 que corrompe o
    próximo comando SIZE na fila de leitura da TSC);
  - Comandos nativos de manutenção sem precisar abrir o BarTender:
      * Consultar Status (\x1b!?)
      * Calibrar GAP (GAPDETECT + HOME)
      * Alinhar / Avançar Etiqueta (HOME + FORMFEED)
      * Cancelar Fila / Destravar (\x1b!. + \x1b!O + reaplicar config)
============================================================
"""

from __future__ import annotations

import socket
from typing import Any, Dict, Union


PORTA_PADRAO_TSC = 9100
DOTS_POR_MM = 8  # 203 DPI (~8 dots/mm, padrão TSC TTP/TE/TA)


class TSCError(Exception):
    """Erro controlado na comunicação ou manutenção da impressora TSC."""
    pass


def _fmt_mm(valor: Union[int, float]) -> str:
    """Formata medida em mm sem zeros decimais desnecessários (ex: 3.0 -> '3')."""
    try:
        num = float(valor)
    except (TypeError, ValueError):
        return "2"
    if num.is_integer():
        return str(int(num))
    return f"{num:.1f}"


def montar_cabecalho_tspl(
    largura_mm: Union[int, float],
    altura_mm: Union[int, float],
    gap_mm: Union[int, float] = 2,
    density: int = 12,
    speed: int = 3,
    direction: int = 1,
    mirror: int = 0,
    codepage: str = "1252",
) -> str:
    """
    Gera um cabeçalho TSPL2 completo e autossuficiente.

    Pontos de blindagem:
      - Começa com CRLF para limpar qualquer byte residual na linha
        de comando da TSC (evita ignorar o comando SIZE).
      - Define explicitamente SIZE, GAP, OFFSET 0 mm, SHIFT 0,
        REFERENCE 0,0, DENSITY, SPEED, DIRECTION, SET PEEL OFF,
        SET CUTTER OFF, SET TEAR ON, CODEPAGE e CLS.
    """
    larg = _fmt_mm(largura_mm)
    alt = _fmt_mm(altura_mm)
    gap = _fmt_mm(gap_mm)

    density = max(0, min(15, int(density)))
    speed = max(1, min(12, int(speed)))
    direction = 1 if int(direction) else 0
    mirror = 1 if int(mirror) else 0

    linhas = [
        "",  # CRLF inicial: limpa eventual lixo no buffer de entrada
        f"SIZE {larg} mm,{alt} mm",
        f"GAP {gap} mm,0 mm",
        "OFFSET 0 mm",
        "SHIFT 0",
        "REFERENCE 0,0",
        f"DENSITY {density}",
        f"SPEED {speed}",
        f"DIRECTION {direction},{mirror}",
        "SET PEEL OFF",
        "SET CUTTER OFF",
        "SET TEAR ON",
        f"CODEPAGE {codepage}",
        "CLS",
    ]
    return "\r\n".join(linhas) + "\r\n"


def enviar_tspl(
    dados: Union[str, bytes],
    ip: str,
    porta: int = PORTA_PADRAO_TSC,
    timeout: float = 10.0,
) -> bool:
    """
    Envia comandos TSPL2 via TCP RAW (porta 9100) de forma limpa.

    IMPORTANTE:
      - NÃO anexa \x04 (EOT de PostScript), que não faz parte do TSPL2
        e fica retido no buffer da TSC corrompendo o comando SIZE do
        próximo job.
      - Usa TCP_NODELAY e encerra a escrita com SHUT_WR para finalizar
        o job imediatamente na controladora da impressora.
    """
    if not dados:
        raise TSCError("Pacote TSPL vazio.")

    ip_limpo = str(ip or "").strip()
    if not ip_limpo:
        raise TSCError("IP da impressora TSC não informado.")

    try:
        porta_int = int(porta)
    except (TypeError, ValueError):
        porta_int = PORTA_PADRAO_TSC

    if isinstance(dados, str):
        # Garante que não há byte EOT sobrando no final
        dados_limpos = dados.rstrip("\x04")
        if not dados_limpos.endswith("\r\n"):
            dados_limpos += "\r\n"
        payload = dados_limpos.encode("cp1252", errors="replace")
    else:
        payload = bytes(dados)

    try:
        with socket.create_connection((ip_limpo, porta_int), timeout=timeout) as sock:
            try:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                pass
            sock.sendall(payload)
            try:
                sock.shutdown(socket.SHUT_WR)
            except OSError:
                pass
        return True
    except OSError as erro:
        raise TSCError(
            f"Não foi possível comunicar com a TSC {ip_limpo}:{porta_int}.\n\n{erro}"
        ) from erro


def _especificacao_perfil(perfil: str) -> Dict[str, Any]:
    """
    Retorna IP ativo, largura_mm, altura_mm e gap_mm de acordo com o
    perfil de etiquetadora ('producao' ou 'grande').
    """
    try:
        from core.config import resolver_ip, obter_gap_mm, obter_altura_producao_mm
    except ImportError:
        def resolver_ip(ip=None, tipo="producao"):
            return ip or ("192.168.14.111" if tipo == "producao" else "192.168.14.151")
        def obter_gap_mm(categoria="producao"):
            return 2.5 if categoria == "producao" else 2.0
        def obter_altura_producao_mm():
            return 30.0

    perfil_norm = str(perfil or "producao").strip().lower()
    if perfil_norm in ("producao", "pequena", "50x38", "50x30", "consumiveis"):
        alt = obter_altura_producao_mm()
        return {
            "nome": f"Produção (50x{alt:g}mm - 2 colunas)",
            "ip": resolver_ip(tipo="producao"),
            "porta": PORTA_PADRAO_TSC,
            "largura_mm": 104,
            "altura_mm": alt,
            "gap_mm": obter_gap_mm("producao"),
            "density": 14,
            "speed": 3,
        }
    return {
        "nome": "Etiqueta Grande (100x150mm)",
        "ip": resolver_ip(tipo="destino"),
        "porta": PORTA_PADRAO_TSC,
        "largura_mm": 100,
        "altura_mm": 150,
        "gap_mm": obter_gap_mm("grande"),
        "density": 12,
        "speed": 4,
    }


def consultar_status_tsc(
    ip: str,
    porta: int = PORTA_PADRAO_TSC,
    timeout: float = 4.0,
) -> Dict[str, Any]:
    """
    Consulta o status em tempo real da TSC usando o comando imediato
    TSPL2 <ESC>!? (\x1b!?).

    Mapeamento de bits do byte de resposta (manual TSPL2):
      0x00 -> Pronta (Normal)
      bit 0 (0x01) -> Cabeça de impressão aberta
      bit 1 (0x02) -> Erro de GAP / Papel travado (Paper jam)
      bit 2 (0x04) -> Sem etiquetas (Out of paper)
      bit 3 (0x08) -> Sem ribbon (Out of ribbon)
      bit 4 (0x10) -> Pausada
      bit 5 (0x20) -> Imprimindo
      bit 7 (0x80) -> Outro erro de hardware
    """
    ip_limpo = str(ip or "").strip()
    if not ip_limpo:
        raise TSCError("IP da impressora TSC não informado.")

    try:
        with socket.create_connection((ip_limpo, int(porta)), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(b"\x1b!?")
            resp = sock.recv(16)
    except OSError as erro:
        raise TSCError(
            f"Sem resposta da TSC {ip_limpo}:{porta}.\n"
            f"Verifique se a impressora está ligada e conectada à rede.\n\n{erro}"
        ) from erro

    if not resp:
        return {
            "online": True,
            "pronta": True,
            "codigo": None,
            "status": "Conectada (sem retorno do sensor de status)",
            "detalhes": [],
        }

    codigo = resp[0]
    detalhes = []
    if codigo & 0x01:
        detalhes.append("Cabeça/tampa aberta")
    if codigo & 0x02:
        detalhes.append("Erro de GAP / etiqueta travada")
    if codigo & 0x04:
        detalhes.append("Sem papel / fim do rolo de etiquetas")
    if codigo & 0x08:
        detalhes.append("Sem ribbon")
    if codigo & 0x10:
        detalhes.append("Impressora pausada")
    if codigo & 0x20:
        detalhes.append("Imprimindo")
    if codigo & 0x80:
        detalhes.append("Erro interno de hardware")

    if codigo == 0x00:
        status_txt = "Pronta (Online — Sem erros)"
        pronta = True
    elif not detalhes:
        status_txt = f"Online (código 0x{codigo:02X})"
        pronta = True
    else:
        status_txt = " | ".join(detalhes)
        pronta = (codigo == 0x20)

    return {
        "online": True,
        "pronta": pronta,
        "codigo": codigo,
        "status": status_txt,
        "detalhes": detalhes,
    }


def calibrar_gap(
    ip: str,
    largura_mm: Union[int, float],
    altura_mm: Union[int, float],
    gap_mm: Union[int, float] = 2,
    porta: int = PORTA_PADRAO_TSC,
) -> bool:
    """
    Recalibra o sensor óptico de GAP da TSC para a mídia instalada,
    reaplica SIZE/GAP/OFFSET/SHIFT/TEAR e alinha na serrilha (HOME).
    """
    larg = _fmt_mm(largura_mm)
    alt = _fmt_mm(altura_mm)
    gap = _fmt_mm(gap_mm)
    altura_dots = max(80, int(round(float(altura_mm) * DOTS_POR_MM)))
    gap_dots = max(8, int(round(float(gap_mm) * DOTS_POR_MM)))

    comandos = "\r\n".join([
        "",
        f"SIZE {larg} mm,{alt} mm",
        f"GAP {gap} mm,0 mm",
        "OFFSET 0 mm",
        "SHIFT 0",
        "REFERENCE 0,0",
        "SET PEEL OFF",
        "SET CUTTER OFF",
        "SET TEAR ON",
        "CLS",
        f"GAPDETECT {altura_dots},{gap_dots}",
        "HOME",
    ]) + "\r\n"

    return enviar_tspl(comandos, ip=ip, porta=porta)


def alinhar_etiqueta(
    ip: str,
    largura_mm: Union[int, float],
    altura_mm: Union[int, float],
    gap_mm: Union[int, float] = 2,
    porta: int = PORTA_PADRAO_TSC,
) -> bool:
    """
    Reaplica configuração limpa de tamanho/GAP e avança 1 etiqueta
    alinhada (HOME + FORMFEED) para corrigir parada fora do picote.
    """
    larg = _fmt_mm(largura_mm)
    alt = _fmt_mm(altura_mm)
    gap = _fmt_mm(gap_mm)

    comandos = "\r\n".join([
        "",
        f"SIZE {larg} mm,{alt} mm",
        f"GAP {gap} mm,0 mm",
        "OFFSET 0 mm",
        "SHIFT 0",
        "REFERENCE 0,0",
        "SET PEEL OFF",
        "SET CUTTER OFF",
        "SET TEAR ON",
        "CLS",
        "HOME",
        "FORMFEED",
    ]) + "\r\n"

    return enviar_tspl(comandos, ip=ip, porta=porta)


def limpar_e_destravar_tsc(
    ip: str,
    largura_mm: Union[int, float],
    altura_mm: Union[int, float],
    gap_mm: Union[int, float] = 2,
    porta: int = PORTA_PADRAO_TSC,
) -> bool:
    """
    Cancela jobs presos no buffer (\x1b!.), retoma se estiver pausada
    (\x1b!O), reaplica configuração padrão da etiqueta e posiciona
    no início da próxima etiqueta (HOME).
    """
    larg = _fmt_mm(largura_mm)
    alt = _fmt_mm(altura_mm)
    gap = _fmt_mm(gap_mm)

    payload = (
        b"\x1b!.\x1b!O\r\n"
        + "\r\n".join([
            f"SIZE {larg} mm,{alt} mm",
            f"GAP {gap} mm,0 mm",
            "OFFSET 0 mm",
            "SHIFT 0",
            "REFERENCE 0,0",
            "SET PEEL OFF",
            "SET CUTTER OFF",
            "SET TEAR ON",
            "CLS",
            "HOME",
        ]).encode("ascii")
        + b"\r\n"
    )
    return enviar_tspl(payload, ip=ip, porta=porta)


def calibrar_gap_perfil(perfil: str = "producao", ip_override: str = None) -> Dict[str, Any]:
    """Atalho de calibração de GAP usando os parâmetros configurados do perfil."""
    spec = _especificacao_perfil(perfil)
    ip = str(ip_override).strip() if ip_override else spec["ip"]
    calibrar_gap(
        ip=ip,
        largura_mm=spec["largura_mm"],
        altura_mm=spec["altura_mm"],
        gap_mm=spec["gap_mm"],
        porta=spec["porta"],
    )
    return {**spec, "ip": ip, "acao": "calibrar_gap"}


def alinhar_perfil(perfil: str = "producao", ip_override: str = None) -> Dict[str, Any]:
    """Atalho de alinhamento/avanço usando os parâmetros configurados do perfil."""
    spec = _especificacao_perfil(perfil)
    ip = str(ip_override).strip() if ip_override else spec["ip"]
    alinhar_etiqueta(
        ip=ip,
        largura_mm=spec["largura_mm"],
        altura_mm=spec["altura_mm"],
        gap_mm=spec["gap_mm"],
        porta=spec["porta"],
    )
    return {**spec, "ip": ip, "acao": "alinhar"}


def destravar_perfil(perfil: str = "producao", ip_override: str = None) -> Dict[str, Any]:
    """Atalho de limpeza de fila/destravamento usando os parâmetros do perfil."""
    spec = _especificacao_perfil(perfil)
    ip = str(ip_override).strip() if ip_override else spec["ip"]
    limpar_e_destravar_tsc(
        ip=ip,
        largura_mm=spec["largura_mm"],
        altura_mm=spec["altura_mm"],
        gap_mm=spec["gap_mm"],
        porta=spec["porta"],
    )
    return {**spec, "ip": ip, "acao": "destravar"}
