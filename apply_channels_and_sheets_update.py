# -*- coding: utf-8 -*-
import os
import re
import json

BASE_DIR = r"E:\desenvolvimento\Monitor_Esportes"
FILES = [
    os.path.join(BASE_DIR, "docs", "index.html"),
    os.path.join(BASE_DIR, "portal_web", "index.html")
]

STREAM_CHANNELS = [
    "Bage TV",
    "Baldasso TV",
    "Atlantida TV",
    "Gaucha Esportes",
    "Gaucha",
    "Esporte Band RS",
    "Cazé TV",
    "Amazon Prime",
    "Netflix",
    "TNT / MAX / Record",
    "YouTube",
    "DAZN",
    "Outros"
]

def update_file(path):
    print(f"Atualizando {path}...")
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. Atualizar new-stream-canal select
    options_canal = "\n".join([f'                <option value="{c}">{c}</option>' for c in STREAM_CHANNELS])
    old_select_canal_pattern = r'<select id="new-stream-canal" class="sp-form-select" required>.*?</select>'
    new_select_canal = f'<select id="new-stream-canal" class="sp-form-select" required>\n{options_canal}\n              </select>'
    content = re.sub(old_select_canal_pattern, new_select_canal, content, flags=re.DOTALL)

    # 2. Atualizar filter-canal select
    filter_opts = ['            <option value="">Todos os Canais</option>']
    for c in STREAM_CHANNELS:
        if c == "Outros": continue
        val = c.lower()
        if "prime" in val: val = "prime"
        elif "cazé" in val or "caze" in val: val = "cazé"
        elif "netflix" in val: val = "netflix"
        elif "tnt" in val: val = "tnt"
        elif "record" in val: val = "record"
        filter_opts.append(f'            <option value="{val}">{c}</option>')
    new_filter_canal_block = f'<select id="filter-canal" class="select-field" onchange="renderTable()">\n' + "\n".join(filter_opts) + '\n          </select>'
    old_filter_canal_pattern = r'<select id="filter-canal" class="select-field" onchange="renderTable()">.*?</select>'
    content = re.sub(old_filter_canal_pattern, new_filter_canal_block, content, flags=re.DOTALL)

    # 3. Atualizar getChannelBadge
    new_get_channel_badge = '''    function getChannelBadge(canal) {
      const c = String(canal || "").toLowerCase();
      if (c.includes("bage")) return '<span class="badge" style="background:#334155;color:#fff;">Bage TV</span>';
      if (c.includes("baldasso")) return '<span class="badge" style="background:#991B1B;color:#fff;">Baldasso TV</span>';
      if (c.includes("atlantida")) return '<span class="badge" style="background:#0284C7;color:#fff;">Atlantida TV</span>';
      if (c.includes("gaucha esportes") || c.includes("gaucha esporte")) return '<span class="badge" style="background:#D97706;color:#fff;">Gaucha Esportes</span>';
      if (c.includes("gaucha")) return '<span class="badge" style="background:#EA580C;color:#fff;">Gaucha</span>';
      if (c.includes("band rs") || c.includes("esporte band")) return '<span class="badge" style="background:#16A34A;color:#fff;">Esporte Band RS</span>';
      if (c.includes("cazé") || c.includes("caze")) return '<span class="badge badge-caze">' + canal + '</span>';
      if (c.includes("prime") || c.includes("amazon")) return '<span class="badge badge-prime">' + canal + '</span>';
      if (c.includes("netflix")) return '<span class="badge badge-netflix">' + canal + '</span>';
      if (c.includes("tnt") || c.includes("max") || c.includes("hbo")) return '<span class="badge badge-tnt">' + canal + '</span>';
      if (c.includes("record")) return '<span class="badge badge-record">' + canal + '</span>';
      if (c.includes("dazn")) return '<span class="badge badge-dazn">' + canal + '</span>';
      if (c.includes("youtube")) return '<span class="badge" style="background:#DC2626;color:#fff;">YouTube</span>';
      return '<span class="badge badge-default">' + (canal || "-") + '</span>';
    }'''
    old_badge_pattern = r'function getChannelBadge\(canal\) \{.*?\n    \}'
    content = re.sub(old_badge_pattern, new_get_channel_badge, content, flags=re.DOTALL)

    # 4. Atualizar buildSmartFieldHtml para Canal de Transmissão
    channel_smart_case = '''      // 0. Canal de Transmissão (Programação de Streaming)
      if (titleLower.includes("transmiss") || titleLower === "canal" || titleLower.includes("canal de transmiss") || colId.toLowerCase().includes("transmiss")) {
        const canaisStreaming = ["Bage TV", "Baldasso TV", "Atlantida TV", "Gaucha Esportes", "Gaucha", "Esporte Band RS", "Cazé TV", "Amazon Prime", "Netflix", "TNT / MAX / Record", "YouTube", "DAZN", "Outros"];
        const options = canaisStreaming.map(c => `<option value="${c}" ${val.toLowerCase() === c.toLowerCase() ? "selected" : ""}>${c}</option>`).join('');
        return `
          <div class="sp-form-group">
            <label class="sp-form-label">${colTitle}</label>
            <select name="${colId}" class="sp-form-input list-dyn-input" style="width: 100%; height: 38px;">
              <option value="">Selecione o Canal de Transmissão...</option>
              ${options}
            </select>
          </div>
        `;
      }
'''
    if 'titleLower.includes("transmiss")' not in content:
        content = content.replace('function buildSmartFieldHtml(colId, colTitle, currentValue) {', 'function buildSmartFieldHtml(colId, colTitle, currentValue) {\n' + channel_smart_case)

    # 5. Atualizar botão e modal do Google Sheets no Editor de Planilhas
    old_gsheets_btn = r'<a href="https://docs\.google\.com/spreadsheets/u/0/".*?</a>'
    new_gsheets_btn = '''<button type="button" id="btn-open-gsheets-smart" class="btn-action" style="background:linear-gradient(135deg,#059669,#047857);color:#fff;font-weight:700;font-size:11.5px;padding:6px 12px;border-radius:5px;display:inline-flex;align-items:center;gap:5px;border:none;cursor:pointer;" title="Abrir esta planilha no Google Sheets na nuvem em tempo real">
                  <span>📈</span> Abrir no Google Sheets
                </button>'''
    content = re.sub(old_gsheets_btn, new_gsheets_btn, content)

    # Injetar listener para o botão btn-open-gsheets-smart no editor
    wire_gsheet_btn = '''        const btnGSheetsSmart = editorModal.querySelector('#btn-open-gsheets-smart');
        if (btnGSheetsSmart) {
          btnGSheetsSmart.addEventListener('click', () => {
            handleOpenGoogleSheetsDirect(encodedDoc, cleanFileName, directDocUrl);
          });
        }
'''
    if '#btn-open-gsheets-smart' not in content:
        content = content.replace("const btnDesktopExcel = editorModal.querySelector('#btn-open-desktop-excel');", wire_gsheet_btn + "\n        const btnDesktopExcel = editorModal.querySelector('#btn-open-desktop-excel');")

    # Injetar funções globais do Google Sheets Linker Modal se ainda não existirem
    gsheets_linker_js = '''
    // ==========================================
    // MODAL DE VINCULAÇÃO E ABERTURA DIRETA NO GOOGLE SHEETS
    // ==========================================
    function openGoogleSheetLinkerModal(docNameEsc, cleanFileName, directDocUrl) {
      const docName = decodeURIComponent(docNameEsc || 'Planilha.xlsx');
      const prev = document.getElementById('modal-gsheet-linker');
      if (prev) prev.remove();

      const savedUrl = localStorage.getItem('sp_gsheet_link_' + docName) || '';

      const modalHtml = `
        <div class="sp-modal-overlay" id="modal-gsheet-linker" style="display:flex;position:fixed;inset:0;background:rgba(15,23,42,0.8);z-index:10060;justify-content:center;align-items:center;padding:16px;">
          <div style="background:#fff;border-radius:10px;max-width:580px;width:100%;overflow:hidden;box-shadow:0 20px 25px -5px rgba(0,0,0,0.3);">
            <div style="background:linear-gradient(135deg,#059669,#047857);color:#fff;padding:14px 18px;display:flex;justify-content:space-between;align-items:center;">
              <div style="display:flex;align-items:center;gap:10px;">
                <span style="font-size:22px;">📊</span>
                <div>
                  <h4 style="margin:0;font-size:15px;font-weight:700;">Abrir no Google Sheets (Nuvem em Tempo Real)</h4>
                  <div style="font-size:11px;opacity:0.9;margin-top:2px;">${docName}</div>
                </div>
              </div>
              <button type="button" onclick="document.getElementById('modal-gsheet-linker').remove()" style="background:none;border:none;color:#fff;font-size:24px;cursor:pointer;line-height:1;">&times;</button>
            </div>
            <div style="padding:18px 20px;font-size:12.5px;color:#334155;line-height:1.5;">
              <div style="background:#F0FDF4;border:1px solid #BBF7D0;border-left:4px solid #10B981;border-radius:6px;padding:10px 12px;margin-bottom:14px;color:#166534;font-size:12px;">
                💡 <b>Edição Colaborativa em Tempo Real:</b> Para que o Google Sheets carregue esta planilha exata com todas as abas e salve automaticamente na nuvem, informe o link do arquivo no seu Google Drive corporativo.
              </div>

              <label style="font-weight:700;display:block;margin-bottom:4px;color:#1E293B;">Link da Planilha no Google Sheets / Drive:</label>
              <div style="display:flex;gap:6px;margin-bottom:6px;">
                <input type="url" id="input-modal-gsheet-url" placeholder="Cole aqui a URL (https://docs.google.com/spreadsheets/d/...)" value="${savedUrl}" style="flex:1;padding:8px 12px;font-size:12px;border:1px solid #CBD5E1;border-radius:5px;outline:none;">
                <button type="button" onclick="saveAndOpenGSheetDirect('${encodeURIComponent(docName)}')" class="btn-action" style="background:#059669;color:#fff;font-weight:700;padding:8px 14px;border:none;border-radius:5px;cursor:pointer;display:inline-flex;align-items:center;gap:4px;">
                  <span>💾</span> Salvar &amp; Abrir
                </button>
              </div>
              <div style="font-size:11px;color:#64748B;margin-bottom:16px;">
                * Uma vez salvo, qualquer clique em "Abrir no Google Sheets" abrirá o arquivo diretamente em tempo real.
              </div>

              <div style="border-top:1px solid #E2E8F0;padding-top:12px;">
                <div style="font-weight:700;font-size:12px;color:#475569;margin-bottom:8px;">Ações Rápidas:</div>
                <div style="display:flex;gap:8px;flex-wrap:wrap;">
                  <a href="${directDocUrl || ('sheets/' + encodeURIComponent(docName))}" download="${cleanFileName || docName}" class="btn-action" style="background:#0F766E;color:#fff;text-decoration:none;padding:6px 12px;border-radius:4px;font-size:11.5px;display:inline-flex;align-items:center;gap:5px;">
                    <span>📥</span> Baixar .xlsx Original
                  </a>
                  <a href="https://drive.google.com/drive/u/0/my-drive" target="_blank" rel="noopener noreferrer" class="btn-action btn-action-secondary" style="font-size:11.5px;text-decoration:none;display:inline-flex;align-items:center;gap:5px;">
                    <span>📁</span> Google Drive Corporativo
                  </a>
                  <a href="https://sheets.new" target="_blank" rel="noopener noreferrer" class="btn-action btn-action-secondary" style="font-size:11.5px;text-decoration:none;display:inline-flex;align-items:center;gap:5px;">
                    <span>➕</span> Criar Planilha Nova (sheets.new)
                  </a>
                </div>
              </div>
            </div>
            <div style="background:#F8FAFC;border-top:1px solid #E2E8F0;padding:10px 18px;display:flex;justify-content:flex-end;">
              <button type="button" class="btn-action btn-action-secondary" onclick="document.getElementById('modal-gsheet-linker').remove()">Fechar</button>
            </div>
          </div>
        </div>
      `;
      document.body.insertAdjacentHTML('beforeend', modalHtml);
    }
    window.openGoogleSheetLinkerModal = openGoogleSheetLinkerModal;

    function saveAndOpenGSheetDirect(docNameEsc) {
      const docName = decodeURIComponent(docNameEsc || '');
      const inp = document.getElementById('input-modal-gsheet-url');
      const url = (inp ? inp.value : '').trim();
      if (!url || !url.startsWith('http')) {
        showToast('Informe uma URL válida do Google Sheets / Drive (https://...).', 'warning');
        return;
      }
      localStorage.setItem('sp_gsheet_link_' + docName, url);
      document.getElementById('modal-gsheet-linker')?.remove();
      showToast('✅ Link vinculado com sucesso! Abrindo no Google Sheets...', 'success');
      window.open(url, '_blank');
    }
    window.saveAndOpenGSheetDirect = saveAndOpenGSheetDirect;

    function handleOpenGoogleSheetsDirect(docNameEsc, cleanFileName, directDocUrl) {
      const docName = decodeURIComponent(docNameEsc || '');
      const savedUrl = localStorage.getItem('sp_gsheet_link_' + docName) || '';
      if (savedUrl && savedUrl.startsWith('http')) {
        window.open(savedUrl, '_blank');
        showToast('📈 Abrindo ' + docName + ' no Google Sheets...', 'success');
      } else {
        openGoogleSheetLinkerModal(docNameEsc, cleanFileName, directDocUrl);
      }
    }
    window.handleOpenGoogleSheetsDirect = handleOpenGoogleSheetsDirect;
'''
    if 'function openGoogleSheetLinkerModal' not in content:
        content = content.replace('window.openOnlineSheetEditor = openOnlineSheetEditor;', 'window.openOnlineSheetEditor = openOnlineSheetEditor;\n' + gsheets_linker_js)

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"[OK] {path} atualizado com sucesso.")

for p in FILES:
    update_file(p)
