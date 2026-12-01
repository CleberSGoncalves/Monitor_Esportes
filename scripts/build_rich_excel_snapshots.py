# -*- coding: utf-8 -*-
"""
Extrator de Alta Fidelidade Visual de Planilhas Excel (.xlsx / .xls)
Preserva 100% do layout visual do Excel Online / SharePoint:
- Cores reais (RGB, Theme + Tint do theme1.xml, Indexed Colors)
- Células mescladas (rowspan / colspan)
- Texto rotacionado vertical (90 graus)
- Bordas (top/right/bottom/left), alinhamentos, wrap, fontes e negritos
- Larguras de coluna e alturas de linha
- Cores de abas (tabColor)
- Formatação real de datas (dddd -> segunda-feira, dd/mm/yyyy, %, R$, etc.)
- Fórmulas reais para barra fx
Gera arquivos leves sob demanda (.json + .js carregável sem CORS) em:
  docs/assets/rich_sheets/ e portal_web/assets/rich_sheets/
"""
import colorsys
import datetime
import hashlib
import json
import os
import re
import shutil
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import openpyxl
from openpyxl.styles.colors import COLOR_INDEX

BASE_DIR = Path(r"E:\desenvolvimento\Monitor_Esportes")
DOCS_SHEETS_DIR = BASE_DIR / "docs" / "sheets"
ESCALA_ROOT = BASE_DIR / "docs" / "Escala_de_trabalho_2026.xlsx"
OUT_DOCS = BASE_DIR / "docs" / "assets" / "rich_sheets"
OUT_PORTAL = BASE_DIR / "portal_web" / "assets" / "rich_sheets"

WEEKDAYS_PT = [
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
]
MONTHS_PT = [
    "",
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
]

DEFAULT_THEME = [
    "FFFFFF",  # 0: lt1
    "000000",  # 1: dk1
    "EEECE1",  # 2: lt2
    "1F497D",  # 3: dk2
    "4F81BD",  # 4: accent1
    "C0504D",  # 5: accent2
    "9BBB59",  # 6: accent3
    "8064A2",  # 7: accent4
    "4BACC6",  # 8: accent5
    "F79646",  # 9: accent6
    "0000FF",  # 10: hlink
    "800080",  # 11: folHlink
]


