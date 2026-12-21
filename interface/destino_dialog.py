"""
============================================================
PRINTER ASSISTANT - JANELA ETIQUETA DE DESTINO (TRELLO -> TSC)
============================================================
Permite:
  - Buscar cartões direto do quadro Trello via API oficial;
  - Importar arquivo .json exportado do Trello (ou colar JSON);
  - Filtrar por lista do quadro e pesquisar por chamado/cliente/cidade;
  - Visualizar a prévia real (WYSIWYG) da etiqueta 150 x 100 mm;
  - Editar livremente Operação, Cliente, Destino, Chamado e Equipamento;
  - Imprimir diretamente na TSC (Etiqueta Grande) em 1 ou mais cópias;
  - Calibrar o GAP da TSC sem precisar abrir o BarTender.
============================================================
"""

from __future__ import annotations

from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List, Optional

from PIL import Image, ImageTk

from core.config import carregar_config, obter_gap_mm, resolver_ip
from core.trello_client import (
    TrelloError,
    anexar_arquivo_cartao_trello,
    buscar_quadro_trello_api,
    carregar_arquivo_json_trello,
    foi_pdf_anexado_sessao,
    localizar_ultimo_pdf_config,
    marcar_pdf_anexado_sessao,
    montar_comentario_anexo_config,
    obter_cartao_sessao,
    obter_pdf_config_sessao,
    parsear_json_trello,
    registrar_cartao_sessao,
)
from core.tsc_printer import PORTA_PADRAO_TSC, calibrar_gap_perfil
from interface.theme import (
    COR_BORDA,
    COR_DESTAQUE,
    COR_ENTRADA,
    COR_FUNDO,
    COR_PAINEL,
    COR_PAINEL_2,
    COR_TEXTO,
    COR_TEXTO_SECUNDARIO,
    aplicar_tema_janela,
)
from interface.window_utils import configurar_modal
from reports.etiqueta_destino import (
    EtiquetaDestinoError,
    imprimir_etiqueta_destino,
    renderizar_imagem_destino,
)


OPERACOES_SUGERIDAS = [
    "SUBSTITUIÇÃO",
    "ADIÇÃO",
    "LOCAÇÃO",
    "RETORNO",
    "INSTALAÇÃO",
    "BACKUP",
    "MANUTENÇÃO",
    "EXPEDIÇÃO",
]


