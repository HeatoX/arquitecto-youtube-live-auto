"""El Arquitecto v2.0 — Conector Real-Time para YouTube LIVE.

Soporta:
  1. pytchat (0 cuota YouTube Data API) — lee chat, Super Chats y Membresías.
  2. Respaldo oficial YouTube Data API v3 (liveChatMessages.list) usando el token
     verificado de @MONOPOLIOCERO (solo lectura, ya autorizado).
"""

from __future__ import annotations

import asyncio
import datetime
import json
import logging
import os
import random
import re
import time
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Optional

import requests

logger = logging.getLogger("Arquitecto.YouTubeLive")

ROOT = Path(__file__).resolve().parent
LOCAL_LIVE_TOKEN_PATH = ROOT / "youtube_live_token.json"
YT_TOKEN_PATH = Path(
    r"C:\Users\PABLO\Desktop\IMPERIO_AUTOMATIZADO\01_YOUTUBE_PROYECTO_1_ES\01_Monopolio_Cero\brain\youtube_token.json"
)
_VID_RE = re.compile(r"(?:v=|youtu\.be/|youtube\.com/live/|youtube\.com/shorts/)([A-Za-z0-9_-]{11})")
_RAW_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

LIVE_TITLES = (
    "El Arquitecto EN VIVO • Pregunta sobre Antártida, Universo y Secretos",
    "El Arquitecto EN VIVO • ¿Simulación, Alienígenas o Historia Oculta? Pregunta",
    "El Arquitecto EN VIVO • El Archivo Cósmico Está Abierto (Chat Interactivo)",
    "El Arquitecto EN VIVO • Misterios Prohibidos del Planeta y el Cosmos",
)
LIVE_DESCRIPTION = (
    "El Archivo Cósmico está abierto en directo. Escribe tu pregunta en el chat sobre la Antártida, "
    "el universo, la simulación, civilizaciones perdidas, ciencia de frontera o misterios ocultos "
    "y El Arquitecto te responde en vivo.\n\n"
    "💰 Crea tu cuenta en Binance (enlace oficial de referido):\n"
    "👉 https://www.binance.com/register?ref=62934241\n\n"
    "⚠️ Aviso: Incluye enlaces de afiliado sin costo adicional para ti. Contenido informativo, no es asesoría financiera.\n\n"
    "Emisión diaria automática • Contenido interactivo generado con IA."
)


def _load_yt_service():
    env_tok = os.getenv("YOUTUBE_TOKEN_JSON", "").strip()
    token_file = LOCAL_LIVE_TOKEN_PATH if LOCAL_LIVE_TOKEN_PATH.is_file() else YT_TOKEN_PATH
    if not env_tok and not token_file.is_file():
        return None
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        info = json.loads(env_tok) if env_tok else json.loads(token_file.read_text(encoding="utf-8"))
        creds = Credentials.from_authorized_user_info(info)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        return build("youtube", "v3", credentials=creds, cache_discovery=False)
    except Exception as exc:
        logger.warning("No se pudo inicializar YouTube OAuth: %s", str(exc)[:100])
        return None


