"""Automatic Pexels stock video B-roll retrieval for Split-Screen (Dylan Page 1:1) and Full 9:16 layouts."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

import httpx

from . import config
from .edits.timeline import TimeRemap

VERSION = "pexels-broll-engine-v1"
# Measured on dylanpage.ning reels (DehzX-Whm-u, DfDglUjIoqs): the speaker keeps
# the larger share. 0.40 => 40% B-roll / 60% source; 0.50 => even split.
DYLAN_PAGE_SPLIT_RATIO = 0.40
DYLAN_PAGE_EVEN_SPLIT_RATIO = 0.50
DYLAN_PAGE_PUSH_DURATION_S = 0.20  # ~6 frames at 30fps curtain (DehzX-Whm-u 9.27s-9.40s)

STOPWORDS = {
    "the", "and", "that", "this", "with", "from", "have", "what", "when", "where",
    "which", "their", "there", "about", "would", "could", "should", "because",
    "into", "over", "after", "before", "under", "between", "through", "during",
    "speaker", "explains", "discusses", "mentions", "talks", "describes", "claims",
    "states", "shows", "argues", "point", "video", "clip", "person", "people",
    "think", "thinks", "thought", "depends", "depend", "they", "them", "then",
    "than", "very", "much", "more", "most", "some", "such", "only", "also",
    "even", "just", "like", "know", "knew", "want", "need", "make", "made",
    "take", "took", "give", "gave", "come", "came", "goes", "went", "said",
    "says", "tell", "told", "answer", "question", "step", "further", "thing",
    "things", "something", "nothing", "everything", "someone", "anyone", "everyone",
    "really", "actually", "basically", "literally", "probably", "maybe", "always",
    "never", "often", "sometimes", "however", "therefore", "other", "another",
    "first", "second", "third", "being", "been", "were", "does", "doing", "done",
    "are", "not", "was", "has", "had", "can", "will", "may", "one", "two",
    "who", "how", "why", "all", "any", "out", "now", "new", "way", "use",
    "see", "saw", "get", "got", "put", "set", "let", "yet", "too", "nor",
    "own", "per", "via", "his", "her", "its", "our", "your", "least", "fact",
    "scope", "defined", "going", "where", "here", "upon", "within", "without",
    "pentru", "care", "este", "sunt", "fost", "avea", "prin", "dupa", "fara",
    "doar", "foarte", "mai", "mult", "cum", "cand", "unde", "daca", "deci",
}

# Multilingual -> English visual concept translation for non-English transcripts when semantic_summary is cold
MULTILINGUAL_VISUAL_MAP: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(box|boxer|boxing|fight|fighter|ring|knockout|champion|belt|sparring|punch|gloves|arena|garcia|ortiz|mayweather|tyson|mma|ufc|bout)\b", re.I), "boxing training ring fight athlete"),
    (re.compile(r"\b(gym|training|workout|fitness|athlete|muscle|run|running|sweat|dedication)\b", re.I), "athletic training workout gym motivation"),
    (re.compile(r"\b(ai|artificial intelligence|robot|software|coding|algorithm|tech|model|agent|developer)\b", re.I), "artificial intelligence technology digital futuristic"),
    (re.compile(r"\b(startup|founder|business|revenue|profit|scale|company|investor|sales|growth)\b", re.I), "modern office business meeting presentation"),
    (re.compile(r"\b(city|new york|miami|tokyo|london|skyline|urban|traffic|downtown)\b", re.I), "city skyline modern night lights"),
    (re.compile(r"\b(iad|infern|foc|flacar|hell|fire|flames|purgatoriu|purgatory|gehinom|gehenna)\b", re.I), "fire flames dark cinematic"),
    (re.compile(r"\b(rai|cer|inger|heaven|clouds|sky|divine|lumina)\b", re.I), "dramatic clouds sunbeams sky"),
    (re.compile(r"\b(spital|doctor|medic|operatie|coma|hospital|surgery|ambulance)\b", re.I), "hospital emergency room corridor"),
    (re.compile(r"\b(moarte|mort|mormant|suflet|spirit|death|soul|afterlife|tunel)\b", re.I), "dark tunnel bright light cinematic"),
    (re.compile(r"\b(timp|zile|luni|ani|ceas|secunde|time|days|months|years|clock)\b", re.I), "clock time lapse moving hands"),
    (re.compile(r"\b(bani|milioane|dolari|euro|bogat|money|million|cash|wealth)\b", re.I), "stack of money cash finance"),
    (re.compile(r"\b(creier|minte|gand|constiinta|brain|mind|neurons|memory)\b", re.I), "human brain neural network glowing"),
    (re.compile(r"\b(univers|stele|cosmos|pamant|lume|universe|space|stars|earth)\b", re.I), "deep space stars galaxy nebula"),
    (re.compile(r"\b(biseric|preot|rugaciune|dumnezeu|isus|church|prayer|cathedral|cross|religious|religions|council)\b", re.I), "cathedral candles stained glass light"),
    (re.compile(r"\b(jerusalem|valley|desert|arabian|ancient|village|fog)\b", re.I), "ancient desert mountains cinematic mist"),
    (re.compile(r"\b(razboi|armata|soldat|lupta|war|battle|military|conflict)\b", re.I), "dramatic smoke cinematic battlefield"),
    (re.compile(r"\b(politi|inchisoare|arest|lege|judecat|police|prison|court|justice)\b", re.I), "police lights night city street"),
]


def pexels_api_key() -> str | None:
    """Return the configured Pexels API key from environment or ~/.ideogen/secrets.json."""
    env_key = os.environ.get("IDEOGEN_PEXELS_API_KEY", "").strip()
    if env_key:
        return env_key
    secrets_path = config.home_dir() / "secrets.json"
    if secrets_path.is_file():
        try:
            data = json.loads(secrets_path.read_text(errors="replace"))
            key = str(data.get("pexels_api_key") or "").strip()
            if key:
                return key
        except (json.JSONDecodeError, OSError):
            return None
    return None


def _select_best_video_file(video_files: list[dict[str, Any]], orientation: str) -> dict[str, Any] | None:
    """Pick an MP4 stream closest to 720p-1080p so download and FFmpeg decode are fast and sharp."""
    mp4s = [
        vf for vf in (video_files or [])
        if str(vf.get("file_type") or "").lower() == "video/mp4" and vf.get("link")
    ]
    if not mp4s:
        return None

    def score_file(vf: dict[str, Any]) -> tuple[int, int]:
        w = int(vf.get("width") or 0)
        h = int(vf.get("height") or 0)
        is_orient_ok = (h >= w) if orientation == "portrait" else (w >= h)
        # Prefer height/width around 1080-1280, avoid huge 4K files that slow down fetch/decode
        dim = max(w, h)
        dist = abs(dim - 1280)
        if dim > 1920:
            dist += 2000
        return (0 if is_orient_ok else 1, dist)

    mp4s.sort(key=score_file)
    return mp4s[0]


def fetch_pexels_video(
    query: str,
    *,
    orientation: str = "landscape",
    min_duration_s: float = 3.0,
    cache_dir: Path | None = None,
    exclude_ids: set[int] | None = None,
) -> dict[str, Any] | None:
    """Search Pexels Videos API and cache a matching MP4 locally."""
    key = pexels_api_key()
    if not key or not query.strip():
        return None
    orientation = "portrait" if orientation == "portrait" else "landscape"
    base_dir = cache_dir or (config.cache_dir() / "pexels_v1")
    base_dir.mkdir(parents=True, exist_ok=True)

    q_norm = " ".join(query.strip().lower().split())
    meta_hash = hashlib.sha256(f"{q_norm}:{orientation}".encode()).hexdigest()[:14]
    meta_cache_path = base_dir / f"search_{meta_hash}.json"

    videos: list[dict[str, Any]] = []
    if meta_cache_path.is_file():
        try:
            videos = json.loads(meta_cache_path.read_text(errors="replace")).get("videos") or []
        except (json.JSONDecodeError, OSError):
            videos = []

    if not videos:
        try:
            resp = httpx.get(
                "https://api.pexels.com/videos/search",
                params={"query": q_norm, "per_page": 6, "orientation": orientation, "size": "medium"},
                headers={"Authorization": key},
                timeout=15.0,
            )
            resp.raise_for_status()
            payload = resp.json()
            videos = payload.get("videos") or []
            meta_cache_path.write_text(json.dumps({"query": q_norm, "orientation": orientation, "videos": videos}))
        except (httpx.HTTPError, ValueError, OSError):
            return None

    excluded = exclude_ids or set()
    chosen_video = None
    chosen_file = None
    for v in videos:
        vid = int(v.get("id") or 0)
        dur = float(v.get("duration") or 0.0)
        if vid in excluded or dur < min_duration_s:
            continue
        vf = _select_best_video_file(v.get("video_files") or [], orientation)
        if vf:
            chosen_video = v
            chosen_file = vf
            break

    if not chosen_video or not chosen_file:
        return None

    vid = int(chosen_video["id"])
    dest_mp4 = base_dir / f"pexels_{vid}_{orientation}.mp4"
    if not dest_mp4.is_file() or dest_mp4.stat().st_size < 4096:
        try:
            with httpx.stream("GET", str(chosen_file["link"]), timeout=35.0, follow_redirects=True) as stream:
                stream.raise_for_status()
                tmp_path = dest_mp4.with_suffix(".part")
                with open(tmp_path, "wb") as f:
                    for chunk in stream.iter_bytes(chunk_size=65536):
                        f.write(chunk)
                tmp_path.replace(dest_mp4)
        except (httpx.HTTPError, OSError):
            return None

    return {
        "pexels_id": vid,
        "asset": str(dest_mp4),
        "kind": "video",
        "orientation": orientation,
        "duration_s": float(chosen_video.get("duration") or 5.0),
        "width": int(chosen_file.get("width") or (1080 if orientation == "portrait" else 1920)),
        "height": int(chosen_file.get("height") or (1920 if orientation == "portrait" else 1080)),
        "query": q_norm,
    }


def _extract_english_search_query(text: str, fallback_context: str = "") -> str:
    """Turn a semantic summary, opportunity reason, or multilingual transcript into a 2-4 word Pexels query."""
    combined = f"{text} {fallback_context}".strip()
    for pattern, mapped_query in MULTILINGUAL_VISUAL_MAP:
        if pattern.search(combined):
            return mapped_query

    # Check for named entities
    entities = re.findall(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b", combined)
    common_false = {"Do You", "Do You Think", "When You", "What Can", "I Think", "Talk To", "Let Us", "Not At All"}
    valid = [e for e in entities if e not in common_false]
    if valid:
        return f"{valid[0]} athlete cinematic"

    cleaned = re.sub(r"^(?:AI edit plan:|reliable named entity mention:|explicit claim|explanation|example|proof)[:\s-]*", "", text, flags=re.I)
    tokens = [
        t.lower() for t in re.findall(r"[a-zA-Z]{3,}", cleaned)
        if t.lower() not in STOPWORDS
    ]
    if len(tokens) >= 2:
        return " ".join(tokens[:3])
    if tokens:
        return f"{tokens[0]} cinematic"
    return "cinematic atmosphere abstract light"


def plan_and_fetch_clip_broll(
    *,
    ranges: list[tuple[float, float]],
    words: list[Any],
    analysis: dict[str, Any] | None = None,
    ai_edit_clip: dict[str, Any] | None = None,
    clip_plan: dict[str, Any] | None = None,
    cache_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Plan and fetch 2 types of B-roll (Split 9:16 Dylan Page push + Full 9:16 B-roll) for a clip.

    Returns asset dicts enriched with `target_start_s`, `target_end_s`, `layout`, `split_ratio`,
    `transition_in`, `transition_out`, `transition_duration_s`, `full_bleed`, `tags`, and `provenance`.
    """
    if not pexels_api_key():
        return []

    remap = TimeRemap(ranges)
    duration_s = remap.output_duration
    if duration_s < 8.0:
        return []

    analysis = analysis or {}
    clip_plan = clip_plan or {}
    units = [
        u for u in ((analysis.get("story_semantics") or {}).get("semantic_units") or [])
        if any(float(u.get("end_ms", 0)) / 1000.0 > a and float(u.get("start_ms", 0)) / 1000.0 < b for a, b in ranges)
    ]
    transcript_str = " ".join(str(getattr(w, "text", w.get("word", "") if isinstance(w, dict) else "")) for w in (words or []))
    hook_str = str(clip_plan.get("hook_text") or clip_plan.get("headline") or "")

    # Build candidate windows in output-time seconds:
    # Slot 1: Split-Screen B-roll (`split_top_broll` with Dylan Page 200ms push_down transition)
    # Slot 2: Full 9:16 B-roll (`full_broll` portrait full-bleed)
    # Slot 3 (for clips >= 28s): Second Split-Screen B-roll (`split_bottom_broll` or `split_top_broll`)
    desired_slots: list[dict[str, Any]] = []

    # Define non-overlapping time windows following Dylan Page's pacing cadence
    slot1_start = min(max(1.5, duration_s * 0.14), max(1.6, duration_s - 6.5))
    slot1_dur = min(3.8, max(2.4, duration_s * 0.22))
    desired_slots.append({
        "start_s": round(slot1_start, 2),
        "end_s": round(min(duration_s - 1.2, slot1_start + slot1_dur), 2),
        "layout": "split_top_broll",
        "orientation": "landscape",
        # Full 9:16 source curtains down to reveal B-roll; dynamic punch zoom-out back to full source
        "transition_in": "curtain",
        "transition_out": "zoom_out",
        "transition_duration_s": DYLAN_PAGE_PUSH_DURATION_S,
        "split_ratio": DYLAN_PAGE_SPLIT_RATIO,
        "full_bleed": False,
    })

    if duration_s >= 9.5:
        slot2_start = max(slot1_start + slot1_dur + 1.8, min(duration_s * 0.56, duration_s - 3.6))
        slot2_dur = min(3.4, max(2.2, duration_s * 0.20))
        if slot2_start + slot2_dur > duration_s - 0.9:
            slot2_dur = max(1.6, (duration_s - 0.9) - slot2_start)
        if slot2_dur >= 1.6 and slot2_start >= desired_slots[0]["end_s"] + 1.2:
            desired_slots.append({
                "start_s": round(slot2_start, 2),
                "end_s": round(slot2_start + slot2_dur, 2),
                "layout": "full_broll",
                "orientation": "portrait",
                # Full-screen B-roll lands on a hard cut (DehzX-Whm-u 9.50s).
                "transition_in": "cut",
                "transition_out": "cut",
                "transition_duration_s": 0.0,
                "split_ratio": None,
                "full_bleed": True,
            })

    if duration_s >= 28.0 and len(desired_slots) == 2:
        slot3_start = max(desired_slots[-1]["end_s"] + 3.2, min(duration_s * 0.76, duration_s - 5.0))
        slot3_dur = min(3.8, max(2.5, duration_s * 0.12))
        if slot3_start + slot3_dur <= duration_s - 1.2:
            desired_slots.append({
                "start_s": round(slot3_start, 2),
                "end_s": round(slot3_start + slot3_dur, 2),
                "layout": "split_top_broll",
                "orientation": "landscape",
                # Later beats use an even split landing on a hard cut.
                "transition_in": "cut",
                "transition_out": "curtain",
                "transition_duration_s": DYLAN_PAGE_PUSH_DURATION_S,
                "split_ratio": DYLAN_PAGE_EVEN_SPLIT_RATIO,
                "full_bleed": False,
            })

    used_ids: set[int] = set()
    results: list[dict[str, Any]] = []

    for idx, slot in enumerate(desired_slots):
        a_s, b_s = slot["start_s"], slot["end_s"]
        # Find words spoken inside this window
        window_words = [
            str(getattr(w, "text", w.get("word", "") if isinstance(w, dict) else ""))
            for w in (words or [])
            if a_s - 0.5 <= float(getattr(w, "start", w.get("start", 0) if isinstance(w, dict) else 0)) <= b_s + 0.5
        ]
        window_text = " ".join(window_words)

        # Find overlapping semantic unit summary if available
        matching_summary = ""
        for u in units:
            u_out = remap.to_output((float(u.get("start_ms", 0)) + float(u.get("end_ms", 0))) / 2000.0)
            if u_out is not None and abs(u_out - (a_s + b_s) / 2.0) <= 5.0:
                matching_summary = str(u.get("semantic_summary") or u.get("transcript") or "")
                break
        if not matching_summary and idx < len(units):
            matching_summary = str(units[idx].get("semantic_summary") or units[idx].get("transcript") or "")

        query = _extract_english_search_query(matching_summary or window_text, fallback_context=f"{hook_str} {transcript_str[:240]}")
        fetched = fetch_pexels_video(
            query,
            orientation=slot["orientation"],
            min_duration_s=max(2.5, b_s - a_s),
            cache_dir=cache_dir,
            exclude_ids=used_ids,
        )
        if not fetched and query != "cinematic atmosphere abstract light":
            fetched = fetch_pexels_video(
                "cinematic atmosphere dark light",
                orientation=slot["orientation"],
                min_duration_s=max(2.5, b_s - a_s),
                cache_dir=cache_dir,
                exclude_ids=used_ids,
            )
        if not fetched:
            continue

        used_ids.add(int(fetched["pexels_id"]))
        word_tags = [
            re.sub(r"[^\w]", "", w).casefold()
            for w in window_words
            if len(re.sub(r"[^\w]", "", w)) >= 3
        ]
        query_tags = [t.casefold() for t in query.split() if len(t) >= 3]
        all_tags = list(dict.fromkeys(word_tags + query_tags + ["pexels", slot["layout"]]))

        results.append({
            "asset_id": f"pexels_{fetched['pexels_id']}_{slot['layout']}",
            "asset": fetched["asset"],
            "kind": "video",
            "source_start_s": 0.0,
            "layout": slot["layout"],
            "target_start_s": a_s,
            "target_end_s": b_s,
            "transition_in": slot["transition_in"],
            "transition_out": slot["transition_out"],
            "transition_duration_s": slot["transition_duration_s"],
            "split_ratio": slot["split_ratio"],
            "full_bleed": slot["full_bleed"],
            "tags": all_tags,
            "provenance": {
                "origin": "pexels_video_v1",
                "version": VERSION,
                "pexels_id": fetched["pexels_id"],
                "query": fetched["query"],
                "orientation": fetched["orientation"],
            },
        })

    return results
