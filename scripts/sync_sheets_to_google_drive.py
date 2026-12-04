# -*- coding: utf-8 -*-
"""
Migra e converte em lote as planilhas/documentos de docs/sheets/ para o Google Drive
corporativo (@ibope.com) como Google Sheets nativo editável, salvando os IDs/URLs
oficiais em config/google_drive_links.json para abertura em 1 clique no Portal Web.

Execução segura e 100% retomável (pula arquivos já presentes em google_drive_links.json).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SHEETS_DIR = ROOT_DIR / "docs" / "sheets"
LINKS_JSON = ROOT_DIR / "config" / "google_drive_links.json"
DEFAULT_PARENT_FOLDER_ID = "1WoK1c2PqHGPTl-HFXn0AapMJVmBfQoo4"  # Suporte Captação - Planilhas Editáveis (Google Sheets)

SPREADSHEET_EXTS = {".xlsx", ".xls", ".xlsm", ".ods", ".csv"}
ID_REGEX = re.compile(r"\(ID:\s*([A-Za-z0-9_-]{10,})\)")


def _aliases_for_filename(filename: str) -> list[str]:
    stem = Path(filename).stem
    ext = Path(filename).suffix
    variants = {
        filename,
        filename.replace(" ", "_"),
        filename.replace("_", " "),
        f"{stem}{ext}",
        stem,
    }
    return [v for v in variants if v]


def _load_links() -> dict:
    if LINKS_JSON.exists():
        try:
            return json.loads(LINKS_JSON.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save_links(links: dict) -> None:
    LINKS_JSON.parent.mkdir(parents=True, exist_ok=True)
    LINKS_JSON.write_text(json.dumps(links, ensure_ascii=False, indent=2), encoding="utf-8")


def _priority_sort_key(path: Path) -> tuple:
    name = path.name.lower()
    is_2026 = 0 if "2026" in name else 1
    is_2025 = 0 if "2025" in name else 1
    is_core = 0 if any(k in name for k in ("escala", "campeonato", "meta", "sla", "redmine", "contrato", "fornecedor", "host", "férias", "ferias")) else 1
    return (is_2026, is_2025, is_core, name)


def _upload_one(file_path: Path, parent_id: str, convert_sheets: bool = True) -> dict | None:
    ext = file_path.suffix.lower()
    use_sheet_mime = convert_sheets and (ext in SPREADSHEET_EXTS)

    for attempt in range(4):
        cmd = ["gdrive.cmd" if os.name == "nt" else "gdrive", "mutate", "upload", str(file_path), "--parent", parent_id]
        if use_sheet_mime:
            cmd.extend(["--mime-type", "application/vnd.google-apps.spreadsheet"])

        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = (res.stdout or "") + "\n" + (res.stderr or "")
        if res.returncode == 0:
            m = ID_REGEX.search(out)
            if m:
                fid = m.group(1)
                if use_sheet_mime:
                    url = f"https://docs.google.com/spreadsheets/d/{fid}/edit"
                    mtype = "application/vnd.google-apps.spreadsheet"
                else:
                    url = f"https://drive.google.com/file/d/{fid}/view"
                    mtype = "application/octet-stream"
                return {"id": fid, "url": url, "name": file_path.stem if use_sheet_mime else file_path.name, "mimeType": mtype}

        if "RATE_LIMIT_EXCEEDED" in out or "rateLimitExceeded" in out or "403" in out:
            wait_s = 15 * (attempt + 1)
            print(f"[RATE LIMIT] Aguardando {wait_s}s antes de retentar '{file_path.name}'...", flush=True)
            time.sleep(wait_s)
            continue

        # Fallback: se conversão nativa falhar para .xls/.xlsm/.ods, sobe arquivo bruto para o Drive
        if use_sheet_mime:
            print(f"[FALLBACK] Conversão direta falhou para '{file_path.name}'; subindo arquivo original...", flush=True)
            use_sheet_mime = False
            continue

        print(f"[ERRO] Falha ao subir '{file_path.name}': {out.strip()[:300]}", flush=True)
        return None
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload em lote de docs/sheets para Google Drive / Sheets")
    parser.add_argument("--parent", default=DEFAULT_PARENT_FOLDER_ID, help="ID da pasta destino no Google Drive")
    parser.add_argument("--limit", type=int, default=0, help="Limite máximo de novos uploads nesta execução (0 = todos)")
    parser.add_argument("--delay", type=float, default=1.2, help="Intervalo entre uploads em segundos")
    parser.add_argument("--priority-only", action="store_true", help="Sobe apenas arquivos 2025/2026/operacionais principais")
    args = parser.parse_args()

    if not SHEETS_DIR.exists():
        print(f"Pasta não encontrada: {SHEETS_DIR}", file=sys.stderr)
        return 1

    links = _load_links()
    files = sorted([p for p in SHEETS_DIR.iterdir() if p.is_file()], key=_priority_sort_key)
    if args.priority_only:
        files = [p for p in files if _priority_sort_key(p)[0] == 0 or _priority_sort_key(p)[1] == 0 or _priority_sort_key(p)[2] == 0]

    uploaded_now = 0
    for fp in files:
        if any(k in links and isinstance(links[k], dict) and links[k].get("url") for k in _aliases_for_filename(fp.name)):
            continue
        if args.limit > 0 and uploaded_now >= args.limit:
            break

        info = _upload_one(fp, args.parent, convert_sheets=True)
        if info:
            for k in _aliases_for_filename(fp.name):
                links[k] = info
            _save_links(links)
            uploaded_now += 1
            print(f"[{uploaded_now}] OK: {fp.name} -> {info['url']}", flush=True)
            time.sleep(args.delay)

    print(f"Concluído: {uploaded_now} arquivo(s) enviados agora. Total de chaves em google_drive_links.json: {len(links)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
