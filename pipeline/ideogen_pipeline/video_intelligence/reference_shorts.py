"""Compact source mappings from existing Dataset records and generated timelines."""
from dataclasses import asdict
import json
import hashlib
import math
from pathlib import Path
from urllib.parse import quote

from ..dataset_factory.importers import timeline_to_alignment, reverse_edit_to_alignment


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _range(value):
    return isinstance(value, list) and len(value) == 2 and all(_number(x) for x in value) and 0 <= value[0] < value[1]


def project_alignment(alignment: dict | None) -> dict:
    result = {"mapping_state": "unavailable", "confidence": None, "retained_source_spans": [],
              "verified_removed_spans": [], "candidate_gaps": [], "reordered_spans": [],
              "alignment_state": "unavailable", "source_mapping_method": "unknown", "method": None, "abstentions": []}
    if not isinstance(alignment, dict):
        return result
    known = alignment.get("status") == "known_generation"
    method = alignment.get("method")
    result["source_mapping_method"] = {"edit_timeline_source_mapping": "edit_timeline", "reverse_edit": "reverse_edit",
        "generated_source_mapping": "generated_source_mapping", "imported_alignment": "imported_alignment"}.get(method, "unknown")
    spans = []
    rows = alignment.get("aligned_spans") or []
    for row in rows:
        if row.get("decision") not in {"KEEP", "MOVE"} or not _range(row.get("source_s")):
            continue
        span = {"source_start_s": row["source_s"][0], "source_end_s": row["source_s"][1]}
        if _range(row.get("output_s")):
            span.update(short_start_s=row["output_s"][0], short_end_s=row["output_s"][1])
        confidence = row.get("confidence")
        span["confidence"] = confidence if _number(confidence) and 0 <= confidence <= 1 else None
        span["evidence_type"] = "known_generation" if known else "verified_alignment" if alignment.get("status") == "verified_alignment" else "alignment_observation"
        spans.append(span)
        if row.get("decision") == "MOVE":
            result["reordered_spans"].append(dict(span))
    result.update(retained_source_spans=spans, method=alignment.get("method"), abstentions=alignment.get("abstentions") or [])
    if not spans and alignment.get("status") in {"weak", "uncertain"}:
        result.update(alignment_state="uncertain", mapping_state="partial_alignment")
    if spans:
        # Generic 'aligned' results remain partial; explicit verification is never inferred from a score.
        result["mapping_state"] = "exact_known_generation" if known else "verified_alignment" if alignment.get("status") == "verified_alignment" else "partial_alignment"
        result["alignment_state"] = "known_generation" if known else "verified" if alignment.get("status") == "verified_alignment" else "uncertain" if alignment.get("status") in {"weak", "uncertain"} else "partial"
        confidences = [span["confidence"] for span in spans]
        result["confidence"] = min(confidences) if all(value is not None for value in confidences) else None
    for row in alignment.get("gaps") or []:
        if not _range(row.get("source_s")):
            continue
        gap = {"source_start_s": row["source_s"][0], "source_end_s": row["source_s"][1],
               "classification": row.get("classification") or "unresolved_gap", "confidence": row.get("confidence") if _number(row.get("confidence")) and 0 <= row["confidence"] <= 1 else None,
               "evidence_type": "verified_removal" if row.get("classification") == "verified_removed_gap" else "unresolved_gap"}
        result["verified_removed_spans" if row.get("classification") == "verified_removed_gap" else "candidate_gaps"].append(gap)
    return result


def _cached_documents(root: Path) -> tuple[dict[str, dict], dict[str, Path]]:
    """Read small hash-verified cached JSON; never scan/hash the source media."""
    documents, available = {}, {}
    for row in reversed(_rows(root / "local_cache_index_v1.jsonl")):
        uri, path = row.get("uri"), Path(row.get("local_path") or "")
        if not uri or uri in available or not path.is_file():
            continue
        available[uri] = path
        if path.stat().st_size > 8 * 1024 * 1024:
            continue
        try:
            with path.open("rb") as stream:
                if stream.read(1) != b"{":
                    continue
            raw = path.read_bytes()
            if uri != "artifact:sha256:" + hashlib.sha256(raw).hexdigest():
                continue
            document = json.loads(raw)
            if isinstance(document, dict):
                documents[uri] = document
        except (OSError, ValueError):
            continue
    return documents, available


