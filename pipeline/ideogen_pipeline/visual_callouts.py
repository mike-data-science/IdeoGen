"""Source-grounded statistical/numeric callout card synthesis and safe placement."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .captions.styles import font_metrics
from .edits.timeline import TimeRemap

VERSION = "visual-callouts-v1"
MIN_WORD_SCORE = 0.80
MIN_COOLDOWN_MS = 6000
MAX_CALLOUTS_PER_CLIP = 2

STAT_RE = re.compile(
    r"(?:[$£€]\s?\d[\d,.]*(?:\s?(?:million|billion|thousand|milioane|miliarde|mii|k|m|b))?"
    r"|\b\d[\d,.]*\s?(?:%|percent\b|procente\b|la\s+sut[aă]\b|x\b|million\b|billion\b|thousand\b|milioane\b|miliarde\b|mii\b"
    r"|dollars?\b|pounds?\b|euros?\b|lei\b|ron\b|years?\b|months?\b|days?\b|hours?\b|minutes?\b|seconds?\b"
    r"|(?:de\s+)?(?:zile|luni|ani|ore|minute|secunde)\b))",
    re.IGNORECASE,
)


def _extract_stat_claim(
    unit: dict[str, Any],
    source_words: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Return a verified numeric/money/percentage claim grounded in high-confidence ASR words."""
    u_start_ms = int(unit.get("start_ms") or 0)
    u_end_ms = int(unit.get("end_ms") or 0)
    transcript_text = str(unit.get("transcript") or "").strip()
    summary_text = str(unit.get("semantic_summary") or "").strip()
    text = transcript_text or summary_text
    if not text:
        return None
    match = STAT_RE.search(transcript_text) if transcript_text else None
    if not match and summary_text:
        match = STAT_RE.search(summary_text)
        if match:
            text = summary_text
    if not match:
        return None
    stat_text = match.group(0).strip()
    unit_words = [
        w for w in source_words
        if round(float(w.get("end", 0)) * 1000) > u_start_ms
        and round(float(w.get("start", 0)) * 1000) < u_end_ms
    ]
    if not unit_words:
        return None

    stat_tokens = [re.sub(r"[^\w$£€%]", "", t).casefold() for t in stat_text.split() if t.strip()]
    matched_words = []
    for w in unit_words:
        w_clean = re.sub(r"[^\w$£€%]", "", str(w.get("word") or w.get("text") or "")).casefold()
        if not w_clean:
            continue
        if any(tok and (tok in w_clean or w_clean in tok) for tok in stat_tokens):
            matched_words.append(w)

    if not matched_words:
        return None

    scores = [float(w.get("score", 0.90)) for w in matched_words]
    min_score = min(scores)
    is_multilingual_unit = bool(
        (transcript_text and summary_text and transcript_text != summary_text)
        or re.search(r"\b(zile|luni|ani|milioane|miliarde|mii|ore|minute|secunde|procente|sut[aă])\b", text, re.I)
    )
    has_verbatim_digits = any(any(ch.isdigit() for ch in str(w.get("word") or w.get("text") or "")) for w in matched_words)
    start_ms = round(float(matched_words[0]["start"]) * 1000)
    end_ms = round(float(matched_words[-1]["end"]) * 1000)

    # Extract a short 2-5 word context label from adjacent words inside the semantic unit
    after_text = text[match.end():].strip(" .,!?;:-")
    before_text = text[:match.start()].strip(" .,!?;:-")
    context_tokens = after_text.split()[:4] if after_text else before_text.split()[-4:]
    label_text = " ".join(context_tokens).upper() if context_tokens else str(unit.get("primary_story_role") or "VERIFIED CLAIM").upper()

    return {
        "stat_text": stat_text.upper(),
        "label_text": label_text[:34],
        "source_start_ms": start_ms,
        "source_end_ms": max(start_ms + 300, end_ms),
        "spoken_end_ms": end_ms,
        "min_word_score": round(min_score, 4),
        "effective_score_floor": 0.50 if (is_multilingual_unit and has_verbatim_digits) else MIN_WORD_SCORE,
        "semantic_unit_id": str(unit.get("semantic_unit_id") or ""),
        "matched_words": [str(w.get("word") or w.get("text") or "") for w in matched_words],
    }


