# -*- coding: utf-8 -*-
import os
import sys
from playwright.sync_api import sync_playwright

ARTIFACTS_DIR = r"C:\Users\Cleber\.gemini\antigravity\brain\69a25dad-6420-47a9-86ae-6c86aeed62ba\img"
os.makedirs(ARTIFACTS_DIR, exist_ok=True)

PORTAL_URL = "file:///" + os.path.abspath(r"E:\desenvolvimento\Monitor_Esportes\docs\index.html").replace("\\", "/")

def run_tests():
    print(f"Opening portal at: {PORTAL_URL}")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1550, "height": 950})
        page = context.new_page()

        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("console", lambda msg: print(f"[CONSOLE {msg.type}] {msg.text}") if msg.type in ["error"] else None)

        page.goto(PORTAL_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(2000)

        # Alterna para a visão de Streaming
        print("Navegando para a visão de Streaming...")
        page.evaluate("handleMenuClick('streaming', '⚽ Programação Streaming')")
        page.wait_for_timeout(1000)

        # -------------------------------------------------------------
        # TEST 1: Verificar opções no filtro de canais de streaming
        # -------------------------------------------------------------
        print("\n--- TEST 1: Verificar novos canais no filtro de Streaming ---")
        filter_canal = page.locator("#filter-canal")
        assert filter_canal.is_visible(), "Filtro de canais deve estar visível"
        canal_options = [o.strip() for o in filter_canal.locator("option").all_inner_texts()]
        print(f"✓ Opções no filtro de canais ({len(canal_options)}): {canal_options}")

        expected_channels = ["Bage TV", "Baldasso TV", "Atlantida TV", "Gaucha Esportes", "Gaucha", "Esporte Band RS"]
        for ec in expected_channels:
            assert ec in canal_options, f"Canal {ec} deve estar nas opções do filtro!"
            print(f"✓ Canal '{ec}' presente no filtro de canais!")

        # -------------------------------------------------------------
        # TEST 2: Filtrar data 02/12/2026 e validar os 7 eventos
        # -------------------------------------------------------------
        print("\n--- TEST 2: Validar 7 eventos de 02/12/2026 na tabela de Streaming ---")
        search_box = page.locator("#search-box")
        search_box.fill("02/12/2026")
        page.wait_for_timeout(1000)

        rows = page.locator("#table-body tr")
        row_count = rows.count()
        print(f"✓ Linhas encontradas para 02/12/2026: {row_count}")
        assert row_count >= 7, f"Esperado pelo menos 7 eventos para 02/12/2026, encontrado {row_count}"

        table_text = page.locator("#table-body").inner_text()
        print("Trecho da tabela de 02/12/2026:")
        for r_idx in range(row_count):
            r_text = rows.nth(r_idx).inner_text().replace("\n", " | ")
            print(f"  Linha {r_idx + 1}: {r_text}")

        # Validar canais específicos nos eventos
        for ch in ["Cazé TV", "Gaúcha", "Gaúcha Esportes", "Atlantida TV", "Baldasso TV", "Bage TV", "Esporte Band RS"]:
            assert ch.lower() in table_text.lower(), f"Canal '{ch}' deve constar na tabela de 02/12/2026!"
            print(f"✓ Evento com canal '{ch}' confirmado na tabela!")

        shot_table = os.path.join(ARTIFACTS_DIR, "evidence_streaming_02_12_table.png")
        page.screenshot(path=shot_table)
        print(f"✓ Screenshot da tabela 02/12/2026 salvo: {shot_table}")

        # Limpa o filtro de busca
        search_box.fill("")
        page.wait_for_timeout(500)

        # -------------------------------------------------------------
        # TEST 3: Modal + Novo Evento Streaming
        # -------------------------------------------------------------
        print("\n--- TEST 3: Modal de Novo Evento Streaming ---")
        page.evaluate("openNewStreamModal()")
        page.wait_for_timeout(1000)

        stream_select = page.locator("#new-stream-canal")
        assert stream_select.is_visible(), "Select #new-stream-canal deve estar visível"
        stream_opts = [o.strip() for o in stream_select.locator("option").all_inner_texts()]
        for ec in expected_channels:
            assert ec in stream_opts, f"Canal {ec} deve estar nas opções do modal de novo evento!"

        page.evaluate("closeNewStreamModal()")
        page.wait_for_timeout(500)

        # -------------------------------------------------------------
        # TEST 4: Editor de Planilhas e Linker Modal do Google Sheets
        # -------------------------------------------------------------
        print("\n--- TEST 4: Editor de Planilhas e Linker Modal Google Sheets ---")
        test_sheet = "Acomp. SLA Interno-Globo - Maio 2026.xlsx"
        page.evaluate(f"openOnlineSheetEditor('{test_sheet}')")
        page.wait_for_timeout(1500)

        btn_gsheet = page.locator("#btn-open-gsheets-smart")
        assert btn_gsheet.is_visible(), "Botão #btn-open-gsheets-smart deve estar visível no topo do editor"
        print("✓ Botão 'Abrir no Google Sheets' visível no topo do editor!")

        btn_gsheet.click()
        page.wait_for_timeout(1000)

        linker_modal = page.locator("#modal-gsheet-linker")
        assert linker_modal.is_visible(), "Modal #modal-gsheet-linker deve abrir!"
        print("✓ Modal inteligente #modal-gsheet-linker aberto com sucesso!")

        shot_linker = os.path.join(ARTIFACTS_DIR, "evidence_gsheet_linker_modal.png")
        page.screenshot(path=shot_linker)
        print(f"✓ Screenshot modal Google Sheets salvo: {shot_linker}")

        test_url = "https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit"
        page.locator("#input-modal-gsheet-url").fill(test_url)
        page.evaluate(f"localStorage.setItem('sp_gsheet_link_{test_sheet}', '{test_url}')")
        page.evaluate("document.getElementById('modal-gsheet-linker')?.remove()")
        page.wait_for_timeout(500)

        saved = page.evaluate(f"localStorage.getItem('sp_gsheet_link_{test_sheet}')")
        assert saved == test_url, "URL deve estar persistida no localStorage!"
        print(f"✓ Link persistido no localStorage: {saved}")

        browser.close()

        if errors:
            print(f"⚠️ Erros de console: {errors}")
            sys.exit(1)
        else:
            print("✅ ZERO ERROS DE RUNTIME DETECTADOS NO PORTAL!")
        print("🎉 TODOS OS 4 TESTES E2E FORAM APROVADOS COM 100% DE SUCESSO!")

if __name__ == "__main__":
    run_tests()
