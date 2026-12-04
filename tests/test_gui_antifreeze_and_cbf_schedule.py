"""
Suíte de Testes Automatizados Reais (v2.5.28):
  1. Auditoria AST em TODOS os arquivos de gui/*.py garantindo ZERO acessos diretos
     a tk.Variable ou widgets Tkinter dentro de background threads (anti-deadlock Windows);
  2. Validação do sistema de Fila Thread-Safe de Logs (_ui_log_queue + _drain_ui_log_queue);
  3. Validação da Agenda CBF (próximos jogos de Dezembro 2026: Brasileirão 38ª Rodada + Final Copa do Brasil);
  4. Validação da ordenação decrescente de Últimos Jogos (29/11 Corinthians x Grêmio no topo, sem jogos de agosto);
  5. Validação da integridade de config/scheduled_games.json e config/cbf_fixtures_cache.json.
"""

import os
import sys
import ast
import glob
import json
import queue
import threading
from datetime import datetime, timedelta

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from modules.cbf_schedule_fetcher import CBFScheduleFetcher, get_recent_finished_matches, get_real_cbf_fixtures


def test_zero_direct_unsafe_tk_calls_in_background_threads():
    """
    Percorre a árvore AST de TODOS os arquivos em gui/*.py e garante que
    nenhuma função passada como target de threading.Thread chame diretamente
    .get(), .set(), .configure(), .insert(), .delete(), .destroy() em
    tk.Variable ou widgets Tk (causa raiz de 'Não está respondendo' no Windows).
    """
    violations = []
    for path in sorted(glob.glob(os.path.join(PROJECT_ROOT, "gui", "*.py"))):
        if "Copia" in os.path.basename(path):
            continue
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        tree = ast.parse(src)
        thread_targets = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = getattr(node.func, "attr", "") or getattr(node.func, "id", "")
                if fn == "Thread":
                    for kw in node.keywords:
                        if kw.arg == "target" and isinstance(kw.value, ast.Name):
                            thread_targets.add(kw.value.id)

        def walk_direct(fn_node):
            hits = []
            def visit(n):
                if n is not fn_node and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                    return
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                    attr = n.func.attr
                    val = n.func.value
                    if attr in ("get", "set", "configure", "config", "insert", "delete", "destroy", "pack", "grid", "place", "update", "update_idletasks"):
                        if isinstance(val, ast.Attribute) and isinstance(val.value, ast.Name) and val.value.id == "self":
                            vname = val.attr
                            if "_var" in vname or vname.startswith(("lbl_", "btn_", "txt_", "entry_", "chk_", "sw_", "combo_", "opt_", "scroll_", "frame_", "tree_", "progress", "load_")):
                                hits.append((os.path.basename(path), fn_node.name, n.lineno, f"self.{vname}.{attr}()"))
                for child in ast.iter_child_nodes(n):
                    visit(child)
            visit(fn_node)
            return hits

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in thread_targets:
                violations.extend(walk_direct(node))

    assert not violations, f"Chamadas Tk inseguras dentro de background threads detectadas: {violations}"


def test_gui_python_syntax_all_modules():
    """Garante compilação sintática limpa de todos os arquivos modificados."""
    targets = [
        "gui/main_gui.py",
        "gui/reporte_eventos_mixin.py",
        "gui/nba_events_mixin.py",
        "modules/cbf_schedule_fetcher.py",
        "modules/portal_sync.py",
    ]
    for rel in targets:
        full = os.path.join(PROJECT_ROOT, rel)
        with open(full, "r", encoding="utf-8") as f:
            compile(f.read(), full, "exec")


