"""Suite de Auditoría Completa (11 tests locales) — El Arquitecto v2.1."""

from __future__ import annotations

import asyncio
import json
import py_compile
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

RESULTS: list[tuple[int, str, bool, str]] = []


def record(num: int, name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((num, name, ok, detail))
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] Test {num:02d} — {name}: {detail}", flush=True)


def test_01_compile() -> None:
    files = ["architect_brain.py", "visual_director.py", "youtube_live.py", "server.py", "cloud_live_runner.py", "generate_realms_wan.py"]
    for f in files:
        py_compile.compile(str(ROOT / f), doraise=True)
    record(1, "py_compile all modules", True, f"{len(files)} archivos compilados OK")


def test_02_first_name() -> None:
    from architect_brain import _first_name
    cases = [
        ("@DavidOrtiz-u5y", "David"),
        ("@Maria_Lopez99", "Maria"),
        ("@carlos2026", "carlos"),
        ("@x12345", "amigo"),
        ("Ramon Chauran", "Ramon"),
        ("@Sofía.Gomez", "Sofía"),
        ("edwin_ortega_777", "edwin"),
        ("@JuanPerezXYZ", "Juan"),
        ("@u5y99z", "amigo"),
        ("   ", "amigo"),
        ("@soy_juan", "juan"),
        ("@el_profe_2025", "profe"),
    ]
    bad = []
    for raw, expected in cases:
        got = _first_name(raw, "amigo")
        if got != expected:
            bad.append(f"{raw!r}->{got!r} (esperado {expected!r})")
    record(2, "_first_name parser (10 handles)", not bad, "10/10 exactos" if not bad else "; ".join(bad))


def test_03_pure_greetings() -> None:
    from architect_brain import ArchitectBrain, _PURE_GREETING_RE
    b = ArchitectBrain()
    before = b.daily_calls
    outs = []
    greet_cases = [
        ("@DavidOrtiz-u5y", "ola"),
        ("@Maria_Lopez99", "hola arquitecto"),
        ("Carlos", "buenas noches"),
        ("Ana", "saludos desde Colombia"),
        ("Luis", "hey"),
    ]
    for u, msg in greet_cases:
        ans = b.reply_to_chat(u, msg, "Modo Omnisciente")
        outs.append((u, ans))
    used = b.daily_calls - before
    bad_gal = any("dos billones de galaxias" in a.lower() for _, a in outs)
    threads_ok = all(len(b._user_threads.get(u.lower().strip(), [])) == 2 for u, _ in outs)
    name_ok = ("David" in outs[0][1]) and ("DavidOrtiz" not in outs[0][1]) and ("u5y" not in outs[0][1])
    place_ok = ("colombia" in outs[3][1].lower()) and ("ana" in outs[3][1].lower())
    warm_ok = all(any(w in a.lower() for w in ("hola", "salud", "buenas", "bienvenido", "gusto", "recibirte")) for _, a in outs)
    not_swallowed = not _PURE_GREETING_RE.match("hola arquitecto, ¿qué hay en la antártida?")
    ok = (used == 0) and (not bad_gal) and threads_ok and name_ok and place_ok and warm_ok and not_swallowed
    record(3, "Pure greetings + place + no swallow (0 tokens)", ok, f"tokens={used}, place={place_ok}, warm={warm_ok}, not_swallowed={not_swallowed}, sample={outs[3][1]!r}")


def test_04_multiturn_followup() -> None:
    from architect_brain import ArchitectBrain
    b = ArchitectBrain()
    r1 = b.reply_to_chat("@DavidOrtiz-u5y", "ola", "Modo Omnisciente")
    r2 = b.reply_to_chat("@DavidOrtiz-u5y", "¿qué pasa dentro de un agujero negro?", "Modo Omnisciente")
    r3 = b.reply_to_chat("@DavidOrtiz-u5y", "¿y cómo afecta eso al tiempo?", "Modo Omnisciente")
    no_regreet = not r3.lower().startswith(("hola", "saludos", "bienvenido", "buenas"))
    on_topic = any(k in r3.lower() for k in ("tiempo", "gravedad", "lento", "relativ", "horizonte", "reloj", "espacio"))
    clean_name = ("u5y" not in r2.lower()) and ("davidortiz" not in r2.lower())
    ok = no_regreet and on_topic and clean_name
    record(4, "Multi-turn follow-up after greeting", ok, f"r2={r2[:70]!r} | r3={r3[:70]!r}")


