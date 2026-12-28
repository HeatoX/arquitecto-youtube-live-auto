"""El Arquitecto v2.0 — Servidor FastAPI + Dual-Platform (TikTok + YouTube LIVE) + Visuales Dinámicos.

Rutas:
  GET  /                         -> Escenario vertical 9:16 (?autostart=1 full-bleed | &layout=wide 16:9)
  GET  /control                  -> Panel Director & Simulador Dual-Platform
  GET  /assets/{f}               -> Imágenes, videos MP4 y banda sonora MP3
  GET  /audio/{f}                -> MP3 barítono generado (auto-limpieza > 15 archivos)
  GET  /api/health               -> Salud del servidor, uptime, cuota IA y plataformas
  POST /api/tiktok/connect       -> Conectar TikTok LIVE
  POST /api/youtube/connect      -> Conectar YouTube LIVE (@MONOPOLIOCERO, URL o Video ID)
  POST /api/sim/superchat        -> Simular Super Chat de YouTube
  WS   /ws?role=stage_primary|stage|control
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
import os
import random
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from fastapi import FastAPI, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from architect_brain import ArchitectBrain, _first_name, is_safe_message, synthesize_architect_voice
from visual_director import fetch_topic_visual
from youtube_live import YouTubeLiveListener, fetch_concurrent_viewers, verify_youtube_channel

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("Arquitecto.Server")

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
ASSETS_DIR = WEB_DIR / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
REALMS_DIR = ASSETS_DIR / "realms"
REALMS_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_DIR = ROOT / "runtime_audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
SESSION_FILE = ROOT / "session_state.json"

REALMS: List[Dict[str, Any]] = [
    {
        "id": "library",
        "name": "BIBLIOTECA ETERNA",
        "video": "",
        "poster": "/assets/architect_cosmic_master.jpg",
        "palette": "gold",
        "keywords": ("biblioteca", "alejandr", "archivo", "papiro", "herculano", "libro"),
    },
    {
        "id": "egypt",
        "name": "ANTIGUO EGIPTO · 2500 a.C.",
        "video": "/assets/realms/realm_egypt.mp4",
        "poster": "/assets/realms/realm_egypt.jpg",
        "palette": "amber",
        "keywords": ("egipto", "piramid", "pirámid", "esfinge", "faraon", "faraón", "giza", "keops", "maya", "nazca", "derinkuyu", "gobekli", "göbekli", "antigu", "civilizacion", "civilización", "historia"),
    },
    {
        "id": "cosmos",
        "name": "HORIZONTE DE SUCESOS",
        "video": "/assets/realms/realm_cosmos.mp4",
        "poster": "/assets/realms/realm_cosmos.jpg",
        "palette": "cosmos",
        "keywords": ("agujero", "universo", "galaxia", "estrella", "espacio", "alien", "extraterrestre", "ovni", "luna", "marte", "fermi", "cosmos", "tierra plana", "big bang", "neptuno", "saturno", "atractor", "wow", "voyager", "planeta"),
    },
    {
        "id": "atlantis",
        "name": "ATLÁNTIDA SUMERGIDA",
        "video": "/assets/realms/realm_atlantis.mp4",
        "poster": "/assets/realms/realm_atlantis.jpg",
        "palette": "aqua",
        "keywords": ("atlantida", "atlántida", "oceano", "océano", "mariana", "agua", "bloop", "nemo", "bermuda", "pulpo", "submarin", "profund", "abism", "anticitera", "mar "),
    },
    {
        "id": "antarctica",
        "name": "ANTÁRTIDA PROHIBIDA",
        "video": "/assets/realms/realm_antarctica.mp4",
        "poster": "/assets/realms/realm_antarctica.jpg",
        "palette": "ice",
        "keywords": ("antartida", "antártida", "hielo", "vostok", "polo sur", "glaciar", "base secreta", "area 51", "área 51", "tratado", "bunker", "búnker", "aurora", "polar"),
    },
    {
        "id": "future",
        "name": "OBSERVATORIO · AÑO 3000",
        "video": "/assets/realms/realm_future.mp4",
        "poster": "/assets/realms/realm_future.jpg",
        "palette": "cyber",
        "keywords": ("futuro", "viaje en el tiempo", "tiempo", "simulac", "cuantic", "cuántic", "matriz", "matrix", "algoritmo", "cerebro", "mente", "mandela", "cristal", "stargate", "telepat", "rendija", "dimension", "dimensión", "portal", "año 3000"),
    },
]
REALMS_BY_ID: Dict[str, Dict[str, Any]] = {r["id"]: r for r in REALMS}
REALM_AUTO_ROTATE_SEC = 68.0
REALM_COOLDOWN_SEC = 22.0


def detect_realm_for_text(text: str) -> Optional[str]:
    low = f" {(text or '').lower()} "
    for r in REALMS:
        if r["id"] == "library":
            continue
        if any(kw in low for kw in r["keywords"]):
            return r["id"]
    if any(kw in low for kw in REALMS_BY_ID["library"]["keywords"]):
        return "library"
    return None

MAX_CHAT_QUEUE = 15
CHAT_COOLDOWN_SEC = 4.0
STALE_CHAT_SEC = 55.0
LIKE_MILESTONE_STEP = 500
JOIN_GREET_COOLDOWN_SEC = 45.0
JOIN_FRESH_WINDOW_SEC = 12.0
IDLE_STORY_SEC = 5.5
VIGIL_IDLE_SEC = 24.0
AUDIENCE_WAKE_HOLD_SEC = 180.0
YT_VIEWER_POLL_SEC = 30.0
CHAT_CONVERSATION_HOLD_SEC = 45.0
USER_NUDGE_MIN_SEC = 75.0
USER_NUDGE_MAX_SEC = 165.0
USER_EXPIRE_SEC = 180.0
CROWD_NUDGE_COOLDOWN_SEC = 110.0
DEPART_ROAST_COOLDOWN_SEC = 120.0
CONNECT_WARMUP_SEC = 3.5
CLOUD_LIVE_MODE = os.getenv("CLOUD_LIVE_MODE", "0") == "1"

brain = ArchitectBrain()
_seq = itertools.count(1)
_clients: Set[WebSocket] = set()
_client_meta: Dict[WebSocket, Dict[str, Any]] = {}
_queue: "asyncio.PriorityQueue[tuple[int, int, Dict[str, Any]]]" = asyncio.PriorityQueue()
_user_last_chat: Dict[str, float] = {}
_pending_joins: List[tuple[str, float]] = []
_greeted_users: Set[str] = set()
_seen_events: Dict[str, float] = {}
_poll_voters: Set[str] = set()
_last_join_greet_ts: float = 0.0
_last_chat_activity: float = 0.0
_last_audience_seen_ts: float = 0.0
_last_yt_viewer_poll: float = 0.0
_last_crowd_nudge_ts: float = 0.0
_last_depart_roast_ts: float = 0.0
_active_presence: Dict[str, Dict[str, Any]] = {}
_tt_viewers: int = 0
_yt_viewers: int = 0
_last_realm_change_ts: float = time.time()
_realm_deck: List[str] = []
_tiktok_connected_at: float = 0.0
_worker_task: Optional[asyncio.Task] = None
_idle_task: Optional[asyncio.Task] = None
_tiktok_task: Optional[asyncio.Task] = None
_yt_task: Optional[asyncio.Task] = None
_tiktok_client: Any = None
_yt_listener: Optional[YouTubeLiveListener] = None
_speech_done_event = asyncio.Event()
_halt_epoch: int = 0
_inflight_user_preps: Set[str] = set()


async def _halt_all_activity(reason: str) -> int:
    """Detiene voz, vacía cola, limpia saludos/retos pendientes y avisa a todas las pantallas."""
    global _halt_epoch
    _halt_epoch += 1
    cleared = 0
    while not _queue.empty():
        try:
            _, _, item = _queue.get_nowait()
            pt = item.get("prep_task")
            if pt and not pt.done():
                pt.cancel()
            _queue.task_done()
            cleared += 1
        except asyncio.QueueEmpty:
            break
    _pending_joins.clear()
    _active_presence.clear()
    STATE["active_challenge"] = None
    STATE["is_speaking"] = False
    STATE["active_speech_id"] = None
    _speech_done_event.set()
    await _broadcast({"type": "stop_speech"})
    await _broadcast({"type": "challenge_close"})
    _add_log("system", reason)
    await _broadcast_state()
    return cleared


def _is_duplicate_event(key: str, window_sec: float = 3.5) -> bool:
    now = time.time()
    if len(_seen_events) > 500:
        cutoff = now - 15.0
        for k in [k for k, ts in _seen_events.items() if ts < cutoff]:
            _seen_events.pop(k, None)
    last = _seen_events.get(key, 0.0)
    if (now - last) < window_sec:
        return True
    _seen_events[key] = now
    return False


def _load_session_state() -> Dict[str, Any]:
    default_goal = {"title": "Archivo Prohibido del Cosmos", "current": 0, "target": 20}
    if not SESSION_FILE.is_file():
        return {"elite_wall": [], "top_gifters": {}, "goal": default_goal}
    try:
        data = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        wall = [str(x)[:32] for x in (data.get("elite_wall") or [])][-25:]
        gifters = {str(k)[:28]: int(v) for k, v in (data.get("top_gifters") or {}).items() if int(v) > 0}
        raw_g = data.get("goal") or {}
        goal = {
            "title": str(raw_g.get("title") or default_goal["title"])[:48],
            "current": max(0, int(raw_g.get("current", 0))),
            "target": max(0, int(raw_g.get("target", 20))),
        }
        return {"elite_wall": wall, "top_gifters": gifters, "goal": goal}
    except Exception as exc:
        logger.warning("session_state.json ilegible, iniciando limpio: %s", exc)
        return {"elite_wall": [], "top_gifters": {}, "goal": default_goal}


def _save_session_state() -> None:
    try:
        payload = {
            "elite_wall": STATE["elite_wall"][-25:],
            "top_gifters": dict(sorted(STATE["top_gifters"].items(), key=lambda kv: kv[1], reverse=True)[:30]),
            "goal": STATE["goal"],
        }
        SESSION_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        logger.warning("No se pudo guardar session_state.json: %s", exc)


_persisted = _load_session_state()

STATE: Dict[str, Any] = {
    "session_started_at": time.time(),
    "tiktok_connected": False,
    "tiktok_want_connect": False,
    "tiktok_handle": "monopoliocero",
    "youtube_connected": False,
    "youtube_want_connect": False,
    "youtube_target": "@MONOPOLIOCERO",
    "youtube_video_id": "",
    "auto_idle": True,
    "auto_greet_joins": True,
    "recent_joiners": [],
    "bgm_enabled": True,
    "bgm_volume": 0.22,
    "active_topic": "Modo Omnisciente (Universo, Ciencia, Secretos y Poder)",
    "elite_wall": _persisted["elite_wall"],
    "top_gifters": _persisted["top_gifters"],
    "goal": _persisted["goal"],
    "stats": {"messages": 0, "gifts": 0, "followers": 0, "shares": 0},
    "viewer_count": 0,
    "likes": 0,
    "last_like_milestone": 0,
    "recent_chat": [],
    "poll_votes": {"a": 0, "b": 0, "c": 0},
    "last_activity": time.time(),
    "active_challenge": None,
    "recent_headlines": [],
    "is_speaking": False,
    "active_speech_id": None,
    "ai_mode": "vigil",
    "current_realm": "library",
    "current_realm_name": "BIBLIOTECA ETERNA",
    "event_log": [],
}


def _realm_payload(realm_id: str) -> Dict[str, Any]:
    info = REALMS_BY_ID.get(realm_id) or REALMS_BY_ID["library"]
    return {
        "realm": info["id"],
        "name": info["name"],
        "video": info["video"],
        "poster": info["poster"],
        "palette": info["palette"],
    }


async def _switch_realm(realm_id: str, reason: str = "auto", force: bool = False) -> bool:
    global _last_realm_change_ts, _realm_deck
    now = time.time()
    cur = STATE.get("current_realm", "library")
    if not force and (now - _last_realm_change_ts) < REALM_COOLDOWN_SEC:
        return False

    target = (realm_id or "next").strip().lower()
    if target in ("next", "random", "auto"):
        if not _realm_deck:
            _realm_deck = [r["id"] for r in REALMS if r["id"] != cur]
            random.shuffle(_realm_deck)
        cand = _realm_deck.pop()
        if cand == cur and len(REALMS) > 1:
            others = [r["id"] for r in REALMS if r["id"] != cur]
            cand = random.choice(others)
        target = cand

    info = REALMS_BY_ID.get(target)
    if not info:
        return False
    if target != "library":
        mp4_path = REALMS_DIR / f"realm_{target}.mp4"
        if not mp4_path.is_file() or mp4_path.stat().st_size < 10_000:
            logger.debug("Reino %s sin MP4 disponible; usando biblioteca.", target)
            return False
    if target == cur and not force:
        return False

    _last_realm_change_ts = now
    STATE["current_realm"] = info["id"]
    STATE["current_realm_name"] = info["name"]
    _add_log("system", f"🌀 Salto temporal -> {info['name']} ({reason})")
    await _broadcast({"type": "realm_warp", **_realm_payload(info["id"]), "reason": reason})
    await _broadcast_state()
    return True


def _add_log(kind: str, text: str) -> None:
    msg = str(text)[:200]
    STATE["event_log"].append({"ts": time.strftime("%H:%M:%S"), "kind": kind, "text": msg})
    STATE["event_log"] = STATE["event_log"][-40:]
    logger.info("[%s] %s", str(kind).upper(), msg)


def _push_recent_chat(user: str, comment: str, platform: str = "TT") -> None:
    STATE["recent_chat"].append({"user": str(user)[:22], "text": str(comment)[:90], "platform": platform})
    STATE["recent_chat"] = STATE["recent_chat"][-3:]


def _record_joiner(user: str) -> None:
    u = str(user or "").strip()[:26]
    if not u or u.lower() in ("invitado", "aliado", "iniciado", "mensajero", "viajero"):
        return
    rj = [x for x in STATE["recent_joiners"] if x.lower() != u.lower()]
    rj.insert(0, u)
    STATE["recent_joiners"] = rj[:16]


def _record_gifter(user: str, count: int) -> None:
    u = str(user)[:28].strip() or "aliado"
    STATE["top_gifters"][u] = int(STATE["top_gifters"].get(u, 0)) + max(1, count)
    _save_session_state()


def _top_gifters_list() -> List[Dict[str, Any]]:
    ranked = sorted(STATE["top_gifters"].items(), key=lambda kv: kv[1], reverse=True)[:3]
    return [{"user": k, "count": v} for k, v in ranked]


def _record_poll_vote(user: str, comment: str, platform: str) -> bool:
    ch = STATE.get("active_challenge")
    if not ch or ch.get("expires_at", 0) <= time.time():
        return False
    opts = ch.get("options") or []
    if not opts:
        return False
    c = (comment or "").strip().lower()
    m = re.match(r"^(?:opci[óo]n\s+|respuesta\s+)?([abc])(?:\)|\s|$|\.|!)", c)
    if not m:
        return False
    choice = m.group(1)
    idx = ord(choice) - ord("a")
    if idx >= len(opts):
        return False
    voter_key = f"{platform}:{user.lower()}"
    if voter_key in _poll_voters:
        return False
    _poll_voters.add(voter_key)
    STATE["poll_votes"][choice] = int(STATE["poll_votes"].get(choice, 0)) + 1
    return True


def _pick_audio_speaker() -> Optional[WebSocket]:
    """Garantiza que EXACTAMENTE UNA ventana reproduzca audio (elimina voz duplicada / eco)."""
    primaries = [(ws, meta) for ws, meta in _client_meta.items() if ws in _clients and meta.get("role") == "stage_primary"]
    if primaries:
        return max(primaries, key=lambda kv: kv[1].get("ts", 0.0))[0]
    stages = [(ws, meta) for ws, meta in _client_meta.items() if ws in _clients and meta.get("role") in ("stage", "")]
    if stages:
        return max(stages, key=lambda kv: kv[1].get("ts", 0.0))[0]
    return None


async def _broadcast(payload: Dict[str, Any], per_client_fn: Optional[Any] = None) -> None:
    dead: List[WebSocket] = []
    for ws in list(_clients):
        try:
            data = per_client_fn(ws, dict(payload)) if per_client_fn else payload
            await ws.send_text(json.dumps(data, ensure_ascii=False))
        except Exception:
            dead.append(ws)
    for d in dead:
        _clients.discard(d)
        _client_meta.pop(d, None)


async def _broadcast_state() -> None:
    speaker = _pick_audio_speaker()
    pub = {
        "type": "state",
        "session_started_at": STATE["session_started_at"],
        "tiktok_connected": STATE["tiktok_connected"],
        "tiktok_handle": STATE["tiktok_handle"],
        "youtube_connected": STATE["youtube_connected"],
        "youtube_target": STATE["youtube_target"],
        "youtube_video_id": STATE["youtube_video_id"],
        "auto_idle": STATE["auto_idle"],
        "auto_greet_joins": STATE["auto_greet_joins"],
        "recent_joiners": STATE["recent_joiners"][:16],
        "greeted_users": [u for u in STATE["recent_joiners"][:16] if u.lower() in _greeted_users],
        "bgm_enabled": STATE["bgm_enabled"],
        "bgm_volume": STATE["bgm_volume"],
        "active_topic": STATE["active_topic"],
        "elite_wall": STATE["elite_wall"][-6:],
        "top_gifters": _top_gifters_list(),
        "goal": STATE["goal"],
        "stats": STATE["stats"],
        "viewer_count": STATE["viewer_count"],
        "likes": STATE["likes"],
        "queue_size": _queue.qsize(),
        "recent_chat": STATE["recent_chat"][-2:],
        "poll_votes": STATE["poll_votes"],
        "is_speaking": STATE["is_speaking"],
        "ai_mode": STATE["ai_mode"],
        "current_realm": STATE["current_realm"],
        "current_realm_name": STATE["current_realm_name"],
        "ai_quota": brain.get_quota_stats(),
        "event_log": STATE["event_log"][-15:],
    }
    await _broadcast(pub, per_client_fn=lambda ws, d: {**d, "is_audio_owner": (ws is speaker)})


def _cleanup_old_audio() -> None:
    files = sorted(AUDIO_DIR.glob("arch_*.mp3"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in files[15:]:
        old.unlink(missing_ok=True)


async def _enqueue(priority: int, item: Dict[str, Any]) -> bool:
    kind = item.get("kind")
    if kind == "chat" and _queue.qsize() >= MAX_CHAT_QUEUE:
        return False
    item.setdefault("queued_at", time.time())
    await _queue.put((priority, next(_seq), item))
    return True


async def _prepare_chat_response(user: str, comment: str, platform: str) -> Optional[Dict[str, Any]]:
    """Pre-genera respuesta Gemini + voz Thanos + visual Pexels en paralelo mientras termina la frase actual."""
    my_epoch = _halt_epoch
    u_key = f"{platform}:{user.lower()}"
    _inflight_user_preps.add(u_key)
    vis_task = None
    out_mp3: Optional[Path] = None
    try:
        reply = await asyncio.to_thread(brain.reply_to_chat, user, comment, STATE["active_topic"])
        if my_epoch != _halt_epoch:
            return None
        fname = f"arch_{int(time.time() * 1000)}_{next(_seq)}.mp3"
        out_mp3 = AUDIO_DIR / fname
        vis_task = asyncio.create_task(asyncio.to_thread(fetch_topic_visual, f"{comment} {reply}", comment))
        _, real_sec = await synthesize_architect_voice(reply, out_mp3)
        _cleanup_old_audio()
        if my_epoch != _halt_epoch:
            if vis_task and not vis_task.done():
                vis_task.cancel()
            out_mp3.unlink(missing_ok=True)
            return None
        visual = None
        try:
            visual = await asyncio.wait_for(vis_task, timeout=1.5)
        except Exception:
            visual = None
        if my_epoch != _halt_epoch:
            out_mp3.unlink(missing_ok=True)
            return None
        return {
            "reply": reply,
            "fname": fname,
            "out_mp3": out_mp3,
            "real_sec": real_sec,
            "visual": visual,
            "epoch": my_epoch,
        }
    except asyncio.CancelledError:
        if vis_task and not vis_task.done():
            vis_task.cancel()
        if out_mp3 and out_mp3.is_file():
            out_mp3.unlink(missing_ok=True)
        return None
    except Exception as exc:
        logger.debug("Pre-síntesis chat aviso: %s", str(exc)[:90])
        if vis_task and not vis_task.done():
            vis_task.cancel()
        if out_mp3 and out_mp3.is_file():
            out_mp3.unlink(missing_ok=True)
        return None
    finally:
        _inflight_user_preps.discard(u_key)


async def _execute_speak(
    text: str,
    user: str = "",
    prompt: str = "",
    mood: str = "normal",
    platform: str = "",
    fetch_visual: bool = True,
    precomputed: Optional[Dict[str, Any]] = None,
) -> None:
    global _last_chat_activity
    speech_id = f"sp_{int(time.time() * 1000)}_{next(_seq)}"
    my_epoch = _halt_epoch

    if (
        precomputed
        and precomputed.get("epoch") == _halt_epoch
        and precomputed.get("out_mp3")
        and Path(precomputed["out_mp3"]).is_file()
    ):
        fname = str(precomputed["fname"])
        out_mp3 = Path(precomputed["out_mp3"])
        real_sec = float(precomputed["real_sec"])
        visual = precomputed.get("visual")
    else:
        fname = f"arch_{int(time.time() * 1000)}_{next(_seq)}.mp3"
        out_mp3 = AUDIO_DIR / fname

        # Fetch dynamic science/cosmos HD visual IN PARALLEL with voice synthesis (never slows speech!)
        vis_task = None
        if fetch_visual:
            vis_task = asyncio.create_task(asyncio.to_thread(fetch_topic_visual, f"{prompt} {text}", prompt))

        try:
            _, real_sec = await synthesize_architect_voice(text, out_mp3)
            _cleanup_old_audio()
        except Exception as exc:
            logger.error("Error sintetizando voz: %s", exc)
            _add_log("error", f"Voz falló: {str(exc)[:80]}")
            if vis_task and not vis_task.done():
                vis_task.cancel()
            await _broadcast_state()
            return

        if my_epoch != _halt_epoch:
            if vis_task and not vis_task.done():
                vis_task.cancel()
            out_mp3.unlink(missing_ok=True)
            return

        visual = None
        if vis_task is not None:
            try:
                visual = await asyncio.wait_for(vis_task, timeout=1.5)
            except Exception:
                visual = None

        if my_epoch != _halt_epoch:
            out_mp3.unlink(missing_ok=True)
            return

    STATE["is_speaking"] = True
    STATE["active_speech_id"] = speech_id
    STATE["last_activity"] = time.time()
    _speech_done_event.clear()
    _add_log("speak", f"[{mood.upper()}] {text}")
    display_user = _first_name(user, user) if platform in ("TT", "YT") else user

    matched_realm = detect_realm_for_text(f"{prompt} {text}")
    if matched_realm and matched_realm != STATE.get("current_realm"):
        await _switch_realm(matched_realm, reason="topic", force=False)

    speaker = _pick_audio_speaker()
    await _broadcast(
        {
            "type": "speak",
            "speech_id": speech_id,
            "audio_url": f"/audio/{fname}",
            "text": text,
            "user": display_user,
            "prompt": prompt,
            "mood": mood,
            "platform": platform,
            "visual": visual,
            "duration_est": round(real_sec, 2),
            "duration_sec": round(real_sec, 2),
        },
        per_client_fn=lambda ws, d: {**d, "play_audio": (ws is speaker)},
    )
    await _broadcast_state()

    try:
        await asyncio.wait_for(_speech_done_event.wait(), timeout=real_sec + 4.5)
    except asyncio.TimeoutError:
        pass
    STATE["is_speaking"] = False
    STATE["active_speech_id"] = None
    STATE["last_activity"] = time.time()
    if platform in ("TT", "YT"):
        _last_chat_activity = time.time()
    await _broadcast_state()


def _extract_username(ev: Any, fallback: str = "invitado") -> str:
    """Compatible con TikTokLive v5 y v6 (GiftEvent usa from_user; user puede usar nick_name/nickname/unique_id)."""
    u = getattr(ev, "from_user", None) or getattr(ev, "user", None) or getattr(ev, "user_info", None)
    if u is None:
        return fallback
    for attr in ("nickname", "nick_name", "unique_id", "username"):
        val = getattr(u, attr, None)
        if val and str(val).strip():
            return str(val).strip()[:28]
    return fallback


async def _apply_gift_progress(user: str, count: int, tier: str) -> None:
    _record_gifter(user, count)
    if tier == "legendary":
        tag = f"⚡ {user}"
        if tag not in STATE["elite_wall"]:
            STATE["elite_wall"].append(tag)
    elif tier == "epic":
        if user not in STATE["elite_wall"] and f"⚡ {user}" not in STATE["elite_wall"]:
            STATE["elite_wall"].append(user)

    g = STATE["goal"]
    if g["target"] > 0:
        g["current"] += max(1, count)
        if g["current"] >= g["target"]:
            reached_title = g["title"]
            reached_target = g["target"]
            g["current"] = 0
            g["target"] = reached_target + 10
            _add_log("system", f"🎯 META CUMPLIDA: {reached_title} ({reached_target} regalos)!")
            await _enqueue(0, {"kind": "goal_reached", "title": reached_title, "target": reached_target})
    _save_session_state()


def _touch_presence(user: str, source: str = "chat") -> None:
    clean = _first_name(user, "")
    if not clean or clean.lower() in ("invitado", "aliado", "iniciado", "mensajero", "viajero", "amigo"):
        return
    key = clean.lower()
    now = time.time()
    prev = _active_presence.get(key)
    if prev and (now - float(prev.get("last_seen", 0.0))) <= USER_EXPIRE_SEC:
        prev["last_seen"] = now
        prev["name"] = clean
        prev["source"] = source
        if source == "chat":
            prev["nudged"] = False
    else:
        _active_presence[key] = {"name": clean, "last_seen": now, "nudged": False, "source": source}


def _prune_presence(now: Optional[float] = None) -> None:
    t = time.time() if now is None else now
    if int(STATE.get("viewer_count") or 0) == 0 and (t - _last_chat_activity) > 45.0:
        _active_presence.clear()
        _pending_joins.clear()
        return
    stale = [k for k, info in _active_presence.items() if (t - float(info.get("last_seen", 0.0))) > USER_EXPIRE_SEC]
    for k in stale:
        _active_presence.pop(k, None)


async def _handle_viewer_count_change(prev_v: int, new_v: int) -> None:
    global _last_depart_roast_ts
    now = time.time()
    STATE["viewer_count"] = max(0, int(new_v))
    if new_v <= 0:
        _active_presence.clear()
        _pending_joins.clear()
        return
    if new_v < prev_v and new_v >= 1:
        _prune_presence(now)
        if _clients and (now - _last_depart_roast_ts) >= DEPART_ROAST_COOLDOWN_SEC:
            departed_key = ""
            departed_name = ""
            cands = [
                (k, info)
                for k, info in _active_presence.items()
                if 45.0 <= (now - float(info.get("last_seen", 0.0))) <= USER_EXPIRE_SEC
            ]
            if cands:
                departed_key, info = min(cands, key=lambda kv: float(kv[1].get("last_seen", 0.0)))
                departed_name = str(info.get("name") or "")
                _active_presence.pop(departed_key, None)
            text = brain.reply_to_user_departed(departed_name)
            _last_depart_roast_ts = now
            STATE["last_activity"] = now
            label_p = f"{departed_name} salió" if departed_name else "Portal cerrado"
            _add_log("system", f"👁️ Salida detectada ({prev_v}→{new_v}): {label_p}")
            await _enqueue(4, {
                "kind": "say",
                "label": "SALA EN VIVO",
                "prompt": label_p,
                "text": text,
                "mood": "normal",
                "fetch_visual": False,
            })


def _has_live_audience(now: Optional[float] = None) -> bool:
    t = time.time() if now is None else now
    if int(STATE.get("viewer_count") or 0) >= 1:
        return True
    if (t - _last_chat_activity) < AUDIENCE_WAKE_HOLD_SEC:
        return True
    if (t - _last_audience_seen_ts) < AUDIENCE_WAKE_HOLD_SEC:
        return True
    return False


async def _handle_incoming_comment(user: str, comment: str, platform: str = "TT") -> None:
    global _last_chat_activity, _last_audience_seen_ts
    if not is_safe_message(comment):
        return
    if _is_duplicate_event(f"{platform}:chat:{user.lower()}:{comment.lower()}", window_sec=600.0):
        return
    now_ts = time.time()
    _last_chat_activity = now_ts
    _last_audience_seen_ts = now_ts
    _touch_presence(user, source="chat")
    STATE["stats"]["messages"] += 1
    _record_joiner(user)
    _greeted_users.add(user.lower())
    _pending_joins[:] = [(u, ts) for (u, ts) in _pending_joins if u.lower() != user.lower()]
    _push_recent_chat(user, comment, platform=platform)
    _add_log("chat", f"[{platform}] {user}: {comment}")

    # Tally real-time A/B/C votes for active poll
    _record_poll_vote(user, comment, platform)

    # Check trivia match BEFORE noise filter & cooldown so "A"/"B"/"si" trivia answers still win!
    trivia = STATE.get("active_challenge")
    is_trivia_hit = False
    if trivia and trivia.get("expires_at", 0) > time.time():
        is_trivia_hit = bool(brain.evaluate_trivia_answer(user, comment, trivia))

    if not is_trivia_hit and len(comment) <= 2 and comment.lower() not in ("a", "b", "c"):
        await _broadcast_state()
        return
    if not is_trivia_hit and re.match(r"^(ja+|je+|xd+|lol|\.+|\?+|!+)$", comment.lower()):
        await _broadcast_state()
        return

    u_key = f"{platform}:{user.lower()}"
    now = time.time()
    if not is_trivia_hit and (now - _user_last_chat.get(u_key, 0.0)) < CHAT_COOLDOWN_SEC:
        await _broadcast_state()
        return
    _user_last_chat[u_key] = now

    chat_item: Dict[str, Any] = {"kind": "chat", "user": user, "comment": comment, "platform": platform}
    if (
        not is_trivia_hit
        and _queue.qsize() <= 3
        and u_key not in _inflight_user_preps
        and STATE["is_speaking"]
    ):
        chat_item["prep_task"] = asyncio.create_task(_prepare_chat_response(user, comment, platform))
    queued = await _enqueue(1, chat_item)
    if not queued:
        pt = chat_item.get("prep_task")
        if pt and not pt.done():
            pt.cancel()
        _add_log("system", "Cola llena — mensaje mostrado en susurros")
    await _broadcast_state()


async def _worker_loop() -> None:
    while True:
        prio, _, item = await _queue.get()
        try:
            kind = item.get("kind")
            platform = item.get("platform", "")
            if kind == "chat" and (time.time() - float(item.get("queued_at", time.time()))) > STALE_CHAT_SEC:
                pt = item.get("prep_task")
                if pt and not pt.done():
                    pt.cancel()
                logger.debug("Chat expirado omitido: %s", item.get("user"))
                continue

            if kind == "chat":
                user, comment = item["user"], item["comment"]
                pt = item.get("prep_task")
                trivia = STATE.get("active_challenge")
                if trivia and trivia.get("expires_at", 0) > time.time():
                    win = await asyncio.to_thread(brain.evaluate_trivia_answer, user, comment, trivia)
                    if win:
                        if pt and not pt.done():
                            pt.cancel()
                        STATE["active_challenge"] = None
                        await _broadcast({"type": "challenge_close"})
                        await _broadcast({"type": "gift_fx", "user": user, "gift": "RESPUESTA CORRECTA", "count": 1, "tier": "medium"})
                        await _execute_speak(win, user=user, prompt=comment, mood="trivia", platform=platform, fetch_visual=False)
                        continue
                pre = None
                if pt is not None:
                    try:
                        pre = await pt
                    except Exception:
                        pre = None
                if pre and pre.get("epoch") == _halt_epoch and pre.get("out_mp3") and Path(pre["out_mp3"]).is_file():
                    await _execute_speak(pre["reply"], user=user, prompt=comment, mood="normal", platform=platform, fetch_visual=False, precomputed=pre)
                else:
                    reply = await asyncio.to_thread(brain.reply_to_chat, user, comment, STATE["active_topic"])
                    await _execute_speak(reply, user=user, prompt=comment, mood="normal", platform=platform, fetch_visual=True)

            elif kind == "gift":
                user = item["user"]
                gift_name = item["gift"]
                count = int(item.get("count", 1))
                tier = item.get("tier", "small")
                await _apply_gift_progress(user, count, tier)
                await _broadcast({"type": "gift_fx", "user": user, "gift": gift_name, "count": count, "tier": tier})
                await _broadcast_state()
                reply = await asyncio.to_thread(brain.reply_to_gift, user, gift_name, count, tier)
                await _execute_speak(reply, user=user, prompt=f"{gift_name} x{count}", mood=tier, platform=platform or "TT", fetch_visual=False)

            elif kind == "superchat":
                user = item["user"]
                amount_str = item.get("amount", "$5")
                msg = item.get("message", "")
                tier = item.get("tier", "medium")
                await _apply_gift_progress(user, 1, tier)
                await _broadcast({"type": "gift_fx", "user": user, "gift": f"SUPER CHAT {amount_str}", "count": 1, "tier": tier})
                await _broadcast_state()
                reply = await asyncio.to_thread(brain.reply_to_superchat, user, amount_str, msg, tier)
                await _execute_speak(reply, user=user, prompt=f"{amount_str}: {msg[:56]}", mood=tier, platform="YT", fetch_visual=bool(msg))

            elif kind == "goal_reached":
                title = item.get("title", "Archivo Prohibido")
                target = int(item.get("target", 20))
                await _broadcast({"type": "gift_fx", "user": "LA SALA", "gift": f"META DESBLOQUEADA: {title}", "count": 1, "tier": "legendary"})
                reply = await asyncio.to_thread(brain.reply_to_goal_reached, title, target)
                await _execute_speak(reply, user="META CUMPLIDA", prompt=title, mood="legendary", fetch_visual=True)

            elif kind == "share":
                user = item["user"]
                reply = await asyncio.to_thread(brain.reply_to_share, user)
                await _execute_speak(reply, user=user, prompt="Compartió el LIVE", mood="normal", platform=platform, fetch_visual=False)

            elif kind == "follow":
                user = item["user"]
                reply = await asyncio.to_thread(brain.reply_to_follow, user)
                await _execute_speak(reply, user=user, prompt="Nuevo seguidor", mood="normal", platform=platform, fetch_visual=False)

            elif kind == "greet_batch":
                users = item.get("users") or []
                reply = await asyncio.to_thread(brain.reply_to_join_batch, users)
                await _execute_speak(reply, user="BIENVENIDA", prompt=", ".join(users), mood="normal", fetch_visual=False)

            elif kind == "manual_greet":
                users = item.get("users") or []
                note = item.get("note", "")
                reply = await asyncio.to_thread(brain.reply_to_manual_greet, users, note)
                await _execute_speak(reply, user="SALUDO EN VIVO", prompt=", ".join(users), mood="normal", fetch_visual=False)

            elif kind == "like_milestone":
                likes = int(item.get("likes", 500))
                reply = await asyncio.to_thread(brain.reply_to_like_milestone, likes)
                await _broadcast({"type": "gift_fx", "user": "LA SALA", "gift": f"{likes} ME GUSTA", "count": 1, "tier": "medium"})
                await _execute_speak(reply, user="HITO DE LIKES", prompt=f"{likes} likes", mood="trivia", fetch_visual=False)

            elif kind == "say":
                await _execute_speak(
                    item["text"],
                    user=item.get("label", "El Arquitecto"),
                    prompt=item.get("prompt", ""),
                    mood=item.get("mood", "normal"),
                    fetch_visual=bool(item.get("fetch_visual", True)),
                )

            elif kind == "challenge":
                if not _queue.empty() or (time.time() - _last_chat_activity) < CHAT_CONVERSATION_HOLD_SEC:
                    logger.info("[QUEUE] Reto en espera pospuesto para responder primero al chat/regalo.")
                    continue
                seg = await asyncio.to_thread(
                    brain.generate_idle_segment,
                    STATE["active_topic"],
                    item.get("challenge_kind", ""),
                    STATE["recent_headlines"],
                    bool(item.get("use_ai", True)),
                )
                if not _queue.empty() or (time.time() - _last_chat_activity) < CHAT_CONVERSATION_HOLD_SEC:
                    logger.info("[QUEUE] Reto recién generado descartado para responder de inmediato al espectador.")
                    continue
                STATE["recent_headlines"].append(seg["headline"])
                STATE["recent_headlines"] = STATE["recent_headlines"][-30:]
                opts = seg.get("options") or []
                is_quiz = bool(opts)
                if is_quiz:
                    _poll_voters.clear()
                    STATE["poll_votes"] = {"a": 0, "b": 0, "c": 0}
                    seg["expires_at"] = time.time() + 55.0
                    STATE["active_challenge"] = seg if (seg.get("answer_keywords") or seg.get("correct_answer") or is_quiz) else None
                    await _broadcast({
                        "type": "challenge",
                        "headline": seg["headline"],
                        "prompt": seg["speech"],
                        "options": opts,
                        "seconds": 55,
                    })
                    await _broadcast_state()
                else:
                    STATE["active_challenge"] = None
                await _execute_speak(
                    seg["speech"],
                    user="ARCHIVO CÓSMICO" if not is_quiz else "RETOS EN VIVO",
                    prompt=seg["headline"],
                    mood="trivia" if is_quiz else "normal",
                    fetch_visual=True,
                )
        except Exception as exc:
            logger.exception("Worker error: %s", exc)
        finally:
            _queue.task_done()


async def _idle_loop() -> None:
    global _last_join_greet_ts, _last_yt_viewer_poll, _yt_viewers, _last_audience_seen_ts, _last_crowd_nudge_ts
    await asyncio.sleep(6)
    while True:
        await asyncio.sleep(1.5)
        if not (STATE["tiktok_connected"] or STATE["youtube_connected"] or (CLOUD_LIVE_MODE and STATE["youtube_want_connect"])):
            continue
        now = time.time()

        # Lightweight YouTube concurrent viewer check every 30s (1 quota unit)
        if STATE["youtube_connected"] and STATE["youtube_video_id"] and (now - _last_yt_viewer_poll) >= YT_VIEWER_POLL_SEC:
            _last_yt_viewer_poll = now
            yv = await asyncio.to_thread(fetch_concurrent_viewers, STATE["youtube_video_id"])
            if yv is not None:
                prev_v = int(STATE.get("viewer_count") or 0)
                _yt_viewers = max(0, int(yv))
                total_v = _tt_viewers + _yt_viewers
                if total_v != prev_v:
                    STATE["viewer_count"] = total_v
                    await _handle_viewer_count_change(prev_v, total_v)
                if total_v >= 1:
                    _last_audience_seen_ts = now
                await _broadcast_state()

        _prune_presence(now)
        active_audience = _has_live_audience(now)
        new_mode = "active" if active_audience else "vigil"
        if new_mode != STATE["ai_mode"]:
            STATE["ai_mode"] = new_mode
            if new_mode == "active":
                _add_log("system", "⚡ Audiencia en sala -> Modo IA Activa")
            else:
                _add_log("system", "🌙 Sala vacía -> Modo Vigilia (0 tokens Gemini)")
            await _broadcast_state()

        ch = STATE.get("active_challenge")
        if ch and ch.get("expires_at", 0) <= now and not STATE["is_speaking"]:
            STATE["active_challenge"] = None
            await _broadcast({"type": "challenge_close"})
            reveal = str(ch.get("correct_answer") or "").strip()
            if reveal:
                STATE["last_activity"] = now
                await _enqueue(2, {
                    "kind": "say",
                    "label": "REVELACIÓN",
                    "prompt": ch.get("headline", "RESPUESTA"),
                    "text": f"El tiempo terminó. {reveal}",
                    "mood": "trivia",
                })
                continue

        if STATE["is_speaking"] or not _queue.empty():
            continue
        if not _clients:
            continue

        if STATE["auto_greet_joins"] and _pending_joins and (now - _last_join_greet_ts) >= JOIN_GREET_COOLDOWN_SEC and (now - STATE["last_activity"]) >= 8.0:
            _pending_joins[:] = [(u, ts) for (u, ts) in _pending_joins if (now - ts) <= JOIN_FRESH_WINDOW_SEC]
            batch = []
            while _pending_joins and len(batch) < 3:
                cand, _ts = _pending_joins.pop()
                if cand.lower() not in _greeted_users:
                    _greeted_users.add(cand.lower())
                    batch.append(cand)
            if batch:
                _last_join_greet_ts = now
                STATE["last_activity"] = now
                _add_log("system", f"👋 Auto-saludando a: {', '.join(batch)}")
                await _broadcast_state()
                await _enqueue(4, {"kind": "greet_batch", "users": batch})
                continue

        # 0-token nudge for quiet named viewer (fresh presence) OR silent YouTube viewers by count
        if int(STATE.get("viewer_count") or 0) >= 1 and (now - _last_crowd_nudge_ts) >= CROWD_NUDGE_COOLDOWN_SEC and (now - STATE["last_activity"]) >= 12.0:
            nudge_cand = None
            for info in _active_presence.values():
                age = now - float(info.get("last_seen", 0.0))
                if not info.get("nudged") and USER_NUDGE_MIN_SEC <= age <= USER_NUDGE_MAX_SEC:
                    nudge_cand = info
                    break
            if nudge_cand is not None:
                nudge_cand["nudged"] = True
                cname = str(nudge_cand.get("name") or "viajero")
                _last_crowd_nudge_ts = now
                STATE["last_activity"] = now
                _add_log("system", f"👁️ Invitando a preguntar a: {cname}")
                await _enqueue(4, {
                    "kind": "say",
                    "label": "LLAMADO EN SALA",
                    "prompt": cname,
                    "text": brain.reply_to_quiet_user_nudge(cname),
                    "mood": "normal",
                    "fetch_visual": False,
                })
                continue
            if (now - _last_chat_activity) >= USER_NUDGE_MIN_SEC:
                vcnt = int(STATE.get("viewer_count") or 1)
                _last_crowd_nudge_ts = now
                STATE["last_activity"] = now
                _add_log("system", f"👁️ Invitando a {vcnt} espectador(es) en silencio")
                await _enqueue(4, {
                    "kind": "say",
                    "label": "MENTES EN SILENCIO",
                    "prompt": f"{vcnt} en sala",
                    "text": brain.reply_to_silent_viewers(vcnt),
                    "mood": "normal",
                    "fetch_visual": False,
                })
                continue

        if not STATE["auto_idle"]:
            if _clients and (now - _last_realm_change_ts) >= REALM_AUTO_ROTATE_SEC:
                await _switch_realm("next", reason="auto")
            continue
        if _clients and (now - _last_realm_change_ts) >= REALM_AUTO_ROTATE_SEC:
            await _switch_realm("next", reason="auto")
        if (now - _last_chat_activity) < CHAT_CONVERSATION_HOLD_SEC:
            continue
        idle_wait = IDLE_STORY_SEC if active_audience else VIGIL_IDLE_SEC
        if (now - STATE["last_activity"]) >= idle_wait:
            STATE["last_activity"] = now
            await _enqueue(5, {"kind": "challenge", "challenge_kind": "", "use_ai": active_audience})


def _classify_gift_tier(gift_name: str, diamond_count: int = 0) -> str:
    gn = (gift_name or "").lower()
    if diamond_count >= 5000 or any(k in gn for k in ("lion", "león", "leon", "universe", "universo", "tiktok universe", "phoenix", "pegasus", "whale")):
        return "legendary"
    if diamond_count >= 500 or any(k in gn for k in ("galaxy", "galaxia", "rocket", "cohete", "castle", "castillo", "dragon", "dragón", "planet", "planeta", "meteor")):
        return "epic"
    if diamond_count >= 20 or any(k in gn for k in ("cap", "gorra", "hat", "sunglasses", "gafas", "crown", "corona", "doughnut", "dona", "donut", "perfume", "money", "confetti", "mirror")):
        return "medium"
    return "small"


async def _run_tiktok_listener(handle: str) -> None:
    global _tiktok_client, _tiktok_connected_at
    clean = re.sub(r"^@+", "", (handle or "").strip())
    STATE["tiktok_handle"] = clean
    STATE["tiktok_want_connect"] = True
    backoffs = (5, 15, 30)
    attempt = 0

    try:
        from TikTokLive import TikTokLiveClient
        from TikTokLive import events as tt_events
        CommentEvent = tt_events.CommentEvent
        ConnectEvent = tt_events.ConnectEvent
        DisconnectEvent = tt_events.DisconnectEvent
        FollowEvent = tt_events.FollowEvent
        GiftEvent = tt_events.GiftEvent
        LikeEvent = tt_events.LikeEvent
        RoomUserSeqEvent = tt_events.RoomUserSeqEvent
        ShareEvent = getattr(tt_events, "ShareEvent", None)
        JoinEvent = getattr(tt_events, "JoinEvent", None)
    except Exception as exc:
        logger.error("TikTokLive import error: %s", exc)
        _add_log("error", "TikTokLive no disponible")
        STATE["tiktok_connected"] = False
        STATE["tiktok_want_connect"] = False
        await _broadcast_state()
        return

    while STATE["tiktok_want_connect"]:
        client = TikTokLiveClient(unique_id=f"@{clean}")
        _tiktok_client = client

        @client.on(ConnectEvent)
        async def on_connect(_ev: Any) -> None:
            nonlocal attempt
            global _tiktok_connected_at
            attempt = 0
            _tiktok_connected_at = time.time()
            STATE["tiktok_connected"] = True
            _add_log("system", f"Conectado EN VIVO a TikTok @{clean}")
            await _broadcast_state()

        @client.on(DisconnectEvent)
        async def on_disconnect(_ev: Any) -> None:
            global _tt_viewers
            _tt_viewers = 0
            STATE["viewer_count"] = _tt_viewers + _yt_viewers
            STATE["tiktok_connected"] = False
            _add_log("system", f"Desconectado de TikTok @{clean}")
            if not STATE["tiktok_want_connect"] and not STATE["youtube_connected"]:
                await _halt_all_activity("🛑 Desconectado — modo espera (0 consumo de IA).")
            else:
                await _broadcast_state()

        @client.on(RoomUserSeqEvent)
        async def on_viewers(ev: Any) -> None:
            global _tt_viewers, _last_audience_seen_ts
            prev_v = int(STATE.get("viewer_count") or 0)
            cnt = int(getattr(ev, "m_total", 0) or getattr(ev, "total_user", 0) or getattr(ev, "total", 0) or 0)
            _tt_viewers = max(0, cnt)
            total_v = _tt_viewers + _yt_viewers
            if total_v >= 1:
                _last_audience_seen_ts = time.time()
            if total_v != prev_v:
                STATE["viewer_count"] = total_v
                await _handle_viewer_count_change(prev_v, total_v)
                await _broadcast_state()

        @client.on(LikeEvent)
        async def on_like(ev: Any) -> None:
            total = int(getattr(ev, "total", 0) or 0)
            if total > STATE["likes"]:
                STATE["likes"] = total
            else:
                STATE["likes"] += int(getattr(ev, "count", 1) or 1)
            # Silently seed milestone during warmup so reconnects NEVER replay fake 500/1000 celebrations!
            if (time.time() - _tiktok_connected_at) < CONNECT_WARMUP_SEC:
                STATE["last_like_milestone"] = (STATE["likes"] // LIKE_MILESTONE_STEP) * LIKE_MILESTONE_STEP
                return
            next_ms = STATE["last_like_milestone"] + LIKE_MILESTONE_STEP
            if STATE["likes"] >= next_ms:
                STATE["last_like_milestone"] = (STATE["likes"] // LIKE_MILESTONE_STEP) * LIKE_MILESTONE_STEP
                _add_log("system", f"🔥 Hito alcanzado: {STATE['last_like_milestone']} likes")
                await _enqueue(2, {"kind": "like_milestone", "likes": STATE["last_like_milestone"]})
            await _broadcast_state()

        @client.on(CommentEvent)
        async def on_comment(ev: Any) -> None:
            if (time.time() - _tiktok_connected_at) < CONNECT_WARMUP_SEC:
                return
            comment = str(getattr(ev, "comment", "") or "").strip()
            user = _extract_username(ev, "invitado")
            await _handle_incoming_comment(user, comment, platform="TT")

        @client.on(GiftEvent)
        async def on_gift(ev: Any) -> None:
            global _last_audience_seen_ts
            gift = getattr(ev, "gift", None) or getattr(ev, "m_gift", None)
            if getattr(gift, "streakable", False) and getattr(ev, "streaking", False):
                return
            gift_name = str(getattr(gift, "name", "Regalo") or "Regalo")
            diamonds = int(getattr(gift, "diamond_count", 1) or 1)
            count = int(getattr(ev, "repeat_count", 1) or 1)
            user = _extract_username(ev, "aliado")
            if _is_duplicate_event(f"gift:{user.lower()}:{gift_name}:{count}", window_sec=2.5):
                return
            _last_audience_seen_ts = time.time()
            _touch_presence(user, source="gift")
            _record_joiner(user)
            tier = _classify_gift_tier(gift_name, diamonds * count)
            STATE["stats"]["gifts"] += count
            _add_log("gift", f"🎁 [TT] {user} envió {gift_name} x{count} ({tier})")
            await _broadcast_state()
            await _enqueue(0 if tier == "legendary" else 1, {"kind": "gift", "user": user, "gift": gift_name, "count": count, "tier": tier, "platform": "TT"})

        @client.on(FollowEvent)
        async def on_follow(ev: Any) -> None:
            global _last_audience_seen_ts
            if (time.time() - _tiktok_connected_at) < CONNECT_WARMUP_SEC:
                return
            user = _extract_username(ev, "iniciado")
            if _is_duplicate_event(f"follow:{user.lower()}", window_sec=10.0):
                return
            _last_audience_seen_ts = time.time()
            _touch_presence(user, source="follow")
            _record_joiner(user)
            _greeted_users.add(user.lower())
            _pending_joins[:] = [(u, ts) for (u, ts) in _pending_joins if u.lower() != user.lower()]
            STATE["stats"]["followers"] += 1
            _add_log("follow", f"❤️ [TT] Nuevo seguidor: {user}")
            await _broadcast_state()
            if _queue.qsize() < 4:
                await _enqueue(3, {"kind": "follow", "user": user, "platform": "TT"})

        if JoinEvent is not None:
            @client.on(JoinEvent)
            async def on_join(ev: Any) -> None:
                global _last_audience_seen_ts
                if (time.time() - _tiktok_connected_at) < CONNECT_WARMUP_SEC:
                    return
                user = _extract_username(ev, "")
                if not user or user.lower() in ("invitado", "viajero"):
                    return
                if _is_duplicate_event(f"join:{user.lower()}", window_sec=12.0):
                    return
                _last_audience_seen_ts = time.time()
                _touch_presence(user, source="join")
                _record_joiner(user)
                if user.lower() not in _greeted_users and not any(u.lower() == user.lower() for (u, _ts) in _pending_joins):
                    if len(_pending_joins) >= 20:
                        _pending_joins.pop(0)
                    _pending_joins.append((user, time.time()))
                _add_log("system", f"🚪 [TT] Entró: {user}")
                await _broadcast_state()

        if ShareEvent is not None:
            @client.on(ShareEvent)
            async def on_share(ev: Any) -> None:
                global _last_audience_seen_ts
                if (time.time() - _tiktok_connected_at) < CONNECT_WARMUP_SEC:
                    return
                user = _extract_username(ev, "mensajero")
                if _is_duplicate_event(f"share:{user.lower()}", window_sec=10.0):
                    return
                _last_audience_seen_ts = time.time()
                STATE["stats"]["shares"] += 1
                _add_log("system", f"🔗 [TT] {user} compartió el LIVE")
                await _broadcast_state()
                if _queue.qsize() < 5:
                    await _enqueue(3, {"kind": "share", "user": user, "platform": "TT"})

        try:
            await client.connect()
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.warning("TikTokLive listener aviso: %s", exc)
            _add_log("error", f"TikTok LIVE @{clean}: {str(exc)[:90]}")
        finally:
            STATE["tiktok_connected"] = False
            _tiktok_client = None
            await _broadcast_state()

        if not STATE["tiktok_want_connect"]:
            break
        wait_s = backoffs[min(attempt, len(backoffs) - 1)]
        attempt += 1
        _add_log("system", f"Reintentando TikTok @{clean} en {wait_s}s...")
        await _broadcast_state()
        try:
            await asyncio.sleep(wait_s)
        except asyncio.CancelledError:
            break


async def _start_youtube_listener(target: str) -> None:
    global _yt_listener
    STATE["youtube_target"] = (target or "@MONOPOLIOCERO").strip()
    STATE["youtube_want_connect"] = True

    async def on_yt_connect(vid: str) -> None:
        STATE["youtube_connected"] = True
        STATE["youtube_video_id"] = vid
        _add_log("system", f"📺 Conectado EN VIVO a YouTube ({vid})")
        await _broadcast_state()

    async def on_yt_disconnect(_vid: str) -> None:
        global _yt_viewers
        _yt_viewers = 0
        STATE["viewer_count"] = _tt_viewers + _yt_viewers
        STATE["youtube_connected"] = False
        STATE["youtube_video_id"] = ""
        if not STATE["youtube_want_connect"] and not STATE["tiktok_connected"]:
            await _halt_all_activity("🛑 Desconectado — modo espera (0 consumo de IA).")
        else:
            await _broadcast_state()

    async def on_yt_comment(user: str, msg: str) -> None:
        await _handle_incoming_comment(user, msg, platform="YT")

    async def on_yt_superchat(user: str, amount_str: str, msg: str, tier: str) -> None:
        global _last_audience_seen_ts
        if _is_duplicate_event(f"yt_sc:{user.lower()}:{amount_str}:{msg[:24]}", window_sec=10.0):
            return
        _last_audience_seen_ts = time.time()
        _touch_presence(user, source="superchat")
        STATE["stats"]["gifts"] += 1
        _record_joiner(user)
        _add_log("gift", f"💲 [YT] Super Chat {amount_str} de {user}: {msg[:60]}")
        await _broadcast_state()
        await _enqueue(0 if tier == "legendary" else 1, {"kind": "superchat", "user": user, "amount": amount_str, "message": msg, "tier": tier, "platform": "YT"})

    _yt_listener = YouTubeLiveListener(on_yt_connect, on_yt_disconnect, on_yt_comment, on_yt_superchat, _add_log)
    await _yt_listener.run(STATE["youtube_target"])


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _worker_task, _idle_task
    _worker_task = asyncio.create_task(_worker_loop())
    _idle_task = asyncio.create_task(_idle_loop())
    logger.info("🔥 El Arquitecto v2.0 listo -> Escenario: http://127.0.0.1:8765 | Panel: http://127.0.0.1:8765/control")
    yield
    STATE["tiktok_want_connect"] = False
    STATE["youtube_want_connect"] = False
    if _yt_listener:
        _yt_listener.want_connect = False
    for t in (_worker_task, _idle_task, _tiktok_task, _yt_task):
        if t:
            t.cancel()


app = FastAPI(title="El Arquitecto v2.0 — TikTok & YouTube LIVE IA", lifespan=lifespan)


class ChatIn(BaseModel):
    user: str = "Carlos"
    comment: str
    platform: str = "TT"


class GiftIn(BaseModel):
    user: str = "Valentina"
    gift: str = "Rosa"
    count: int = 1
    tier: str = ""


class SuperChatIn(BaseModel):
    user: str = "Andrea"
    amount: str = "$10 USD"
    message: str = "¿Qué había antes del Big Bang?"
    tier: str = "epic"


class FollowIn(BaseModel):
    user: str = "Mateo"


class ShareIn(BaseModel):
    user: str = "Sofía"


class GoalIn(BaseModel):
    title: Optional[str] = None
    target: Optional[int] = None
    reset: bool = False


class SayIn(BaseModel):
    text: str
    mood: str = "normal"


class ChallengeIn(BaseModel):
    kind: str = "trivia"


class ConfigIn(BaseModel):
    auto_idle: Optional[bool] = None
    auto_greet_joins: Optional[bool] = None
    active_topic: Optional[str] = None
    bgm_enabled: Optional[bool] = None
    bgm_volume: Optional[float] = None


class GreetIn(BaseModel):
    users: str
    note: str = ""


class TikTokConnectIn(BaseModel):
    handle: str = "monopoliocero"


class YouTubeConnectIn(BaseModel):
    target: str = "@MONOPOLIOCERO"


class RealmIn(BaseModel):
    realm: str = "next"


@app.get("/")
async def stage_page():
    return FileResponse(WEB_DIR / "stage.html")


@app.get("/control")
async def control_page():
    return FileResponse(WEB_DIR / "control.html")


@app.get("/favicon.ico")
async def favicon():
    return Response(status_code=204)


@app.get("/assets/{subpath:path}")
async def get_asset(subpath: str):
    if ".." in subpath or subpath.startswith(("/", "\\")):
        return JSONResponse({"error": "invalid"}, status_code=400)
    fp = (ASSETS_DIR / subpath).resolve()
    try:
        fp.relative_to(ASSETS_DIR.resolve())
    except ValueError:
        return JSONResponse({"error": "invalid"}, status_code=400)
    if not fp.is_file():
        return JSONResponse({"error": "not found"}, status_code=404)
    ext = fp.suffix.lower()
    media = {
        ".png": "image/png",
        ".webp": "image/webp",
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".mp3": "audio/mpeg",
        ".ico": "image/x-icon",
    }.get(ext, "image/jpeg")
    return FileResponse(fp, media_type=media, headers={"Cache-Control": "no-cache"})


@app.get("/audio/{filename}")
async def get_audio(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        return JSONResponse({"error": "invalid"}, status_code=400)
    fp = AUDIO_DIR / filename
    if not fp.is_file():
        return JSONResponse({"error": "not found"}, status_code=404)
    return FileResponse(fp, media_type="audio/mpeg")


@app.get("/api/health")
async def api_health():
    return {
        "ok": True,
        "version": "2.0",
        "uptime_sec": round(time.time() - STATE["session_started_at"], 1),
        "tiktok_connected": STATE["tiktok_connected"],
        "youtube_connected": STATE["youtube_connected"],
        "queue_size": _queue.qsize(),
        "clients": len(_clients),
        "ai_quota": brain.get_quota_stats(),
    }


@app.get("/api/youtube/verify")
async def api_youtube_verify():
    return await asyncio.to_thread(verify_youtube_channel)


@app.get("/api/state")
async def api_state():
    return {
        **{k: v for k, v in STATE.items() if k != "active_challenge"},
        "queue_size": _queue.qsize(),
        "top_gifters": _top_gifters_list(),
        "ai_quota": brain.get_quota_stats(),
    }


@app.post("/api/sim/chat")
async def sim_chat(body: ChatIn):
    global _last_chat_activity, _last_audience_seen_ts
    if not is_safe_message(body.comment):
        return JSONResponse({"ok": False, "error": "Mensaje filtrado por seguridad"}, status_code=400)
    plat = "YT" if str(body.platform).upper() == "YT" else "TT"
    now_ts = time.time()
    _last_chat_activity = now_ts
    _last_audience_seen_ts = now_ts
    _touch_presence(body.user, source="chat")
    STATE["stats"]["messages"] += 1
    _record_joiner(body.user)
    _push_recent_chat(body.user, body.comment, platform=plat)
    _record_poll_vote(body.user, body.comment, plat)
    _add_log("chat", f"[{plat}] {body.user}: {body.comment}")
    u_key = f"{plat}:{body.user.lower()}"
    chat_item: Dict[str, Any] = {"kind": "chat", "user": body.user, "comment": body.comment, "platform": plat}
    if _queue.qsize() <= 3 and u_key not in _inflight_user_preps and STATE["is_speaking"]:
        chat_item["prep_task"] = asyncio.create_task(_prepare_chat_response(body.user, body.comment, plat))
    queued = await _enqueue(1, chat_item)
    if not queued:
        pt = chat_item.get("prep_task")
        if pt and not pt.done():
            pt.cancel()
    await _broadcast_state()
    return {"ok": True, "queued": queued, "queue_size": _queue.qsize(), "poll_votes": STATE["poll_votes"]}


@app.post("/api/sim/gift")
async def sim_gift(body: GiftIn):
    global _last_audience_seen_ts
    _last_audience_seen_ts = time.time()
    tier = body.tier if body.tier in ("small", "medium", "epic", "legendary") else _classify_gift_tier(body.gift)
    cnt = max(1, min(99, body.count))
    STATE["stats"]["gifts"] += cnt
    _add_log("gift", f"🎁 [TT] {body.user} envió {body.gift} x{cnt} ({tier})")
    await _broadcast_state()
    await _enqueue(0 if tier == "legendary" else 1, {"kind": "gift", "user": body.user, "gift": body.gift, "count": cnt, "tier": tier, "platform": "TT"})
    return {"ok": True, "tier": tier}


@app.post("/api/sim/superchat")
async def sim_superchat(body: SuperChatIn):
    global _last_audience_seen_ts
    _last_audience_seen_ts = time.time()
    tier = body.tier if body.tier in ("small", "medium", "epic", "legendary") else "epic"
    STATE["stats"]["gifts"] += 1
    _record_joiner(body.user)
    _add_log("gift", f"💲 [YT] Super Chat {body.amount} de {body.user}: {body.message[:60]}")
    await _broadcast_state()
    await _enqueue(0 if tier == "legendary" else 1, {"kind": "superchat", "user": body.user, "amount": body.amount, "message": body.message, "tier": tier, "platform": "YT"})
    return {"ok": True, "tier": tier}


@app.post("/api/sim/follow")
async def sim_follow(body: FollowIn):
    global _last_audience_seen_ts
    _last_audience_seen_ts = time.time()
    STATE["stats"]["followers"] += 1
    _add_log("follow", f"❤️ [TT] Nuevo seguidor: {body.user}")
    await _broadcast_state()
    await _enqueue(3, {"kind": "follow", "user": body.user, "platform": "TT"})
    return {"ok": True}


@app.post("/api/sim/share")
async def sim_share(body: ShareIn):
    global _last_audience_seen_ts
    _last_audience_seen_ts = time.time()
    STATE["stats"]["shares"] += 1
    _add_log("system", f"🔗 [TT] {body.user} compartió el LIVE")
    await _broadcast_state()
    await _enqueue(3, {"kind": "share", "user": body.user, "platform": "TT"})
    return {"ok": True}


@app.post("/api/director/realm")
async def director_realm(body: RealmIn):
    ok = await _switch_realm(body.realm, reason="director", force=True)
    return {
        "ok": ok,
        "realm": STATE["current_realm"],
        "name": STATE["current_realm_name"],
    }


@app.post("/api/director/goal")
async def director_goal(body: GoalIn):
    g = STATE["goal"]
    if body.title is not None and body.title.strip():
        g["title"] = body.title.strip()[:48]
    if body.target is not None:
        g["target"] = max(0, min(9999, int(body.target)))
    if body.reset:
        g["current"] = 0
    _save_session_state()
    _add_log("system", f"🎯 Meta actualizada: {g['title']} ({g['current']}/{g['target']})")
    await _broadcast_state()
    return {"ok": True, "goal": g}


@app.post("/api/director/say")
async def director_say(body: SayIn):
    txt = (body.text or "").strip()
    if not txt:
        return JSONResponse({"ok": False, "error": "Texto vacío"}, status_code=400)
    await _enqueue(0, {"kind": "say", "text": txt, "mood": body.mood})
    await _broadcast_state()
    return {"ok": True}


@app.post("/api/director/skip")
async def director_skip():
    STATE["is_speaking"] = False
    STATE["active_speech_id"] = None
    _speech_done_event.set()
    _add_log("system", "⏭️ Intervención actual saltada por el director.")
    await _broadcast({"type": "stop_speech"})
    await _broadcast_state()
    return {"ok": True}


@app.post("/api/director/clear_queue")
async def director_clear_queue():
    cleared = 0
    while not _queue.empty():
        try:
            _queue.get_nowait()
            _queue.task_done()
            cleared += 1
        except asyncio.QueueEmpty:
            break
    _add_log("system", f"🗑️ Cola vaciada ({cleared} elementos eliminados).")
    await _broadcast_state()
    return {"ok": True, "cleared": cleared}


@app.post("/api/director/challenge")
async def director_challenge(body: ChallengeIn):
    await _enqueue(1, {"kind": "challenge", "challenge_kind": body.kind, "use_ai": True})
    await _broadcast_state()
    return {"ok": True, "kind": body.kind}


@app.post("/api/director/greet")
async def director_greet(body: GreetIn):
    names = [n.strip() for n in re.split(r"[,;\n]+", body.users or "") if n.strip()]
    if not names:
        return JSONResponse({"ok": False, "error": "Sin nombres"}, status_code=400)
    names = names[:5]
    for nm in names:
        _greeted_users.add(nm.lower())
        _pending_joins[:] = [(u, ts) for (u, ts) in _pending_joins if u.lower() != nm.lower()]
    _add_log("system", f"👋 Saludo manual enviado a: {', '.join(names)}")
    await _enqueue(1, {"kind": "manual_greet", "users": names, "note": body.note[:120]})
    await _broadcast_state()
    return {"ok": True, "users": names}


@app.post("/api/director/config")
async def director_config(body: ConfigIn):
    if body.auto_idle is not None:
        STATE["auto_idle"] = bool(body.auto_idle)
    if body.auto_greet_joins is not None:
        STATE["auto_greet_joins"] = bool(body.auto_greet_joins)
    if body.active_topic:
        STATE["active_topic"] = str(body.active_topic)[:80]
    if body.bgm_enabled is not None:
        STATE["bgm_enabled"] = bool(body.bgm_enabled)
    if body.bgm_volume is not None:
        STATE["bgm_volume"] = round(max(0.0, min(1.0, float(body.bgm_volume))), 2)
    _add_log(
        "system",
        f"Config actualizada: auto_idle={STATE['auto_idle']} | auto_greet={STATE['auto_greet_joins']} | bgm={STATE['bgm_enabled']} ({int(STATE['bgm_volume']*100)}%) | tema={STATE['active_topic']}",
    )
    await _broadcast_state()
    return {
        "ok": True,
        "auto_idle": STATE["auto_idle"],
        "auto_greet_joins": STATE["auto_greet_joins"],
        "active_topic": STATE["active_topic"],
        "bgm_enabled": STATE["bgm_enabled"],
        "bgm_volume": STATE["bgm_volume"],
    }


@app.post("/api/tiktok/connect")
async def tiktok_connect(body: TikTokConnectIn):
    global _tiktok_task
    STATE["tiktok_want_connect"] = False
    if _tiktok_task and not _tiktok_task.done():
        _tiktok_task.cancel()
    _tiktok_task = asyncio.create_task(_run_tiktok_listener(body.handle))
    _add_log("system", f"Conectando a TikTok LIVE @{body.handle}...")
    await _broadcast_state()
    return {"ok": True, "handle": body.handle}


@app.post("/api/director/standby")
async def director_standby():
    global _tiktok_task, _tiktok_client, _yt_task, _yt_listener
    STATE["tiktok_want_connect"] = False
    STATE["youtube_want_connect"] = False
    if _yt_listener:
        _yt_listener.want_connect = False
    if _tiktok_task and not _tiktok_task.done():
        _tiktok_task.cancel()
    if _yt_task and not _yt_task.done():
        _yt_task.cancel()
    if _tiktok_client:
        try:
            await _tiktok_client.disconnect()
        except Exception:
            pass
    STATE["tiktok_connected"] = False
    STATE["youtube_connected"] = False
    STATE["youtube_video_id"] = ""
    STATE["bgm_enabled"] = False
    await _halt_all_activity("🛑 Todo detenido — modo espera silencioso (0 consumo).")
    return {
        "ok": True,
        "bgm_enabled": STATE["bgm_enabled"],
        "queue_size": _queue.qsize(),
        "is_speaking": STATE["is_speaking"],
    }


@app.post("/api/tiktok/disconnect")
async def tiktok_disconnect():
    global _tiktok_task, _tiktok_client
    STATE["tiktok_want_connect"] = False
    if _tiktok_task and not _tiktok_task.done():
        _tiktok_task.cancel()
    if _tiktok_client:
        try:
            await _tiktok_client.disconnect()
        except Exception:
            pass
    STATE["tiktok_connected"] = False
    if not STATE["youtube_connected"]:
        await _halt_all_activity("🛑 Desconectado — modo espera (0 consumo de IA).")
    else:
        _add_log("system", "TikTok LIVE desconectado.")
        await _broadcast_state()
    return {"ok": True}


@app.post("/api/youtube/connect")
async def youtube_connect(body: YouTubeConnectIn):
    global _yt_task, _yt_listener
    if _yt_listener:
        _yt_listener.want_connect = False
    if _yt_task and not _yt_task.done():
        _yt_task.cancel()
    _yt_task = asyncio.create_task(_start_youtube_listener(body.target))
    _add_log("system", f"📺 Buscando YouTube LIVE en {body.target}...")
    await _broadcast_state()
    return {"ok": True, "target": body.target}


@app.post("/api/youtube/disconnect")
async def youtube_disconnect():
    global _yt_task, _yt_listener
    STATE["youtube_want_connect"] = False
    if _yt_listener:
        _yt_listener.want_connect = False
    if _yt_task and not _yt_task.done():
        _yt_task.cancel()
    STATE["youtube_connected"] = False
    STATE["youtube_video_id"] = ""
    if not STATE["tiktok_connected"]:
        await _halt_all_activity("🛑 Desconectado — modo espera (0 consumo de IA).")
    else:
        _add_log("system", "📺 YouTube LIVE desconectado.")
        await _broadcast_state()
    return {"ok": True}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    role = (ws.query_params.get("role") or "stage").strip().lower()
    _clients.add(ws)
    _client_meta[ws] = {"role": role, "ts": time.time()}
    await _broadcast_state()
    try:
        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
                if data.get("type") == "speech_done":
                    sid = data.get("speech_id")
                    if not sid or sid == STATE.get("active_speech_id"):
                        _speech_done_event.set()
            except Exception:
                pass
    except WebSocketDisconnect:
        _clients.discard(ws)
        _client_meta.pop(ws, None)
        await _broadcast_state()
    except Exception:
        _clients.discard(ws)
        _client_meta.pop(ws, None)