def render_callout_card_png(
    stat_text: str,
    label_text: str,
    out_path: Path,
    *,
    accent_color: str = "#ffe500",
) -> Path:
    """Render a deterministic 640x180 RGBA glassmorphic stat callout card via Pillow."""
    w, h = 640, 180
    image = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Dark rounded card with subtle border and accent bar
    draw.rounded_rectangle((4, 4, w - 5, h - 5), radius=26, fill=(16, 18, 24, 232), outline=(255, 255, 255, 58), width=2)
    accent_rgb = (255, 229, 0, 255)
    if isinstance(accent_color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", accent_color):
        accent_rgb = (int(accent_color[1:3], 16), int(accent_color[3:5], 16), int(accent_color[5:7], 16), 255)
    draw.rounded_rectangle((22, 28, 34, h - 28), radius=6, fill=accent_rgb)

    stat_font = font_metrics("Archivo Black", 64)
    while stat_font.getlength(stat_text) > w - 76 and stat_font.size > 32:
        stat_font = font_metrics("Archivo Black", stat_font.size - 4)
    label_font = font_metrics("Inter", 26)
    while label_font.getlength(label_text) > w - 76 and label_font.size > 18:
        label_font = font_metrics("Inter", label_font.size - 2)

    draw.text((54, 28), stat_text, font=stat_font, fill=accent_rgb)
    draw.text((54, 112), label_text, font=label_font, fill=(235, 238, 245, 245))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path, format="PNG")
    return out_path


def render_entity_callout_card_png(
    entity_name: str,
    subtitle: str,
    out_path: Path,
    *,
    accent_color: str = "#4285f4",
) -> Path:
    """Render a sleek 640x160 RGBA entity spotlight callout badge (Dylan Page style)."""
    w, h = 640, 160
    image = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Glassmorphic rounded pill badge
    draw.rounded_rectangle((4, 4, w - 5, h - 5), radius=28, fill=(18, 22, 32, 235), outline=(255, 255, 255, 65), width=2)
    accent_rgb = (66, 133, 244, 255)
    if isinstance(accent_color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", accent_color):
        accent_rgb = (int(accent_color[1:3], 16), int(accent_color[3:5], 16), int(accent_color[5:7], 16), 255)
    draw.rounded_rectangle((22, 24, 32, h - 24), radius=5, fill=accent_rgb)

    name_font = font_metrics("Archivo Black", 48)
    while name_font.getlength(entity_name) > w - 80 and name_font.size > 28:
        name_font = font_metrics("Archivo Black", name_font.size - 2)
    sub_font = font_metrics("Inter", 22)
    while sub_font.getlength(subtitle) > w - 80 and sub_font.size > 16:
        sub_font = font_metrics("Inter", sub_font.size - 2)

    draw.text((50, 24), f"✦ {entity_name.upper()}", font=name_font, fill=(255, 255, 255, 255))
    draw.text((50, 92), subtitle.upper(), font=sub_font, fill=accent_rgb)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path, format="PNG")
    return out_path


ENTITY_ASSETS_DIR = Path(__file__).parent / "assets" / "entities"

ENTITY_PATTERNS = [
    (re.compile(r"\b(Ryan Garcia)\b", re.I), "ryan_garcia.jpg", "Ryan Garcia"),
    (re.compile(r"\b(knockout|put (?:me|him) to sleep)\b", re.I), "knockout.jpg", "Knockout"),
    (re.compile(r"\b(Floyd Mayweather|Mayweather)\b", re.I), "floyd_mayweather.jpg", "Floyd Mayweather"),
    (re.compile(r"\b(Manny Pacquiao|Pacquiao)\b", re.I), "manny_pacquiao.jpg", "Manny Pacquiao"),
    (re.compile(r"\b(Conor Benn|Karna Ben)\b", re.I), "conor_benn.jpg", "Conor Benn"),
]


