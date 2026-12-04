"""Testes automatizados E2E de paridade SharePoint <-> Portal Web e integridade Redmine/Sheets."""
from pathlib import Path
import json
import pytest
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
PORTAL_HTML = ROOT_DIR / "docs" / "index.html"
MASTER_JSON = ROOT_DIR / "config" / "sharepoint_portal_master_data.json"


def test_master_data_parity_integrity():
    """Garante que os 21 drives (com subpastas) e todas as 46 listas possuem colunas válidas."""
    data = json.loads(MASTER_JSON.read_text(encoding="utf-8"))
    drives = data.get("drives", {})
    lists = data.get("lists", {})

    assert len(drives) == 21, f"Esperado 21 drives, obtido {len(drives)}"
    assert len(lists) >= 46, f"Esperado >= 46 listas, obtido {len(lists)}"

    missing_cols = [
        name for name, obj in lists.items()
        if not isinstance(obj.get("columns"), list) or len(obj["columns"]) == 0
    ]
    assert not missing_cols, f"Listas sem colunas no master JSON: {missing_cols}"

    redmine = lists.get("Redmine", {})
    redmine_items = redmine.get("items", [])
    assert len(redmine_items) >= 400, f"Redmine com poucos registros: {len(redmine_items)}"
    redmine_col_names = [c.get("displayName") for c in redmine.get("columns", [])]
    assert len(redmine_col_names) == 47, f"Esperado 47 colunas do catálogo Redmine, obtido {len(redmine_col_names)}"
    for req_col in [
        "Indicadores de Prazos e Etapa", "Praca", "Veiculo", "Redmine", "DataInicio", "DataFim",
        "LiderHoraAlocacao", "TituloTarefa", "RedmineStatus", "AreaRequisitante", "DataPrevisao",
        "TecnicoResponsavel", "Logo", "MesReferencia", "AnoReferencia", "ViolacaoSLA48h",
        "StatusPrazo48h", "PrazoSLA24h", "Modificado", "Criado", "Criado por", "Modificado por"
    ]:
        assert req_col in redmine_col_names, f"Coluna PascalCase '{req_col}' ausente em Redmine"
    first_id = int(str(redmine_items[0].get("Redmine", "0")).lstrip("#"))
    last_id = int(str(redmine_items[-1].get("Redmine", "0")).lstrip("#"))
    assert first_id > last_id, f"Redmine deve estar ordenado descendente ({first_id} > {last_id})"

    # Acesso Remoto precisa manter árvore profunda (Guatemala -> Bloco 02 -> *.rdp)
    acesso_items = drives.get("Acesso Remoto", {}).get("items", [])
    guat = next((it for it in acesso_items if it.get("name") == "Guatemala"), None)
    assert guat and len(guat.get("children", [])) > 0, "Pasta Guatemala sem subpastas"
    bl02 = next((c for c in guat["children"] if c.get("name") == "Bloco 02"), None)
    assert bl02 and len(bl02.get("children", [])) > 0, "Bloco 02 sem arquivos .rdp"

    # Todas as 295 planilhas de docs/sheets devem possuir link Google Sheets/Drive mapeado
    links_json = json.loads((ROOT_DIR / "config" / "google_drive_links.json").read_text(encoding="utf-8"))
    sheets_files = [p.name for p in (ROOT_DIR / "docs" / "sheets").iterdir() if p.is_file()]
    unmapped = [
        fn for fn in sheets_files
        if not any(k in links_json for k in (fn, fn.replace(" ", "_"), fn.replace("_", " ")))
    ]
    assert not unmapped, f"Arquivos sem vínculo em google_drive_links.json: {unmapped}"


