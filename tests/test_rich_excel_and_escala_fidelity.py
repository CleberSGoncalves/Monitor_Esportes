# -*- coding: utf-8 -*-
import os
import sys
from playwright.sync_api import sync_playwright

ARTIFACTS_DIR = r"C:\Users\Cleber\.gemini\antigravity\brain\69a25dad-6420-47a9-86ae-6c86aeed62ba\img"
os.makedirs(ARTIFACTS_DIR, exist_ok=True)
PORTAL_URL = "file:///" + os.path.abspath(r"E:\desenvolvimento\Monitor_Esportes\docs\index.html").replace("\\", "/")


def run_tests():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1600, "height": 960})
        page = context.new_page()

        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("console", lambda msg: print(f"[CONSOLE {msg.type}] {msg.text}") if msg.type == "error" else None)

        page.goto(PORTAL_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(2000)

        # ------------------------------------------------------------------
        # TEST 1: Aba Escala de Trabalho — Fidelidade Excel / SharePoint
        # ------------------------------------------------------------------
        print("\n--- TEST 1: Aba Escala de Trabalho (Fidelidade Excel) ---")
        page.evaluate("handleMenuClick('escala', '📅 Escala de Trabalho')")
        page.wait_for_timeout(1200)

        vp = page.locator("#escala-excel-exact-viewport")
        assert vp.is_visible(), "Viewport #escala-excel-exact-viewport deve estar visível por padrão!"

        # Confirma que existem merges, texto vertical, cores e >30 colunas
        metrics = page.evaluate("""() => {
            const tbl = document.querySelector('#escala-excel-exact-viewport table.rx-excel-table');
            if (!tbl) return null;
            const colHdrs = tbl.querySelectorAll('th.rx-col-hdr').length;
            const vertCells = tbl.querySelectorAll('.rx-vert-text').length;
            const mergedCells = tbl.querySelectorAll('td[colspan], td[rowspan]').length;
            const coloredCells = Array.from(tbl.querySelectorAll('td.rx-cell')).filter(td => td.style.background && td.style.background !== 'rgb(255, 255, 255)').length;
            const tabs = Array.from(document.querySelectorAll('#escala-excel-exact-tabs .rx-tab-btn')).map(b => b.innerText.trim());
            const fullText = tbl.innerText;
            return { colHdrs, vertCells, mergedCells, coloredCells, tabs, hasIsoTrash: fullText.includes('00:00:00') };
        }""")
        print("Métricas da Escala:", metrics)
        assert metrics is not None, "Tabela .rx-excel-table não foi renderizada!"
        assert metrics["colHdrs"] >= 35, f"Esperado >=35 colunas (sem truncar em 20!), obteve {metrics['colHdrs']}"
        assert metrics["vertCells"] >= 20, f"Esperado >=20 células com texto vertical, obteve {metrics['vertCells']}"
        assert metrics["mergedCells"] >= 20, f"Esperado >=20 células mescladas, obteve {metrics['mergedCells']}"
        assert metrics["coloredCells"] >= 200, f"Esperado >=200 células coloridas, obteve {metrics['coloredCells']}"
        assert not metrics["hasIsoTrash"], "Datas corrompidas '00:00:00' ainda aparecem na Escala!"
        assert "Dezembro" in metrics["tabs"], f"Aba Dezembro ausente: {metrics['tabs']}"

        # Clica na aba Dezembro para capturar evidência idêntica ao SharePoint do usuário
        page.locator("#escala-excel-exact-tabs .rx-tab-btn", has_text="Dezembro").first.click()
        page.wait_for_timeout(800)

        shot_escala = os.path.join(ARTIFACTS_DIR, "evidence_escala_excel_exact.png")
        page.screenshot(path=shot_escala)
        print(f"✓ Screenshot Aba Escala (Dezembro) salvo: {shot_escala}")

        # ------------------------------------------------------------------
        # TEST 2: Editor Fullscreen Fiel ao Excel (Escala 2026) + Barra fx
        # ------------------------------------------------------------------
        print("\n--- TEST 2: Editor Fullscreen Fiel ao Excel (Escala 2026) ---")
        page.evaluate("openOnlineSheetEditor('Escala_de_trabalho_2026.xlsx')")
        page.wait_for_timeout(1500)

        modal = page.locator("#modal-online-sheet-editor")
        assert modal.is_visible(), "Modal fullscreen deve abrir!"
        assert page.locator("#btn-open-gsheets-smart").is_visible(), "Botão Google Sheets deve estar visível!"

        # Testa clique em célula com fórmula (se existir) e caixa de nome
        fx_test = page.evaluate("""() => {
            const fCell = document.querySelector('#rx-modal-viewport td[data-formula]');
            if (fCell) {
                fCell.focus();
                return {
                    addr: document.getElementById('rx-modal-namebox')?.textContent,
                    fx: document.getElementById('rx-modal-formula-bar')?.value
                };
            }
            return null;
        }""")
        print("Teste Barra fx:", fx_test)
        assert fx_test and fx_test["fx"].startswith("="), f"Barra fx deve exibir fórmula real: {fx_test}"

        shot_full = os.path.join(ARTIFACTS_DIR, "evidence_escala_fullscreen_editor.png")
        page.screenshot(path=shot_full)
        print(f"✓ Screenshot Editor Fullscreen Escala salvo: {shot_full}")

        # Fecha modal
        modal.locator("[data-close-sheet]").click()
        page.wait_for_timeout(400)

        # ------------------------------------------------------------------
        # TEST 3: Outra Planilha da Biblioteca (Acomp. SLA Interno-Globo)
        # ------------------------------------------------------------------
        print("\n--- TEST 3: Outra Planilha da Biblioteca (SLA Interno Globo) ---")
        page.evaluate("openOnlineSheetEditor('Acomp. SLA Interno-Globo - Maio 2026.xlsx')")
        page.wait_for_timeout(2000)

        sla_metrics = page.evaluate("""() => {
            const tbl = document.querySelector('#rx-modal-viewport table.rx-excel-table');
            if (!tbl) return null;
            const cols = tbl.querySelectorAll('th.rx-col-hdr').length;
            const rows = tbl.querySelectorAll('tbody tr').length;
            const tabs = Array.from(document.querySelectorAll('#rx-modal-tabs .rx-tab-btn')).map(b => b.innerText.trim());
            const colored = Array.from(tbl.querySelectorAll('td.rx-cell')).filter(td => td.style.background).length;
            return { cols, rows, tabs, colored };
        }""")
        print("Métricas SLA Globo:", sla_metrics)
        assert sla_metrics and sla_metrics["cols"] >= 10 and sla_metrics["rows"] >= 5, f"SLA Globo não renderizou fiel: {sla_metrics}"

        shot_sla = os.path.join(ARTIFACTS_DIR, "evidence_sla_globo_excel_exact.png")
        page.screenshot(path=shot_sla)
        print(f"✓ Screenshot Editor Fullscreen SLA Globo salvo: {shot_sla}")

        # Testa abertura do linker modal do Google Sheets a partir do novo editor
        page.locator("#btn-open-gsheets-smart").click()
        page.wait_for_timeout(700)
        assert page.locator("#modal-gsheet-linker").is_visible(), "Modal Google Sheets Linker deve abrir!"
        page.evaluate("document.getElementById('modal-gsheet-linker')?.remove()")
        page.locator("#modal-online-sheet-editor [data-close-sheet]").click()
        page.wait_for_timeout(400)

        # ------------------------------------------------------------------
        # TEST 4: Biblioteca da Escala — Botões Diretos de 1 Clique
        # ------------------------------------------------------------------
        print("\n--- TEST 4: Biblioteca da Escala (Ações Diretas) ---")
        page.evaluate("handleMenuClick('drive_escala', '📁 Arquivos da Escala (Drive)')")
        page.wait_for_timeout(1200)
        open_btns = page.locator("#drive-viewer-tbody button:has-text('Abrir')").count()
        sheets_btns = page.locator("#drive-viewer-tbody button:has-text('Sheets')").count()
        print(f"✓ Botões diretos na biblioteca: {open_btns} 'Abrir', {sheets_btns} 'Sheets'")
        assert open_btns > 0 and sheets_btns > 0, "Biblioteca deve exibir botões diretos 'Abrir' e 'Sheets'!"

        # ------------------------------------------------------------------
        # TEST 5: Auto-Fit em Tela Ultrawide (2560x1200) nas Duas Visualizações
        # ------------------------------------------------------------------
        print("\n--- TEST 5: Auto-Fit em Tela Ultrawide (2560x1200) ---")
        page.set_viewport_size({"width": 2560, "height": 1200})
        page.evaluate("handleMenuClick('escala', '📅 Escala de Trabalho')")
        page.wait_for_timeout(800)
        page.locator("#escala-excel-exact-tabs .rx-tab-btn", has_text="Dezembro").first.click()
        page.wait_for_timeout(800)
        escala_zoom_val = page.locator("#escala-zoom-label").inner_text().strip()
        escala_rect = page.evaluate("""() => {
            const w = document.querySelector('#escala-excel-exact-viewport .rx-zoom-wrap');
            const vp = document.getElementById('escala-excel-exact-viewport');
            if (!w || !vp) return null;
            const wr = w.getBoundingClientRect();
            const vpr = vp.getBoundingClientRect();
            return { wrapW: Math.round(wr.width), vpW: Math.round(vpr.width), ratio: +(wr.width / vpr.width).toFixed(2) };
        }""")
        print(f"✓ Escala Ultrawide zoom={escala_zoom_val}, rect={escala_rect}")
        assert escala_rect and escala_rect["ratio"] >= 0.85, f"Escala deve ocupar >=85% da tela ultrawide! {escala_rect}"
        shot_uw1 = os.path.join(ARTIFACTS_DIR, "evidence_escala_ultrawide.png")
        page.screenshot(path=shot_uw1)

        page.evaluate("openOnlineSheetEditor('Escala_de_trabalho_2026.xlsx')")
        page.wait_for_timeout(1200)
        modal_zoom_val = page.locator("#rx-zoom-val").inner_text().strip()
        modal_rect = page.evaluate("""() => {
            const w = document.querySelector('#rx-modal-viewport .rx-zoom-wrap');
            const vp = document.getElementById('rx-modal-viewport');
            if (!w || !vp) return null;
            const wr = w.getBoundingClientRect();
            const vpr = vp.getBoundingClientRect();
            return { wrapW: Math.round(wr.width), vpW: Math.round(vpr.width), ratio: +(wr.width / vpr.width).toFixed(2) };
        }""")
        print(f"✓ Editor Fullscreen Ultrawide zoom={modal_zoom_val}, rect={modal_rect}")
        assert modal_rect and modal_rect["ratio"] >= 0.85, f"Editor Fullscreen deve ocupar >=85% da tela ultrawide! {modal_rect}"
        shot_uw2 = os.path.join(ARTIFACTS_DIR, "evidence_editor_ultrawide.png")
        page.screenshot(path=shot_uw2)

        browser.close()
        assert not errors, f"Erros de runtime no console: {errors}"
        print("\n✅ ZERO ERROS DE RUNTIME! TODOS OS 5 TESTES (INCLUINDO ULTRAWIDE 2560x1200) FORAM 100% APROVADOS!")


if __name__ == "__main__":
    run_tests()