def slugify(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", name)
    ascii_s = "".join(c for c in nfkd if not unicodedata.combining(c))
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", ascii_s).strip("_").lower()
    h = hashlib.md5(name.encode("utf-8")).hexdigest()[:6]
    return f"{clean[:48]}_{h}"


def read_theme_colors(xlsx_path: Path):
    colors = list(DEFAULT_THEME)
    try:
        with zipfile.ZipFile(xlsx_path, "r") as z:
            theme_files = [n for n in z.namelist() if n.lower().startswith("xl/theme/theme") and n.endswith(".xml")]
            if not theme_files:
                return colors
            root = ET.fromstring(z.read(sorted(theme_files)[0]))
            ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
            clr = root.find(".//a:clrScheme", ns)
            if clr is None:
                return colors
            tag_to_idx = {
                "lt1": 0, "dk1": 1, "lt2": 2, "dk2": 3,
                "accent1": 4, "accent2": 5, "accent3": 6,
                "accent4": 7, "accent5": 8, "accent6": 9,
                "hlink": 10, "folHlink": 11,
            }
            for child in clr:
                tag = child.tag.split("}")[-1]
                if tag in tag_to_idx and len(child) > 0:
                    sub = child[0]
                    val = sub.attrib.get("lastClr") or sub.attrib.get("val")
                    if val and re.fullmatch(r"[0-9A-Fa-f]{6}", val):
                        colors[tag_to_idx[tag]] = val.upper()
    except Exception:
        pass
    return colors


def apply_tint(hex_rgb: str, tint: float) -> str:
    if not hex_rgb or len(hex_rgb) != 6 or not tint:
        return hex_rgb
    r = int(hex_rgb[0:2], 16) / 255.0
    g = int(hex_rgb[2:4], 16) / 255.0
    b = int(hex_rgb[4:6], 16) / 255.0
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if tint < 0:
        l = l * (1.0 + tint)
    else:
        l = l * (1.0 - tint) + tint
    l = max(0.0, min(1.0, l))
    nr, ng, nb = colorsys.hls_to_rgb(h, l, s)
    return f"{int(round(nr * 255)):02X}{int(round(ng * 255)):02X}{int(round(nb * 255)):02X}"


def resolve_color(color_obj, theme_colors, is_bg=False):
    if color_obj is None:
        return None
    ctype = getattr(color_obj, "type", None)
    if ctype == "rgb":
        rgb = getattr(color_obj, "rgb", None)
        if not rgb or not isinstance(rgb, str):
            return None
        if rgb == "00000000":
            return None
        hex6 = rgb[-6:].upper()
        if is_bg and rgb.startswith("00"):
            return None
        return "#" + hex6
    elif ctype == "theme":
        t_idx = getattr(color_obj, "theme", None)
        tint = float(getattr(color_obj, "tint", 0.0) or 0.0)
        if isinstance(t_idx, int) and 0 <= t_idx < len(theme_colors):
            base = theme_colors[t_idx]
            return "#" + apply_tint(base, tint)
    elif ctype == "indexed":
        idx = getattr(color_obj, "indexed", None)
        if isinstance(idx, int):
            if idx in (64, 65):  # system default fg/bg
                return None
            if 0 <= idx < len(COLOR_INDEX):
                val = COLOR_INDEX[idx]
                if val and len(val) >= 6:
                    return "#" + val[-6:].upper()
    return None


def format_cell_value(val, num_fmt: str) -> str:
    if val is None:
        return ""
    nf = str(num_fmt or "General").strip()
    nf_low = nf.lower()

    if isinstance(val, datetime.datetime):
        if "dddd" in nf_low:
            return WEEKDAYS_PT[val.weekday()]
        if "ddd" in nf_low:
            return WEEKDAYS_PT[val.weekday()][:3]
        if nf_low in ("mmmm", "[$-pt-br]mmmm", "mmmm;@"):
            return MONTHS_PT[val.month]
        if "hh" in nf_low or "h:mm" in nf_low:
            if "dd" in nf_low or "yy" in nf_low:
                return val.strftime("%d/%m/%Y %H:%M")
            return val.strftime("%H:%M")
        if val.hour == 0 and val.minute == 0 and val.second == 0:
            return val.strftime("%d/%m/%Y")
        return val.strftime("%d/%m/%Y %H:%M")

    if isinstance(val, datetime.date):
        if "dddd" in nf_low:
            return WEEKDAYS_PT[val.weekday()]
        if nf_low == "mmmm":
            return MONTHS_PT[val.month]
        return val.strftime("%d/%m/%Y")

    if isinstance(val, datetime.time):
        return val.strftime("%H:%M:%S") if val.second else val.strftime("%H:%M")

    if isinstance(val, datetime.timedelta):
        total_sec = int(val.total_seconds())
        sign = "-" if total_sec < 0 else ""
        total_sec = abs(total_sec)
        h, rem = divmod(total_sec, 3600)
        m, s = divmod(rem, 60)
        return f"{sign}{h:02d}:{m:02d}:{s:02d}"

    if isinstance(val, bool):
        return "VERDADEIRO" if val else "FALSO"

    if isinstance(val, (int, float)):
        if "%" in nf:
            dec = 1 if ".0%" in nf else (2 if ".00%" in nf else 0)
            return f"{val * 100:.{dec}f}%".replace(".", ",")
        if "r$" in nf_low or "$ " in nf_low:
            return f"R$ {val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        if isinstance(val, float) and val.is_integer():
            return str(int(val))
        if isinstance(val, float):
            if ".00" in nf:
                return f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            if ".0" in nf:
                return f"{val:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
            return str(round(val, 4))
        return str(val)

    return str(val)


def extract_xlsx_rich(xlsx_path: Path, max_rows: int = 350, max_cols: int = 65, load_formulas: bool = True):
    theme_colors = read_theme_colors(xlsx_path)
    fsize_mb = xlsx_path.stat().st_size / (1024 * 1024)
    # Arquivos gigantes (>6 MB, ex: Levantamento 2021/2022 com >100k linhas) usam read_only para não travar em RAM
    if fsize_mb > 6.0:
        wb_ro = openpyxl.load_workbook(xlsx_path, data_only=True, read_only=True)
        sheets_out = []
        for ws in wb_ro.worksheets[:15]:
            rows_out = []
            eff_c = 1
            for r_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=max_rows, max_col=max_cols, values_only=True), start=1):
                rc = []
                for c_idx, val in enumerate(row):
                    if val is not None and str(val).strip() != "":
                        rc.append([c_idx, format_cell_value(val, "General"), 0])
                        if c_idx + 1 > eff_c:
                            eff_c = c_idx + 1
                rows_out.append(rc)
            # Remove linhas vazias do final
            while rows_out and not rows_out[-1]:
                rows_out.pop()
            if not rows_out:
                continue
            sheets_out.append({
                "name": ws.title,
                "tabColor": None,
                "rows": len(rows_out),
                "cols": eff_c,
                "colWidths": [110] * eff_c,
                "rowHeights": [22] * len(rows_out),
                "merges": [],
                "cells": rows_out,
            })
        wb_ro.close()
        return {"file": xlsx_path.name, "styles": [], "sheets": sheets_out}

    wb_val = openpyxl.load_workbook(xlsx_path, data_only=True, read_only=False)
    wb_frm = None
    if load_formulas and fsize_mb <= 1.5:
        try:
            wb_frm = openpyxl.load_workbook(xlsx_path, data_only=False, read_only=False)
        except Exception:
            wb_frm = None

    sheets_out = []
    style_map = {}
    styles_list = []

    def intern_style(st_dict):
        if not st_dict:
            return 0
        key = json.dumps(st_dict, sort_keys=True, ensure_ascii=False)
        if key not in style_map:
            style_map[key] = len(styles_list) + 1  # 1-based; 0 = default empty
            styles_list.append(st_dict)
        return style_map[key]

    for ws in wb_val.worksheets:
        ws_frm = wb_frm[ws.title] if (wb_frm and ws.title in wb_frm.sheetnames) else None

        # Determina área realmente usada (ignorando colunas/linhas totalmente vazias no fim)
        raw_max_r = min(ws.max_row or 0, max_rows)
        raw_max_c = min(ws.max_column or 0, max_cols)
        if raw_max_r == 0 or raw_max_c == 0:
            continue

        # Descobre última linha e coluna com conteúdo ou fundo/merge
        eff_r = 1
        eff_c = 1
        for r in range(1, raw_max_r + 1):
            for c in range(1, raw_max_c + 1):
                cell = ws.cell(r, c)
                has_val = cell.value is not None and str(cell.value).strip() != ""
                has_fill = bool(cell.fill and cell.fill.fill_type == "solid" and resolve_color(cell.fill.fgColor, theme_colors, is_bg=True))
                if has_val or has_fill:
                    if r > eff_r:
                        eff_r = r
                    if c > eff_c:
                        eff_c = c

        # Inclui merges dentro da área
        merges_out = []
        skip_cells = set()
        merge_span = {}
        for mr in ws.merged_cells.ranges:
            r1, c1, r2, c2 = mr.min_row, mr.min_col, mr.max_row, mr.max_col
            if r1 > eff_r and r2 > eff_r:
                continue
            if c1 > eff_c and c2 > eff_c:
                continue
            r2 = min(r2, max_rows)
            c2 = min(c2, max_cols)
            if r2 > eff_r:
                eff_r = r2
            if c2 > eff_c:
                eff_c = c2
            rs = r2 - r1 + 1
            cs = c2 - c1 + 1
            if rs > 1 or cs > 1:
                merge_span[(r1, c1)] = (rs, cs)
                merges_out.append([r1 - 1, c1 - 1, rs, cs])
                for rr in range(r1, r2 + 1):
                    for cc in range(c1, c2 + 1):
                        if (rr, cc) != (r1, c1):
                            skip_cells.add((rr, cc))

        # Larguras de coluna respeitando ranges agrupados (min..max) do Excel
        col_width_map = {}
        for dim in ws.column_dimensions.values():
            if dim and dim.width and dim.width > 0:
                c_min = getattr(dim, "min", None)
                c_max = getattr(dim, "max", None)
                if isinstance(c_min, int) and isinstance(c_max, int):
                    for ci in range(max(1, c_min), min(eff_c, c_max) + 1):
                        col_width_map[ci] = dim.width
                elif getattr(dim, "index", None):
                    try:
                        ci = openpyxl.utils.column_index_from_string(str(dim.index))
                        col_width_map[ci] = dim.width
                    except Exception:
                        pass

        col_widths = []
        for c in range(1, eff_c + 1):
            w = col_width_map.get(c, 9.5)
            px = max(24, min(420, int(round(w * 7.4 + 6))))
            col_widths.append(px)

        # Alturas de linha (pt -> px: pt * 1.333)
        row_heights = []
        for r in range(1, eff_r + 1):
            rdim = ws.row_dimensions.get(r)
            ht = rdim.height if (rdim and rdim.height and rdim.height > 0) else 16.5
            px = max(19, min(180, int(round(ht * 1.333))))
            row_heights.append(px)

        # Cor da aba (tabColor)
        tab_color = resolve_color(ws.sheet_properties.tabColor, theme_colors, is_bg=False)

        # Células esparsas por linha: [colIdx0, value, styleIdx, formula(opt)]
        rows_out = []
        for r in range(1, eff_r + 1):
            row_cells = []
            for c in range(1, eff_c + 1):
                if (r, c) in skip_cells:
                    continue
                cell = ws.cell(r, c)
                val_str = format_cell_value(cell.value, cell.number_format)
                frm_str = ""
                if ws_frm is not None:
                    fv = ws_frm.cell(r, c).value
                    if isinstance(fv, str) and fv.startswith("="):
                        frm_str = fv

                st = {}
                # Fill
                if cell.fill and cell.fill.fill_type == "solid":
                    bg = resolve_color(cell.fill.fgColor, theme_colors, is_bg=True)
                    if bg and bg != "#FFFFFF":
                        st["bg"] = bg
                    elif bg == "#FFFFFF":
                        st["bg"] = "#FFFFFF"

                # Font
                if cell.font:
                    fg = resolve_color(cell.font.color, theme_colors, is_bg=False)
                    if fg and fg != "#000000":
                        st["fg"] = fg
                    if cell.font.bold:
                        st["b"] = 1
                    if cell.font.italic:
                        st["i"] = 1
                    if cell.font.size and abs(float(cell.font.size) - 10.0) >= 1.5:
                        st["sz"] = int(round(float(cell.font.size)))

                # Alignment
                if cell.alignment:
                    if cell.alignment.horizontal in ("center", "right", "left", "justify"):
                        st["ha"] = cell.alignment.horizontal[0]  # c, r, l, j
                    if cell.alignment.vertical in ("center", "top", "bottom"):
                        st["va"] = cell.alignment.vertical[0]
                    if cell.alignment.wrap_text:
                        st["w"] = 1
                    rot = cell.alignment.text_rotation
                    if isinstance(rot, (int, float)) and rot not in (0, 255):
                        if rot >= 45:
                            st["rot"] = int(rot)

                # Borders
                if cell.border:
                    b_flags = ""
                    if cell.border.top and cell.border.top.style:
                        b_flags += "T" if cell.border.top.style in ("medium", "thick", "double") else "t"
                    if cell.border.right and cell.border.right.style:
                        b_flags += "R" if cell.border.right.style in ("medium", "thick", "double") else "r"
                    if cell.border.bottom and cell.border.bottom.style:
                        b_flags += "B" if cell.border.bottom.style in ("medium", "thick", "double") else "b"
                    if cell.border.left and cell.border.left.style:
                        b_flags += "L" if cell.border.left.style in ("medium", "thick", "double") else "l"
                    if b_flags:
                        st["bd"] = b_flags

                st_idx = intern_style(st)
                has_merge = (r, c) in merge_span
                if val_str != "" or st_idx != 0 or frm_str != "" or has_merge:
                    entry = [c - 1, val_str, st_idx]
                    if frm_str:
                        entry.append(frm_str)
                    row_cells.append(entry)
            rows_out.append(row_cells)

        sheets_out.append({
            "name": ws.title,
            "tabColor": tab_color,
            "rows": eff_r,
            "cols": eff_c,
            "colWidths": col_widths,
            "rowHeights": row_heights,
            "merges": merges_out,
            "cells": rows_out,
        })

    wb_val.close()
    if wb_frm:
        wb_frm.close()

    return {
        "file": xlsx_path.name,
        "styles": styles_list,
        "sheets": sheets_out,
    }