def create_and_bind_broadcast(title: str = "") -> Optional[str]:
    """Crea (o reutiliza) una emisión pública con autoStart, autoStop y latencia ultraLow vinculada al stream por defecto."""
    yt = _load_yt_service()
    if yt is None:
        logger.warning("create_and_bind_broadcast: OAuth YouTube no disponible.")
        return None
    try:
        # Reutilizar si ya hay un broadcast 'ready' con autoStart y stream vinculado
        up = yt.liveBroadcasts().list(part="id,status,contentDetails", broadcastStatus="upcoming").execute()
        for item in (up.get("items") or []):
            st = item.get("status") or {}
            cd = item.get("contentDetails") or {}
            if st.get("lifeCycleStatus") == "ready" and cd.get("enableAutoStart") and cd.get("boundStreamId"):
                bid = str(item["id"])
                logger.info("Reutilizando emisión lista existente: https://www.youtube.com/watch?v=%s", bid)
                return bid

        # Localizar stream persistente (Default stream key)
        streams_res = yt.liveStreams().list(part="id,snippet", mine=True).execute()
        streams = streams_res.get("items") or []
        if not streams:
            logger.error("create_and_bind_broadcast: no se encontró ningún liveStream en el canal.")
            return None
        chosen = next(
            (s for s in streams if "default stream key" in str((s.get("snippet") or {}).get("title") or "").lower()),
            streams[0],
        )
        stream_id = str(chosen["id"])

        chosen_title = (title or "").strip() or random.choice(LIVE_TITLES)
        start_iso = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
        body = {
            "snippet": {
                "title": chosen_title[:100],
                "description": LIVE_DESCRIPTION,
                "scheduledStartTime": start_iso,
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
            },
            "contentDetails": {
                "enableAutoStart": True,
                "enableAutoStop": True,
                "enableDvr": True,
                "enableEmbed": True,
                "recordFromStart": True,
                "latencyPreference": "ultraLow",
            },
        }
        created = yt.liveBroadcasts().insert(part="snippet,status,contentDetails", body=body).execute()
        bid = str(created["id"])
        yt.liveBroadcasts().bind(part="id,contentDetails", id=bid, streamId=stream_id).execute()
        logger.info("Emisión pública creada y vinculada (ultraLow + autoStart): https://www.youtube.com/watch?v=%s", bid)
        return bid
    except Exception as exc:
        logger.error("create_and_bind_broadcast falló: %s", str(exc)[:220])
        return None


def complete_broadcast(broadcast_id: str) -> None:
    """Cierra limpiamente la emisión en YouTube al finalizar la hora."""
    if not broadcast_id:
        return
    yt = _load_yt_service()
    if yt is None:
        return
    try:
        yt.liveBroadcasts().transition(broadcastStatus="complete", id=broadcast_id, part="status").execute()
        logger.info("Emisión cerrada limpiamente en YouTube: %s", broadcast_id)
    except Exception as exc:
        logger.debug("complete_broadcast aviso (%s): %s", broadcast_id, str(exc)[:120])


def verify_youtube_channel() -> Dict[str, Any]:
    """Comprueba en vivo que el token OAuth de @MONOPOLIOCERO esté activo."""
    yt = _load_yt_service()
    if yt is None:
        return {"ok": False, "error": "Token OAuth no disponible"}
    try:
        res = yt.channels().list(part="snippet,statistics", mine=True).execute()
        items = res.get("items") or []
        if not items:
            return {"ok": False, "error": "No se encontró canal vinculado"}
        ch = items[0]
        sn = ch.get("snippet") or {}
        st = ch.get("statistics") or {}
        return {
            "ok": True,
            "channel_id": ch.get("id"),
            "title": sn.get("title"),
            "custom_url": sn.get("customUrl"),
            "subscribers": int(st.get("subscriberCount") or 0),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:140]}


def fetch_concurrent_viewers(video_id: str) -> Optional[int]:
    """Consulta el número real de espectadores concurrentes en YouTube LIVE (1 unidad de cuota)."""
    if not video_id:
        return None
    yt = _load_yt_service()
    if yt is None:
        return None
    try:
        res = yt.videos().list(part="liveStreamingDetails", id=video_id).execute()
        items = res.get("items") or []
        if not items:
            return None
        details = items[0].get("liveStreamingDetails") or {}
        if "concurrentViewers" in details:
            return max(0, int(details["concurrentViewers"]))
        return 0
    except Exception as exc:
        logger.debug("fetch_concurrent_viewers aviso (%s): %s", video_id, str(exc)[:90])
        return None


