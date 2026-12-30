"""
============================================================
PRINTER ASSISTANT
JANELA DE MARCAS (CONFIGURAÇÃO E SUPRIMENTOS)
============================================================

Parte da PrinterView: usa o device, as cores e os estilos dela.
"""

from tkinter import messagebox
from tkinter import ttk
import tkinter as tk

from services.report_service import ReportError


class MarcasDialogMixin:

    def _solicitar_marcas_suprimentos(
        self,
        service,
        continuar_callback,
    ):
        """
        Solicita os fabricantes utilizados no relatório
        de Configuração e Suprimentos.
        """

        eh_canon_dev = False
        if self.device:
            d_fab = getattr(self.device, "identificacao", {}).get("fabricante", "")
            if str(d_fab).strip().lower() == "canon":
                eh_canon_dev = True

        dialogo = tk.Toplevel(
            self.winfo_toplevel()
        )

        dialogo.title(
            "CONFIGURAÇÃO E SUPRIMENTOS"
        )

        dialogo.geometry(
            "580x370" if eh_canon_dev else "580x420"
        )

        dialogo.minsize(
            520,
            340 if eh_canon_dev else 380,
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

        dialogo.columnconfigure(
            0,
            weight=1,
        )

        frame = tk.Frame(
            dialogo,
            background=self.COR_FUNDO,
            padx=28,
            pady=20,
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

        tk.Label(
            frame,
            text="CONFIGURAÇÃO E SUPRIMENTOS",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 15, "bold"),
            anchor="w",
        ).grid(
            row=0,
            column=0,
            sticky="w",
            pady=(0, 5),
        )

        tk.Label(
            frame,
            text=(
                "Selecione o fabricante dos consumíveis "
                "que constará no relatório."
            ),
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
            justify="left",
            anchor="w",
        ).grid(
            row=1,
            column=0,
            sticky="w",
            pady=(0, 12),
        )

        # ----------------------------------------------------
        # OPÇÃO: MÁQUINA SEM SUPRIMENTOS
        # ----------------------------------------------------
        sem_suprimentos_var = tk.BooleanVar(value=False)

        def _ao_alternar_sem_suprimentos():
            if sem_suprimentos_var.get():
                marca_cartucho_var.set("SEM SUPRIMENTO")
                fabricante_cartucho_combo.config(state="disabled")
                if not eh_canon_dev:
                    marca_unidade_var.set("SEM SUPRIMENTO")
                    fabricante_unidade_combo.config(state="disabled")
            else:
                marca_cartucho_var.set("CANON" if eh_canon_dev else "GLOBAL")
                fabricante_cartucho_combo.config(state="readonly")
                if not eh_canon_dev:
                    marca_unidade_var.set("LEXMARK")
                    fabricante_unidade_combo.config(state="readonly")

        txt_sem_sup = (
            "📦 Máquina sem suprimentos (Enviada ao cliente SEM Cartucho de Toner)"
            if eh_canon_dev
            else "📦 Máquina sem suprimentos (Enviada ao cliente SEM Toner e SEM Unidade de Imagem)"
        )

        chk_sem_suprimentos = ttk.Checkbutton(
            frame,
            text=txt_sem_sup,
            variable=sem_suprimentos_var,
            command=_ao_alternar_sem_suprimentos,
        )
        chk_sem_suprimentos.grid(
            row=2,
            column=0,
            sticky="w",
            pady=(0, 14),
        )

        tk.Label(
            frame,
            text="FABRICANTE DO CARTUCHO DE TONER",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).grid(
            row=3,
            column=0,
            sticky="w",
            pady=(0, 5),
        )

        marca_cartucho_var = tk.StringVar(
            value="CANON" if eh_canon_dev else "GLOBAL"
        )

        valores_cartucho = (
            (
                "CANON",
                "GLOBAL",
                "REM",
                "COMPATÍVEL",
                "SEM SUPRIMENTO",
            )
            if eh_canon_dev
            else (
                "GLOBAL",
                "LEXMARK",
                "REM",
                "3I",
                "VRI",
                "COMPATÍVEL",
                "SEM SUPRIMENTO",
            )
        )

        fabricante_cartucho_combo = ttk.Combobox(
            frame,
            textvariable=marca_cartucho_var,
            values=valores_cartucho,
            state="readonly",
            font=("Segoe UI", 10),
            style="PrinterView.RMA.TCombobox",
        )

        fabricante_cartucho_combo.grid(
            row=4,
            column=0,
            sticky="ew",
            pady=(0, 14),
        )

        if eh_canon_dev:
            marca_unidade_var = tk.StringVar(value="CANON (INTEGRADO)")
            fabricante_unidade_combo = None

            tk.Label(
                frame,
                text="ℹ️ Equipamento Canon iR: sistema com cartucho integrado (T06 All-in-One).",
                background=self.COR_FUNDO,
                foreground=self.COR_TEXTO_SECUNDARIO,
                font=("Segoe UI", 9, "italic"),
                anchor="w",
            ).grid(
                row=5,
                column=0,
                sticky="w",
                pady=(0, 16),
            )
        else:
            tk.Label(
                frame,
                text="FABRICANTE DA UNIDADE DE IMAGEM",
                background=self.COR_FUNDO,
                foreground=self.COR_TEXTO_SECUNDARIO,
                font=("Segoe UI", 8, "bold"),
                anchor="w",
            ).grid(
                row=5,
                column=0,
                sticky="w",
                pady=(0, 5),
            )

            marca_unidade_var = tk.StringVar(
                value="LEXMARK"
            )

            fabricante_unidade_combo = ttk.Combobox(
                frame,
                textvariable=marca_unidade_var,
                values=(
                    "LEXMARK",
                    "GLOBAL",
                    "REM",
                    "3I",
                    "VRI",
                    "COMPATÍVEL",
                    "SEM SUPRIMENTO",
                ),
                state="readonly",
                font=("Segoe UI", 10),
                style="PrinterView.RMA.TCombobox",
            )

            fabricante_unidade_combo.grid(
                row=6,
                column=0,
                sticky="ew",
                pady=(0, 16),
            )

        tk.Label(
            frame,
            text=(
                "Essas informações serão utilizadas "
                "em Visualizar, Digitalizar e Imprimir."
            ),
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_FRACO,
            font=("Segoe UI", 8),
            justify="left",
            anchor="w",
        ).grid(
            row=7,
            column=0,
            sticky="w",
            pady=(0, 16),
        )

        botoes = tk.Frame(
            frame,
            background=self.COR_FUNDO,
        )

        botoes.grid(
            row=8,
            column=0,
            sticky="ew",
        )

        botoes.columnconfigure(
            0,
            weight=1,
        )

        resultado = {
            "confirmado": False,
        }

        def cancelar():

            resultado["confirmado"] = False

            dialogo.destroy()

        def continuar():

            marca_cartucho = (
                marca_cartucho_var.get().strip()
            )

            marca_unidade_imagem = (
                marca_unidade_var.get().strip()
            )

            if not marca_cartucho:

                messagebox.showwarning(
                    "Configuração e Suprimentos",
                    (
                        "Selecione o fabricante "
                        "do cartucho de toner."
                    ),
                    parent=dialogo,
                )

                fabricante_cartucho_combo.focus_set()

                return

            if not eh_canon_dev and not marca_unidade_imagem:

                messagebox.showwarning(
                    "Configuração e Suprimentos",
                    (
                        "Selecione o fabricante "
                        "da unidade de imagem."
                    ),
                    parent=dialogo,
                )

                if fabricante_unidade_combo:
                    fabricante_unidade_combo.focus_set()

                return

            # ----------------------------------------------------
            # VALIDAÇÃO: SUPRIMENTOS REM DEVEM ESTAR >= 95%
            # (Aplicável a unidades de imagem avulsas Lexmark)
            # ----------------------------------------------------
            if not eh_canon_dev and self.device:
                dados_dev = self.device.to_dict() if hasattr(self.device, "to_dict") else {}
                supplies_dev = dados_dev.get("supplies", []) or []

                if marca_unidade_imagem == "REM":
                    for sup in supplies_dev:
                        t = self._tipo_consumivel(sup)
                        if t == "unidade_imagem":
                            niv = sup.get("nivel") if sup.get("nivel") is not None else sup.get("percentual")
                            try:
                                niv_f = float(str(niv).replace("%", "").strip()) if niv is not None else 0.0
                            except Exception:
                                niv_f = 0.0
                            if niv_f < 95.0:
                                messagebox.showerror(
                                    "Unidade Não Resetada",
                                    f"A Unidade de Imagem (REM) está com {int(niv_f)}% de vida útil.\n\n"
                                    "Para envio a clientes, suprimentos REM devem estar 100% resetados (mínimo 95%).\n\n"
                                    "Passe a unidade no resetter e clique em Atualizar Coleta antes de gerar o relatório.",
                                    parent=dialogo,
                                )
                                return

            try:

                service.definir_marcas_suprimentos(
                    marca_cartucho,
                    marca_unidade_imagem,
                )

            except ReportError as erro:

                messagebox.showerror(
                    "Configuração e Suprimentos",
                    str(erro),
                    parent=dialogo,
                )

                return

            except Exception as erro:

                messagebox.showerror(
                    "Configuração e Suprimentos",
                    (
                        "Não foi possível definir "
                        "os fabricantes.\n\n"
                        f"{erro}"
                    ),
                    parent=dialogo,
                )

                return

            resultado["confirmado"] = True

            dialogo.destroy()

        ttk.Button(
            botoes,
            text="CANCELAR",
            command=cancelar,
            style="PrinterView.TButton",
        ).grid(
            row=0,
            column=0,
            sticky="w",
        )

        ttk.Button(
            botoes,
            text="CONTINUAR",
            command=continuar,
            style="PrinterView.Supply.TButton",
        ).grid(
            row=0,
            column=1,
            sticky="e",
        )

        dialogo.bind(
            "<Escape>",
            lambda event: cancelar(),
        )

        dialogo.bind(
            "<Return>",
            lambda event: continuar(),
        )

        fabricante_cartucho_combo.focus_set()

        self.wait_window(
            dialogo
        )

        if resultado["confirmado"]:

            continuar_callback()
