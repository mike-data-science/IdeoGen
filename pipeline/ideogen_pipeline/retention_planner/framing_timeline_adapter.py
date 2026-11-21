"""Map a frozen FramingPlan v1 onto EditTimeline v1 camera instructions only."""

from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path

from ..file_hash import sha256_file as _sha

from .framing import VERSION as FRAMING_VERSION, validate_plan

VERSION = "framing_timeline_adapter_v1"




def _source_ranges(timeline: dict) -> list[tuple[float, float]]:
    raw = timeline["edit_decisions"]["retained_ranges_ms"]
    if not raw:
        raise ValueError("timeline has no retained source spans")
    ranges = [(a / 1000, b / 1000) for a, b in raw]
    if any(a < 0 or b <= a for a, b in ranges) or any(b > c for (_, b), (c, _) in zip(ranges, ranges[1:])):
        raise ValueError("timeline retained spans must be ordered and positive")
    return ranges


def _box_pixels(box: list[float], source_width: int, source_height: int) -> list[float]:
    x, y, width, height = box
    return [round(x * source_width, 3), round(y * source_height, 3),
            round(width * source_width, 3), round(height * source_height, 3)]


def _source_at_output(output_s: float, ranges: list[tuple[float, float]]) -> float:
    cursor = 0.0
    for start, end in ranges:
        length = end - start
        if output_s < cursor + length or (start, end) == ranges[-1]:
            return min(end, start + max(0, output_s - cursor))
        cursor += length
    raise ValueError("output time exceeds retained spans")


def _framing_at_source(source_s: float, segments: list[dict]) -> dict | None:
    for index, segment in enumerate(segments):
        if segment["source_start_s"] <= source_s < segment["source_end_s"] or (
                index == len(segments) - 1 and
                segment["source_start_s"] <= source_s <= segment["source_end_s"]):
            return segment
    return None


def map_segments_to_output(plan: dict, timeline: dict) -> list[dict]:
    """Intersect framing and retained source spans; removed material never returns."""
    ranges = _source_ranges(timeline)
    output = []
    cursor = 0.0
    for retained_start, retained_end in ranges:
        for segment in plan["segments"]:
            start = max(retained_start, segment["source_start_s"])
            end = min(retained_end, segment["source_end_s"])
            if end <= start + 1e-9:
                continue
            out_start = cursor + start - retained_start
            out_end = cursor + end - retained_start
            output.append({"source_start_s": round(start, 6), "source_end_s": round(end, 6),
                           "output_start_s": round(out_start, 6), "output_end_s": round(out_end, 6),
                           "crop_box": segment["crop_box"], "presentation_mode": segment["presentation_mode"],
                           "speaker_id": segment.get("speaker_id"), "subject_id": segment.get("subject_id"),
                           "confidence": segment.get("confidence"), "reason": segment.get("reason"),
                           "requested_transition": segment["transition_mode"],
                           "effective_transition": ("cut" if segment["transition_mode"] in
                                                    {"smooth_pan", "smooth_zoom"} else segment["transition_mode"])})
        cursor += retained_end - retained_start
    return sorted(output, key=lambda item: item["output_start_s"])