def extract_xls_rich(xls_path: Path, max_rows: int = 350, max_cols: int = 60):
    """Extrai planilhas .xls (BIFF8) preservando cores, fontes, alinhamentos, bordas e merges via xlrd."""
    import xlrd

    try:
        wb = xlrd.open_workbook(str(xls_path), formatting_info=True)
        has_fmt = True
    except Exception:
        wb = xlrd.open_workbook(str(xls_path))
        has_fmt = False

    colour_map = getattr(wb, "colour_map", {}) if has_fmt else {}
    xf_list = getattr(wb, "xf_list", []) if has_fmt else []
    font_list = getattr(wb, "font_list", []) if has_fmt else []

    def rgb_from_idx(idx):
        if idx is None or idx in (64, 65, 32767):
            return None
        rgb = colour_map.get(idx)
        if rgb and isinstance(rgb, tuple) and len(rgb) == 3:
            return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"
        return None

    styles_list = []
    style_map = {}

    def intern_style(st_dict):
        if not st_dict:
            return 0
        key = json.dumps(st_dict, sort_keys=True, ensure_ascii=False)
        if key not in style_map:
            style_map[key] = len(styles_list) + 1
            styles_list.append(st_dict)
        return style_map[key]

    sheets_out = []
    for sh in wb.sheets()[:20]:
        eff_r = min(sh.nrows, max_rows)
        eff_c = min(sh.ncols, max_cols)
        if eff_r == 0 or eff_c == 0:
            continue

        merges_out = []
        skip_cells = set()
        merge_span = {}
        for (rlo, rhi, clo, chi) in getattr(sh, "merged_cells", []):
            if rlo >= eff_r or clo >= eff_c:
                continue
            r2 = min(rhi, eff_r)
            c2 = min(chi, eff_c)
            rs = r2 - rlo
            cs = c2 - clo
            if rs > 1 or cs > 1:
                merge_span[(rlo, clo)] = (rs, cs)
                merges_out.append([rlo, clo, rs, cs])
                for rr in range(rlo, r2):
                    for cc in range(clo, c2):
                        if (rr, cc) != (rlo, clo):
                            skip_cells.add((rr, cc))

        col_widths = []
        for c in range(eff_c):
            ci = sh.colinfo_map.get(c) if has_fmt else None
            w = (ci.width / 256.0) if (ci and getattr(ci, "width", 0)) else 12.0
            col_widths.append(max(26, min(380, int(round(w * 7.4 + 6)))))

        row_heights = []
        for r in range(eff_r):
            ri = sh.rowinfo_map.get(r) if has_fmt else None
            h_pt = (ri.height / 20.0) if (ri and getattr(ri, "height", 0)) else 17.0
            row_heights.append(max(20, min(140, int(round(h_pt * 1.333)))))

        rows_out = []
        for r in range(eff_r):
            rc = []
            for c in range(eff_c):
                if (r, c) in skip_cells:
                    continue
                cell = sh.cell(r, c)
                val = cell.value
                if cell.ctype == xlrd.XL_CELL_DATE:
                    try:
                        dt = xlrd.xldate_as_datetime(val, wb.datemode)
                        val_str = dt.strftime("%d/%m/%Y")
                    except Exception:
                        val_str = str(val)
                elif cell.ctype == xlrd.XL_CELL_NUMBER:
                    val_str = str(int(val)) if float(val).is_integer() else str(round(float(val), 4))
                elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
                    val_str = "VERDADEIRO" if val else "FALSO"
                elif cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                    val_str = ""
                else:
                    val_str = str(val)

                st = {}
                if has_fmt and cell.xf_index is not None and cell.xf_index < len(xf_list):
                    xf = xf_list[cell.xf_index]
                    if xf.background and xf.background.fill_pattern > 0:
                        bg = rgb_from_idx(xf.background.pattern_colour_index)
                        if bg:
                            st["bg"] = bg
                    if xf.font_index < len(font_list):
                        fn = font_list[xf.font_index]
                        fg = rgb_from_idx(fn.colour_index)
                        if fg and fg != "#000000":
                            st["fg"] = fg
                        if fn.bold:
                            st["b"] = 1
                        if fn.italic:
                            st["i"] = 1
                    if xf.alignment:
                        hmap = {1: "l", 2: "c", 3: "r"}
                        if xf.alignment.hor_align in hmap:
                            st["ha"] = hmap[xf.alignment.hor_align]
                        if xf.alignment.text_wrapped:
                            st["w"] = 1
                        if xf.alignment.rotation and xf.alignment.rotation >= 45 and xf.alignment.rotation <= 90:
                            st["rot"] = int(xf.alignment.rotation)
                    if xf.border:
                        b_flags = ""
                        if xf.border.top_line_style:
                            b_flags += "T" if xf.border.top_line_style >= 2 else "t"
                        if xf.border.right_line_style:
                            b_flags += "R" if xf.border.right_line_style >= 2 else "r"
                        if xf.border.bottom_line_style:
                            b_flags += "B" if xf.border.bottom_line_style >= 2 else "b"
                        if xf.border.left_line_style:
                            b_flags += "L" if xf.border.left_line_style >= 2 else "l"
                        if b_flags:
                            st["bd"] = b_flags

                st_idx = intern_style(st)
                if val_str != "" or st_idx != 0 or (r, c) in merge_span:
                    rc.append([c, val_str, st_idx])
            rows_out.append(rc)

        sheets_out.append({
            "name": sh.name,
            "tabColor": None,
            "rows": eff_r,
            "cols": eff_c,
            "colWidths": col_widths,
            "rowHeights": row_heights,
            "merges": merges_out,
            "cells": rows_out,
        })

    return {"file": xls_path.name, "styles": styles_list, "sheets": sheets_out}


