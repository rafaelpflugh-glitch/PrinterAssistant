"""
============================================================
PRINTER ASSISTANT - ANEXO DE PDF DIGITALIZADO NO TRELLO
============================================================
Fluxo pós-digitalização do Relatório de Configuração e
Suprimentos:
  1. Confirmação limpa com caminho do PDF salvo e opção de
     fechar ou anexar direto no Trello (1 clique se o cartão
     já foi selecionado na Etiqueta de Destino).
  2. Seletor rápido de cartão Trello pré-filtrado pelo modelo
     da impressora, com comentário automático de Modelo/Série.
============================================================
"""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, List, Optional

from core.config import carregar_config
from core.trello_client import (
    anexar_arquivo_cartao_trello,
    buscar_quadro_trello_api,
    foi_pdf_anexado_sessao,
    marcar_pdf_anexado_sessao,
    montar_comentario_anexo_config,
    normalizar_codigo_modelo_filtro,
    obter_cartao_sessao,
    registrar_cartao_sessao,
)
from interface.theme import (
    COR_BORDA,
    COR_ENTRADA,
    COR_FUNDO,
    COR_PAINEL,
    COR_TEXTO,
    COR_TEXTO_SECUNDARIO,
    aplicar_tema_janela,
)
from interface.window_utils import configurar_modal


def _resumo_curto_cartao(cartao: Dict[str, Any], limite: int = 44) -> str:
    chamado = str(cartao.get("chamado") or "").strip()
    cliente = str(cartao.get("cliente") or cartao.get("cliente_campo") or "").strip()
    if chamado and cliente:
        texto = f"CH {chamado} — {cliente}"
    elif cliente:
        texto = cliente
    else:
        texto = str(cartao.get("titulo") or "Cartão Trello").strip()
    if len(texto) > limite:
        return texto[: limite - 1].rstrip() + "…"
    return texto