def apply_framing_plan_to_timeline(timeline: dict, framing_plan: dict) -> dict:
    """Return a deep copy; only the source-video camera value changes."""
    validate_plan(framing_plan)
    if timeline.get("schema_version") != "1.0":
        raise ValueError("adapter requires canonical EditTimeline v1")
    videos = timeline.get("tracks", {}).get("video") or []
    if len(videos) != 1 or "camera" not in videos[0]:
        raise ValueError("timeline must contain one source-video camera track")
    source = videos[0]["source"]
    src_w, src_h = int(source["width"]), int(source["height"])
    if [src_w, src_h] != framing_plan["source_dimensions"]:
        raise ValueError("framing plan dimensions differ from timeline source")
    source_hash = timeline.get("experimental_provenance", {}).get("source_hash")
    if source_hash and framing_plan["source_id"] != f"source_{source_hash}":
        raise ValueError("framing plan source identity differs from timeline")
    retained = _source_ranges(timeline)
    if retained[0][0] < source["in_ms"] / 1000 - .001 or retained[-1][1] > source["out_ms"] / 1000 + .001:
        raise ValueError("timeline retained spans differ from source-video window")
    duration_s = sum(b - a for a, b in retained)
    if abs(duration_s * 1000 - timeline["duration_ms"]) > 2:
        raise ValueError("timeline duration disagrees with retained spans")
    mapped = map_segments_to_output(framing_plan, timeline)
    for item in mapped:
        if item["presentation_mode"] != "crop":
            raise ValueError("fit_with_padding framing needs renderer support before timeline adaptation")
    # Uncovered intervals use the existing camera's first crop, which is the
    # renderer's established safe static fallback. No new subject motion is inferred.
    original_camera = videos[0]["camera"]
    old_frames = original_camera.get("frames") or []
    if not old_frames:
        raise ValueError("timeline camera has no fallback crop")
    fps = float(original_camera.get("fps") or 30)
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("invalid timeline camera fps")
    count = max(1, math.ceil(duration_s * fps))
    fallback = old_frames[0]
    frames = []
    for index in range(count):
        output_s = min((index + .5) / fps, duration_s - 1e-9)
        source_s = _source_at_output(output_s, retained)
        selected = _framing_at_source(source_s, framing_plan["segments"])
        frames.append(_box_pixels(selected["crop_box"], src_w, src_h) if selected else copy.deepcopy(fallback))
    if len(frames) != count:
        raise ValueError("camera frames do not cover output duration")
    updated = copy.deepcopy(timeline)
    updated["tracks"]["video"][0]["camera"] = {
        "fps": fps, "frames": frames, "method": VERSION,
        "cuts": sorted({round(item["output_start_s"] * fps) for item in mapped[1:]
                        if item["effective_transition"] == "cut"}),
        "mapped_segments": mapped,
        "provenance": {"framing_plan_schema": FRAMING_VERSION,
                       "framing_plan_source_id": framing_plan["source_id"],
                       "framing_plan_candidate_id": framing_plan["candidate_id"],
                       "note": "Presentation-only camera replacement; all other timeline fields preserved."},
    }
    return updated


def adapt_saved_timeline(*, timeline_path: str | Path, framing_plan_path: str | Path,
                         output_dir: str | Path) -> tuple[Path, Path]:
    timeline_path, plan_path, output_dir = map(lambda x: Path(x).resolve(),
                                               (timeline_path, framing_plan_path, output_dir))
    if output_dir.exists():
        raise FileExistsError(f"framing timeline output already exists: {output_dir}")
    original, plan = json.loads(timeline_path.read_text()), json.loads(plan_path.read_text())
    adapted = apply_framing_plan_to_timeline(original, plan)
    old_other = copy.deepcopy(original)
    new_other = copy.deepcopy(adapted)
    old_other["tracks"]["video"][0]["camera"] = None
    new_other["tracks"]["video"][0]["camera"] = None
    if old_other != new_other:
        raise ValueError("adapter changed timeline fields outside the camera track")
    output_dir.mkdir(parents=True)
    timeline_out = output_dir / "edit_timeline_framed_v1.json"
    validation_out = output_dir / "framing_timeline_validation_v1.json"
    timeline_out.write_text(json.dumps(adapted, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    mapped = adapted["tracks"]["video"][0]["camera"]["mapped_segments"]
    validation = {"schema_version": VERSION, "original_timeline_sha256": _sha(timeline_path),
                  "framing_plan_sha256": _sha(plan_path), "adapted_timeline_sha256": _sha(timeline_out),
                  "semantic_edit_unchanged": original["edit_decisions"] == adapted["edit_decisions"],
                  "captions_unchanged": original["tracks"]["captions"] == adapted["tracks"]["captions"],
                  "audio_unchanged": original["tracks"]["audio"] == adapted["tracks"]["audio"],
                  "duration_unchanged": original["duration_ms"] == adapted["duration_ms"],
                  "other_timeline_fields_unchanged": old_other == new_other,
                  "mapped_segments": mapped, "camera_frame_count": len(adapted["tracks"]["video"][0]["camera"]["frames"]),
                  "renderer_called": False}
    validation_out.write_text(json.dumps(validation, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    (output_dir / "report.md").write_text(
        "# Framing timeline adapter v1\n\n"
        "Unchanged: retained spans, cut decisions, captions, audio, duration, all non-camera timeline fields.\n\n"
        "Changed: source-video camera frames and camera-only transition/evidence metadata.\n\n"
        + "\n".join(f"- Source {m['source_start_s']:.3f}–{m['source_end_s']:.3f} s → output "
                    f"{m['output_start_s']:.3f}–{m['output_end_s']:.3f} s: speaker {m['speaker_id'] or 'unknown'}, "
                    f"{m['effective_transition']}" for m in mapped)
        + "\n\nNo renderer was called.\n")
    return timeline_out, validation_out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeline", required=True)
    parser.add_argument("--framing-plan", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    timeline, validation = adapt_saved_timeline(timeline_path=args.timeline,
                                                 framing_plan_path=args.framing_plan,
                                                 output_dir=args.output_dir)
    print(json.dumps({"timeline": str(timeline), "validation": str(validation)}))


if __name__ == "__main__":
    main()
