"""Optional tiny-media input adapter; uses existing scene detector and no models."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from ..candidates.stage import detect_scenes
from ..source_analysis.editing import build_source_editing
from .signatures import AssetSignature


def probe_media(path: str | Path) -> dict[str, Any]:
    proc = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                           "-of", "json", str(path)], capture_output=True, text=True, check=True)
    data = json.loads(proc.stdout)
    return {"duration_ms": round(float((data.get("format") or {}).get("duration") or 0) * 1000),
            "has_video": any(item.get("codec_type") == "video" for item in data.get("streams") or []),
            "has_audio": any(item.get("codec_type") == "audio" for item in data.get("streams") or [])}


def signature_from_media(path: str | Path, *, asset_id: str,
                         transcript_segments: list[dict] | None = None,
                         include_visual: bool = True) -> AssetSignature:
    meta = probe_media(path)
    return AssetSignature.from_asset(asset_id=asset_id, duration_ms=meta["duration_ms"],
                                    media_kind="video" if meta["has_video"] else "audio",
                                    audio_path=path if meta["has_audio"] else None,
                                    transcript_segments=transcript_segments,
                                    visual_path=path if meta["has_video"] and include_visual else None)


def cheap_short_analysis(path: str | Path) -> dict[str, Any]:
    """Observable scene boundaries only; OCR, music, story need existing artifacts."""
    meta = probe_media(path)
    if not meta["has_video"]:
        return {}
    try:
        cuts = detect_scenes(str(path))
        outcome = "success_with_detections" if cuts else "success_no_detections"
    except Exception:  # optional detector failure must degrade, not imply no cuts
        cuts, outcome = [], "unavailable"
    editing = build_source_editing(duration=meta["duration_ms"] / 1000,
                                   scene_times=cuts, scene_detector_outcome=outcome,
                                   layout_changes=[], visual_units=[], caption_tracks=[],
                                   overlays=[], emphasis_events=[], audio_events=[])
    return {"source_editing": editing}
