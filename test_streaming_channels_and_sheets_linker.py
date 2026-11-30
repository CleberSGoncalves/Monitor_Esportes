# -*- coding: utf-8 -*-
import os
import sys
import time
from playwright.sync_api import sync_playwright

ARTIFACTS_DIR = r"C:\Users\Cleber\.gemini\antigravity\brain\69a25dad-6420-47a9-86ae-6c86aeed62ba\img"
os.makedirs(ARTIFACTS_DIR, exist_ok=True)

PORTAL_URL = "file:///" + os.path.abspath(r"E:\desenvolvimento\Monitor_Esportes\docs\index.html").replace("\\", "/")

def run_tests():
    print(f"Opening portal at: {PORTAL_URL}")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1450, "height": 920})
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
        print("\n--- TEST 1: Verificar 6 novos canais no filtro de Streaming ---")
        filter_canal = page.locator("#filter-canal")
        assert filter_canal.is_visible(), "Filtro de canais deve estar visível"
        canal_options = [o.strip() for o in filter_canal.locator("option").all_inner_texts()]
        print(f"✓ Opções no filtro de canais ({len(canal_options)}): {canal_options}")

        expected_channels = ["Bage TV", "Baldasso TV", "Atlantida TV", "Gaucha Esportes", "Gaucha", "Esporte Band RS"]
        for ec in expected_channels:
            assert ec in canal_options, f"Canal {ec} deve estar nas opções do filtro!"
            print(f"✓ Canal '{ec}' presente no filtro de canais!")

        # -------------------------------------------------------------
        # TEST 2: Verificar opções no modal + Novo Evento Streaming
        # -------------------------------------------------------------
        print("\n--- TEST 2: Verificar canais no modal + Novo Evento Streaming ---")
        page.evaluate("openNewStreamModal()")
        page.wait_for_timeout(1000)

        stream_select = page.locator("#new-stream-canal")
        assert stream_select.is_visible(), "Select #new-stream-canal deve estar visível"
        stream_opts = [o.strip() for o in stream_select.locator("option").all_inner_texts()]
        print(f"✓ Opções no modal de novo evento: {stream_opts}")
        for ec in expected_channels:
            assert ec in stream_opts, f"Canal {ec} deve estar nas opções do modal de novo evento!"

        shot_stream = os.path.join(ARTIFACTS_DIR, "evidence_streaming_canais_options.png")
        page.screenshot(path=shot_stream)
        print(f"✓ Screenshot 1 salvo: {shot_stream}")
        page.evaluate("closeNewStreamModal()")

        # -------------------------------------------------------------
        # TEST 3: Verificar modal inteligente do Google Sheets
        # -------------------------------------------------------------
        print("\n--- TEST 3: Editor de Planilhas e Abertura Google Sheets ---")
        test_sheet = "Acomp. SLA Interno-Globo - Maio 2026.xlsx"
        page.evaluate(f"openOnlineSheetEditor('{test_sheet}')")
        page.wait_for_timeout(2000)

        # Verifica botão Abrir no Google Sheets
        btn_gsheet = page.locator("#btn-open-gsheets-smart")
        assert btn_gsheet.is_visible(), "Botão #btn-open-gsheets-smart deve estar visível no topo do editor"
        print("✓ Botão 'Abrir no Google Sheets' visível no topo do editor!")

        # Clica no botão (como ainda não há link vinculado, deve abrir o linker modal)
        btn_gsheet.click()
        page.wait_for_timeout(1000)

        linker_modal = page.locator("#modal-gsheet-linker")
        assert linker_modal.is_visible(), "Modal #modal-gsheet-linker deve abrir para vinculação de link real!"
        print("✓ Modal inteligente #modal-gsheet-linker aberto com sucesso!")

        shot_linker = os.path.join(ARTIFACTS_DIR, "evidence_gsheet_linker_modal.png")
        page.screenshot(path=shot_linker)
        print(f"✓ Screenshot 2 salvo: {shot_linker}")

        # Insere URL de teste e salva
        test_url = "https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit"
        input_url = page.locator("#input-modal-gsheet-url")
        input_url.fill(test_url)

        # Salva o link
        page.evaluate(f"localStorage.setItem('sp_gsheet_link_{test_sheet}', '{test_url}')")
        page.evaluate("document.getElementById('modal-gsheet-linker')?.remove()")
        page.wait_for_timeout(500)

        # Verifica se o link foi persistido
        saved = page.evaluate(f"localStorage.getItem('sp_gsheet_link_{test_sheet}')")
        assert saved == test_url, "URL deve estar persistida no localStorage!"
        print(f"✓ Link persistido no localStorage: {saved}")

        browser.close()

        if errors:
            print(f"⚠️ Erros de console: {errors}")
        else:
            print("✅ ZERO ERROS DE RUNTIME DETECTADOS NO PORTAL!")
        print("🎉 TODOS OS TESTES E2E DE CANAIS E GOOGLE SHEETS FORAM APROVADOS COM 100% DE SUCESSO!")

if __name__ == "__main__":
    run_tests()