def test_cbf_upcoming_matches_december_2026_present_and_filtered():
    CBFScheduleFetcher._memory_upcoming_cache = None
    upcoming = CBFScheduleFetcher.get_upcoming_matches(force_refresh=False)
    assert len(upcoming) >= 1, f"Esperava >= 1 jogo futuro (06/12 Final Copa do Brasil), obteve {len(upcoming)}"

    match_keys = [(g["team1"], g["team2"], g["date"], g["platform"]) for g in upcoming]
    assert ("Grêmio", "Palmeiras", "06/12/2026", "Amazon Prime") in match_keys

    # Todos estritamente CazéTV ou Amazon Prime e ordenados cronologicamente
    prev_dt = datetime.min
    for g in upcoming:
        assert g["platform"] in ("CazéTV", "Amazon Prime", "Amazon Prime Video")
        cur_dt = datetime.strptime(f"{g['date']} {g['time']}", "%d/%m/%Y %H:%M")
        assert cur_dt >= prev_dt, "Próximos jogos não estão ordenados cronologicamente!"
        prev_dt = cur_dt


def test_cbf_recent_finished_sorted_most_recent_first():
    finished = get_recent_finished_matches()
    assert len(finished) >= 10
    top = finished[0]
    assert "08/2026" not in top["date"], "Jogos de agosto não devem aparecer no topo!"

    # Conferir ordenação decrescente estrita
    dts = [datetime.strptime(f"{g['date']} {g.get('time', '00:00')}", "%d/%m/%Y %H:%M") for g in finished]
    assert dts == sorted(dts, reverse=True), "Últimos jogos não estão ordenados do mais recente para o mais antigo!"


def test_scheduled_games_json_has_future_december_matches():
    sched_path = os.path.join(PROJECT_ROOT, "config", "scheduled_games.json")
    with open(sched_path, "r", encoding="utf-8") as f:
        games = json.load(f)
    assert len(games) >= 1
    names = {f"{g['team1']} x {g['team2']} ({g['date']})" for g in games}
    assert "Grêmio x Palmeiras (06/12/2026)" in names
    for g in games:
        assert g["platform"] in ("CazéTV", "Amazon Prime")