class DestinoDialog(tk.Toplevel):
    """Janela de criação e impressão de Etiqueta de Destino (150x100mm)."""

    def __init__(self, parent, modelo_inicial: str = "", serial_inicial: str = ""):
        super().__init__(parent)
        self.title("Etiqueta de Destino (150 × 100 mm) — Trello")
        self.geometry("1160x760")
        self.minsize(980, 660)
        aplicar_tema_janela(self)

        self._modelo_inicial = str(modelo_inicial or "").strip()
        self._serial_inicial = str(serial_inicial or "").strip()
        self._cartoes_todos: List[Dict[str, Any]] = []
        self._cartoes_filtrados: List[Dict[str, Any]] = []
        self._listas_disponiveis: List[str] = []
        self._cartao_selecionado: Optional[Dict[str, Any]] = None
        self._pdf_config_atual: Optional[Path] = obter_pdf_config_sessao(self._serial_inicial)
        self._anexando_pdf = False
        self._preview_photo: Optional[ImageTk.PhotoImage] = None
        self._preview_job = None
        self._carregando_trello = False

        configurar_modal(self, parent, modal=False)
        self._criar_interface()
        self.bind("<F5>", lambda e: (self._buscar_trello_api(), "break")[1])
        self._atualizar_label_impressora()
        self._atualizar_painel_anexo_pdf()
        self._agendar_previa()

        # Busca em background o PDF mais recente da máquina na pasta oficial caso ainda não esteja em sessão
        if self._serial_inicial and self._pdf_config_atual is None:
            self._procurar_pdf_em_background()

        # Se API Key + Token já estiverem configurados, carrega o quadro automaticamente
        cfg = carregar_config()
        if cfg.get("trello_api_key") and cfg.get("trello_token") and cfg.get("trello_board_id"):
            self.after(200, self._buscar_trello_api)
        else:
            self._set_status_trello(
                "Configure em ⚙ Config. Trello ou use 📂 Importar JSON (ou digite manualmente).",
                cor="#f59e0b",
            )

    # ========================================================
    # INTERFACE
    # ========================================================

    def _criar_interface(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # ----------------------------------------------------
        # TOPO
        # ----------------------------------------------------
        topo = ttk.Frame(self, padding=(16, 12, 16, 8))
        topo.grid(row=0, column=0, sticky="ew")
        topo.columnconfigure(0, weight=1)

        titulo_frame = ttk.Frame(topo)
        titulo_frame.grid(row=0, column=0, sticky="w")

        ttk.Label(
            titulo_frame,
            text="Etiqueta de Destino  (150 × 100 mm)",
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w")

        self.lbl_status_trello = ttk.Label(
            titulo_frame,
            text="Pronto.",
            style="Secondary.TLabel",
            font=("Segoe UI", 9),
        )
        self.lbl_status_trello.pack(anchor="w", pady=(2, 0))

        botoes_topo = ttk.Frame(topo)
        botoes_topo.grid(row=0, column=1, sticky="e")

        self.btn_buscar_api = ttk.Button(
            botoes_topo,
            text="🔄 Buscar Trello (API)",
            command=self._buscar_trello_api,
            style="Accent.TButton",
        )
        self.btn_buscar_api.pack(side="left", padx=(0, 6))

        ttk.Button(
            botoes_topo,
            text="📂 Importar JSON",
            command=self._importar_json_arquivo,
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            botoes_topo,
            text="📋 Colar JSON",
            command=self._colar_json_dialog,
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            botoes_topo,
            text="⚙ Config. Trello",
            command=self._abrir_config_trello,
        ).pack(side="left")

        # ----------------------------------------------------
        # CORPO PRINCIPAL (2 COLUNAS)
        # ----------------------------------------------------
        corpo = ttk.Frame(self, padding=(16, 0, 16, 12))
        corpo.grid(row=1, column=0, sticky="nsew")
        corpo.columnconfigure(0, weight=11)
        corpo.columnconfigure(1, weight=10)
        corpo.rowconfigure(0, weight=1)

        self._criar_painel_trello(corpo)
        self._criar_painel_etiqueta(corpo)

    def _criar_painel_trello(self, parent):
        esq = ttk.LabelFrame(parent, text=" 1. Chamados do Trello ", padding=10)
        esq.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        esq.columnconfigure(0, weight=1)
        esq.rowconfigure(1, weight=1)

        # Barra de filtros
        filtros = ttk.Frame(esq)
        filtros.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        filtros.columnconfigure(1, weight=1)
        filtros.columnconfigure(3, weight=1)

        ttk.Label(filtros, text="Lista:").grid(row=0, column=0, sticky="w", padx=(0, 5))
        self.var_lista = tk.StringVar(value="Todas as listas")
        self.combo_lista = ttk.Combobox(
            filtros,
            textvariable=self.var_lista,
            values=["Todas as listas"],
            state="readonly",
        )
        self.combo_lista.grid(row=0, column=1, sticky="ew", padx=(0, 10))
        self.combo_lista.bind("<<ComboboxSelected>>", lambda e: self._aplicar_filtros())

        ttk.Label(filtros, text="Buscar:").grid(row=0, column=2, sticky="w", padx=(0, 5))
        self.var_busca = tk.StringVar(value="")
        self.entry_busca = ttk.Entry(filtros, textvariable=self.var_busca)
        self.entry_busca.grid(row=0, column=3, sticky="ew")
        self.entry_busca.bind("<KeyRelease>", lambda e: self._aplicar_filtros())

        # Tabela de cartões
        tabela_wrap = ttk.Frame(esq)
        tabela_wrap.grid(row=1, column=0, sticky="nsew")
        tabela_wrap.columnconfigure(0, weight=1)
        tabela_wrap.rowconfigure(0, weight=1)

        colunas = ("chamado", "cliente", "destino", "equipamento", "lista")
        self.tree = ttk.Treeview(
            tabela_wrap,
            columns=colunas,
            show="headings",
            selectmode="browse",
        )
        self.tree.heading("chamado", text="Chamado")
        self.tree.heading("cliente", text="Cliente")
        self.tree.heading("destino", text="Destino / Agência")
        self.tree.heading("equipamento", text="Equip.")
        self.tree.heading("lista", text="Lista")

        self.tree.column("chamado", width=78, minwidth=68, anchor="center")
        self.tree.column("cliente", width=155, minwidth=110, anchor="w")
        self.tree.column("destino", width=155, minwidth=110, anchor="w")
        self.tree.column("equipamento", width=72, minwidth=60, anchor="center")
        self.tree.column("lista", width=130, minwidth=90, anchor="w")

        sb_y = ttk.Scrollbar(tabela_wrap, orient="vertical", command=self.tree.yview)
        sb_x = ttk.Scrollbar(tabela_wrap, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        sb_y.grid(row=0, column=1, sticky="ns")
        sb_x.grid(row=1, column=0, sticky="ew")

        self.tree.bind("<<TreeviewSelect>>", self._ao_selecionar_cartao)

        # Caixa de detalhes do cartão selecionado
        detalhes_frame = ttk.LabelFrame(esq, text=" Detalhes do Cartão Selecionado ", padding=8)
        detalhes_frame.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        detalhes_frame.columnconfigure(0, weight=1)

        self.txt_detalhes = tk.Text(
            detalhes_frame,
            height=5,
            wrap="word",
            background=COR_ENTRADA,
            foreground=COR_TEXTO,
            relief="flat",
            borderwidth=0,
            font=("Segoe UI", 9),
            padx=6,
            pady=4,
        )
        self.txt_detalhes.grid(row=0, column=0, sticky="ew")
        self.txt_detalhes.insert("1.0", "Selecione um cartão acima para preencher a etiqueta automaticamente.")
        self.txt_detalhes.configure(state="disabled")

        # Barra de anexo do PDF de Config. e Suprimentos no cartão selecionado
        anexo_frame = ttk.LabelFrame(esq, text=" Relatório Config. e Suprimentos (PDF → Trello) ", padding=8)
        anexo_frame.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        anexo_frame.columnconfigure(0, weight=1)

        self.lbl_pdf_anexo = ttk.Label(
            anexo_frame,
            text="Nenhum PDF digitalizado selecionado.",
            style="Secondary.TLabel",
            font=("Segoe UI", 8),
        )
        self.lbl_pdf_anexo.grid(row=0, column=0, sticky="w", padx=(0, 8))

        anexo_btns = ttk.Frame(anexo_frame)
        anexo_btns.grid(row=0, column=1, sticky="e")

        self.btn_escolher_pdf = ttk.Button(
            anexo_btns,
            text="📂 PDF",
            width=7,
            command=self._escolher_pdf_manual,
        )
        self.btn_escolher_pdf.pack(side="left", padx=(0, 6))

        self.btn_anexar_pdf = ttk.Button(
            anexo_btns,
            text="📎 Anexar PDF no Cartão",
            command=self._anexar_pdf_no_cartao,
            state="disabled",
        )
        self.btn_anexar_pdf.pack(side="left")

    def _criar_painel_etiqueta(self, parent):
        dir_frame = ttk.LabelFrame(parent, text=" 2. Prévia & Edição da Etiqueta (150 × 100 mm) ", padding=10)
        dir_frame.grid(row=0, column=1, sticky="nsew")
        dir_frame.columnconfigure(0, weight=1)

        # Prévia visual (450 x 300 -> proporção exata 150 x 100 mm)
        preview_moldura = tk.Frame(
            dir_frame,
            background="#22272e",
            highlightbackground=COR_BORDA,
            highlightthickness=1,
            padx=10,
            pady=10,
        )
        preview_moldura.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        preview_moldura.columnconfigure(0, weight=1)

        self.lbl_preview = tk.Label(
            preview_moldura,
            background="#ffffff",
            relief="solid",
            borderwidth=1,
        )
        self.lbl_preview.grid(row=0, column=0)

        # Formulário editável
        form = ttk.Frame(dir_frame)
        form.grid(row=1, column=0, sticky="ew")
        form.columnconfigure(1, weight=1)

        self.var_linha1 = tk.StringVar(value="SUBSTITUIÇÃO")
        self.var_linha2 = tk.StringVar(value="")
        self.var_linha3 = tk.StringVar(value="")
        self.var_chamado = tk.StringVar(value="")
        self.var_equipamento = tk.StringVar(value=self._modelo_inicial)
        self.var_rodape = tk.BooleanVar(value=False)
        self.var_maiusculas = tk.BooleanVar(value=True)
        self.var_copias = tk.IntVar(value=1)

        for var in (
            self.var_linha1,
            self.var_linha2,
            self.var_linha3,
            self.var_chamado,
            self.var_equipamento,
            self.var_rodape,
            self.var_maiusculas,
        ):
            var.trace_add("write", lambda *_: self._agendar_previa())

        ttk.Label(form, text="Linha 1 (Operação):").grid(row=0, column=0, sticky="w", pady=3, padx=(0, 8))
        self.combo_operacao = ttk.Combobox(
            form,
            textvariable=self.var_linha1,
            values=OPERACOES_SUGERIDAS,
        )
        self.combo_operacao.grid(row=0, column=1, sticky="ew", pady=3)

        ttk.Label(form, text="Linha 2 (Cliente):").grid(row=1, column=0, sticky="w", pady=3, padx=(0, 8))
        self.entry_cliente = ttk.Entry(form, textvariable=self.var_linha2)
        self.entry_cliente.grid(row=1, column=1, sticky="ew", pady=3)

        ttk.Label(form, text="Linha 3 (Destino):").grid(row=2, column=0, sticky="w", pady=3, padx=(0, 8))
        self.entry_destino = ttk.Entry(form, textvariable=self.var_linha3)
        self.entry_destino.grid(row=2, column=1, sticky="ew", pady=3)

        # Linha auxiliar: Chamado + Equipamento
        sub_row = ttk.Frame(form)
        sub_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 3))
        sub_row.columnconfigure(1, weight=1)
        sub_row.columnconfigure(3, weight=1)

        ttk.Label(sub_row, text="Chamado:").grid(row=0, column=0, sticky="w", padx=(0, 6))
        ttk.Entry(sub_row, textvariable=self.var_chamado, width=14).grid(row=0, column=1, sticky="ew", padx=(0, 12))

        ttk.Label(sub_row, text="Equipamento:").grid(row=0, column=2, sticky="w", padx=(0, 6))
        ttk.Entry(sub_row, textvariable=self.var_equipamento, width=14).grid(row=0, column=3, sticky="ew")

        # Opções (Rodapé, Maiúsculas, Cópias)
        opc_row = ttk.Frame(dir_frame)
        opc_row.grid(row=2, column=0, sticky="ew", pady=(8, 4))

        ttk.Checkbutton(
            opc_row,
            text="Incluir Chamado e Equipamento no rodapé",
            variable=self.var_rodape,
        ).pack(side="left")

        ttk.Checkbutton(
            opc_row,
            text="MAIÚSCULAS",
            variable=self.var_maiusculas,
        ).pack(side="left", padx=(12, 0))

        copias_box = ttk.Frame(dir_frame)
        copias_box.grid(row=3, column=0, sticky="ew", pady=(4, 8))

        ttk.Label(copias_box, text="Cópias:").pack(side="left", padx=(0, 6))
        ttk.Spinbox(
            copias_box,
            from_=1,
            to=20,
            width=4,
            textvariable=self.var_copias,
        ).pack(side="left")

        ttk.Button(
            copias_box,
            text="Limpar Campos",
            command=self._limpar_campos,
        ).pack(side="right")

        ttk.Separator(dir_frame, orient="horizontal").grid(row=4, column=0, sticky="ew", pady=(4, 8))

        # Destino físico da impressora
        self.lbl_impressora = ttk.Label(
            dir_frame,
            text="",
            style="Secondary.TLabel",
            font=("Segoe UI", 8),
        )
        self.lbl_impressora.grid(row=5, column=0, sticky="w", pady=(0, 8))

        # Botões de ação no rodapé
        rodape_btns = ttk.Frame(dir_frame)
        rodape_btns.grid(row=6, column=0, sticky="ew")

        self.btn_calibrar = ttk.Button(
            rodape_btns,
            text="📐 Calibrar GAP",
            command=self._calibrar_gap_grande,
        )
        self.btn_calibrar.pack(side="left")

        self.btn_imprimir = ttk.Button(
            rodape_btns,
            text="🖨 IMPRIMIR ETIQUETA DE DESTINO",
            command=self._imprimir,
            style="Accent.TButton",
        )
        self.btn_imprimir.pack(side="right")

    # ========================================================
    # PRÉVIA EM TEMPO REAL
    # ========================================================

    def _agendar_previa(self):
        if self._preview_job is not None:
            try:
                self.after_cancel(self._preview_job)
            except Exception:
                pass
        self._preview_job = self.after(80, self._atualizar_previa)

    def _atualizar_previa(self):
        self._preview_job = None
        if not self.winfo_exists():
            return
        try:
            img = renderizar_imagem_destino(
                linha1_operacao=self.var_linha1.get(),
                linha2_cliente=self.var_linha2.get(),
                linha3_destino=self.var_linha3.get(),
                chamado=self.var_chamado.get(),
                equipamento=self.var_equipamento.get(),
                incluir_rodape=self.var_rodape.get(),
                maiusculas=self.var_maiusculas.get(),
            )
            preview = img.resize((450, 300), Image.Resampling.LANCZOS)
            self._preview_photo = ImageTk.PhotoImage(preview)
            self.lbl_preview.configure(image=self._preview_photo)
        except Exception:
            pass

    def _atualizar_label_impressora(self):
        ip = resolver_ip(tipo="destino")
        gap = obter_gap_mm("grande")
        self.lbl_impressora.configure(
            text=f"Impressora alvo: TSC {ip}:{PORTA_PADRAO_TSC}  •  150 × 100 mm (rolo 100×150)  •  GAP {gap:g} mm"
        )

    def _set_status_trello(self, texto: str, cor: str = COR_TEXTO_SECUNDARIO):
        try:
            self.lbl_status_trello.configure(text=texto, foreground=cor)
        except Exception:
            pass

    # ========================================================
    # TRELLO: API E IMPORTAÇÃO JSON
    # ========================================================

    def _buscar_trello_api(self):
        if self._carregando_trello:
            return
        cfg = carregar_config()
        board = cfg.get("trello_board_id", "").strip()
        api_key = cfg.get("trello_api_key", "").strip()
        token = cfg.get("trello_token", "").strip()

        if not api_key or not token:
            resp = messagebox.askyesno(
                "Trello não configurado",
                "A API Key e o Token do Trello ainda não foram configurados.\n\n"
                "Deseja abrir as Configurações do Trello agora?\n"
                "(Você também pode usar 'Importar JSON' sem precisar de API Key.)",
                parent=self,
            )
            if resp:
                self._abrir_config_trello()
            return

        self._carregando_trello = True
        self.btn_buscar_api.configure(text="Carregando...", state="disabled")
        self._set_status_trello("Buscando cartões do Trello via API...", cor="#4EA1FF")

        def _worker():
            try:
                resultado = buscar_quadro_trello_api(board, api_key, token)
                self.after(0, lambda: self._ao_carregar_trello(resultado, origem="API Trello"))
            except Exception as erro:
                self.after(0, lambda e=erro: self._ao_erro_trello(str(e)))

        threading.Thread(target=_worker, daemon=True).start()

    def _importar_json_arquivo(self):
        caminho = filedialog.askopenfilename(
            parent=self,
            title="Selecionar JSON exportado do Trello",
            filetypes=[("Arquivos JSON do Trello", "*.json"), ("Todos os arquivos", "*.*")],
        )
        if not caminho:
            return
        try:
            resultado = carregar_arquivo_json_trello(caminho)
            self._ao_carregar_trello(resultado, origem="Arquivo JSON")
        except Exception as erro:
            messagebox.showerror("Importar JSON", str(erro), parent=self)

    def _colar_json_dialog(self):
        win = tk.Toplevel(self)
        win.title("Colar JSON do Trello")
        win.geometry("620x420")
        aplicar_tema_janela(win)
        configurar_modal(win, self, modal=True)

        box = ttk.Frame(win, padding=14)
        box.pack(fill="both", expand=True)

        ttk.Label(
            box,
            text="Cole abaixo o JSON de um cartão ou quadro do Trello (ex.: adicionando .json no final do link no navegador):",
            wraplength=580,
        ).pack(anchor="w", pady=(0, 8))

        txt = tk.Text(
            box,
            background=COR_ENTRADA,
            foreground=COR_TEXTO,
            insertbackground=COR_TEXTO,
            font=("Consolas", 9),
        )
        txt.pack(fill="both", expand=True, pady=(0, 10))

        btns = ttk.Frame(box)
        btns.pack(fill="x")

        def _importar():
            conteudo = txt.get("1.0", "end").strip()
            if not conteudo:
                messagebox.showwarning("Aviso", "Cole o conteúdo JSON antes de importar.", parent=win)
                return
            try:
                resultado = parsear_json_trello(conteudo)
                win.destroy()
                self._ao_carregar_trello(resultado, origem="JSON colado")
            except Exception as erro:
                messagebox.showerror("Erro ao ler JSON", str(erro), parent=win)

        ttk.Button(btns, text="Cancelar", command=win.destroy).pack(side="left")
        ttk.Button(btns, text="Importar Cartões", command=_importar, style="Accent.TButton").pack(side="right")

    def _ao_carregar_trello(self, resultado: Dict[str, Any], origem: str = "Trello"):
        self._carregando_trello = False
        if not self.winfo_exists():
            return
        self.btn_buscar_api.configure(text="🔄 Buscar Trello (API)", state="normal")

        self._cartoes_todos = resultado.get("cartoes") or []
        self._listas_disponiveis = resultado.get("listas") or []
        quadro = resultado.get("quadro") or "Trello"

        opcoes_lista = ["Todas as listas"] + self._listas_disponiveis
        self.combo_lista.configure(values=opcoes_lista)

        # Seleciona a lista padrão configurada se existir no quadro
        cfg = carregar_config()
        lista_padrao = str(cfg.get("trello_lista_padrao") or "").strip()
        escolhida = "Todas as listas"
        if lista_padrao and len(self._cartoes_todos) > 1:
            for item in self._listas_disponiveis:
                if item.strip().lower() == lista_padrao.lower() or lista_padrao.lower() in item.strip().lower():
                    escolhida = item
                    break
        self.var_lista.set(escolhida)

        self._aplicar_filtros()

        total = len(self._cartoes_todos)
        self._set_status_trello(
            f"✅ {origem}: '{quadro}' — {total} cartões carregados.",
            cor="#4ade80",
        )

        # Se veio apenas 1 cartão (ex.: JSON de cartão único), já seleciona automaticamente!
        if len(self._cartoes_filtrados) == 1:
            self.tree.selection_set("0")
            self._preencher_com_cartao(self._cartoes_filtrados[0])
        elif self._serial_inicial:
            # Se já existe um cartão vinculado a este serial na sessão (ex.: anexado pós-Digitalizar), pré-seleciona
            lembrado = obter_cartao_sessao(self._serial_inicial)
            if lembrado and lembrado.get("id"):
                for idx, c in enumerate(self._cartoes_filtrados):
                    if c.get("id") == lembrado.get("id"):
                        self.tree.selection_set(str(idx))
                        self.tree.see(str(idx))
                        self._preencher_com_cartao(c)
                        break

    def _ao_erro_trello(self, mensagem: str):
        self._carregando_trello = False
        if not self.winfo_exists():
            return
        self.btn_buscar_api.configure(text="🔄 Buscar Trello (API)", state="normal")
        self._set_status_trello("Falha ao carregar do Trello.", cor="#f87171")
        messagebox.showerror("Erro Trello", mensagem, parent=self)

    def _aplicar_filtros(self):
        lista_sel = self.var_lista.get().strip()
        termo = self.var_busca.get().strip().lower()

        filtrados = []
        for c in self._cartoes_todos:
            if lista_sel and lista_sel != "Todas as listas":
                if c.get("lista", "").strip() != lista_sel:
                    continue
            if termo:
                blob = " ".join([
                    c.get("chamado", ""),
                    c.get("cliente", ""),
                    c.get("destino", ""),
                    c.get("equipamento", ""),
                    c.get("titulo", ""),
                    c.get("cliente_campo", ""),
                    c.get("endereco", ""),
                ]).lower()
                if termo not in blob:
                    continue
            filtrados.append(c)

        self._cartoes_filtrados = filtrados

        for item in self.tree.get_children():
            self.tree.delete(item)

        for idx, c in enumerate(filtrados):
            self.tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    c.get("chamado") or "—",
                    c.get("cliente") or c.get("cliente_campo") or "—",
                    c.get("destino") or "—",
                    c.get("equipamento") or "—",
                    c.get("lista") or "—",
                ),
            )

    def _ao_selecionar_cartao(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        try:
            idx = int(sel[0])
            cartao = self._cartoes_filtrados[idx]
        except (ValueError, IndexError):
            return
        self._preencher_com_cartao(cartao)

    def _preencher_com_cartao(self, cartao: Dict[str, Any]):
        self._cartao_selecionado = cartao
        if self._serial_inicial and cartao.get("id"):
            registrar_cartao_sessao(self._serial_inicial, cartao)

        self.var_linha1.set(cartao.get("operacao") or "SUBSTITUIÇÃO")
        self.var_linha2.set(cartao.get("cliente") or cartao.get("cliente_campo") or "")
        self.var_linha3.set(cartao.get("destino") or "")
        self.var_chamado.set(cartao.get("chamado") or "")
        eq = cartao.get("equipamento") or self._modelo_inicial
        self.var_equipamento.set(eq)

        linhas_det = [f"Título: {cartao.get('titulo', '')}"]
        if cartao.get("lista"):
            linhas_det.append(f"Lista: {cartao['lista']}")
        campos = cartao.get("campos") or {}
        extras = []
        for k, v in campos.items():
            if v:
                extras.append(f"{k}: {v}")
        if extras:
            linhas_det.append("Campos: " + "  |  ".join(extras))
        if cartao.get("descricao"):
            desc = " ".join(cartao["descricao"].split())
            linhas_det.append(f"Descrição: {desc[:220]}")

        self.txt_detalhes.configure(state="normal")
        self.txt_detalhes.delete("1.0", "end")
        self.txt_detalhes.insert("1.0", "\n".join(linhas_det))
        self.txt_detalhes.configure(state="disabled")
        self._atualizar_painel_anexo_pdf()

    # ========================================================
    # ANEXO DE PDF (CONFIG. E SUPRIMENTOS) NO CARTÃO TRELLO
    # ========================================================

    def _procurar_pdf_em_background(self):
        serial = self._serial_inicial

        def _worker():
            encontrado = localizar_ultimo_pdf_config(serial)
            if encontrado is not None:
                self.after(0, lambda p=encontrado: self._definir_pdf_encontrado(p))

        threading.Thread(target=_worker, daemon=True).start()

    def _definir_pdf_encontrado(self, caminho: Path):
        if not self.winfo_exists():
            return
        if self._pdf_config_atual is None:
            self._pdf_config_atual = caminho
            self._atualizar_painel_anexo_pdf()

    def _escolher_pdf_manual(self):
        pasta_inicial = None
        try:
            from core.relatorio_suprimentos import PASTA_RELATORIOS
            if Path(PASTA_RELATORIOS).exists():
                pasta_inicial = str(PASTA_RELATORIOS)
        except Exception:
            pass

        caminho = filedialog.askopenfilename(
            parent=self,
            title="Selecionar PDF de Configuração e Suprimentos",
            initialdir=pasta_inicial,
            filetypes=[("Relatórios PDF", "*.pdf"), ("Todos os arquivos", "*.*")],
        )
        if not caminho:
            return
        self._pdf_config_atual = Path(caminho)
        self._atualizar_painel_anexo_pdf()

    def _atualizar_painel_anexo_pdf(self):
        if not hasattr(self, "lbl_pdf_anexo") or not self.winfo_exists():
            return
        if self._anexando_pdf:
            return

        pdf = self._pdf_config_atual
        cartao = self._cartao_selecionado
        tem_cartao = bool(cartao and cartao.get("id"))

        if pdf is None or not pdf.exists():
            if self._serial_inicial:
                msg = f"Nenhum PDF de Config. e Suprimentos encontrado para série {self._serial_inicial}."
            else:
                msg = "Use '📂 PDF' para selecionar um relatório de Config. e Suprimentos."
            self.lbl_pdf_anexo.configure(text=msg, foreground=COR_TEXTO_SECUNDARIO)
            self.btn_anexar_pdf.configure(text="📎 Anexar PDF no Cartão", state="disabled")
            return

        nome_curto = pdf.name
        if len(nome_curto) > 42:
            nome_curto = nome_curto[:39] + "..."

        if tem_cartao:
            ja = foi_pdf_anexado_sessao(pdf, cartao.get("id"))
            if ja:
                self.lbl_pdf_anexo.configure(
                    text=f"✅ Já anexado neste cartão: {nome_curto}",
                    foreground="#4ade80",
                )
                self.btn_anexar_pdf.configure(text="📎 Reanexar PDF", state="normal")
            else:
                self.lbl_pdf_anexo.configure(
                    text=f"📄 {nome_curto}",
                    foreground=COR_TEXTO,
                )
                self.btn_anexar_pdf.configure(text="📎 Anexar PDF no Cartão", state="normal")
        else:
            self.lbl_pdf_anexo.configure(
                text=f"📄 {nome_curto}  (selecione um cartão acima)",
                foreground=COR_TEXTO_SECUNDARIO,
            )
            self.btn_anexar_pdf.configure(text="📎 Anexar PDF no Cartão", state="disabled")

    def _anexar_pdf_no_cartao(self):
        if self._anexando_pdf:
            return
        pdf = self._pdf_config_atual
        cartao = self._cartao_selecionado

        if pdf is None or not pdf.exists():
            messagebox.showwarning(
                "PDF não encontrado",
                "Nenhum PDF de Configuração e Suprimentos selecionado.",
                parent=self,
            )
            return
        if not cartao or not cartao.get("id"):
            messagebox.showwarning(
                "Selecione um cartão",
                "Selecione um cartão do Trello na lista acima antes de anexar o PDF.",
                parent=self,
            )
            return

        card_id = str(cartao.get("id") or "").strip()
        if foi_pdf_anexado_sessao(pdf, card_id):
            if not messagebox.askyesno(
                "PDF já anexado",
                f"O arquivo '{pdf.name}' já foi anexado neste cartão nesta sessão.\n\n"
                "Deseja anexar novamente?",
                parent=self,
            ):
                return

        cfg = carregar_config()
        api_key = cfg.get("trello_api_key", "").strip()
        token = cfg.get("trello_token", "").strip()
        if not api_key or not token:
            if messagebox.askyesno(
                "Trello não configurado",
                "Para anexar PDFs no Trello é necessário configurar a API Key e o Token.\n\n"
                "Deseja abrir as Configurações do Trello agora?",
                parent=self,
            ):
                self._abrir_config_trello()
            return

        modelo_ref = self._modelo_inicial or self.var_equipamento.get().strip()
        comentario = montar_comentario_anexo_config(modelo_ref, self._serial_inicial)

        self._anexando_pdf = True
        self.btn_anexar_pdf.configure(text="Enviando PDF...", state="disabled")
        self.btn_escolher_pdf.configure(state="disabled")
        self.lbl_pdf_anexo.configure(text="Enviando PDF e comentário para o Trello...", foreground="#4EA1FF")

        def _worker():
            try:
                res = anexar_arquivo_cartao_trello(
                    card_id=card_id,
                    caminho_arquivo=pdf,
                    api_key=api_key,
                    token=token,
                    comentario=comentario,
                )
                self.after(0, lambda r=res, c=cartao, p=pdf: self._ao_anexar_pdf_sucesso(r, c, p))
            except Exception as erro:
                self.after(0, lambda e=erro: self._ao_anexar_pdf_erro(str(e)))

        threading.Thread(target=_worker, daemon=True).start()

    def _ao_anexar_pdf_sucesso(self, res: Dict[str, Any], cartao: Dict[str, Any], pdf: Path):
        self._anexando_pdf = False
        marcar_pdf_anexado_sessao(pdf, cartao.get("id", ""), cartao.get("titulo", ""))
        if not self.winfo_exists():
            return
        self.btn_escolher_pdf.configure(state="normal")
        self._atualizar_painel_anexo_pdf()

        aviso_extra = ""
        if res.get("comentario_ok"):
            aviso_extra = "\nComentário com modelo e nº de série registrado no cartão."
        elif res.get("comentario_erro"):
            aviso_extra = f"\n(Aviso: PDF anexado, mas o comentário falhou: {res['comentario_erro']})"

        messagebox.showinfo(
            "Anexado no Trello",
            f"Relatório anexado com sucesso!\n\n"
            f"Cartão: {cartao.get('titulo', '')}\n"
            f"Arquivo: {pdf.name}"
            f"{aviso_extra}",
            parent=self,
        )

    def _ao_anexar_pdf_erro(self, erro: str):
        self._anexando_pdf = False
        if not self.winfo_exists():
            return
        self.btn_escolher_pdf.configure(state="normal")
        self._atualizar_painel_anexo_pdf()
        messagebox.showerror("Erro ao Anexar no Trello", erro, parent=self)

    def _limpar_campos(self):
        self.var_linha1.set("SUBSTITUIÇÃO")
        self.var_linha2.set("")
        self.var_linha3.set("")
        self.var_chamado.set("")
        self.var_equipamento.set(self._modelo_inicial)

    def _abrir_config_trello(self):
        from interface.settings_window import SettingsWindow
        win = SettingsWindow(self, aba_inicial=1)
        self.wait_window(win)
        self._atualizar_label_impressora()
        cfg = carregar_config()
        if cfg.get("trello_api_key") and cfg.get("trello_token") and cfg.get("trello_board_id") and not self._cartoes_todos:
            self._buscar_trello_api()

    # ========================================================
    # IMPRESSÃO E CALIBRAÇÃO TSC
    # ========================================================

    def _calibrar_gap_grande(self):
        ip = resolver_ip(tipo="destino")
        if not messagebox.askyesno(
            "Calibrar GAP — Etiqueta Grande",
            f"Isso vai enviar o comando de calibração de GAP para a TSC {ip}:9100\n"
            "(a impressora avançará 2 a 3 etiquetas para recalibrar o sensor).\n\n"
            "Deseja continuar?",
            parent=self,
        ):
            return

        self.btn_calibrar.configure(text="Calibrando...", state="disabled")

        def _worker():
            try:
                info = calibrar_gap_perfil("grande", ip_override=ip)
                self.after(
                    0,
                    lambda: (
                        self.btn_calibrar.configure(text="📐 Calibrar GAP", state="normal"),
                        messagebox.showinfo(
                            "Calibração Enviada",
                            f"Calibração de GAP enviada com sucesso para {info['ip']}:9100\n"
                            f"({info['largura_mm']}×{info['altura_mm']} mm • GAP {info['gap_mm']:g} mm).",
                            parent=self,
                        ),
                    ),
                )
            except Exception as erro:
                self.after(
                    0,
                    lambda e=erro: (
                        self.btn_calibrar.configure(text="📐 Calibrar GAP", state="normal"),
                        messagebox.showerror("Erro de Calibração", str(e), parent=self),
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _imprimir(self):
        l1 = self.var_linha1.get().strip()
        l2 = self.var_linha2.get().strip()
        l3 = self.var_linha3.get().strip()
        ch = self.var_chamado.get().strip()
        eq = self.var_equipamento.get().strip()
        rodape = self.var_rodape.get()
        maiusc = self.var_maiusculas.get()

        try:
            copias = max(1, int(self.var_copias.get()))
        except (TypeError, ValueError):
            copias = 1

        if not any([l1, l2, l3]):
            messagebox.showwarning(
                "Campos vazios",
                "Preencha pelo menos uma linha (Operação, Cliente ou Destino) antes de imprimir.",
                parent=self,
            )
            return

        self.btn_imprimir.configure(text="Enviando para TSC...", state="disabled")

        def _worker():
            try:
                res = imprimir_etiqueta_destino(
                    linha1_operacao=l1,
                    linha2_cliente=l2,
                    linha3_destino=l3,
                    chamado=ch,
                    equipamento=eq,
                    incluir_rodape=rodape,
                    maiusculas=maiusc,
                    copias=copias,
                )
                self.after(0, lambda r=res: self._ao_imprimir_sucesso(r))
            except Exception as erro:
                self.after(0, lambda e=erro: self._ao_imprimir_erro(str(e)))

        threading.Thread(target=_worker, daemon=True).start()

    def _ao_imprimir_sucesso(self, res: Dict[str, Any]):
        if not self.winfo_exists():
            return
        self.btn_imprimir.configure(text="🖨 IMPRIMIR ETIQUETA DE DESTINO", state="normal")
        copias_txt = f"{res['copias']} cópia(s)"
        messagebox.showinfo(
            "Etiqueta Enviada",
            f"Etiqueta de Destino enviada com sucesso!\n\n"
            f"Impressora: TSC {res['ip']}:{res['porta']}\n"
            f"Quantidade: {copias_txt}",
            parent=self,
        )

    def _ao_imprimir_erro(self, erro: str):
        if not self.winfo_exists():
            return
        self.btn_imprimir.configure(text="🖨 IMPRIMIR ETIQUETA DE DESTINO", state="normal")
        messagebox.showerror("Erro ao Imprimir", erro, parent=self)