def test_05_isolated_threads() -> None:
    from architect_brain import ArchitectBrain
    b = ArchitectBrain()
    d1 = b.reply_to_chat("David", "explícame qué es un agujero negro en pocas palabras", "Modo Omnisciente")
    a1 = b.reply_to_chat("Ana", "¿quién construyó las pirámides de Egipto?", "Modo Omnisciente")
    d2 = b.reply_to_chat("David", "¿y una estrella puede convertirse en uno?", "Modo Omnisciente")
    a2 = b.reply_to_chat("Ana", "¿cuánto tardaron en terminarlas?", "Modo Omnisciente")
    d_ok = any(k in d2.lower() for k in ("estrella", "agujero", "masiv", "colaps", "supernova", "sol", "gravedad"))
    a_ok = any(k in a2.lower() for k in ("año", "décad", "decad", "siglo", "pirámide", "piramide", "giza", "keops", "trabaj", "veinte", "20"))
    no_bleed = ("pirámide" not in d2.lower() and "egipto" not in d2.lower()) and ("agujero negro" not in a2.lower())
    ok = d_ok and a_ok and no_bleed
    record(5, "Isolated 2-user interleaved threads", ok, f"d2={d2[:65]!r} | a2={a2[:65]!r}")


def test_06_anti_repeat_idle_deck() -> None:
    from architect_brain import ArchitectBrain
    b = ArchitectBrain()
    heads = []
    speeches = []
    for _ in range(6):
        seg = b.generate_idle_segment("Modo Omnisciente", "", heads)
        heads.append(seg["headline"])
        speeches.append(seg["speech"])
    unique = len(set(heads))
    has_cliche = any("dos billones de galaxias" in s.lower() for s in speeches)
    ok = (unique == 6) and (not has_cliche)
    record(6, "Anti-repeat idle deck (6 consecutive)", ok, f"unique={unique}/6, heads={heads}, cliche={has_cliche}")


def test_07_server_rhythm_and_hold() -> None:
    import server
    ok_consts = (server.IDLE_STORY_SEC == 5.5) and (server.CHAT_CONVERSATION_HOLD_SEC == 45.0)
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    has_hold_update = "_last_chat_activity = time.time()" in src
    has_preempt = "Reto en espera pospuesto" in src and "Reto recién generado descartado" in src
    ok = ok_consts and has_hold_update and has_preempt
    record(7, "Server rhythm, chat hold & preemption", ok, f"IDLE={server.IDLE_STORY_SEC} HOLD={server.CHAT_CONVERSATION_HOLD_SEC} hold_upd={has_hold_update} preempt={has_preempt}")


def test_08_visual_director() -> None:
    from visual_director import fetch_topic_visual
    v1 = fetch_topic_visual("agujero negro en el cosmos", "AGUJERO NEGRO")
    v2 = fetch_topic_visual("pirámides de Egipto antiguas", "EGIPTO ANTIGUO")
    ok = bool(v1 and v1.get("url") and v2 and v2.get("url"))
    record(8, "Visual Director live Pexels/Pixabay", ok, f"v1={v1['kind'] if v1 else None}/{v1['label'] if v1 else None} | v2={v2['kind'] if v2 else None}/{v2['label'] if v2 else None}")


def test_09_thanos_voice() -> None:
    from architect_brain import synthesize_architect_voice
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "test_thanos.mp3"
        _, dur = asyncio.run(synthesize_architect_voice("Hola David. Te escucho en directo desde el archivo cósmico.", out))
        size = out.stat().st_size if out.is_file() else 0
        ok = (size > 10_000) and (dur > 2.0)
        record(9, "Thanos baritone voice synthesis", ok, f"size={size}B dur={dur}s")


def test_10_youtube_oauth_strict() -> None:
    import youtube_live
    yt = youtube_live._load_yt_service()
    res = yt.liveBroadcasts().list(part="id,snippet,status", broadcastStatus="active").execute()
    items = res.get("items", [])
    vid = youtube_live.resolve_live_video_id("@MONOPOLIOCERO")
    if items:
        active_id = items[0].get("id")
        ok = (vid == active_id)
        record(10, "YouTube OAuth active + live detect check", ok, f"active_count={len(items)} live_vid={vid!r}")
    else:
        ok = isinstance(items, list) and (vid is None)
        record(10, "YouTube OAuth active + strict offline check", ok, f"active_count=0 offline_vid={vid!r}")


