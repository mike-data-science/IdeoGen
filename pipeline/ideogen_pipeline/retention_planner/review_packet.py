"""Read-only human review packet for a completed experimental render route."""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
from pathlib import Path

from ..file_hash import sha256_file as _sha

from PIL import Image, ImageDraw

from .contracts import PlannerDecision, PlannerInput, RenderRoute

VERSION = "human_review_packet_v1"
REVIEW_STATES = frozenset({"pending_review", "approved", "needs_fix", "rejected"})
ISSUE_CATEGORIES = frozenset({"story", "opening", "semantic_join", "audio_join", "captions",
                              "framing", "visual_join", "ending", "other"})


def _read(path: Path) -> dict:
    return json.loads(path.read_text())




def validate_review_decision(value: dict) -> dict:
    """Validate a separate human response without changing the frozen packet."""
    if not isinstance(value, dict) or value.get("status") not in REVIEW_STATES:
        raise ValueError("unknown human review status")
    if not isinstance(value.get("issues"), list):
        raise ValueError("issues must be a list")
    for issue in value["issues"]:
        if not isinstance(issue, dict) or issue.get("category") not in ISSUE_CATEGORIES:
            raise ValueError("unknown issue category")
        stamp = issue.get("timestamp_s")
        if stamp is not None and (isinstance(stamp, bool) or not isinstance(stamp, (int, float))
                                  or not math.isfinite(stamp) or stamp < 0):
            raise ValueError("invalid issue timestamp")
        if not isinstance(issue.get("note", ""), str):
            raise ValueError("issue note must be text")
    if not isinstance(value.get("reviewer_notes", ""), str):
        raise ValueError("reviewer_notes must be text")
    return value


def review_moments(duration_s: float, spans_ms: list[list[int]], *, max_joins: int = 8) -> list[dict]:
    if not isinstance(duration_s, (int, float)) or duration_s <= 0:
        raise ValueError("render duration must be positive")
    if not spans_ms:
        raise ValueError("timeline has no retained ranges")
    moments = [{"kind": "opening", "timestamp_s": round(min(0.5, duration_s / 4), 3)}]
    joins = []
    cursor = 0.0
    for start, end in spans_ms[:-1]:
        cursor += (end - start) / 1000
        joins.append(round(cursor, 3))
    if len(joins) > max_joins:
        indices = sorted({round(i * (len(joins) - 1) / (max_joins - 1)) for i in range(max_joins)})
        joins = [joins[i] for i in indices]
    moments.extend({"kind": "edit_join", "timestamp_s": value} for value in joins)
    if not joins:
        moments.append({"kind": "middle", "timestamp_s": round(duration_s / 2, 3)})
    moments.append({"kind": "ending", "timestamp_s": round(max(duration_s - 0.5, duration_s * .75), 3)})
    return moments


def _probe(mp4: Path) -> dict:
    proc = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                           "format=duration:stream=codec_type,width,height,duration", "-of", "json", str(mp4)],
                          capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


def _audio_level(mp4: Path) -> dict:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp4), "-vn",
                           "-af", "volumedetect", "-f", "null", "-"],
                          capture_output=True, text=True)
    if proc.returncode:
        return {"decoded": False, "non_silent": None, "mean_db": None, "max_db": None}
    def level(name: str) -> float | None:
        match = re.search(rf"{name}:\s*(-?(?:inf|\d+(?:\.\d+)?))\s*dB", proc.stderr)
        return float(match.group(1)) if match else None
    mean, maximum = level("mean_volume"), level("max_volume")
    return {"decoded": True, "non_silent": maximum is not None and math.isfinite(maximum),
            "mean_db": mean, "max_db": maximum}


def _frame(mp4: Path, at_s: float, output: Path) -> dict:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(at_s),
                           "-i", str(mp4), "-frames:v", "1", "-vf", "scale=360:-2",
                           "-y", str(output)], capture_output=True, text=True)
    if proc.returncode or not output.is_file():
        raise RuntimeError(f"frame extraction failed at {at_s:.3f}s: {proc.stderr.strip()}")
    with Image.open(output) as frame:
        gray = frame.convert("L")
        pixels = list(gray.resize((36, 64)).get_flattened_data())
    return {"path": str(output), "near_black_fraction": round(sum(v < 16 for v in pixels) / len(pixels), 3)}


def _contact_sheet(frames: list[Path], output: Path) -> None:
    loaded = [Image.open(path).convert("RGB") for path in frames]
    try:
        width = max(item.width for item in loaded)
        height = max(item.height for item in loaded)
        sheet = Image.new("RGB", (width * len(loaded), height + 34), "#222222")
        draw = ImageDraw.Draw(sheet)
        for index, (path, frame) in enumerate(zip(frames, loaded)):
            sheet.paste(frame, (index * width, 34))
            draw.text((index * width + 8, 8), path.stem, fill="white")
        sheet.save(output, quality=88)
    finally:
        for item in loaded:
            item.close()


