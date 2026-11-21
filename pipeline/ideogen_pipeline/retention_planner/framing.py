"""Source-only, non-executing speaker-aware framing proposals for review."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import subprocess
from pathlib import Path

from ..file_hash import sha256_file as _sha

from PIL import Image

from .review_decision import ReviewDecision

VERSION = "framing_plan_v1"
TRANSITIONS = frozenset({"hold", "smooth_pan", "smooth_zoom", "cut"})
MODES = frozenset({"crop", "fit_with_padding"})




def _read(path: Path) -> dict:
    return json.loads(path.read_text())


def _clamp(value: float, low: float, high: float) -> float:
    return min(max(value, low), high)


def choose_crop(faces: list[dict], *, active_speaker_id: str | None = None,
                subject_box: list[float] | None = None, source_width: int = 1920,
                source_height: int = 1080) -> dict:
    """Choose a full-height 9:16 view; fit the full source if two faces cannot fit."""
    crop_width = min(1.0, (source_height * 9 / 16) / source_width)
    valid = [face for face in faces if len(face.get("box", [])) == 4]
    active = [face for face in valid if face.get("speaker_id") == active_speaker_id] if active_speaker_id is not None else []
    if len(active) == 1:
        selected, reason, confidence = active[0], "active_speaker_face", "high"
    elif len(valid) == 1:
        selected, reason, confidence = valid[0], "visible_primary_face", "medium"
    elif len(valid) > 1:
        left = min(face["box"][0] for face in valid)
        right = max(face["box"][0] + face["box"][2] for face in valid)
        if right - left + .06 > crop_width:
            return {"crop_box": [0.0, 0.0, 1.0, 1.0], "presentation_mode": "fit_with_padding",
                    "subject_id": None, "speaker_id": None, "confidence": "medium",
                    "reason": "two_person_coverage_requires_fit"}
        center = (left + right) / 2
        return {"crop_box": [round(_clamp(center - crop_width / 2, 0, 1 - crop_width), 6),
                             0.0, round(crop_width, 6), 1.0], "presentation_mode": "crop",
                "subject_id": None, "speaker_id": None, "confidence": "medium",
                "reason": "two_person_coverage"}
    elif subject_box is not None:
        selected = {"box": subject_box, "subject_id": None, "speaker_id": None}
        reason, confidence = "subject_center_fallback", "low"
    else:
        selected = {"box": [0.5, 0.5, 0, 0], "subject_id": None, "speaker_id": None}
        reason, confidence = "stable_visual_center_fallback", "low"
    x, _, w, _ = selected["box"]
    center = x + w / 2
    crop_x = _clamp(center - crop_width / 2, 0, 1 - crop_width)
    # If the face plus a 3% margin cannot fit in a full-height crop, use a fit.
    if valid and (x - crop_x < .03 or crop_x + crop_width - (x + w) < .03):
        return {"crop_box": [0.0, 0.0, 1.0, 1.0], "presentation_mode": "fit_with_padding",
                "subject_id": selected.get("subject_id"), "speaker_id": selected.get("speaker_id"),
                "confidence": "medium", "reason": "face_margin_requires_fit"}
    return {"crop_box": [round(crop_x, 6), 0.0, round(crop_width, 6), 1.0],
            "presentation_mode": "crop", "subject_id": selected.get("subject_id"),
            "speaker_id": selected.get("speaker_id"), "confidence": confidence, "reason": reason}


def segments_from_observations(start: float, end: float, observations: list[dict],
                               width: int, height: int) -> list[dict]:
    """Keep one crop across small frame-to-frame motion; switch on sustained change."""
    if not observations:
        observations = [{"source_s": start, "faces": []}]
    observations = sorted(observations, key=lambda x: x["source_s"])
    choices = [choose_crop(item.get("faces", []), active_speaker_id=item.get("active_speaker_id"),
                           subject_box=item.get("subject_box"), source_width=width, source_height=height)
               for item in observations]
    groups: list[tuple[int, int]] = []
    first = 0
    for i in range(1, len(choices)):
        prior, current = choices[first], choices[i]
        change = (current["presentation_mode"] != prior["presentation_mode"] or
                  current["speaker_id"] != prior["speaker_id"] and current["speaker_id"] is not None or
                  abs(current["crop_box"][0] - prior["crop_box"][0]) > .12)
        sustained = i + 1 == len(choices) or (choices[i + 1]["presentation_mode"] == current["presentation_mode"] and
                     abs(choices[i + 1]["crop_box"][0] - current["crop_box"][0]) < .08)
        if change and sustained:
            groups.append((first, i))
            first = i
    groups.append((first, len(choices)))
    segments = []
    for index, (a, b) in enumerate(groups):
        choice = choices[a]
        crop = choice["crop_box"].copy()
        if choice["presentation_mode"] == "crop":
            crop[0] = round(statistics.median(item["crop_box"][0] for item in choices[a:b]), 6)
        segments.append({"source_start_s": round(start if index == 0 else observations[a]["source_s"], 3),
                         "source_end_s": round(end if index + 1 == len(groups) else observations[groups[index + 1][0]]["source_s"], 3),
                         "crop_box": crop, "target_center_x": round(crop[0] + crop[2] / 2, 6),
                         "target_center_y": round(crop[1] + crop[3] / 2, 6),
                         "presentation_mode": choice["presentation_mode"],
                         "subject_id": choice["subject_id"], "speaker_id": choice["speaker_id"],
                         "confidence": choice["confidence"], "reason": choice["reason"],
                         "transition_mode": "hold" if index == 0 else "cut"})
    return segments


def _dominant_speaker(turns: list[dict], start: float, end: float) -> str | None:
    durations: dict[str, float] = {}
    for turn in turns:
        overlap = max(0.0, min(end, turn["end"]) - max(start, turn["start"]))
        if overlap:
            key = str(turn["speaker"])
            durations[key] = durations.get(key, 0.0) + overlap
    if not durations:
        return None
    speaker, covered = max(durations.items(), key=lambda item: item[1])
    return speaker if covered >= (end - start) * .4 else None


def segments_from_trajectory(trajectory: dict, turns: list[dict], width: int, height: int) -> list[dict]:
    """Reduce the cached ASD/face-directed camera path to stable review segments."""
    start, end, fps = trajectory["clip_start"], trajectory["clip_end"], trajectory["fps"]
    frames = trajectory["frames"]
    boundaries = [0, *sorted({i for i in trajectory.get("cuts", []) if 0 < i < len(frames)}), len(frames)]
    canonical = trajectory.get("meta", {}).get("speakers_canonical", {})
    pieces = []
    for a, b in zip(boundaries, boundaries[1:]):
        med = [statistics.median(frame[i] for frame in frames[a:b]) for i in range(4)]
        box = [round(med[0] / width, 6), round(med[1] / height, 6),
               round(med[2] / width, 6), round(med[3] / height, 6)]
        seg_start, seg_end = start + a / fps, min(end, start + b / fps)
        speaker = _dominant_speaker(turns, seg_start, seg_end)
        center = box[0] + box[2] / 2
        supported = (speaker in canonical and abs(canonical[speaker][0] - center) <= .18 and
                     box[0] <= canonical[speaker][0] <= box[0] + box[2] and
                     box[1] <= canonical[speaker][1] <= box[1] + box[3])
        pieces.append({"source_start_s": round(seg_start, 3), "source_end_s": round(seg_end, 3),
                       "crop_box": box, "target_center_x": round(center, 6),
                       "target_center_y": round(box[1] + box[3] / 2, 6),
                       "presentation_mode": "crop", "subject_id": None,
                       "speaker_id": speaker if supported else None,
                       "speaker_center_coverage": "inside_crop" if supported else "unavailable",
                       "confidence": "medium" if supported else "low",
                       "reason": "cached_active_speaker_trajectory" if supported else "cached_face_trajectory_unconfirmed_speaker",
                       "transition_mode": "hold" if a == 0 else "cut"})
    # Shot boundaries need not create camera changes: merge nearly identical views.
    merged = [pieces[0]]
    for piece in pieces[1:]:
        previous = merged[-1]
        if (abs(previous["target_center_x"] - piece["target_center_x"]) < .03 and
                abs(previous["crop_box"][2] - piece["crop_box"][2]) < .03 and
                previous["speaker_id"] == piece["speaker_id"]):
            previous["source_end_s"] = piece["source_end_s"]
        else:
            merged.append(piece)
    merged[0]["source_start_s"], merged[-1]["source_end_s"] = start, end
    return merged


def validate_plan(plan: dict) -> None:
    if plan.get("schema_version") != VERSION:
        raise ValueError("unknown framing plan schema")
    for field in ("source_id", "candidate_id", "story_id", "review_reason"):
        if not isinstance(plan.get(field), str) or not plan[field]:
            raise ValueError(f"missing {field}")
    width, height = plan["source_dimensions"]
    if not all(isinstance(v, int) and v > 0 for v in (width, height)):
        raise ValueError("invalid source dimensions")
    start, end = plan["source_range_s"]
    if not 0 <= start < end:
        raise ValueError("invalid candidate range")
    segments = plan.get("segments") or []
    if not segments or abs(segments[0]["source_start_s"] - start) > .001 or abs(segments[-1]["source_end_s"] - end) > .001:
        raise ValueError("segments do not cover candidate range")
    prior = None
    for item in segments:
        a, b = item["source_start_s"], item["source_end_s"]
        if not a < b or (prior is not None and abs(a - prior) > .002):
            raise ValueError("framing segments overlap or have a gap")
        box = item["crop_box"]
        if len(box) != 4 or any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in box):
            raise ValueError("invalid crop box")
        x, y, w, h = box
        if min(x, y) < 0 or min(w, h) <= 0 or x + w > 1.000001 or y + h > 1.000001:
            raise ValueError("crop outside source frame")
        if item["presentation_mode"] not in MODES or item["transition_mode"] not in TRANSITIONS:
            raise ValueError("unknown presentation or transition mode")
        if item["presentation_mode"] == "crop" and abs((w * width) / (h * height) - 9 / 16) > .005:
            raise ValueError("crop must have 9:16 aspect ratio")
        if not 0 <= item["target_center_x"] <= 1 or not 0 <= item["target_center_y"] <= 1:
            raise ValueError("invalid target center")
        if item.get("speaker_id") is not None and item.get("speaker_center_coverage") not in (None, "inside_crop"):
            raise ValueError("associated speaker center is outside crop")
        prior = b


def _extract_source_frame(media: Path, at: float, output: Path) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(at),
                    "-i", str(media), "-frames:v", "1", "-y", str(output)], check=True)


def _preview(source: Path, box: list[float], output: Path) -> None:
    with Image.open(source) as image:
        w, h = image.size
        x, y, bw, bh = box
        region = image.crop((round(x * w), round(y * h), round((x + bw) * w), round((y + bh) * h)))
        if abs(region.width / region.height - 9 / 16) > .01:
            canvas = Image.new("RGB", (540, 960), "#171717")
            region.thumbnail((540, 960))
            canvas.paste(region, ((540 - region.width) // 2, (960 - region.height) // 2))
            canvas.save(output)
        else:
            region.resize((540, 960)).save(output)


def build_job_framing_plan(*, job_dir: str | Path, candidate_id: str,
                           output_dir: str | Path, review_decision_path: str | Path | None = None) -> dict:
    job, output = Path(job_dir).resolve(), Path(output_dir).resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"framing output already exists: {output}")
    score, ingest = _read(job / "score.json")["data"], _read(job / "ingest.json")["data"]
    clips = score["clips"]
    found = [(i, c) for i, c in enumerate(clips) if c["candidate_id"] == candidate_id]
    if len(found) != 1:
        raise ValueError("candidate must match exactly one already-selected score clip")
    index, candidate = found[0]
    start, end = candidate["start"], candidate["end"]
    media = Path(ingest["media_path"])
    if not media.is_file():
        raise FileNotFoundError(media)
    camera = _read(job / "camera.json")["data"]
    saved = camera["trajectories"].get(str(index))
    if not saved:
        raise ValueError("no cached camera trajectory for selected candidate")
    trajectory_path = Path(saved)
    if not trajectory_path.is_file():
        trajectory_path = job / trajectory_path.name
    trajectory = _read(trajectory_path)
    if abs(trajectory["clip_start"] - start) > .001 or abs(trajectory["clip_end"] - end) > .001:
        raise ValueError("cached camera trajectory range differs from selected candidate")
    review_reason = "source-only framing review"
    review_hash = None
    if review_decision_path:
        review_path = Path(review_decision_path).resolve()
        review = ReviewDecision.from_dict(_read(review_path))
        packet_path = review_path.with_name("review_packet.json")
        if _sha(packet_path) != review.review_packet_sha256:
            raise ValueError("human review packet hash changed")
        packet = _read(packet_path)
        route = Path(packet["provenance"]["route_path"])
        if _sha(route) != review.render_route_sha256:
            raise ValueError("human review route hash changed")
        if packet["source"]["candidate_id"] != candidate_id:
            raise ValueError("human review is for another candidate")
        review_reason = f"human review {review.status}: " + ", ".join(issue.category for issue in review.issues)
        review_hash = _sha(review_path)
    width, height = ingest["probe"]["width"], ingest["probe"]["height"]
    turns = _read(job / "diarize.json")["data"].get("turns", [])
    segments = segments_from_trajectory(trajectory, turns, width, height)
    plan = {"schema_version": VERSION, "source_id": "source_" + ingest["source_hash"],
            "candidate_id": candidate_id, "story_id": candidate["story_id"],
            "source_range_s": [start, end], "output_aspect_ratio": "9:16",
            "source_dimensions": [width, height], "segments": segments,
            "review_reason": review_reason,
            "provenance": {"source_job_dir": str(job), "score_sha256": _sha(job / "score.json"),
                           "trajectory_path": str(trajectory_path), "trajectory_sha256": _sha(trajectory_path),
                           "diarize_sha256": _sha(job / "diarize.json"),
                           "review_decision_sha256": review_hash,
                           "signal": "cached_face_active_speaker_camera_trajectory", "media_sha256": None}}
    validate_plan(plan)
    output.mkdir(parents=True, exist_ok=True)
    diagnostic = output / "diagnostics"
    diagnostic.mkdir(exist_ok=True)
    samples = [("opening", start + .5), ("middle", (start + end) / 2), ("ending", end - .5)]
    for name, at in samples:
        source_frame = diagnostic / f"source_{name}.jpg"
        _extract_source_frame(media, at, source_frame)
        selected = next(seg for seg in segments if seg["source_start_s"] <= at < seg["source_end_s"] or
                        seg is segments[-1] and at <= seg["source_end_s"])
        _preview(source_frame, selected["crop_box"], diagnostic / f"proposed_{name}.jpg")
    old_crop_width = (height * 9 / 16) / width
    _preview(diagnostic / "source_opening.jpg", [(1 - old_crop_width) / 2, 0, old_crop_width, 1],
             diagnostic / "old_static_opening.jpg")
    (output / "framing_plan_v1.json").write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n")
    lines = ["# Framing Plan v1", "", f"Candidate `{candidate_id}` · source {start:.3f}–{end:.3f} s",
             f"Review reason: {review_reason}", "", "This is a proposal only; no timeline or video was changed.", "",
             "| Source range (s) | Speaker | View | Transition | Evidence |", "|---|---|---|---|---|"]
    lines += [f"| {s['source_start_s']:.3f}–{s['source_end_s']:.3f} | {s['speaker_id'] or 'unknown'} | {s['crop_box']} | {s['transition_mode']} | {s['reason']} ({s['confidence']}) |" for s in segments]
    lines += ["", "Opening source frame contains both speakers. The old fixed center crop excludes the active interviewer on the right; the cached camera trajectory targets the right-side speaker first, then shifts to the guest.",
              "", "Diagnostic images: `diagnostics/source_opening.jpg`, `old_static_opening.jpg`, `proposed_opening.jpg`, `proposed_middle.jpg`, `proposed_ending.jpg`.",
              "", "Speaker association is inferred from the cached trajectory and diarization; the plan needs human preview before renderer execution.", ""]
    (output / "framing_plan_v1.md").write_text("\n".join(lines))
    return plan


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-dir", required=True)
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--review-decision")
    args = parser.parse_args()
    plan = build_job_framing_plan(job_dir=args.job_dir, candidate_id=args.candidate_id,
                                  output_dir=args.output_dir, review_decision_path=args.review_decision)
    print(json.dumps({"segments": len(plan["segments"]), "output": str(Path(args.output_dir) / "framing_plan_v1.json")}))


if __name__ == "__main__":
    main()