def test_portal_redmine_sheets_and_all_restored_tabs_e2e():
    """Valida no navegador real (Playwright) Qualidade -> Redmine, Google Sheets e todas as abas restauradas."""
    assert PORTAL_HTML.exists(), f"Portal não encontrado em {PORTAL_HTML}"
    url = PORTAL_HTML.as_uri()

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda err: errors.append(f"PAGEERROR: {err}"))
        page.on("console", lambda msg: errors.append(f"CONSOLE.error: {msg.text}") if msg.type == "error" else None)

        page.goto(url)
        page.wait_for_timeout(800)

        # 1. Qualidade -> Redmine
        page.locator(".sp-menu-btn", has_text="Qualidade").click()
        page.wait_for_timeout(150)
        redmine_link = page.locator(".sp-dropdown-menu a", has_text="Redmine")
        assert redmine_link.count() >= 1
        redmine_link.first.click()
        page.wait_for_timeout(300)

        assert page.locator("#pane-list-viewer.active").count() == 1
        headers = page.locator("#list-viewer-thead th").all_inner_texts()
        assert len(headers) == 49, f"Esperado 49 cabeçalhos (checkbox + # + 47 cols Redmine), obtido {len(headers)}: {headers}"
        assert any("Logo" in h for h in headers), f"Coluna Logo ausente nos cabeçalhos: {headers}"
        assert any("Praca" in h for h in headers) and any("RedmineStatus" in h for h in headers) and any("TecnicoResponsavel" in h for h in headers)

        # Apenas Qualidade deve estar ativo no menu superior (nao DEV junto)
        active_menu_btns = page.locator(".sp-menu-btn.active").all_inner_texts()
        assert len(active_menu_btns) == 1 and "Qualidade" in active_menu_btns[0], f"Menus ativos inesperados: {active_menu_btns}"

        rows = page.locator("#list-viewer-tbody tr")
        assert rows.count() >= 400
        top_row = rows.nth(0).inner_text().replace("\n", " | ")
        second_row = rows.nth(1).inner_text().replace("\n", " | ")
        assert "#9876" in top_row and "Ji-Paraná" in top_row, f"Top row inesperada: {top_row}"
        assert "#9875" in second_row and "Marcelo Pereira Silva" in second_row, f"Segunda row inesperada (deve conter #9875 e responsável): {second_row}"

        # Logos reais renderizadas na tabela (naturalWidth > 0)
        broken_logos = page.evaluate("""() => {
            const imgs = Array.from(document.querySelectorAll('#list-viewer-tbody img')).slice(0, 10);
            return {
                count: imgs.length,
                broken: imgs.filter(img => !img.complete || img.naturalWidth === 0).map(img => img.src)
            };
        }""")
        assert broken_logos["count"] >= 5 and len(broken_logos["broken"]) == 0, f"Logos com falha de carregamento: {broken_logos}"

        # Abas de exibição rápidas estilo SharePoint (Andamento | Pendente | Resolvido | Todos os Itens)
        page.locator("#list-viewer-views-bar .sp-view-tab", has_text="Pendente").click()
        page.wait_for_timeout(150)
        pend_count = page.locator("#list-viewer-tbody tr").count()
        assert 0 < pend_count < 500, f"Filtro Pendente inesperado: {pend_count}"
        page.locator("#list-viewer-views-bar .sp-view-tab", has_text="Todos os Itens").click()
        page.wait_for_timeout(150)
        assert page.locator("#list-viewer-tbody tr").count() >= 400

        # Botão Abrir no Google Sheets no viewer de listas
        gs_btn = page.locator("#pane-list-viewer button", has_text="Abrir no Google Sheets")
        assert gs_btn.count() == 1 and gs_btn.is_visible()
        opened_urls = page.evaluate("""async () => {
            window.__openedUrls = [];
            const origOpen = window.open;
            window.open = (u) => { window.__openedUrls.push(u); return null; };
            try {
                await copyGenericListToSheets();
                return window.__openedUrls;
            } finally {
                window.open = origOpen;
            }
        }""")
        assert any("docs.google.com/spreadsheets/a/ibope.com/create" in u for u in opened_urls)

        # 2. Botão top-bar 'Links de Internet dos Parceiros' deve abrir a lista de 126 registros
        page.locator(".sp-menu-btn", has_text="Links de Internet dos Parceiros").click()
        page.wait_for_timeout(300)
        assert page.locator("#pane-list-viewer.active").count() == 1
        assert page.locator("#list-viewer-tbody tr").count() == 126

        # 3. Todas as listas críticas restauradas / mapeadas
        lists_to_check = [
            ("solicitacoes", "Solicitações de Acesso"),
            ("backup", "Validação de Backup"),
            ("falhas", "Confirmação de Falhas"),
            ("cidades", "Mapeamento de Cidades e Emissoras"),
            ("gestaoservicos", "Painel de Gestão de Serviços dos CS"),
            ("monitoramentocanais", "Monitoramento de Canais CS"),
            ("streaming_cgd", "Mapeamento de Streaming CGD"),
            ("redescs", "Configurações de Rede do CS"),
            ("redepcd", "Mapeamento de Rede do CPD"),
            ("contatos_captacao", "Contatos do Suporte Captação"),
            ("pvs_unificado", "Base Unificada PVs"),
            ("emissoras_base", "Base de Emissoras"),
            ("remoto_latam", "Acesso Remoto America Central"),
        ]
        for pane_id, title in lists_to_check:
            page.evaluate("([id, t]) => showPane(id, t)", [pane_id, title])
            page.wait_for_timeout(120)
            assert page.locator("#pane-list-viewer.active").count() == 1, f"{pane_id} não abriu #pane-list-viewer"
            rc = page.locator("#list-viewer-tbody tr").count()
            thc = page.locator("#list-viewer-thead th").count()
            first_txt = page.locator("#list-viewer-tbody tr").first.inner_text()
            assert rc > 0 and "Nenhum registro" not in first_txt, f"Lista {pane_id} vazia"
            assert thc > 2, f"Lista {pane_id} sem colunas renderizadas"

        # 4. Bibliotecas (Drives) restauradas (incluindo Redmine_JSON)
        drives_to_check = [
            ("procedimentos", "Procedimentos N1"),
            ("documentos", "Documentos Compartilhados"),
            ("metas", "Metas"),
            ("sla", "SLA"),
            ("redmine_json", "Redmine JSON"),
            ("relatorios_futebol", "Relatórios de Jogos"),
        ]
        for drive_pane, title in drives_to_check:
            page.evaluate("([id, t]) => showPane(id, t)", [drive_pane, title])
            page.wait_for_timeout(120)
            assert page.locator("#pane-drive-viewer.active").count() == 1, f"Drive {drive_pane} não abriu viewer"
            rc = page.locator("#drive-viewer-tbody tr").count()
            first_txt = page.locator("#drive-viewer-tbody tr").first.inner_text()
            assert rc > 0 and "Esta biblioteca está vazia" not in first_txt, f"Drive {drive_pane} vazio"

        # Verificar também o pane dedicado #pane-remoto e o drive Acesso Remoto (Guatemala -> Bloco 02)
        page.evaluate("() => showPane('remoto', 'Acesso Remoto')")
        page.wait_for_timeout(120)
        assert page.locator("#pane-remoto.active").count() == 1
        page.evaluate("() => openDrive('Acesso Remoto', 'Acesso Remoto & América Central')")
        page.wait_for_timeout(150)
        assert "Guatemala" in page.locator("#drive-viewer-tbody").inner_text()

        # 5. Abertura direta 1-clique no Google Sheets (@ibope.com) sem modal manual para Escala 2026
        page.evaluate("() => showPane('escala', 'Escala de Trabalho 2026')")
        page.wait_for_timeout(200)
        assert page.locator("#pane-escala.active").count() == 1
        escala_opened = page.evaluate("""() => {
            window.__escalaUrls = [];
            const origOpen = window.open;
            window.open = (u) => { window.__escalaUrls.push(u); return null; };
            try {
                handleOpenGoogleSheetsDirect(encodeURIComponent('Escala_de_trabalho_2026.xlsx'), 'Escala_de_trabalho_2026.xlsx', 'Escala_de_trabalho_2026.xlsx');
                return {
                    urls: window.__escalaUrls,
                    linkerModalOpen: !!document.getElementById('modal-gsheet-linker')
                };
            } finally {
                window.open = origOpen;
            }
        }""")
        assert not escala_opened["linkerModalOpen"], "Escala 2026 não deve abrir modal manual quando vinculada ao Drive"
        assert any("docs.google.com/spreadsheets/d/1VOIcgEBtHdtMvd2nS-RzVjNE1BBCgiZGqlSohCk4eIY/edit" in u for u in escala_opened["urls"]), escala_opened

        # 6. Botão "📈 Sheets" em Drive viewer (ex: Mapa Campeonatos 2026 SAM) também deve abrir direto no Google Sheets sem modal
        page.evaluate("() => showPane('mapacampeonatos', 'Mapa Campeonatos 2026 SAM')")
        page.wait_for_timeout(200)
        sla_opened = page.evaluate("""() => {
            window.__slaUrls = [];
            const origOpen = window.open;
            window.open = (u) => { window.__slaUrls.push(u); return null; };
            try {
                const btn = document.querySelector("#drive-viewer-tbody button[onclick*='handleOpenGoogleSheetsDirect']");
                if (btn) btn.click();
                return {
                    foundBtn: !!btn,
                    urls: window.__slaUrls,
                    linkerModalOpen: !!document.getElementById('modal-gsheet-linker')
                };
            } finally {
                window.open = origOpen;
            }
        }""")
        assert sla_opened["foundBtn"], "Drive Mapa Campeonatos 2026 SAM deve listar planilha com botão Sheets"
        assert not sla_opened["linkerModalOpen"], "Planilha Mapa Campeonatos 2026 SAM não deve abrir modal manual"
        assert any("docs.google.com/spreadsheets/d/" in u for u in sla_opened["urls"]), sla_opened

        assert len(errors) == 0, f"Erros de console/runtime encontrados: {errors}"
        browser.close()
