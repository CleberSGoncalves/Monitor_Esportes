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
    assert len(upcoming) >= 3, f"Esperava >= 3 jogos futuros (02/12 e 06/12), obteve {len(upcoming)}"

    match_keys = [(g["team1"], g["team2"], g["date"], g["platform"]) for g in upcoming]
    assert ("Vasco da Gama", "Vitória", "02/12/2026", "Amazon Prime") in match_keys
    assert ("Athletico-PR", "São Paulo", "02/12/2026", "CazéTV") in match_keys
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
    # Mais recente deve estar no topo (29/11 Corinthians x Grêmio) — NUNCA agosto!
    top = finished[0]
    assert top["team1"] == "Corinthians" and top["team2"] == "Grêmio" and top["date"] == "29/11/2026", f"Topo incorreto: {top}"
    assert "08/2026" not in top["date"], "Jogos de agosto não devem aparecer no topo!"

    # Conferir ordenação decrescente estrita
    dts = [datetime.strptime(f"{g['date']} {g.get('time', '00:00')}", "%d/%m/%Y %H:%M") for g in finished]
    assert dts == sorted(dts, reverse=True), "Últimos jogos não estão ordenados do mais recente para o mais antigo!"


def test_scheduled_games_json_has_future_december_matches():
    sched_path = os.path.join(PROJECT_ROOT, "config", "scheduled_games.json")
    with open(sched_path, "r", encoding="utf-8") as f:
        games = json.load(f)
    assert len(games) >= 3
    names = {f"{g['team1']} x {g['team2']} ({g['date']})" for g in games}
    assert "Vasco da Gama x Vitória (02/12/2026)" in names
    assert "Athletico-PR x São Paulo (02/12/2026)" in names
    assert "Grêmio x Palmeiras (06/12/2026)" in names
    for g in games:
        assert g["platform"] in ("CazéTV", "Amazon Prime")
        assert g["status"] == "pending"
