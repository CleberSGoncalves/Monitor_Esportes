import os
import sys
import json
import subprocess
import requests

def publish_release():
    print("=== PUBLICANDO RELEASE NO GITHUB ===")
    
    # 1. Extrair token do git remote
    res = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True)
    remote_url = res.stdout.strip()
    if "@" in remote_url and "://" in remote_url:
        auth_part = remote_url.split("://")[1].split("@")[0]
        token = auth_part.split(":")[1] if ":" in auth_part else auth_part
    else:
        print("Erro: não foi possível extrair o token do git remote.")
        return False

    repo = "CleberSGoncalves/Monitor_Esportes"
    tag = "v2.5.28"
    release_name = "v2.5.28 - Correção Definitiva Anti-Travamento da GUI, Agenda CBF Dezembro 2026 e Relatório FDS"
    body = (
        "### Novidades da versão v2.5.28:\n"
        "- 🛡️ **Correção Definitiva de Travamentos ('Não está respondendo') no Windows Tkinter**:\n"
        "  - Eliminados **100% (44/44)** os acessos diretos a `tk.Variable` e widgets Tkinter de dentro de threads de background (causa raiz de deadlocks no `tcl86t.dll`), incluindo o watchdog de 5 segundos em `reporte_eventos_mixin.py`, 23 acessos em `main_gui.py` e 20 em `nba_events_mixin.py`.\n"
        "  - Novo sistema de logs 100% thread-safe via `queue.Queue` com drenagem em lote no `_tick_ui()` e poda automática de buffer (máx. 2.000 linhas) para operação contínua 24/7 sem degradação.\n"
        "- 📅 **Agenda CBF Atualizada (Dezembro 2026 — Brasileirão 38ª Rodada + Final Copa do Brasil)**:\n"
        "  - Inclusão dos próximos jogos oficiais homologados: **Vasco da Gama x Vitória** (02/12 21:30 — Amazon Prime), **Athletico-PR x São Paulo** (02/12 21:30 — CazéTV) e **Grêmio x Palmeiras — FINAL Copa do Brasil** (06/12 16:00 — Amazon Prime).\n"
        "  - `get_upcoming_matches()` agora sempre mescla a tabela oficial com o cache local (evitando fila vazia quando o cache anterior expira) e popula automaticamente a Fila de Agendamentos 3s após abrir o aplicativo.\n"
        "  - Mural de **Últimos Jogos** ordenado do mais recente para o mais antigo (eliminando os jogos antigos de agosto do topo).\n"
        "- ⚡ **Recuperação Automática de Jogos do Fim de Semana + Publicação Corinthians x Grêmio (29/11)**:\n"
        "  - Corrigida regra do agendador que arquivava jogos >8h sem relatório como `expired`; agora recupera automaticamente jogos pendentes de até 7 dias.\n"
        "  - Relatório oficial de **Corinthians 3 x 1 Grêmio (29/11/2026 18:30 — Amazon Prime Video)** gerado e publicado simultaneamente no SharePoint e no Google Sites.\n"
    )

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.v3+json"
    }

    # 2. Verificar se release já existe
    r = requests.get(f"https://api.github.com/repos/{repo}/releases/tags/{tag}", headers=headers)
    if r.status_code == 200:
        release_data = r.json()
        release_id = release_data["id"]
        upload_url = release_data["upload_url"].split("{")[0]
        print(f"Release {tag} já existe (ID: {release_id}).")
    else:
        # Criar release
        payload = {
            "tag_name": tag,
            "target_commitish": "main",
            "name": release_name,
            "body": body,
            "draft": False,
            "prerelease": False
        }
        r_create = requests.post(f"https://api.github.com/repos/{repo}/releases", headers=headers, json=payload)
        print("Create Release Status:", r_create.status_code)
        if r_create.status_code not in (200, 201):
            print("Erro ao criar release:", r_create.text)
            return False
        release_data = r_create.json()
        release_id = release_data["id"]
        upload_url = release_data["upload_url"].split("{")[0]
        print(f"Release {tag} criada com sucesso (ID: {release_id}).")

    # 3. Excluir asset anterior se existir
    r_assets = requests.get(f"https://api.github.com/repos/{repo}/releases/{release_id}/assets", headers=headers)
    if r_assets.status_code == 200:
        for asset in r_assets.json():
            if asset.get("name") == "Monitor_Esportes.exe":
                asset_id = asset.get("id")
                print(f"Removendo asset anterior (ID: {asset_id})...")
                requests.delete(f"https://api.github.com/repos/{repo}/releases/assets/{asset_id}", headers=headers)

    # 4. Fazer upload do executável
    exe_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dist", "Monitor_Esportes.exe")
    if not os.path.exists(exe_path):
        print(f"Erro: Arquivo {exe_path} não encontrado!")
        return False

    exe_size = os.path.getsize(exe_path)
    print(f"Fazendo upload de {exe_path} ({exe_size / (1024*1024):.2f} MB)...")

    upload_headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/octet-stream",
    }

    with open(exe_path, "rb") as f:
        upload_resp = requests.post(
            f"{upload_url}?name=Monitor_Esportes.exe",
            headers=upload_headers,
            data=f,
            timeout=600
        )

    print("Upload Asset Status:", upload_resp.status_code)
    if upload_resp.status_code in (200, 201):
        asset_info = upload_resp.json()
        download_url = asset_info.get("browser_download_url")
        print("==================================================")
        print("RELEASE PUBLICADA COM SUCESSO!")
        print(f"Versão: {tag}")
        print(f"Download URL: {download_url}")
        print("==================================================")
        return True
    else:
        print("Erro no upload do executável:", upload_resp.text)
        return False

if __name__ == "__main__":
    success = publish_release()
    sys.exit(0 if success else 1)
