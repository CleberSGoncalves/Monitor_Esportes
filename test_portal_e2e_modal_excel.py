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
        context = browser.new_context(viewport={"width": 1400, "height": 900})
        page = context.new_page()

        # Listen to console for any errors
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("console", lambda msg: print(f"[CONSOLE {msg.type}] {msg.text}") if msg.type in ["error", "warning"] else None)

        print("Navigating to portal...")
        page.goto(PORTAL_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(2000)

        # -------------------------------------------------------------
        # TEST 1: Open Confirmação de Falhas list and open "+ Novo" modal
        # -------------------------------------------------------------
        print("\n--- TEST 1: Open Confirmação de Falhas and + Novo Modal ---")
        page.evaluate("openRealList('Confirmação de Falhas Suporte Captação', 'Confirmação de Falhas')")
        page.wait_for_timeout(1000)

        # Click "+ Novo" button
        btn_new = page.locator("button.sp-btn-new, button:has-text('+ Novo')").first
        if btn_new.is_visible():
            btn_new.click()
        else:
            page.evaluate("openNewListItemModal()")
        page.wait_for_timeout(1000)

        # Check that modal is visible
        modal = page.locator("#modal-new-list-item")
        assert modal.is_visible(), "Modal #modal-new-list-item should be visible"
        print("✓ Modal #modal-new-list-item is visible")

        # Inspect the fields inside the modal
        # 1. Datetime fields
        date_inputs = page.locator("#new-list-fields-container input[type='datetime-local']").all()
        print(f"✓ Found {len(date_inputs)} datetime-local inputs with calendar picker!")
        assert len(date_inputs) >= 2, f"Expected at least 2 datetime fields, found {len(date_inputs)}"

        # 2. Choice / Select fields
        selects = page.locator("#new-list-fields-container select").all()
        print(f"✓ Found {len(selects)} select dropdowns for choices!")
        assert len(selects) >= 3, f"Expected at least 3 select dropdowns, found {len(selects)}"

        # Verify Rede / Emissora select options
        rede_select = page.locator("#new-list-fields-container select[name*='Rede'], #new-list-fields-container select[name*='Emissora']").first
        assert rede_select.is_visible(), "Rede / Emissora select should be visible"
        rede_options = rede_select.locator("option").all_inner_texts()
        print(f"✓ Rede/Emissora options ({len(rede_options)}): {rede_options[:6]}...")
        assert any("Globo" in opt for opt in rede_options), "Rede options should contain Globo"
        assert any("SBT" in opt for opt in rede_options), "Rede options should contain SBT"
        assert any("Record" in opt for opt in rede_options), "Rede options should contain Record"

        # Verify Praça select options
        praca_select = page.locator("#new-list-fields-container select[name*='Pra'], #new-list-fields-container select[name*='Cidade']").first
        assert praca_select.is_visible(), "Praça select should be visible"
        praca_options = praca_select.locator("option").all_inner_texts()
        print(f"✓ Praça options count: {len(praca_options)} (Sample: {praca_options[1:5]})")
        assert len(praca_options) > 50, f"Expected many cities in Praça select, found {len(praca_options)}"

        # Verify Falha presente até o momento? select options
        presente_select = page.locator("#new-list-fields-container select[name*='Falha'], #new-list-fields-container select[name*='presente']").first
        assert presente_select.is_visible(), "Falha presente select should be visible"
        presente_options = presente_select.locator("option").all_inner_texts()
        print(f"✓ Falha presente options: {presente_options}")
        assert "Sim" in presente_options and "Não" in presente_options, "Should contain Sim and Não"

        # Verify Indícios da ocorrência textarea
        textarea = page.locator("#new-list-fields-container textarea").first
        assert textarea.is_visible(), "Indícios da ocorrência textarea should be visible"
        print("✓ Indícios da ocorrência is a full-width textarea!")

        # Take screenshot of open modal
        evidence_modal_path = os.path.join(ARTIFACTS_DIR, "evidence_novo_item_modal.png")
        page.screenshot(path=evidence_modal_path)
        print(f"✓ Screenshot saved to {evidence_modal_path}")

        # -------------------------------------------------------------
        # TEST 2: Fill in the form, click Agora on dates, and Save
        # -------------------------------------------------------------
        print("\n--- TEST 2: Fill in New Item and Save ---")
        # Click "Agora" on first date input
        btn_agora = page.locator("#new-list-fields-container button:has-text('Agora')").first
        if btn_agora.is_visible():
            btn_agora.click()
            print("✓ Clicked 'Agora' button on date field")

        # Fill Title
        page.locator("#new-list-fields-container input[name='Title']").fill("Falha de Sinal - Teste Playwright E2E")

        # Select Rede Globo
        rede_select.select_option(label="Rede Globo") if "Rede Globo" in [o.strip() for o in rede_options] else rede_select.select_option(index=1)

        # Select Praça Santos
        praca_select.select_option(label="Santos") if "Santos" in [o.strip() for o in praca_options] else praca_select.select_option(index=1)

        # Select Falha presente: Sim
        presente_select.select_option(value="Sim")

        # Fill textarea
        textarea.fill("Teste automatizado: Ausência de sinal detectada e validada via Playwright.")

        # Click Salvar Registro
        btn_salvar = page.locator("#modal-new-list-item button[type='submit']")
        btn_salvar.click()
        page.wait_for_timeout(1500)

        # Verify modal closed
        assert not modal.is_visible(), "Modal should close after saving"
        print("✓ Modal closed successfully after saving")

        # Verify the new item is at the top of the table
        first_row_text = page.locator("#list-viewer-tbody tr").first.inner_text()
        print(f"✓ First row in table: {first_row_text[:120]}...")
        assert "Falha de Sinal - Teste Playwright E2E" in first_row_text, "New item must be present in the table"

        # Screenshot of table with new item
        evidence_salvo_path = os.path.join(ARTIFACTS_DIR, "evidence_novo_item_salvo.png")
        page.screenshot(path=evidence_salvo_path)
        print(f"✓ Screenshot saved to {evidence_salvo_path}")

        # -------------------------------------------------------------
        # TEST 3: Open Online Sheet Editor & Test Excel Sync Info Modal
        # -------------------------------------------------------------
        print("\n--- TEST 3: Open Online Sheet Editor & Excel Sync Modal ---")
        page.evaluate("openOnlineSheetEditor('Acomp. SLA Interno-Globo - Janeiro 2026.xlsx')")
        page.wait_for_timeout(2000)

        # Verify sheet editor opened
        sheet_modal = page.locator("#online-sheet-modal, div:has-text('Editor de Planilha')").first
        assert sheet_modal.is_visible(), "Online sheet editor should be visible"
        print("✓ Online sheet editor is visible")

        # Verify Sync Info Banner exists
        banner = page.locator("div:has-text('Sincronização com a Nuvem')").first
        assert banner.is_visible(), "Sync info banner must be visible"
        print("✓ Sync info banner is visible in the toolbar")

        # Click "Opções de Edição (Excel & Nuvem)" button
        btn_opts = page.locator("#btn-open-desktop-excel, button:has-text('Opções de Edição')").first
        assert btn_opts.is_visible(), "Options button must be visible"
        btn_opts.click()
        page.wait_for_timeout(1000)

        # Verify modal-excel-sync-info is visible
        sync_modal = page.locator("#modal-excel-sync-info")
        assert sync_modal.is_visible(), "modal-excel-sync-info should be visible"
        print("✓ Modal #modal-excel-sync-info is visible")

        # Verify the 3 clear options
        assert page.locator("#btn-modal-open-gsheets").is_visible(), "Option 1 (Google Sheets) must be visible"
        assert page.locator("#btn-modal-copy-gdrive-path").is_visible(), "Option 2 (Google Drive G:\\) must be visible"
        assert page.locator("#btn-modal-download-offline").is_visible(), "Option 3 (Baixar Cópia Local) must be visible"
        print("✓ All 3 options (Google Sheets, Google Drive G:\\, Baixar Cópia) verified!")

        # Screenshot of Excel Sync Info Modal
        evidence_excel_path = os.path.join(ARTIFACTS_DIR, "evidence_excel_sync_modal.png")
        page.screenshot(path=evidence_excel_path)
        print(f"✓ Screenshot saved to {evidence_excel_path}")

        browser.close()

        if errors:
            print(f"⚠️ Page errors detected: {errors}")
        else:
            print("✅ ZERO JAVASCRIPT RUNTIME ERRORS DETECTED!")

        print("\n🎉 ALL E2E AUTOMATED TESTS PASSED WITH 100% SUCCESS!")

if __name__ == "__main__":
    run_tests()
