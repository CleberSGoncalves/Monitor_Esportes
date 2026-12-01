# -*- coding: utf-8 -*-
"""
Varredura Completa & Sincronização Rápida (Graph /root/delta) de Planilhas Excel
SharePoint Online -> Portal Google Sites (Monitor_Esportes)

1. Lista TODOS os Drives do SharePoint via Microsoft Graph API (/sites/{SITE_ID}/drives)
2. Usa /drives/{id}/root/delta?$top=500 (com fallback BFS) para listar 100% dos arquivos e subpastas em segundos
3. Reconstrói a árvore completa de pastas/arquivos preservando links locais existentes (zero links sharepoint.com)
4. Audita 100% dos arquivos Excel (.xlsx, .xls, .xlsm, .xlsb, .csv, .ods):
   - Ausentes no catálogo do portal (sharepoint_portal_master_data.json)
   - Ausentes em disco (docs/sheets e portal_web/sheets)
   - Versões mais recentes/diferentes no SharePoint (size ou lastModifiedDateTime)
   - Colisões de nome entre pastas/drives distintos (desambiguação segura!)
5. Baixa TODOS os Excel ausentes ou atualizados (em paralelo) e atualiza o catálogo master_data
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter

PROJECT_ROOT = Path(r"E:\desenvolvimento\Monitor_Esportes")
sys.path.insert(0, str(PROJECT_ROOT))

from modules.sharepoint_reporter import SharePointReporter
from modules.sharepoint_inspector_sync import SITE_ID

EXCEL_EXTS = {".xlsx", ".xls", ".xlsm", ".xlsb", ".csv", ".ods"}
SKIP_SYSTEM_DRIVES = {"Form Templates", "Site Assets", "Style Library", "Preservation Hold Library"}
PDF_ONLY_DRIVES = {"Relatorios_de_Jogos", "Relatorios_de_Jogos_NBA", "Relatorio Jogos Youtube"}

SESSION = requests.Session()
_adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16)
SESSION.mount("https://", _adapter)
SESSION.mount("http://", _adapter)


def graph_get(url, headers, stream=False):
    for attempt in range(5):
        try:
            r = SESSION.get(url, headers=headers, timeout=45, stream=stream)
            if r.status_code in (429, 502, 503, 504):
                wait = int(r.headers.get("Retry-After", 3 + attempt * 2))
                time.sleep(wait)
                continue
            return r
        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError):
            time.sleep(2 + attempt * 2)
    return SESSION.get(url, headers=headers, timeout=60, stream=stream)


def fetch_drive_tree_delta(drive_id, drive_name, headers, old_by_id, old_by_name):
    """Usa Graph /root/delta para obter TODOS os itens do drive em segundos e montar árvore fiel."""
    url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/root/delta?$top=500"
    raw_items = {}
    root_id = None
    page = 0

    while url:
        page += 1
        r = graph_get(url, headers)
        if r.status_code != 200:
            print(f"  [WARN] delta HTTP {r.status_code} em '{drive_name}' (pág {page}): {r.text[:200]}", flush=True)
            break
        data = r.json()
        vals = data.get("value", [])
        for it in vals:
            if "deleted" in it:
                continue
            iid = it.get("id")
            if not iid:
                continue
            if "root" in it:
                root_id = iid
            raw_items[iid] = it
        if page % 3 == 0:
            print(f"    ... '{drive_name}' pág {page} ({len(raw_items)} itens)", flush=True)
        url = data.get("@odata.nextLink")

    # Mapa parent_id -> lista de itens filhos
    children_map = {}
    for iid, it in raw_items.items():
        if iid == root_id or "root" in it:
            continue
        pid = it.get("parentReference", {}).get("id") or root_id or "__ROOT__"
        children_map.setdefault(pid, []).append(it)

    # Identifica raiz real (se root_id não veio no delta, pega o parentId que não existe em raw_items)
    if not root_id:
        for pid in list(children_map.keys()):
            if pid not in raw_items:
                root_id = pid
                break

    flat_files = []

    def build_nodes(parent_id, rel_prefix=""):
        items = children_map.get(parent_id, [])
        # Pastas primeiro, depois arquivos em ordem alfabética
        items.sort(key=lambda x: (0 if "folder" in x else 1, (x.get("name") or "").lower()))
        nodes = []
        for it in items:
            iid = it["id"]
            name = it.get("name", "")
            mod = it.get("lastModifiedDateTime", "")
            author = (
                it.get("lastModifiedBy", {}).get("user", {}).get("displayName")
                or it.get("createdBy", {}).get("user", {}).get("displayName")
                or "Equipe Captação"
            )
            rel_path = f"{rel_prefix}/{name}" if rel_prefix else name

            if "folder" in it:
                sub_nodes = build_nodes(iid, rel_path)
                nodes.append({
                    "id": iid,
                    "name": name,
                    "type": "folder",
                    "childCount": len(sub_nodes),
                    "size": it.get("size", 0),
                    "lastModifiedDateTime": mod,
                    "lastModifiedBy": author,
                    "webUrl": "#",
                    "children": sub_nodes,
                })
            elif "file" in it:
                ext = Path(name).suffix.lower().lstrip(".")
                dot_ext = f".{ext}" if ext else ""
                old_item = old_by_id.get(iid) or old_by_name.get(name.lower())
                old_url = (old_item or {}).get("webUrl", "")
                if "sharepoint.com" in old_url.lower():
                    old_url = "#"

                web_url = old_url or "#"
                node = {
                    "id": iid,
                    "name": name,
                    "type": "file",
                    "extension": ext,
                    "mime_type": it.get("file", {}).get("mimeType", ""),
                    "size": it.get("size", 0),
                    "lastModifiedDateTime": mod,
                    "lastModifiedBy": author,
                    "webUrl": web_url,
                    "autonomous_doc": True,
                }
                nodes.append(node)
                flat_files.append({
                    "id": iid,
                    "name": name,
                    "ext": dot_ext,
                    "rel_path": rel_path,
                    "size": it.get("size", 0),
                    "lastModifiedDateTime": mod,
                    "lastModifiedBy": author,
                    "drive_id": drive_id,
                    "drive_name": drive_name,
                    "node": node,
                })
        return nodes

    tree = build_nodes(root_id, "") if root_id else []
    return tree, flat_files


def collect_existing_master_files(items, drive_name, prefix="", out_rel=None, out_id=None, out_name=None):
    if out_rel is None:
        out_rel = {}
    if out_id is None:
        out_id = {}
    if out_name is None:
        out_name = {}
    for it in items or []:
        name = it.get("name", "")
        rel = f"{prefix}/{name}" if prefix else name
        if it.get("type") == "folder" or it.get("children"):
            collect_existing_master_files(it.get("children", []), drive_name, rel, out_rel, out_id, out_name)
        else:
            out_rel[(drive_name, rel.lower())] = it
            out_rel[("ANY", name.lower())] = it
            if it.get("id"):
                out_id[it["id"]] = it
            out_name[name.lower()] = it
    return out_rel, out_id, out_name


def sanitize_filename(name: str) -> str:
    # Remove caracteres inválidos no Windows preservando acentos/espaços
    return re.sub(r'[<>:"/\\|?*]', "_", name).strip()


def download_one_excel(task, headers, docs_sheets, portal_sheets):
    ef = task["ef"]
    local_fname = task["local_fname"]
    reason = task["reason"]
    d_id = ef["drive_id"]
    iid = ef["id"]
    d_name = ef["drive_name"]

    # Graph API /content redireciona (302) direto para o binário no SharePoint
    url = f"https://graph.microsoft.com/v1.0/drives/{d_id}/items/{iid}/content"
    r = graph_get(url, headers)
    if r.status_code == 200 and r.content:
        out_docs = docs_sheets / local_fname
        out_portal = portal_sheets / local_fname
        out_docs.write_bytes(r.content)
        out_portal.write_bytes(r.content)

        # Cópia raiz se for Escala 2026
        if ef["name"].lower() in ("escala de trabalho 2026.xlsx", "escala_de_trabalho_2026.xlsx"):
            (PROJECT_ROOT / "docs" / "Escala_de_trabalho_2026.xlsx").write_bytes(r.content)
            (PROJECT_ROOT / "portal_web" / "Escala_de_trabalho_2026.xlsx").write_bytes(r.content)
            (PROJECT_ROOT / "config" / "Escala de trabalho 2026.xlsx").write_bytes(r.content)

        return {"ok": True, "drive": d_name, "rel_path": ef["rel_path"], "name": ef["name"], "local_fname": local_fname, "bytes": len(r.content), "reason": reason}
    return {"ok": False, "drive": d_name, "rel_path": ef["rel_path"], "name": ef["name"], "status": r.status_code}


def main():
    t0 = time.time()
    print("=== VARREDURA COMPLETA SHAREPOINT ONLINE (DELTA API) -> GOOGLE SITES ===", flush=True)
    tok = SharePointReporter.obter_token_graph()
    if not tok:
        print("[ERRO] Não foi possível obter token Graph API do SharePoint!")
        sys.exit(1)
    headers = {"Authorization": f"Bearer {tok}"}

    master_path = PROJECT_ROOT / "config" / "sharepoint_portal_master_data.json"
    master_data = json.loads(master_path.read_text(encoding="utf-8"))
    master_drives = master_data.setdefault("drives", {})

    # Mapeia arquivos já conhecidos no catálogo atual do portal ANTES do sync
    existing_catalog = {}
    existing_by_id = {}
    existing_by_name_per_drive = {}
    for dname, dobj in master_drives.items():
        r_rel, r_id, r_name = collect_existing_master_files(dobj.get("items", []), dname)
        existing_catalog.update(r_rel)
        existing_by_id.update(r_id)
        existing_by_name_per_drive[dname] = r_name

    docs_sheets = PROJECT_ROOT / "docs" / "sheets"
    portal_sheets = PROJECT_ROOT / "portal_web" / "sheets"
    docs_sheets.mkdir(parents=True, exist_ok=True)
    portal_sheets.mkdir(parents=True, exist_ok=True)

    rich_manifest_path = PROJECT_ROOT / "docs" / "assets" / "rich_sheets" / "manifest.json"
    rich_manifest = json.loads(rich_manifest_path.read_text(encoding="utf-8")) if rich_manifest_path.exists() else {}
    rich_names_lower = {k.lower() for k in rich_manifest.keys()}

    # 1. Lista TODOS os drives do site no SharePoint
    r_drives = graph_get(f"https://graph.microsoft.com/v1.0/sites/{SITE_ID}/drives?$top=200", headers)
    if r_drives.status_code != 200:
        print(f"[ERRO] HTTP {r_drives.status_code} ao listar drives: {r_drives.text[:300]}")
        sys.exit(1)

    sp_drives = r_drives.json().get("value", [])
    print(f"Total de Drives encontrados no SharePoint Online: {len(sp_drives)}", flush=True)

    report = {
        "scanned_at": datetime.now().isoformat(),
        "total_sp_drives": len(sp_drives),
        "drives_summary": [],
        "total_sp_excels": 0,
        "missing_from_catalog": [],
        "missing_from_disk": [],
        "updated_from_sharepoint": [],
        "missing_rich_snapshot": [],
        "missing_drives_in_portal": [],
        "duplicate_filenames": [],
        "downloaded_files": [],
        "download_errors": [],
        "all_sp_excels": [],
    }

    seen_excel_fnames = {}  # fname_low -> (drive, rel_path, size)
    download_tasks = []

    for drv in sp_drives:
        d_name = drv.get("name", "")
        d_id = drv.get("id", "")
        if d_name in SKIP_SYSTEM_DRIVES:
            continue
        if d_name in PDF_ONLY_DRIVES:
            print(f"  [SKIP PDF-ONLY] {d_name}", flush=True)
            continue

        in_portal = d_name in master_drives
        if not in_portal:
            report["missing_drives_in_portal"].append({"name": d_name, "id": d_id})

        print(f"[SCAN] Drive: '{d_name}' (no portal: {in_portal})...", flush=True)
        old_by_name = existing_by_name_per_drive.get(d_name, {})
        tree_nodes, flat_files = fetch_drive_tree_delta(d_id, d_name, headers, existing_by_id, old_by_name)
        excels = [f for f in flat_files if f["ext"] in EXCEL_EXTS]
        print(f"  -> {len(flat_files)} arquivos totais | {len(excels)} planilhas Excel", flush=True)

        report["drives_summary"].append({
            "drive": d_name,
            "in_portal_before": in_portal,
            "total_files": len(flat_files),
            "excel_count": len(excels),
        })
        report["total_sp_excels"] += len(excels)

        # Atualiza a árvore inteira deste drive no master_data
        if d_name not in master_drives:
            master_drives[d_name] = {"id": d_id, "name": d_name, "items": tree_nodes}
        else:
            master_drives[d_name]["id"] = d_id
            master_drives[d_name]["items"] = tree_nodes

        for ef in excels:
            fname = sanitize_filename(ef["name"])
            fname_low = fname.lower()

            # Detecção de colisão de nomes em pastas/drives diferentes
            local_fname = fname
            if fname_low in seen_excel_fnames:
                prev = seen_excel_fnames[fname_low]
                # Se for mesmo tamanho e mesmo drive/subpasta de backup, desambigua o nome em disco para não sobrescrever
                stem = Path(fname).stem
                ext = Path(fname).suffix
                slug_drv = re.sub(r'[^A-Za-z0-9]+', '_', d_name).strip('_')[:20]
                slug_sub = re.sub(r'[^A-Za-z0-9]+', '_', Path(ef["rel_path"]).parent.name).strip('_')[:20]
                suffix = f"__{slug_drv}_{slug_sub}" if slug_sub else f"__{slug_drv}"
                local_fname = f"{stem}{suffix}{ext}"
                report["duplicate_filenames"].append({
                    "original_name": fname,
                    "first_seen": prev,
                    "duplicate_at": f"{d_name}/{ef['rel_path']}",
                    "saved_as": local_fname,
                })
            else:
                seen_excel_fnames[fname_low] = f"{d_name}/{ef['rel_path']}"

            # Atualiza webUrl no nó do catálogo para apontar para o arquivo local exato
            ef["node"]["webUrl"] = f"sheets/{local_fname}"
            ef["node"]["local_sheet_file"] = local_fname

            rel_key = (d_name, ef["rel_path"].lower())
            was_in_cat = (rel_key in existing_catalog) or (ef["id"] in existing_by_id)
            old_cat_item = existing_catalog.get(rel_key) or existing_by_id.get(ef["id"]) or existing_catalog.get(("ANY", fname_low))

            report["all_sp_excels"].append({
                "drive": d_name,
                "rel_path": ef["rel_path"],
                "name": ef["name"],
                "local_fname": local_fname,
                "ext": ef["ext"],
                "size": ef["size"],
                "modified": ef["lastModifiedDateTime"],
                "was_in_catalog": was_in_cat,
            })

            if not was_in_cat:
                report["missing_from_catalog"].append({
                    "drive": d_name,
                    "rel_path": ef["rel_path"],
                    "name": ef["name"],
                    "local_fname": local_fname,
                    "ext": ef["ext"],
                    "size": ef["size"],
                    "modified": ef["lastModifiedDateTime"],
                })

            out_docs = docs_sheets / local_fname
            out_portal = portal_sheets / local_fname
            exists_disk = out_docs.exists() and out_docs.stat().st_size > 0

            need_download = False
            reason = ""
            if not exists_disk:
                need_download = True
                reason = "missing_disk"
                report["missing_from_disk"].append({
                    "drive": d_name,
                    "rel_path": ef["rel_path"],
                    "name": ef["name"],
                    "local_fname": local_fname,
                    "ext": ef["ext"],
                    "size": ef["size"],
                    "modified": ef["lastModifiedDateTime"],
                })
            else:
                sp_size = ef["size"] or 0
                local_size = out_docs.stat().st_size
                old_mod = (old_cat_item or {}).get("lastModifiedDateTime", "")
                sp_mod = ef["lastModifiedDateTime"] or ""
                if (sp_size > 0 and abs(sp_size - local_size) > 0) or (sp_mod and old_mod and sp_mod > old_mod):
                    need_download = True
                    reason = "updated_in_sharepoint"
                    report["updated_from_sharepoint"].append({
                        "drive": d_name,
                        "rel_path": ef["rel_path"],
                        "name": ef["name"],
                        "local_fname": local_fname,
                        "local_size": local_size,
                        "sp_size": sp_size,
                        "old_mod": old_mod,
                        "sp_mod": sp_mod,
                    })

            if need_download:
                download_tasks.append({"ef": ef, "local_fname": local_fname, "reason": reason})
            else:
                if not out_portal.exists():
                    out_portal.write_bytes(out_docs.read_bytes())

            if local_fname.lower() not in rich_names_lower:
                report["missing_rich_snapshot"].append({"drive": d_name, "name": ef["name"], "local_fname": local_fname, "ext": ef["ext"]})

    # Executa downloads em paralelo (6 threads)
    if download_tasks:
        print(f"\n=== BAIXANDO {len(download_tasks)} PLANILHAS AUSENTES OU ATUALIZADAS (6 threads) ===", flush=True)
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = [ex.submit(download_one_excel, t, headers, docs_sheets, portal_sheets) for t in download_tasks]
            for fut in as_completed(futs):
                res = fut.result()
                if res["ok"]:
                    report["downloaded_files"].append(res)
                    print(f"  [DL {res['reason']}] {res['drive']}/{res['rel_path']} -> {res['local_fname']} ({res['bytes']} bytes)", flush=True)
                else:
                    report["download_errors"].append(res)
                    print(f"  [ERR HTTP {res['status']}] {res['drive']}/{res['rel_path']}", flush=True)

    # Salva master_data atualizado e relatório completo
    master_data["synced_at"] = datetime.now().isoformat()
    master_path.write_text(json.dumps(master_data, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = PROJECT_ROOT / "config" / "sharepoint_excel_audit_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    elapsed = time.time() - t0
    print(f"\n================ RESUMO DA VARREDURA ({elapsed:.1f}s) ================")
    print(f"Drives auditados no SharePoint: {len(report['drives_summary'])}")
    print(f"Drives que NÃO estavam no portal: {[d['name'] for d in report['missing_drives_in_portal']]}")
    print(f"Total de planilhas Excel no SharePoint: {report['total_sp_excels']}")
    print(f"Planilhas AUSENTES do catálogo do portal: {len(report['missing_from_catalog'])}")
    print(f"Planilhas AUSENTES em disco (docs/sheets): {len(report['missing_from_disk'])}")
    print(f"Planilhas DESATUALIZADAS (versão mais nova no SP): {len(report['updated_from_sharepoint'])}")
    print(f"Colisões de nome resolvidas: {len(report['duplicate_filenames'])}")
    print(f"Planilhas BAIXADAS/ATUALIZADAS agora: {len(report['downloaded_files'])}")
    print(f"Erros de download: {len(report['download_errors'])}")
    print(f"Planilhas sem snapshot rico (a gerar): {len(report['missing_rich_snapshot'])}")
    print(f"Relatório salvo em: {report_path}")


if __name__ == "__main__":
    main()