def _example_mapping(example: dict | None, documents: dict, job_id: str | None) -> tuple[dict, str | None]:
    if not example:
        return project_alignment(None), None
    refs = example.get("provenance", {}).get("artifact_refs", {})
    ref = refs.get("timeline")
    ref = ref.get("uri") if isinstance(ref, dict) else ref
    timeline = documents.get(ref)
    if timeline and (not job_id or timeline.get("source_job_id") == job_id):
        try:
            alignment = asdict(timeline_to_alignment(timeline))
            alignment["gaps"] = example.get("source_alignment", {}).get("gaps") or []
            return project_alignment(alignment), ref
        except (ValueError, KeyError, TypeError, IndexError):
            pass
    if example.get("source_alignment", {}).get("aligned_spans"):
        return project_alignment(example["source_alignment"]), None
    reverse = refs.get("reverse_edit")
    reverse = reverse.get("uri") if isinstance(reverse, dict) else reverse
    if reverse in documents:
        try:
            validated = refs.get("validated_gaps")
            validated = validated.get("uri") if isinstance(validated, dict) else validated
            return project_alignment(asdict(reverse_edit_to_alignment(documents[reverse], documents.get(validated)))), reverse
        except (ValueError, KeyError, TypeError):
            pass
    return project_alignment(example.get("source_alignment")), None


def project_reference_shorts(identity, registry_root: Path, jobs: list, *, cached_documents=None) -> list[dict]:
    sources = set(identity.dataset_source_ids)
    examples = _rows(registry_root / "training_examples_v1.jsonl") if sources else []
    shorts = [row for row in _rows(registry_root / "shorts_v1.jsonl") if row.get("source_id") in sources] if sources else []
    documents, available = (cached_documents if cached_documents is not None else _cached_documents(registry_root)) if shorts else ({}, {})
    labels = _rows(registry_root / "human_labels_v1.jsonl") if shorts else []
    preferences = _rows(registry_root / "preferences_v1.jsonl") if shorts else []
    performance = _rows(registry_root / "performance_v1.jsonl") if shorts else []
    result = []
    for index, short in enumerate(sorted(shorts, key=lambda row: row["short_id"]), 1):
        matches = [row for row in examples if row.get("source_id") == short["source_id"] and row.get("short_id") == short["short_id"]]
        matches.sort(key=lambda row: (row.get("created_at", ""), row.get("example_id", "")), reverse=True)
        mapping, artifact = _example_mapping(matches[0] if matches else None, documents, short.get("provenance", {}).get("job_id"))
        if mapping["alignment_state"] == "unavailable":
            # A cached generated mapping must name the exact rendered bytes, not a similar clip/story.
            for uri, document in documents.items():
                if document.get("provenance", {}).get("render_sha256") != short.get("media", {}).get("sha256"):
                    continue
                retained = document.get("render", {}).get("retained_source_spans_s")
                if not retained or not all(_range(span) for span in retained):
                    continue
                planned = document.get("render", {}).get("planned_duration_s")
                if not _number(planned) or abs(sum(end - start for start, end in retained) - planned) > .01:
                    continue
                cursor, aligned = 0, []
                for start, end in retained:
                    aligned.append({"source_s": [start, end], "output_s": [cursor, round(cursor + end - start, 6)], "decision": "KEEP", "confidence": 1})
                    cursor = round(cursor + end - start, 6)
                mapping = project_alignment({"status": "known_generation", "method": "generated_source_mapping", "aligned_spans": aligned,
                    "abstentions": ["independent_reverse_edit_not_run"]})
                artifact = uri
                break
        name = short.get("provenance", {}).get("display_name") or short.get("provenance", {}).get("title") or f"Reference short {index}"
        document = documents.get(artifact, {})
        captions = document.get("tracks", {}).get("captions") or []
        opening = " ".join(str(word.get("text") or "") for word in (captions[0].get("words") or [])[:9]).strip() if captions else ""
        title = short.get("provenance", {}).get("display_title") or opening or document.get("variant_id", "").replace("_", " ").capitalize() or name
        result.append({"short_id": short["short_id"], "display_name": name, "origin": short.get("origin", "unknown"),
                       "duration_s": short.get("duration_s"), **mapping,
                       "display_title": title, "platform": short.get("platform"), "thumbnail_url": None, "media_url": None,
                       "learning": {"example": bool(matches), "review": any(row.get("short_id") == short["short_id"] for row in labels) or any(row.get("human_labels") for row in matches),
                           "preference": any(short["short_id"] in (row.get("short_a_id"), row.get("short_b_id")) for row in preferences),
                           "performance": any(row.get("short_id") == short["short_id"] for row in performance)},
                       "provenance": {"relationship": "dataset_source_id", "source_id": short["source_id"],
                                      "artifact_ref": artifact, "example_id": matches[0].get("example_id") if matches else None}})
        media = short.get("media", {})
        if media.get("uri") in available:
            result[-1].update(media_url=f"/api/dataset/media/{media['sha256']}", thumbnail_url=f"/api/dataset/media/{media['sha256']}/thumbnail")
    # Read only explicit renderer output links; neither titles nor nearby filenames establish relationships.
    for job in jobs:
        try:
            render = json.loads((job.dir / "render.json").read_text())
        except (OSError, ValueError):
            continue
        render = render.get("data", render)
        for output in render.get("outputs", []):
            short_id = f"job:{job.id}:clip:{output.get('clip')}"
            mapping = project_alignment(None)
            path = Path(output.get("edit_timeline") or "")
            if not path.is_absolute():
                path = job.dir / path
            try:
                if not path.resolve().is_relative_to(job.dir.resolve()):
                    raise ValueError("Timeline outside source job")
                timeline = json.loads(path.read_text())
                if timeline.get("source_job_id") != job.id:
                    raise ValueError("Timeline belongs to a different source")
                mapping = project_alignment(asdict(timeline_to_alignment(timeline)))
            except (OSError, ValueError, KeyError, TypeError, IndexError):
                pass
            media_url = None
            media_path = Path(output.get("path") or "")
            if media_path.is_file():
                try:
                    relative = media_path.resolve().relative_to(job.dir.resolve())
                    media_url = f"/media/jobs/{quote(job.id, safe='')}/{quote(relative.as_posix(), safe='/')}"
                except ValueError:
                    pass
            result.append({"short_id": short_id, "display_name": output.get("title") or f"Generated clip {output.get('clip')}",
                           "origin": "ideogen", "duration_s": output.get("duration"), **mapping,
                           "display_title": output.get("title") or f"Generated clip {output.get('clip')}", "platform": None,
                           "media_url": media_url,
                           "thumbnail_url": None, "learning": {key: False for key in ("example", "review", "preference", "performance")},
                           "provenance": {"relationship": "render_output", "job_id": job.id, "clip": output.get("clip")}})
    return sorted(result, key=lambda row: row["short_id"])