def extract_csv_rich(csv_path: Path, max_rows: int = 350, max_cols: int = 50):
    import csv as csv_mod

    raw_text = ""
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            raw_text = csv_path.read_text(encoding=enc)
            break
        except Exception:
            continue
    lines = [l for l in raw_text.splitlines() if l.strip()]
    if not lines:
        return {"file": csv_path.name, "styles": [], "sheets": []}
    delim = ";" if lines[0].count(";") >= lines[0].count(",") else ","
    reader = csv_mod.reader(lines[:max_rows], delimiter=delim)
    parsed = [row[:max_cols] for row in reader]
    eff_c = max((len(r) for r in parsed), default=1)
    styles = [{"bg": "#107C41", "fg": "#FFFFFF", "b": 1, "bd": "trbl"}]
    rows_out = []
    for r_idx, row in enumerate(parsed):
        st_i = 1 if r_idx == 0 else 0
        rows_out.append([[c_idx, v.strip(), st_i] for c_idx, v in enumerate(row) if v.strip() or r_idx == 0])
    return {
        "file": csv_path.name,
        "styles": styles,
        "sheets": [{
            "name": "Dados CSV",
            "tabColor": "#107C41",
            "rows": len(rows_out),
            "cols": eff_c,
            "colWidths": [135] * eff_c,
            "rowHeights": [26] + [22] * (len(rows_out) - 1),
            "merges": [],
            "cells": rows_out,
        }],
    }


