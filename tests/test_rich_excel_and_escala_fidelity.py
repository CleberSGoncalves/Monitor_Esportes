# -*- coding: utf-8 -*-
import os
import re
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
        page.locator("#modal-online-sheet-editor [data-close-sheet]").click()
        page.wait_for_timeout(400)

        # ------------------------------------------------------------------
        # TEST 6: Varredura SharePoint -> Planilhas Recém-Sincronizadas (.xlsx subpastas, .xls, .ods)
        # ------------------------------------------------------------------
        print("\n--- TEST 6: Planilhas Recém-Sincronizadas do SharePoint (SLA 2026, .xls, .ods) ---")
        page.set_viewport_size({"width": 1600, "height": 960})

        # 6a. Navegar em SLA -> SLA Interno -> SLA INTERNO - 2026 e abrir Globo SLA - Novembro - 2026.xlsx
        page.evaluate("handleMenuClick('sla', '⏱️ SLA de Atendimento')")
        page.wait_for_timeout(800)
        page.locator("#drive-viewer-tbody span").filter(has_text=re.compile(r"^\s*📁\s*SLA Interno\s*$")).first.click()
        page.wait_for_timeout(600)
        page.locator("#drive-viewer-tbody span", has_text="SLA INTERNO - 2026").first.click()
        page.wait_for_timeout(800)
        sla26_count = page.locator("#drive-viewer-tbody tr").count()
        print(f"✓ SLA INTERNO - 2026 exibe {sla26_count} planilhas reais sincronizadas!")
        assert sla26_count >= 25, f"Esperado >=25 planilhas em SLA INTERNO - 2026, obteve {sla26_count}"

        page.locator("#drive-viewer-tbody span", has_text="Globo SLA - Novembro - 2026.xlsx").first.click()
        page.wait_for_timeout(1500)
        m_sla26 = page.evaluate("""() => {
            const tbl = document.querySelector('#rx-modal-viewport table.rx-excel-table');
            const badge = document.querySelector('#modal-online-sheet-editor')?.innerText || '';
            return tbl ? {
                rows: tbl.querySelectorAll('tbody tr').length,
                cols: tbl.querySelectorAll('th.rx-col-hdr').length,
                isAuthentic: badge.includes('Layout Fiel ao Excel Original')
            } : null;
        }""")
        print("✓ Globo SLA - Novembro - 2026.xlsx:", m_sla26)
        assert m_sla26 and m_sla26["isAuthentic"] and m_sla26["rows"] >= 5, f"Falha ao abrir Globo SLA Nov 2026: {m_sla26}"
        page.locator("#modal-online-sheet-editor [data-close-sheet]").click()
        page.wait_for_timeout(400)

        # 6b. Menu Mapa Campeonatos 2026 SAM + abertura de .xls legado
        page.evaluate("handleMenuClick('mapacampeonatos', '🗺️ Mapa Campeonatos 2026 SAM')")
        page.wait_for_timeout(800)
        page.locator("#drive-viewer-tbody span", has_text="Mapa_Campeonatos2026_SAM.xls").first.click()
        page.wait_for_timeout(1500)
        m_xls = page.evaluate("""() => {
            const tbl = document.querySelector('#rx-modal-viewport table.rx-excel-table');
            const badge = document.querySelector('#modal-online-sheet-editor')?.innerText || '';
            return tbl ? {
                rows: tbl.querySelectorAll('tbody tr').length,
                cols: tbl.querySelectorAll('th.rx-col-hdr').length,
                isAuthentic: badge.includes('Layout Fiel ao Excel Original')
            } : null;
        }""")
        print("✓ Mapa_Campeonatos2026_SAM.xls (.xls legado):", m_xls)
        assert m_xls and m_xls["isAuthentic"] and m_xls["rows"] >= 3, f"Falha ao abrir .xls legado: {m_xls}"
        shot_xls = os.path.join(ARTIFACTS_DIR, "evidence_mapa_campeonatos_xls.png")
        page.screenshot(path=shot_xls)
        page.locator("#modal-online-sheet-editor [data-close-sheet]").click()
        page.wait_for_timeout(400)

        # 6c. Planilha .ods sincronizada (Acesso Remoto/Portugal/Lisboa/KantarIbope_conections.ods)
        page.evaluate("openOnlineSheetEditor('KantarIbope_conections.ods')")
        page.wait_for_timeout(1200)
        m_ods = page.evaluate("""() => {
            const tbl = document.querySelector('#rx-modal-viewport table.rx-excel-table');
            const badge = document.querySelector('#modal-online-sheet-editor')?.innerText || '';
            return tbl ? {
                rows: tbl.querySelectorAll('tbody tr').length,
                cols: tbl.querySelectorAll('th.rx-col-hdr').length,
                isAuthentic: badge.includes('Layout Fiel ao Excel Original')
            } : null;
        }""")
        print("✓ KantarIbope_conections.ods (.ods):", m_ods)
        assert m_ods and m_ods["isAuthentic"] and m_ods["rows"] >= 1, f"Falha ao abrir .ods: {m_ods}"
        page.locator("#modal-online-sheet-editor [data-close-sheet]").click()
        page.wait_for_timeout(300)

        # 6d. Manifesto completo (>=290 planilhas) e ZERO links para adgbl.sharepoint.com no DOM
        audit_check = page.evaluate("""() => {
            const manCount = Object.keys(window.__RICH_SHEETS_MANIFEST || {}).length;
            const spLinks = Array.from(document.querySelectorAll('a[href*="sharepoint.com"]')).length;
            return { manCount, spLinks };
        }""")
        print("✓ Auditoria DOM & Manifesto:", audit_check)
        assert audit_check["manCount"] >= 290, f"Esperado >=290 planilhas no manifesto, obteve {audit_check['manCount']}"
        assert audit_check["spLinks"] == 0, f"Encontrados links proibidos para sharepoint.com no DOM: {audit_check['spLinks']}"

        # ------------------------------------------------------------------
        # TEST 7: Planilha Estreita (Globo SLA Nov 2026) em Ultrawide 2560x1400 (simulando zoom reduzido)
        #         + 100% Largura E 100% Altura (zero espaço escuro embaixo!) + Salvar + Sheets @ibope.com
        # ------------------------------------------------------------------
        print("\n--- TEST 7: Planilha Estreita 100% Largura + 100% Altura (2560x1400) + @ibope.com ---")
        page.set_viewport_size({"width": 2560, "height": 1400})
        page.evaluate("openOnlineSheetEditor('Globo SLA - Novembro - 2026.xlsx')")
        page.wait_for_timeout(1500)

        fill_info = page.evaluate("""() => {
            const shell = document.getElementById('rx-modal-shell');
            const tbl = document.querySelector('#rx-modal-viewport table.rx-excel-table');
            const vp = document.getElementById('rx-modal-viewport');
            const topSave = document.getElementById('btn-rx-save-top');
            const gsheets = document.getElementById('btn-open-gsheets-smart');
            const tabs = document.getElementById('rx-modal-tabs');
            if (!shell || !tbl || !vp || !topSave || !gsheets || !tabs) return null;
            const shr = shell.getBoundingClientRect();
            const tr = tbl.getBoundingClientRect();
            const vr = vp.getBoundingClientRect();
            const sr = topSave.getBoundingClientRect();
            const gr = gsheets.getBoundingClientRect();
            const tbr = tabs.getBoundingClientRect();
            return {
                shellH: Math.round(shr.height),
                winH: window.innerHeight,
                ratioH: +(shr.height / window.innerHeight).toFixed(2),
                tblW: Math.round(tr.width),
                vpW: Math.round(vr.width),
                ratioW: +(tr.width / vr.width).toFixed(2),
                saveTopVisible: sr.top >= 0 && sr.bottom <= 100 && sr.width > 80,
                gsheetsTopVisible: gr.top >= 0 && gr.bottom <= 100 && gr.width > 80,
                tabsAtBottom: tbr.bottom >= window.innerHeight - 15 && tbr.bottom <= window.innerHeight + 2,
            };
        }""")
        print("✓ Métricas Globo SLA Ultrawide 100% Tela:", fill_info)
        assert fill_info and fill_info["ratioW"] >= 0.95, f"Planilha deve preencher >=95% da largura: {fill_info}"
        assert fill_info["ratioH"] >= 0.99, f"Modal deve ocupar 100% da altura da tela (zero vazio embaixo): {fill_info}"
        assert fill_info["saveTopVisible"], f"Botão Salvar deve estar visível no topo: {fill_info}"
        assert fill_info["gsheetsTopVisible"], f"Botão Google Sheets deve estar visível no topo: {fill_info}"
        assert fill_info["tabsAtBottom"], f"Barra de abas deve ficar colada no rodapé (100% altura): {fill_info}"

        # Edita a célula D3 (mesma do print do usuário) e verifica atualização imediata do botão Salvar no topo
        cell_d3 = page.locator("#rx-modal-viewport td[data-addr='D3']").first
        cell_d3.click()
        page.evaluate("""() => {
            const td = document.querySelector("#rx-modal-viewport td[data-addr='D3']");
            td.innerText = '130';
            td.dispatchEvent(new Event('input', { bubbles: true }));
        }""")
        page.wait_for_timeout(300)
        save_txt_dirty = page.locator("#btn-rx-save-top").inner_text().strip()
        print("✓ Botão Salvar após editar D3:", save_txt_dirty)
        assert "(1)" in save_txt_dirty, f"Botão Salvar no topo deve mostrar contador (1): {save_txt_dirty}"

        # Captura screenshot com edição pendente (100% largura + 100% altura!)
        shot_uw_sla = os.path.join(ARTIFACTS_DIR, "evidence_globo_sla_ultrawide_fixed.png")
        page.screenshot(path=shot_uw_sla)

        # Clica em Salvar no topo e confirma badge Salvo
        page.locator("#btn-rx-save-top").click()
        page.wait_for_timeout(400)
        save_txt_after = page.locator("#btn-rx-save-top").inner_text().strip()
        print("✓ Botão Salvar após clicar:", save_txt_after)
        assert "Salvo" in save_txt_after, f"Botão deve confirmar Salvo: {save_txt_after}"

        # Clica em Abrir no Google Sheets e valida conta corporativa @ibope.com (nunca /u/0/)
        page.locator("#btn-open-gsheets-smart").click()
        page.wait_for_timeout(500)
        gs_box = page.locator("#modal-gsheet-linker > div").bounding_box()
        drive_href = page.locator("#modal-gsheet-linker a", has_text="Google Drive").first.get_attribute("href")
        print("✓ Posição modal Google Sheets:", gs_box, "| Drive URL:", drive_href)
        assert gs_box and gs_box["y"] < 120, f"Modal Google Sheets deve abrir no topo visível (y<120): {gs_box}"
        assert drive_href and "/a/ibope.com/" in drive_href, f"Google Drive deve apontar para @ibope.com: {drive_href}"

        browser.close()
        assert not errors, f"Erros de runtime no console: {errors}"
        print("\n✅ ZERO ERROS DE RUNTIME! TODOS OS 7 TESTES (INCLUINDO GLOBO SLA 100% TELA + SALVAR NO TOPO + SHEETS) FORAM 100% APROVADOS!")


if __name__ == "__main__":
    run_tests()
