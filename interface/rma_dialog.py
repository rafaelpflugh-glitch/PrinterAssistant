"""
============================================================
PRINTER ASSISTANT
JANELA DO RELATÓRIO RMA
============================================================

Parte da PrinterView: usa o device, as cores e os estilos dela.
"""

from tkinter import messagebox
from tkinter import ttk
import time
import tkinter as tk


class RmaDialogMixin:

    def _clicar_relatorio_rma(
        self,
    ):
        rma_t0 = time.perf_counter()

        def rma_tempo(etapa):
            print(
                f"[RMA-TIMER] "
                f"{time.perf_counter() - rma_t0:8.3f}s | "
                f"{etapa}",
                flush=True,
            )

        rma_tempo(
            "ENTROU EM _clicar_relatorio_rma"
        )

        if self.device is None:

            messagebox.showerror(
                "Relatório RMA",
                (
                    "Nenhuma UST está selecionada."
                ),
                parent=self,
            )

            return

        try:

            rma_tempo(
                "ANTES DO IMPORT reports.rma"
            )

            from reports.rma import (
                RMAError,
                preparar_rma,
                gerar_etiqueta_rma,
                imprimir_tspl,
            )

            rma_tempo(
                "DEPOIS DO IMPORT reports.rma"
            )

        except ImportError as erro:

            messagebox.showerror(
                "Relatório RMA",
                (
                    "O módulo de RMA não foi encontrado.\n\n"
                    "Arquivo esperado:\n"
                    "reports/rma.py\n\n"
                    f"{erro}"
                ),
                parent=self,
            )

            return

        try:

            rma_tempo(
                "ANTES DA PRIMEIRA preparar_rma (validação)"
            )

            dados_rma = preparar_rma(
                device=self.device,
                fabricante="LEXMARK",
                lote="",
            )

            rma_tempo(
                "DEPOIS DA PRIMEIRA preparar_rma (validação)"
            )

        except RMAError as erro:

            messagebox.showerror(
                "Relatório RMA",
                str(erro),
                parent=self,
            )

            return

        except Exception as erro:

            messagebox.showerror(
                "Relatório RMA",
                (
                    "Não foi possível preparar "
                    "o Relatório RMA.\n\n"
                    f"{erro}"
                ),
                parent=self,
            )

            return

        dialogo = tk.Toplevel(
            self.winfo_toplevel()
        )

        rma_tempo(
            "JANELA RMA CRIADA"
        )

        dialogo.title(
            "RELATÓRIO RMA"
        )

        dialogo.geometry(
            "480x420"
        )

        dialogo.minsize(
            440,
            390,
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
            padx=25,
            pady=22,
        )

        frame.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        frame.columnconfigure(
            1,
            weight=1,
        )

        tk.Label(
            frame,
            text="RELATÓRIO RMA",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 15, "bold"),
            anchor="w",
        ).grid(
            row=0,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 4),
        )

        tk.Label(
            frame,
            text=(
                "Etiqueta da unidade de imagem"
            ),
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
            anchor="w",
        ).grid(
            row=1,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 18),
        )

        tk.Label(
            frame,
            text="SERIAL",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).grid(
            row=2,
            column=0,
            sticky="w",
            pady=5,
        )

        serial_widget = tk.Text(
            frame,
            height=1,
            font=("Segoe UI", 10, "bold"),
            background=self.COR_PAINEL_2,
            foreground=self.COR_TEXTO,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            padx=8,
            pady=5,
        )

        serial_widget.insert(
            "1.0",
            str(
                dados_rma["serial"]
            ),
        )

        serial_widget.configure(
            state="disabled"
        )

        serial_widget.grid(
            row=2,
            column=1,
            sticky="ew",
            pady=5,
        )

        tk.Label(
            frame,
            text="NÍVEL",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).grid(
            row=3,
            column=0,
            sticky="w",
            pady=5,
        )

        tk.Label(
            frame,
            text=(
                f'{dados_rma["nivel"]:.0f}%'
            ),
            background=self.COR_PAINEL_2,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
            padx=8,
            pady=5,
        ).grid(
            row=3,
            column=1,
            sticky="ew",
            pady=5,
        )

        tk.Label(
            frame,
            text="FABRICANTE",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).grid(
            row=4,
            column=0,
            sticky="w",
            pady=5,
        )

        fabricante_var = tk.StringVar(
            value="LEXMARK"
        )

        fabricante_combo = ttk.Combobox(
            frame,
            textvariable=fabricante_var,
            values=(
                "LEXMARK",
                "GLOBAL",
            ),
            state="readonly",
            font=("Segoe UI", 10),
            style="PrinterView.RMA.TCombobox",
        )

        fabricante_combo.grid(
            row=4,
            column=1,
            sticky="ew",
            pady=5,
        )

        starter_detectado = bool(
            dados_rma.get("started", False)
        )

        starter_texto = dados_rma.get(
            "starter_texto",
            "SIM" if starter_detectado else "NAO",
        )

        starter_var = tk.StringVar(
            value=starter_texto
        )

        tk.Label(
            frame,
            text="STARTER",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).grid(
            row=5,
            column=0,
            sticky="w",
            pady=5,
        )

        starter_combo = ttk.Combobox(
            frame,
            textvariable=starter_var,
            values=(
                "NAO",
                "SIM",
            ),
            state="readonly",
            font=("Segoe UI", 10),
            style="PrinterView.RMA.TCombobox",
        )

        starter_combo.grid(
            row=5,
            column=1,
            sticky="ew",
            pady=5,
        )

        tk.Label(
            frame,
            text="LOTE",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).grid(
            row=6,
            column=0,
            sticky="w",
            pady=5,
        )

        lote_var = tk.StringVar(
            value=""
        )

        lote_entry = tk.Entry(
            frame,
            textvariable=lote_var,
            background=self.COR_PAINEL_2,
            foreground=self.COR_TEXTO,
            insertbackground=self.COR_TEXTO,
            relief="flat",
            font=("Segoe UI", 10),
        )

        lote_entry.grid(
            row=6,
            column=1,
            sticky="ew",
            pady=5,
        )

        tk.Label(
            frame,
            text=(
                "A etiqueta será impressa em:\n"
                "TSC 192.168.14.151:9100\n"
                "100 x 150 mm    •    GAP 2 mm"
            ),
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_FRACO,
            font=("Segoe UI", 8),
            justify="left",
            anchor="w",
        ).grid(
            row=7,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(18, 10),
        )

        resultado = {
            "acao": None,
            "dados": None,
        }

        def preparar():

            rma_tempo(
                "ANTES DA SEGUNDA preparar_rma (botão escolhido)"
            )

            fabricante = (
                fabricante_var.get().strip()
            )

            lote = (
                lote_var.get().strip()
            )

            starter_escolhido = (
                starter_var.get().strip().upper() == "SIM"
            )

            try:

                dados = preparar_rma(
                    device=self.device,
                    fabricante=fabricante,
                    lote=lote,
                    starter_override=starter_escolhido,
                )

                rma_tempo(
                    "DEPOIS DA SEGUNDA preparar_rma (botão escolhido)"
                )

            except RMAError as erro:

                messagebox.showerror(
                    "Relatório RMA",
                    str(erro),
                    parent=dialogo,
                )

                return None

            except Exception as erro:

                messagebox.showerror(
                    "Relatório RMA",
                    (
                        "Erro ao preparar "
                        "a etiqueta RMA.\n\n"
                        f"{erro}"
                    ),
                    parent=dialogo,
                )

                return None

            return dados

        botoes = tk.Frame(
            frame,
            background=self.COR_FUNDO,
        )

        botoes.grid(
            row=8,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=(12, 0),
        )

        botoes.columnconfigure(
            0,
            weight=1,
        )

        def cancelar():

            dialogo.destroy()

        def visualizar():

            rma_tempo(
                "CLIQUE EM VISUALIZAR"
            )

            dados = preparar()

            if dados is None:
                return

            resultado["acao"] = "visualizar"
            resultado["dados"] = dados

            dialogo.destroy()

        def imprimir():

            rma_tempo(
                "CLIQUE EM IMPRIMIR NA JANELA RMA"
            )

            dados = preparar()

            if dados is None:
                return

            resultado["acao"] = "imprimir"
            resultado["dados"] = dados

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
            text="VISUALIZAR",
            command=visualizar,
            style="PrinterView.Report.TButton",
        ).grid(
            row=0,
            column=1,
            padx=(8, 0),
        )

        ttk.Button(
            botoes,
            text="IMPRIMIR",
            command=imprimir,
            style="PrinterView.RMA.TButton",
        ).grid(
            row=0,
            column=2,
            padx=(8, 0),
        )

        lote_entry.focus_set()

        rma_tempo(
            "ANTES DO wait_window — AGUARDANDO AÇÃO DO USUÁRIO"
        )

        self.wait_window(
            dialogo
        )

        rma_tempo(
            "DEPOIS DO wait_window — JANELA RMA FECHOU"
        )

        acao = resultado[
            "acao"
        ]

        dados = resultado[
            "dados"
        ]

        if not acao or dados is None:
            return

        try:

            rma_tempo(
                "ANTES DE gerar_etiqueta_rma"
            )

            tspl = gerar_etiqueta_rma(
                serial=dados["serial"],
                fabricante=dados["fabricante"],
                started=dados["started"],
                nivel=dados["nivel"],
                lote=dados["lote"],
            )

            rma_tempo(
                "DEPOIS DE gerar_etiqueta_rma"
            )

        except RMAError as erro:

            messagebox.showerror(
                "Relatório RMA",
                str(erro),
                parent=self,
            )

            return

        except Exception as erro:

            messagebox.showerror(
                "Relatório RMA",
                (
                    "Não foi possível gerar "
                    "a etiqueta RMA.\n\n"
                    f"{erro}"
                ),
                parent=self,
            )

            return

        if acao == "visualizar":

            texto = (
                "PRINTER ASSISTANT\n"
                "RELATÓRIO RMA\n"
                "\n"
                "----------------------------------------\n"
                f"SERIAL: {dados['serial']}\n"
                f"FABRICANTE: {dados['fabricante']}\n"
                f"STARTER: {dados.get('starter_texto', 'SIM' if dados['started'] else 'NAO')}\n"
                f"DEFEITO: {dados['defeito']}\n"
                f"NIVEL: {dados['nivel']:.0f}%\n"
                "LOTE: ____________________\n"
                "----------------------------------------\n"
                "\n"
                "CÓDIGO DE BARRAS\n"
                f"CODE 128: {dados['serial']}\n"
                "\n"
                "DESTINO:\n"
                "TSC\n"
                "192.168.14.151:9100\n"
                "\n"
                "MÍDIA:\n"
                "100 x 150 mm\n"
                "GAP 2 mm\n"
                "\n"
                "A etiqueta será enviada diretamente "
                "para a TSC.\n"
                "\n"
                "Nenhuma nova coleta será realizada."
            )

            def imprimir_preview_rma():

                rma_tempo(
                    "CLIQUE EM IMPRIMIR NO PREVIEW RMA"
                )

                rma_tempo(
                    "ANTES DE imprimir_tspl (PREVIEW)"
                )

                try:

                    imprimir_tspl(
                        tspl
                    )

                    rma_tempo(
                        "DEPOIS DE imprimir_tspl (PREVIEW) — ETIQUETA ENVIADA"
                    )

                except RMAError as erro:

                    raise erro

                except Exception as erro:

                    raise RMAError(
                        "Não foi possível "
                        "imprimir a etiqueta RMA.\n\n"
                        f"{erro}"
                    ) from erro

            rma_tempo(
                "ANTES DE ABRIR PREVIEW RMA"
            )

            self._abrir_preview(
                "RELATÓRIO RMA",
                texto,
                imprimir_callback=imprimir_preview_rma,
            )

            return

        if acao == "imprimir":

            try:

                rma_tempo(
                    "ANTES DE imprimir_tspl (DIRETO)"
                )

                imprimir_tspl(
                    tspl
                )

                rma_tempo(
                    "DEPOIS DE imprimir_tspl (DIRETO) — ETIQUETA ENVIADA"
                )

            except RMAError as erro:

                messagebox.showerror(
                    "Relatório RMA",
                    str(erro),
                    parent=self,
                )

                return

            except Exception as erro:

                messagebox.showerror(
                    "Relatório RMA",
                    (
                        "Não foi possível "
                        "imprimir a etiqueta RMA.\n\n"
                        f"{erro}"
                    ),
                    parent=self,
                )

                return
