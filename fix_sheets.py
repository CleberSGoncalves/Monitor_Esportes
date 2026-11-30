# -*- coding: utf-8 -*-
import os

FILES = [
    r"E:\desenvolvimento\Monitor_Esportes\docs\index.html",
    r"E:\desenvolvimento\Monitor_Esportes\portal_web\index.html"
]

OLD_A = """                <!-- ABRIR NO GOOGLE SHEETS -->
                <a href="https://docs.google.com/spreadsheets/u/0/" target="_blank" rel="noopener noreferrer" class="btn-action" style="background:rgba(255,255,255,0.18);color:#fff;font-weight:700;font-size:11.5px;padding:6px 12px;border-radius:5px;display:inline-flex;align-items:center;gap:5px;border:1px solid rgba(255,255,255,0.4);text-decoration:none;cursor:pointer;">
                  <span>📈</span> Abrir no Google Sheets
                </a>"""

NEW_BTN = """                <!-- ABRIR NO GOOGLE SHEETS -->
                <button type="button" id="btn-open-gsheets-smart" class="btn-action" style="background:linear-gradient(135deg,#059669,#047857);color:#fff;font-weight:700;font-size:11.5px;padding:6px 12px;border-radius:5px;display:inline-flex;align-items:center;gap:5px;border:none;cursor:pointer;" title="Abrir esta planilha no Google Sheets na nuvem em tempo real">
                  <span>📈</span> Abrir no Google Sheets
                </button>"""

WIRE_EVENT = """        // Botão Google Sheets Inteligente
        const btnGSheetsSmart = editorModal.querySelector('#btn-open-gsheets-smart');
        if (btnGSheetsSmart) {
          btnGSheetsSmart.addEventListener('click', () => {
            handleOpenGoogleSheetsDirect(encodedDoc, cleanFileName, directDocUrl);
          });
        }
"""

GSHEET_FUNCS = """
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
"""

for file_path in FILES:
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Normalize line endings to \n
    content = content.replace("\r\n", "\n")
    old_a_norm = OLD_A.replace("\r\n", "\n")

    if old_a_norm in content:
        content = content.replace(old_a_norm, NEW_BTN)
        print(f"Replaced OLD_A in {file_path}")
    else:
        print(f"OLD_A not found in {file_path}")

    if "btnGSheetsSmart" not in content:
        target_hook = "const resetBtn = editorModal.querySelector('#btn-sheet-reset');"
        if target_hook in content:
            content = content.replace(target_hook, WIRE_EVENT + "\n        " + target_hook)
            print(f"Injected WIRE_EVENT in {file_path}")
        else:
            print(f"target_hook not found in {file_path}")

    if "handleOpenGoogleSheetsDirect" not in content:
        hook_funcs = "window.openOnlineSheetEditor = openOnlineSheetEditor;"
        if hook_funcs in content:
            content = content.replace(hook_funcs, hook_funcs + "\n" + GSHEET_FUNCS)
            print(f"Injected GSHEET_FUNCS in {file_path}")
        else:
            print(f"hook_funcs not found in {file_path}")

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Done with {file_path}")
