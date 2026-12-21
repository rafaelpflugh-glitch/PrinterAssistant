"""
============================================================
ASSISTENTE DE IMPRESSORAS - PAINEL DE CONFIGURAÇÕES
============================================================
Organizado em 3 abas:
  1. Etiquetadoras & Calibração TSC (IPs, GAPs e ferramentas
     de recuperação/calibração sem precisar do BarTender);
  2. Integração Trello (API Key, Token, Quadro e Lista Padrão);
  3. Base de Part Numbers (Gestor CPA - Somente Leitura).
============================================================
"""

import threading
import tkinter as tk
from tkinter import ttk, messagebox

from core.config import carregar_config, salvar_config
from core.tsc_printer import (
    PORTA_PADRAO_TSC,
    alinhar_etiqueta,
    calibrar_gap,
    consultar_status_tsc,
    limpar_e_destravar_tsc,
)
from interface.theme import COR_ENTRADA, COR_TEXTO, COR_TEXTO_SECUNDARIO, aplicar_tema_janela


class SettingsWindow(tk.Toplevel):

    def __init__(self, parent, aba_inicial: int = 0):
        super().__init__(parent)
        self.title("Configurações do Sistema")
        self.geometry("700x720")
        self.resizable(False, False)
        aplicar_tema_janela(self)

        from interface.window_utils import configurar_modal
        configurar_modal(self, parent, modal=True)

        self.config_data = carregar_config()
        self._aba_inicial = int(aba_inicial or 0)
        self._criar_interface()

    def _criar_interface(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        ttk.Label(
            container,
            text="Configurações do Printer Assistant",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        self.notebook = ttk.Notebook(container)
        self.notebook.pack(fill="both", expand=True, pady=(0, 12))

        self._criar_aba_etiquetadoras()
        self._criar_aba_trello()
        self._criar_aba_base_pn()

        if 0 <= self._aba_inicial <= 2:
            self.notebook.select(self._aba_inicial)

        # Botões globais
        botoes = ttk.Frame(container)
        botoes.pack(fill="x")

        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="left")
        ttk.Button(
            botoes,
            text="Salvar Alterações",
            command=self._salvar,
            style="Accent.TButton",
        ).pack(side="right")

    # ========================================================
    # ABA 1: ETIQUETADORAS & CALIBRAÇÃO TSC
    # ========================================================

    def _criar_aba_etiquetadoras(self):
        aba = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(aba, text="  Etiquetadoras & TSC  ")

        # 1. Produção
        grp_prod = ttk.LabelFrame(
            aba, text=" 1. Etiquetadora de Produção (50×30 mm — 2 colunas) ", padding=8
        )
        grp_prod.pack(fill="x", pady=(0, 8))

        g1 = ttk.Frame(grp_prod)
        g1.pack(fill="x")
        ttk.Label(g1, text="IP Padrão:").grid(row=0, column=0, sticky="w", pady=2)
        self.entry_prod_padrao = ttk.Entry(g1, width=14)
        self.entry_prod_padrao.grid(row=0, column=1, sticky="w", padx=(4, 10))
        self.entry_prod_padrao.insert(0, self.config_data.get("producao_ip_padrao", "192.168.14.111"))

        ttk.Label(g1, text="IP Exceção:").grid(row=0, column=2, sticky="w")
        self.entry_prod_excecao = ttk.Entry(g1, width=14)
        self.entry_prod_excecao.grid(row=0, column=3, sticky="w", padx=(4, 10))
        self.entry_prod_excecao.insert(0, self.config_data.get("producao_ip_excecao", "192.168.14.151"))

        ttk.Label(g1, text="Alt (mm):").grid(row=0, column=4, sticky="w")
        self.entry_prod_altura = ttk.Entry(g1, width=5)
        self.entry_prod_altura.grid(row=0, column=5, sticky="w", padx=(3, 8))
        self.entry_prod_altura.insert(0, f"{float(self.config_data.get('producao_altura_mm', 30.0)):g}")

        ttk.Label(g1, text="GAP:").grid(row=0, column=6, sticky="w")
        self.entry_prod_gap = ttk.Entry(g1, width=5)
        self.entry_prod_gap.grid(row=0, column=7, sticky="w", padx=(3, 0))
        self.entry_prod_gap.insert(0, f"{float(self.config_data.get('producao_gap_mm', 2.5)):g}")

        self.var_prod_excecao = tk.BooleanVar(value=self.config_data.get("producao_usar_excecao", False))
        ttk.Checkbutton(
            grp_prod,
            text="Ativar Exceção (Redirecionar Produção para o IP de Exceção)",
            variable=self.var_prod_excecao,
        ).pack(anchor="w", pady=(4, 0))

        # 2. RMA / UST
        grp_rma = ttk.LabelFrame(aba, text=" 2. Etiquetadora de RMA / UST (100×150 mm) ", padding=8)
        grp_rma.pack(fill="x", pady=(0, 8))

        g2 = ttk.Frame(grp_rma)
        g2.pack(fill="x")
        ttk.Label(g2, text="IP Padrão:").grid(row=0, column=0, sticky="w", pady=2)
        self.entry_rma_padrao = ttk.Entry(g2, width=15)
        self.entry_rma_padrao.grid(row=0, column=1, sticky="w", padx=(4, 12))
        self.entry_rma_padrao.insert(0, self.config_data.get("rma_ip_padrao", "192.168.14.151"))

        ttk.Label(g2, text="IP Exceção:").grid(row=0, column=2, sticky="w")
        self.entry_rma_excecao = ttk.Entry(g2, width=15)
        self.entry_rma_excecao.grid(row=0, column=3, sticky="w", padx=(4, 0))
        self.entry_rma_excecao.insert(0, self.config_data.get("rma_ip_excecao", "192.168.14.111"))

        self.var_rma_excecao = tk.BooleanVar(value=self.config_data.get("rma_usar_excecao", False))
        ttk.Checkbutton(
            grp_rma,
            text="Ativar Exceção (Redirecionar RMA para o IP de Exceção)",
            variable=self.var_rma_excecao,
        ).pack(anchor="w", pady=(4, 0))

        # 3. Ativo Patrimonial
        grp_ativo = ttk.LabelFrame(aba, text=" 3. Etiquetadora de Ativo Patrimonial (100×150 mm) ", padding=8)
        grp_ativo.pack(fill="x", pady=(0, 8))

        g3 = ttk.Frame(grp_ativo)
        g3.pack(fill="x")
        ttk.Label(g3, text="IP Padrão:").grid(row=0, column=0, sticky="w", pady=2)
        self.entry_ativo_padrao = ttk.Entry(g3, width=15)
        self.entry_ativo_padrao.grid(row=0, column=1, sticky="w", padx=(4, 12))
        self.entry_ativo_padrao.insert(0, self.config_data.get("ativo_ip_padrao", "192.168.14.151"))

        ttk.Label(g3, text="IP Exceção:").grid(row=0, column=2, sticky="w")
        self.entry_ativo_excecao = ttk.Entry(g3, width=15)
        self.entry_ativo_excecao.grid(row=0, column=3, sticky="w", padx=(4, 0))
        self.entry_ativo_excecao.insert(0, self.config_data.get("ativo_ip_excecao", "192.168.14.111"))

        self.var_ativo_excecao = tk.BooleanVar(value=self.config_data.get("ativo_usar_excecao", False))
        ttk.Checkbutton(
            grp_ativo,
            text="Ativar Exceção (Redirecionar Ativo para o IP de Exceção)",
            variable=self.var_ativo_excecao,
        ).pack(anchor="w", pady=(4, 0))

        # 4. Etiqueta de Destino (150x100mm paisagem)
        grp_dest = ttk.LabelFrame(
            aba, text=" 4. Etiqueta de Destino — Trello (150×100 mm na Etiqueta Grande) ", padding=8
        )
        grp_dest.pack(fill="x", pady=(0, 10))

        g4 = ttk.Frame(grp_dest)
        g4.pack(fill="x")
        ttk.Label(g4, text="IP Padrão:").grid(row=0, column=0, sticky="w", pady=2)
        self.entry_dest_padrao = ttk.Entry(g4, width=15)
        self.entry_dest_padrao.grid(row=0, column=1, sticky="w", padx=(4, 12))
        self.entry_dest_padrao.insert(
            0, self.config_data.get("destino_ip_padrao", self.config_data.get("ativo_ip_padrao", "192.168.14.151"))
        )

        ttk.Label(g4, text="IP Exceção:").grid(row=0, column=2, sticky="w")
        self.entry_dest_excecao = ttk.Entry(g4, width=15)
        self.entry_dest_excecao.grid(row=0, column=3, sticky="w", padx=(4, 12))
        self.entry_dest_excecao.insert(0, self.config_data.get("destino_ip_excecao", "192.168.14.111"))

        ttk.Label(g4, text="GAP Grande (mm):").grid(row=0, column=4, sticky="w")
        self.entry_grande_gap = ttk.Entry(g4, width=6)
        self.entry_grande_gap.grid(row=0, column=5, sticky="w", padx=(4, 0))
        self.entry_grande_gap.insert(0, f"{float(self.config_data.get('grande_gap_mm', 2.0)):g}")

        self.var_dest_excecao = tk.BooleanVar(value=self.config_data.get("destino_usar_excecao", False))
        ttk.Checkbutton(
            grp_dest,
            text="Ativar Exceção (Redirecionar Etiqueta de Destino para o IP de Exceção)",
            variable=self.var_dest_excecao,
        ).pack(anchor="w", pady=(4, 0))

        # 5. Manutenção / Calibração TSC (substitui abrir o BarTender!)
        grp_manut = ttk.LabelFrame(
            aba, text=" Manutenção & Recuperação TSC (Sem precisar do BarTender) ", padding=10
        )
        grp_manut.pack(fill="x")

        alvo_row = ttk.Frame(grp_manut)
        alvo_row.pack(fill="x", pady=(0, 8))

        ttk.Label(alvo_row, text="Etiquetadora alvo:").pack(side="left", padx=(0, 8))
        self.var_alvo_tsc = tk.StringVar(value="Produção (50×30 mm — 2 colunas)")
        ttk.Combobox(
            alvo_row,
            textvariable=self.var_alvo_tsc,
            values=[
                "Produção (50×30 mm — 2 colunas)",
                "Etiqueta Grande (100×150 mm)",
            ],
            state="readonly",
            width=36,
        ).pack(side="left")

        btns_manut = ttk.Frame(grp_manut)
        btns_manut.pack(fill="x", pady=(0, 6))

        ttk.Button(btns_manut, text="🔍 Status", command=self._tsc_status).pack(side="left", padx=(0, 6))
        ttk.Button(btns_manut, text="📐 Calibrar GAP", command=self._tsc_calibrar).pack(side="left", padx=(0, 6))
        ttk.Button(btns_manut, text="⏭ Alinhar 1 Etiqueta", command=self._tsc_alinhar).pack(side="left", padx=(0, 6))
        ttk.Button(btns_manut, text="🧹 Limpar Fila / Destravar", command=self._tsc_destravar).pack(side="left")

        self.lbl_tsc_feedback = ttk.Label(
            grp_manut,
            text="Use 'Calibrar GAP' quando a etiquetadora perder o passo ou trocar de rolo.",
            font=("Segoe UI", 8),
            foreground=COR_TEXTO_SECUNDARIO,
        )
        self.lbl_tsc_feedback.pack(anchor="w")

    def _obter_alvo_tsc_form(self):
        """Lê IP, largura, altura e GAP diretamente dos campos da tela."""
        eh_prod = "Produção" in self.var_alvo_tsc.get()
        if eh_prod:
            ip = (
                self.entry_prod_excecao.get().strip()
                if self.var_prod_excecao.get()
                else self.entry_prod_padrao.get().strip()
            )
            try:
                alt = float(self.entry_prod_altura.get().strip().replace(",", "."))
            except ValueError:
                alt = 30.0
            try:
                gap = float(self.entry_prod_gap.get().strip().replace(",", "."))
            except ValueError:
                gap = 2.5
            return ip, 104, alt, gap, "Produção"
        else:
            ip = (
                self.entry_dest_excecao.get().strip()
                if self.var_dest_excecao.get()
                else self.entry_dest_padrao.get().strip()
            )
            try:
                gap = float(self.entry_grande_gap.get().strip().replace(",", "."))
            except ValueError:
                gap = 2.0
            return ip, 100, 150, gap, "Etiqueta Grande"

    def _executar_acao_tsc(self, titulo: str, fn):
        self.lbl_tsc_feedback.configure(text=f"Comunicando com a TSC ({titulo})...", foreground="#4EA1FF")

        def _worker():
            try:
                msg = fn()
                self.after(
                    0,
                    lambda m=msg: self.lbl_tsc_feedback.configure(text=f"✅ {m}", foreground="#4ade80"),
                )
            except Exception as erro:
                self.after(
                    0,
                    lambda e=erro: (
                        self.lbl_tsc_feedback.configure(text=f"❌ Falha: {e}", foreground="#f87171"),
                        messagebox.showerror(titulo, str(e), parent=self),
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _tsc_status(self):
        ip, _, _, _, nome = self._obter_alvo_tsc_form()

        def _run():
            st = consultar_status_tsc(ip, PORTA_PADRAO_TSC)
            return f"{nome} ({ip}): {st['status']}"

        self._executar_acao_tsc("Status TSC", _run)

    def _tsc_calibrar(self):
        ip, larg, alt, gap, nome = self._obter_alvo_tsc_form()
        if not messagebox.askyesno(
            "Calibrar GAP",
            f"Enviar calibração de GAP ({larg}×{alt} mm, GAP {gap:g} mm) para {nome} ({ip}:9100)?\n\n"
            "A impressora avançará 2 a 3 etiquetas para recalibrar o sensor óptico.",
            parent=self,
        ):
            return

        def _run():
            calibrar_gap(ip, larg, alt, gap, PORTA_PADRAO_TSC)
            return f"Calibração de GAP enviada para {nome} ({ip}) — {larg}×{alt} mm / GAP {gap:g} mm."

        self._executar_acao_tsc("Calibrar GAP", _run)

    def _tsc_alinhar(self):
        ip, larg, alt, gap, nome = self._obter_alvo_tsc_form()

        def _run():
            alinhar_etiqueta(ip, larg, alt, gap, PORTA_PADRAO_TSC)
            return f"Configuração reaplicada e etiqueta alinhada em {nome} ({ip})."

        self._executar_acao_tsc("Alinhar Etiqueta", _run)

    def _tsc_destravar(self):
        ip, larg, alt, gap, nome = self._obter_alvo_tsc_form()

        def _run():
            limpar_e_destravar_tsc(ip, larg, alt, gap, PORTA_PADRAO_TSC)
            return f"Fila limpa, pausa cancelada e configuração reaplicada em {nome} ({ip})."

        self._executar_acao_tsc("Limpar Fila / Destravar", _run)

    # ========================================================
    # ABA 2: INTEGRAÇÃO TRELLO
    # ========================================================

    def _criar_aba_trello(self):
        aba = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(aba, text="  Integração Trello  ")

        ttk.Label(
            aba,
            text="Conexão com o Quadro do Trello (Leitura e Anexos)",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", pady=(0, 4))

        ttk.Label(
            aba,
            text="Configure uma única vez para buscar chamados na Etiqueta de Destino e anexar relatórios PDF nos cartões.",
            foreground=COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(0, 12))

        form = ttk.LabelFrame(aba, text=" Credenciais e Quadro ", padding=12)
        form.pack(fill="x", pady=(0, 12))
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="ID ou URL do Quadro:").grid(row=0, column=0, sticky="w", pady=5, padx=(0, 8))
        self.entry_trello_board = ttk.Entry(form)
        self.entry_trello_board.grid(row=0, column=1, columnspan=2, sticky="ew", pady=5)
        self.entry_trello_board.insert(0, self.config_data.get("trello_board_id", "CXoYkSd2"))

        ttk.Label(form, text="API Key:").grid(row=1, column=0, sticky="w", pady=5, padx=(0, 8))
        self.entry_trello_key = ttk.Entry(form)
        self.entry_trello_key.grid(row=1, column=1, columnspan=2, sticky="ew", pady=5)
        self.entry_trello_key.insert(0, self.config_data.get("trello_api_key", ""))

        ttk.Label(form, text="Token:").grid(row=2, column=0, sticky="w", pady=5, padx=(0, 8))
        self.entry_trello_token = ttk.Entry(form, show="•")
        self.entry_trello_token.grid(row=2, column=1, sticky="ew", pady=5, padx=(0, 6))
        self.entry_trello_token.insert(0, self.config_data.get("trello_token", ""))

        self._mostrando_token = False
        self.btn_ver_token = ttk.Button(form, text="Mostrar", width=8, command=self._alternar_token)
        self.btn_ver_token.grid(row=2, column=2, pady=5)

        ttk.Label(form, text="Lista Padrão:").grid(row=3, column=0, sticky="w", pady=5, padx=(0, 8))
        self.entry_trello_lista = ttk.Entry(form)
        self.entry_trello_lista.grid(row=3, column=1, columnspan=2, sticky="ew", pady=5)
        self.entry_trello_lista.insert(
            0,
            self.config_data.get("trello_lista_padrao", "Pronto Aguardando Log./Emissão de Nota"),
        )

        # Botão testar conexão
        teste_row = ttk.Frame(aba)
        teste_row.pack(fill="x", pady=(0, 12))

        self.btn_testar_trello = ttk.Button(
            teste_row,
            text="🔌 Testar Conexão com o Trello",
            command=self._testar_trello,
        )
        self.btn_testar_trello.pack(side="left")

        self.lbl_trello_status = ttk.Label(
            teste_row,
            text="",
            font=("Segoe UI", 9),
            foreground=COR_TEXTO_SECUNDARIO,
        )
        self.lbl_trello_status.pack(side="left", padx=(12, 0))

        # Guia rápido de obtenção de chave
        guia = ttk.LabelFrame(aba, text=" Como obter a API Key e o Token (leva 1 minuto) ", padding=10)
        guia.pack(fill="x")

        txt_guia = (
            "1. Acesse https://trello.com/power-ups/admin logado na sua conta do Trello.\n"
            "2. Clique em 'Novo' (crie um Power-Up interno, ex.: 'PrinterAssistant') e copie a Chave de API (API Key).\n"
            "3. Na mesma tela da Chave de API, clique no link 'Token' para autorizar o acesso (leitura e escrita para anexar PDFs) e copie o Token.\n"
            "4. Cole ambos acima, clique em 'Testar Conexão' e depois em 'Salvar Alterações'.\n\n"
            "Dica: Mesmo sem API Key/Token, você pode abrir 'Etiqueta Destino' e usar 'Importar JSON' ou 'Colar JSON'."
        )
        ttk.Label(
            guia,
            text=txt_guia,
            justify="left",
            wraplength=610,
            foreground=COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
        ).pack(anchor="w")

    def _alternar_token(self):
        self._mostrando_token = not self._mostrando_token
        self.entry_trello_token.configure(show="" if self._mostrando_token else "•")
        self.btn_ver_token.configure(text="Ocultar" if self._mostrando_token else "Mostrar")

    def _testar_trello(self):
        board = self.entry_trello_board.get().strip()
        key = self.entry_trello_key.get().strip()
        token = self.entry_trello_token.get().strip()

        self.btn_testar_trello.configure(text="Testando...", state="disabled")
        self.lbl_trello_status.configure(text="Conectando ao Trello...", foreground="#4EA1FF")

        def _worker():
            try:
                from core.trello_client import buscar_quadro_trello_api
                res = buscar_quadro_trello_api(board, key, token, timeout=12.0)
                msg = f"✅ '{res['quadro']}': {len(res['listas'])} listas, {len(res['cartoes'])} cartões abertos."
                self.after(
                    0,
                    lambda m=msg: (
                        self.btn_testar_trello.configure(text="🔌 Testar Conexão com o Trello", state="normal"),
                        self.lbl_trello_status.configure(text=m, foreground="#4ade80"),
                    ),
                )
            except Exception as erro:
                self.after(
                    0,
                    lambda e=erro: (
                        self.btn_testar_trello.configure(text="🔌 Testar Conexão com o Trello", state="normal"),
                        self.lbl_trello_status.configure(text="❌ Falha na conexão.", foreground="#f87171"),
                        messagebox.showerror("Teste Trello", str(e), parent=self),
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()

    # ========================================================
    # ABA 3: BASE DE DADOS PART NUMBERS
    # ========================================================

    def _criar_aba_base_pn(self):
        aba = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(aba, text="  Base Part Numbers  ")

        grp_base = ttk.LabelFrame(
            aba, text=" Base de Dados de Part Numbers (Gestor CPA - Somente Leitura) ", padding=12
        )
        grp_base.pack(fill="x")

        ttk.Label(grp_base, text="Pasta / Planilha na Rede:").pack(anchor="w", pady=(0, 4))
        self.entry_base_pn = ttk.Entry(grp_base)
        self.entry_base_pn.pack(fill="x", pady=(0, 8))
        self.entry_base_pn.insert(
            0,
            self.config_data.get(
                "caminho_base_pn", r"W:\TEC\Banco de Dados_Gestor de Part Number"
            ),
        )

        status_txt = "Verificando conexão com a base..."
        status_cor = "#aaaaaa"
        try:
            from core.planilha_pn import status_base_pn
            st = status_base_pn(self.entry_base_pn.get().strip())
            if st.get("conectado"):
                status_txt = f"Conectado: {st['total_itens']} registros disponíveis (atualização automática)."
                status_cor = "#4ade80"
            else:
                status_txt = "Rede indisponível no momento — usando tabela interna de backup."
                status_cor = "#f59e0b"
        except Exception:
            status_txt = "Usando tabela interna de backup."

        ttk.Label(
            grp_base,
            text=status_txt,
            font=("Segoe UI", 9),
            foreground=status_cor,
        ).pack(anchor="w")

    # ========================================================
    # SALVAR
    # ========================================================

    def _salvar(self):
        prod_p = self.entry_prod_padrao.get().strip()
        prod_e = self.entry_prod_excecao.get().strip()

        rma_p = self.entry_rma_padrao.get().strip()
        rma_e = self.entry_rma_excecao.get().strip()

        ativo_p = self.entry_ativo_padrao.get().strip()
        ativo_e = self.entry_ativo_excecao.get().strip()

        dest_p = self.entry_dest_padrao.get().strip()
        dest_e = self.entry_dest_excecao.get().strip()

        if not all([prod_p, prod_e, rma_p, rma_e, ativo_p, ativo_e, dest_p, dest_e]):
            messagebox.showwarning(
                "Aviso", "Todos os campos de IP Padrão e Exceção devem ser preenchidos.", parent=self
            )
            return

        try:
            prod_alt = float(self.entry_prod_altura.get().strip().replace(",", "."))
            prod_gap = float(self.entry_prod_gap.get().strip().replace(",", "."))
            grande_gap = float(self.entry_grande_gap.get().strip().replace(",", "."))
            if not (15.0 <= prod_alt <= 80.0 and 0.5 <= prod_gap <= 15.0 and 0.5 <= grande_gap <= 15.0):
                raise ValueError("Fora do intervalo")
        except ValueError:
            messagebox.showwarning(
                "Aviso", "Informe valores válidos para Altura (15–80 mm) e GAP (0.5–15 mm).", parent=self
            )
            return

        self.config_data["producao_ip_padrao"] = prod_p
        self.config_data["producao_ip_excecao"] = prod_e
        self.config_data["producao_usar_excecao"] = self.var_prod_excecao.get()
        self.config_data["producao_altura_mm"] = prod_alt
        self.config_data["producao_gap_mm"] = prod_gap

        self.config_data["rma_ip_padrao"] = rma_p
        self.config_data["rma_ip_excecao"] = rma_e
        self.config_data["rma_usar_excecao"] = self.var_rma_excecao.get()

        self.config_data["ativo_ip_padrao"] = ativo_p
        self.config_data["ativo_ip_excecao"] = ativo_e
        self.config_data["ativo_usar_excecao"] = self.var_ativo_excecao.get()

        self.config_data["destino_ip_padrao"] = dest_p
        self.config_data["destino_ip_excecao"] = dest_e
        self.config_data["destino_usar_excecao"] = self.var_dest_excecao.get()
        self.config_data["grande_gap_mm"] = grande_gap

        self.config_data["trello_board_id"] = self.entry_trello_board.get().strip() or "CXoYkSd2"
        self.config_data["trello_api_key"] = self.entry_trello_key.get().strip()
        self.config_data["trello_token"] = self.entry_trello_token.get().strip()
        self.config_data["trello_lista_padrao"] = self.entry_trello_lista.get().strip()

        caminho_pn = self.entry_base_pn.get().strip()
        if caminho_pn:
            self.config_data["caminho_base_pn"] = caminho_pn

        if salvar_config(self.config_data):
            messagebox.showinfo(
                "Sucesso",
                "Configurações salvas com sucesso!",
                parent=self,
            )
            self.destroy()
        else:
            messagebox.showerror(
                "Erro", "Falha ao salvar o arquivo config.json.", parent=self
            )