def extract_ods_rich(ods_path: Path, max_rows=360, max_cols=65) -> dict:
    """Extrator nativo para planilhas OpenDocument (.ods) via zipfile + XML sem dependência externa."""
    styles = [{"bg": "#107C41", "fg": "#FFFFFF", "b": 1, "bd": "trbl"}]
    sheets_out = []
    ns = {
        "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
        "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
        "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    }
    with zipfile.ZipFile(ods_path, "r") as zf:
        root = ET.fromstring(zf.read("content.xml"))
    for tbl in root.findall(".//table:table", ns):
        tname = tbl.attrib.get(f"{{{ns['table']}}}name", "Planilha")
        rows_out = []
        eff_c = 1
        for r_el in tbl.findall("table:table-row", ns):
            if len(rows_out) >= max_rows:
                break
            r_rep = int(r_el.attrib.get(f"{{{ns['table']}}}number-rows-repeated", "1") or "1")
            r_rep = min(r_rep, 20)
            row_cells = []
            c_idx = 0
            for c_el in r_el.findall("table:table-cell", ns):
                if c_idx >= max_cols:
                    break
                c_rep = int(c_el.attrib.get(f"{{{ns['table']}}}number-columns-repeated", "1") or "1")
                texts = ["".join(p.itertext()).strip() for p in c_el.findall("text:p", ns)]
                val = "\n".join(t for t in texts if t)
                if val:
                    for k in range(min(c_rep, max_cols - c_idx)):
                        st_i = 1 if len(rows_out) == 0 else 0
                        row_cells.append([c_idx + k, val, st_i])
                        eff_c = max(eff_c, c_idx + k + 1)
                c_idx += c_rep
            if row_cells or rows_out:
                for _ in range(r_rep if row_cells else 1):
                    if len(rows_out) < max_rows:
                        rows_out.append(list(row_cells))
        while rows_out and not rows_out[-1]:
            rows_out.pop()
        if rows_out:
            sheets_out.append({
                "name": tname,
                "tabColor": "#107C41",
                "rows": len(rows_out),
                "cols": eff_c,
                "colWidths": [135] * eff_c,
                "rowHeights": [26] + [22] * max(0, len(rows_out) - 1),
                "merges": [],
                "cells": rows_out,
            })
    return {"file": ods_path.name, "styles": styles, "sheets": sheets_out}


def main():
    OUT_DOCS.mkdir(parents=True, exist_ok=True)
    OUT_PORTAL.mkdir(parents=True, exist_ok=True)

    candidates = {}
    if ESCALA_ROOT.exists():
        candidates[ESCALA_ROOT.name] = ESCALA_ROOT
        # Alias com espaços (como aparece no catálogo do SharePoint)
        candidates["Escala de trabalho 2026.xlsx"] = ESCALA_ROOT

    if DOCS_SHEETS_DIR.exists():
        for ext_pat in ("*.xlsx", "*.xlsm", "*.xls", "*.csv", "*.ods"):
            for p in sorted(DOCS_SHEETS_DIR.glob(ext_pat)):
                if p.name not in candidates:
                    candidates[p.name] = p

    print(f"Total de planilhas (.xlsx/.xlsm/.xls/.csv/.ods) para extração rica: {len(candidates)}")
    manifest = {}
    processed_paths = {}
    ok_count = 0
    err_count = 0

    for display_name, fpath in candidates.items():
        fpath_key = str(fpath.resolve()).lower()
        if fpath_key in processed_paths:
            manifest[display_name] = processed_paths[fpath_key]
            continue

        slug = slugify(display_name)
        existing_json = OUT_DOCS / f"{slug}.json"
        # Só reutiliza cache se o JSON for mais recente que o arquivo fonte em disco!
        if existing_json.exists() and existing_json.stat().st_size > 200 and existing_json.stat().st_mtime >= fpath.stat().st_mtime:
            try:
                prev = json.loads(existing_json.read_text(encoding="utf-8"))
                if prev.get("sheets"):
                    meta = {
                        "slug": slug,
                        "sheets": len(prev["sheets"]),
                        "first_sheet": prev["sheets"][0]["name"],
                        "size_kb": round(existing_json.stat().st_size / 1024, 1),
                    }
                    manifest[display_name] = meta
                    processed_paths[fpath_key] = meta
                    ok_count += 1
                    continue
            except Exception:
                pass
        try:
            ext_low = fpath.suffix.lower()
            fsize_mb = fpath.stat().st_size / (1024 * 1024)
            m_rows = 200 if fsize_mb > 4.0 else 360
            m_cols = 55 if fsize_mb > 4.0 else 65
            if ext_low == ".xls":
                rich_data = extract_xls_rich(fpath, max_rows=m_rows, max_cols=m_cols)
            elif ext_low == ".csv":
                rich_data = extract_csv_rich(fpath, max_rows=m_rows, max_cols=m_cols)
            elif ext_low == ".ods":
                rich_data = extract_ods_rich(fpath, max_rows=m_rows, max_cols=m_cols)
            else:
                rich_data = extract_xlsx_rich(fpath, max_rows=m_rows, max_cols=m_cols, load_formulas=(fsize_mb <= 1.5))
            if not rich_data["sheets"]:
                continue

            json_str = json.dumps(rich_data, ensure_ascii=False, separators=(",", ":"))
            js_str = f"window.__RICH_SHEET_CACHE = window.__RICH_SHEET_CACHE || {{}}; window.__RICH_SHEET_CACHE[{json.dumps(slug)}] = {json_str};\n"

            (OUT_DOCS / f"{slug}.json").write_text(json_str, encoding="utf-8")
            (OUT_DOCS / f"{slug}.js").write_text(js_str, encoding="utf-8")
            (OUT_PORTAL / f"{slug}.json").write_text(json_str, encoding="utf-8")
            (OUT_PORTAL / f"{slug}.js").write_text(js_str, encoding="utf-8")

            meta = {
                "slug": slug,
                "sheets": len(rich_data["sheets"]),
                "first_sheet": rich_data["sheets"][0]["name"],
                "size_kb": round(len(json_str.encode("utf-8")) / 1024, 1),
            }
            manifest[display_name] = meta
            processed_paths[fpath_key] = meta
            ok_count += 1
            if ok_count <= 5 or "escala" in display_name.lower() or ok_count % 25 == 0:
                print(f"  [OK {ok_count}] {display_name} -> {slug} ({meta['sheets']} abas, {meta['size_kb']} KB)")
        except Exception as e:
            err_count += 1
            print(f"  [WARN] Falha em {display_name}: {e}")

    # Salva manifesto (.json + .js carregável sem CORS)
    man_json = json.dumps(manifest, ensure_ascii=False, indent=2)
    man_js = f"window.__RICH_SHEETS_MANIFEST = {json.dumps(manifest, ensure_ascii=False, separators=(',', ':'))};\n"
    for out_dir in (OUT_DOCS, OUT_PORTAL):
        (out_dir / "manifest.json").write_text(man_json, encoding="utf-8")
        (out_dir / "manifest.js").write_text(man_js, encoding="utf-8")

    # Cria alias dedicado escala_2026_rich.js para abertura instantânea da aba Escala de Trabalho
    escala_meta = manifest.get("Escala_de_trabalho_2026.xlsx")
    if escala_meta:
        escala_json = (OUT_DOCS / f"{escala_meta['slug']}.json").read_text(encoding="utf-8")
        escala_js = f"window.__ESCALA_2026_RICH = {escala_json};\n"
        for out_dir in (OUT_DOCS, OUT_PORTAL):
            (out_dir / "escala_2026_rich.js").write_text(escala_js, encoding="utf-8")
        print(f"[OK] escala_2026_rich.js gerado ({round(len(escala_js)/1024, 1)} KB)!")

    print(f"\nConcluído! {ok_count} planilhas extraídas com alta fidelidade ({err_count} avisos).")


if __name__ == "__main__":
    main()