def resolve_live_video_id(target: str) -> Optional[str]:
    """Resuelve un handle (@MONOPOLIOCERO), URL o Video ID al video_id activo en vivo."""
    t = (target or "").strip()
    if not t:
        t = "@MONOPOLIOCERO"
    if _RAW_ID_RE.match(t):
        return t
    m = _VID_RE.search(t)
    if m:
        return m.group(1)

    # 1. Official OAuth active broadcast lookup (when querying own channel handle)
    clean_handle = t.lstrip("@").strip()
    if clean_handle.lower() in ("monopoliocero", "mine", "me"):
        yt = _load_yt_service()
        if yt is not None:
            try:
                res = yt.liveBroadcasts().list(part="id,snippet,status", broadcastStatus="active").execute()
                items = res.get("items") or []
                if items:
                    vid = str(items[0]["id"])
                    logger.info("Broadcast activo detectado via OAuth: %s", vid)
                    return vid
            except Exception as exc:
                logger.warning("liveBroadcasts lookup aviso: %s", str(exc)[:120])

    # 2. Public /@handle/live canonical check (0 quota, STRICT to avoid random video IDs)
    try:
        url = f"https://www.youtube.com/@{clean_handle}/live"
        r = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0"},
            timeout=10,
            allow_redirects=True,
        )
        if r.status_code == 200:
            html = r.text
            is_live_flag = ('"isLiveNow":true' in html) or ('"isLive":true' in html and '"liveBroadcastDetails"' in html)
            if is_live_flag:
                m_can = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=([A-Za-z0-9_-]{11})"', html)
                if m_can:
                    vid = m_can.group(1)
                    logger.info("Broadcast activo detectado via /@%s/live: %s", clean_handle, vid)
                    return vid
    except Exception as exc:
        logger.debug("Public YouTube /live lookup aviso: %s", str(exc)[:90])
    return None


def _classify_superchat_tier(amount_value: float) -> str:
    if amount_value >= 50.0:
        return "legendary"
    if amount_value >= 15.0:
        return "epic"
    if amount_value >= 5.0:
        return "medium"
    return "small"


