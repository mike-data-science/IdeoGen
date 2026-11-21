#!/usr/bin/env python3
"""Index reviewed, locally saved clips for the IDEOGEN showcase."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath


def read_data(path):
    document = json.loads(path.read_text(encoding="utf-8"))
    return document.get("data", document)


def asset_url(value):
    parts = PurePosixPath(value)
    if not value or parts.is_absolute() or ".." in parts.parts or ":" in value or "\\" in value or value.startswith("."):
        raise ValueError("Showcase asset URLs must be relative to the publishing root")
    return value


def within_job(job, path):
    relative = Path(path)
    candidate = (job / relative).resolve()
    if not candidate.is_relative_to(job) or not candidate.is_file():
        raise ValueError("Render evidence is outside the saved job or missing")
    return candidate


def showcase_item(job, index, rights):
    ingest = read_data(job / "ingest.json")
    outputs = read_data(job / "render.json").get("outputs", [])
    score = read_data(job / "score.json").get("clips", [])
    output = next(item for item in outputs if item["clip"] == index)
    moment = score[output.get("source_clip_index", index)]
    video = within_job(job, output["path"])
    timeline = within_job(job, output["edit_timeline"])
    source = Path(ingest["media_path"])
    if not source.is_absolute():
        source = job / source
    evidence = read_data(timeline)
    with source.open("rb") as handle:
        source_hash = hashlib.file_digest(handle, "sha256").hexdigest()
    with video.open("rb") as handle:
        output_hash = hashlib.file_digest(handle, "sha256").hexdigest()
    return {
        "id": rights["id"],
        "source": {"id": rights.get("source_id", job.name), "sha256": source_hash},
        "source_range_s": [moment["start"], moment["end"]],
        "result": {"asset": asset_url(rights["result"]), "sha256": output_hash, "duration_s": output["duration"]},
        "continuous_excerpt": asset_url(rights["continuous_excerpt"]) if rights.get("continuous_excerpt") else None,
        "edit_timeline": {
            "schema_version": evidence.get("schema_version"),
            "retained_ranges_ms": evidence.get("edit_decisions", {}).get("retained_ranges_ms", []),
        },
        "checks": {
            "loudness_lufs": evidence.get("final_audio_loudness", {}).get("after", {}).get("input_i"),
            "true_peak_db": evidence.get("final_audio_loudness", {}).get("after", {}).get("input_tp"),
        },
        "rights": rights["rights"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jobs_dir", type=Path)
    parser.add_argument("rights_file", type=Path, help="JSON list of job_id, clip, id, rights, and relative asset URLs")
    parser.add_argument("output", type=Path)
    parser.add_argument("--include-internal", action="store_true", help="Build a private workspace manifest")
    args = parser.parse_args()
    rights = json.loads(args.rights_file.read_text(encoding="utf-8"))
    root = args.jobs_dir.resolve()
    accepted = {"owned", "licensed"}
    if args.include_internal:
        accepted.add("internal_only")
    items = []
    for record in rights:
        if record.get("rights") not in accepted:
            continue
        if record["rights"] != "internal_only" and not record.get("rights_record"):
            raise ValueError("Owned and licensed records must cite their rights documentation")
        job = (root / record["job_id"]).resolve()
        if job.parent != root:
            raise ValueError("Job identity must resolve directly under jobs_dir")
        items.append(showcase_item(job, record["clip"], record))
    if len({item["id"] for item in items}) != len(items):
        raise ValueError("Showcase item IDs must be unique")
    args.output.write_text(json.dumps({"version": 1, "items": items}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
