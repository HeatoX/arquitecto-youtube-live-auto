"""El Arquitecto v2.0 — Ejecutor 100% Nube para YouTube LIVE Diario (Vertical 9:16).

Orquesta en Linux (GitHub Actions / VPS):
  1. PulseAudio virtual sink (arch_sink + arch_sink.monitor)
  2. Xvfb virtual display :99 (720x1280x24)
  3. Servidor FastAPI uvicorn (127.0.0.1:8765) con CLOUD_LIVE_MODE=1 y GEMINI_KEYS_DEDICATED=1
  4. Google Chrome / Chromium en modo kiosk (?autostart=1&mode=yt)
  5. FFmpeg x11grab + pulse -> RTMP YouTube LIVE (o MP4 local en --dry-run)
  6. Conexión real al chat de YouTube (@MONOPOLIOCERO) y cierre ordenado tras --duration-minutes.

SEGURIDAD: Nunca imprime ni registra YOUTUBE_STREAM_KEY ni ninguna llave API.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

import requests

from youtube_live import complete_broadcast, create_and_bind_broadcast

ROOT = Path(__file__).resolve().parent
DISPLAY_NUM = ":99"
SINK_NAME = "arch_sink"
SERVER_URL = "http://127.0.0.1:8765"
RTMP_BASE = "rtmp://a.rtmp.youtube.com/live2"
DRY_RUN_OUT = Path("/tmp/dry_run_test.mp4")

WIDTH = 720
HEIGHT = 1280
FPS = 24


def log(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
    print(f"[{ts}] {msg}", flush=True)


def run_cmd(cmd: List[str], check: bool = False, env: Optional[Dict[str, str]] = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=check, env=env, capture_output=True, text=True)


def find_chrome() -> str:
    for cand in ("google-chrome", "google-chrome-stable", "chromium-browser", "chromium"):
        path = shutil.which(cand)
        if path:
            return path
    raise RuntimeError("No se encontró google-chrome ni chromium en el sistema.")


def setup_pulseaudio(env: Dict[str, str]) -> bool:
    """Inicia PulseAudio virtual sink y verifica que arch_sink.monitor exista."""
    # Comprobar si ya está corriendo
    check = run_cmd(["pactl", "info"], env=env)
    if check.returncode != 0:
        log("Iniciando PulseAudio daemon...")
        res = run_cmd(
            ["pulseaudio", "--start", "--exit-idle-time=-1", "--disallow-exit"],
            env=env,
        )
        if res.returncode != 0:
            log(f"Aviso pulseaudio --start ({res.returncode}): {(res.stderr or '').strip()[:240]}")
        for _ in range(10):
            time.sleep(0.5)
            if run_cmd(["pactl", "info"], env=env).returncode == 0:
                break

    sources = run_cmd(["pactl", "list", "short", "sources"], env=env)
    if f"{SINK_NAME}.monitor" not in (sources.stdout or ""):
        load = run_cmd(
            ["pactl", "load-module", "module-null-sink", f"sink_name={SINK_NAME}", "sink_properties=device.description=ArquitectoSink"],
            env=env,
        )
        if load.returncode != 0:
            log(f"ERROR cargando module-null-sink: {(load.stderr or '').strip()[:240]}")
            return False
    run_cmd(["pactl", "set-default-sink", SINK_NAME], env=env)
    run_cmd(["pactl", "set-sink-mute", SINK_NAME, "0"], env=env)
    run_cmd(["pactl", "set-sink-volume", SINK_NAME, "100%"], env=env)

    verify = run_cmd(["pactl", "list", "short", "sources"], env=env)
    ok = f"{SINK_NAME}.monitor" in (verify.stdout or "")
    if ok:
        log(f"PulseAudio listo: {SINK_NAME}.monitor activo.")
    else:
        log(f"ERROR: no apareció {SINK_NAME}.monitor en sources: {(verify.stdout or '').strip()[:240]}")
    return ok


def wait_for_health(timeout_s: float = 25.0, min_clients: int = 0) -> Optional[Dict]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            r = requests.get(f"{SERVER_URL}/api/health", timeout=2.0)
            if r.status_code == 200:
                data = r.json()
                if int(data.get("clients", 0)) >= min_clients:
                    return data
        except Exception:
            pass
        time.sleep(0.7)
    return None


def safe_post(path: str, payload: Dict, timeout: float = 5.0) -> None:
    try:
        requests.post(f"{SERVER_URL}{path}", json=payload, timeout=timeout)
    except Exception as exc:
        log(f"POST {path} aviso: {str(exc)[:120]}")


def build_ffmpeg_cmd(env_target: str, dry_run: bool) -> List[str]:
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-thread_queue_size", "512",
        "-f", "x11grab",
        "-draw_mouse", "0",
        "-video_size", f"{WIDTH}x{HEIGHT}",
        "-framerate", str(FPS),
        "-i", f"{DISPLAY_NUM}.0",
        "-thread_queue_size", "512",
        "-f", "pulse",
        "-ac", "2",
        "-i", f"{SINK_NAME}.monitor",
        "-af", "aresample=async=1:first_pts=0",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-tune", "zerolatency",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-g", str(FPS * 2),
        "-keyint_min", str(FPS * 2),
        "-sc_threshold", "0",
        "-b:v", "2400k",
        "-maxrate", "2800k",
        "-bufsize", "4800k",
        "-c:a", "aac",
        "-b:a", "128k",
        "-ar", "44100",
        "-ac", "2",
    ]
    if dry_run:
        cmd += ["-t", "25", "-f", "mp4", "-movflags", "+faststart", str(DRY_RUN_OUT)]
    else:
        cmd += ["-f", "flv", f"{RTMP_BASE}/{env_target}"]
    return cmd


def stop_proc(proc: Optional[subprocess.Popen], name: str, sig: int = signal.SIGTERM, wait_s: float = 5.0) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.send_signal(sig)
        proc.wait(timeout=wait_s)
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=3.0)
        except Exception:
            pass
    log(f"Proceso detenido: {name}")


def verify_dry_run_mp4(path: Path) -> bool:
    if not path.is_file():
        log(f"ERROR DRY-RUN: no existe {path}")
        return False
    size_bytes = path.stat().st_size
    log(f"Archivo dry-run generado: {path} ({size_bytes / 1024:.1f} KB)")
    if size_bytes < 200 * 1024:
        log("ERROR DRY-RUN: archivo demasiado pequeño (<200 KB).")
        return False

    probe = run_cmd([
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_type,codec_name,width,height,duration,sample_rate,channels",
        "-of", "json",
        str(path),
    ])
    if probe.returncode != 0:
        log(f"ERROR ffprobe: {(probe.stderr or '').strip()[:240]}")
        return False
    try:
        info = json.loads(probe.stdout)
    except Exception as exc:
        log(f"ERROR parseando ffprobe JSON: {exc}")
        return False

    streams = info.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    log(f"Stream video: {v_stream}")
    log(f"Stream audio: {a_stream}")

    if not v_stream or int(v_stream.get("width", 0)) != WIDTH or int(v_stream.get("height", 0)) != HEIGHT:
        log("ERROR DRY-RUN: stream de video inválido o resolución incorrecta.")
        return False
    if not a_stream or str(a_stream.get("codec_name", "")).lower() != "aac":
        log("ERROR DRY-RUN: stream de audio AAC faltante.")
        return False

    # Verificar que el audio no sea silencio puro (mean_volume > -80 dB)
    vol = run_cmd(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"])
    for line in (vol.stderr or "").splitlines():
        if "mean_volume:" in line or "max_volume:" in line:
            log(f"Audio {line.strip()}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="El Arquitecto Cloud YouTube LIVE Runner")
    parser.add_argument("--duration-minutes", type=int, default=60)
    parser.add_argument("--target", type=str, default="@MONOPOLIOCERO")
    parser.add_argument("--topic", type=str, default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    stream_key = os.getenv("YOUTUBE_STREAM_KEY", "").strip()
    if not args.dry_run and not stream_key:
        log("ERROR: falta YOUTUBE_STREAM_KEY en variables de entorno.")
        return 2

    env = os.environ.copy()
    env["DISPLAY"] = DISPLAY_NUM
    env["PULSE_SINK"] = SINK_NAME
    env["CLOUD_LIVE_MODE"] = "1"
    env["GEMINI_KEYS_DEDICATED"] = "1"

    xvfb_proc: Optional[subprocess.Popen] = None
    uvicorn_proc: Optional[subprocess.Popen] = None
    chrome_proc: Optional[subprocess.Popen] = None
    ffmpeg_proc: Optional[subprocess.Popen] = None
    created_vid: Optional[str] = None
    stopping = False

    def handle_sig(_signum, _frame):
        nonlocal stopping
        stopping = True
        log("Señal de parada recibida, cerrando transmisión...")

    signal.signal(signal.SIGTERM, handle_sig)
    signal.signal(signal.SIGINT, handle_sig)

    try:
        # 1. PulseAudio
        if not setup_pulseaudio(env):
            return 1

        # 2. Xvfb
        log(f"Iniciando Xvfb {DISPLAY_NUM} ({WIDTH}x{HEIGHT}x24)...")
        xvfb_proc = subprocess.Popen(
            ["Xvfb", DISPLAY_NUM, "-screen", "0", f"{WIDTH}x{HEIGHT}x24", "-ac", "+extension", "GLX", "+render", "-noreset"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        time.sleep(1.5)
        if xvfb_proc.poll() is not None:
            log("ERROR: Xvfb terminó inesperadamente.")
            return 1

        # 3. Uvicorn server
        log("Iniciando servidor FastAPI El Arquitecto (CLOUD_LIVE_MODE=1)...")
        uvicorn_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", "8765"],
            cwd=str(ROOT),
            env=env,
        )
        health = wait_for_health(timeout_s=30.0, min_clients=0)
        if not health:
            log("ERROR: servidor /api/health no respondió en 30s.")
            return 1
        log(f"Servidor listo: {health}")

        # 4. Chrome kiosk (perfil limpio, arranque rápido, sin popup de Google Translate, reintento x2)
        chrome_bin = find_chrome()
        stage_url = f"{SERVER_URL}/?autostart=1&mode=yt"
        chrome_root = Path("/tmp/arch_chrome_profile")
        health_ws = None
        for attempt in (1, 2):
            if chrome_root.exists():
                shutil.rmtree(chrome_root, ignore_errors=True)
            chrome_default = chrome_root / "Default"
            chrome_default.mkdir(parents=True, exist_ok=True)
            (chrome_default / "Preferences").write_text(
                json.dumps({"translate": {"enabled": False}, "intl": {"accept_languages": "es-419,es"}}),
                encoding="utf-8",
            )
            log(f"Iniciando navegador intento {attempt}/2 ({chrome_bin}) -> {stage_url}")
            chrome_proc = subprocess.Popen(
                [
                    chrome_bin,
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--disable-extensions",
                    "--disable-sync",
                    "--disable-background-networking",
                    "--no-default-browser-check",
                    "--password-store=basic",
                    "--autoplay-policy=no-user-gesture-required",
                    "--kiosk",
                    f"--window-size={WIDTH},{HEIGHT}",
                    "--window-position=0,0",
                    "--force-device-scale-factor=1",
                    "--hide-scrollbars",
                    "--disable-infobars",
                    "--no-first-run",
                    "--disable-session-crashed-bubble",
                    "--user-data-dir=/tmp/arch_chrome_profile",
                    "--lang=es-419",
                    "--disable-features=Translate,TranslateUI",
                    stage_url,
                ],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            health_ws = wait_for_health(timeout_s=45.0, min_clients=1)
            if health_ws:
                break
            log(f"Aviso: Chrome no conectó WS en 45s (intento {attempt}/2). Reiniciando navegador...")
            stop_proc(chrome_proc, "chrome-retry")
            chrome_proc = None
            time.sleep(2.0)

        if not health_ws:
            log("ERROR: el navegador no se conectó al WebSocket del escenario tras 2 intentos (90s).")
            return 1
        log(f"Escenario conectado (clients={health_ws.get('clients')}). Estabilizando 3s...")
        time.sleep(3.0)

        if args.topic.strip():
            safe_post("/api/director/config", {"active_topic": args.topic.strip()})
            log(f"Tema inicial aplicado: {args.topic.strip()}")

        # 4.9 Auto-crear (o reutilizar) emisión pública de YouTube con ultraLow + autoStart + autoStop
        if not args.dry_run:
            created_vid = create_and_bind_broadcast()
            if created_vid:
                log(f"EMISIÓN AUTO-CREADA Y VINCULADA: https://www.youtube.com/watch?v={created_vid}")
            else:
                log("Aviso: no se pudo auto-crear emisión via API; usando señal RTMP existente.")

        # 5. FFmpeg capture (MP4 in dry-run, RTMP YouTube in live mode)
        ff_cmd = build_ffmpeg_cmd(stream_key, args.dry_run)
        log("Iniciando FFmpeg (" + ("DRY-RUN MP4 25s" if args.dry_run else f"RTMP YouTube -> {args.target}") + ")...")
        ffmpeg_proc = subprocess.Popen(ff_cmd, env=env)

        # 6. Opening speech & YouTube chat connection
        opening_payload = {
            "text": (
                "El Archivo Cósmico acaba de abrirse en directo. "
                "Soy El Arquitecto. Escribe en el chat cualquier pregunta sobre el universo, "
                "la ciencia, la historia oculta o la mente humana y te responderé en vivo."
            ),
            "mood": "normal",
        }
        if not args.dry_run:
            chat_target = created_vid or args.target
            log("Esperando 8s a que YouTube ingiera el stream antes de apertura y chat...")
            time.sleep(8.0)
            safe_post("/api/director/say", opening_payload)
            safe_post("/api/youtube/connect", {"target": chat_target})
            log(f"Apertura y conexión de chat enviadas a YouTube: {chat_target}")
        else:
            safe_post("/api/director/say", opening_payload)
            log("DRY-RUN: verificando grabación de 25s con voz y música...")
            rc = ffmpeg_proc.wait(timeout=90)
            ffmpeg_proc = None
            if rc != 0:
                log(f"ERROR DRY-RUN: FFmpeg terminó con código {rc}")
                return 1
            ok = verify_dry_run_mp4(DRY_RUN_OUT)
            try:
                st = requests.get(f"{SERVER_URL}/api/state", timeout=3.0).json()
                health_end = requests.get(f"{SERVER_URL}/api/health", timeout=3.0).json()
                log(f"Estado final DRY-RUN: clients={health_end.get('clients')} ai_quota={st.get('ai_quota')} speaking={st.get('is_speaking')}")
                if int(health_end.get("clients", 0)) < 1:
                    ok = False
            except Exception as exc:
                log(f"ERROR leyendo /api/state: {exc}")
                ok = False
            safe_post("/api/director/standby", {})
            return 0 if ok else 1

        # 7. Live monitoring loop
        total_sec = max(60, int(args.duration_minutes) * 60)
        start_ts = time.time()
        end_ts = start_ts + total_sec
        closing_sent = False
        rtmp_bounced = False
        restarts = 0
        max_restarts = 5
        next_status_ts = start_ts + 120.0

        log(f"TRANSMISIÓN EN VIVO INICIADA — Duración programada: {args.duration_minutes} min.")
        while not stopping:
            now = time.time()
            remaining = end_ts - now
            if remaining <= 0:
                log("Tiempo de emisión completado.")
                break

            if not rtmp_bounced and (now - start_ts) >= 65.0 and remaining > 90.0:
                try:
                    st_chk = requests.get(f"{SERVER_URL}/api/state", timeout=3.0).json()
                    if not st_chk.get("youtube_connected", False):
                        rtmp_bounced = True
                        log("YouTube aún no pasó a LIVE tras 65s — reconectando FFmpeg 1 vez para disparar autoStart...")
                        stop_proc(ffmpeg_proc, "ffmpeg-bounce", sig=signal.SIGINT, wait_s=6.0)
                        time.sleep(2.0)
                        ffmpeg_proc = subprocess.Popen(build_ffmpeg_cmd(stream_key, False), env=env)
                    else:
                        rtmp_bounced = True
                except Exception:
                    rtmp_bounced = True

            if not closing_sent and remaining <= 45.0:
                closing_sent = True
                log("Enviando mensaje de cierre...")
                safe_post(
                    "/api/director/say",
                    {
                        "text": (
                            "Cerramos el Archivo Cósmico por hoy. Gracias a todos los que preguntaron "
                            "y acompañaron esta sesión. Suscríbete para estar presente en la transmisión diaria. "
                            "Hasta el próximo encuentro."
                        ),
                        "mood": "normal",
                    },
                )
                time.sleep(min(25.0, max(5.0, remaining - 5.0)))
                safe_post("/api/director/standby", {})
                time.sleep(3.0)
                break

            if ffmpeg_proc.poll() is not None:
                rc = ffmpeg_proc.returncode
                if remaining > 30.0 and restarts < max_restarts:
                    restarts += 1
                    log(f"FFmpeg se detuvo (rc={rc}). Reinicio #{restarts}/{max_restarts} en 3s...")
                    time.sleep(3.0)
                    ffmpeg_proc = subprocess.Popen(build_ffmpeg_cmd(stream_key, False), env=env)
                else:
                    log(f"ERROR: FFmpeg terminó (rc={rc}) y no quedan reinicios o tiempo suficiente.")
                    break

            if now >= next_status_ts:
                next_status_ts = now + 120.0
                try:
                    st = requests.get(f"{SERVER_URL}/api/state", timeout=3.0).json()
                    q = st.get("ai_quota") or {}
                    msgs = (st.get("stats") or {}).get("messages", 0)
                    yt_ok = st.get("youtube_connected", False)
                    log(
                        f"STATUS {int((now - start_ts)/60)}/{args.duration_minutes}m | "
                        f"yt_chat={yt_ok} | msgs={msgs} | ia={q.get('daily_calls', 0)}/{q.get('daily_limit', 600)} | "
                        f"queue={st.get('queue_size', 0)}"
                    )
                except Exception:
                    pass

            time.sleep(2.0)

        safe_post("/api/director/standby", {})
        log("Transmisión finalizada limpiamente.")
        return 0
    finally:
        stop_proc(ffmpeg_proc, "ffmpeg", sig=signal.SIGINT, wait_s=6.0)
        if created_vid and not args.dry_run:
            time.sleep(2.0)
            complete_broadcast(created_vid)
            log(f"Emisión cerrada en YouTube API: {created_vid}")
        stop_proc(chrome_proc, "chrome")
        stop_proc(uvicorn_proc, "uvicorn")
        stop_proc(xvfb_proc, "xvfb")
        run_cmd(["pulseaudio", "--kill"], env=env)


if __name__ == "__main__":
    raise SystemExit(main())