class YouTubeLiveListener:
    def __init__(
        self,
        on_connect: Callable[[str], Awaitable[None]],
        on_disconnect: Callable[[str], Awaitable[None]],
        on_comment: Callable[[str, str], Awaitable[None]],
        on_superchat: Callable[[str, str, str, str], Awaitable[None]],
        on_log: Callable[[str, str], None],
    ) -> None:
        self.on_connect = on_connect
        self.on_disconnect = on_disconnect
        self.on_comment = on_comment
        self.on_superchat = on_superchat
        self.on_log = on_log
        self.want_connect = False
        self.video_id: Optional[str] = None

    async def run(self, target: str) -> None:
        self.want_connect = True
        backoffs = (6, 8, 12)
        attempt = 0

        while self.want_connect:
            vid = await asyncio.to_thread(resolve_live_video_id, target)
            if not vid:
                wait_s = backoffs[min(attempt, len(backoffs) - 1)]
                attempt += 1
                self.on_log("system", f"📺 YouTube LIVE no detectado en '{target}'. Reintentando en {wait_s}s...")
                await self.on_disconnect("")
                try:
                    await asyncio.sleep(wait_s)
                except asyncio.CancelledError:
                    break
                continue

            self.video_id = vid
            attempt = 0
            await self.on_connect(vid)

            ok = await self._run_pytchat(vid)
            if not ok and self.want_connect:
                self.on_log("system", "📺 Cambiando a YouTube Data API v3 oficial...")
                await self._run_official_api(vid)

            await self.on_disconnect(vid)
            if not self.want_connect:
                break
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                break

    async def _run_pytchat(self, vid: str) -> bool:
        try:
            import pytchat
            chat = await asyncio.to_thread(pytchat.create, video_id=vid, interruptable=False)
        except Exception as exc:
            self.on_log("error", f"pytchat no inició ({vid}): {str(exc)[:90]}")
            return False

        started_at = time.time()
        saw_any = False
        logger.info("pytchat conectado a video_id=%s", vid)
        try:
            while self.want_connect and await asyncio.to_thread(chat.is_alive):
                data = await asyncio.to_thread(chat.get)
                items = await asyncio.to_thread(lambda: list(data.sync_items()))
                for c in items:
                    saw_any = True
                    author_obj = getattr(c, "author", None)
                    author = str(getattr(author_obj, "name", "Espectador") or "Espectador")
                    msg = str(getattr(c, "message", "") or "").strip()
                    ctype = str(getattr(c, "type", "textMessage") or "textMessage")
                    if ctype == "superChat":
                        amt_str = str(getattr(c, "amountString", "$5") or "$5")
                        amt_val = float(getattr(c, "amountValue", 5.0) or 5.0)
                        tier = _classify_superchat_tier(amt_val)
                        await self.on_superchat(author, amt_str, msg, tier)
                    elif ctype == "newSponsor":
                        await self.on_superchat(author, "MEMBRESÍA", msg or "Nuevo miembro del canal", "epic")
                    elif msg:
                        await self.on_comment(author, msg)
                await asyncio.sleep(1.5)
            if not saw_any and (time.time() - started_at) < 4.0:
                logger.warning("pytchat terminó rápido (<4s) sin datos para %s; usando API oficial.", vid)
                return False
            return True
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.on_log("error", f"pytchat aviso: {str(exc)[:90]}")
            return False
        finally:
            try:
                await asyncio.to_thread(chat.terminate)
            except Exception:
                pass

    async def _run_official_api(self, vid: str) -> None:
        yt = await asyncio.to_thread(_load_yt_service)
        if yt is None:
            return
        try:
            meta = await asyncio.to_thread(
                lambda: yt.videos().list(part="liveStreamingDetails", id=vid).execute()
            )
            items = meta.get("items") or []
            chat_id = ((items[0].get("liveStreamingDetails") or {}).get("activeLiveChatId")) if items else None
            if not chat_id:
                b_res = await asyncio.to_thread(
                    lambda: yt.liveBroadcasts().list(part="snippet", broadcastStatus="active").execute()
                )
                b_items = b_res.get("items") or []
                if b_items:
                    chat_id = (b_items[0].get("snippet") or {}).get("liveChatId")
            if not chat_id:
                self.on_log("error", f"YouTube LIVE ({vid}) sin activeLiveChatId.")
                return
            logger.info("YouTube Data API v3 liveChat conectado (video_id=%s)", vid)
            page_token = None
            first_pass = True
            while self.want_connect:
                req_kw = {"liveChatId": chat_id, "part": "snippet,authorDetails", "maxResults": 100}
                if page_token:
                    req_kw["pageToken"] = page_token
                resp = await asyncio.to_thread(lambda: yt.liveChatMessages().list(**req_kw).execute())
                page_token = resp.get("nextPageToken")
                wait_ms = max(3000, int(resp.get("pollingIntervalMillis") or 3500))
                if not first_pass:
                    for it in (resp.get("items") or []):
                        sn = it.get("snippet") or {}
                        ad = it.get("authorDetails") or {}
                        author = str(ad.get("displayName") or "Espectador")
                        mtype = sn.get("type")
                        if mtype == "superChatEvent":
                            sc = sn.get("superChatDetails") or {}
                            amt_str = str(sc.get("amountDisplayString") or "$5")
                            amt_micros = int(sc.get("amountMicros") or 5_000_000) / 1_000_000.0
                            await self.on_superchat(author, amt_str, str(sc.get("userComment") or ""), _classify_superchat_tier(amt_micros))
                        else:
                            msg = str(sn.get("displayMessage") or "").strip()
                            if msg:
                                await self.on_comment(author, msg)
                first_pass = False
                await asyncio.sleep(wait_ms / 1000.0)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.on_log("error", f"YouTube API chat aviso: {str(exc)[:100]}")
