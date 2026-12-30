import tkinter as tk
from tkinter import ttk, messagebox
import time
import inspect
import threading
from datetime import datetime
import re
import os

from services.report_service import (
    ReportError,
    ReportService,
)
from core.version import __version__
from interface.marcas_dialog import MarcasDialogMixin
from interface.producao_dialog import ProducaoDialogMixin
from interface.rma_dialog import RmaDialogMixin


# ============================================================
# CLASSE
# ============================================================

class PrinterView(
    RmaDialogMixin,
    ProducaoDialogMixin,
    MarcasDialogMixin,
    ttk.Frame,
):
    """
    Ficha visual de uma impressora.

    Recebe um PrinterDevice e apresenta os dados retornados
    por device.to_dict().

    Regras desta interface:

        - Tema escuro.
        - Não exibir Part Number.
        - Não processar Part Number.
        - Exibir serial da impressora.
        - Exibir serial do toner quando disponível.
        - Exibir serial da unidade de imagem quando disponível.
        - Fusor não possui campo de serial.
        - Garantia para unidade de imagem exige idade de até 2 anos E nível acima de 50%.
        - Origem do contador não é exibida.
        - Informações textuais são selecionáveis.
        - Relatórios são acionados pelo ReportService.
        - RMA é acionado pelo módulo reports.rma.
        - RMA utiliza os dados já coletados do PrinterDevice.
        - RMA imprime exclusivamente na TSC configurada.
    """

    # ========================================================
    # CORES
    # ========================================================

    COR_FUNDO = "#111315"
    COR_PAINEL = "#181b1f"
    COR_PAINEL_2 = "#1d2125"
    COR_BORDA = "#30353a"

    COR_TEXTO = "#e6e6e6"
    COR_TEXTO_SECUNDARIO = "#9aa0a6"
    COR_TEXTO_FRACO = "#70777e"

    COR_DESTAQUE = "#4fc3f7"
    COR_ONLINE = "#55d66b"
    COR_OFFLINE = "#e05252"
    COR_ATENCAO = "#e7b84b"

    COR_SELECAO = "#315b73"

    # ========================================================
    # INICIALIZAÇÃO
    # ========================================================

    def __init__(
        self,
        master,
        device=None,
        on_refresh=None,
        on_back=None,
    ):
        super().__init__(
            master,
            padding=0,
            style="PrinterView.TFrame",
        )

        self.device = device
        self.on_refresh = on_refresh
        self.on_back = on_back

        self._criar_estilos()
        self._criar_interface()

        if device:
            self.atualizar(device)

    # ========================================================
    # ESTILOS
    # ========================================================

    def _criar_estilos(self):

        style = ttk.Style()

        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "PrinterView.TFrame",
            background=self.COR_FUNDO,
        )

        style.configure(
            "PrinterView.TLabel",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 10),
        )

        style.configure(
            "PrinterView.Secondary.TLabel",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
        )

        style.configure(
            "PrinterView.Title.TLabel",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 15, "bold"),
        )

        style.configure(
            "PrinterView.Model.TLabel",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 11, "bold"),
        )

        style.configure(
            "PrinterView.Section.TLabel",
            background=self.COR_PAINEL,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 11, "bold"),
        )

        style.configure(
            "PrinterView.FieldTitle.TLabel",
            background=self.COR_PAINEL_2,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 8, "bold"),
        )

        style.configure(
            "PrinterView.FieldValue.TLabel",
            background=self.COR_PAINEL_2,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 10, "bold"),
        )

        style.configure(
            "PrinterView.Serial.TLabel",
            background=self.COR_PAINEL_2,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 11, "bold"),
        )

        style.configure(
            "PrinterView.TLabelframe",
            background=self.COR_PAINEL,
            foreground=self.COR_TEXTO,
            bordercolor=self.COR_BORDA,
            relief="solid",
            borderwidth=1,
        )

        style.configure(
            "PrinterView.TLabelframe.Label",
            background=self.COR_PAINEL,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 10, "bold"),
        )

        style.configure(
            "PrinterView.TButton",
            background="#252a2f",
            foreground=self.COR_TEXTO,
            bordercolor=self.COR_BORDA,
            lightcolor="#252a2f",
            darkcolor="#252a2f",
            padding=8,
            font=("Segoe UI", 9, "bold"),
        )

        style.map(
            "PrinterView.TButton",
            background=[
                ("active", "#30373d"),
                ("pressed", "#20252a"),
                ("disabled", "#191c1f"),
            ],
            foreground=[
                ("disabled", "#5f666d"),
            ],
        )

        style.configure(
            "PrinterView.Report.TButton",
            background="#20262b",
            foreground=self.COR_TEXTO,
            bordercolor="#3a434a",
            lightcolor="#20262b",
            darkcolor="#20262b",
            padding=(6, 4),
            font=("Segoe UI", 8, "bold"),
        )

        style.map(
            "PrinterView.Report.TButton",
            background=[
                ("active", "#2b3942"),
                ("pressed", "#1b2227"),
                ("disabled", "#191c1f"),
            ],
        )

        style.configure(
            "PrinterView.RMA.TButton",
            background="#26333a",
            foreground=self.COR_TEXTO,
            bordercolor="#4a6875",
            lightcolor="#26333a",
            darkcolor="#26333a",
            padding=(6, 4),
            font=("Segoe UI", 8, "bold"),
        )

        style.map(
            "PrinterView.RMA.TButton",
            background=[
                ("active", "#31505d"),
                ("pressed", "#1d292f"),
                ("disabled", "#191c1f"),
            ],
            foreground=[
                ("disabled", "#5f666d"),
            ],
        )

        style.configure(
            "PrinterView.Producao.TButton",
            background="#315b73",
            foreground="#ffffff",
            bordercolor="#4fc3f7",
            lightcolor="#315b73",
            darkcolor="#315b73",
            padding=(6, 4),
            font=("Segoe UI", 8, "bold"),
        )

        style.map(
            "PrinterView.Producao.TButton",
            background=[
                ("active", "#4fc3f7"),
                ("pressed", "#244356"),
                ("disabled", "#191c1f"),
            ],
            foreground=[
                ("disabled", "#5f666d"),
            ],
        )

        style.configure(
            "PrinterView.RMA.TCombobox",
            fieldbackground=self.COR_PAINEL_2,
            background=self.COR_PAINEL_2,
            foreground=self.COR_TEXTO,
            arrowcolor=self.COR_TEXTO_SECUNDARIO,
            bordercolor=self.COR_BORDA,
            lightcolor=self.COR_PAINEL_2,
            darkcolor=self.COR_PAINEL_2,
            selectbackground=self.COR_SELECAO,
            selectforeground="#ffffff",
        )

        style.map(
            "PrinterView.RMA.TCombobox",
            fieldbackground=[
                ("readonly", self.COR_PAINEL_2),
                ("focus", self.COR_PAINEL_2),
                ("active", self.COR_PAINEL_2),
            ],
            foreground=[
                ("readonly", self.COR_TEXTO),
                ("focus", self.COR_TEXTO),
                ("active", self.COR_TEXTO),
            ],
            selectbackground=[
                ("readonly", self.COR_SELECAO),
                ("focus", self.COR_SELECAO),
            ],
            selectforeground=[
                ("readonly", "#ffffff"),
                ("focus", "#ffffff"),
            ],
        )

        style.configure(
            "PrinterView.Supply.TEntry",
            fieldbackground=self.COR_PAINEL_2,
            foreground=self.COR_TEXTO,
            insertcolor=self.COR_TEXTO,
            bordercolor=self.COR_BORDA,
            lightcolor=self.COR_PAINEL_2,
            darkcolor=self.COR_PAINEL_2,
            padding=7,
            font=("Segoe UI", 10),
        )

        style.map(
            "PrinterView.Supply.TEntry",
            fieldbackground=[
                ("focus", self.COR_PAINEL_2),
                ("active", self.COR_PAINEL_2),
            ],
            bordercolor=[
                ("focus", self.COR_DESTAQUE),
            ],
        )

        style.configure(
            "PrinterView.Supply.TButton",
            background="#26333a",
            foreground=self.COR_TEXTO,
            bordercolor="#4a6875",
            lightcolor="#26333a",
            darkcolor="#26333a",
            padding=8,
            font=("Segoe UI", 9, "bold"),
        )

        style.map(
            "PrinterView.Supply.TButton",
            background=[
                ("active", "#31505d"),
                ("pressed", "#1d292f"),
                ("disabled", "#191c1f"),
            ],
        )

        style.configure(
            "PrinterView.Horizontal.TProgressbar",
            troughcolor="#292e33",
            background=self.COR_DESTAQUE,
            bordercolor="#292e33",
            lightcolor=self.COR_DESTAQUE,
            darkcolor=self.COR_DESTAQUE,
            thickness=10,
        )

        style.configure(
            "PrinterView.Vertical.TScrollbar",
            background="#252a2f",
            troughcolor=self.COR_FUNDO,
            bordercolor=self.COR_FUNDO,
            arrowcolor="#8b9299",
        )

    # ========================================================
    # TEXTO SELECIONÁVEL
    # ========================================================

    def _texto_selecionavel(
        self,
        parent,
        texto="—",
        font=None,
        altura=1,
        largura=None,
        background=None,
        foreground=None,
    ):

        if font is None:
            font = ("Segoe UI", 10)

        if background is None:
            background = self.COR_PAINEL_2

        if foreground is None:
            foreground = self.COR_TEXTO

        widget = tk.Text(
            parent,
            height=altura,
            width=largura if largura else 1,
            font=font,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            background=background,
            foreground=foreground,
            insertbackground=foreground,
            selectbackground=self.COR_SELECAO,
            selectforeground="#ffffff",
            wrap="none",
            padx=0,
            pady=0,
            exportselection=False,
        )

        widget.insert(
            "1.0",
            str(texto),
        )

        widget.configure(
            state="disabled"
        )

        return widget

    # ========================================================
    # DEFINIR TEXTO
    # ========================================================

    def _definir_texto(
        self,
        widget,
        texto,
    ):

        widget.configure(
            state="normal"
        )

        widget.delete(
            "1.0",
            "end",
        )

        widget.insert(
            "1.0",
            str(texto),
        )

        widget.configure(
            state="disabled"
        )

    # ========================================================
    # INTERFACE
    # ========================================================

    def _criar_interface(self):

        self.columnconfigure(
            0,
            weight=1,
        )

        self.rowconfigure(
            2,
            weight=1,
        )

        # ----------------------------------------------------
        # CABEÇALHO
        # ----------------------------------------------------

        header = tk.Frame(
            self,
            background=self.COR_FUNDO,
        )

        header.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=12,
            pady=(6, 6),
        )

        header.columnconfigure(
            0,
            weight=1,
        )

        self.lbl_titulo = ttk.Label(
            header,
            text="UNIDADE SOB TESTE (UST)",
            style="PrinterView.Title.TLabel",
        )

        self.lbl_titulo.grid(
            row=0,
            column=0,
            sticky="w",
        )

        self.lbl_estado = tk.Label(
            header,
            text="●  OFFLINE",
            background=self.COR_FUNDO,
            foreground=self.COR_OFFLINE,
            font=("Segoe UI", 10, "bold"),
        )

        self.lbl_estado.grid(
            row=0,
            column=1,
            sticky="e",
        )

        self.lbl_modelo = ttk.Label(
            header,
            text="Impressora",
            style="PrinterView.Model.TLabel",
        )

        self.lbl_modelo.grid(
            row=1,
            column=0,
            sticky="w",
            pady=(3, 0),
        )

        self.lbl_ip = ttk.Label(
            header,
            text="",
            style="PrinterView.Secondary.TLabel",
        )

        self.lbl_ip.grid(
            row=2,
            column=0,
            sticky="w",
            pady=(1, 0),
        )

        # ----------------------------------------------------
        # IDENTIFICAÇÃO
        # ----------------------------------------------------

        identificacao = ttk.LabelFrame(
            self,
            text=" IDENTIFICAÇÃO ",
            padding=8,
            style="PrinterView.TLabelframe",
        )

        identificacao.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=12,
            pady=(0, 8),
        )

        for coluna in range(4):

            identificacao.columnconfigure(
                coluna,
                weight=1,
            )

        self._campo(
            identificacao,
            "Fabricante",
            0,
            0,
        )

        self._campo(
            identificacao,
            "Modelo",
            0,
            1,
        )

        self._campo(
            identificacao,
            "Família",
            0,
            2,
        )

        self._campo(
            identificacao,
            "Tipo",
            0,
            3,
        )

        self._campo(
            identificacao,
            "Serial",
            1,
            0,
            serial=True,
        )

        self._campo(
            identificacao,
            "Firmware",
            1,
            1,
        )

        self._campo(
            identificacao,
            "Contador",
            1,
            2,
        )

        # ----------------------------------------------------
        # ÁREA PRINCIPAL
        # ----------------------------------------------------

        principal = tk.Frame(
            self,
            background=self.COR_FUNDO,
        )

        principal.grid(
            row=2,
            column=0,
            sticky="nsew",
            padx=12,
        )

        principal.columnconfigure(
            0,
            weight=4,
        )

        principal.columnconfigure(
            1,
            weight=1,
        )

        principal.rowconfigure(
            0,
            weight=1,
        )

        # ----------------------------------------------------
        # CONSUMÍVEIS
        # ----------------------------------------------------

        supplies_frame = ttk.LabelFrame(
            principal,
            text=" CONSUMÍVEIS ",
            padding=10,
            style="PrinterView.TLabelframe",
        )

        supplies_frame.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=(0, 6),
        )

        supplies_frame.columnconfigure(
            0,
            weight=1,
        )

        supplies_frame.rowconfigure(
            0,
            weight=1,
        )

        canvas = tk.Canvas(
            supplies_frame,
            highlightthickness=0,
            borderwidth=0,
            background=self.COR_PAINEL,
        )

        scrollbar = ttk.Scrollbar(
            supplies_frame,
            orient="vertical",
            command=canvas.yview,
            style="PrinterView.Vertical.TScrollbar",
        )

        canvas.configure(
            yscrollcommand=scrollbar.set,
        )

        canvas.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        scrollbar.grid(
            row=0,
            column=1,
            sticky="ns",
        )

        self.supplies_container = tk.Frame(
            canvas,
            background=self.COR_PAINEL,
        )

        self.supplies_window = canvas.create_window(
            (0, 0),
            window=self.supplies_container,
            anchor="nw",
        )

        def atualizar_scroll(event=None):

            canvas.configure(
                scrollregion=canvas.bbox("all")
            )

        def ajustar_largura(event):

            canvas.itemconfigure(
                self.supplies_window,
                width=event.width,
            )

        self.supplies_container.bind(
            "<Configure>",
            atualizar_scroll,
        )

        canvas.bind(
            "<Configure>",
            ajustar_largura,
        )

        def mousewheel(event):

            canvas.yview_scroll(
                int(-1 * (event.delta / 120)),
                "units",
            )

        def mousewheel_linux_up(event):

            canvas.yview_scroll(
                -1,
                "units",
            )

        def mousewheel_linux_down(event):

            canvas.yview_scroll(
                1,
                "units",
            )

        def ativar_mousewheel(event):

            canvas.bind_all(
                "<MouseWheel>",
                mousewheel,
            )

            canvas.bind_all(
                "<Button-4>",
                mousewheel_linux_up,
            )

            canvas.bind_all(
                "<Button-5>",
                mousewheel_linux_down,
            )

        def desativar_mousewheel(event):

            canvas.unbind_all(
                "<MouseWheel>"
            )

            canvas.unbind_all(
                "<Button-4>"
            )

            canvas.unbind_all(
                "<Button-5>"
            )

        canvas.bind(
            "<Enter>",
            ativar_mousewheel,
        )

        canvas.bind(
            "<Leave>",
            desativar_mousewheel,
        )

        self.supplies_canvas = canvas

        # ====================================================
        # RELATÓRIOS E AÇÕES
        # ====================================================

        self.reports_frame = ttk.LabelFrame(
            principal,
            text=" RELATÓRIOS E AÇÕES ",
            padding=8,
            style="PrinterView.TLabelframe",
        )

        self.reports_frame.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=(6, 0),
        )

        self.reports_frame.columnconfigure(
            0,
            weight=1,
        )

        # ----------------------------------------------------
        # RELATÓRIO DE ATIVO
        # ----------------------------------------------------

        self.btn_relatorio_ativo = ttk.Button(
            self.reports_frame,
            text="RELATÓRIO DE ATIVO",
            command=self._clicar_relatorio_ativo,
            style="PrinterView.Report.TButton",
        )

        self.btn_relatorio_ativo.grid(
            row=0,
            column=0,
            sticky="ew",
            pady=3,
        )

        # ----------------------------------------------------
        # CONFIGURAÇÃO E SUPRIMENTOS
        # ----------------------------------------------------

        self.btn_config_suprimentos = ttk.Button(
            self.reports_frame,
            text="CONFIG. E SUPRIMENTOS",
            command=self._clicar_configuracao_suprimentos,
            style="PrinterView.Report.TButton",
        )

        self.btn_config_suprimentos.grid(
            row=1,
            column=0,
            sticky="ew",
            pady=3,
        )

        # ----------------------------------------------------
        # ANÁLISE DE UNIDADE DE IMAGEM
        # ----------------------------------------------------

        self.btn_analise_imagem = ttk.Button(
            self.reports_frame,
            text="ANÁLISE UNIDADE IMAGEM",
            command=self._clicar_analise_unidade_imagem,
            style="PrinterView.Report.TButton",
        )

        self.btn_analise_imagem.grid(
            row=2,
            column=0,
            sticky="ew",
            pady=3,
        )

        # ----------------------------------------------------
        # DEMONSTRAÇÃO
        # ----------------------------------------------------

        self.btn_demonstracao = ttk.Button(
            self.reports_frame,
            text="DEMONSTRAÇÃO (F6)",
            command=self._clicar_demonstracao,
            style="PrinterView.Report.TButton",
        )

        self.btn_demonstracao.grid(
            row=3,
            column=0,
            sticky="ew",
            pady=3,
        )

        # ====================================================
        # RELATÓRIO RMA
        # ====================================================

        self.btn_relatorio_rma = ttk.Button(
            self.reports_frame,
            text="RELATÓRIO RMA",
            command=self._clicar_relatorio_rma,
            style="PrinterView.RMA.TButton",
        )

        self.btn_relatorio_rma.grid(
            row=4,
            column=0,
            sticky="ew",
            pady=3,
        )

        # ====================================================
        # PRODUÇÃO DE ETIQUETAS
        # ====================================================

        self.btn_producao_etiqueta = ttk.Button(
            self.reports_frame,
            text="PRODUÇÃO ETIQUETAS",
            command=self._abrir_producao_etiqueta,
            style="PrinterView.Producao.TButton",
        )

        self.btn_producao_etiqueta.grid(
            row=5,
            column=0,
            sticky="ew",
            pady=3,
        )

        # ====================================================
        # ETIQUETA DE DESTINO (TRELLO)
        # ====================================================

        self.btn_etiqueta_destino = ttk.Button(
            self.reports_frame,
            text="ETIQUETA DESTINO",
            command=self._abrir_etiqueta_destino,
            style="PrinterView.Producao.TButton",
        )

        self.btn_etiqueta_destino.grid(
            row=6,
            column=0,
            sticky="ew",
            pady=3,
        )

        # ----------------------------------------------------
        # RODAPÉ
        # ----------------------------------------------------

        footer = tk.Frame(
            self,
            background=self.COR_FUNDO,
        )

        footer.grid(
            row=3,
            column=0,
            sticky="ew",
            padx=12,
            pady=(8, 6),
        )

        footer.columnconfigure(
            0,
            weight=1,
        )

        self.lbl_fontes = tk.Label(
            footer,
            text="",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
            anchor="w",
        )

        self.lbl_fontes.grid(
            row=0,
            column=0,
            sticky="w",
        )

        botoes = tk.Frame(
            footer,
            background=self.COR_FUNDO,
        )

        botoes.grid(
            row=0,
            column=1,
            sticky="e",
        )

        self.btn_voltar = ttk.Button(
            botoes,
            text="Voltar",
            command=self._clicar_voltar,
            style="PrinterView.TButton",
        )

        self.btn_voltar.pack(
            side="left",
            padx=(0, 8),
        )

        self.btn_atualizar = ttk.Button(
            botoes,
            text="Atualizar (F5)",
            command=self._clicar_atualizar,
            style="PrinterView.TButton",
        )

        self.btn_atualizar.pack(
            side="left",
        )

    # ========================================================
    # CAMPO DE IDENTIFICAÇÃO
    # ========================================================

    def _campo(
        self,
        parent,
        titulo,
        row,
        column,
        serial=False,
    ):

        frame = tk.Frame(
            parent,
            background=self.COR_PAINEL_2,
        )

        frame.grid(
            row=row,
            column=column,
            sticky="ew",
            padx=4,
            pady=3,
        )

        frame.columnconfigure(
            0,
            weight=1,
        )

        ttk.Label(
            frame,
            text=titulo,
            style="PrinterView.FieldTitle.TLabel",
        ).grid(
            row=0,
            column=0,
            sticky="w",
        )

        label = self._texto_selecionavel(
            frame,
            "—",
            font=(
                "Segoe UI",
                12 if serial else 11,
                "bold",
            ),
            background=self.COR_PAINEL_2,
        )

        label.grid(
            row=1,
            column=0,
            sticky="ew",
        )

        nomes_atributos = {
            "Fabricante": "fabricante",
            "Modelo": "modelo",
            "Família": "familia",
            "Tipo": "tipo",
            "Serial": "serial",
            "Firmware": "firmware",
            "Contador": "contador",
        }

        atributo = nomes_atributos.get(
            titulo,
            titulo.lower().replace(
                " ",
                "_",
            ),
        )

        setattr(
            self,
            f"campo_{atributo}",
            label,
        )

    # ========================================================
    # NORMALIZAR TIPO DE CONSUMÍVEL
    # ========================================================

    @staticmethod
    def _tipo_consumivel(
        supply,
    ):

        if not isinstance(
            supply,
            dict,
        ):
            return ""

        tipo = supply.get("tipo")

        if tipo:

            texto = str(
                tipo
            ).strip().lower()

            if texto in (
                "toner",
                "cartucho",
                "cartridge",
            ):
                return "toner"

            if texto in (
                "unidade_imagem",
                "unidade imagem",
                "imaging",
                "imaging unit",
                "photoconductor",
                "fotocondutor",
                "drum",
            ):
                return "unidade_imagem"

            if texto in (
                "fusor",
                "fuser",
                "maintenance",
                "maintenance kit",
                "kit manutencao",
                "kit manutenção",
            ):
                return "fusor"

        nome = (
            supply.get("nome")
            or supply.get("name")
            or supply.get("descricao")
            or supply.get("description")
            or ""
        )

        texto = str(
            nome
        ).strip().lower()

        if "maintenance kit" in texto:
            return "fusor"

        if (
            "fusor" in texto
            or "fuser" in texto
        ):
            return "fusor"

        if (
            "toner" in texto
            or "cartucho" in texto
            or "cartridge" in texto
        ):
            return "toner"

        if (
            "unidade de imagem" in texto
            or "imaging unit" in texto
            or "imaging" in texto
            or "photoconductor" in texto
            or "drum" in texto
            or "fotocondutor" in texto
        ):
            return "unidade_imagem"

        return ""

    # ========================================================
    # VALIDAÇÃO DE GARANTIA (NÍVEL >= 50% E ANO ATUAL OU ANTERIOR)
    # ========================================================

    @staticmethod
    def _verificar_garantia(serial, nivel):
        """
        Valida a garantia da unidade de imagem com base em duas regras:
        1. O nível restante deve ser >= 50%.
        2. O ano de fabricação extraído do serial deve ser o ano atual ou o ano anterior
           (ex.: em 2026 aceita serial 25/26; em 2027 aceita serial 26/27).
        """
        if nivel is not None:
            try:
                if float(nivel) < 50:
                    return False
            except (ValueError, TypeError):
                pass

        if not serial:
            return None

        serial_limpo = str(serial).strip().upper()
        if len(serial_limpo) < 5:
            return None

        match = re.search(r'[A-Z]{3}(\d{2})', serial_limpo)
        if not match:
            match = re.search(r'^[A-Z]*(\d{2})', serial_limpo)

        if match:
            try:
                digitos_ano = match.group(1)
                ano_fab = 2000 + int(digitos_ano)
                ano_atual = datetime.now().year
                idade = ano_atual - ano_fab

                if 0 <= idade <= 1:
                    return True
                else:
                    return False
            except (ValueError, TypeError):
                pass

        return None

    # ========================================================
    # ATUALIZAÇÃO DA TELA
    # ========================================================

    def atualizar(
        self,
        device=None,
    ):

        if device is not None:
            self.device = device

        if self.device is None:
            return

        try:

            dados = self.device.to_dict()

        except Exception as erro:

            messagebox.showerror(
                "Printer Assistant",
                (
                    "Não foi possível atualizar "
                    "a ficha da impressora.\n\n"
                    f"{erro}"
                ),
                parent=self,
            )

            return

        if not isinstance(
            dados,
            dict,
        ):
            return

        identificacao = dados.get(
            "identificacao",
            {},
        )

        if not isinstance(
            identificacao,
            dict,
        ):
            identificacao = {}

        conectividade = dados.get(
            "conectividade",
            {},
        )

        if not isinstance(
            conectividade,
            dict,
        ):
            conectividade = {}

        modelo = identificacao.get(
            "modelo",
            "Impressora",
        )

        self.lbl_modelo.config(
            text=str(modelo)
        )

        ip = dados.get(
            "ip",
            "",
        )

        if not ip:

            ip = getattr(
                self.device,
                "ip",
                "",
            )

        self.lbl_ip.config(
            text=str(ip)
        )

        estado = str(
            dados.get(
                "estado",
                "OFFLINE",
            )
        ).upper()

        if estado in (
            "ONLINE",
            "EXCELENTE",
            "OK",
            "READY",
        ):

            self.lbl_estado.config(
                text="●  ONLINE",
                foreground=self.COR_ONLINE,
            )

        elif estado in (
            "ATENÇÃO",
            "ATENCAO",
            "WARNING",
        ):

            self.lbl_estado.config(
                text="●  ATENÇÃO",
                foreground=self.COR_ATENCAO,
            )

        else:

            self.lbl_estado.config(
                text=f"●  {estado}",
                foreground=self.COR_OFFLINE,
            )

        self._definir_texto(
            self.campo_fabricante,
            identificacao.get(
                "fabricante",
                "Desconhecido",
            ),
        )

        self._definir_texto(
            self.campo_modelo,
            identificacao.get(
                "modelo",
                "Desconhecido",
            ),
        )

        self._definir_texto(
            self.campo_familia,
            identificacao.get(
                "familia",
                "",
            ),
        )

        self._definir_texto(
            self.campo_tipo,
            identificacao.get(
                "tipo",
                "",
            ),
        )

        self._definir_texto(
            self.campo_serial,
            identificacao.get(
                "serial",
                "Desconhecido",
            ),
        )

        firmware = identificacao.get(
            "firmware",
            dados.get(
                "firmware",
                "Desconhecido",
            ),
        )

        self._definir_texto(
            self.campo_firmware,
            firmware,
        )

        contador = identificacao.get(
            "contador"
        )

        if contador is None:

            contador_texto = "Desconhecido"

        else:

            try:

                contador_texto = (
                    f"{int(contador):,}"
                    .replace(",", ".")
                )

            except (
                TypeError,
                ValueError,
            ):

                contador_texto = str(
                    contador
                )

        self._definir_texto(
            self.campo_contador,
            contador_texto,
        )

        self._atualizar_supplies(
            dados.get(
                "supplies",
                [],
            )
        )

        fontes = []

        nomes = (
            "pjl",
            "sysdebug",
            "snmp",
            "web",
            "ipp",
        )

        for nome in nomes:

            ativo = conectividade.get(
                nome,
                False,
            )

            simbolo = (
                "●"
                if ativo
                else "○"
            )

            fontes.append(
                f"{nome.upper()} {simbolo}"
            )

        self.lbl_fontes.config(
            text="    ".join(fontes)
        )

    # ========================================================
    # CONSUMÍVEIS
    # ========================================================

    def _atualizar_supplies(
        self,
        supplies,
    ):

        for widget in (
            self.supplies_container.winfo_children()
        ):
            widget.destroy()

        if not supplies:

            tk.Label(
                self.supplies_container,
                text="Nenhum consumível encontrado.",
                background=self.COR_PAINEL,
                foreground=self.COR_TEXTO_SECUNDARIO,
                font=("Segoe UI", 10),
                anchor="w",
            ).pack(
                anchor="w",
                pady=10,
            )

            return

        for numero, supply in enumerate(
            supplies,
            start=1,
        ):

            self._criar_supply_card(
                numero,
                supply,
            )

        self.supplies_container.update_idletasks()

        self.supplies_canvas.configure(
            scrollregion=self.supplies_canvas.bbox(
                "all"
            )
        )

    # ========================================================
    # CARD DE CONSUMÍVEL
    # ========================================================

    def _criar_supply_card(
        self,
        numero,
        supply,
    ):

        if not isinstance(
            supply,
            dict,
        ):
            return

        card = tk.Frame(
            self.supplies_container,
            background=self.COR_PAINEL_2,
            highlightbackground=self.COR_BORDA,
            highlightcolor=self.COR_BORDA,
            highlightthickness=1,
            bd=0,
        )

        card.pack(
            fill="x",
            pady=4,
        )

        card.columnconfigure(
            0,
            weight=1,
        )

        nome = (
            supply.get("nome")
            or supply.get("name")
            or f"Consumível {numero}"
        )

        tipo = self._tipo_consumivel(
            supply
        )

        tipo_texto = self._texto_tipo(
            tipo
        )

        nivel = supply.get(
            "nivel"
        )

        if nivel is None:

            nivel = supply.get(
                "percentual"
            )

        if nivel is None:

            nivel = 0

        try:

            nivel = float(
                nivel
            )

        except (
            TypeError,
            ValueError,
        ):

            nivel = 0

        nivel = max(
            0,
            min(
                100,
                nivel,
            ),
        )

        titulo = str(
            nome
        )

        if (
            tipo_texto
            and tipo_texto.lower()
            not in titulo.lower()
        ):

            titulo = (
                f"{titulo} — {tipo_texto}"
            )

        titulo_widget = (
            self._texto_selecionavel(
                card,
                titulo,
                font=(
                    "Segoe UI",
                    11,
                    "bold",
                ),
                background=self.COR_PAINEL_2,
            )
        )

        titulo_widget.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=10,
            pady=(8, 0),
        )

        percentual = (
            self._texto_selecionavel(
                card,
                f"{nivel:.0f} %",
                font=(
                    "Segoe UI",
                    14,
                    "bold",
                ),
                largura=7,
                background=self.COR_PAINEL_2,
            )
        )

        percentual.grid(
            row=0,
            column=1,
            sticky="e",
            padx=10,
            pady=(8, 0),
        )

        barra = ttk.Progressbar(
            card,
            maximum=100,
            value=nivel,
            style=(
                "PrinterView."
                "Horizontal.TProgressbar"
            ),
        )

        barra.grid(
            row=1,
            column=0,
            columnspan=2,
            sticky="ew",
            padx=10,
            pady=(5, 7),
        )

        capacidade = supply.get(
            "capacidade"
        )

        restante = supply.get(
            "restante"
        )

        consumido = supply.get(
            "consumido"
        )

        detalhes = []

        if capacidade is not None:

            detalhes.append(
                "Capacidade: "
                + self._numero(
                    capacidade
                )
            )

        if restante is not None:

            detalhes.append(
                "Restante: "
                + self._numero(
                    restante
                )
            )

        if consumido is not None:

            detalhes.append(
                "Consumido: "
                + self._numero(
                    consumido
                )
            )

        rotacoes = supply.get("rotacoes") or supply.get("drum_rotations")
        if rotacoes is not None and tipo == "unidade_imagem":
            detalhes.append("Ciclos: " + self._numero(rotacoes))

        condicao = supply.get(
            "condicao"
        )

        if condicao:

            detalhes.append(
                f"Condição: {condicao}"
            )

        if detalhes:

            detalhes_widget = (
                self._texto_selecionavel(
                    card,
                    "    •    ".join(
                        detalhes
                    ),
                    font=(
                        "Segoe UI",
                        9,
                    ),
                    background=(
                        self.COR_PAINEL_2
                    ),
                    foreground=(
                        self.COR_TEXTO_SECUNDARIO
                    ),
                )
            )

            detalhes_widget.grid(
                row=2,
                column=0,
                columnspan=2,
                sticky="ew",
                padx=10,
                pady=(0, 3),
            )

        # ----------------------------------------------------
        # SERIAL
        # ----------------------------------------------------

        if tipo != "fusor":

            serial = (
                supply.get(
                    "numero_serie"
                )
                or supply.get(
                    "serial"
                )
            )

            if serial:

                serial_widget = (
                    self._texto_selecionavel(
                        card,
                        f"Nº série: {serial}",
                        font=(
                            "Segoe UI",
                            9,
                            "bold",
                        ),
                        background=(
                            self.COR_PAINEL_2
                        ),
                    )
                )

                serial_widget.grid(
                    row=3,
                    column=0,
                    columnspan=2,
                    sticky="ew",
                    padx=10,
                    pady=(2, 0),
                )

        # ----------------------------------------------------
        # GARANTIA
        # ----------------------------------------------------

        if tipo == "unidade_imagem":

            serial_unidade = (
                supply.get("numero_serie")
                or supply.get("serial")
                or ""
            )

            garantia = supply.get(
                "garantia"
            )

            res_garantia = self._verificar_garantia(
                serial_unidade, nivel
            )

            if res_garantia is not None:
                garantia = res_garantia

            if garantia is True:

                texto = (
                    "Garantia: POSSÍVEL"
                )

                foreground = (
                    self.COR_ONLINE
                )

            elif garantia is False:

                texto = (
                    "Garantia: NÃO ELEGÍVEL"
                )

                foreground = (
                    self.COR_OFFLINE
                )

            else:

                texto = (
                    "Garantia: N/D"
                )

                foreground = (
                    self.COR_TEXTO_SECUNDARIO
                )

            garantia_widget = (
                self._texto_selecionavel(
                    card,
                    texto,
                    font=(
                        "Segoe UI",
                        9,
                        "bold",
                    ),
                    background=(
                        self.COR_PAINEL_2
                    ),
                    foreground=foreground,
                )
            )

            garantia_widget.grid(
                row=4,
                column=0,
                columnspan=2,
                sticky="ew",
                padx=10,
                pady=(2, 8),
            )

        else:

            spacer = tk.Frame(
                card,
                height=7,
                background=self.COR_PAINEL_2,
            )

            spacer.grid(
                row=4,
                column=0,
                columnspan=2,
                sticky="ew",
            )

    # ========================================================
    # FORMATAÇÃO NUMÉRICA
    # ========================================================

    @staticmethod
    def _numero(
        valor,
    ):

        try:

            return (
                f"{int(valor):,}"
                .replace(",", ".")
            )

        except (
            TypeError,
            ValueError,
        ):

            return str(
                valor
            )

    # ========================================================
    # TEXTO DO TIPO
    # ========================================================

    @staticmethod
    def _texto_tipo(
        tipo,
    ):

        textos = {
            "toner": "Toner",
            "unidade_imagem": (
                "Unidade de imagem"
            ),
            "fusor": "Fusor",
        }

        return textos.get(
            tipo,
            str(tipo),
        )

    # ========================================================
    # REPORT SERVICE
    # ========================================================

    def _criar_report_service(
        self,
    ):

        if self.device is None:

            raise ReportError(
                "Nenhuma impressora está selecionada."
            )

        return ReportService(
            self.device
        )

    # ========================================================
    # CONFIGURAÇÃO E SUPRIMENTOS (DIRETO VIA reports.configuracao_suprimentos)
    # ========================================================

    def _clicar_configuracao_suprimentos(self):
        if self.device is None:
            messagebox.showerror(
                "Configuração e Suprimentos",
                "Nenhuma impressora está selecionada.",
                parent=self,
            )
            return

        try:
            from reports.configuracao_suprimentos import (
                preparar_relatorio_configuracao,
                imprimir_relatorio_configuracao,
                digitalizar_relatorio_configuracao,
            )
        except ImportError as erro:
            messagebox.showerror(
                "Configuração e Suprimentos",
                f"Módulo reports.configuracao_suprimentos não encontrado:\n{erro}",
                parent=self,
            )
            return

        marcas_selecionadas = {"cartucho": "GLOBAL", "unidade_imagem": "LEXMARK"}

        class _MarcasReceiver:
            def definir_marcas_suprimentos(self, m_cart, m_unid):
                marcas_selecionadas["cartucho"] = m_cart
                marcas_selecionadas["unidade_imagem"] = m_unid

        def continuar_geracao():
            try:
                m_cart = marcas_selecionadas["cartucho"]
                m_unid = marcas_selecionadas["unidade_imagem"]

                resultado = preparar_relatorio_configuracao(
                    self.device,
                    marca_cartucho=m_cart,
                    marca_unidade_imagem=m_unid,
                )
                texto = resultado.get("texto", "") if isinstance(resultado, dict) else str(resultado)

                def imprimir():
                    imprimir_relatorio_configuracao(
                        self.device,
                        marca_cartucho=m_cart,
                        marca_unidade_imagem=m_unid,
                    )

                def digitalizar():
                    retorno = digitalizar_relatorio_configuracao(
                        self.device,
                        marca_cartucho=m_cart,
                        marca_unidade_imagem=m_unid,
                    )
                    caminho = retorno.get("arquivo") if isinstance(retorno, dict) else str(retorno)
                    if caminho:
                        modelo_dev = ""
                        serial_dev = ""
                        try:
                            dados_dev = self.device.to_dict() if hasattr(self.device, "to_dict") else {}
                            ident_dev = dados_dev.get("identificacao", {}) or {}
                            modelo_dev = str(ident_dev.get("modelo") or "").strip()
                            serial_dev = str(ident_dev.get("serial") or "").strip()
                            if modelo_dev.lower() in ("desconhecido", "none"):
                                modelo_dev = ""
                            if serial_dev.lower() in ("desconhecido", "none"):
                                serial_dev = ""
                        except Exception:
                            pass

                        try:
                            from core.trello_client import registrar_pdf_config_sessao
                            from interface.trello_anexo_dialog import mostrar_confirmacao_digitalizacao_config
                            registrar_pdf_config_sessao(serial_dev, modelo_dev, caminho)
                            mostrar_confirmacao_digitalizacao_config(
                                self,
                                caminho_pdf=caminho,
                                modelo=modelo_dev,
                                serial=serial_dev,
                            )
                        except Exception:
                            messagebox.showinfo(
                                "Configuração e Suprimentos",
                                f"Relatório digital gerado com sucesso.\n\nArquivo:\n{caminho}",
                                parent=self,
                            )

                self._escolher_acao_relatorio(
                    "CONFIGURAÇÃO E SUPRIMENTOS",
                    texto=texto,
                    imprimir_callback=imprimir,
                    digitalizar_callback=digitalizar,
                )
            except Exception as erro:
                messagebox.showerror("Configuração e Suprimentos", f"Erro ao gerar:\n{erro}", parent=self)

        self._solicitar_marcas_suprimentos(_MarcasReceiver(), continuar_geracao)

    _clicar_relatorio_configuracao = _clicar_configuracao_suprimentos

    # ========================================================
    # ANÁLISE DE UNIDADE DE IMAGEM (DIRETO VIA reports.analise_unidade_imagem)
    # ========================================================

    def _clicar_analise_unidade_imagem(self):
        if self.device is None:
            messagebox.showerror(
                "Análise de Unidade de Imagem",
                "Nenhuma impressora está selecionada.",
                parent=self,
            )
            return

        # Canon imageRUNNER utiliza sistema de cartucho integrado (T06 All-in-One)
        fab = getattr(self.device, "identificacao", {}).get("fabricante", "")
        if str(fab).strip().lower() == "canon":
            messagebox.showinfo(
                "Análise de Unidade de Imagem",
                "O equipamento Canon utiliza sistema de cartucho de toner integrado (T06 All-in-One).\n\n"
                "Não há fotocondutor / unidade de imagem avulso para análise individual.",
                parent=self,
            )
            return

        try:
            from reports.analise_unidade_imagem import (
                preparar_analise_unidade,
                imprimir_analise_unidade,
                digitalizar_analise_unidade,
            )

            resultado = preparar_analise_unidade(self.device)
            texto = resultado.get("texto", "") if isinstance(resultado, dict) else str(resultado)

            def imprimir():
                imprimir_analise_unidade(self.device)

            def digitalizar():
                retorno = digitalizar_analise_unidade(self.device)
                caminho = retorno.get("arquivo") if isinstance(retorno, dict) else str(retorno)
                if caminho:
                    messagebox.showinfo(
                        "Análise de Unidade de Imagem",
                        f"Relatório digital gerado com sucesso.\n\nArquivo:\n{caminho}",
                        parent=self,
                    )

            self._escolher_acao_relatorio(
                "ANÁLISE DE UNIDADE DE IMAGEM",
                texto=texto,
                imprimir_callback=imprimir,
                digitalizar_callback=digitalizar,
            )
        except Exception as erro:
            messagebox.showerror("Análise de Unidade de Imagem", f"Erro ao processar:\n{erro}", parent=self)

    _clicar_analise_unidade = _clicar_analise_unidade_imagem

    # ========================================================
    # ESCOLHA DA AÇÃO DO RELATÓRIO
    # ========================================================

    def _escolher_acao_relatorio(
        self,
        titulo,
        texto=None,
        imprimir_callback=None,
        digitalizar_callback=None,
    ):
        """
        Abre a janela de ações do relatório.

        A opção DIGITALIZAR é opcional.

        Quando fornecida, ela NÃO faz nova coleta.
        O callback recebido é responsável por gerar o
        documento digital a partir dos dados já preparados.
        """

        dialogo = tk.Toplevel(
            self.winfo_toplevel()
        )

        dialogo.title(
            titulo
        )

        if digitalizar_callback:

            dialogo.geometry(
                "520x210"
            )

            dialogo.minsize(
                480,
                190,
            )

        else:

            dialogo.geometry(
                "420x210"
            )

            dialogo.minsize(
                380,
                190,
            )

        dialogo.resizable(
            False,
            False,
        )

        from interface.window_utils import configurar_modal
        configurar_modal(dialogo, self, modal=True)

        dialogo.configure(
            background=self.COR_FUNDO
        )

        frame = tk.Frame(
            dialogo,
            background=self.COR_FUNDO,
            padx=25,
            pady=22,
        )

        frame.pack(
            fill="both",
            expand=True,
        )

        tk.Label(
            frame,
            text=titulo,
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 13, "bold"),
            anchor="w",
        ).pack(
            anchor="w",
            pady=(0, 10),
        )

        tk.Label(
            frame,
            text=(
                "O que deseja fazer com este relatório?"
            ),
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(
            anchor="w",
            pady=(0, 20),
        )

        resultado = {
            "acao": None,
        }

        botoes = tk.Frame(
            frame,
            background=self.COR_FUNDO,
        )

        botoes.pack(
            fill="x",
            side="bottom",
        )

        def escolher(
            acao
        ):

            resultado["acao"] = acao

            dialogo.destroy()

        ttk.Button(
            botoes,
            text="CANCELAR",
            command=lambda: escolher(
                None
            ),
            style="PrinterView.TButton",
        ).pack(
            side="left",
        )

        if imprimir_callback:

            ttk.Button(
                botoes,
                text="IMPRIMIR",
                command=lambda: escolher(
                    "imprimir"
                ),
                style="PrinterView.Report.TButton",
            ).pack(
                side="right",
            )

        if digitalizar_callback:

            ttk.Button(
                botoes,
                text="DIGITALIZAR",
                command=lambda: escolher(
                    "digitalizar"
                ),
                style="PrinterView.Report.TButton",
            ).pack(
                side="right",
                padx=(8, 0),
            )

        if texto is not None:

            ttk.Button(
                botoes,
                text="VISUALIZAR",
                command=lambda: escolher(
                    "visualizar"
                ),
                style="PrinterView.Report.TButton",
            ).pack(
                side="right",
                padx=(8, 0),
            )

        self.wait_window(
            dialogo
        )

        acao = resultado[
            "acao"
        ]

        if acao == "visualizar":

            if texto is not None:

                self._abrir_preview(
                    titulo,
                    texto,
                    imprimir_callback,
                )

        elif acao == "digitalizar":

            if digitalizar_callback:

                try:

                    digitalizar_callback()

                except ReportError as erro:

                    messagebox.showerror(
                        "Digitalização",
                        str(erro),
                        parent=self,
                    )

                except Exception as erro:

                    messagebox.showerror(
                        "Digitalização",
                        (
                            "Não foi possível gerar "
                            "o relatório digital.\n\n"
                            f"{erro}"
                        ),
                        parent=self,
                    )

        elif acao == "imprimir":

            if imprimir_callback:

                try:

                    imprimir_callback()

                except ReportError as erro:

                    messagebox.showerror(
                        "Impressão",
                        str(erro),
                        parent=self,
                    )

                except Exception as erro:

                    messagebox.showerror(
                        "Impressão",
                        (
                            "Não foi possível imprimir "
                            "o relatório.\n\n"
                            f"{erro}"
                        ),
                        parent=self,
                    )

        return acao

    # ========================================================
    # PREVIEW
    # ========================================================

    def _abrir_preview(
        self,
        titulo,
        texto,
        imprimir_callback=None,
    ):

        preview = tk.Toplevel(
            self.winfo_toplevel()
        )

        preview.title(
            f"Visualização — {titulo}"
        )

        preview.geometry(
            "900x700"
        )

        preview.minsize(
            700,
            500,
        )

        from interface.window_utils import configurar_modal
        configurar_modal(preview, self, modal=False)

        preview.configure(
            background=self.COR_FUNDO
        )

        preview.columnconfigure(
            0,
            weight=1,
        )

        preview.rowconfigure(
            1,
            weight=1,
        )

        header = tk.Frame(
            preview,
            background=self.COR_FUNDO,
        )

        header.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=20,
            pady=15,
        )

        header.columnconfigure(
            0,
            weight=1,
        )

        tk.Label(
            header,
            text=titulo,
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 16, "bold"),
            anchor="w",
        ).grid(
            row=0,
            column=0,
            sticky="w",
        )

        tk.Label(
            header,
            text="Visualização do relatório",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
            anchor="w",
        ).grid(
            row=1,
            column=0,
            sticky="w",
            pady=(3, 0),
        )

        corpo = tk.Frame(
            preview,
            background=self.COR_PAINEL,
            highlightbackground=self.COR_BORDA,
            highlightthickness=1,
        )

        corpo.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=20,
            pady=(0, 10),
        )

        corpo.columnconfigure(
            0,
            weight=1,
        )

        corpo.rowconfigure(
            0,
            weight=1,
        )

        texto_widget = tk.Text(
            corpo,
            wrap="none",
            font=("Consolas", 10),
            background=self.COR_PAINEL,
            foreground=self.COR_TEXTO,
            insertbackground=self.COR_TEXTO,
            selectbackground=self.COR_SELECAO,
            selectforeground="#ffffff",
            relief="flat",
            borderwidth=0,
            padx=15,
            pady=15,
            undo=False,
        )

        texto_widget.insert(
            "1.0",
            str(texto),
        )

        texto_widget.configure(
            state="disabled"
        )

        scrollbar_vertical = ttk.Scrollbar(
            corpo,
            orient="vertical",
            command=texto_widget.yview,
            style="PrinterView.Vertical.TScrollbar",
        )

        scrollbar_horizontal = ttk.Scrollbar(
            corpo,
            orient="horizontal",
            command=texto_widget.xview,
        )

        texto_widget.configure(
            yscrollcommand=scrollbar_vertical.set,
            xscrollcommand=scrollbar_horizontal.set,
        )

        texto_widget.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        scrollbar_vertical.grid(
            row=0,
            column=1,
            sticky="ns",
        )

        scrollbar_horizontal.grid(
            row=1,
            column=0,
            sticky="ew",
        )

        footer = tk.Frame(
            preview,
            background=self.COR_FUNDO,
        )

        footer.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=20,
            pady=(0, 18),
        )

        footer.columnconfigure(
            0,
            weight=1,
        )

        tk.Label(
            footer,
            text=(
                "O conteúdo acima será utilizado "
                "como referência para a impressão."
            ),
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
            anchor="w",
        ).grid(
            row=0,
            column=0,
            sticky="w",
        )

        botoes = tk.Frame(
            footer,
            background=self.COR_FUNDO,
        )

        botoes.grid(
            row=0,
            column=1,
            sticky="e",
        )

        ttk.Button(
            botoes,
            text="FECHAR",
            command=preview.destroy,
            style="PrinterView.TButton",
        ).pack(
            side="left",
            padx=(0, 8),
        )

        if imprimir_callback:

            ttk.Button(
                botoes,
                text="IMPRIMIR",
                command=lambda: (
                    self._imprimir_do_preview(
                        preview,
                        imprimir_callback,
                    )
                ),
                style="PrinterView.Report.TButton",
            ).pack(
                side="left",
            )

        preview.focus_set()

    # ========================================================
    # IMPRIMIR A PARTIR DO PREVIEW
    # ========================================================

    def _imprimir_do_preview(
        self,
        preview,
        imprimir_callback,
    ):

        try:

            imprimir_callback()

            preview.destroy()

        except Exception as erro:

            messagebox.showerror(
                "Impressão",
                (
                    "Não foi possível imprimir "
                    "o relatório.\n\n"
                    f"{erro}"
                ),
                parent=preview,
            )

    # ========================================================
    # RELATÓRIO DE ATIVO
    # ========================================================

    def _clicar_relatorio_ativo(
        self,
    ):
        try:
            service = (
                self._criar_report_service()
            )

            resultado = (
                service.preparar_ativo()
                if hasattr(
                    service,
                    "preparar_ativo",
                )
                else None
            )

            if resultado is None:
                raise ReportError("Não foi possível preparar o Relatório de Ativo.")

            self._abrir_modal_relatorio_ativo(service, resultado)

        except ReportError as erro:

            messagebox.showerror(
                "Relatório de Ativo",
                str(erro),
                parent=self,
            )

        except Exception as erro:

            messagebox.showerror(
                "Relatório de Ativo",
                (
                    "Ocorreu um erro ao processar "
                    "o Relatório de Ativo.\n\n"
                    f"{erro}"
                ),
                parent=self,
            )

    def _abrir_modal_relatorio_ativo(self, service, resultado_inicial):
        """
        Janela modal interativa para o Relatório de Ativo.
        Permite ao técnico definir se a máquina acompanha Toner e Unidade de Imagem
        com atualização em tempo real do texto e envio para a TSC.
        """
        modal = tk.Toplevel(self.winfo_toplevel())
        modal.title("Relatório de Ativo — Etiqueta Patrimonial (TSC 100x150mm)")
        modal.geometry("720x720")
        modal.minsize(620, 600)
        modal.configure(background=self.COR_FUNDO)
        from interface.window_utils import configurar_modal
        configurar_modal(modal, self, modal=True)

        modal.columnconfigure(0, weight=1)
        modal.rowconfigure(2, weight=1)

        # Cabeçalho
        header = tk.Frame(modal, background=self.COR_FUNDO)
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(18, 10))

        tk.Label(
            header,
            text="🏷️ RELATÓRIO DE ATIVO PATRIMONIAL",
            background=self.COR_FUNDO,
            foreground=self.COR_DESTAQUE,
            font=("Segoe UI", 12, "bold"),
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            header,
            text="Etiqueta patrimonial para impressora térmica TSC (100x150mm) • Composição de suprimentos e data de emissão.",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        # Painel de Seleção de Suprimentos
        card_sup = tk.Frame(
            modal,
            background=self.COR_PAINEL,
            highlightbackground=self.COR_BORDA,
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        card_sup.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 10))
        card_sup.columnconfigure(0, weight=1)
        card_sup.columnconfigure(1, weight=1)

        tk.Label(
            card_sup,
            text="📦 Composição de Suprimentos no Envio do Equipamento:",
            background=self.COR_PAINEL,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        var_toner = tk.BooleanVar(value=resultado_inicial.get("toner_presente", True))
        var_unidade = tk.BooleanVar(value=resultado_inicial.get("unidade_presente", True))
        var_sem_suprimentos = tk.BooleanVar(value=not (var_toner.get() or var_unidade.get()))

        texto_cache = resultado_inicial.get("texto", "")

        def recalcular_preview():
            nonlocal texto_cache
            res = service.preparar_ativo(
                toner_presente=var_toner.get(),
                unidade_presente=var_unidade.get(),
            )
            texto_cache = res.get("texto", "")
            txt_preview.configure(state="normal")
            txt_preview.delete("1.0", tk.END)
            txt_preview.insert("1.0", texto_cache)
            txt_preview.configure(state="disabled")

        def ao_mudar_sem_suprimentos():
            if var_sem_suprimentos.get():
                var_toner.set(False)
                var_unidade.set(False)
                chk_toner.config(state="disabled")
                chk_unidade.config(state="disabled")
            else:
                chk_toner.config(state="normal")
                chk_unidade.config(state="normal")
                var_toner.set(True)
                var_unidade.set(True)
            recalcular_preview()

        def ao_mudar_item():
            if var_toner.get() or var_unidade.get():
                var_sem_suprimentos.set(False)
            else:
                var_sem_suprimentos.set(True)
            recalcular_preview()

        chk_toner = ttk.Checkbutton(
            card_sup,
            text="Acompanha Cartucho de Toner",
            variable=var_toner,
            command=ao_mudar_item,
        )
        chk_toner.grid(row=1, column=0, sticky="w", pady=2)

        chk_unidade = ttk.Checkbutton(
            card_sup,
            text="Acompanha Unidade de Imagem",
            variable=var_unidade,
            command=ao_mudar_item,
        )
        chk_unidade.grid(row=1, column=1, sticky="w", pady=2)

        chk_sem_sup = ttk.Checkbutton(
            card_sup,
            text="📦 Máquina sem suprimentos (expedida SEM Toner e SEM Unidade)",
            variable=var_sem_suprimentos,
            command=ao_mudar_sem_suprimentos,
        )
        chk_sem_sup.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 2))

        if var_sem_suprimentos.get():
            chk_toner.config(state="disabled")
            chk_unidade.config(state="disabled")

        # Área de Preview
        corpo = tk.Frame(
            modal,
            background=self.COR_PAINEL,
            highlightbackground=self.COR_BORDA,
            highlightthickness=1,
        )
        corpo.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 10))
        corpo.columnconfigure(0, weight=1)
        corpo.rowconfigure(0, weight=1)

        txt_preview = tk.Text(
            corpo,
            wrap="none",
            font=("Consolas", 10),
            background=self.COR_PAINEL,
            foreground=self.COR_TEXTO,
            insertbackground=self.COR_TEXTO,
            selectbackground=self.COR_SELECAO,
            selectforeground="#ffffff",
            relief="flat",
            borderwidth=0,
            padx=14,
            pady=14,
        )
        txt_preview.insert("1.0", texto_cache)
        txt_preview.configure(state="disabled")
        txt_preview.grid(row=0, column=0, sticky="nsew")

        scroll_v = ttk.Scrollbar(corpo, orient="vertical", command=txt_preview.yview)
        scroll_v.grid(row=0, column=1, sticky="ns")
        txt_preview.configure(yscrollcommand=scroll_v.set)

        # Rodapé
        footer = tk.Frame(modal, background=self.COR_FUNDO)
        footer.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 16))
        footer.columnconfigure(0, weight=1)

        tk.Label(
            footer,
            text="Destino: Impressora de Etiquetas TSC (Porta 9100)",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        botoes = tk.Frame(footer, background=self.COR_FUNDO)
        botoes.grid(row=0, column=1, sticky="e")

        def acao_imprimir():
            try:
                retorno = service.imprimir_ativo(
                    toner_presente=var_toner.get(),
                    unidade_presente=var_unidade.get(),
                )
                destino = retorno.get("destino", "TSC") if isinstance(retorno, dict) else "TSC"
                modal.destroy()
                messagebox.showinfo(
                    "Etiqueta Impressa",
                    f"Etiqueta de Ativo enviada para {destino} com sucesso!",
                    parent=self,
                )
            except Exception as erro_imp:
                messagebox.showerror(
                    "Erro de Impressão",
                    f"Não foi possível enviar para a TSC:\n\n{erro_imp}",
                    parent=modal,
                )

        ttk.Button(
            botoes,
            text="FECHAR",
            command=modal.destroy,
            style="PrinterView.TButton",
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            botoes,
            text="🖨️ IMPRIMIR NA TSC",
            command=acao_imprimir,
            style="PrinterView.Report.TButton",
        ).pack(side="left")

    # ========================================================
    # DEMONSTRAÇÃO (VIA RAW 9100 E PCL)
    # ========================================================

    def _clicar_demonstracao(self):
        if str(self.btn_demonstracao.cget("state")) == "disabled":
            return
        self.btn_demonstracao.config(text="Enviando...", state="disabled")
        self.update_idletasks()

        def tarefa_demo():
            try:
                from reports.demonstracao import imprimir_relatorio_demonstracao
                
                imprimir_relatorio_demonstracao(
                    device=self.device,
                )
                
                def sucesso():
                    messagebox.showinfo(
                        "Demonstração", 
                        "Página de demonstração enviada para a impressora com sucesso!", 
                        parent=self
                    )
                    self.btn_demonstracao.config(text="DEMONSTRAÇÃO (F6)", state="normal")
                
                if self.winfo_exists():
                    self.after(0, sucesso)

            except Exception as e:
                def erro(e=e):
                    messagebox.showerror(
                        "Erro", 
                        f"Falha ao enviar a demonstração para a impressora:\n\n{e}", 
                        parent=self
                    )
                    self.btn_demonstracao.config(text="DEMONSTRAÇÃO (F6)", state="normal")
                
                if self.winfo_exists():
                    self.after(0, erro)

        threading.Thread(target=tarefa_demo, daemon=True).start()

    # ========================================================
    # ETIQUETA DE DESTINO (TRELLO)
    # ========================================================

    def _abrir_etiqueta_destino(self):
        from interface.destino_dialog import DestinoDialog

        modelo = ""
        serial = ""
        if self.device is not None:
            try:
                dados = self.device.to_dict() if hasattr(self.device, "to_dict") else {}
                ident = dados.get("identificacao", {}) or {}
                modelo = str(ident.get("modelo") or "").strip()
                serial = str(ident.get("serial") or "").strip()
                if modelo.lower() in ("desconhecido", "none"):
                    modelo = ""
                if serial.lower() in ("desconhecido", "none"):
                    serial = ""
            except Exception:
                modelo = ""
                serial = ""

        DestinoDialog(self, modelo_inicial=modelo, serial_inicial=serial)

    # ========================================================
    # ATUALIZAR
    # ========================================================

    def _clicar_atualizar(
        self,
    ):

        if self.on_refresh:
            self.on_refresh()

        else:
            self.atualizar()

    # ========================================================
    # VOLTAR
    # ========================================================

    def _clicar_voltar(
        self,
    ):

        if self.on_back:
            self.on_back()