"""Genera las animaciones Wan 2.2 ZeroGPU en bucle perfecto (ping-pong) para los 5 reinos temporales de El Arquitecto.

Reutiliza el pool de tokens Hugging Face de ZukuBum Kids (`core.hf_pool`) sin imprimir ni copiar ningún token.
Si algún reino falla en todos los Spaces Wan 2.2, usa un respaldo de movimiento cinemático suave en FFmpeg (8s 24fps).
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent
REALMS_DIR = ROOT / "web" / "assets" / "realms"
REALMS_DIR.mkdir(parents=True, exist_ok=True)

ZUKUBUM_BOT_DIR = Path(
    r"C:\Users\PABLO\Desktop\IMPERIO_AUTOMATIZADO\01_YOUTUBE_PROYECTO_1_ES\03_ZukuBum_Kids\05_PANEL_BOT"
)
if str(ZUKUBUM_BOT_DIR) not in sys.path:
    sys.path.insert(0, str(ZUKUBUM_BOT_DIR))

from gradio_client import handle_file  # type: ignore
from core import hf_pool  # type: ignore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("RealmsWan")

WAN_SPACES = (
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "r3gm/wan2-2-fp8da-aoti-preview",
    "r3gm/wan2-2-fp8da-aoti-preview2",
    "multimodalart/wan2-1-fast",
)

NEG_PROMPT = (
    "human face, eyes, skull, mouth, extra hands, extra fingers, deformed anatomy, "
    "text, watermark, logo, subtitles, abrupt cut, shaky camera, cartoon, low quality, blurry"
)

REALM_SPECS: List[Dict[str, str]] = [
    {
        "id": "egypt",
        "prompt": (
            "Hyper-photorealistic dark cinema animation. The hooded cosmic figure on the black basalt throne "
            "breathes slowly, dark slate-blue cloak swaying gently, gloved hands hovering subtly over the open "
            "glowing golden book while golden stardust rises smoothly from his dark cosmic chest. In the background, "
            "the golden-cyan solar eclipse above the Great Pyramids of Giza shimmers slowly and warm desert embers "
            "drift upward through the starry twilight air. Locked tripod camera, subtle parallax depth, IMAX realism."
        ),
    },
    {
        "id": "cosmos",
        "prompt": (
            "Hyper-photorealistic dark cinema animation. The hooded cosmic figure on the floating obsidian throne "
            "breathes calmly, cloak edges rippling slightly, gloved hands hovering gently above the illuminated golden "
            "book while golden stardust swirls inside his dark chest. Behind him, the colossal Gargantua black hole's "
            "blazing golden-amber and sapphire accretion disk rotates majestically in deep space around the dark event "
            "horizon, distant stars twinkling softly. Locked tripod camera, epic Interstellar atmosphere."
        ),
    },
    {
        "id": "atlantis",
        "prompt": (
            "Hyper-photorealistic dark cinema animation. The hooded cosmic figure on the sunken dark stone throne "
            "moves softly as underwater currents sway his heavy slate-blue cloak, gloved hands resting gently over the "
            "glowing golden book while stardust floats inside his dark chest. Behind him, shafts of deep ocean light "
            "ripple down through the submerged Atlantean temple, cyan crystal pillars pulse gently, and delicate "
            "bioluminescent particles and tiny bubbles drift upward. Locked tripod camera, mystical abyssal mood."
        ),
    },
    {
        "id": "antarctica",
        "prompt": (
            "Hyper-photorealistic dark cinema animation. The hooded cosmic figure on the obsidian ice throne sits "
            "majestically as cold polar wind subtly moves his dark cloak, gloved hands hovering gently over the glowing "
            "golden book while warm golden stardust rises from his dark chest. Behind him, emerald-cyan aurora borealis "
            "ribbons wave and dance fluidly across the starry Antarctic sky while fine ice crystals drift softly past "
            "the translucent sapphire ice monoliths. Locked tripod camera, cinematic contrast."
        ),
    },
    {
        "id": "future",
        "prompt": (
            "Hyper-photorealistic dark cinema animation. The hooded cosmic figure on the sleek futuristic obsidian "
            "throne breathes calmly, cloak swaying gently, gloved hands hovering subtly over the open glowing golden book "
            "while golden stardust rises from his dark chest. Behind him in the year 3000 observatory dome, floating "
            "golden holographic orbital planetarium rings rotate smoothly and delicate cyan quantum light filaments "
            "pulse in mid-air against the starry cosmos. Locked tripod camera, Dune-meets-Interstellar aesthetic."
        ),
    },
]


def _extraer_archivo(res) -> str:
    if res is None:
        return ""
    if isinstance(res, (list, tuple)):
        for it in res:
            r = _extraer_archivo(it)
            if r:
                return r
        return ""
    if isinstance(res, dict):
        for k in ("video", "path", "url", "name"):
            if res.get(k):
                r = _extraer_archivo(res[k])
                if r:
                    return r
        return ""
    return str(res).strip()


def _ffprobe_info(mp4: Path) -> str:
    r = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height:format=duration",
            "-of", "csv=p=0", str(mp4),
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return (r.stdout or "").strip().replace("\n", " | ")


def _to_seamless_loop(raw_mp4: Path, out_mp4: Path) -> None:
    tmp = out_mp4.with_suffix(".loop.tmp.mp4")
    vf = (
        "[0:v]scale=540:960:force_original_aspect_ratio=increase,crop=540:960,"
        "fps=24,split[f][r];"
        "[r]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[rb];"
        "[f][rb]concat=n=2:v=1:a=0,format=yuv420p[v]"
    )
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(raw_mp4),
        "-filter_complex", vf,
        "-map", "[v]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "24",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
        str(tmp),
    ]
    subprocess.run(cmd, check=True)
    # If slightly over 2.2 MB, re-encode at CRF 27
    if tmp.stat().st_size > 2_200_000:
        tmp2 = out_mp4.with_suffix(".loop2.tmp.mp4")
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp),
                "-c:v", "libx264", "-preset", "medium", "-crf", "27",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
                str(tmp2),
            ],
            check=True,
        )
        tmp.unlink(missing_ok=True)
        tmp = tmp2
    shutil.move(str(tmp), str(out_mp4))


def _fallback_cinematic_loop(jpg_path: Path, out_mp4: Path) -> None:
    """Respaldo 8s suave (respiración de cámara + destello sutil) en caso de saturación total de ZeroGPU."""
    tmp = out_mp4.with_suffix(".fb.tmp.mp4")
    fps = 24
    dur = 8
    frames = fps * dur
    zp = (
        f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
        f"zoompan=z='1.03+0.035*sin(PI*on/{frames})':"
        f"x='iw/2-(iw/zoom/2)+8*sin(2*PI*on/{frames})':"
        f"y='ih/2-(ih/zoom/2)+5*cos(2*PI*on/{frames})':"
        f"d={frames}:s=540x960:fps={fps},"
        f"eq=brightness='0.015*sin(2*PI*on/{frames})':eval=frame,"
        f"format=yuv420p"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-loop", "1", "-i", str(jpg_path),
            "-vf", zp, "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "medium", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
            str(tmp),
        ],
        check=True,
    )
    shutil.move(str(tmp), str(out_mp4))


def _generate_one_realm(spec: Dict[str, str], offset: int, force: bool = False) -> str:
    rid = spec["id"]
    jpg_path = REALMS_DIR / f"realm_{rid}.jpg"
    out_mp4 = REALMS_DIR / f"realm_{rid}.mp4"
    if not jpg_path.is_file():
        raise FileNotFoundError(f"Falta keyframe: {jpg_path}")
    if not force and out_mp4.is_file() and out_mp4.stat().st_size > 120_000:
        logger.info("[%s] Ya existe (%d KB) — omitiendo.", rid, out_mp4.stat().st_size // 1024)
        return "cached"

    prompt = spec["prompt"]
    seed = 20261227 + offset * 733
    ordered = [WAN_SPACES[(offset + i) % len(WAN_SPACES)] for i in range(len(WAN_SPACES))]

    with tempfile.TemporaryDirectory() as td:
        for sp in ordered:
            try:
                logger.info("[%s] Intentando %s...", rid, sp)

                def _call(cli, _sp=sp):
                    if _sp.startswith("r3gm/"):
                        return cli.predict(
                            input_image=handle_file(str(jpg_path)),
                            last_image=None,
                            prompt=prompt,
                            steps=5,
                            negative_prompt=NEG_PROMPT,
                            duration_seconds=3.8,
                            guidance_scale=1.0,
                            guidance_scale_2=1.0,
                            seed=seed,
                            randomize_seed=False,
                            api_name="/generate_video",
                        )
                    if _sp == "multimodalart/wan2-1-fast":
                        return cli.predict(
                            input_image=handle_file(str(jpg_path)),
                            prompt=prompt,
                            height=832,
                            width=480,
                            negative_prompt=NEG_PROMPT,
                            duration_seconds=3.5,
                            guidance_scale=1.0,
                            steps=4,
                            seed=seed,
                            randomize_seed=False,
                            api_name="/generate_video",
                        )
                    return cli.predict(
                        input_image=handle_file(str(jpg_path)),
                        prompt=prompt,
                        steps=5,
                        negative_prompt=NEG_PROMPT,
                        duration_seconds=3.8,
                        guidance_scale=1.0,
                        guidance_scale_2=1.0,
                        seed=seed,
                        randomize_seed=False,
                        api_name="/generate_video",
                    )

                res, tok_lbl = hf_pool.ejecutar_zerogpu(
                    sp,
                    _call,
                    max_intentos=3,
                    on_rotate=lambda m, _r=rid: logger.info("[%s] %s", _r, m),
                )
                raw_path = Path(_extraer_archivo(res))
                if raw_path.is_file() and raw_path.stat().st_size > 25_000:
                    raw_copy = Path(td) / f"{rid}_raw.mp4"
                    shutil.copy2(raw_path, raw_copy)
                    _to_seamless_loop(raw_copy, out_mp4)
                    logger.info(
                        "[%s] OK via %s (%s) -> %d KB | %s",
                        rid, sp, tok_lbl, out_mp4.stat().st_size // 1024, _ffprobe_info(out_mp4),
                    )
                    return f"wan:{sp}"
            except Exception as exc:
                logger.warning("[%s] %s falló: %s", rid, sp, str(exc)[:140])
                time.sleep(1.5)

    logger.warning("[%s] Todos los Spaces Wan fallaron — aplicando respaldo cinemático 8s.", rid)
    _fallback_cinematic_loop(jpg_path, out_mp4)
    logger.info("[%s] FALLBACK -> %d KB | %s", rid, out_mp4.stat().st_size // 1024, _ffprobe_info(out_mp4))
    return "fallback"


def main() -> int:
    only = set(a.strip().lower() for a in sys.argv[1:] if not a.startswith("--"))
    force = "--force" in sys.argv[1:]
    summary = {}
    for idx, spec in enumerate(REALM_SPECS):
        if only and spec["id"] not in only:
            continue
        summary[spec["id"]] = _generate_one_realm(spec, idx, force=force)
    print("\n=== RESUMEN REALMS ===")
    wan_ok = 0
    for rid, status in summary.items():
        mp4 = REALMS_DIR / f"realm_{rid}.mp4"
        kb = mp4.stat().st_size // 1024 if mp4.is_file() else 0
        print(f"  {rid:12s} | {status:42s} | {kb:4d} KB | {_ffprobe_info(mp4) if mp4.is_file() else 'MISSING'}")
        if status.startswith("wan:") or status == "cached":
            wan_ok += 1
    return 0 if summary and all((REALMS_DIR / f"realm_{r}.mp4").is_file() for r in summary) else 1


if __name__ == "__main__":
    raise SystemExit(main())
