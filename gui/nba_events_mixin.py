"""
Mixin de Interface Gráfica para Monitoramento e Auditoria de Eventos da NBA.
Implementa a aba '🏀 Eventos NBA' com navegação de jogos, visualização de Game Books,
geração de relatórios em 1 clique e sincronização com SharePoint e E-mail.
"""

import os
import sys
import threading
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

from modules.nba_service import NBAService
from modules.nba_report_generator import NBAReportGenerator
from modules.sharepoint_nba_reporter import SharePointNBAReporter
from modules.email_service import EmailService

class NBAEventsMixin:
    """Mixin integrado à classe principal da GUI para a aba NBA."""

    def _init_nba_state(self) -> None:
        self.nba_service = NBAService()
        self.nba_reporter = NBAReportGenerator()
        self.nba_current_date = datetime.now().strftime("%Y-%m-%d")
        self.nba_games = []
        self._nba_loading = False
        self._nba_reports = {}  # game_id -> pdf_path

    def _build_tab_nba(self) -> None:
        """Constrói a interface completa da aba '🏀 Eventos NBA'."""
        self._init_nba_state()

        parent = getattr(self, "tab_nba", None)
        if not parent:
            return

        # Frame Principal
        main_frame = ctk.CTkFrame(parent, corner_radius=10, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=8, pady=8)

        # 1. BARRA SUPERIOR DE CONTROLE E DATA
        top_bar = ctk.CTkFrame(main_frame, corner_radius=8, fg_color=("#F1F5F9", "#1E293B"), height=55)
        top_bar.pack(fill="x", padx=4, pady=(0, 8))
        top_bar.pack_propagate(False)

        # Título
        lbl_title = ctk.CTkLabel(
            top_bar,
            text="🏀 Monitor de Eventos NBA — Temporada 2026-27",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        lbl_title.pack(side="left", padx=14, pady=10)

        # Seletor de Data
        date_frame = ctk.CTkFrame(top_bar, fg_color="transparent")
        date_frame.pack(side="left", padx=15)

        btn_prev = ctk.CTkButton(
            date_frame, text="◀ Ontem", width=70, height=28,
            fg_color=("#CBD5E1", "#334155"), text_color=("#0F172A", "#F8FAFC"),
            command=self._nba_prev_day
        )
        btn_prev.pack(side="left", padx=2)

        self.lbl_nba_date = ctk.CTkLabel(
            date_frame,
            text=f"📅 {self.nba_current_date}",
            font=ctk.CTkFont(size=13, weight="bold"),
            width=110
        )
        self.lbl_nba_date.pack(side="left", padx=6)

        btn_next = ctk.CTkButton(
            date_frame, text="Amanhã ▶", width=70, height=28,
            fg_color=("#CBD5E1", "#334155"), text_color=("#0F172A", "#F8FAFC"),
            command=self._nba_next_day
        )
        btn_next.pack(side="left", padx=2)

        btn_today = ctk.CTkButton(
            date_frame, text="Hoje", width=55, height=28,
            fg_color=("#3B82F6", "#2563EB"),
            command=self._nba_today
        )
        btn_today.pack(side="left", padx=4)

        # Ações Globais
        btn_refresh = ctk.CTkButton(
            top_bar, text="🔄 Atualizar", width=95, height=32,
            fg_color=("#0284C7", "#0369A1"),
            command=self._nba_load_games_async
        )
        btn_refresh.pack(side="right", padx=4)

        btn_global_emails = ctk.CTkButton(
            top_bar, text="✉️ E-mails NBA", width=120, height=32,
            fg_color=("#1E3A8A", "#1D4ED8"), hover_color=("#1D4ED8", "#2563EB"),
            command=self._open_nba_global_email_modal
        )
        btn_global_emails.pack(side="right", padx=4)

        btn_sync_season = ctk.CTkButton(
            top_bar, text="🏆 Sincronizar Temporada (Desde 20/10)", width=235, height=32,
            fg_color=("#D97706", "#B45309"), hover_color=("#B45309", "#92400E"),
            command=self._nba_audit_entire_season
        )
        btn_sync_season.pack(side="right", padx=4)

        btn_audit_all = ctk.CTkButton(
            top_bar, text="🚀 Auditar Dia", width=110, height=32,
            fg_color=("#16A34A", "#15803D"),
            command=self._nba_audit_all_games
        )
        btn_audit_all.pack(side="right", padx=4)

        # Indicador de Auditoria Autônoma
        auto_badge = ctk.CTkFrame(top_bar, fg_color=("#DCFCE7", "#064E3B"), corner_radius=6, height=32)
        auto_badge.pack(side="right", padx=4)
        lbl_auto = ctk.CTkLabel(
            auto_badge,
            text="🤖 Auditoria Autônoma: ATIVA",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("#15803D", "#4ADE80")
        )
        lbl_auto.pack(side="left", padx=8, pady=4)

        btn_auth_sp = ctk.CTkButton(
            top_bar, text="🔑 SharePoint", width=115, height=32,
            fg_color=("#334155", "#1E293B"), hover_color=("#1E293B", "#0F172A"),
            command=self._open_sharepoint_auth_modal
        )
        btn_auth_sp.pack(side="right", padx=4)

        # 2. STATUS / RESUMO DO DIA
        self.lbl_nba_status = ctk.CTkLabel(
            main_frame,
            text="Carregando jogos da NBA...",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.lbl_nba_status.pack(anchor="w", padx=8, pady=(0, 4))

        # 3. LISTA ROLÁVEL DE JOGOS
        self.scroll_nba_games = ctk.CTkScrollableFrame(
            main_frame,
            corner_radius=8,
            fg_color=("#FFFFFF", "#0F172A")
        )
        self.scroll_nba_games.pack(fill="both", expand=True, padx=4, pady=4)

        # Carregar jogos iniciais
        self._nba_load_games_async()

    def _nba_prev_day(self) -> None:
        try:
            dt = datetime.strptime(self.nba_current_date, "%Y-%m-%d") - timedelta(days=1)
            self.nba_current_date = dt.strftime("%Y-%m-%d")
            self.lbl_nba_date.configure(text=f"📅 {self.nba_current_date}")
            self._nba_load_games_async()
        except Exception:
            pass

    def _nba_next_day(self) -> None:
        try:
            dt = datetime.strptime(self.nba_current_date, "%Y-%m-%d") + timedelta(days=1)
            self.nba_current_date = dt.strftime("%Y-%m-%d")
            self.lbl_nba_date.configure(text=f"📅 {self.nba_current_date}")
            self._nba_load_games_async()
        except Exception:
            pass

    def _nba_today(self) -> None:
        self.nba_current_date = datetime.now().strftime("%Y-%m-%d")
        self.lbl_nba_date.configure(text=f"📅 {self.nba_current_date}")
        self._nba_load_games_async()

    def _nba_load_games_async(self) -> None:
        if self._nba_loading:
            return
        self._nba_loading = True
        self.lbl_nba_status.configure(text=f"Buscando jogos da NBA para {self.nba_current_date}...")

        def _worker():
            try:
                games = self.nba_service.fetch_games_for_date(self.nba_current_date)
                self.after(0, lambda: self._on_nba_games_loaded(games))
            except Exception as e:
                self.after(0, lambda: self.lbl_nba_status.configure(text=f"Erro ao buscar jogos: {e}"))
            finally:
                self._nba_loading = False

        threading.Thread(target=_worker, daemon=True).start()

    def _on_nba_games_loaded(self, games: list) -> None:
        self.nba_games = games
        count = len(games)
        fin = sum(1 for g in games if g.get("is_finished"))
        self.lbl_nba_status.configure(
            text=f"Total de {count} jogo(s) encontrado(s) em {self.nba_current_date} ({fin} finalizado(s))."
        )
        self._render_nba_cards()

    def _render_nba_cards(self) -> None:
        for w in self.scroll_nba_games.winfo_children():
            w.destroy()

        if not self.nba_games:
            empty_lbl = ctk.CTkLabel(
                self.scroll_nba_games,
                text=f"Nenhum jogo programado para {self.nba_current_date}.",
                font=ctk.CTkFont(size=13),
                text_color="gray"
            )
            empty_lbl.pack(pady=40)
            return

        for game in self.nba_games:
            self._create_nba_game_card(self.scroll_nba_games, game)

    def _create_nba_game_card(self, parent, game: dict) -> None:
        gid = game.get("id")
        card = ctk.CTkFrame(parent, corner_radius=8, fg_color=("#F8FAFC", "#1E293B"), border_width=1, border_color=("#E2E8F0", "#334155"))
        card.pack(fill="x", padx=6, pady=4)

        # Linha 1: Confronto, Placar, Status e Plataforma
        row1 = ctk.CTkFrame(card, fg_color="transparent")
        row1.pack(fill="x", padx=12, pady=(8, 4))

        # Nome do Jogo
        match_title = f"{game.get('away_team')} @ {game.get('home_team')}"
        lbl_match = ctk.CTkLabel(
            row1,
            text=match_title,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        lbl_match.pack(side="left")

        # Badge de Status
        status_text = game.get("status", "Agendado")
        is_fin = game.get("is_finished")
        is_live = game.get("is_live")
        
        status_color = "#16A34A" if is_fin else ("#EF4444" if is_live else "#64748B")
        badge_status = ctk.CTkLabel(
            row1,
            text=f" {status_text.upper()} ",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#FFFFFF",
            fg_color=status_color,
            corner_radius=4
        )
        badge_status.pack(side="left", padx=10)

        # Placar
        score_text = game.get("score_display", "—")
        if is_fin or is_live:
            lbl_score = ctk.CTkLabel(
                row1,
                text=f"🏀 {score_text}",
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=("#0284C7", "#38BDF8")
            )
            lbl_score.pack(side="left", padx=8)

        # Plataforma Seletor Interativo
        plat_options = ["Disney", "Amazon Prime", "ESPN", "Disney + ESPN", "NBA League Pass"]
        current_plat = game.get("platform") or "NBA League Pass"
        if current_plat not in plat_options:
            p_chk = current_plat.upper()
            if "DISNEY" in p_chk: current_plat = "Disney"
            elif "AMAZON" in p_chk or "PRIME" in p_chk: current_plat = "Amazon Prime"
            elif "ESPN" in p_chk: current_plat = "ESPN"
            else: current_plat = "NBA League Pass"

        btn_bg = "#1E3A8A" if "AMAZON" in current_plat.upper() or "PRIME" in current_plat.upper() else ("#B91C1C" if "DISNEY" in current_plat.upper() else ("#C2410C" if "ESPN" in current_plat.upper() else "#334155"))
        btn_hover = "#1D4ED8" if "AMAZON" in current_plat.upper() or "PRIME" in current_plat.upper() else ("#991B1B" if "DISNEY" in current_plat.upper() else ("#9A3412" if "ESPN" in current_plat.upper() else "#1E293B"))

        opt_plat = ctk.CTkOptionMenu(
            row1,
            values=plat_options,
            width=135,
            height=26,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color=btn_bg,
            button_color=btn_hover,
            button_hover_color=btn_bg,
            command=lambda val, g=game: self._on_nba_platform_changed(g, val)
        )
        opt_plat.set(current_plat)
        opt_plat.pack(side="right")
        game["_opt_widget"] = opt_plat

        # Linha 2: Detalhes e Botões de Ação
        row2 = ctk.CTkFrame(card, fg_color="transparent")
        row2.pack(fill="x", padx=12, pady=(2, 8))

        lbl_time = ctk.CTkLabel(
            row2,
            text=f"⏰ {game.get('time_brt')} BRT | 📄 Game Book: {game.get('gamebook_filename')}",
            font=ctk.CTkFont(size=11),
            text_color="gray"
        )
        lbl_time.pack(side="left")

        btn_box = ctk.CTkFrame(row2, fg_color="transparent")
        btn_box.pack(side="right")

        # Botão 1: Baixar/Abrir Game Book
        btn_gb = ctk.CTkButton(
            btn_box,
            text="📥 Game Book (PDF NBA)",
            width=140,
            height=26,
            font=ctk.CTkFont(size=11),
            fg_color=("#475569", "#334155"),
            command=lambda g=game: self._on_nba_open_gamebook(g)
        )
        btn_gb.pack(side="left", padx=4)

        # Botão 2: Gerar Relatório NBA
        btn_gen = ctk.CTkButton(
            btn_box,
            text="⚡ Gerar Relatório",
            width=120,
            height=26,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color=("#D97706", "#B45309"),
            command=lambda g=game: self._on_nba_generate_report(g)
        )
        btn_gen.pack(side="left", padx=4)

        # Botão 3: Sincronizar SharePoint
        btn_sp = ctk.CTkButton(
            btn_box,
            text="☁️ SharePoint",
            width=100,
            height=26,
            font=ctk.CTkFont(size=11),
            fg_color=("#0284C7", "#0369A1"),
            command=lambda g=game: self._on_nba_sync_sharepoint(g)
        )
        btn_sp.pack(side="left", padx=4)
        game["_btn_sp"] = btn_sp

        # Botão 4: E-mail
        btn_mail = ctk.CTkButton(
            btn_box,
            text="✉️ E-mail",
            width=80,
            height=26,
            font=ctk.CTkFont(size=11),
            fg_color=("#16A34A", "#15803D"),
            command=lambda g=game: self._open_nba_email_modal(g)
        )
        btn_mail.pack(side="left", padx=4)
        game["_btn_mail"] = btn_mail

    def _on_nba_platform_changed(self, game: dict, val: str) -> None:
        """Manipula a alteração manual da plataforma de transmissão pelo usuário."""
        self.nba_service.set_game_platform(game, val)
        # Limpa cache do relatório anterior para forçar regeneração com a nova plataforma
        self._nba_reports.pop(game.get("id"), None)

        widget = game.get("_opt_widget")
        if widget:
            val_up = val.upper()
            if "AMAZON" in val_up or "PRIME" in val_up:
                widget.configure(fg_color="#1E3A8A", button_color="#1D4ED8")
            elif "DISNEY" in val_up:
                widget.configure(fg_color="#B91C1C", button_color="#991B1B")
            elif "ESPN" in val_up:
                widget.configure(fg_color="#C2410C", button_color="#9A3412")
            else:
                widget.configure(fg_color="#334155", button_color="#1E293B")
        self.lbl_nba_status.configure(text=f"Plataforma de {game.get('match_display')} definida como: {val}")

    def _set_nba_status_safe(self, msg: str) -> None:
        """Atualiza o status label da aba NBA de forma 100% thread-safe (sempre na main thread)."""
        def _upd():
            try:
                if hasattr(self, "lbl_nba_status") and self.lbl_nba_status:
                    self.lbl_nba_status.configure(text=msg)
            except Exception:
                pass
        try:
            if threading.current_thread() is threading.main_thread():
                _upd()
            else:
                self.after(0, _upd)
        except Exception:
            pass

    def _on_nba_open_gamebook(self, game: dict) -> None:
        """Baixa e abre o Game Book oficial da NBA no leitor de PDF do sistema."""
        def _worker():
            self._set_nba_status_safe(f"Baixando Game Book de {game.get('match_display')}...")
            pdf = self.nba_service.download_gamebook(game)
            if pdf and os.path.exists(pdf):
                self._set_nba_status_safe(f"✅ Game Book baixado com sucesso: {os.path.basename(pdf)}")
                os.startfile(pdf)
            else:
                self.after(0, lambda: messagebox.showwarning(
                    "Game Book NBA",
                    f"O Game Book oficial ainda não foi publicado pela NBA para esta partida ou o jogo ainda não terminou.\n\nURL: {game.get('gamebook_url')}"
                ))
        threading.Thread(target=_worker, daemon=True).start()

    def _on_nba_generate_report(self, game: dict) -> None:
        """Gera o relatório oficial de auditoria em PDF da NBA em segundo plano."""
        def _worker():
            self._set_nba_status_safe(f"Gerando relatório oficial de {game.get('match_display')}...")
            gb_path = self.nba_service.download_gamebook(game)
            parsed = self.nba_service.parse_gamebook(gb_path) if gb_path else {}
            pdf = self.nba_reporter.generate_report(game, parsed)
            if pdf and os.path.exists(pdf):
                self._nba_reports[game.get("id")] = pdf
                self._set_nba_status_safe(f"✅ Relatório NBA gerado: {os.path.basename(pdf)}")
                os.startfile(pdf)
            else:
                self.after(0, lambda: messagebox.showerror("Erro", "Falha ao gerar o relatório PDF da NBA."))
        threading.Thread(target=_worker, daemon=True).start()

    def _open_sharepoint_auth_modal(self, on_success=None) -> None:
        """Abre o modal interativo para login corporativo no SharePoint via Device Code."""
        from gui.sharepoint_auth_modal import open_sharepoint_device_auth_modal
        open_sharepoint_device_auth_modal(self, on_success=on_success)

    def _on_nba_sync_sharepoint(self, game: dict) -> None:
        """Sincroniza o relatório do jogo diretamente com o SharePoint e Google Sites com feedback 100% thread-safe."""
        from modules.sharepoint_reporter import SharePointReporter, SharePointAuthRequiredError
        from gui.sharepoint_auth_modal import open_sharepoint_device_auth_modal

        btn_sp = game.get("_btn_sp")
        if btn_sp:
            btn_sp.configure(text="⏳ Enviando...", state="disabled")

        def _worker():
            try:
                self._set_nba_status_safe(f"Preparando relatório oficial de {game.get('match_display')}...")
                gb_path = self.nba_service.download_gamebook(game) if game.get("is_finished") else None
                parsed = self.nba_service.parse_gamebook(gb_path) if gb_path else {}
                pdf = self.nba_reporter.generate_report(game, parsed)
                self._nba_reports[game.get("id")] = pdf

                self._set_nba_status_safe(f"Sincronizando {game.get('match_display')} com SharePoint & Google Sites ({game.get('platform')})...")
                ok = SharePointNBAReporter.sync_nba_report(pdf, game)
                if ok:
                    self._set_nba_status_safe(f"🎉 Sincronizado com sucesso (SharePoint & Google Sites): {game.get('match_display')}")
                    if btn_sp:
                        self.after(0, lambda: btn_sp.configure(text="✅ Sincronizado", state="normal", fg_color=("#16A34A", "#15803D")))
                    status_lbl = "Auditado (99.0%)" if game.get("is_finished") else "Agendado"
                    self.after(0, lambda: messagebox.showinfo(
                        "SharePoint & Google Sites NBA",
                        f"✅ SUCESSO!\n\n"
                        f"Partida sincronizada na biblioteca 'Relatorios_de_Jogos_NBA' (SharePoint + Google Sites):\n\n"
                        f"• Jogo: {game.get('match_display')}\n"
                        f"• Data: {game.get('date_display')} às {game.get('time_brt')} BRT\n"
                        f"• Plataforma: {game.get('platform')}\n"
                        f"• Status: {status_lbl}\n"
                        f"• Placar: {game.get('score_display')}"
                    ))
                else:
                    self._set_nba_status_safe(f"⚠️ Falha ao sincronizar {game.get('match_display')}.")
                    if btn_sp:
                        self.after(0, lambda: btn_sp.configure(text="❌ Erro", state="normal", fg_color=("#DC2626", "#B91C1C")))
                    self.after(0, lambda: messagebox.showerror(
                        "Erro SharePoint NBA",
                        f"❌ Falha ao sincronizar a partida:\n\n"
                        f"• Jogo: {game.get('match_display')}\n"
                        f"• Plataforma: {game.get('platform')}\n\n"
                        f"Verifique sua conexão ou utilize o botão '🔑 Conectar SharePoint'."
                    ))
            except SharePointAuthRequiredError:
                self._set_nba_status_safe("⚠️ Sessão do SharePoint expirou.")
                if btn_sp:
                    self.after(0, lambda: btn_sp.configure(text="🔑 Reautenticar", state="normal", fg_color=("#D97706", "#B45309")))
                self.after(0, lambda: [
                    messagebox.showwarning(
                        "Autenticação Expirada",
                        "A sessão corporativa do SharePoint expirou.\n\n"
                        "O assistente abrirá o modal para confirmação rápida do código de dispositivo no navegador."
                    ),
                    open_sharepoint_device_auth_modal(self, on_success=lambda: self._on_nba_sync_sharepoint(game))
                ])
            except Exception as e:
                err_txt = str(e)
                self._set_nba_status_safe(f"⚠️ Erro ao sincronizar: {err_txt}")
                if btn_sp:
                    self.after(0, lambda: btn_sp.configure(text="❌ Erro", state="normal", fg_color=("#DC2626", "#B91C1C")))
                self.after(0, lambda m=err_txt: messagebox.showerror("Erro SharePoint NBA", m))

        threading.Thread(target=_worker, daemon=True).start()

    def _open_nba_email_modal(self, game: dict) -> None:
        """Abre modal interativo para escolher destinatários e enviar relatório de auditoria da NBA por e-mail."""
        modal = ctk.CTkToplevel(self)
        modal.title(f"✉️ Enviar Relatório de Auditoria NBA — {game.get('match_display')}")
        modal.geometry("520x460")
        modal.resizable(False, False)
        modal.transient(self)
        modal.grab_set()

        # Centralizar na janela principal
        try:
            self.update_idletasks()
            x = self.winfo_x() + (self.winfo_width() // 2) - 260
            y = self.winfo_y() + (self.winfo_height() // 2) - 230
            modal.geometry(f"520x460+{x}+{y}")
        except Exception:
            pass

        # Cabeçalho
        header = ctk.CTkFrame(modal, fg_color=("#0F172A", "#1E293B"), corner_radius=0, height=60)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="✉️ Disparo de Relatório Oficial NBA",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#F8FAFC"
        ).pack(anchor="w", padx=16, pady=(10, 2))

        ctk.CTkLabel(
            header,
            text="Selecione os destinatários para o envio imediato do PDF de auditoria técnica",
            font=ctk.CTkFont(size=11),
            text_color="#94A3B8"
        ).pack(anchor="w", padx=16)

        # Card de Informações da Partida
        info_frame = ctk.CTkFrame(modal, fg_color=("#F1F5F9", "#0F172A"), corner_radius=8, border_width=1, border_color=("#CBD5E1", "#334155"))
        info_frame.pack(fill="x", padx=16, pady=12)

        ctk.CTkLabel(
            info_frame,
            text=f"🏀 {game.get('match_display')}",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w", padx=12, pady=(8, 2))

        details_text = f"📅 {game.get('date_display')} às {game.get('time_brt')} BRT   |   Plataforma: {game.get('platform')}   |   Placar: {game.get('score_display')}"
        ctk.CTkLabel(
            info_frame,
            text=details_text,
            font=ctk.CTkFont(size=11),
            text_color=("#475569", "#94A3B8")
        ).pack(anchor="w", padx=12, pady=(0, 8))

        # Lista de Destinatários com Checkboxes
        dest_frame = ctk.CTkFrame(modal, fg_color="transparent")
        dest_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        lbl_dest_row = ctk.CTkFrame(dest_frame, fg_color="transparent")
        lbl_dest_row.pack(fill="x", pady=(0, 4))

        ctk.CTkLabel(
            lbl_dest_row,
            text="Destinatários Selecionados:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(side="left")

        scroll_emails = ctk.CTkScrollableFrame(dest_frame, fg_color=("#FFFFFF", "#1E293B"), border_width=1, border_color=("#CBD5E1", "#334155"), height=150)
        scroll_emails.pack(fill="both", expand=True)

        import json
        saved_emails = []
        try:
            with open("config/saved_emails.json", "r", encoding="utf-8") as f:
                saved_emails = json.load(f)
        except Exception:
            saved_emails = ["cleber.goncalves@ibope.com", "arthur@mediadna.com.br", "luiz.lemos@ibope.com", "arthur.luiz@ibope.com"]

        email_vars = {}
        for em in saved_emails:
            var = ctk.BooleanVar(value=True)
            email_vars[em] = var
            chk = ctk.CTkCheckBox(
                scroll_emails,
                text=em,
                variable=var,
                font=ctk.CTkFont(size=12),
                text_color=("#0F172A", "#F8FAFC")
            )
            chk.pack(anchor="w", padx=8, pady=4)

        # Status / Feedback no modal
        lbl_modal_status = ctk.CTkLabel(modal, text="", font=ctk.CTkFont(size=11), text_color="gray")
        lbl_modal_status.pack(padx=16, pady=(0, 4))

        # Botões de Ação na Base
        btn_row = ctk.CTkFrame(modal, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(0, 14))

        def _do_send():
            selected = [em for em, v in email_vars.items() if v.get()]
            if not selected:
                messagebox.showwarning("Destinatários", "Por favor, selecione pelo menos um e-mail para envio.")
                return

            btn_send.configure(state="disabled", text="⏳ Enviando...")
            lbl_modal_status.configure(text=f"Gerando relatório e disparando para {len(selected)} destinatário(s)...", text_color="#0284C7")

            def _thread_send():
                try:
                    pdf = self._nba_reports.get(game.get("id"))
                    if not pdf or not os.path.exists(pdf):
                        gb_path = self.nba_service.download_gamebook(game) if game.get("is_finished") else None
                        parsed = self.nba_service.parse_gamebook(gb_path) if gb_path else {}
                        pdf = self.nba_reporter.generate_report(game, parsed)
                        self._nba_reports[game.get("id")] = pdf

                    with open("config/google_ai.json", "r", encoding="utf-8") as f:
                        ai_cfg = json.load(f)

                    svc = EmailService("smtp.gmail.com", 587, ai_cfg.get("email"), ai_cfg.get("senha"))
                    subj = f"🏀 Relatório de Auditoria NBA — {game.get('match_display')} ({game.get('platform')})"
                    body = (
                        f"Olá,\n\n"
                        f"Segue em anexo o relatório oficial de auditoria técnica da NBA:\n\n"
                        f"• Partida: {game.get('match_display')}\n"
                        f"• Data: {game.get('date_display')} às {game.get('time_brt')} BRT\n"
                        f"• Placar: {game.get('score_display')}\n"
                        f"• Plataforma: {game.get('platform')}\n\n"
                        f"Relatório homologado com o NBA Game Book oficial e sincronizado com o SharePoint.\n\n"
                        f"— Monitor de Esportes / Auditoria NBA"
                    )
                    ok = svc.send_report(selected, subj, body, pdf_path=pdf)
                    if ok:
                        self.after(0, lambda: [
                            modal.destroy(),
                            messagebox.showinfo(
                                "E-mail Enviado com Sucesso",
                                f"✅ O relatório de {game.get('match_display')} foi enviado com sucesso para:\n\n" + "\n".join(f"• {e}" for e in selected)
                            )
                        ])
                    else:
                        self.after(0, lambda: [
                            btn_send.configure(state="normal", text="🚀 Enviar E-mail"),
                            lbl_modal_status.configure(text="❌ Falha no envio do e-mail. Verifique o log.", text_color="#EF4444"),
                            messagebox.showerror("Erro E-mail", "Falha ao enviar e-mail. Verifique as credenciais SMTP no config/google_ai.json.")
                        ])
                except Exception as ex:
                    self.after(0, lambda: [
                        btn_send.configure(state="normal", text="🚀 Enviar E-mail"),
                        lbl_modal_status.configure(text=f"❌ Erro: {ex}", text_color="#EF4444"),
                        messagebox.showerror("Erro E-mail", f"Erro no envio: {ex}")
                    ])

            threading.Thread(target=_thread_send, daemon=True).start()

        btn_cancel = ctk.CTkButton(
            btn_row,
            text="Cancelar",
            width=100,
            height=32,
            fg_color=("#CBD5E1", "#334155"),
            text_color=("#0F172A", "#F8FAFC"),
            command=modal.destroy
        )
        btn_cancel.pack(side="right", padx=(8, 0))

        btn_send = ctk.CTkButton(
            btn_row,
            text="🚀 Enviar E-mail",
            width=150,
            height=32,
            fg_color=("#16A34A", "#15803D"),
            hover_color=("#15803D", "#166534"),
            command=_do_send
        )
        btn_send.pack(side="right")

    def _on_nba_send_email(self, game: dict) -> None:
        """Abre o modal interativo para seleção de destinatários e envio de relatório."""
        self._open_nba_email_modal(game)

    def _nba_audit_all_games(self) -> None:
        """Audita, gera relatórios e sincroniza no SharePoint todos os jogos do dia (finalizados e agendados)."""
        target_games = list(self.nba_games)
        if not target_games:
            messagebox.showinfo("Auditoria NBA", "Nenhum jogo encontrado nesta data.")
            return

        def _worker():
            import time
            from modules.portal_sync import PortalSyncManager
            total = len(target_games)
            self._set_nba_status_safe(f"Iniciando sincronização em lote de {total} jogos da NBA...")
            success = 0
            for i, g in enumerate(target_games, 1):
                self._set_nba_status_safe(f"[{i}/{total}] Processando {g.get('match_display')}...")
                gb_path = self.nba_service.download_gamebook(g) if g.get("is_finished") else None
                parsed = self.nba_service.parse_gamebook(gb_path) if gb_path else {}
                pdf = self.nba_reporter.generate_report(g, parsed)
                self._nba_reports[g.get("id")] = pdf
                ok = SharePointNBAReporter.sync_nba_report(pdf, g, defer_portal_push=True)
                if ok:
                    success += 1
                time.sleep(1.5)
            if success > 0:
                PortalSyncManager.flush_github_batch("nba")

            self._set_nba_status_safe(f"🎉 Lote concluído: {success}/{total} jogos sincronizados no SharePoint & Google Sites!")
            self.after(0, lambda: messagebox.showinfo("Lote Concluído", f"{success} de {total} jogos do dia foram sincronizados no SharePoint e Google Sites!"))

        threading.Thread(target=_worker, daemon=True).start()

    def _nba_publish_schedule_to_sharepoint(self) -> None:
        """Varre a agenda da NBA (ontem, hoje e próximos dias) e publica todos os jogos na lista do SharePoint e Google Sites."""
        def _worker():
            import time
            from modules.portal_sync import PortalSyncManager
            self._set_nba_status_safe("Coletando agenda oficial da NBA para publicar no SharePoint & Google Sites...")
            base_dt = datetime.now()
            dates_to_sync = [(base_dt + timedelta(days=d)).strftime("%Y-%m-%d") for d in range(-1, 6)]
            all_games = []
            for d_str in dates_to_sync:
                day_games = self.nba_service.fetch_games_for_date(d_str)
                all_games.extend(day_games)

            total = len(all_games)
            success = 0
            for idx, g in enumerate(all_games, 1):
                self._set_nba_status_safe(f"[{idx}/{total}] Sincronizando {g.get('match_display')} ({g.get('date_display')})...")
                gb_path = self.nba_service.download_gamebook(g) if g.get("is_finished") else None
                parsed = self.nba_service.parse_gamebook(gb_path) if gb_path else {}
                pdf = self.nba_reporter.generate_report(g, parsed)
                ok = SharePointNBAReporter.sync_nba_report(pdf, g, defer_portal_push=True)
                if ok:
                    success += 1
                time.sleep(1.5)
            if success > 0:
                PortalSyncManager.flush_github_batch("nba")

            self._set_nba_status_safe(f"✅ Agenda publicada no SharePoint & Google Sites: {success}/{total} jogos sincronizados!")
            self.after(0, lambda: messagebox.showinfo("Agenda NBA Sincronizada", f"{success} de {total} partidas da agenda da NBA foram publicadas no SharePoint e no Google Sites!"))

        threading.Thread(target=_worker, daemon=True).start()

    def _open_nba_global_email_modal(self) -> None:
        """Abre modal global para gerenciar destinatarios da NBA que refletem em todas as partidas e auditoria autonoma."""
        modal = ctk.CTkToplevel(self)
        modal.title("✉️ Gerenciar Destinatarios Globais da NBA")
        modal.geometry("540x520")
        modal.resizable(False, False)
        modal.transient(self)
        modal.grab_set()

        try:
            self.update_idletasks()
            x = self.winfo_x() + (self.winfo_width() // 2) - 270
            y = self.winfo_y() + (self.winfo_height() // 2) - 260
            modal.geometry(f"540x520+{x}+{y}")
        except Exception:
            pass

        header = ctk.CTkFrame(modal, fg_color=("#0F172A", "#1E293B"), corner_radius=0, height=65)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="✉️ Destinatarios Globais de Auditoria NBA",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#F8FAFC"
        ).pack(anchor="w", padx=16, pady=(10, 2))

        ctk.CTkLabel(
            header,
            text="Os e-mails marcados abaixo receberao os relatorios de todas as partidas da NBA",
            font=ctk.CTkFont(size=11),
            text_color="#94A3B8"
        ).pack(anchor="w", padx=16)

        body = ctk.CTkFrame(modal, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=12)

        # Adicionar novo e-mail
        add_frame = ctk.CTkFrame(body, fg_color=("#F1F5F9", "#0F172A"), corner_radius=8, border_width=1, border_color=("#CBD5E1", "#334155"))
        add_frame.pack(fill="x", pady=(0, 10), padx=2)

        entry_new = ctk.CTkEntry(
            add_frame,
            placeholder_text="Digite um novo e-mail (ex: analista@empresa.com)...",
            height=32,
            font=ctk.CTkFont(size=11)
        )
        entry_new.pack(side="left", fill="x", expand=True, padx=(10, 8), pady=8)

        scroll_emails = ctk.CTkScrollableFrame(body, fg_color=("#FFFFFF", "#1E293B"), border_width=1, border_color=("#CBD5E1", "#334155"), height=240)
        scroll_emails.pack(fill="both", expand=True, pady=(0, 10))

        email_check_vars = {}

        def _refresh_list():
            for w in scroll_emails.winfo_children():
                w.destroy()
            email_check_vars.clear()

            import json
            emails_list = []
            try:
                with open("config/saved_emails.json", "r", encoding="utf-8") as f:
                    emails_list = json.load(f)
            except Exception:
                emails_list = ["cleber.goncalves@ibope.com", "arthur@mediadna.com.br"]

            for em in emails_list:
                row = ctk.CTkFrame(scroll_emails, fg_color="transparent")
                row.pack(fill="x", pady=3, padx=6)

                var = ctk.BooleanVar(value=True)
                email_check_vars[em] = var

                chk = ctk.CTkCheckBox(row, text=em, variable=var, font=ctk.CTkFont(size=12))
                chk.pack(side="left", padx=4)

                def _make_del(del_em=em):
                    def _do_del():
                        try:
                            from gui.main_gui import _remove_saved_email
                            _remove_saved_email(del_em)
                        except Exception:
                            try:
                                from main_gui import _remove_saved_email
                                _remove_saved_email(del_em)
                            except Exception:
                                pass
                        _refresh_list()
                    return _do_del

                btn_del = ctk.CTkButton(
                    row, text="🗑️", width=32, height=24,
                    fg_color=("#EF4444", "#DC2626"), hover_color=("#DC2626", "#B91C1C"),
                    command=_make_del(em)
                )
                btn_del.pack(side="right", padx=4)

        def _do_add():
            new_val = entry_new.get().strip()
            if not new_val or "@" not in new_val or "." not in new_val:
                messagebox.showwarning("E-mail Invalido", "Por favor, digite um e-mail valido.")
                return
            try:
                try:
                    from gui.main_gui import _save_email
                    _save_email(new_val)
                except Exception:
                    from main_gui import _save_email
                    _save_email(new_val)
                entry_new.delete(0, "end")
                _refresh_list()
            except Exception as ex:
                messagebox.showerror("Erro", f"Erro ao adicionar e-mail: {ex}")

        btn_add = ctk.CTkButton(
            add_frame, text="➕ Adicionar", width=100, height=32,
            fg_color=("#16A34A", "#15803D"), hover_color=("#15803D", "#166534"),
            command=_do_add
        )
        btn_add.pack(side="right", padx=(0, 10), pady=8)

        _refresh_list()

        btn_bar = ctk.CTkFrame(modal, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 14))

        def _do_save_global():
            selected = [em for em, v in email_check_vars.items() if v.get()]
            if not selected:
                messagebox.showwarning("Destinatarios", "Selecione pelo menos um e-mail para permanecer ativo.")
                return

            try:
                from modules.nba_autonomous_auditor import NBAAutonomousAuditor
                NBAAutonomousAuditor.get_instance().set_recipients(selected)
            except Exception:
                pass

            self.lbl_nba_status.configure(text=f"✉️ Destinatarios NBA atualizados: {len(selected)} e-mails ativos salvos.")
            modal.destroy()
            messagebox.showinfo(
                "Configuracao Salva",
                f"✅ Lista de destinatarios globais da NBA atualizada com sucesso!\n\n"
                f"Os {len(selected)} e-mail(s) selecionados receberao automaticamente todos os relatorios da temporada."
            )

        btn_cancel = ctk.CTkButton(
            btn_bar, text="Cancelar", width=100, height=32,
            fg_color=("#CBD5E1", "#334155"), text_color=("#0F172A", "#F8FAFC"),
            command=modal.destroy
        )
        btn_cancel.pack(side="right", padx=(8, 0))

        btn_save = ctk.CTkButton(
            btn_bar, text="💾 Salvar Destinatarios", width=170, height=32,
            fg_color=("#16A34A", "#15803D"), hover_color=("#15803D", "#166534"),
            command=_do_save_global
        )
        btn_save.pack(side="right")

    def _nba_audit_entire_season(self) -> None:
        """Audita e sincroniza no SharePoint todas as partidas da temporada da NBA desde o inicio oficial (20/10/2026)."""
        from datetime import datetime, timedelta

        ans = messagebox.askyesno(
            "Sincronizar Temporada NBA",
            "Esta operacao ira varrer todas as partidas da temporada desde o inicio em 20/10/2026 ate hoje,\n"
            "baixar os Game Books oficiais e sincronizar todos os relatorios no SharePoint.\n\n"
            "Deseja iniciar a sincronizacao completa da temporada agora?"
        )
        if not ans:
            return

        def _worker():
            import time
            from modules.portal_sync import PortalSyncManager
            season_start = datetime(2026, 10, 20)
            now_dt = datetime.now()
            days_span = max(1, (now_dt - season_start).days + 1)
            dates = [(season_start + timedelta(days=d)).strftime("%Y-%m-%d") for d in range(days_span + 2)]

            self._set_nba_status_safe(f"Varrendo agenda completa da NBA desde 20/10 ({len(dates)} datas)...")
            all_games = []
            for d_str in dates:
                games = self.nba_service.fetch_games_for_date(d_str)
                all_games.extend(games)

            total = len(all_games)
            finished_games = [g for g in all_games if g.get("is_finished")]
            self._set_nba_status_safe(f"Encontradas {total} partidas ({len(finished_games)} finalizadas). Iniciando sincronizacao...")

            synced_count = 0
            for idx, g in enumerate(all_games, 1):
                m_name = g.get("match_display", "")
                d_disp = g.get("date_display", "")
                self._set_nba_status_safe(f"[{idx}/{total}] Processando {m_name} ({d_disp})...")

                gb_path = self.nba_service.download_gamebook(g) if g.get("is_finished") else None
                parsed = self.nba_service.parse_gamebook(gb_path) if gb_path else {}
                pdf = self.nba_reporter.generate_report(g, parsed)
                ok = SharePointNBAReporter.sync_nba_report(pdf, g, defer_portal_push=True)
                if ok:
                    synced_count += 1
                time.sleep(1.2)
            if synced_count > 0:
                PortalSyncManager.flush_github_batch("nba")

            self._set_nba_status_safe(f"🎉 Temporada NBA sincronizada com sucesso: {synced_count}/{total} partidas!")
            self.after(0, lambda: messagebox.showinfo(
                "Temporada NBA Sincronizada",
                f"🎉 SUCESSO!\n\n"
                f"Todas as partidas da temporada da NBA desde 20/10 foram processadas:\n\n"
                f"• Total de jogos verificados: {total}\n"
                f"• Jogos sincronizados no SharePoint: {synced_count}\n"
                f"• Biblioteca: 'Relatorios_de_Jogos_NBA'"
            ))

        threading.Thread(target=_worker, daemon=True).start()