def project_reference_detail(registry_root: Path, short_id: str, source_ids: list[str]) -> dict:
    """Recorded short-specific evidence only; source observations remain separate."""
    examples = [row for row in _rows(registry_root / "training_examples_v1.jsonl")
                if row.get("short_id") == short_id and row.get("source_id") in source_ids]
    examples.sort(key=lambda row: (row.get("created_at", ""), row.get("example_id", "")))
    example = examples[-1] if examples else None
    evidence = {name: example.get(name) if example else None
                for name in ("story_dna", "edit_dna", "visual_dna", "caption_dna", "audio_dna")}
    captions = []
    if example:
        documents, _ = _cached_documents(registry_root)
        ref = example.get("provenance", {}).get("artifact_refs", {}).get("timeline")
        ref = ref.get("uri") if isinstance(ref, dict) else ref
        for track in documents.get(ref, {}).get("tracks", {}).get("captions", []):
            captions.extend(track.get("words", []))
    return {"schema_version": "reference_short_detail_v1", "short_id": short_id,
            "example_id": example.get("example_id") if example else None,
            "evidence": evidence, "caption_words": captions,
            "reviews": [row["label"] for row in _rows(registry_root / "human_labels_v1.jsonl")
                        if row.get("short_id") == short_id and isinstance(row.get("label"), dict)],
            "performance": [row for row in _rows(registry_root / "performance_v1.jsonl") if row.get("short_id") == short_id],
            "provenance": example.get("provenance", {}) if example else {}}