def test_11_xss_and_notranslate() -> None:
    import re
    stage = (ROOT / "web" / "stage.html").read_text(encoding="utf-8")
    control = (ROOT / "web" / "control.html").read_text(encoding="utf-8")
    xss_ok = (".innerHTML" not in stage) and (".innerHTML" not in control)
    nt_ok = ('content="notranslate"' in stage) and ('translate="no"' in stage)
    rh_ok = "reply-highlight" in stage and "RESPONDIENDO A" in stage
    subs_hidden = "display: none !important;" in stage and "#subtitle-box" in stage
    warp_ok = ("realm_warp" in stage) and ("vid-realm-a" in stage) and ("realm-pill" in stage)
    ids = set(re.findall(r'id="([^"]+)"', stage))
    used = set(re.findall(r"""getElementById\(["']([^"']+)["']\)""", stage))
    missing = sorted(used - ids)
    ok = xss_ok and nt_ok and rh_ok and subs_hidden and warp_ok and not missing
    record(11, "Stage DOM + XSS + no-subs + realm_warp", ok, f"xss={xss_ok} nt={nt_ok} subs_hidden={subs_hidden} warp={warp_ok} missing={missing}")


def test_13_realms_assets_and_detection() -> None:
    import server
    checks = [
        ("pirámides de Egipto y Giza", "egypt"),
        ("¿qué hay dentro de un agujero negro?", "cosmos"),
        ("el misterio del océano y la Atlántida", "atlantis"),
        ("base secreta en la Antártida", "antarctica"),
        ("viaje en el tiempo y física cuántica", "future"),
    ]
    bad = [f"{q}->{server.detect_realm_for_text(q)}!={exp}" for q, exp in checks if server.detect_realm_for_text(q) != exp]
    rdir = ROOT / "web" / "assets" / "realms"
    missing_assets = []
    for rid in ("egypt", "cosmos", "atlantis", "antarctica", "future"):
        if not (rdir / f"realm_{rid}.jpg").is_file():
            missing_assets.append(f"realm_{rid}.jpg")
        mp4 = rdir / f"realm_{rid}.mp4"
        if not mp4.is_file() or mp4.stat().st_size < 10_000:
            missing_assets.append(f"realm_{rid}.mp4")
    ok = (not bad) and (not missing_assets)
    record(13, "Time-Space realms detection + 5 MP4/JPG assets", ok, f"bad={bad} missing={missing_assets}")


def test_12_viral_mystery_persona() -> None:
    from architect_brain import ArchitectBrain
    b = ArchitectBrain()
    q_who = b.reply_to_chat("Carlos", "¿quién eres?", "Modo Omnisciente")
    q_ant = b.reply_to_chat("Ramon", "¿qué hay en la Antártida?", "Modo Omnisciente")
    q_flat = b.reply_to_chat("Sofía", "¿el planeta es plano?", "Modo Omnisciente")

    broken_words = ("soy una ia", "soy un bot", "modelo de lenguaje", "inteligencia artificial entrenada", "soy un programa", "asistente virtual")
    who_ok = (not any(w in q_who.lower() for w in broken_words)) and ("?" in q_who) and ("carlos" in q_who.lower())
    ant_ok = ("?" in q_ant) and len(q_ant.split()) >= 15 and ("ramon" in q_ant.lower())
    flat_ok = ("?" in q_flat) and ("eso es falso" not in q_flat.lower()) and len(q_flat.split()) >= 15 and (("sofía" in q_flat.lower()) or ("sofia" in q_flat.lower()))
    ok = who_ok and ant_ok and flat_ok
    record(
        12,
        "Viral mystery persona (who/Antarctica/flat Earth)",
        ok,
        f"who_ok={who_ok} ant_ok={ant_ok} flat_ok={flat_ok}\n  WHO: {q_who}\n  ANT: {q_ant}\n  FLAT: {q_flat}",
    )