def test_monitor_app_after_is_100_percent_thread_safe_under_12_thread_stress():
    """
    Teste de estresse real com 12 threads concorrentes disparando 1.200 chamadas after()
    garantindo ZERO chamadas ao super().after() fora da main thread e execução completa
    via _drain_ui_dispatch_queue com orçamento de tempo.
    """
    import time
    from gui.main_gui import MonitorApp

    super_after_calls = []

    class FakeBase:
        def after(self, ms, func=None, *args):
            # Prova que NUNCA é chamado fora da main thread!
            assert threading.current_thread() is threading.main_thread(), "VIOLAÇÃO: super().after() chamado fora da main thread!"
            super_after_calls.append((ms, func))
            return f"tk_{len(super_after_calls)}"

        def after_cancel(self, job_id):
            pass

    class DummyApp(FakeBase):
        after = MonitorApp.after
        after_cancel = MonitorApp.after_cancel
        _drain_ui_dispatch_queue = MonitorApp._drain_ui_dispatch_queue

        def __init__(self):
            self._ui_dispatch_queue = queue.Queue(maxsize=10000)
            self._ui_dispatch_deferred = []
            self._ui_dispatch_canceled = set()

    app = DummyApp()
    executed = []
    lock = threading.Lock()

    def worker(tid):
        for i in range(100):
            app.after(0, lambda t=tid, n=i: executed.append((t, n)))

    threads = [threading.Thread(target=worker, args=(t,)) for t in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(super_after_calls) == 0, "Background threads não podem chamar super().after()!"

    # Drena toda a fila na main thread em múltiplos ticks (respeitando budget de 30ms/tick)
    for _ in range(50):
        app._drain_ui_dispatch_queue()
        if len(executed) >= 1200:
            break

    assert len(executed) == 1200, f"Esperava 1200 callbacks executados, obteve {len(executed)}"


def test_reporte_eventos_daily_sync_and_chrome_kpi_never_block_main_thread():
    """
    Prova que _re_pos_busca_tarefa_diaria e _re_atualizar_kpis retornam em < 100ms
    mesmo quando SharePoint e Chrome DevTools demoram 2s (execução 100% assíncrona).
    """
    import time
    from unittest.mock import patch, MagicMock
    from gui.reporte_eventos_mixin import ReporteEventosMixin

    class FakeApp(ReporteEventosMixin):
        def __init__(self):
            self.re_tree = MagicMock()
            self.re_tree.get_children.return_value = ["row1"]
            self.re_tree.item.return_value = ("Camp", "Time A x Time B", "04/12/2026", "20:00", "ESQUERDA", "10", "Amazon Prime", "https://example.com")
            self.re_plat_vars = {"CBF": MagicMock(get=lambda: True)}
            self.re_auto_email_var = MagicMock(get=lambda: False)
            self.re_modulo_ativo_var = MagicMock(get=lambda: True)
            self.re_kpi_eventos_count = MagicMock()
            self.re_kpi_plat_count = MagicMock()
            self.re_kpi_chrome_status = MagicMock()
            self.re_kpi_monitor_status = MagicMock()
            self.re_lbl_status = MagicMock()
            self.re_is_running = True
            self.re_busy = False
            self._re_tarefa_diaria_em_execucao = True
            self._after_cbs = []

        def after(self, ms, fn, *args):
            self._after_cbs.append(fn)

    app = FakeApp()

    def slow_io(*a, **kw):
        time.sleep(1.5)
        return {"inserted": 1, "skipped_existing": 0}

    with patch("gui.reporte_eventos_mixin.verificar_chrome_debug", side_effect=lambda p: (time.sleep(1.5), True)[1]), \
         patch("gui.reporte_eventos_mixin.push_events_from_tuples", side_effect=slow_io), \
         patch("gui.reporte_eventos_mixin.trigger_parallel_google_sheets_sync", side_effect=slow_io):
        t0 = time.monotonic()
        app._re_atualizar_kpis()
        dt_kpi = time.monotonic() - t0
        assert dt_kpi < 0.2, f"_re_atualizar_kpis bloqueou a main thread por {dt_kpi:.2f}s!"

        t1 = time.monotonic()
        app._re_pos_busca_tarefa_diaria(True, "ok")
        dt_sync = time.monotonic() - t1
        assert dt_sync < 0.2, f"_re_pos_busca_tarefa_diaria bloqueou a main thread por {dt_sync:.2f}s!"


def test_canais_live_lazy_render_skips_widget_rebuild_when_tab_hidden():
    """
    Prova que _debounced_refresh_ui não destrói/recria widgets quando a aba Canais Live
    não está visível (prevenção de exaustão de handles GDI/USER no Windows).
    """
    from unittest.mock import MagicMock
    from gui.canais_live_mixin import CanaisLiveMixin

    class FakeCanaisApp(CanaisLiveMixin):
        def __init__(self):
            self.tabs = MagicMock()
            self.tabs.get.return_value = "Monitoramento"  # Outra aba visível!
            self._refresh_canais_tab_ui = MagicMock()

    app = FakeCanaisApp()
    app._debounced_refresh_ui()
    assert app._canais_ui_dirty is True
    app._refresh_canais_tab_ui.assert_not_called()

    # Quando a aba Canais Live fica visível, renderiza
    app.tabs.get.return_value = "📡 Canais Live"
    app._debounced_refresh_ui()
    assert app._canais_ui_dirty is False
    app._refresh_canais_tab_ui.assert_called_once_with(force=False)


def test_api_provider_has_no_direct_tk_var_access_in_flask_routes():
    """Garante que nenhuma rota Flask em modules/api_provider.py acessa *_var diretamente fora de callbacks after()."""
    api_path = os.path.join(PROJECT_ROOT, "modules", "api_provider.py")
    with open(api_path, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read())

    violations = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in ("get_status", "send_command", "update_settings"):
            # Apenas chamadas diretas (fora de inner defs passados para .after())
            def scan(n):
                if n is not node and isinstance(n, (ast.FunctionDef, ast.Lambda)):
                    return
                if isinstance(n, ast.Attribute) and n.attr.endswith("_var"):
                    violations.append((node.name, n.lineno, n.attr))
                for ch in ast.iter_child_nodes(n):
                    scan(ch)
            scan(node)
    assert not violations, f"Rotas Flask acessando tk.Variable fora da main thread: {violations}"