class TrelloAnexoPickerDialog(tk.Toplevel):
    """Seletor de cartão do Trello para anexar o PDF de Config. e Suprimentos."""

    def __init__(
        self,
        parent,
        caminho_pdf: str | Path,
        modelo: str = "",
        serial: str = "",
        on_anexado: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        super().__init__(parent)
        self.title("Anexar Relatório no Trello — Config. e Suprimentos")
        self.geometry("880x560")
        self.minsize(740, 460)
        aplicar_tema_janela(self)

        self._caminho_pdf = Path(caminho_pdf)
        self._modelo = str(modelo or "").strip()
        self._serial = str(serial or "").strip()
        self._codigo_modelo = normalizar_codigo_modelo_filtro(self._modelo)
        self._on_anexado = on_anexado

        self._cartoes_todos: List[Dict[str, Any]] = []
        self._cartoes_filtrados: List[Dict[str, Any]] = []
        self._listas_disponiveis: List[str] = []
        self._cartao_selecionado: Optional[Dict[str, Any]] = None
        self._carregando = False
        self._enviando = False

        configurar_modal(self, parent, modal=True)
        self._criar_interface()
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<F5>", lambda e: (self._buscar_trello(), "break")[1])

        cfg = carregar_config()
        if cfg.get("trello_api_key") and cfg.get("trello_token") and cfg.get("trello_board_id"):
            self.after(150, self._buscar_trello)
        else:
            self._set_status(
                "Configure API Key e Token em ⚙ Config. Trello para carregar os cartões.",
                cor="#f59e0b",
            )

    def _criar_interface(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # Topo
        topo = ttk.Frame(self, padding=(16, 12, 16, 8))
        topo.grid(row=0, column=0, sticky="ew")
        topo.columnconfigure(0, weight=1)

        ttk.Label(
            topo,
            text="Anexar Relatório de Configuração e Suprimentos no Trello",
            font=("Segoe UI", 13, "bold"),
        ).grid(row=0, column=0, sticky="w")

        info_partes = [f"PDF: {self._caminho_pdf.name}"]
        if self._modelo:
            info_partes.append(f"Modelo: {self._modelo}")
        if self._serial:
            info_partes.append(f"Série: {self._serial}")
        ttk.Label(
            topo,
            text="   •   ".join(info_partes),
            style="Secondary.TLabel",
            font=("Segoe UI", 9),
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        btns_topo = ttk.Frame(topo)
        btns_topo.grid(row=0, column=1, rowspan=2, sticky="e")

        self.btn_atualizar = ttk.Button(
            btns_topo,
            text="🔄 Atualizar",
            command=self._buscar_trello,
        )
        self.btn_atualizar.pack(side="left", padx=(0, 6))

        ttk.Button(
            btns_topo,
            text="⚙ Config. Trello",
            command=self._abrir_config_trello,
        ).pack(side="left")

        # Filtros
        filtros = ttk.Frame(self, padding=(16, 4, 16, 8))
        filtros.grid(row=1, column=0, sticky="ew")
        filtros.columnconfigure(1, weight=1)
        filtros.columnconfigure(3, weight=1)

        ttk.Label(filtros, text="Lista:").grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.var_lista = tk.StringVar(value="Todas as listas")
        self.combo_lista = ttk.Combobox(
            filtros,
            textvariable=self.var_lista,
            values=["Todas as listas"],
            state="readonly",
        )
        self.combo_lista.grid(row=0, column=1, sticky="ew", padx=(0, 12))
        self.combo_lista.bind("<<ComboboxSelected>>", lambda e: self._aplicar_filtros())

        ttk.Label(filtros, text="Buscar:").grid(row=0, column=2, sticky="w", padx=(0, 6))
        self.var_busca = tk.StringVar(value="")
        self.entry_busca = ttk.Entry(filtros, textvariable=self.var_busca)
        self.entry_busca.grid(row=0, column=3, sticky="ew", padx=(0, 12))
        self.entry_busca.bind("<KeyRelease>", lambda e: self._aplicar_filtros())

        self.var_filtrar_modelo = tk.BooleanVar(value=bool(self._codigo_modelo))
        texto_chk = (
            f"Filtrar modelo ({self._codigo_modelo})"
            if self._codigo_modelo
            else "Filtrar por modelo"
        )
        self.chk_modelo = ttk.Checkbutton(
            filtros,
            text=texto_chk,
            variable=self.var_filtrar_modelo,
            command=self._aplicar_filtros,
        )
        self.chk_modelo.grid(row=0, column=4, sticky="e")
        if not self._codigo_modelo:
            self.chk_modelo.configure(state="disabled")

        # Tabela de cartões
        corpo = ttk.Frame(self, padding=(16, 0, 16, 8))
        corpo.grid(row=2, column=0, sticky="nsew")
        corpo.columnconfigure(0, weight=1)
        corpo.rowconfigure(0, weight=1)

        colunas = ("chamado", "cliente", "destino", "equipamento", "lista")
        self.tree = ttk.Treeview(
            corpo,
            columns=colunas,
            show="headings",
            selectmode="browse",
        )
        self.tree.heading("chamado", text="Chamado")
        self.tree.heading("cliente", text="Cliente")
        self.tree.heading("destino", text="Destino / Agência")
        self.tree.heading("equipamento", text="Equip.")
        self.tree.heading("lista", text="Lista")

        self.tree.column("chamado", width=85, minwidth=70, anchor="center")
        self.tree.column("cliente", width=185, minwidth=120, anchor="w")
        self.tree.column("destino", width=215, minwidth=120, anchor="w")
        self.tree.column("equipamento", width=85, minwidth=65, anchor="center")
        self.tree.column("lista", width=180, minwidth=100, anchor="w")

        sb_y = ttk.Scrollbar(corpo, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb_y.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb_y.grid(row=0, column=1, sticky="ns")

        self.tree.bind("<<TreeviewSelect>>", self._ao_selecionar)
        self.tree.bind("<Double-1>", lambda e: self._confirmar_anexo())

        # Rodapé: comentário automático + status + ações
        rodape_wrap = ttk.Frame(self, padding=(16, 6, 16, 14))
        rodape_wrap.grid(row=3, column=0, sticky="ew")
        rodape_wrap.columnconfigure(0, weight=1)

        comentario_padrao = montar_comentario_anexo_config(self._modelo, self._serial)
        self.var_comentar = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            rodape_wrap,
            text=f"Postar comentário automático: \"{comentario_padrao}\"",
            variable=self.var_comentar,
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        self.lbl_status = ttk.Label(
            rodape_wrap,
            text="Selecione um cartão acima para anexar o PDF.",
            style="Secondary.TLabel",
            font=("Segoe UI", 9),
        )
        self.lbl_status.grid(row=1, column=0, sticky="w", pady=(0, 10))

        btns = ttk.Frame(rodape_wrap)
        btns.grid(row=2, column=0, sticky="ew")

        ttk.Button(
            btns,
            text="Cancelar",
            command=self.destroy,
        ).pack(side="left")

        self.btn_anexar = ttk.Button(
            btns,
            text="📎 Anexar PDF neste Cartão",
            command=self._confirmar_anexo,
            style="Accent.TButton",
            state="disabled",
        )
        self.btn_anexar.pack(side="right")

    def _set_status(self, texto: str, cor: str = COR_TEXTO_SECUNDARIO):
        try:
            self.lbl_status.configure(text=texto, foreground=cor)
        except Exception:
            pass

    def _buscar_trello(self):
        if self._carregando:
            return
        cfg = carregar_config()
        board = cfg.get("trello_board_id", "").strip()
        api_key = cfg.get("trello_api_key", "").strip()
        token = cfg.get("trello_token", "").strip()

        if not api_key or not token:
            if messagebox.askyesno(
                "Trello não configurado",
                "API Key e Token do Trello ainda não estão configurados.\n"
                "Deseja abrir as Configurações do Trello agora?",
                parent=self,
            ):
                self._abrir_config_trello()
            return

        self._carregando = True
        self.btn_atualizar.configure(text="Carregando...", state="disabled")
        self._set_status("Buscando cartões abertos no Trello...", cor="#4EA1FF")

        def _worker():
            try:
                res = buscar_quadro_trello_api(board, api_key, token)
                self.after(0, lambda r=res: self._ao_carregar_trello(r))
            except Exception as erro:
                self.after(0, lambda e=erro: self._ao_erro_carga(str(e)))

        threading.Thread(target=_worker, daemon=True).start()

    def _ao_carregar_trello(self, resultado: Dict[str, Any]):
        self._carregando = False
        if not self.winfo_exists():
            return
        self.btn_atualizar.configure(text="🔄 Atualizar", state="normal")

        self._cartoes_todos = resultado.get("cartoes") or []
        self._listas_disponiveis = resultado.get("listas") or []
        self.combo_lista.configure(values=["Todas as listas"] + self._listas_disponiveis)

        cfg = carregar_config()
        lista_padrao = str(cfg.get("trello_lista_padrao") or "").strip()
        escolhida = "Todas as listas"
        if lista_padrao:
            for item in self._listas_disponiveis:
                if item.strip().lower() == lista_padrao.lower() or lista_padrao.lower() in item.strip().lower():
                    escolhida = item
                    break
        self.var_lista.set(escolhida)

        self._aplicar_filtros()

        # Se o filtro por modelo zerou a lista padrão, relaxa automaticamente o filtro de modelo para não travar o usuário
        if not self._cartoes_filtrados and self.var_filtrar_modelo.get():
            self.var_filtrar_modelo.set(False)
            self._aplicar_filtros()
            self._set_status(
                f"Nenhum cartão de '{self._codigo_modelo}' na lista selecionada — exibindo todos os {len(self._cartoes_filtrados)} cartões.",
                cor="#f59e0b",
            )
        else:
            self._set_status(
                f"✅ {len(self._cartoes_filtrados)} cartão(ões) encontrado(s). Selecione e clique em Anexar.",
                cor="#4ade80",
            )

        # Se existe um cartão já lembrado para esse serial, pré-seleciona na tabela
        lembrado = obter_cartao_sessao(self._serial)
        if lembrado and lembrado.get("id"):
            for idx, c in enumerate(self._cartoes_filtrados):
                if c.get("id") == lembrado.get("id"):
                    self.tree.selection_set(str(idx))
                    self.tree.see(str(idx))
                    self._ao_selecionar()
                    break

    def _ao_erro_carga(self, msg: str):
        self._carregando = False
        if not self.winfo_exists():
            return
        self.btn_atualizar.configure(text="🔄 Atualizar", state="normal")
        self._set_status("Falha ao consultar o Trello.", cor="#f87171")
        messagebox.showerror("Erro Trello", msg, parent=self)

    def _aplicar_filtros(self):
        lista_sel = self.var_lista.get().strip()
        termo = self.var_busca.get().strip().lower()
        filtrar_mod = self.var_filtrar_modelo.get() and bool(self._codigo_modelo)
        cod_mod_low = self._codigo_modelo.lower()

        filtrados = []
        for c in self._cartoes_todos:
            if lista_sel and lista_sel != "Todas as listas":
                if c.get("lista", "").strip() != lista_sel:
                    continue

            blob = " ".join([
                c.get("chamado", ""),
                c.get("cliente", ""),
                c.get("destino", ""),
                c.get("equipamento", ""),
                c.get("titulo", ""),
                c.get("cliente_campo", ""),
                c.get("endereco", ""),
            ]).lower()

            if filtrar_mod and cod_mod_low not in blob:
                continue
            if termo and termo not in blob:
                continue
            filtrados.append(c)

        self._cartoes_filtrados = filtrados
        self._cartao_selecionado = None
        self.btn_anexar.configure(state="disabled")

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

    def _ao_selecionar(self, event=None):
        sel = self.tree.selection()
        if not sel:
            self._cartao_selecionado = None
            self.btn_anexar.configure(state="disabled")
            return
        try:
            cartao = self._cartoes_filtrados[int(sel[0])]
        except (ValueError, IndexError):
            return
        self._cartao_selecionado = cartao
        self.btn_anexar.configure(state="normal")
        ja = foi_pdf_anexado_sessao(self._caminho_pdf, cartao.get("id"))
        if ja:
            self._set_status(
                f"⚠ Este PDF já foi anexado em '{_resumo_curto_cartao(cartao)}' nesta sessão.",
                cor="#f59e0b",
            )
        else:
            self._set_status(
                f"Cartão selecionado: {cartao.get('titulo', '')}",
                cor=COR_TEXTO,
            )

    def _confirmar_anexo(self):
        if self._enviando or not self._cartao_selecionado:
            return
        cartao = self._cartao_selecionado
        card_id = str(cartao.get("id") or "").strip()

        ja = foi_pdf_anexado_sessao(self._caminho_pdf, card_id)
        if ja:
            if not messagebox.askyesno(
                "PDF já anexado",
                f"Este arquivo PDF já foi anexado no cartão:\n"
                f"{cartao.get('titulo', '')}\n\n"
                f"Deseja enviar novamente mesmo assim?",
                parent=self,
            ):
                return

        cfg = carregar_config()
        api_key = cfg.get("trello_api_key", "").strip()
        token = cfg.get("trello_token", "").strip()
        comentario = (
            montar_comentario_anexo_config(self._modelo, self._serial)
            if self.var_comentar.get()
            else None
        )

        self._enviando = True
        self.btn_anexar.configure(text="Enviando PDF...", state="disabled")
        self._set_status("Enviando PDF e comentário para o Trello...", cor="#4EA1FF")

        def _worker():
            try:
                res = anexar_arquivo_cartao_trello(
                    card_id=card_id,
                    caminho_arquivo=self._caminho_pdf,
                    api_key=api_key,
                    token=token,
                    comentario=comentario,
                )
                self.after(0, lambda r=res, c=cartao: self._ao_anexar_sucesso(r, c))
            except Exception as erro:
                self.after(0, lambda e=erro: self._ao_anexar_erro(str(e)))

        threading.Thread(target=_worker, daemon=True).start()

    def _ao_anexar_sucesso(self, res: Dict[str, Any], cartao: Dict[str, Any]):
        self._enviando = False
        registrar_cartao_sessao(self._serial, cartao)
        marcar_pdf_anexado_sessao(self._caminho_pdf, cartao.get("id", ""), cartao.get("titulo", ""))

        aviso_extra = ""
        if res.get("comentario_ok"):
            aviso_extra = "\nComentário com modelo e nº de série registrado no cartão."
        elif res.get("comentario_erro"):
            aviso_extra = f"\n(Aviso: PDF anexado, mas o comentário falhou: {res['comentario_erro']})"

        if self._on_anexado:
            try:
                self._on_anexado(cartao)
            except Exception:
                pass

        if self.winfo_exists():
            messagebox.showinfo(
                "Anexado no Trello",
                f"PDF anexado com sucesso!\n\n"
                f"Cartão: {cartao.get('titulo', '')}\n"
                f"Arquivo: {self._caminho_pdf.name}"
                f"{aviso_extra}",
                parent=self,
            )
            self.destroy()

    def _ao_anexar_erro(self, msg: str):
        self._enviando = False
        if not self.winfo_exists():
            return
        self.btn_anexar.configure(text="📎 Anexar PDF neste Cartão", state="normal")
        self._set_status("Erro ao enviar anexo para o Trello.", cor="#f87171")
        messagebox.showerror("Erro ao Anexar no Trello", msg, parent=self)

    def _abrir_config_trello(self):
        from interface.settings_window import SettingsWindow
        win = SettingsWindow(self, aba_inicial=1)
        self.wait_window(win)
        cfg = carregar_config()
        if cfg.get("trello_api_key") and cfg.get("trello_token") and cfg.get("trello_board_id"):
            self._buscar_trello()


class ConfirmacaoDigitalizacaoDialog(tk.Toplevel):
    """
    Confirmação pós-DIGITALIZAR do Relatório de Configuração e Suprimentos.
    Substitui o alerta seco com opção direta de anexar o PDF no Trello.
    """

    def __init__(
        self,
        parent,
        caminho_pdf: str | Path,
        modelo: str = "",
        serial: str = "",
    ):
        super().__init__(parent)
        self.title("Configuração e Suprimentos — Relatório Digital")
        self.geometry("600x265")
        self.minsize(540, 245)
        self.resizable(False, False)
        aplicar_tema_janela(self)

        self._caminho_pdf = Path(caminho_pdf)
        self._modelo = str(modelo or "").strip()
        self._serial = str(serial or "").strip()
        self._cartao_lembrado = obter_cartao_sessao(self._serial)
        self._enviando = False

        configurar_modal(self, parent, modal=True)
        self._criar_interface()
        self.bind("<Escape>", lambda e: self.destroy())

    def _criar_interface(self):
        box = ttk.Frame(self, padding=(20, 16, 20, 16))
        box.pack(fill="both", expand=True)

        ttk.Label(
            box,
            text="✅ Relatório digital gerado com sucesso",
            font=("Segoe UI", 12, "bold"),
            foreground="#4ade80",
        ).pack(anchor="w")

        info = []
        if self._modelo:
            info.append(f"Modelo: {self._modelo}")
        if self._serial:
            info.append(f"Série: {self._serial}")
        if info:
            ttk.Label(
                box,
                text="   •   ".join(info),
                style="Secondary.TLabel",
                font=("Segoe UI", 9),
            ).pack(anchor="w", pady=(3, 8))

        # Caixa com caminho do arquivo
        arq_frame = tk.Frame(
            box,
            background=COR_PAINEL,
            highlightbackground=COR_BORDA,
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        arq_frame.pack(fill="x", pady=(4, 10))

        tk.Label(
            arq_frame,
            text="Arquivo salvo:",
            background=COR_PAINEL,
            foreground=COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(anchor="w")

        tk.Label(
            arq_frame,
            text=str(self._caminho_pdf),
            background=COR_PAINEL,
            foreground=COR_TEXTO,
            font=("Consolas", 9),
            anchor="w",
            wraplength=535,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        self.lbl_status = ttk.Label(
            box,
            text="Deseja anexar este PDF em um cartão do Trello agora?",
            style="Secondary.TLabel",
            font=("Segoe UI", 9),
        )
        self.lbl_status.pack(anchor="w", pady=(0, 12))

        btns = ttk.Frame(box)
        btns.pack(fill="x", side="bottom")

        ttk.Button(
            btns,
            text="Fechar",
            command=self.destroy,
        ).pack(side="left")

        if self._cartao_lembrado and self._cartao_lembrado.get("id"):
            resumo = _resumo_curto_cartao(self._cartao_lembrado, limite=34)
            self.btn_anexar_direto = ttk.Button(
                btns,
                text=f"📎 Anexar em: {resumo}",
                command=self._anexar_no_lembrado,
                style="Accent.TButton",
            )
            self.btn_anexar_direto.pack(side="right")

            self.btn_trocar = ttk.Button(
                btns,
                text="Outro Cartão...",
                command=self._abrir_seletor,
            )
            self.btn_trocar.pack(side="right", padx=(0, 8))
        else:
            self.btn_anexar_direto = ttk.Button(
                btns,
                text="📎 Anexar no Trello...",
                command=self._abrir_seletor,
                style="Accent.TButton",
            )
            self.btn_anexar_direto.pack(side="right")
            self.btn_trocar = None

    def _abrir_seletor(self):
        if self._enviando:
            return
        picker = TrelloAnexoPickerDialog(
            self,
            caminho_pdf=self._caminho_pdf,
            modelo=self._modelo,
            serial=self._serial,
            on_anexado=lambda _c: self.after(10, self.destroy),
        )
        self.wait_window(picker)

    def _anexar_no_lembrado(self):
        if self._enviando or not self._cartao_lembrado:
            return
        cfg = carregar_config()
        api_key = cfg.get("trello_api_key", "").strip()
        token = cfg.get("trello_token", "").strip()
        if not api_key or not token:
            self._abrir_seletor()
            return

        cartao = self._cartao_lembrado
        card_id = str(cartao.get("id") or "").strip()
        comentario = montar_comentario_anexo_config(self._modelo, self._serial)

        self._enviando = True
        self.btn_anexar_direto.configure(text="Enviando PDF...", state="disabled")
        if self.btn_trocar:
            self.btn_trocar.configure(state="disabled")
        self.lbl_status.configure(text="Enviando PDF e comentário para o Trello...", foreground="#4EA1FF")

        def _worker():
            try:
                res = anexar_arquivo_cartao_trello(
                    card_id=card_id,
                    caminho_arquivo=self._caminho_pdf,
                    api_key=api_key,
                    token=token,
                    comentario=comentario,
                )
                self.after(0, lambda r=res, c=cartao: self._ao_sucesso(r, c))
            except Exception as erro:
                self.after(0, lambda e=erro: self._ao_erro(str(e)))

        threading.Thread(target=_worker, daemon=True).start()

    def _ao_sucesso(self, res: Dict[str, Any], cartao: Dict[str, Any]):
        self._enviando = False
        marcar_pdf_anexado_sessao(self._caminho_pdf, cartao.get("id", ""), cartao.get("titulo", ""))

        aviso_extra = ""
        if res.get("comentario_ok"):
            aviso_extra = "\nComentário com modelo e nº de série registrado no cartão."
        elif res.get("comentario_erro"):
            aviso_extra = f"\n(Aviso: PDF anexado, mas o comentário falhou: {res['comentario_erro']})"

        if self.winfo_exists():
            messagebox.showinfo(
                "Anexado no Trello",
                f"PDF anexado com sucesso!\n\n"
                f"Cartão: {cartao.get('titulo', '')}\n"
                f"Arquivo: {self._caminho_pdf.name}"
                f"{aviso_extra}",
                parent=self,
            )
            self.destroy()

    def _ao_erro(self, msg: str):
        self._enviando = False
        if not self.winfo_exists():
            return
        resumo = _resumo_curto_cartao(self._cartao_lembrado or {}, limite=34)
        self.btn_anexar_direto.configure(text=f"📎 Anexar em: {resumo}", state="normal")
        if self.btn_trocar:
            self.btn_trocar.configure(state="normal")
        self.lbl_status.configure(text="Falha ao anexar no Trello.", foreground="#f87171")
        messagebox.showerror("Erro ao Anexar no Trello", msg, parent=self)


def mostrar_confirmacao_digitalizacao_config(
    parent,
    caminho_pdf: str | Path,
    modelo: str = "",
    serial: str = "",
) -> None:
    """Abre a janela de confirmação pós-digitalização com opção de anexar no Trello."""
    dlg = ConfirmacaoDigitalizacaoDialog(
        parent,
        caminho_pdf=caminho_pdf,
        modelo=modelo,
        serial=serial,
    )
    parent.wait_window(dlg)