def test_14_vigil_mode_zero_tokens() -> None:
    from architect_brain import ArchitectBrain, FALLBACK_IDLE
    import server
    headlines = [s["headline"] for s in FALLBACK_IDLE]
    unique_total = len(set(headlines))
    bank_ok = (len(FALLBACK_IDLE) >= 45) and (unique_total == len(FALLBACK_IDLE))

    b = ArchitectBrain()
    before = b.daily_calls
    seen = []
    for _ in range(10):
        seg = b.generate_idle_segment("Modo Omnisciente", "", seen, use_ai=False)
        seen.append(seg["headline"])
    used = b.daily_calls - before
    unique_10 = len(set(seen)) == 10

    now = time.time()
    old_v = server.STATE["viewer_count"]
    old_chat = server._last_chat_activity
    old_aud = server._last_audience_seen_ts
    try:
        server.STATE["viewer_count"] = 0
        server._last_chat_activity = now - 999.0
        server._last_audience_seen_ts = now - 999.0
        empty_is_vigil = (not server._has_live_audience(now))

        server.STATE["viewer_count"] = 1
        viewer_wakes = server._has_live_audience(now)

        server.STATE["viewer_count"] = 0
        server._last_chat_activity = now - 5.0
        chat_wakes = server._has_live_audience(now)
    finally:
        server.STATE["viewer_count"] = old_v
        server._last_chat_activity = old_chat
        server._last_audience_seen_ts = old_aud

    ok = bank_ok and (used == 0) and unique_10 and empty_is_vigil and viewer_wakes and chat_wakes
    record(
        14,
        "Vigil mode (45+ unique bank, 0 Gemini tokens, instant wake)",
        ok,
        f"bank={len(FALLBACK_IDLE)} uniq={unique_total} tokens={used} uniq10={unique_10} empty_vigil={empty_is_vigil} viewer_wakes={viewer_wakes} chat_wakes={chat_wakes}",
    )


def test_15_presence_nudge_and_departure() -> None:
    from architect_brain import ArchitectBrain
    import asyncio, server
    b = ArchitectBrain()
    before = b.daily_calls
    n1 = b.reply_to_quiet_user_nudge("Juan")
    s1 = b.reply_to_silent_viewers(1)
    s3 = b.reply_to_silent_viewers(3)
    d_named = b.reply_to_user_departed("Juan")
    d_anon = b.reply_to_user_departed("")
    used = b.daily_calls - before
    text_ok = (
        used == 0
        and "juan" in n1.lower()
        and "3" in s3
        and "juan" in d_named.lower()
        and len(s1) > 20
        and len(d_anon) > 20
    )

    now = time.time()
    server._active_presence.clear()
    server._last_depart_roast_ts = 0.0
    server._clients.add(object())  # type: ignore
    queued_items = []
    while not server._queue.empty():
        server._queue.get_nowait()
        server._queue.task_done()
    server._active_presence["juan"] = {"name": "Juan", "last_seen": now - 90.0, "nudged": False, "source": "chat"}
    server._active_presence["viejo"] = {"name": "Viejo", "last_seen": now - 250.0, "nudged": False, "source": "chat"}
    server.STATE["viewer_count"] = 3
    asyncio.run(server._handle_viewer_count_change(3, 2))
    while not server._queue.empty():
        _, _, it = server._queue.get_nowait()
        server._queue.task_done()
        queued_items.append(it)
    popped_juan = "juan" not in server._active_presence
    pruned_viejo = "viejo" not in server._active_presence
    named_roast = bool(queued_items) and ("juan" in queued_items[0]["text"].lower())

    server._active_presence["ana"] = {"name": "Ana", "last_seen": now - 10.0, "nudged": False, "source": "chat"}
    asyncio.run(server._handle_viewer_count_change(1, 0))
    cleared_on_empty = (len(server._active_presence) == 0) and server._queue.empty()
    server._clients.clear()

    ok = text_ok and popped_juan and pruned_viejo and named_roast and cleared_on_empty
    record(
        15,
        "Presence nudge + conspiratorial departure (0 tokens)",
        ok,
        f"tokens={used} popped={popped_juan} pruned={pruned_viejo} roast={named_roast} empty_clr={cleared_on_empty} | sample={d_named[:75]!r}",
    )


def main() -> int:
    tests = [
        test_01_compile,
        test_02_first_name,
        test_03_pure_greetings,
        test_04_multiturn_followup,
        test_05_isolated_threads,
        test_06_anti_repeat_idle_deck,
        test_07_server_rhythm_and_hold,
        test_08_visual_director,
        test_09_thanos_voice,
        test_10_youtube_oauth_strict,
        test_11_xss_and_notranslate,
        test_12_viral_mystery_persona,
        test_13_realms_assets_and_detection,
        test_14_vigil_mode_zero_tokens,
        test_15_presence_nudge_and_departure,
    ]
    for fn in tests:
        try:
            fn()
        except Exception as exc:
            record(tests.index(fn) + 1, fn.__name__, False, f"EXC: {exc}")
    passed = sum(1 for _, _, ok, _ in RESULTS if ok)
    print(f"\nSUMMARY: {passed}/{len(RESULTS)} PASSED")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
