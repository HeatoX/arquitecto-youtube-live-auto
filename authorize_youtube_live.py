"""Autorización única OAuth2 para que El Arquitecto cree emisiones YouTube LIVE automáticamente.

Abre Chrome con la pantalla oficial de Google para elegir el canal MONOPOLIO CERO
y conceder permiso `youtube` (solo para crear/vincular/cerrar transmisiones diarias).
Guarda el token aparte en `youtube_live_token.json` sin tocar los tokens de tus otros 10 canales.
SEGURIDAD: Nunca imprime el contenido del token ni de client_secrets.json.
"""

from __future__ import annotations

from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

ROOT = Path(__file__).resolve().parent
CLIENT_SECRETS = Path(
    r"C:\Users\PABLO\Desktop\IMPERIO_AUTOMATIZADO\01_YOUTUBE_PROYECTO_1_ES\01_Monopolio_Cero\client_secrets.json"
)
OUT_TOKEN = ROOT / "youtube_live_token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube"]


def main() -> int:
    if not CLIENT_SECRETS.is_file():
        print(f"ERROR: No se encontró {CLIENT_SECRETS}")
        return 1
    print("Abriendo ventana oficial de Google en tu navegador...", flush=True)
    print("1) Elige tu canal MONOPOLIO CERO.", flush=True)
    print("2) Si aparece 'Google no verificó esta app', pulsa Configuración avanzada -> Ir a (no seguro).", flush=True)
    print("3) Pulsa Permitir / Continuar.", flush=True)
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS), SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent", open_browser=True)
    OUT_TOKEN.write_text(creds.to_json(), encoding="utf-8")
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    res = yt.channels().list(part="snippet", mine=True).execute()
    items = res.get("items") or []
    title = ((items[0].get("snippet") or {}).get("title")) if items else "DESCONOCIDO"
    cid = items[0].get("id") if items else ""
    print(f"OK TOKEN GUARDADO EN {OUT_TOKEN.name} | CANAL={title} ({cid}) | SCOPES={len(creds.scopes or [])}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