def _extract_entity_concept(unit: dict[str, Any], source_words: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Return an entity/concept visual match if an asset image exists for the mentioned term."""
    text = str(unit.get("transcript") or "").strip()
    if not text:
        return None
    u_start_ms = int(unit.get("start_ms") or 0)
    u_end_ms = int(unit.get("end_ms") or 0)
    tokens = []
    cursor = 0
    for word in source_words:
        if round(float(word.get("end", 0)) * 1000) <= u_start_ms or round(float(word.get("start", 0)) * 1000) >= u_end_ms:
            continue
        token = str(word.get("word") or word.get("text") or "").strip()
        if token:
            tokens.append((token, cursor, cursor + len(token), word))
            cursor += len(token) + 1
    spoken = " ".join(token for token, _, _, _ in tokens)
    for pattern, filename, label in ENTITY_PATTERNS:
        mention = pattern.search(spoken) if pattern.search(text) else None
        if mention:
            asset_path = ENTITY_ASSETS_DIR / filename
            if not asset_path.is_file():
                continue
            matched_words = [word for _, a, b, word in tokens if a < mention.end() and b > mention.start()]
            start_ms = round(float(matched_words[0]["start"]) * 1000)
            end_ms = round(float(matched_words[-1]["end"]) * 1000)
            return {
                "label": label,
                "asset_path": str(asset_path),
                "source_start_ms": start_ms,
                "source_end_ms": start_ms + 2400,
                "spoken_end_ms": end_ms,
                "semantic_unit_id": str(unit.get("semantic_unit_id") or ""),
            }
    return None


def _choose_safe_callout_y(
    out_start_ms: int,
    out_end_ms: int,
    timeline: dict[str, Any],
) -> tuple[float | None, str | None]:
    """Find a vertical center y in [0.16, 0.72] that avoids active headline, captions, and split B-roll."""
    candidates_y = [0.22, 0.30, 0.70]
    card_half_h = 0.055  # ~11% of portrait height

    blocked: list[tuple[float, float, str]] = []
    for head in timeline.get("tracks", {}).get("headline") or []:
        if int(head.get("end_ms", 0)) > out_start_ms and int(head.get("start_ms", 0)) < out_end_ms:
            hy = float((head.get("position") or {}).get("y", 0.16))
            blocked.append((max(0.0, hy - 0.08), min(1.0, hy + 0.08), "headline_collision"))

    for cap in timeline.get("tracks", {}).get("captions") or []:
        style = cap.get("style") or {}
        cy = float((style.get("position") or {}).get("y", 0.78))
        blocked.append((max(0.0, cy - 0.09), min(1.0, cy + 0.09), "caption_collision"))

    for ev in (timeline.get("layout_plan") or {}).get("events") or []:
        ev_start = round(float(ev.get("start_s", 0)) * 1000)
        ev_end = round(float(ev.get("end_s", 0)) * 1000)
        if ev_end <= out_start_ms or ev_start >= out_end_ms:
            continue
        lid = str(ev.get("layout_id") or "")
        if lid == "full_broll":
            return None, "full_broll_active"
        if lid == "split_top_broll":
            blocked.append((0.0, 0.52, "split_top_broll_collision"))
        elif lid == "split_bottom_broll":
            blocked.append((0.48, 1.0, "split_bottom_broll_collision"))

    for y in candidates_y:
        top, bottom = y - card_half_h, y + card_half_h
        if not any(bottom > b_top and top < b_bottom for b_top, b_bottom, _ in blocked):
            return y, None
    return None, (blocked[0][2] if blocked else "no_safe_vertical_band")


def _speech_is_retained(start_ms, end_ms, ranges):
    cursor = start_ms
    for start, end in ranges:
        a, b = round(start * 1000), round(end * 1000)
        if b <= cursor:
            continue
        if a > cursor:
            return False
        cursor = b
        if cursor >= end_ms:
            return True
    return False


def build_visual_callouts(
    *,
    timeline: dict[str, Any],
    story_semantics: dict[str, Any] | None,
    source_words: list[dict[str, Any]],
    retained_ranges: list[tuple[float, float]],
    out_dir: Path,
    clip_index: int = 0,
    enabled: bool = True,
    asset_stem: str | None = None,
) -> dict[str, Any]:
    """Populate `timeline['tracks']['overlay']` with source-grounded stat callout cards and record rejections."""
    decisions = timeline.setdefault("editorial_decisions", {})
    rejected: list[dict[str, Any]] = decisions.setdefault("callouts_rejected", [])
    accepted: list[dict[str, Any]] = decisions.setdefault("callouts_scheduled", [])

    if not enabled:
        return {"scheduled": [], "rejected": rejected}

    units = (story_semantics or {}).get("semantic_units") or []
    remap = TimeRemap(retained_ranges)
    duration_ms = int(timeline.get("duration_ms") or round(remap.output_duration * 1000))
    last_end_ms = -MIN_COOLDOWN_MS

    for unit in units:
        if len(accepted) >= MAX_CALLOUTS_PER_CLIP:
            break
        claim = _extract_stat_claim(unit, source_words)
        if not claim:
            ent = _extract_entity_concept(unit, source_words)
            if ent and _speech_is_retained(ent["source_start_ms"], ent["spoken_end_ms"], retained_ranges):
                mapped = remap.remap_interval_ms(ent["source_start_ms"], ent["source_end_ms"])
                if mapped:
                    out_start_ms, out_end_ms = mapped
                    out_end_ms = min(duration_ms - 250, max(out_start_ms + 1800, out_end_ms))
                    if out_start_ms >= 600 and out_end_ms > out_start_ms + 1000 and (out_start_ms - last_end_ms >= 2500):
                        overlay_item = {
                            "id": f"entity-callout-{len(accepted) + 1}",
                            "start_ms": out_start_ms,
                            "end_ms": out_end_ms,
                            "asset": ent["asset_path"],
                            "position": {"x": 0.5, "y": 0.42},
                            "placement_mode": "canvas",
                            "width_fraction": 0.65,
                            "opacity": 0.98,
                            "animation": "pop",
                            "pre_framed": False,
                            "provenance": {
                                "source": "entity_grounded_broll",
                                "label": ent["label"],
                                "semantic_unit_id": ent["semantic_unit_id"],
                            },
                        }
                        timeline["tracks"].setdefault("overlay", []).append(overlay_item)
                        accepted.append(overlay_item)
                        last_end_ms = out_end_ms
            continue
        score_floor = float(claim.get("effective_score_floor", MIN_WORD_SCORE))
        if claim["min_word_score"] < score_floor:
            rejected.append({
                "stat_text": claim["stat_text"],
                "semantic_unit_id": claim["semantic_unit_id"],
                "reason": "low_asr_word_confidence",
                "min_word_score": claim["min_word_score"],
            })
            continue

        if not _speech_is_retained(claim["source_start_ms"], claim["spoken_end_ms"], retained_ranges):
            rejected.append({
                "stat_text": claim["stat_text"],
                "semantic_unit_id": claim["semantic_unit_id"],
                "reason": "claim_removed_by_speech_cut",
            })
            continue

        mapped = remap.remap_interval_ms(claim["source_start_ms"], claim["source_end_ms"] + 1600)
        if mapped is None:
            continue
        out_start_ms, out_end_ms = mapped
        out_end_ms = min(duration_ms - 250, max(out_start_ms + 1400, min(out_end_ms, out_start_ms + 2400)))
        if out_start_ms < 600 or out_end_ms <= out_start_ms + 900:
            rejected.append({
                "stat_text": claim["stat_text"],
                "semantic_unit_id": claim["semantic_unit_id"],
                "reason": "insufficient_output_window",
            })
            continue
        if out_start_ms - last_end_ms < MIN_COOLDOWN_MS:
            rejected.append({
                "stat_text": claim["stat_text"],
                "semantic_unit_id": claim["semantic_unit_id"],
                "reason": "cooldown_active",
            })
            continue

        safe_y, collision_reason = _choose_safe_callout_y(out_start_ms, out_end_ms, timeline)
        if safe_y is None:
            rejected.append({
                "stat_text": claim["stat_text"],
                "semantic_unit_id": claim["semantic_unit_id"],
                "reason": collision_reason or "layout_collision",
            })
            continue

        digest = hashlib.sha1(f"{claim['stat_text']}:{claim['label_text']}".encode()).hexdigest()[:10]
        stem = asset_stem or f"clip_{clip_index:02d}"
        card_path = out_dir / f"{stem}_callout_{len(accepted):02d}_{digest}.png"
        render_callout_card_png(claim["stat_text"], claim["label_text"], card_path)

        overlay_item = {
            "id": f"stat-callout-{len(accepted) + 1}",
            "start_ms": out_start_ms,
            "end_ms": out_end_ms,
            "asset": str(card_path),
            "position": {"x": 0.5, "y": round(safe_y, 4)},
            "placement_mode": "canvas",
            "width_fraction": 0.56,
            "opacity": 0.98,
            "animation": "pop",
            "pre_framed": True,
            "callout_meta": {
                "stat_text": claim["stat_text"],
                "label_text": claim["label_text"],
                "min_word_score": claim["min_word_score"],
                "semantic_unit_id": claim["semantic_unit_id"],
                "matched_words": claim["matched_words"],
            },
            "provenance": {
                "source": "verified_transcript_callout_v1",
                "version": VERSION,
                "semantic_unit_id": claim["semantic_unit_id"],
            },
        }
        timeline["tracks"].setdefault("overlay", []).append(overlay_item)
        accepted.append(overlay_item)
        last_end_ms = out_end_ms

    return {"scheduled": accepted, "rejected": rejected}
