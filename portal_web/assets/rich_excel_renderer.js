/**
 * Rich Excel Renderer — Fidelidade Visual Estilo Excel Online / SharePoint / Google Sheets
 * Renderiza planilhas extraídas de .xlsx preservando:
 * - Cores de fundo/fonte (RGB, Theme+Tint, Indexed)
 * - Células mescladas (rowspan/colspan)
 * - Texto rotacionado vertical (90°)
 * - Bordas reais, larguras de coluna, alturas de linha e alinhamentos
 * - Barra de fórmulas fx + caixa de nome (A1, N19...) + cabeçalhos A..Z..AM
 * - Abas coloridas estilo Excel no rodapé
 */
(function () {
  "use strict";

  window.__RICH_SHEET_CACHE = window.__RICH_SHEET_CACHE || {};

  function colIndexToLetter(idx0) {
    let n = idx0 + 1;
    let s = "";
    while (n > 0) {
      const rem = (n - 1) % 26;
      s = String.fromCharCode(65 + rem) + s;
      n = Math.floor((n - 1) / 26);
    }
    return s;
  }

  function escHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function normKey(name) {
    return String(name || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "");
  }

  function findManifestEntry(docName) {
    const man = window.__RICH_SHEETS_MANIFEST || {};
    if (man[docName]) return { key: docName, meta: man[docName] };
    const clean = String(docName || "").trim();
    if (man[clean]) return { key: clean, meta: man[clean] };
    const nk = normKey(clean);
    for (const k of Object.keys(man)) {
      if (normKey(k) === nk) return { key: k, meta: man[k] };
    }
    // Fallback parcial para arquivos sem extensão no nome
    for (const k of Object.keys(man)) {
      const kk = normKey(k.replace(/\.(xlsx|xls|xlsm|xlsb|csv|ods)$/i, ""));
      if (kk && (kk === nk || nk.includes(kk) || kk.includes(nk))) {
        return { key: k, meta: man[k] };
      }
    }
    return null;
  }

  function loadRichSheetByName(docName) {
    return new Promise((resolve) => {
      // Caso especial: Escala de Trabalho 2026 já pré-carregada
      const low = String(docName || "").toLowerCase();
      if (
        (low.includes("escala_de_trabalho_2026") || low.includes("escala de trabalho 2026")) &&
        window.__ESCALA_2026_RICH
      ) {
        return resolve(window.__ESCALA_2026_RICH);
      }

      const found = findManifestEntry(docName);
      if (!found || !found.meta || !found.meta.slug) {
        return resolve(null);
      }
      const slug = found.meta.slug;
      if (window.__RICH_SHEET_CACHE[slug]) {
        return resolve(window.__RICH_SHEET_CACHE[slug]);
      }

      // Carrega via tag <script> (funciona em https://, Google Sites e file:/// sem CORS!)
      const script = document.createElement("script");
      script.src = `assets/rich_sheets/${slug}.js?v=20261201d`;
      script.async = true;
      const timer = setTimeout(() => resolve(window.__RICH_SHEET_CACHE[slug] || null), 8000);
      script.onload = () => {
        clearTimeout(timer);
        resolve(window.__RICH_SHEET_CACHE[slug] || null);
      };
      script.onerror = () => {
        clearTimeout(timer);
        // Fallback via fetch JSON se disponível
        if (window.location.protocol !== "file:") {
          fetch(`assets/rich_sheets/${slug}.json?v=20261201d`)
            .then((r) => (r.ok ? r.json() : null))
            .then((d) => {
              if (d) window.__RICH_SHEET_CACHE[slug] = d;
              resolve(d);
            })
            .catch(() => resolve(null));
        } else {
          resolve(null);
        }
      };
      document.head.appendChild(script);
    });
  }

  function buildCellInlineStyle(st, isVertical) {
    if (!st) return "";
    const parts = [];
    if (st.bg) parts.push(`background:${st.bg}`);
    if (st.fg) {
      parts.push(`color:${st.fg}`);
    } else if (st.bg) {
      // Contraste automático se fundo muito escuro sem cor de fonte explícita
      const hex = st.bg.replace("#", "");
      if (hex.length === 6) {
        const r = parseInt(hex.slice(0, 2), 16);
        const g = parseInt(hex.slice(2, 4), 16);
        const b = parseInt(hex.slice(4, 6), 16);
        const lum = 0.299 * r + 0.587 * g + 0.114 * b;
        if (lum < 95) parts.push("color:#FFFFFF");
        else parts.push("color:#0F172A");
      }
    }
    if (st.b) parts.push("font-weight:700");
    if (st.i) parts.push("font-style:italic");
    if (st.sz) parts.push(`font-size:${Math.max(9, Math.min(20, st.sz))}px`);
    if (st.ha === "c") parts.push("text-align:center");
    else if (st.ha === "r") parts.push("text-align:right");
    else if (st.ha === "l") parts.push("text-align:left");

    if (st.va === "t") parts.push("vertical-align:top");
    else if (st.va === "b") parts.push("vertical-align:bottom");
    else parts.push("vertical-align:middle");

    if (st.w && !isVertical) parts.push("white-space:pre-wrap;word-break:break-word");
    else if (!isVertical) parts.push("white-space:nowrap");

    if (st.bd) {
      if (st.bd.includes("T")) parts.push("border-top:2px solid #0F172A");
      else if (st.bd.includes("t")) parts.push("border-top:1px solid #334155");
      if (st.bd.includes("R")) parts.push("border-right:2px solid #0F172A");
      else if (st.bd.includes("r")) parts.push("border-right:1px solid #334155");
      if (st.bd.includes("B")) parts.push("border-bottom:2px solid #0F172A");
      else if (st.bd.includes("b")) parts.push("border-bottom:1px solid #334155");
      if (st.bd.includes("L")) parts.push("border-left:2px solid #0F172A");
      else if (st.bd.includes("l")) parts.push("border-left:1px solid #334155");
    }
    return parts.join(";");
  }

  function renderRichSheetHtml(workbook, sheetIndex, options) {
    const opts = options || {};
    const showHeaders = opts.showExcelHeaders !== false;
    const editable = opts.editable !== false;
    const editsMap = opts.editsMap || {};
    const sheets = workbook.sheets || [];
    const sheet = sheets[sheetIndex] || sheets[0];
    if (!sheet) return "<div style='padding:24px;color:#64748B;'>Planilha vazia.</div>";

    const styles = workbook.styles || [];
    const numRows = sheet.rows || 0;
    const numCols = sheet.cols || 0;
    const colWidths = sheet.colWidths || [];
    const rowHeights = sheet.rowHeights || [];
    const merges = sheet.merges || [];

    // Mapa de spans e células cobertas por merges
    const spanMap = new Map();
    const skipSet = new Set();
    for (const m of merges) {
      const [r0, c0, rs, cs] = m;
      spanMap.set(`${r0},${c0}`, [rs, cs]);
      for (let rr = r0; rr < r0 + rs; rr++) {
        for (let cc = c0; cc < c0 + cs; cc++) {
          if (rr !== r0 || cc !== c0) skipSet.add(`${rr},${cc}`);
        }
      }
    }

    // Colgroup para respeitar larguras reais do Excel e preencher 100% da viewport sem vazio cinza
    const baseDataW = Array.from({ length: numCols }, (_, c) => colWidths[c] || 70).reduce((a, b) => a + b, 0);
    const targetLogicalW = opts.targetLogicalWidth || 0;
    let colScale = 1;
    if (targetLogicalW > 0 && numCols > 0 && numCols < 22 && (36 + baseDataW) < targetLogicalW) {
      colScale = Math.min(2.2, (targetLogicalW - 36) / Math.max(1, baseDataW));
    }

    const scaledWidths = [];
    let dataWidthPx = 0;
    for (let c = 0; c < numCols; c++) {
      const w = Math.round((colWidths[c] || 70) * colScale);
      scaledWidths.push(w);
      dataWidthPx += w;
    }

    // Se ainda sobrar área livre à direita (ex: planilha de poucas colunas em monitor ultrawide),
    // estende a grade com colunas vazias editáveis estilo Excel/Google Sheets até preencher 100% da tela
    let extraCols = 0;
    let totalWidthPx = (showHeaders ? 36 : 0) + dataWidthPx;
    if (targetLogicalW > 0 && totalWidthPx < targetLogicalW) {
      const missingPx = targetLogicalW - totalWidthPx;
      extraCols = Math.min(26, Math.ceil(missingPx / 92));
      totalWidthPx += extraCols * 92;
    }
    const renderCols = numCols + extraCols;

    let colgroup = "<colgroup>";
    if (showHeaders) colgroup += '<col style="width:36px;">';
    for (let c = 0; c < numCols; c++) {
      colgroup += `<col style="width:${scaledWidths[c]}px;">`;
    }
    for (let ec = 0; ec < extraCols; ec++) {
      colgroup += '<col style="width:92px;">';
    }
    colgroup += "</colgroup>";

    // Cabeçalho de colunas A, B, C...
    let thead = "";
    if (showHeaders) {
      thead = '<thead><tr><th class="rx-corner"></th>';
      for (let c = 0; c < renderCols; c++) {
        thead += `<th class="rx-col-hdr" data-col="${c}">${colIndexToLetter(c)}</th>`;
      }
      thead += "</tr></thead>";
    }

    // Linhas extras estilo Excel para preencher altura da viewport em planilhas curtas
    const baseDataH = 22 + Array.from({ length: numRows }, (_, r) => rowHeights[r] || 21).reduce((a, b) => a + b, 0);
    const targetLogicalH = opts.targetLogicalHeight || 0;
    let extraRows = 0;
    if (targetLogicalH > 0 && baseDataH < targetLogicalH) {
      extraRows = Math.min(35, Math.ceil((targetLogicalH - baseDataH) / 22));
    }
    const renderRows = numRows + extraRows;

    // Corpo da planilha
    const cellsByRow = sheet.cells || [];
    const bodyRows = [];
    for (let r = 0; r < renderRows; r++) {
      const rowEntries = r < numRows ? (cellsByRow[r] || []) : [];
      const rowMap = new Map();
      for (const e of rowEntries) {
        rowMap.set(e[0], e);
      }

      const rh = r < numRows ? (rowHeights[r] || 21) : 22;
      let tr = `<tr style="height:${rh}px;" data-row="${r}">`;
      if (showHeaders) {
        tr += `<th class="rx-row-hdr" data-row="${r}">${r + 1}</th>`;
      }

      for (let c = 0; c < renderCols; c++) {
        const key = `${r},${c}`;
        if (skipSet.has(key)) continue;

        const entry = c < numCols ? rowMap.get(c) : null;
        const span = r < numRows && c < numCols ? spanMap.get(key) : null;
        const addr = colIndexToLetter(c) + (r + 1);
        const editKey = `${sheet.name}!${addr}`;
        const rawVal = entry ? entry[1] : "";
        const val = Object.prototype.hasOwnProperty.call(editsMap, editKey) ? editsMap[editKey] : rawVal;
        const stIdx = entry ? entry[2] : 0;
        const formula = entry && entry[3] ? entry[3] : "";
        const st = stIdx > 0 ? styles[stIdx - 1] : null;
        const isVert = Boolean(st && st.rot && st.rot >= 45);
        let inlineStyle = buildCellInlineStyle(st, isVert);

        // Comportamento fiel ao Excel: texto longo em célula sem wrap e com vizinha à direita vazia transborda visualmente
        if (val && !isVert && !(st && st.w) && !span && val.length > 6) {
          const rightEntry = rowMap.get(c + 1);
          const rightEmpty = !rightEntry || !rightEntry[1];
          if (rightEmpty) {
            inlineStyle = (inlineStyle ? inlineStyle + ";" : "") + "overflow:visible;text-overflow:clip;position:relative;z-index:2";
          }
        }

        let attrs = `class="rx-cell${isVert ? " rx-vert-cell" : ""}" data-addr="${addr}" data-row="${r}" data-col="${c}"`;
        if (span) {
          if (span[0] > 1) attrs += ` rowspan="${span[0]}"`;
          if (span[1] > 1) attrs += ` colspan="${span[1]}"`;
        }
        if (formula) attrs += ` data-formula="${escHtml(formula)}"`;
        if (inlineStyle) attrs += ` style="${inlineStyle}"`;
        if (editable) attrs += ' contenteditable="true" spellcheck="false"';

        const inner = isVert
          ? `<div class="rx-vert-text">${escHtml(val)}</div>`
          : escHtml(val);

        tr += `<td ${attrs}>${inner}</td>`;
      }
      tr += "</tr>";
      bodyRows.push(tr);
    }

    return `<table class="rx-excel-table" style="width:${totalWidthPx}px;">${colgroup}${thead}<tbody>${bodyRows.join("")}</tbody></table>`;
  }

  function renderTabsBarHtml(sheets, activeIdx, tabBtnClass) {
    return sheets
      .map((sh, idx) => {
        const isActive = idx === activeIdx;
        const tc = sh.tabColor || "";
        let bg = isActive ? "#FFFFFF" : "#F1F5F9";
        let fg = isActive ? "#0F172A" : "#334155";
        let borderBottom = isActive ? "3px solid #107C41" : "2px solid transparent";
        if (tc) {
          if (isActive) {
            bg = "#FFFFFF";
            borderBottom = `3px solid ${tc}`;
            fg = "#0F172A";
          } else {
            bg = tc;
            const hex = tc.replace("#", "");
            if (hex.length === 6) {
              const lum =
                0.299 * parseInt(hex.slice(0, 2), 16) +
                0.587 * parseInt(hex.slice(2, 4), 16) +
                0.114 * parseInt(hex.slice(4, 6), 16);
              fg = lum < 140 ? "#FFFFFF" : "#0F172A";
            }
          }
        }
        const label = sh.name === "Dezembro_Prototipo" ? "Dezembro" : sh.name;
        return `<button type="button" class="${tabBtnClass} rx-tab-btn${isActive ? " active" : ""}" data-sheet-idx="${idx}" style="background:${bg};color:${fg};border-bottom:${borderBottom};">${escHtml(label)}</button>`;
      })
      .join("");
  }

  function wireInteractiveGrid(container, sheetName, options) {
    const opts = options || {};
    const nameBox = opts.nameBox;
    const formulaBar = opts.formulaBar;
    const onCellEdit = opts.onCellEdit;

    let selectedTd = null;

    container.querySelectorAll("td.rx-cell").forEach((td) => {
      td.addEventListener("focus", () => {
        if (selectedTd) selectedTd.classList.remove("rx-selected");
        selectedTd = td;
        td.classList.add("rx-selected");

        const addr = td.getAttribute("data-addr") || "";
        const formula = td.getAttribute("data-formula") || "";
        const r = td.getAttribute("data-row");
        const c = td.getAttribute("data-col");

        container.querySelectorAll(".rx-col-hdr.rx-hdr-active, .rx-row-hdr.rx-hdr-active").forEach((el) =>
          el.classList.remove("rx-hdr-active")
        );
        const colHdr = container.querySelector(`.rx-col-hdr[data-col="${c}"]`);
        const rowHdr = container.querySelector(`.rx-row-hdr[data-row="${r}"]`);
        if (colHdr) colHdr.classList.add("rx-hdr-active");
        if (rowHdr) rowHdr.classList.add("rx-hdr-active");

        if (nameBox) nameBox.textContent = addr;
        if (formulaBar) formulaBar.value = formula || td.innerText;
      });

      td.addEventListener("input", () => {
        const addr = td.getAttribute("data-addr") || "";
        const txt = td.innerText;
        td.removeAttribute("data-formula");
        if (selectedTd === td && formulaBar) formulaBar.value = txt;
        if (typeof onCellEdit === "function") onCellEdit(sheetName, addr, txt);
      });
    });

    if (formulaBar) {
      formulaBar.oninput = () => {
        if (selectedTd) {
          const vertDiv = selectedTd.querySelector(".rx-vert-text");
          if (vertDiv) vertDiv.innerText = formulaBar.value;
          else selectedTd.innerText = formulaBar.value;
          const addr = selectedTd.getAttribute("data-addr") || "";
          if (typeof onCellEdit === "function") onCellEdit(sheetName, addr, formulaBar.value);
        }
      };
    }
  }

  function applySearchHighlight(container, keyword) {
    const kw = String(keyword || "").trim().toLowerCase();
    let matches = 0;
    container.querySelectorAll("td.rx-cell").forEach((td) => {
      td.classList.remove("rx-search-hit");
      if (kw && td.innerText.toLowerCase().includes(kw)) {
        td.classList.add("rx-search-hit");
        matches++;
      }
    });
    if (matches > 0) {
      const firstHit = container.querySelector("td.rx-cell.rx-search-hit");
      if (firstHit && firstHit.scrollIntoView) {
        firstHit.scrollIntoView({ behavior: "smooth", block: "center", inline: "center" });
      }
    }
    return matches;
  }

  // =========================================================================
  // RENDERIZADOR EMBUTIDO NA ABA "ESCALA DE TRABALHO" (FIDELIDADE SHAREPOINT)
  // =========================================================================
  let escalaActiveSheetIdx = -1;
  let escalaZoom = 0; // 0 = auto-fit à largura da tela

  function getSafeModalHeight() {
    const ih = window.innerHeight || 860;
    try {
      if (window.self !== window.top && window.screen && window.screen.availHeight) {
        return Math.min(ih, Math.max(580, window.screen.availHeight - 165));
      }
    } catch (e) {
      if (window.screen && window.screen.availHeight) {
        return Math.min(ih, Math.max(580, window.screen.availHeight - 165));
      }
    }
    return ih;
  }

  function computeAutoFitZoom(viewportEl, tableWidthPx, colsCount) {
    if (!viewportEl || !tableWidthPx) return 100;
    const availW = Math.max(600, (viewportEl.clientWidth || window.innerWidth || 1400) - 24);
    const rawPct = Math.floor((availW / tableWidthPx) * 100);
    if (colsCount >= 20) {
      return Math.max(75, Math.min(195, rawPct));
    }
    // Planilhas estreitas/médias: zoom nítido + colunas escaladas proporcionalmente + grade Excel preenchendo 100% da tela
    if (rawPct < 100) return Math.max(75, rawPct);
    const comfortable = availW >= 2000 ? 140 : availW >= 1450 ? 120 : 108;
    return Math.min(rawPct, comfortable);
  }

  function applyZoomToWrap(wrapEl, zoomPct) {
    if (!wrapEl) return;
    wrapEl.style.transform = "";
    wrapEl.style.zoom = `${zoomPct}%`;
  }

  function pickDefaultEscalaSheetIndex(sheets) {
    if (!sheets || !sheets.length) return 0;
    const monthNames = [
      "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
      "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
    ];
    const nowMonth = monthNames[new Date().getMonth()];
    let idx = sheets.findIndex((s) => s.name === nowMonth || s.name.startsWith(nowMonth));
    if (idx === -1) idx = sheets.findIndex((s) => s.name.toLowerCase().includes("dezembro"));
    if (idx === -1) idx = sheets.findIndex((s) => s.name !== "Exemplo");
    return idx >= 0 ? idx : 0;
  }

  function renderEscalaExcelExact(forceSheetIdx) {
    const hostEl = document.getElementById("escala-excel-exact-viewport");
    const tabsEl = document.getElementById("escala-excel-exact-tabs");
    const nameBox = document.getElementById("escala-fx-namebox");
    const formulaBar = document.getElementById("escala-fx-input");
    const sheetTitleEl = document.getElementById("escala-excel-active-label");
    if (!hostEl || !tabsEl) return;

    const wb = window.__ESCALA_2026_RICH;
    if (!wb || !wb.sheets || !wb.sheets.length) {
      hostEl.innerHTML = `<div style="padding:30px;text-align:center;color:#64748B;">Carregando planilha oficial da Escala de Trabalho 2026...</div>`;
      return;
    }

    // Oculta aba 'Exemplo' por padrão se houver meses reais, mantendo todas as demais abas oficiais
    const visibleSheets = wb.sheets.filter((s) => s.name !== "Exemplo");
    const wbView = { file: wb.file, styles: wb.styles, sheets: visibleSheets.length ? visibleSheets : wb.sheets };

    if (typeof forceSheetIdx === "number" && forceSheetIdx >= 0 && forceSheetIdx < wbView.sheets.length) {
      escalaActiveSheetIdx = forceSheetIdx;
    } else if (escalaActiveSheetIdx < 0 || escalaActiveSheetIdx >= wbView.sheets.length) {
      escalaActiveSheetIdx = pickDefaultEscalaSheetIndex(wbView.sheets);
    }

    const activeSheet = wbView.sheets[escalaActiveSheetIdx];
    const storageKey = "sp_rich_edits_" + encodeURIComponent("Escala_de_trabalho_2026.xlsx");
    let editsMap = {};
    try {
      editsMap = JSON.parse(localStorage.getItem(storageKey) || "{}");
    } catch (e) {}

    const tableWidthPx = 36 + (activeSheet.colWidths || []).reduce((a, b) => a + (b || 70), 0);
    const effectiveZoom = escalaZoom > 0 ? escalaZoom : computeAutoFitZoom(hostEl, tableWidthPx, activeSheet.cols || 39);
    const zoomLbl = document.getElementById("escala-zoom-label");
    if (zoomLbl) zoomLbl.textContent = effectiveZoom + "%";
    const availW = Math.max(600, (hostEl.clientWidth || window.innerWidth || 1400) - 18);
    const targetLogicalWidth = Math.floor(availW / (effectiveZoom / 100));

    hostEl.innerHTML = `<div class="rx-zoom-wrap" style="display:inline-block;background:#fff;box-shadow:0 2px 10px rgba(0,0,0,0.08);zoom:${effectiveZoom}%;">${renderRichSheetHtml(
      wbView,
      escalaActiveSheetIdx,
      { showExcelHeaders: true, editable: true, editsMap, targetLogicalWidth }
    )}</div>`;

    tabsEl.innerHTML = renderTabsBarHtml(wbView.sheets, escalaActiveSheetIdx, "escala-rx-tab");
    if (sheetTitleEl) {
      const displayLabel = activeSheet.name === "Dezembro_Prototipo" ? "Dezembro" : activeSheet.name;
      sheetTitleEl.textContent = `Aba: ${displayLabel} • ${activeSheet.rows} linhas × ${activeSheet.cols} colunas`;
    }

    tabsEl.querySelectorAll(".escala-rx-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = parseInt(btn.getAttribute("data-sheet-idx"), 10);
        renderEscalaExcelExact(idx);
      });
    });

    const saveEscalaBtn = document.getElementById("btn-escala-save-inline");
    if (saveEscalaBtn) {
      saveEscalaBtn.onclick = () => {
        try {
          localStorage.setItem(storageKey, JSON.stringify(editsMap));
        } catch (e) {}
        const nowStr = new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
        saveEscalaBtn.innerHTML = `✅ Salvo (${nowStr})`;
        saveEscalaBtn.style.background = "#16A34A";
        if (typeof window.showToast === "function") {
          window.showToast("✅ Alterações da Escala salvas localmente! Para edição na nuvem colaborativa, clique em 'Abrir / Editar no Google Sheets'.", "success");
        }
      };
    }

    wireInteractiveGrid(hostEl, activeSheet.name, {
      nameBox,
      formulaBar,
      onCellEdit: (shName, addr, val) => {
        editsMap[`${shName}!${addr}`] = val;
        try {
          localStorage.setItem(storageKey, JSON.stringify(editsMap));
        } catch (e) {}
        if (saveEscalaBtn) {
          const cnt = Object.keys(editsMap).length;
          saveEscalaBtn.innerHTML = `💾 Salvar (${cnt})`;
          saveEscalaBtn.style.background = "#D97706";
        }
      },
    });
  }

  function setEscalaExcelZoom(newZoom) {
    const hostEl = document.getElementById("escala-excel-exact-viewport");
    const wrap = hostEl ? hostEl.querySelector(".rx-zoom-wrap") : null;
    if (newZoom === "auto") {
      escalaZoom = 0;
      const tbl = hostEl ? hostEl.querySelector("table.rx-excel-table") : null;
      const wPx = tbl ? parseInt(tbl.style.width, 10) || tbl.offsetWidth : 1400;
      const cols = tbl ? tbl.querySelectorAll("th.rx-col-hdr").length : 39;
      const autoPct = computeAutoFitZoom(hostEl, wPx, cols);
      const lbl = document.getElementById("escala-zoom-label");
      if (lbl) lbl.textContent = autoPct + "%";
      applyZoomToWrap(wrap, autoPct);
      return;
    }
    escalaZoom = Math.max(60, Math.min(220, Number(newZoom) || 100));
    const lbl = document.getElementById("escala-zoom-label");
    if (lbl) lbl.textContent = escalaZoom + "%";
    applyZoomToWrap(wrap, escalaZoom);
  }

  function switchEscalaViewMode(mode) {
    const exactWrap = document.getElementById("escala-view-excel-exact");
    const cardsWrap = document.getElementById("escala-view-cards-compact");
    const btnExact = document.getElementById("btn-escala-mode-exact");
    const btnCards = document.getElementById("btn-escala-mode-cards");
    if (!exactWrap || !cardsWrap) return;

    if (mode === "cards") {
      exactWrap.style.display = "none";
      cardsWrap.style.display = "block";
      if (btnExact) btnExact.classList.remove("active");
      if (btnCards) btnCards.classList.add("active");
    } else {
      exactWrap.style.display = "block";
      cardsWrap.style.display = "none";
      if (btnExact) btnExact.classList.add("active");
      if (btnCards) btnCards.classList.remove("active");
      renderEscalaExcelExact();
    }
  }

  // =========================================================================
  // VISUALIZADOR / EDITOR FULLSCREEN FIEL AO EXCEL PARA TODAS AS PLANILHAS
  // =========================================================================
  async function openRichExcelModal(docNameEsc, displayTitleEsc) {
    const fileKey = decodeURIComponent(docNameEsc || "Planilha.xlsx");
    const name = displayTitleEsc ? decodeURIComponent(displayTitleEsc) : fileKey;
    const encodedDoc = encodeURIComponent(fileKey);
    const hasExt = /\.(xlsx|xls|xlsm|xlsb|csv|ods)$/i.test(name);
    const cleanFileName = hasExt ? name : `${name}.xlsx`;
    const isEscala2026 =
      fileKey.toLowerCase().includes("escala_de_trabalho_2026") ||
      fileKey.toLowerCase().includes("escala de trabalho 2026");
    const directDocUrl = isEscala2026 ? "Escala_de_trabalho_2026.xlsx" : `sheets/${encodedDoc}`;

    const storageKey = "sp_rich_edits_" + encodedDoc;
    let editsMap = {};
    try {
      editsMap = JSON.parse(localStorage.getItem(storageKey) || "{}");
    } catch (e) {}

    // Mostra loading instantâneo
    document.getElementById("modal-online-sheet-editor")?.remove();
    const loadingModal = document.createElement("div");
    loadingModal.id = "modal-online-sheet-editor";
    loadingModal.className = "sp-modal-overlay";
    loadingModal.style.cssText =
      "display:flex;position:fixed;inset:0;background:rgba(15,23,42,0.88);z-index:10050;justify-content:center;align-items:center;";
    loadingModal.innerHTML = `<div style="background:#fff;border-radius:10px;padding:28px 36px;text-align:center;box-shadow:0 20px 50px rgba(0,0,0,0.4);">
      <div style="font-size:32px;margin-bottom:8px;">📊</div>
      <div style="font-size:14px;font-weight:700;color:#0F172A;">Carregando planilha fiel ao Excel...</div>
      <div style="font-size:11.5px;color:#64748B;margin-top:4px;">${escHtml(name)}</div>
    </div>`;
    document.body.appendChild(loadingModal);

    const wb = await loadRichSheetByName(fileKey);
    loadingModal.remove();

    if (!wb || !wb.sheets || !wb.sheets.length) {
      // Fallback honesto se o .xlsx não estiver em disco ou for .xls legado
      const fallbackWb = {
        file: name,
        styles: [{ bg: "#EFF6FF", fg: "#1E3A8A", b: 1, bd: "trbl" }],
        sheets: [
          {
            name: "Aviso",
            rows: 3,
            cols: 2,
            colWidths: [180, 520],
            rowHeights: [28, 30, 30],
            merges: [],
            cells: [
              [[0, "Documento", 1], [1, "Status", 1]],
              [[0, name, 0], [1, "Planilha sem snapshot .xlsx local — use 'Abrir no Google Sheets' ou 'Baixar .xlsx' acima.", 0]],
            ],
          },
        ],
      };
      return mountFullExcelModal(fallbackWb, name, encodedDoc, cleanFileName, directDocUrl, storageKey, editsMap, false);
    }

    // Se for Escala 2026, abre direto na aba do mês atual (ou Dezembro) em vez de 'Exemplo'
    let startIdx = 0;
    if (isEscala2026) {
      startIdx = pickDefaultEscalaSheetIndex(wb.sheets);
    }
    mountFullExcelModal(wb, name, encodedDoc, cleanFileName, directDocUrl, storageKey, editsMap, true, startIdx);
  }

  function mountFullExcelModal(wb, name, encodedDoc, cleanFileName, directDocUrl, storageKey, editsMap, isRichAuthentic, startIdx) {
    let activeIdx = typeof startIdx === "number" ? startIdx : 0;
    let zoomPct = 0; // 0 = auto-fit à largura total da tela
    let dirtyCount = Object.keys(editsMap || {}).length;
    const extMatch = String(cleanFileName || name).match(/\.(xlsx|xls|xlsm|xlsb|csv|ods)$/i);
    const fileExtLabel = extMatch ? extMatch[0].toLowerCase() : ".xlsx";

    function renderModal() {
      document.getElementById("modal-online-sheet-editor")?.remove();
      const sheet = wb.sheets[activeIdx] || wb.sheets[0];
      const hasSavedUrl = Boolean(localStorage.getItem("sp_gsheet_link_" + name));
      const modalH = getSafeModalHeight();
      const availW = Math.max(700, (window.innerWidth || 1400) - 18);
      const availH = Math.max(360, modalH - 135);
      const tableWidthPx = 36 + (sheet.colWidths || []).reduce((a, b) => a + (b || 70), 0);
      const effectiveZoom =
        zoomPct > 0
          ? zoomPct
          : computeAutoFitZoom({ clientWidth: availW }, tableWidthPx, sheet.cols || 12);
      const targetLogicalWidth = Math.floor(availW / (effectiveZoom / 100));
      const targetLogicalHeight = Math.floor(availH / (effectiveZoom / 100));

      const modal = document.createElement("div");
      modal.id = "modal-online-sheet-editor";
      modal.className = "sp-modal-overlay";
      modal.style.cssText =
        `display:flex;position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(15,23,42,0.85);z-index:10050;width:100vw;height:100vh;overflow:hidden;margin:0;padding:0;align-items:flex-start;justify-content:center;`;

      const sourceBadge = isRichAuthentic
        ? '<span style="background:#D1FAE5;color:#065F46;padding:2px 8px;border-radius:4px;font-size:10.5px;font-weight:700;margin-left:8px;">✓ Layout Fiel ao Excel Original</span>'
        : '<span style="background:#FEF3C7;color:#92400E;padding:2px 8px;border-radius:4px;font-size:10.5px;font-weight:700;margin-left:8px;">Visualização Simplificada</span>';

      const saveBtnBg = dirtyCount > 0 ? "#D97706" : "#2563EB";
      const saveBtnText = dirtyCount > 0 ? `💾 Salvar Alterações (${dirtyCount})` : "💾 Salvar Alterações";

      modal.innerHTML = `
        <div style="background:#fff;width:100vw;height:${modalH}px;max-height:100vh;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 12px 40px rgba(0,0,0,0.45);">
          <!-- TOPO ESTILO EXCEL ONLINE / GOOGLE SHEETS (SEMPRE VISÍVEL NO TOPO DA TELA) -->
          <div style="background:linear-gradient(135deg,#107C41,#0b5c30);color:#fff;padding:8px 16px;display:flex;justify-content:space-between;align-items:center;flex-shrink:0;gap:10px;flex-wrap:wrap;">
            <div style="display:flex;align-items:center;gap:10px;min-width:0;">
              <span style="font-size:21px;">📊</span>
              <div style="min-width:0;">
                <h3 style="margin:0;font-size:14.5px;font-weight:700;display:flex;align-items:center;flex-wrap:wrap;gap:4px;">
                  <span>${escHtml(name)}</span> ${sourceBadge}
                  <span id="rx-save-status" style="display:none;background:#FEF9C3;color:#854D0E;padding:2px 8px;border-radius:4px;font-size:10.5px;font-weight:700;margin-left:4px;"></span>
                </h3>
                <div style="font-size:11px;opacity:0.92;margin-top:1px;">
                  Aba: <b>${escHtml(sheet.name)}</b> • ${sheet.rows} Linhas × ${sheet.cols} Colunas • ${wb.sheets.length} Aba(s) • Cores, Mesclagens, Bordas &amp; Fórmulas Preservadas
                </div>
              </div>
            </div>
            <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap;">
              <div style="display:inline-flex;align-items:center;background:rgba(255,255,255,0.16);border-radius:5px;padding:2px 4px;gap:2px;">
                <button type="button" id="btn-rx-zoom-out" style="background:none;border:none;color:#fff;font-weight:800;cursor:pointer;padding:3px 7px;font-size:12px;" title="Diminuir zoom">−</button>
                <span id="rx-zoom-val" style="font-size:11px;font-weight:700;min-width:42px;text-align:center;">${effectiveZoom}%</span>
                <button type="button" id="btn-rx-zoom-in" style="background:none;border:none;color:#fff;font-weight:800;cursor:pointer;padding:3px 7px;font-size:12px;" title="Aumentar zoom">+</button>
                <button type="button" id="btn-rx-zoom-fit" style="background:rgba(255,255,255,0.22);border:none;color:#fff;font-weight:700;cursor:pointer;padding:2px 7px;border-radius:3px;font-size:10.5px;margin-left:2px;" title="Ajustar planilha à largura total da tela">⤢ Ajustar</button>
              </div>
              <button type="button" id="btn-rx-save-top" class="btn-action" style="background:${saveBtnBg};color:#fff;font-weight:700;font-size:12px;padding:6px 13px;border-radius:5px;display:inline-flex;align-items:center;gap:5px;border:1px solid rgba(255,255,255,0.4);cursor:pointer;box-shadow:0 2px 6px rgba(0,0,0,0.2);" title="Salvar alterações (Ctrl+S)">
                ${saveBtnText}
              </button>
              <button type="button" id="btn-open-gsheets-smart" class="btn-action" style="background:linear-gradient(135deg,#059669,#047857);color:#fff;font-weight:700;font-size:12px;padding:6px 13px;border-radius:5px;display:inline-flex;align-items:center;gap:5px;border:1px solid rgba(255,255,255,0.45);cursor:pointer;box-shadow:0 2px 6px rgba(0,0,0,0.2);" title="Abrir esta planilha no Google Sheets na nuvem em tempo real">
                <span>📈</span> ${hasSavedUrl ? "Abrir no Google Sheets (Vinculado)" : "Abrir no Google Sheets"}
              </button>
              <a href="${directDocUrl}" download="${escHtml(cleanFileName)}" class="btn-action" style="background:#fff;color:#107C41;font-weight:700;font-size:12px;padding:6px 11px;border-radius:5px;text-decoration:none;display:inline-flex;align-items:center;gap:5px;">
                <span>📥</span> Baixar ${escHtml(fileExtLabel)}
              </a>
              <button type="button" data-close-sheet style="background:rgba(255,255,255,0.16);border:none;color:#fff;font-size:22px;cursor:pointer;line-height:1;margin-left:2px;width:30px;height:30px;border-radius:5px;display:inline-flex;align-items:center;justify-content:center;" title="Fechar">&times;</button>
            </div>
          </div>

          <!-- BARRA DE FÓRMULAS FX + CAIXA DE NOME + BUSCA -->
          <div style="background:#F8FAFC;border-bottom:1px solid #CBD5E1;padding:5px 14px;display:flex;align-items:center;gap:8px;flex-shrink:0;">
            <div id="rx-modal-namebox" style="min-width:56px;text-align:center;background:#fff;border:1px solid #CBD5E1;border-radius:4px;padding:3px 8px;font-family:monospace;font-size:12px;font-weight:700;color:#0F172A;">A1</div>
            <span style="font-weight:800;font-family:serif;font-style:italic;color:#107C41;font-size:14px;">fx</span>
            <input type="text" id="rx-modal-formula-bar" placeholder="Selecione uma célula para visualizar fórmula ou editar..." style="flex:1;padding:4px 9px;font-size:12px;border:1px solid #CBD5E1;border-radius:4px;font-family:Consolas,monospace;background:#fff;outline:none;">
            <div style="width:1px;height:20px;background:#CBD5E1;"></div>
            <div style="display:flex;align-items:center;gap:5px;min-width:220px;">
              <span style="font-size:12px;color:#64748B;">🔍</span>
              <input type="text" id="rx-modal-search" placeholder="Localizar na aba..." style="flex:1;padding:4px 8px;font-size:11.5px;border:1px solid #CBD5E1;border-radius:4px;outline:none;">
              <span id="rx-modal-search-count" style="font-size:10.5px;color:#64748B;min-width:34px;"></span>
            </div>
          </div>

          <!-- GRADE PRINCIPAL FIEL AO EXCEL (PREENCHE 100% DA LARGURA E ALTURA SEM VAZIO CINZA) -->
          <div id="rx-modal-viewport" style="flex:1;overflow:auto;background:#FFFFFF;padding:0;">
            <div class="rx-zoom-wrap" style="display:inline-block;min-width:100%;background:#fff;zoom:${effectiveZoom}%;">
              ${renderRichSheetHtml(wb, activeIdx, { showExcelHeaders: true, editable: true, editsMap, targetLogicalWidth, targetLogicalHeight })}
            </div>
          </div>

          <!-- BARRA DE ABAS COLORIDAS NO RODAPÉ (ESTILO EXCEL — SEMPRE VISÍVEL DENTRO DA TELA) -->
          <div style="background:#E2E8F0;border-top:1px solid #CBD5E1;padding:5px 14px;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-shrink:0;">
            <div id="rx-modal-tabs" style="display:flex;gap:3px;overflow-x:auto;align-items:flex-end;flex:1;padding-bottom:2px;">
              ${renderTabsBarHtml(wb.sheets, activeIdx, "rx-modal-tab")}
            </div>
            <div style="display:flex;gap:6px;align-items:center;flex-shrink:0;">
              <button type="button" id="btn-rx-reset-edits" class="btn-action btn-action-secondary" style="font-size:11px;padding:4px 9px;">🔄 Restaurar Original</button>
              <button type="button" id="btn-rx-export-csv" class="btn-action btn-action-secondary" style="font-size:11px;padding:4px 9px;">📥 Exportar CSV</button>
              <button type="button" id="btn-rx-save-edits" class="btn-action" style="background:${saveBtnBg};color:#fff;border:none;font-size:11px;padding:5px 12px;font-weight:700;border-radius:4px;cursor:pointer;">${saveBtnText}</button>
            </div>
          </div>
        </div>
      `;

      document.body.appendChild(modal);

      function updateSaveButtonsUI(savedNow) {
        const topBtn = modal.querySelector("#btn-rx-save-top");
        const botBtn = modal.querySelector("#btn-rx-save-edits");
        const statusEl = modal.querySelector("#rx-save-status");
        if (savedNow) {
          const nowStr = new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
          if (topBtn) {
            topBtn.style.background = "#16A34A";
            topBtn.innerHTML = `✅ Salvo (${nowStr})`;
          }
          if (botBtn) {
            botBtn.style.background = "#16A34A";
            botBtn.innerHTML = `✅ Salvo (${nowStr})`;
          }
          if (statusEl) {
            statusEl.style.display = "inline-block";
            statusEl.style.background = "#D1FAE5";
            statusEl.style.color = "#065F46";
            statusEl.textContent = `✓ Alterações salvas às ${nowStr}`;
          }
        } else {
          const cnt = Object.keys(editsMap).length;
          dirtyCount = cnt;
          const lbl = cnt > 0 ? `💾 Salvar Alterações (${cnt})` : "💾 Salvar Alterações";
          const bg = cnt > 0 ? "#D97706" : "#2563EB";
          if (topBtn) {
            topBtn.style.background = bg;
            topBtn.innerHTML = lbl;
          }
          if (botBtn) {
            botBtn.style.background = bg;
            botBtn.innerHTML = lbl;
          }
          if (statusEl && cnt > 0) {
            statusEl.style.display = "inline-block";
            statusEl.style.background = "#FEF3C7";
            statusEl.style.color = "#92400E";
            statusEl.textContent = `● ${cnt} célula(s) editada(s) — clique em Salvar`;
          }
        }
      }

      function persistEditsNow() {
        try {
          localStorage.setItem(storageKey, JSON.stringify(editsMap));
        } catch (e) {}
        updateSaveButtonsUI(true);
        if (typeof window.showToast === "function") {
          window.showToast("✅ Alterações salvas! Para salvar na nuvem colaborativa, clique em 'Abrir no Google Sheets'.", "success");
        }
      }

      // Atalho Ctrl+S dentro do editor
      const onKeyDown = (ev) => {
        if (!document.getElementById("modal-online-sheet-editor")) {
          window.removeEventListener("keydown", onKeyDown);
          return;
        }
        if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "s") {
          ev.preventDefault();
          persistEditsNow();
        } else if (ev.key === "Escape") {
          modal.remove();
          window.removeEventListener("keydown", onKeyDown);
        }
      };
      window.addEventListener("keydown", onKeyDown);

      // Fechar
      modal.querySelectorAll("[data-close-sheet]").forEach((b) =>
        b.addEventListener("click", () => {
          modal.remove();
          window.removeEventListener("keydown", onKeyDown);
        })
      );

      // Zoom (-, +, Auto-Fit)
      const viewport = modal.querySelector("#rx-modal-viewport");
      const zoomWrap = modal.querySelector(".rx-zoom-wrap");
      const zoomValEl = modal.querySelector("#rx-zoom-val");
      let curZoom = effectiveZoom;

      modal.querySelector("#btn-rx-zoom-out").addEventListener("click", () => {
        curZoom = Math.max(60, curZoom - 10);
        zoomPct = curZoom;
        zoomValEl.textContent = curZoom + "%";
        applyZoomToWrap(zoomWrap, curZoom);
      });
      modal.querySelector("#btn-rx-zoom-in").addEventListener("click", () => {
        curZoom = Math.min(220, curZoom + 10);
        zoomPct = curZoom;
        zoomValEl.textContent = curZoom + "%";
        applyZoomToWrap(zoomWrap, curZoom);
      });
      modal.querySelector("#btn-rx-zoom-fit").addEventListener("click", () => {
        zoomPct = 0;
        renderModal();
      });

      // Botão Google Sheets Inteligente
      modal.querySelector("#btn-open-gsheets-smart").addEventListener("click", () => {
        if (typeof window.handleOpenGoogleSheetsDirect === "function") {
          window.handleOpenGoogleSheetsDirect(encodedDoc, cleanFileName, directDocUrl);
        }
      });

      // Botões Salvar (Topo + Rodapé)
      modal.querySelector("#btn-rx-save-top").addEventListener("click", persistEditsNow);
      modal.querySelector("#btn-rx-save-edits").addEventListener("click", persistEditsNow);

      // Troca de Abas
      modal.querySelectorAll(".rx-modal-tab").forEach((tb) => {
        tb.addEventListener("click", () => {
          activeIdx = parseInt(tb.getAttribute("data-sheet-idx"), 10);
          renderModal();
        });
      });

      // Grid Interativo + Fórmula fx (reutiliza viewport declarado acima)
      wireInteractiveGrid(viewport, sheet.name, {
        nameBox: modal.querySelector("#rx-modal-namebox"),
        formulaBar: modal.querySelector("#rx-modal-formula-bar"),
        onCellEdit: (shName, addr, val) => {
          editsMap[`${shName}!${addr}`] = val;
          updateSaveButtonsUI(false);
        },
      });

      // Busca com destaque
      const searchInp = modal.querySelector("#rx-modal-search");
      const searchCnt = modal.querySelector("#rx-modal-search-count");
      searchInp.addEventListener("input", () => {
        const hits = applySearchHighlight(viewport, searchInp.value);
        searchCnt.textContent = searchInp.value.trim() ? `${hits} oc.` : "";
      });

      // Restaurar / CSV
      modal.querySelector("#btn-rx-reset-edits").addEventListener("click", () => {
        editsMap = {};
        dirtyCount = 0;
        localStorage.removeItem(storageKey);
        renderModal();
        if (typeof window.showToast === "function") {
          window.showToast("🔄 Planilha restaurada para o original!", "info");
        }
      });

      modal.querySelector("#btn-rx-export-csv").addEventListener("click", () => {
        const rows = [];
        viewport.querySelectorAll("tbody tr").forEach((tr) => {
          const cols = Array.from(tr.querySelectorAll("td.rx-cell")).map(
            (td) => '"' + td.innerText.replace(/\r?\n/g, " ").replace(/"/g, '""') + '"'
          );
          rows.push(cols.join(";"));
        });
        const blob = new Blob(["\uFEFF" + rows.join("\n")], { type: "text/csv;charset=utf-8;" });
        const u = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = u;
        a.download = `${name.replace(/\.(xlsx|xls|xlsm|xlsb|csv|ods)$/i, "")}_${sheet.name}.csv`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        setTimeout(() => URL.revokeObjectURL(u), 2000);
      });
    }

    renderModal();
  }

  // Recalcula auto-fit automaticamente ao redimensionar janela
  let _rxResizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(_rxResizeTimer);
    _rxResizeTimer = setTimeout(() => {
      if (escalaZoom === 0 && document.getElementById("escala-excel-exact-viewport")) {
        setEscalaExcelZoom("auto");
      }
      const fitBtn = document.getElementById("btn-rx-zoom-fit");
      if (fitBtn && document.getElementById("modal-online-sheet-editor")) {
        fitBtn.click();
      }
    }, 150);
  });

  // Expõe API global
  window.RichExcelRenderer = {
    renderEscalaExcelExact,
    setEscalaExcelZoom,
    switchEscalaViewMode,
    openRichExcelModal,
    loadRichSheetByName,
    applySearchHighlight,
  };
  window.renderEscalaExcelExact = renderEscalaExcelExact;
  window.setEscalaExcelZoom = setEscalaExcelZoom;
  window.switchEscalaViewMode = switchEscalaViewMode;
  // Substitui o antigo editor HTML cru pelo novo motor fiel ao Excel
  window.openOnlineSheetEditor = openRichExcelModal;
})();
