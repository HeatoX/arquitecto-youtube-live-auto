"""El Arquitecto v2.0 — Director Visual Dinámico en Tiempo Real (Pexels / Pixabay).

Busca clips HD reales (o fotos) acordes al tema que se está respondiendo en vivo
(Antártida, agujeros negros, física cuántica, océanos, pirámides, cerebro, etc.)
con caché y rotación para que la pantalla SIEMPRE muestre material visual vivo y único.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

logger = logging.getLogger("Arquitecto.Visual")

KEYS_PATH = Path(
    r"C:\Users\PABLO\Desktop\IMPERIO_AUTOMATIZADO\01_YOUTUBE_PROYECTO_1_ES\02_Mente_en_Orbita\KidStoryBot\api_keys.json"
)

# (regex_es_en, pexels_query_en, short_spanish_label)
TOPIC_RULES: List[Tuple[str, str, str]] = [
    (r"ant[áa]rt|hielo|polo\s+sur|glaciar|iceberg", "antarctica glacier ice", "ANTÁRTIDA"),
    (r"agujero\s+negro|horizonte\s+de\s+sucesos|black\s+hole", "black hole space galaxy", "AGUJERO NEGRO"),
    (r"james\s+webb|telescop|nebulosa|supernova|estrella|galaxia|big\s+bang|universo|cosmos|espacio", "deep space nebula galaxy", "COSMOS"),
    (r"marte|planeta|jupiter|júpiter|saturno|venus|lunar|luna|eclipse|solar", "planet orbit space moon", "PLANETAS"),
    (r"cu[áa]ntic|f[íi]sica|part[íi]cula|fot[óo]n|á?tomo|entrelazamiento|energ[íi]a|gravedad|relatividad|tiempo", "quantum light particles physics", "FÍSICA Y TIEMPO"),
    (r"tierra\s+(es\s+)?(redonda|plana)|esferoide|sat[ée]lite|[óo]rbita|curvatura", "earth from space orbit", "PLANETA TIERRA"),
    (r"oc[ée]ano|mariana|abismo|submarino|profundidad|ballena|mar\b", "deep ocean underwater dark", "OCÉANO PROFUNDO"),
    (r"egipto|pir[áa]mide|fara[óo]n|esfinge|alejan?dr[íi]a", "egypt pyramids ancient desert", "EGIPTO ANTIGUO"),
    (r"g[öo]bekli|templo|civilizaci[óo]n|ruina|arqueolog|roma|imperio|mayas|incas|mesopotamia", "ancient stone ruins temple", "HISTORIA ANTIGUA"),
    (r"cerebro|neurona|mente|conciencia|sue[ñn]o|psicolog|memoria|dopamina|subconsciente", "brain neural network abstract", "MENTE Y CEREBRO"),
    (r"adn|gen[ée]tic|c[ée]lula|biolog|evoluci[óo]n|virus|vida|cerebro", "dna helix science microscope", "CIENCIA Y ADN"),
    (r"volc[áa]n|lava|terremoto|tormenta|rayo|catatumbo|clima|hurac[áa]n", "volcano lava lightning storm", "FUERZA NATURAL"),
    (r"dinosaur|f[óo]sil|extinci[óo]n|asteroide|meteor", "asteroid space fire impact", "EXTINCIÓN Y FÓSILES"),
    (r"dinero|riqueza|econom|banco|oro|inflaci[óo]n|monopolio|poder|wall\s+street|cripto|mercado", "gold finance city night skyline", "PODER Y DINERO"),
    (r"inteligencia\s+artificial|robot|chip|tecnolog|algoritmo|computad|matrix|simulaci[óo]n|futuro", "futuristic technology data server", "IA Y FUTURO"),
    (r"bosque|amazon|selva|naturaleza|árbol|ecosistema", "misty dark forest aerial", "NATURALEZA"),
    (r"dios|filosof|existenc|alma|eterno|infinito|realidad|destino", "cosmic light beams sky clouds", "FILOSOFÍA Y COSMOS"),
    (r"biblioteca|libro|archivo|secreto|misterio|c[óo]digo|manuscrito", "ancient dark library books", "ARCHIVO SECRETO"),
    (r"avión|ovni|uap|pent[áa]gono|extraterrestre|alien|fermi|voyager|nave", "night sky stars telescope", "ENIGMA CELESTE"),
]

FALLBACK_POOL = [
    ("deep space nebula galaxy", "COSMOS"),
    ("earth from space orbit", "PLANETA TIERRA"),
    ("quantum light particles physics", "CIENCIA"),
    ("ancient dark library books", "ARCHIVO"),
]

CACHE_TTL_SEC = 1500.0  # 25 min
_cache: Dict[str, Tuple[float, List[Dict[str, str]]]] = {}
_rot_idx: Dict[str, int] = {}
_pexels_key: Optional[str] = None
_pixabay_key: Optional[str] = None
_keys_loaded = False


def _load_keys() -> None:
    global _pexels_key, _pixabay_key, _keys_loaded
    if _keys_loaded:
        return
    _keys_loaded = True
    _pexels_key = os.getenv("PEXELS_API_KEY", "").strip() or None
    _pixabay_key = os.getenv("PIXABAY_API_KEY", "").strip() or None
    if _pexels_key and _pixabay_key:
        return
    if not KEYS_PATH.is_file():
        return
    try:
        data = json.loads(KEYS_PATH.read_text(encoding="utf-8"))
        if not _pexels_key:
            _pexels_key = str(data.get("PEXELS_API_KEY") or "").strip() or None
        if not _pixabay_key:
            _pixabay_key = str(data.get("PIXABAY_API_KEY") or "").strip() or None
    except Exception as exc:
        logger.warning("No se pudo leer claves visuales: %s", exc)


def match_topic(text: str, headline: str = "") -> Tuple[str, str]:
    blob = f"{headline} {text}".lower()
    for pat, query, label in TOPIC_RULES:
        if re.search(pat, blob, flags=re.IGNORECASE):
            return query, label
    idx = int(time.time() // 20) % len(FALLBACK_POOL)
    return FALLBACK_POOL[idx]


def _pick_pexels_mp4(video_files: List[Dict]) -> Optional[str]:
    mp4s = [
        f for f in (video_files or [])
        if str(f.get("file_type") or "").lower() == "video/mp4" and f.get("link")
    ]
    if not mp4s:
        return None
    # Prefer lightweight crisp landscape 640-1280px for instant load in TikTok LIVE Studio
    scored = []
    for f in mp4s:
        w = int(f.get("width") or 0)
        if 480 <= w <= 1280:
            pref = abs(w - 960)
        elif w > 1280:
            pref = 1000 + (w - 1280)
        else:
            pref = 2000 - w
        scored.append((pref, f["link"]))
    scored.sort(key=lambda x: x[0])
    return scored[0][1]


def _search_pexels(query: str, label: str) -> List[Dict[str, str]]:
    if not _pexels_key:
        return []
    headers = {"Authorization": _pexels_key}
    items: List[Dict[str, str]] = []
    try:
        r = requests.get(
            "https://api.pexels.com/videos/search",
            params={"query": query, "orientation": "landscape", "size": "small", "per_page": 8},
            headers=headers,
            timeout=4.0,
        )
        if r.status_code == 200:
            for v in (r.json().get("videos") or []):
                link = _pick_pexels_mp4(v.get("video_files") or [])
                if link:
                    items.append({"kind": "video", "url": link, "label": label})
    except Exception as exc:
        logger.debug("Pexels video search aviso: %s", str(exc)[:80])

    if not items:
        try:
            rp = requests.get(
                "https://api.pexels.com/v1/search",
                params={"query": query, "orientation": "landscape", "per_page": 8},
                headers=headers,
                timeout=3.5,
            )
            if rp.status_code == 200:
                for p in (rp.json().get("photos") or []):
                    src = (p.get("src") or {}).get("large") or (p.get("src") or {}).get("medium")
                    if src:
                        items.append({"kind": "image", "url": src, "label": label})
        except Exception as exc:
            logger.debug("Pexels photo search aviso: %s", str(exc)[:80])
    return items


def _search_pixabay(query: str, label: str) -> List[Dict[str, str]]:
    if not _pixabay_key:
        return []
    items: List[Dict[str, str]] = []
    try:
        r = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": _pixabay_key, "q": query, "per_page": 6, "safesearch": "true"},
            timeout=4.0,
        )
        if r.status_code == 200:
            for hit in (r.json().get("hits") or []):
                vids = hit.get("videos") or {}
                url = (vids.get("small") or {}).get("url") or (vids.get("medium") or {}).get("url")
                if url:
                    items.append({"kind": "video", "url": url, "label": label})
    except Exception as exc:
        logger.debug("Pixabay video aviso: %s", str(exc)[:80])
    return items


def fetch_topic_visual(text: str, headline: str = "") -> Optional[Dict[str, str]]:
    """Retorna {'kind': 'video'|'image', 'url': ..., 'label': ...} rotando clips sin repetir."""
    _load_keys()
    query, label = match_topic(text, headline)
    now = time.time()
    cached = _cache.get(query)
    if cached and (now - cached[0]) < CACHE_TTL_SEC and cached[1]:
        pool = cached[1]
    else:
        pool = _search_pexels(query, label) or _search_pixabay(query, label)
        if pool:
            _cache[query] = (now, pool)

    if not pool:
        return None
    idx = _rot_idx.get(query, 0)
    _rot_idx[query] = (idx + 1) % len(pool)
    return dict(pool[idx])
