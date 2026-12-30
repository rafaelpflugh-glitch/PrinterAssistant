"""
============================================================
PRINTER ASSISTANT
JANELA DE PRODUÇÃO DE ETIQUETAS
============================================================

Parte da PrinterView: usa o device, as cores e os estilos dela.
"""

from tkinter import messagebox
from tkinter import ttk
import inspect
import threading
import tkinter as tk


class ProducaoDialogMixin:

    def _abrir_producao_etiqueta(self):
        try:
            from reports import producao_etiqueta
        except ImportError as erro:
            messagebox.showerror(
                "Produção de Etiquetas",
                f"Não foi possível carregar o módulo 'reports.producao_etiqueta'.\n\n{erro}",
                parent=self,
            )
            return

        dialogo = tk.Toplevel(self.winfo_toplevel())
        dialogo.title("PRODUÇÃO DE ETIQUETAS")
        dialogo.geometry("560x580")
        dialogo.minsize(520, 550)
        dialogo.resizable(False, False)
        from interface.window_utils import configurar_modal
        configurar_modal(dialogo, self, modal=True)
        dialogo.configure(background=self.COR_FUNDO)

        frame = tk.Frame(dialogo, background=self.COR_FUNDO, padx=22, pady=16)
        frame.pack(fill="both", expand=True)

        tk.Label(
            frame,
            text="PRODUÇÃO DE ETIQUETAS (50x30mm)",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 13, "bold"),
            anchor="w",
        ).pack(anchor="w", pady=(0, 2))

        lbl_status = tk.Label(
            frame,
            text="Verifique os itens abaixo antes de liberar a impressão.",
            background=self.COR_FUNDO,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9),
            anchor="w",
        )
        lbl_status.pack(anchor="w", pady=(0, 10))

        # ----------------------------------------------------
        # CONTROLE DE COLETA DA SESSÃO
        # ----------------------------------------------------
        coleta_confirmada = False

        dados_suprimentos = {
            "toner": {"serial": "", "nivel": None},
            "unidade_imagem": {"serial": "", "nivel": None},
        }

        def _extrair_dados_suprimentos():
            nonlocal dados_suprimentos
            novos = {
                "toner": {"serial": "", "nivel": None},
                "unidade_imagem": {"serial": "", "nivel": None},
            }
            if self.device:
                try:
                    dados_dev = self.device.to_dict() if hasattr(self.device, "to_dict") else {}
                    ident_dict = dados_dev.get("identificacao", {}) or {}
                    serial_impressora = str(
                        ident_dict.get("serial")
                        or ident_dict.get("numero_serie")
                        or (self.device.serial() if callable(getattr(self.device, "serial", None)) else getattr(self.device, "serial", ""))
                        or ""
                    ).strip()

                    def _serial_valido(val):
                        if not val:
                            return ""
                        s_limpo = str(val).strip()
                        if s_limpo.lower() in ("none", "desconhecido", "n/d", "n/a", "null", "sn_indisponivel", ""):
                            return ""
                        if serial_impressora and s_limpo.upper() == serial_impressora.upper():
                            return ""
                        return s_limpo

                    def _extrair_nivel(item):
                        n = item.get("nivel") if isinstance(item, dict) else None
                        if n is None and isinstance(item, dict):
                            n = item.get("percentual")
                        if n is not None:
                            try:
                                return float(str(n).replace("%", "").strip())
                            except Exception:
                                pass
                        return None

                    supplies = dados_dev.get("supplies", []) or []

                    for item in supplies:
                        if isinstance(item, dict):
                            t = self._tipo_consumivel(item)
                            nome_item = str(
                                item.get("nome")
                                or item.get("name")
                                or item.get("descricao")
                                or item.get("description")
                                or ""
                            ).lower()
                            if not t:
                                if "toner" in nome_item or "cartucho" in nome_item or "cartridge" in nome_item:
                                    t = "toner"
                                elif any(k in nome_item for k in ["imagem", "imaging", "drum", "fotocondutor", "photoconductor"]):
                                    t = "unidade_imagem"

                            s = _serial_valido(
                                item.get("numero_serie")
                                or item.get("serial")
                                or item.get("serial_number")
                                or item.get("serialNumber")
                                or item.get("numeroSerie")
                                or item.get("cartridge_serial")
                                or ""
                            )
                            niv = _extrair_nivel(item)

                            if t in novos:
                                if s and not novos[t]["serial"]:
                                    novos[t]["serial"] = s
                                if niv is not None and novos[t]["nivel"] is None:
                                    novos[t]["nivel"] = niv

                    # Fallbacks via atributos diretos no device
                    for attr in ["toner_serial", "serial_toner", "cartridge_serial"]:
                        if hasattr(self.device, attr) and getattr(self.device, attr):
                            val_attr = _serial_valido(getattr(self.device, attr))
                            if val_attr and not novos["toner"]["serial"]:
                                novos["toner"]["serial"] = val_attr

                    for attr in ["drum_serial", "serial_drum", "imaging_serial", "unidade_imagem_serial"]:
                        if hasattr(self.device, attr) and getattr(self.device, attr):
                            val_attr = _serial_valido(getattr(self.device, attr))
                            if val_attr and not novos["unidade_imagem"]["serial"]:
                                novos["unidade_imagem"]["serial"] = val_attr

                    if novos["unidade_imagem"]["nivel"] is None and hasattr(self.device, "drum_life_remaining"):
                        novos["unidade_imagem"]["nivel"] = _extrair_nivel({"nivel": getattr(self.device, "drum_life_remaining")})
                    if novos["toner"]["nivel"] is None and hasattr(self.device, "toner_level"):
                        novos["toner"]["nivel"] = _extrair_nivel({"nivel": getattr(self.device, "toner_level")})

                except Exception as e:
                    print(f"[ERRO EXTRAIR DADOS SUPRIMENTOS] {e}")

            dados_suprimentos = novos

        _extrair_dados_suprimentos()

        campos_frame = tk.Frame(frame, background=self.COR_FUNDO)
        campos_frame.pack(fill="x", pady=(0, 6))
        campos_frame.columnconfigure(1, weight=1)

        tk.Label(campos_frame, text="CONSUMÍVEL", background=self.COR_FUNDO, foreground=self.COR_TEXTO_SECUNDARIO, font=("Segoe UI", 8, "bold"), anchor="w").grid(row=0, column=0, sticky="w", pady=5, padx=(0, 10))
        tipo_var = tk.StringVar(value="Unidade de Imagem")
        tipo_combo = ttk.Combobox(campos_frame, textvariable=tipo_var, values=("Unidade de Imagem", "Cartucho de Toner"), state="readonly", font=("Segoe UI", 10), style="PrinterView.RMA.TCombobox")
        tipo_combo.grid(row=0, column=1, sticky="ew", pady=5)

        tk.Label(campos_frame, text="FABRICANTE", background=self.COR_FUNDO, foreground=self.COR_TEXTO_SECUNDARIO, font=("Segoe UI", 8, "bold"), anchor="w").grid(row=1, column=0, sticky="w", pady=5, padx=(0, 10))
        fabricante_var = tk.StringVar(value="REM")
        fabricante_combo = ttk.Combobox(campos_frame, textvariable=fabricante_var, values=("REM", "LEXMARK", "GLOBAL", "3I", "VRI"), state="readonly", font=("Segoe UI", 10), style="PrinterView.RMA.TCombobox")
        fabricante_combo.grid(row=1, column=1, sticky="ew", pady=5)

        tk.Label(campos_frame, text="SERIAL", background=self.COR_FUNDO, foreground=self.COR_TEXTO_SECUNDARIO, font=("Segoe UI", 8, "bold"), anchor="w").grid(row=2, column=0, sticky="w", pady=5, padx=(0, 10))
        serial_var = tk.StringVar()
        serial_entry = tk.Entry(campos_frame, textvariable=serial_var, background=self.COR_PAINEL_2, foreground=self.COR_TEXTO, insertbackground=self.COR_TEXTO, relief="flat", font=("Segoe UI", 10, "bold"))
        serial_entry.grid(row=2, column=1, sticky="ew", pady=5)

        # ----------------------------------------------------
        # PAINEL DE VERIFICAÇÃO DE BANCADA
        # ----------------------------------------------------
        validacao_frame = tk.LabelFrame(
            frame,
            text="  VERIFICAÇÃO DE BANCADA  ",
            background=self.COR_PAINEL,
            foreground=self.COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=8,
            relief="solid",
            bd=1,
        )
        validacao_frame.pack(fill="x", pady=(6, 10))

        lbl_check_coleta = tk.Label(
            validacao_frame,
            text="⚠️  Coleta na Bancada: PENDENTE (Clique em Atualizar Coleta)",
            background=self.COR_PAINEL,
            foreground=self.COR_ATENCAO,
            font=("Segoe UI", 9, "bold"),
            anchor="w",
            justify="left",
        )
        lbl_check_coleta.pack(fill="x", pady=2)

        lbl_check_serial = tk.Label(
            validacao_frame,
            text="❌  Serial do Consumível: NÃO IDENTIFICADO",
            background=self.COR_PAINEL,
            foreground=self.COR_OFFLINE,
            font=("Segoe UI", 9, "bold"),
            anchor="w",
            justify="left",
        )
        lbl_check_serial.pack(fill="x", pady=2)

        lbl_check_nivel = tk.Label(
            validacao_frame,
            text="⏳  Nível do Consumível: Aguardando verificação...",
            background=self.COR_PAINEL,
            foreground=self.COR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9, "bold"),
            anchor="w",
            justify="left",
        )
        lbl_check_nivel.pack(fill="x", pady=2)

        def _obter_chave_consumivel():
            t = tipo_var.get().strip().lower()
            return "toner" if "toner" in t or "cartucho" in t else "unidade_imagem"

        def _avaliar_validacao(*args):
            chave = _obter_chave_consumivel()
            fabricante = fabricante_var.get().strip().upper()
            serial = serial_var.get().strip()

            item_dados = dados_suprimentos.get(chave, {"serial": "", "nivel": None})
            nivel_num = item_dados.get("nivel")

            # 1. Verificação de Coleta Recente da Sessão
            if coleta_confirmada:
                lbl_check_coleta.config(
                    text="✅  Coleta na Bancada: CONFIRMADA (Peça verificada nesta sessão)",
                    foreground=self.COR_ONLINE,
                )
            else:
                lbl_check_coleta.config(
                    text="⚠️  Coleta na Bancada: PENDENTE (Clique em 'Atualizar Coleta' para validar)",
                    foreground=self.COR_ATENCAO,
                )

            # 2. Verificação de Serial do Consumível
            serial_invalido = (not serial) or (serial.lower() in ["none", "desconhecido", "n/d", "n/a", "sn_indisponivel", "null", ""])
            if not serial_invalido:
                lbl_check_serial.config(
                    text=f"✅  Serial da Peça: {serial} (Identificado)",
                    foreground=self.COR_ONLINE,
                )
            else:
                lbl_check_serial.config(
                    text="❌  Serial da Peça: NÃO IDENTIFICADO (Atualize a coleta)",
                    foreground=self.COR_OFFLINE,
                )

            # 3. Verificação de Reset (Obrigatório >= 95% para REM em Unidade de Imagem)
            trava_nivel_ok = True
            if chave == "unidade_imagem" and "REM" in fabricante:
                if nivel_num is not None and nivel_num >= 95.0:
                    lbl_check_nivel.config(
                        text=f"✅  Nível Unidade de Imagem: {int(nivel_num)}% — RESETADA (Pronta para Produção)",
                        foreground=self.COR_ONLINE,
                    )
                    trava_nivel_ok = True
                else:
                    nivel_txt = f"{int(nivel_num)}%" if nivel_num is not None else "0%"
                    lbl_check_nivel.config(
                        text=f"❌  Nível Unidade de Imagem: {nivel_txt} — NÃO RESETADA (Passe no resetter)",
                        foreground=self.COR_OFFLINE,
                    )
                    trava_nivel_ok = False
            else:
                if nivel_num is not None:
                    lbl_check_nivel.config(
                        text=f"ℹ️  Nível Atual: {int(nivel_num)}% ({fabricante})",
                        foreground=self.COR_DESTAQUE,
                    )
                else:
                    lbl_check_nivel.config(
                        text=f"ℹ️  Nível Atual: N/D ({fabricante})",
                        foreground=self.COR_TEXTO_SECUNDARIO,
                    )
                trava_nivel_ok = True

            todas_travas_ok = bool(coleta_confirmada and (not serial_invalido) and trava_nivel_ok)

            if todas_travas_ok:
                btn_imprimir_etiqueta.config(state="normal", style="PrinterView.Producao.TButton")
                lbl_status.config(
                    text="Tudo certo. Pronto para imprimir a etiqueta.",
                    foreground=self.COR_ONLINE,
                )
            else:
                btn_imprimir_etiqueta.config(state="disabled", style="PrinterView.TButton")
                if not coleta_confirmada:
                    lbl_status.config(
                        text="Clique em 'Atualizar Coleta' para confirmar a peça na bancada.",
                        foreground=self.COR_ATENCAO,
                    )
                elif serial_invalido:
                    lbl_status.config(
                        text="Serial do consumível não identificado. Atualize a coleta.",
                        foreground=self.COR_OFFLINE,
                    )
                elif not trava_nivel_ok:
                    lbl_status.config(
                        text="Unidade não resetada. Passe no resetter e atualize a coleta.",
                        foreground=self.COR_OFFLINE,
                    )

            return todas_travas_ok

        def _ao_mudar_tipo(event=None):
            chave = _obter_chave_consumivel()
            s_atual = dados_suprimentos.get(chave, {}).get("serial", "")
            serial_var.set(s_atual)
            _avaliar_validacao()

        tipo_combo.bind("<<ComboboxSelected>>", _ao_mudar_tipo)
        fabricante_combo.bind("<<ComboboxSelected>>", lambda e: _avaliar_validacao())
        serial_entry.bind("<KeyRelease>", lambda e: _avaliar_validacao())

        tsc_ip = getattr(producao_etiqueta, "TSC_IP", getattr(producao_etiqueta, "PRODUCAO_IP_PADRAO", "192.168.14.111"))
        try:
            if hasattr(producao_etiqueta, "resolver_ip"):
                tsc_ip = producao_etiqueta.resolver_ip(tsc_ip, tipo="producao")
        except Exception:
            pass
        tsc_porta = getattr(producao_etiqueta, "TSC_PORTA", getattr(producao_etiqueta, "PRODUCAO_PORTA_PADRAO", 9100))

        tk.Label(frame, text=f"Destino da impressão: TSC {tsc_ip}:{tsc_porta}", background=self.COR_FUNDO, foreground=self.COR_TEXTO_FRACO, font=("Segoe UI", 8), justify="left", anchor="w").pack(anchor="w", pady=(2, 8))

        botoes_topo = tk.Frame(frame, background=self.COR_FUNDO)
        botoes_topo.pack(fill="x", pady=(0, 6))

        btn_atualizar_coleta = ttk.Button(botoes_topo, text="🔄 Atualizar Coleta (F5)", style="PrinterView.TButton")

        def carregar_dados_impressora():
            if str(btn_atualizar_coleta.cget("state")) == "disabled":
                return
            btn_atualizar_coleta.config(text="Atualizando...", state="disabled")
            lbl_status.config(foreground=self.COR_ATENCAO, text="Coletando PJL + SYSDEBUG + SNMP... aguarde.")
            dialogo.update_idletasks()

            def tarefa_atualizacao():
                try:
                    import asyncio
                    if self.device is None:
                        raise RuntimeError("Nenhuma impressora selecionada.")

                    if hasattr(self.device, "coletar") and callable(self.device.coletar):
                        coro = self.device.coletar()
                        if inspect.isawaitable(coro):
                            asyncio.run(coro)
                    elif hasattr(self.device, "coletar_dados"):
                        self.device.coletar_dados()
                    elif hasattr(self.device, "atualizar_dados"):
                        self.device.atualizar_dados()

                    def atualizar_ui_sucesso():
                        nonlocal coleta_confirmada
                        if self.winfo_exists():
                            self.atualizar(self.device)
                            toplevel = self.winfo_toplevel()
                            if hasattr(toplevel, "lbl_status"):
                                try:
                                    toplevel.lbl_status.config(text="Coleta concluída.")
                                except Exception:
                                    pass
                        if not dialogo.winfo_exists():
                            return
                        coleta_confirmada = True
                        _extrair_dados_suprimentos()
                        _ao_mudar_tipo()
                        btn_atualizar_coleta.config(text="🔄 Atualizar Coleta (F5)", state="normal")
                        _avaliar_validacao()

                    if self.winfo_exists():
                        self.after(0, atualizar_ui_sucesso)

                except Exception as erro:
                    def atualizar_ui_erro(erro=erro):
                        if not dialogo.winfo_exists():
                            return
                        lbl_status.config(foreground=self.COR_OFFLINE, text="Erro ao atualizar coleta.")
                        btn_atualizar_coleta.config(text="🔄 Atualizar Coleta (F5)", state="normal")
                        messagebox.showerror("Erro", f"Falha na atualização:\n{erro}", parent=dialogo)

                    if self.winfo_exists():
                        self.after(0, atualizar_ui_erro)

            threading.Thread(target=tarefa_atualizacao, daemon=True).start()

        btn_atualizar_coleta.config(command=carregar_dados_impressora)
        btn_atualizar_coleta.pack(side="left")
        dialogo.bind("<F5>", lambda e: (carregar_dados_impressora(), "break")[1])

        btn_demonstracao = ttk.Button(botoes_topo, text="Demonstração (F6)", style="PrinterView.TButton")

        def acionar_demonstracao_producao():
            if str(btn_demonstracao.cget("state")) == "disabled":
                return
            btn_demonstracao.config(text="Enviando...", state="disabled")
            dialogo.update_idletasks()

            def tarefa_demo():
                try:
                    from reports.demonstracao import imprimir_relatorio_demonstracao
                    imprimir_relatorio_demonstracao(device=self.device)
                    def sucesso():
                        messagebox.showinfo("Demonstração", "Página de demonstração enviada para a impressora com sucesso!", parent=dialogo)
                        btn_demonstracao.config(text="Demonstração (F6)", state="normal")
                    if dialogo.winfo_exists():
                        dialogo.after(0, sucesso)
                except Exception as e:
                    def erro(e=e):
                        messagebox.showerror("Erro", f"Falha ao enviar a demonstração para a impressora:\n\n{e}", parent=dialogo)
                        btn_demonstracao.config(text="Demonstração (F6)", state="normal")
                    if dialogo.winfo_exists():
                        dialogo.after(0, erro)

            threading.Thread(target=tarefa_demo, daemon=True).start()

        btn_demonstracao.config(command=acionar_demonstracao_producao)
        btn_demonstracao.pack(side="right")
        dialogo.bind("<F6>", lambda e: (acionar_demonstracao_producao(), "break")[1])

        btn_calibrar_prod = ttk.Button(botoes_topo, text="📐 Calibrar GAP", style="PrinterView.TButton")

        def acionar_calibrar_prod():
            if not messagebox.askyesno(
                "Calibrar GAP — Produção",
                f"Enviar calibração de GAP (50×30 mm, 2 colunas) para a TSC {tsc_ip}:{tsc_porta}?\n\n"
                "A impressora avançará 2 a 3 etiquetas para recalibrar o sensor.",
                parent=dialogo,
            ):
                return
            btn_calibrar_prod.config(text="Calibrando...", state="disabled")
            dialogo.update_idletasks()

            def tarefa_calibrar():
                try:
                    from core.tsc_printer import calibrar_gap_perfil
                    info = calibrar_gap_perfil("producao", ip_override=tsc_ip)
                    def ok():
                        if dialogo.winfo_exists():
                            btn_calibrar_prod.config(text="📐 Calibrar GAP", state="normal")
                            messagebox.showinfo(
                                "Calibração Enviada",
                                f"Calibração de GAP enviada com sucesso para {info['ip']}:9100\n"
                                f"({info['largura_mm']}×{info['altura_mm']} mm • GAP {info['gap_mm']:g} mm).",
                                parent=dialogo,
                            )
                    if dialogo.winfo_exists():
                        dialogo.after(0, ok)
                except Exception as err:
                    def falha(err=err):
                        if dialogo.winfo_exists():
                            btn_calibrar_prod.config(text="📐 Calibrar GAP", state="normal")
                            messagebox.showerror("Erro de Calibração", str(err), parent=dialogo)
                    if dialogo.winfo_exists():
                        dialogo.after(0, falha)

            threading.Thread(target=tarefa_calibrar, daemon=True).start()

        btn_calibrar_prod.config(command=acionar_calibrar_prod)
        btn_calibrar_prod.pack(side="right", padx=(0, 6))

        botoes_rodape = tk.Frame(frame, background=self.COR_FUNDO)
        botoes_rodape.pack(fill="x", side="bottom", pady=(4, 0))

        ttk.Separator(frame, orient="horizontal").pack(fill="x", side="bottom", pady=8)

        btn_cancelar = ttk.Button(
            botoes_rodape,
            text="FECHAR",
            style="PrinterView.TButton",
            command=dialogo.destroy
        )
        btn_cancelar.pack(side="left")

        btn_imprimir_etiqueta = ttk.Button(
            botoes_rodape,
            text="IMPRIMIR ETIQUETA",
            style="PrinterView.TButton",
            state="disabled",
        )
        btn_imprimir_etiqueta.pack(side="right")

        def acionar_imprimir_etiqueta():
            if not _avaliar_validacao():
                messagebox.showerror(
                    "Verificação Pendente",
                    "A impressão está bloqueada.\n\n"
                    "Verifique os itens em vermelho/amarelo antes de prosseguir.",
                    parent=dialogo,
                )
                return

            tipo_sel = tipo_var.get().strip()
            fab_sel = fabricante_var.get().strip()
            ser_sel = serial_var.get().strip()

            modelo_maquina = "MX611"
            if self.device:
                try:
                    dados_dev = self.device.to_dict() if hasattr(self.device, "to_dict") else {}
                    ident = dados_dev.get("identificacao", {}) or {}
                    mod_dev = ident.get("modelo") or (
                        self.device.modelo() if callable(getattr(self.device, "modelo", None)) else getattr(self.device, "modelo", "")
                    )
                    if mod_dev and str(mod_dev).strip().lower() not in ("desconhecido", "none", ""):
                        modelo_maquina = str(mod_dev).strip()
                except Exception:
                    pass

            btn_imprimir_etiqueta.config(text="Enviando...", state="disabled")
            dialogo.update_idletasks()

            def tarefa_imprimir():
                try:
                    if hasattr(producao_etiqueta, 'imprimir_relatorio_producao'):
                        producao_etiqueta.imprimir_relatorio_producao(
                            device=self.device,
                            fabricante=fab_sel,
                            tipo="toner" if "toner" in tipo_sel.lower() or "cartucho" in tipo_sel.lower() else "unidade_imagem",
                        )
                    elif hasattr(producao_etiqueta, 'gerar_tspl'):
                        tspl = producao_etiqueta.gerar_tspl(
                            serial=ser_sel,
                            fabricante=fab_sel,
                            tipo=tipo_sel,
                            modelo=modelo_maquina,
                            device=self.device,
                        )
                        producao_etiqueta.imprimir_tspl(tspl)
                    else:
                        raise Exception("Módulo de produção de etiquetas não possui função de impressão.")

                    def sucesso():
                        messagebox.showinfo("Sucesso", "Etiqueta enviada para a impressora TSC com sucesso!", parent=dialogo)
                        btn_imprimir_etiqueta.config(text="IMPRIMIR ETIQUETA", state="normal")

                    if dialogo.winfo_exists():
                        dialogo.after(0, sucesso)

                except Exception as e:
                    def erro(e=e):
                        messagebox.showerror("Erro", f"Falha ao imprimir a etiqueta:\n\n{e}", parent=dialogo)
                        btn_imprimir_etiqueta.config(text="IMPRIMIR ETIQUETA", state="normal")

                    if dialogo.winfo_exists():
                        dialogo.after(0, erro)

            threading.Thread(target=tarefa_imprimir, daemon=True).start()

        btn_imprimir_etiqueta.config(command=acionar_imprimir_etiqueta)

        # Inicializa campos e avalia verificações no estado inicial (coleta_confirmada = False)
        _ao_mudar_tipo()
        _avaliar_validacao()
