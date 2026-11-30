# -*- coding: utf-8 -*-
import os
import re

FILES = [
    r"E:\desenvolvimento\Monitor_Esportes\docs\index.html",
    r"E:\desenvolvimento\Monitor_Esportes\portal_web\index.html"
]

CHANNELS = [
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
    "DAZN"
]

for file_path in FILES:
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. Update filter-canal
    filter_opts = ['            <option value="">Todos os Canais</option>']
    for c in CHANNELS:
        filter_opts.append(f'            <option value="{c}">{c}</option>')
    new_filter_block = '<select id="filter-canal" class="select-field" onchange="renderTable()">\n' + '\n'.join(filter_opts) + '\n          </select>'
    content = re.sub(r'<select id="filter-canal"[^>]*>.*?</select>', new_filter_block, content, flags=re.DOTALL)

    # 2. Update new-stream-canal
    stream_opts = [f'                <option value="{c}">{c}</option>' for c in CHANNELS]
    stream_opts.append('                <option value="Outros">Outros</option>')
    new_stream_block = '<select id="new-stream-canal" class="sp-form-select" required>\n' + '\n'.join(stream_opts) + '\n              </select>'
    content = re.sub(r'<select id="new-stream-canal"[^>]*>.*?</select>', new_stream_block, content, flags=re.DOTALL)

    # 3. Update smart button in sheet editor
    smart_btn = '''<button type="button" id="btn-open-gsheets-smart" class="btn-action" style="background:linear-gradient(135deg,#059669,#047857);color:#fff;font-weight:700;font-size:11.5px;padding:6px 12px;border-radius:5px;display:inline-flex;align-items:center;gap:5px;border:none;cursor:pointer;" title="Abrir esta planilha no Google Sheets na nuvem em tempo real">
                  <span>📈</span> Abrir no Google Sheets
                </button>'''
    content = re.sub(r'<a href="https://docs\.google\.com/spreadsheets/u/0/".*?</a>', smart_btn, content, flags=re.DOTALL)

    # 4. Wire click event for btn-open-gsheets-smart if not wired
    if "btnGSheetsSmart.addEventListener" not in content:
        wire_code = '''        // Botão Google Sheets Inteligente
        const btnGSheetsSmart = editorModal.querySelector('#btn-open-gsheets-smart');
        if (btnGSheetsSmart) {
          btnGSheetsSmart.addEventListener('click', () => {
            handleOpenGoogleSheetsDirect(encodedDoc, cleanFileName, directDocUrl);
          });
        }
'''
        content = content.replace("const resetBtn = editorModal.querySelector('#btn-sheet-reset');", wire_code + "\n        const resetBtn = editorModal.querySelector('#btn-sheet-reset');")

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Successfully updated {file_path}")
