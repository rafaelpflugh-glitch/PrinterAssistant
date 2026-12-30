import asyncio
import threading
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

from core.device import PrinterDevice
from core.scanner import (
    descobrir_candidatos,
    identificar,
    identificar_rapido,
)
from core.config import salvar_ip_recente
from core.updater import verificar_atualizacao
from interface.printer_view import PrinterView
from interface.settings_window import SettingsWindow
from interface.destino_dialog import DestinoDialog
from interface.manual_ip_dialog import ManualIPDialog
from interface.update_dialog import UpdateDialog
from interface.theme import aplicar_tema
from interface.window_utils import instalar_protecao_alt_tab
from core.version import __version__, APP_TITLE


class MainWindow(tk.Tk):

    """
    Janela principal do Printer Assistant.

    Fluxo operacional:

        1. Descobrir rede local
        2. Descobrir equipamentos
        3. Identificar candidatos
        4. Técnico seleciona a impressora (ou adiciona IP manualmente)
        5. Coletar PJL + SYSDEBUG + SNMP
        6. Exibir ficha da impressora
    """

    def __init__(
        self,
    ):

        super().__init__()

        # -----------------------------------------------------
        # TEMA GLOBAL
        # -----------------------------------------------------

        aplicar_tema(self)

        self.title(
            APP_TITLE
        )

        self.geometry(
            "1060x700"
        )

        self.minsize(
            900,
            640,
        )

        self.device = None

        self.resultados_descoberta = []

        self.ip_local = None
        self.rede_local = None

        self.printer_view = None

        self._coleta_em_andamento = False
        self._update_info = None
        self._verificando_update = False

        self._criar_interface()

        instalar_protecao_alt_tab(self)

        # Atalho global F5 na janela principal: atualiza a coleta (ou redescobre na tela inicial)
        # Obs.: ESC intencionalmente NÃO fecha a janela principal (apenas Alt+F4 / X).
        self.bind("<F5>", self._atalho_f5)
        self.bind("<F6>", self._atalho_f6)

        self.after(
            300,
            self.iniciar_descoberta,
        )

        # Checagem silenciosa de atualizações em segundo plano (não bloqueia o boot)
        self.after(
            1800,
            lambda: self.verificar_atualizacoes(silencioso=True),
        )


    # =========================================================
    # INTERFACE
    # =========================================================

    def _criar_interface(
        self,
    ):

        # -----------------------------------------------------
        # TOPO (TÍTULO + BARRA DE AÇÕES COMPACTA E RESPONSIVA)
        # -----------------------------------------------------

        topo = ttk.Frame(
            self,
            padding=(16, 10, 16, 4),
        )

        topo.pack(
            fill="x"
        )

        topo.columnconfigure(
            0,
            weight=1,
        )

        ttk.Label(
            topo,
            text=f"Printer Assistant {__version__}",
            font=(
                "Segoe UI",
                14,
                "bold",
            ),
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=(0, 10),
        )

        botoes_topo = ttk.Frame(
            topo,
        )

        botoes_topo.grid(
            row=0,
            column=1,
            sticky="e",
        )

        self.btn_destino = ttk.Button(
            botoes_topo,
            text="🏷 Etiqueta Destino",
            command=self.abrir_etiqueta_destino,
            style="ToolbarAccent.TButton",
        )

        self.btn_destino.pack(
            side="left",
            padx=(0, 5),
        )

        self.btn_config = ttk.Button(
            botoes_topo,
            text="⚙ Configurações",
            command=self.abrir_configuracoes,
            style="Toolbar.TButton",
        )

        self.btn_config.pack(
            side="left",
            padx=(0, 5),
        )

        self.btn_manual = ttk.Button(
            botoes_topo,
            text="+ IP Manual",
            command=self.adicionar_ip_manual,
            style="Toolbar.TButton",
        )

        self.btn_manual.pack(
            side="left",
            padx=(0, 5),
        )

        self.btn_redescobrir = ttk.Button(
            botoes_topo,
            text="Redescobrir",
            command=self.iniciar_descoberta,
            style="Toolbar.TButton",
        )

        self.btn_redescobrir.pack(
            side="left",
            padx=(0, 5),
        )

        self.btn_scan_profundo = ttk.Button(
            botoes_topo,
            text="🔍 Scan Profundo",
            command=self.iniciar_descoberta_profunda,
            style="Toolbar.TButton",
        )

        self.btn_scan_profundo.pack(
            side="left",
        )

        # -----------------------------------------------------
        # LINHA DE REDE & STATUS (LARGURA TOTAL, SEM SOBREPOSIÇÃO)
        # -----------------------------------------------------

        status_frame = ttk.Frame(
            self,
            padding=(16, 2, 16, 6),
        )

        status_frame.pack(
            fill="x"
        )

        info_esq = ttk.Frame(status_frame)
        info_esq.pack(side="left", fill="x", expand=True)

        self.lbl_rede = ttk.Label(
            info_esq,
            text="Rede: identificando...",
            style="Secondary.TLabel",
            font=("Segoe UI", 9),
        )

        self.lbl_rede.pack(
            side="left",
        )

        ttk.Label(
            info_esq,
            text="   •   ",
            style="Secondary.TLabel",
            font=("Segoe UI", 9),
        ).pack(side="left")

        self.lbl_status = ttk.Label(
            info_esq,
            text="Inicializando...",
            font=("Segoe UI", 9),
        )

        self.lbl_status.pack(
            side="left"
        )

        self.btn_atualizar = ttk.Button(
            status_frame,
            text="Verificar atualização",
            command=self._acao_botao_atualizacao,
            style="Toolbar.TButton",
        )

        self.btn_atualizar.pack(
            side="right"
        )

        ttk.Separator(self, orient="horizontal").pack(fill="x", padx=16, pady=(0, 4))

        # -----------------------------------------------------
        # ÁREA PRINCIPAL
        # -----------------------------------------------------

        self.area = ttk.Frame(
            self,
            padding=(14, 0, 14, 10),
        )

        self.area.pack(
            fill="both",
            expand=True,
        )

        self.area.columnconfigure(
            0,
            weight=1,
        )

        self.area.rowconfigure(
            0,
            weight=1,
        )

        self._mostrar_tela_descoberta()


    # =========================================================
    # CONFIGURAÇÕES
    # =========================================================

    def abrir_configuracoes(
        self,
    ):

        SettingsWindow(
            self
        )

    def abrir_etiqueta_destino(
        self,
    ):

        modelo = ""
        serial = ""
        if self.device is not None:
            try:
                ident = getattr(self.device, "identificacao", {}) or {}
                modelo = str(ident.get("modelo") or "").strip()
                serial = str(ident.get("serial") or "").strip()
                if modelo.lower() in ("desconhecido", "none"):
                    modelo = ""
                if serial.lower() in ("desconhecido", "none"):
                    serial = ""
            except Exception:
                modelo = ""
                serial = ""
        DestinoDialog(
            self,
            modelo_inicial=modelo,
            serial_inicial=serial,
        )


    # =========================================================
    # ATUALIZAÇÕES (GITHUB RELEASES / GIT)
    # =========================================================

    def _acao_botao_atualizacao(self):
        if self._update_info and self._update_info.disponivel:
            UpdateDialog(self, self._update_info)
        else:
            self.verificar_atualizacoes(silencioso=False)

    def verificar_atualizacoes(self, silencioso=True):
        if self._verificando_update:
            return
        self._verificando_update = True
        if not silencioso:
            self.btn_atualizar.config(text="Verificando...", state="disabled")

        threading.Thread(
            target=self._verificar_atualizacao_thread,
            args=(silencioso,),
            daemon=True,
        ).start()

    def _verificar_atualizacao_thread(self, silencioso):
        info = verificar_atualizacao(timeout=5.0)
        self.after(0, lambda: self._verificar_atualizacao_concluida(info, silencioso))

    def _verificar_atualizacao_concluida(self, info, silencioso):
        self._verificando_update = False
        self._update_info = info
        self.btn_atualizar.config(state="normal")

        if info.disponivel:
            rotulo = info.resumo_curto or f"Atualizar ({info.nova_versao})"
            self.btn_atualizar.config(text=f"⬆ {rotulo} — Atualizar")
            if not silencioso:
                UpdateDialog(self, info)
            return

        self.btn_atualizar.config(text="Verificar atualização")
        if not silencioso:
            if info.erro:
                messagebox.showwarning(
                    "Atualização",
                    f"Não foi possível verificar atualizações agora.\n\n{info.erro}",
                    parent=self,
                )
            else:
                messagebox.showinfo(
                    "Atualização",
                    f"O Printer Assistant já está atualizado ({info.versao_atual}).",
                    parent=self,
                )


    # =========================================================
    # ADICIONAR IP MANUAL
    # =========================================================

    def adicionar_ip_manual(
        self,
    ):

        dialog = ManualIPDialog(self)
        self.wait_window(dialog)

        ip_limpo = dialog.resultado

        if not ip_limpo:
            return

        self.lbl_status.config(
            text=f"Testando IP manual {ip_limpo}..."
        )

        self.btn_redescobrir.config(
            state="disabled"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="disabled"
            )

        self.btn_manual.config(
            state="disabled"
        )

        threading.Thread(
            target=self._identificar_ip_manual_thread,
            args=(ip_limpo,),
            daemon=True,
        ).start()


    def _identificar_ip_manual_thread(
        self,
        ip,
    ):

        try:
            resultado = asyncio.run(identificar(ip))
            self.after(
                0,
                lambda: self._ip_manual_concluido(resultado),
            )
        except Exception as e:
            self.after(
                0,
                lambda e=e: self._ip_manual_erro(str(e)),
            )


    def _ip_manual_concluido(
        self,
        resultado,
    ):

        self.btn_redescobrir.config(
            state="normal"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="normal"
            )

        self.btn_manual.config(
            state="normal"
        )

        if not resultado or not resultado.get("device"):
            messagebox.showerror(
                "Erro",
                "Não foi possível identificar o equipamento neste IP.",
                parent=self,
            )
            self.lbl_status.config(
                text="Falha na identificação manual."
            )
            return

        device = resultado["device"]
        salvar_ip_recente(device.ip)

        self.resultados_descoberta.append(resultado)

        novo_indice = len(self.resultados_descoberta) - 1

        device = resultado["device"]

        identificacao = device.identificacao

        modelo = identificacao.get("modelo", "Desconhecido")
        fabricante = identificacao.get("fabricante", "Desconhecido")
        serial = identificacao.get("serial", "Desconhecido")
        contador = identificacao.get("contador")

        if contador is None:
            contador_texto = "Desconhecido"
        else:
            try:
                contador_texto = f"{int(contador):,}".replace(",", ".")
            except (TypeError, ValueError):
                contador_texto = str(contador)

        self.tree.insert(
            "",
            "end",
            iid=str(novo_indice),
            values=(
                modelo,
                fabricante,
                serial,
                contador_texto,
                device.estado(),
            ),
        )

        self.lbl_status.config(
            text=f"Equipamento {device.ip} adicionado com sucesso!"
        )

        messagebox.showinfo(
            "Sucesso",
            f"Impressora {modelo} ({device.ip}) adicionada à lista!",
            parent=self,
        )


    def _ip_manual_erro(
        self,
        erro,
    ):

        self.btn_redescobrir.config(
            state="normal"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="normal"
            )

        self.btn_manual.config(
            state="normal"
        )

        self.lbl_status.config(
            text="Erro ao testar IP manual."
        )

        messagebox.showerror(
            "Erro",
            f"Erro de conexão com o IP:\n{erro}",
            parent=self,
        )


    # =========================================================
    # TELA DE DESCOBERTA
    # =========================================================

    def _mostrar_tela_descoberta(
        self,
    ):

        for widget in (
            self.area.winfo_children()
        ):

            widget.destroy()

        frame = ttk.Frame(
            self.area,
            padding=30,
        )

        frame.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        frame.columnconfigure(
            0,
            weight=1,
        )

        frame.rowconfigure(
            2,
            weight=1,
        )


        ttk.Label(
            frame,
            text="Impressoras encontradas",
            font=(
                "Segoe UI",
                17,
                "bold",
            ),
        ).grid(
            row=0,
            column=0,
            sticky="w",
            pady=(0, 5),
        )


        ttk.Label(
            frame,
            text=(
                "Selecione a impressora que deseja diagnosticar ou adicione um IP manualmente."
            ),
        ).grid(
            row=1,
            column=0,
            sticky="w",
            pady=(0, 15),
        )


        tabela_frame = ttk.Frame(
            frame
        )

        tabela_frame.grid(
            row=2,
            column=0,
            sticky="nsew",
        )

        tabela_frame.columnconfigure(
            0,
            weight=1,
        )

        tabela_frame.rowconfigure(
            0,
            weight=1,
        )


        colunas = (
            "modelo",
            "fabricante",
            "serial",
            "contador",
            "estado",
        )


        self.tree = ttk.Treeview(
            tabela_frame,
            columns=colunas,
            show="headings",
            selectmode="browse",
        )


        self.tree.heading(
            "modelo",
            text="Impressora",
        )

        self.tree.heading(
            "fabricante",
            text="Fabricante",
        )

        self.tree.heading(
            "serial",
            text="Serial",
        )

        self.tree.heading(
            "contador",
            text="Contador",
        )

        self.tree.heading(
            "estado",
            text="Estado",
        )


        self.tree.column(
            "modelo",
            width=260,
            anchor="w",
        )

        self.tree.column(
            "fabricante",
            width=130,
            anchor="w",
        )

        self.tree.column(
            "serial",
            width=180,
            anchor="w",
        )

        self.tree.column(
            "contador",
            width=120,
            anchor="e",
        )

        self.tree.column(
            "estado",
            width=120,
            anchor="center",
        )


        scrollbar = ttk.Scrollbar(
            tabela_frame,
            orient="vertical",
            command=self.tree.yview,
        )

        self.tree.configure(
            yscrollcommand=scrollbar.set
        )


        self.tree.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        scrollbar.grid(
            row=0,
            column=1,
            sticky="ns",
        )


        self.tree.bind(
            "<Double-1>",
            lambda evento:
            self.selecionar_impressora(),
        )


        botoes = ttk.Frame(
            frame
        )

        botoes.grid(
            row=3,
            column=0,
            sticky="ew",
            pady=(15, 0),
        )

        botoes.columnconfigure(
            0,
            weight=1,
        )


        self.btn_selecionar = ttk.Button(
            botoes,
            text="Selecionar impressora",
            command=self.selecionar_impressora,
        )

        self.btn_selecionar.grid(
            row=0,
            column=1,
        )


    # =========================================================
    # INICIAR DESCOBERTA
    # =========================================================

    def iniciar_descoberta_profunda(
        self,
    ):
        self.iniciar_descoberta(profundo=True)


    def iniciar_descoberta(
        self,
        profundo=False,
    ):

        if self._coleta_em_andamento:

            return

        self.btn_redescobrir.config(
            state="disabled"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="disabled"
            )

        status_msg = "Executando varredura profunda (Scan Profundo)..." if profundo else "Descobrindo rede local..."
        self.lbl_status.config(
            text=status_msg
        )

        self.lbl_rede.config(
            text="Rede: identificando..."
        )

        self._mostrar_tela_descoberta()

        thread = threading.Thread(
            target=self._descoberta_thread,
            args=(profundo,),
            daemon=True,
        )

        thread.start()


    # =========================================================
    # THREAD DESCOBERTA
    # =========================================================

    def _descoberta_thread(
        self,
        profundo=False,
    ):

        try:

            resultado = asyncio.run(
                self._executar_descoberta(profundo=profundo)
            )

            self.after(
                0,
                lambda:
                self._descoberta_concluida(
                    resultado
                ),
            )

        except Exception as erro:

            self.after(
                0,
                lambda erro=erro:
                self._descoberta_erro(
                    erro
                ),
            )


    # =========================================================
    # EXECUTAR DESCOBERTA
    # =========================================================

    async def _executar_descoberta(
        self,
        profundo=False,
    ):

        (
            ip_local,
            rede,
            candidatos,
        ) = await descobrir_candidatos(forcar_profundo=profundo)

        if not candidatos:

            return (
                ip_local,
                rede,
                [],
            )


        tarefas = [
            identificar_rapido(ip)
            for ip in candidatos
        ]

        identificados = await asyncio.gather(
            *tarefas,
            return_exceptions=True,
        )


        resultados = []

        for item in identificados:

            if isinstance(
                item,
                Exception,
            ):

                continue

            if not isinstance(
                item,
                dict,
            ):

                continue

            device = item.get(
                "device"
            )

            if device is None:

                continue

            resultados.append(
                item
            )


        resultados.sort(
            key=lambda item: (

                item["device"].modelo()
                == "Desconhecido",

                item["device"].serial()
                == "Desconhecido",
            )
        )


        return (
            ip_local,
            rede,
            resultados,
        )


    # =========================================================
    # DESCOBERTA CONCLUÍDA
    # =========================================================

    def _descoberta_concluida(
        self,
        resultado,
    ):

        (
            self.ip_local,
            self.rede_local,
            resultados,
        ) = resultado

        self.resultados_descoberta = (
            resultados
        )


        self.lbl_rede.config(
            text=(
                f"Rede: {self.rede_local}   "
                f"| Computador: {self.ip_local}"
            )
        )


        self.btn_redescobrir.config(
            state="normal"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="normal"
            )


        if not resultados:

            self.lbl_status.config(
                text=(
                    "Nenhuma impressora encontrada."
                )
            )

            self._mostrar_tela_descoberta()

            return


        self.lbl_status.config(
            text=(
                f"{len(resultados)} "
                "equipamento(s) encontrado(s)."
            )
        )


        self._mostrar_tela_descoberta()


        for indice, item in enumerate(
            resultados
        ):

            device = item.get(
                "device"
            )

            if device is None:

                continue

            identificacao = (
                device.identificacao
            )


            modelo = identificacao.get(
                "modelo",
                "Desconhecido",
            )

            fabricante = identificacao.get(
                "fabricante",
                "Desconhecido",
            )

            serial = identificacao.get(
                "serial",
                "Desconhecido",
            )

            contador = identificacao.get(
                "contador"
            )


            if contador is None:

                contador_texto = (
                    "Desconhecido"
                )

            else:

                try:

                    contador_texto = (
                        f"{int(contador):,}"
                        .replace(
                            ",",
                            ".",
                        )
                    )

                except (
                    TypeError,
                    ValueError,
                ):

                    contador_texto = str(
                        contador
                    )


            self.tree.insert(
                "",
                "end",
                iid=str(
                    indice
                ),
                values=(
                    modelo,
                    fabricante,
                    serial,
                    contador_texto,
                    device.estado(),
                ),
            )


    # =========================================================
    # ERRO DESCOBERTA
    # =========================================================

    def _descoberta_erro(
        self,
        erro,
    ):

        self.btn_redescobrir.config(
            state="normal"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="normal"
            )

        self.lbl_status.config(
            text="Erro durante a descoberta."
        )

        messagebox.showerror(
            "Printer Assistant",
            (
                "Não foi possível descobrir "
                "as impressoras da rede.\n\n"
                f"{erro}"
            ),
            parent=self,
        )


    # =========================================================
    # SELECIONAR IMPRESSORA
    # =========================================================

    def selecionar_impressora(
        self,
    ):

        if self._coleta_em_andamento:

            return

        selecao = self.tree.selection()


        if not selecao:

            messagebox.showwarning(
                "Printer Assistant",
                "Selecione uma impressora.",
                parent=self,
            )

            return


        try:

            indice = int(
                selecao[0]
            )

            item = (
                self.resultados_descoberta[
                    indice
                ]
            )

        except (
            ValueError,
            IndexError,
        ):

            messagebox.showerror(
                "Printer Assistant",
                (
                    "Não foi possível identificar "
                    "a impressora selecionada."
                ),
                parent=self,
            )

            return


        device = item.get(
            "device"
        )


        if device is None:

            messagebox.showerror(
                "Printer Assistant",
                "Equipamento inválido.",
                parent=self,
            )

            return


        self.device = device

        self._coleta_em_andamento = True

        self.btn_redescobrir.config(
            state="disabled"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="disabled"
            )

        self.btn_selecionar.config(
            state="disabled"
        )

        self.lbl_status.config(
            text=(
                "Coletando dados completos..."
            )
        )


        thread = threading.Thread(
            target=self._coleta_completa_thread,
            args=(
                device.ip,
            ),
            daemon=True,
        )

        thread.start()


    # =========================================================
    # COLETA COMPLETA
    # =========================================================

    def _coleta_completa_thread(
        self,
        ip,
    ):

        try:

            device = PrinterDevice(
                ip=ip
            )

            asyncio.run(
                device.coletar()
            )


            self.after(
                0,
                lambda:
                self._coleta_concluida(
                    device
                ),
            )


        except Exception as erro:

            self.after(
                0,
                lambda erro=erro:
                self._coleta_erro(
                    erro
                ),
            )


    # =========================================================
    # COLETA CONCLUÍDA
    # =========================================================

    def _coleta_concluida(
        self,
        device,
    ):

        self.device = device

        self._coleta_em_andamento = False


        for widget in (
            self.area.winfo_children()
        ):

            widget.destroy()


        self.printer_view = PrinterView(
            self.area,
            device=device,
            on_refresh=self.atualizar,
            on_back=self.voltar_para_descoberta,
        )


        self.printer_view.grid(
            row=0,
            column=0,
            sticky="nsew",
        )


        self.lbl_status.config(
            text="Coleta concluída."
        )


        self.btn_redescobrir.config(
            state="normal"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="normal"
            )


    # =========================================================
    # ERRO COLETA
    # =========================================================

    def _coleta_erro(
        self,
        erro,
    ):

        self._coleta_em_andamento = False

        self.btn_redescobrir.config(
            state="normal"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="normal"
            )

        self.lbl_status.config(
            text="Erro durante a coleta."
        )

        messagebox.showerror(
            "Printer Assistant",
            (
                "Não foi possível concluir "
                "a coleta da impressora.\n\n"
                f"{erro}"
            ),
            parent=self,
        )


    # =========================================================
    # ATUALIZAR
    # =========================================================

    def _atalho_f5(
        self,
        event=None,
    ):
        if (
            self.device is not None
            and self.printer_view is not None
            and self.printer_view.winfo_exists()
        ):
            self.atualizar()
        elif not self._coleta_em_andamento:
            self.iniciar_descoberta()
        return "break"

    def _atalho_f6(
        self,
        event=None,
    ):
        if (
            self.device is not None
            and self.printer_view is not None
            and self.printer_view.winfo_exists()
        ):
            self.printer_view._clicar_demonstracao()
        return "break"

    def atualizar(
        self,
    ):

        if self.device is None:

            return

        if self._coleta_em_andamento:

            return

        self._coleta_em_andamento = True

        self.btn_redescobrir.config(
            state="disabled"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="disabled"
            )

        self.lbl_status.config(
            text="Atualizando impressora..."
        )


        ip = self.device.ip


        thread = threading.Thread(
            target=self._coleta_completa_thread,
            args=(
                ip,
            ),
            daemon=True,
        )

        thread.start()


    # =========================================================
    # VOLTAR
    # =========================================================

    def voltar_para_descoberta(
        self,
    ):

        self.device = None

        self.printer_view = None

        self._coleta_em_andamento = False

        self.btn_redescobrir.config(
            state="normal"
        )

        if hasattr(self, "btn_scan_profundo"):
            self.btn_scan_profundo.config(
                state="normal"
            )

        self.lbl_status.config(
            text="Selecione uma impressora."
        )

        self._mostrar_tela_descoberta()


        # -----------------------------------------------------
        # RECARREGAR LISTA
        # -----------------------------------------------------

        for indice, item in enumerate(
            self.resultados_descoberta
        ):

            device = item.get(
                "device"
            )

            if device is None:

                continue


            identificacao = (
                device.identificacao
            )


            modelo = identificacao.get(
                "modelo",
                "Desconhecido",
            )

            fabricante = identificacao.get(
                "fabricante",
                "Desconhecido",
            )

            serial = identificacao.get(
                "serial",
                "Desconhecido",
            )

            contador = identificacao.get(
                "contador"
            )


            if contador is None:

                contador_texto = (
                    "Desconhecido"
                )

            else:

                try:

                    contador_texto = (
                        f"{int(contador):,}"
                        .replace(
                            ",",
                            ".",
                        )
                    )

                except (
                    TypeError,
                    ValueError,
                ):

                    contador_texto = str(
                        contador
                    )


            self.tree.insert(
                "",
                "end",
                iid=str(
                    indice
                ),
                values=(
                    modelo,
                    fabricante,
                    serial,
                    contador_texto,
                    device.estado(),
                ),
            )


# =============================================================
# INICIAR
# =============================================================

def iniciar():

    app = MainWindow()

    app.mainloop()