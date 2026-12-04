"""
============================================================
PRINTER ASSISTANT
MÓDULO: ETIQUETA DE DESTINO (150 x 100 mm — PAISAGEM)
============================================================
Substitui o modelo BarTender (NOVO_RMA.btw) imprimindo
diretamente na etiquetadora térmica TSC (Etiqueta Grande,
rolo 100 x 150 mm) via BITMAP TSPL2 em 203 DPI:

  - Layout paisagem 150 x 100 mm (1200 x 800 dots), rotacionado
    90° para o cabeçote físico de 100 mm (800 x 1200 dots);
  - 3 linhas grandes em negrito centralizadas (igual ao BarTender):
      1) Operação / Motivo   (ex.: SUBSTITUIÇÃO)
      2) Cliente             (ex.: SICREDI VANGUARDA)
      3) Destino / Agência   (ex.: UA 77 - UBATUBA)
  - Rodapé opcional configurável com Nº do Chamado e Equipamento;
  - Renderização com fonte TrueType real (Pillow): acentos perfeitos
    (Ç, Ã, Õ, Á, É...) e ajuste automático de tamanho/quebra de linha;
  - Cabeçalho TSPL2 blindado via core.tsc_printer.
============================================================
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

try:
    from core.config import resolver_ip, obter_gap_mm
except ImportError:
    def resolver_ip(ip=None, tipo="destino"):
        return ip or "192.168.14.151"
    def obter_gap_mm(categoria="grande"):
        return 2.0

from core.tsc_printer import (
    PORTA_PADRAO_TSC,
    TSCError,
    enviar_tspl,
    montar_cabecalho_tspl,
)


# Dimensões físicas do rolo (100 mm largura x 150 mm altura @ 203 DPI = 8 dots/mm)
FISICO_LARGURA_MM = 100
FISICO_ALTURA_MM = 150
PAISAGEM_W = 1200  # 150 mm * 8 dots/mm
PAISAGEM_H = 800   # 100 mm * 8 dots/mm
MARGEM_X = 56      # ~7 mm de margem lateral de segurança


class EtiquetaDestinoError(Exception):
    """Erro controlado durante a geração ou impressão da Etiqueta de Destino."""
    pass


# ============================================================
# LOCALIZAÇÃO DE FONTE TRUETYPE NEGRITO (WINDOWS / FALLBACK)
# ============================================================

_CAMINHOS_FONTES_BOLD = [
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\calibrib.ttf",
    r"C:\Windows\Fonts\tahomabd.ttf",
    r"C:\Windows\Fonts\verdanab.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

_CAMINHOS_FONTES_REGULAR = [
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\calibri.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _localizar_fonte(negrito: bool = True) -> Optional[str]:
    candidatos = _CAMINHOS_FONTES_BOLD if negrito else _CAMINHOS_FONTES_REGULAR
    for caminho in candidatos:
        if os.path.exists(caminho):
            return caminho
    return None


def _carregar_fonte(tamanho: int, negrito: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    caminho = _localizar_fonte(negrito=negrito)
    if caminho:
        try:
            return ImageFont.truetype(caminho, max(12, int(tamanho)))
        except Exception:
            pass
    return ImageFont.load_default()


# ============================================================
# AJUSTE AUTOMÁTICO DE TAMANHO E QUEBRA DE LINHA
# ============================================================

def _medir_texto(draw: ImageDraw.ImageDraw, texto: str, fonte) -> Tuple[int, int]:
    bbox = draw.textbbox((0, 0), texto, font=fonte)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _quebrar_duas_linhas(draw: ImageDraw.ImageDraw, texto: str, fonte, max_largura: int) -> List[str]:
    """Tenta dividir o texto de forma equilibrada em até 2 linhas que caibam em max_largura."""
    palavras = texto.split()
    if len(palavras) <= 1:
        return [texto]

    melhor_divisao: Optional[Tuple[int, List[str]]] = None
    for i in range(1, len(palavras)):
        l1 = " ".join(palavras[:i])
        l2 = " ".join(palavras[i:])
        w1, _ = _medir_texto(draw, l1, fonte)
        w2, _ = _medir_texto(draw, l2, fonte)
        maior = max(w1, w2)
        if maior <= max_largura:
            desequilibrio = abs(w1 - w2) + maior
            if melhor_divisao is None or desequilibrio < melhor_divisao[0]:
                melhor_divisao = (desequilibrio, [l1, l2])

    if melhor_divisao is not None:
        return melhor_divisao[1]

    # Fallback: quebra na metade das palavras
    meio = max(1, len(palavras) // 2)
    return [" ".join(palavras[:meio]), " ".join(palavras[meio:])]


def _ajustar_bloco(
    draw: ImageDraw.ImageDraw,
    texto: str,
    max_largura: int,
    tam_max: int = 104,
    tam_min_1linha: int = 64,
    tam_min_2linhas: int = 44,
    permitir_quebra: bool = True,
) -> Tuple[List[str], Any, int]:
    """
    Calcula a maior fonte legível para o texto caber confortavelmente
    dentro de max_largura (preferindo 1 linha, quebrando em 2 apenas
    quando o texto for muito comprido).

    Retorna: (linhas, fonte, altura_total_px)
    """
    texto_limpo = " ".join(str(texto or "").strip().split())
    if not texto_limpo:
        return [], _carregar_fonte(tam_max), 0

    # 1. Tenta em 1 única linha reduzindo suavemente de tam_max até tam_min_1linha
    for tam in range(tam_max, tam_min_1linha - 1, -4):
        fonte = _carregar_fonte(tam, negrito=True)
        w, h = _medir_texto(draw, texto_limpo, fonte)
        if w <= max_largura:
            return [texto_limpo], fonte, h

    # 2. Se permitido e houver mais de uma palavra, tenta 2 linhas equilibradas
    if permitir_quebra and " " in texto_limpo:
        for tam in range(min(tam_max - 16, 84), tam_min_2linhas - 1, -4):
            fonte = _carregar_fonte(tam, negrito=True)
            linhas = _quebrar_duas_linhas(draw, texto_limpo, fonte, max_largura)
            larguras = [_medir_texto(draw, ln, fonte)[0] for ln in linhas]
            if max(larguras) <= max_largura:
                alturas = [_medir_texto(draw, ln, fonte)[1] for ln in linhas]
                espaco = int(tam * 0.22)
                return linhas, fonte, sum(alturas) + espaco * (len(linhas) - 1)

    # 3. Fallback: encolhe em 1 linha até caber
    for tam in range(tam_min_1linha - 4, 26, -2):
        fonte = _carregar_fonte(tam, negrito=True)
        w, h = _medir_texto(draw, texto_limpo, fonte)
        if w <= max_largura:
            return [texto_limpo], fonte, h

    fonte = _carregar_fonte(28, negrito=True)
    _, h = _medir_texto(draw, texto_limpo, fonte)
    return [texto_limpo], fonte, h


# ============================================================
# RENDERIZAÇÃO DA IMAGEM (PRÉVIA VISUAL E IMPRESSÃO)
# ============================================================

def renderizar_imagem_destino(
    linha1_operacao: str = "",
    linha2_cliente: str = "",
    linha3_destino: str = "",
    chamado: str = "",
    equipamento: str = "",
    incluir_rodape: bool = False,
    maiusculas: bool = True,
) -> Image.Image:
    """
    Renderiza a Etiqueta de Destino em paisagem 1200 x 800 px (150 x 100 mm).

    Retorna uma imagem Pillow em modo 'L' (fundo branco 255, texto preto 0)
    pronta tanto para exibição na prévia da interface quanto para conversão
    1-bit TSPL BITMAP.
    """
    def _prep(v: str) -> str:
        t = " ".join(str(v or "").strip().split())
        return t.upper() if maiusculas else t

    l1 = _prep(linha1_operacao)
    l2 = _prep(linha2_cliente)
    l3 = _prep(linha3_destino)
    ch = _prep(chamado)
    eq = _prep(equipamento)

    img = Image.new("L", (PAISAGEM_W, PAISAGEM_H), color=255)
    draw = ImageDraw.Draw(img)

    largura_util = PAISAGEM_W - (2 * MARGEM_X)

    # Verifica se há rodapé ativo com conteúdo
    partes_rodape = []
    if incluir_rodape:
        if ch:
            partes_rodape.append(f"CHAMADO: {ch}")
        if eq:
            partes_rodape.append(f"EQUIPAMENTO: {eq}")
    texto_rodape = "   •   ".join(partes_rodape)

    topo_y = 48
    base_y = 650 if texto_rodape else (PAISAGEM_H - 48)
    altura_util = base_y - topo_y

    # Monta apenas os blocos preenchidos (em ordem: Operação, Cliente, Destino)
    entradas = [
        (l1, 102, 68, False),  # Operação: idealmente 1 linha grande
        (l2, 104, 62, True),   # Cliente: aceita 2 linhas se for muito grande
        (l3, 102, 62, True),   # Destino/Agência/Cidade: aceita 2 linhas se longo
    ]

    blocos = []
    for txt, tmax, tmin1, quebra in entradas:
        if not txt:
            continue
        linhas, fonte, h_total = _ajustar_bloco(
            draw,
            txt,
            max_largura=largura_util,
            tam_max=tmax,
            tam_min_1linha=tmin1,
            tam_min_2linhas=46,
            permitir_quebra=quebra,
        )
        blocos.append((linhas, fonte, h_total))

    if blocos:
        n = len(blocos)
        soma_alturas = sum(b[2] for b in blocos)

        # Se a soma vertical ficar apertada (ex: 2 blocos com 2 linhas), aplica redução proporcional
        if soma_alturas > altura_util * 0.86:
            fator = (altura_util * 0.80) / max(1, soma_alturas)
            blocos_ajustados = []
            for txt, tmax, tmin1, quebra in entradas:
                if not txt:
                    continue
                linhas, fonte, h_total = _ajustar_bloco(
                    draw,
                    txt,
                    max_largura=largura_util,
                    tam_max=max(44, int(tmax * fator)),
                    tam_min_1linha=max(36, int(tmin1 * fator)),
                    tam_min_2linhas=36,
                    permitir_quebra=quebra,
                )
                blocos_ajustados.append((linhas, fonte, h_total))
            blocos = blocos_ajustados
            soma_alturas = sum(b[2] for b in blocos)

        # Distribui os blocos verticalmente com espaçamento harmônico (igual ao BarTender)
        espaco_livre = max(0, altura_util - soma_alturas)
        gap_vertical = espaco_livre / (n + 1)

        y_atual = topo_y + gap_vertical
        for linhas, fonte, h_bloco in blocos:
            y_linha = y_atual
            for idx, ln in enumerate(linhas):
                bbox = draw.textbbox((0, 0), ln, font=fonte)
                w_ln = bbox[2] - bbox[0]
                h_ln = bbox[3] - bbox[1]
                x = (PAISAGEM_W - w_ln) / 2 - bbox[0]
                y_draw = y_linha - bbox[1]
                draw.text((x, y_draw), ln, fill=0, font=fonte)
                if idx < len(linhas) - 1:
                    espaco_interno = max(10, int(h_ln * 0.25))
                    y_linha += h_ln + espaco_interno
            y_atual += h_bloco + gap_vertical

    # Rodapé opcional (Chamado e Equipamento)
    if texto_rodape:
        y_sep = 678
        draw.rectangle([MARGEM_X, y_sep, PAISAGEM_W - MARGEM_X, y_sep + 3], fill=0)

        linhas_rod, fonte_rod, _ = _ajustar_bloco(
            draw,
            texto_rodape,
            max_largura=largura_util,
            tam_max=40,
            tam_min_1linha=24,
            permitir_quebra=False,
        )
        ln_rod = linhas_rod[0]
        bbox = draw.textbbox((0, 0), ln_rod, font=fonte_rod)
        w_rod = bbox[2] - bbox[0]
        h_rod = bbox[3] - bbox[1]
        x_rod = (PAISAGEM_W - w_rod) / 2 - bbox[0]
        y_rod = y_sep + 22 + ((PAISAGEM_H - (y_sep + 22) - 24 - h_rod) / 2) - bbox[1]
        draw.text((x_rod, y_rod), ln_rod, fill=0, font=fonte_rod)

    return img


# ============================================================
# CONVERSÃO PARA TSPL2 BITMAP (100 x 150 mm)
# ============================================================

def gerar_tspl_destino(
    linha1_operacao: str = "",
    linha2_cliente: str = "",
    linha3_destino: str = "",
    chamado: str = "",
    equipamento: str = "",
    incluir_rodape: bool = False,
    maiusculas: bool = True,
    copias: int = 1,
    rotacao: int = 90,
) -> bytes:
    """
    Gera o payload binário TSPL2 completo para impressão na TSC 100x150mm.

    Polaridade TSPL2 BITMAP:
      bit 0 = ponto preto (aquece cabeça térmica)
      bit 1 = branco (papel sem impressão)
    Que coincide 1:1 com Pillow mode '1' (0=preto, 1=branco).
    """
    if not any(str(v or "").strip() for v in (linha1_operacao, linha2_cliente, linha3_destino)):
        raise EtiquetaDestinoError("Preencha pelo menos uma linha da Etiqueta de Destino.")

    try:
        copias_int = max(1, min(50, int(copias)))
    except (TypeError, ValueError):
        copias_int = 1

    img_l = renderizar_imagem_destino(
        linha1_operacao=linha1_operacao,
        linha2_cliente=linha2_cliente,
        linha3_destino=linha3_destino,
        chamado=chamado,
        equipamento=equipamento,
        incluir_rodape=incluir_rodape,
        maiusculas=maiusculas,
    )

    # Binarização limpa sem dithering (bordas perfeitamente nítidas)
    img_bin = img_l.point(lambda p: 0 if p < 140 else 255, mode="1")

    # Rotaciona paisagem (1200x800) para o rolo físico (800x1200)
    angulo = 270 if int(rotacao) == 270 else 90
    img_tsc = img_bin.rotate(angulo, expand=True)

    largura_px, altura_px = img_tsc.size  # Esperado: 800 x 1200
    if largura_px % 8 != 0:
        raise EtiquetaDestinoError(f"Largura do bitmap ({largura_px}) não é múltipla de 8.")

    largura_bytes = largura_px // 8  # 100 bytes/linha
    bitmap_bytes = img_tsc.tobytes()

    gap_mm = obter_gap_mm("grande")
    cabecalho = montar_cabecalho_tspl(
        largura_mm=FISICO_LARGURA_MM,
        altura_mm=FISICO_ALTURA_MM,
        gap_mm=gap_mm,
        density=13,
        speed=4,
        direction=1,
        mirror=0,
    ).encode("ascii")

    comando_bitmap = f"BITMAP 0,0,{largura_bytes},{altura_px},0,".encode("ascii")
    rodape_cmd = f"\r\nPRINT {copias_int},1\r\n".encode("ascii")

    return cabecalho + comando_bitmap + bitmap_bytes + rodape_cmd


# ============================================================
# IMPRESSÃO DIRETA NA TSC
# ============================================================

def imprimir_etiqueta_destino(
    linha1_operacao: str = "",
    linha2_cliente: str = "",
    linha3_destino: str = "",
    chamado: str = "",
    equipamento: str = "",
    incluir_rodape: bool = False,
    maiusculas: bool = True,
    copias: int = 1,
    ip: Optional[str] = None,
    porta: int = PORTA_PADRAO_TSC,
) -> Dict[str, Any]:
    """Gera o TSPL2 BITMAP da Etiqueta de Destino e envia para a TSC configurada."""
    payload = gerar_tspl_destino(
        linha1_operacao=linha1_operacao,
        linha2_cliente=linha2_cliente,
        linha3_destino=linha3_destino,
        chamado=chamado,
        equipamento=equipamento,
        incluir_rodape=incluir_rodape,
        maiusculas=maiusculas,
        copias=copias,
    )

    ip_destino = str(ip).strip() if ip else resolver_ip(tipo="destino")

    try:
        enviar_tspl(payload, ip=ip_destino, porta=porta, timeout=12.0)
    except TSCError as erro:
        raise EtiquetaDestinoError(
            f"Não foi possível enviar a Etiqueta de Destino para a TSC {ip_destino}:{porta}.\n\n{erro}"
        ) from erro

    return {
        "sucesso": True,
        "relatorio": "etiqueta_destino",
        "ip": ip_destino,
        "porta": porta,
        "copias": max(1, int(copias)),
        "bytes": len(payload),
        "linha1": linha1_operacao,
        "linha2": linha2_cliente,
        "linha3": linha3_destino,
        "chamado": chamado,
        "equipamento": equipamento,
    }