def build_review_packet(*, route_path: str | Path, timeline_path: str | Path,
                        validation_path: str | Path, mp4_path: str | Path,
                        output_dir: str | Path, review_notes: list[dict] | None = None) -> dict:
    """Produce a packet and diagnostic frames; never write to source render files."""
    route_path, timeline_path, validation_path, mp4_path, output_dir = map(
        lambda item: Path(item).resolve(), (route_path, timeline_path, validation_path, mp4_path, output_dir))
    if output_dir.exists():
        raise FileExistsError(f"review packet output already exists: {output_dir}")
    for path in (route_path, timeline_path, validation_path, mp4_path):
        if not path.is_file():
            raise FileNotFoundError(path)
    route = RenderRoute.from_dict(_read(route_path))
    if route.status != "rendered" or route.pre_render_safety["gate_decision"] != "safe":
        raise ValueError("review packet requires a completed safe render route")
    if (Path(route.timeline_output_path).resolve() != timeline_path or
            Path(route.renderer_validation_path).resolve() != validation_path or
            Path(route.render_output_path).resolve() != mp4_path):
        raise ValueError("supplied artifacts differ from render route references")
    decision_path = Path(route.decision_path)
    if _sha(decision_path) != route.decision_hash or _sha(Path(route.selected_plan_path)) != route.selected_plan_hash:
        raise ValueError("decision or selected plan hash mismatch")
    if _sha(timeline_path) != route.provenance.get("timeline_sha256"):
        raise ValueError("timeline hash mismatch")
    decision = PlannerDecision.from_dict(_read(decision_path))
    planner_input = PlannerInput.from_dict(_read(decision_path.parent / "planner_input.json"))
    timeline, validation = _read(timeline_path), _read(validation_path)
    if route.selected_variant_id != decision.selected_variant_id or planner_input.story_id != decision.story_id:
        raise ValueError("route, decision, and planner input identity mismatch")
    if validation.get("render_sha256") and validation["render_sha256"] != _sha(mp4_path):
        raise ValueError("render hash mismatch")
    spans_ms = timeline.get("edit_decisions", {}).get("retained_ranges_ms") or []
    spans = [[round(a / 1000, 3), round(b / 1000, 3)] for a, b in spans_ms]
    if spans != validation.get("retained_source_spans"):
        raise ValueError("timeline and validation retained spans disagree")
    probe = _probe(mp4_path)
    streams = probe.get("streams", [])
    duration = float(probe.get("format", {}).get("duration") or 0)
    if duration <= 0 or not any(s.get("codec_type") == "video" for s in streams):
        raise ValueError("rendered MP4 is unreadable or has no video")
    audio_present = any(s.get("codec_type") == "audio" for s in streams)
    audio = _audio_level(mp4_path) if audio_present else {"decoded": False, "non_silent": False,
                                                           "mean_db": None, "max_db": None}
    video_duration = next((float(s["duration"]) for s in streams if s.get("codec_type") == "video" and s.get("duration")), None)
    audio_duration = next((float(s["duration"]) for s in streams if s.get("codec_type") == "audio" and s.get("duration")), None)
    moments = review_moments(duration, spans_ms)
    notes = review_notes or []
    for note in notes:
        validate_review_decision({"status": "pending_review", "issues": [note], "reviewer_notes": ""})
    output_dir.mkdir(parents=True)
    frame_dir = output_dir / "review_frames"
    frame_dir.mkdir()
    frame_info = []
    for index, moment in enumerate(moments):
        name = f"{index + 1:02d}_{moment['kind']}.jpg"
        result = _frame(mp4_path, min(moment["timestamp_s"], max(duration - .05, 0)), frame_dir / name)
        frame_info.append({**moment, **result})
    contact = output_dir / "review_contact_sheet.jpg"
    _contact_sheet([Path(item["path"]) for item in frame_info], contact)
    captions = timeline.get("tracks", {}).get("captions", [])
    caption_words = sum(len(track.get("words", [])) for track in captions)
    packet = {
        "schema_version": VERSION, "review_status": "pending_review",
        "source": {"job_dir": route.provenance.get("source_job_dir"),
                   "candidate_id": planner_input.provenance.get("candidate_id"),
                   "story_id": planner_input.story_id, "source_id": planner_input.source_id,
                   "source_range_s": planner_input.story_source_range},
        "planner_decision": {"selected_variant_id": decision.selected_variant_id,
                             "fallback_variant_id": decision.fallback_variant_id,
                             "safety_status": decision.selected_safety_status,
                             "reason": decision.reason},
        "render": {"planned_duration_s": validation.get("planned_duration_s"), "actual_duration_s": duration,
                   "av_delta_s": abs(video_duration - audio_duration) if video_duration is not None and audio_duration is not None else None,
                   "retained_source_spans": spans, "executed_cuts": validation.get("executed_cuts", []),
                   "caption_status": validation.get("caption_status"), "caption_word_count": caption_words,
                   "renderer_fallback": validation.get("renderer_fallback"),
                   "renderer_error": route.provenance.get("error"), "mp4_path": str(mp4_path)},
        "technical_checks": {"mp4_readable": True, "video_stream": True, "audio_stream": audio_present,
                             "audio": audio, "duration_positive": True,
                             "frame_extraction": True, "frames": frame_info,
                             "captions_evidence": caption_words > 0 and validation.get("caption_status") is not None,
                             "retained_spans_match_timeline": True},
        "review_moments": moments, "review_notes": notes,
        "provenance": {"decision_sha256": route.decision_hash,
                       "selected_plan_sha256": route.selected_plan_hash,
                       "timeline_sha256": _sha(timeline_path), "render_route_sha256": _sha(route_path),
                       "render_sha256": _sha(mp4_path), "route_path": str(route_path)},
        "contact_sheet_path": str(contact),
    }
    (output_dir / "review_packet.json").write_text(json.dumps(packet, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    lines = ["# Human Review Packet v1", "", f"Status: **pending_review** · Candidate: `{packet['source']['candidate_id']}`",
             "", f"Story: `{planner_input.story_id}` · source {planner_input.story_source_range} s",
             f"Variant: `{decision.selected_variant_id}` · fallback: `{decision.fallback_variant_id}` · safety: **{decision.selected_safety_status}**",
             f"Decision reason: {decision.reason}",
             f"Render: {validation.get('planned_duration_s')} s planned / {duration:.3f} s actual / {packet['render']['av_delta_s']:.3f} s A/V delta",
             f"Retained spans: {spans} · executed cuts: {len(packet['render']['executed_cuts'])}",
             f"Captions: {validation.get('caption_status')} ({caption_words} words) · renderer fallback: {validation.get('renderer_fallback')}",
             f"Technical: video present; audio present={audio_present}; non-silent={audio['non_silent']}; frames extracted.",
             "", "## Review moments", ""]
    lines += [f"- {item['kind']}: {item['timestamp_s']:.3f} s — `{Path(frame['path']).name}`"
              for item, frame in zip(moments, frame_info)]
    lines += ["", f"[Contact sheet]({contact.name})", "", "## Factual review notes", ""]
    lines += [f"- {n['category']} at {n.get('timestamp_s', 0):.3f} s: {n.get('note', '')}" for n in notes] or ["- None supplied."]
    lines += ["", "## Provenance hashes", "", f"- Decision: `{route.decision_hash}`",
              f"- Selected plan: `{route.selected_plan_hash}`", f"- Timeline: `{_sha(timeline_path)}`",
              f"- Render route: `{_sha(route_path)}`"]
    lines += ["", "## Human checklist", "", "- [ ] Story: opening understandable, context sufficient, payoff preserved, ending complete, no semantic jump", "- [ ] Audio: joins natural, no click/clipping, no word cut", "- [ ] Captions: words correct, timing and placement readable", "- [ ] Framing: active speaker and important face/object visible", "- [ ] Visual: cuts and continuity acceptable", "", "- [ ] Approve", "- [ ] Needs fix", "- [ ] Reject", "", "Record the decision separately; this packet is immutable evidence.", ""]
    (output_dir / "review_packet.md").write_text("\n".join(lines))
    return packet


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("route", "timeline", "validation", "mp4", "output_dir"):
        parser.add_argument("--" + flag.replace("_", "-"), required=True)
    parser.add_argument("--review-note", action="append", nargs=3, metavar=("CATEGORY", "TIMESTAMP_S", "NOTE"), default=[])
    args = parser.parse_args()
    notes = [{"category": category, "timestamp_s": float(at), "note": note}
             for category, at, note in args.review_note]
    packet = build_review_packet(route_path=args.route, timeline_path=args.timeline,
                                 validation_path=args.validation, mp4_path=args.mp4,
                                 output_dir=args.output_dir, review_notes=notes)
    print(json.dumps({"packet": str(Path(args.output_dir) / "review_packet.json"),
                      "status": packet["review_status"]}))


if __name__ == "__main__":
    main()
