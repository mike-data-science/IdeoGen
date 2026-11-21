"""Reverse Edit Analyzer v1: discovery, alignment, short-only evidence, aggregation."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .aggregation import aggregate
from .alignment import align_with_details, stable_id
from .discovery import rank_candidates
from .diagnostics import build_diagnostics
from .human_review import validate_correction, with_human_correction
from .media import cheap_short_analysis, signature_from_media
from .short_only import analyze_short
from .signatures import GRID_MS, AssetSignature

SCHEMA_VERSION = "reverse_edit_analysis_v1"
ANALYZER_VERSION = "1.0.0"
ARTIFACT_NAME = "reverse_edit_analysis_v1.json"


def analyze(*, short: AssetSignature, mode: str, source: AssetSignature | None = None,
            candidate_sources: list[AssetSignature] | None = None,
            short_analysis: dict[str, Any] | None = None,
            short_transcript_segments: list[dict[str, Any]] | None = None,
            visual_candidates: list[dict[str, Any]] | None = None,
            creator_id: str | None = None, dataset_example_id: str | None = None,
            created_at: str | None = None, precomputed_evidence=None) -> dict[str, Any]:
    """Analyze precomputed signatures/artifacts; this call never invokes models.

    Candidate signatures are cheap to index as JSON. Only the highest-ranked
    two probable candidates undergo full temporal alignment.
    """
    if mode not in {"exact_source", "probable_source", "source_unavailable"}:
        raise ValueError("mode must be exact_source, probable_source or source_unavailable")
    if mode == "exact_source" and source is None:
        raise ValueError("exact_source requires source")
    if mode != "exact_source" and source is not None:
        raise ValueError("source is only valid in exact_source mode")
    if visual_candidates and mode != "exact_source":
        raise ValueError("local visual candidates require exact_source mode")
    ranked = []
    chosen = source
    resolution_evidence = []
    if mode == "exact_source":
        resolution_evidence = [{"kind": "explicit_source_reference", "source_id": source.asset_id}]
        resolution_confidence = 1.0  # identity was supplied; match confidence is separate
        status = "exact_source"
    elif mode == "probable_source":
        candidates = candidate_sources or []
        ranked = rank_candidates(short, candidates, limit=min(3, len(candidates)))
        by_id = {item.asset_id: item for item in candidates}
        viable = []
        for item in ranked[:2]:
            if item["score"] < .28:
                continue
            candidate = by_id[item["source_id"]]
            rows, removals, details = align_with_details(short, candidate)
            covered = sum(row["final_end_ms"] - row["final_start_ms"] for row in rows
                          if row["decision"] != "UNKNOWN") / max(1, short.duration_ms)
            if covered >= .5:
                viable.append((item["score"] * .4 + covered * .6, item, candidate, rows, removals, covered, details))
        viable.sort(key=lambda item: item[0], reverse=True)
        # Near-identical evidence for different sources is an abstention, not
        # permission to pick the lexically first library asset.
        if len(viable) > 1 and viable[0][0] - viable[1][0] < .05:
            viable = []
            resolution_evidence = [{"kind": "ambiguous_top_source_candidates"}]
        if viable:
            _, winner, chosen, prealigned, preremovals, covered, pre_details = max(viable, key=lambda item: item[0])
            status = "audio_only" if chosen.media_kind == "audio" else "probable_source"
            resolution_confidence = round(min(.85, winner["confidence"] * .55 + covered * .35), 4)
            resolution_evidence = [*winner["evidence"], {"kind": "fine_alignment_coverage", "value": round(covered, 4)}]
        else:
            status, resolution_confidence = "unavailable", 0.0
            if not resolution_evidence:
                resolution_evidence = [{"kind": "no_candidate_passed_shortlist_and_alignment_threshold"}]
    else:
        status, resolution_confidence = "unavailable", 0.0
        resolution_evidence = [{"kind": "source_not_supplied"}]

    rows, removals, transcript_details = (prealigned, preremovals, pre_details) if mode == "probable_source" and chosen else (
        align_with_details(short, chosen, visual_candidates=visual_candidates,precomputed_evidence=precomputed_evidence) if chosen else ([], [], {}))
    normalized = analyze_short(short_id=short.asset_id, duration_ms=short.duration_ms,
                               analysis=short_analysis, transcript_segments=short_transcript_segments,
                               alignment=rows, source_media_kind=chosen.media_kind if chosen else None,
                               short_visual_hashes=short.visual_hashes,
                               source_visual_hashes=chosen.visual_hashes if chosen else None)
    if chosen and chosen.audio_frames:
        for gap in removals:
            first, last = gap["source_start_ms"] // GRID_MS, gap["source_end_ms"] // GRID_MS
            frames = chosen.audio_frames[first:last]
            if len(frames) >= 2 and sum(not any(frame) for frame in frames) / len(frames) >= .7:
                normalized["audio_edits"].append({
                    "id": stable_id("audio_silence_gap", chosen.asset_id, gap["source_start_ms"], gap["source_end_ms"]),
                    "type": "silence_removal_candidate", "subtype": None,
                    "final_start_ms": next((row["final_end_ms"] for row in rows
                                             if row["source_end_ms"] == gap["source_start_ms"]), None),
                    "final_end_ms": next((row["final_start_ms"] for row in rows
                                           if row["source_start_ms"] == gap["source_end_ms"]), None),
                    "source": "derived", "confidence": round(gap["confidence"] * .75, 4),
                    "evidence": [{"kind": "low_energy_in_omitted_source_span", "removed_range_id": gap["id"],
                                  "silent_frame_fraction": round(sum(not any(frame) for frame in frames) / len(frames), 4)}],
                })
    zones, patterns = aggregate(short_id=short.asset_id, duration_ms=short.duration_ms,
                                short_analysis=normalized, alignment=rows, removed_ranges=removals,
                                transcript_segments=short_transcript_segments or [])
    diagnostics = build_diagnostics(short=short, source=chosen, alignment=rows, removed_ranges=removals,
                                    transcript_details=transcript_details)
    document = {
        "schema_version": SCHEMA_VERSION, "analyzer_version": ANALYZER_VERSION,
        "analysis_id": stable_id("reverse", short.asset_id, chosen.asset_id if chosen else "none", mode),
        "created_at": created_at or datetime.now(timezone.utc).isoformat(),
        "identities": {"creator_id": creator_id, "source_asset_id": chosen.asset_id if chosen else None,
                       "edited_short_id": short.asset_id, "dataset_example_id": dataset_example_id,
                       "human_correction_ids": [], "performance_data_ref": None},
        "mode": mode,
        "source_resolution": {"id": stable_id("source_resolution", short.asset_id, chosen.asset_id if chosen else "none"),
                              "status": status, "source_id": chosen.asset_id if chosen else None,
                              "confidence": resolution_confidence, "source": "human" if mode == "exact_source" else "derived",
                              "evidence": resolution_evidence},
        "candidate_rankings": ranked, "alignment_status": "available" if chosen else "unavailable",
        "alignment": rows, "removed_ranges": removals,
        **normalized, "retention_zones": zones, "editor_patterns": patterns,
        "diagnostics": diagnostics, "human_corrections": [],
        "limitations": ["Matched spans are approximate at 250 ms audio resolution or ASR word resolution.",
                        "Removed ranges are only internal gaps; no editor motive is inferred.",
                        "Retention zones are hypotheses, never measured audience retention.",
                        "Visual inserted-vs-source classification needs frame matching for confirmation."],
    }
    validate(document)
    return document


def validate(document: dict[str, Any]) -> None:
    if document.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported reverse edit schema")
    resolution = document.get("source_resolution") or {}
    if resolution.get("status") not in {"exact_source", "probable_source", "audio_only", "unavailable"}:
        raise ValueError("Invalid source resolution")
    if resolution["status"] == "unavailable" and (document.get("alignment") or document.get("removed_ranges")):
        raise ValueError("Unavailable source cannot have source edit decisions")
    items = [resolution, document.get("captions") or {}, *(document.get("candidate_rankings") or []),
             *(document.get("alignment") or []), *(document.get("removed_ranges") or []),
             *(document.get("headline") or []), *(document.get("visual_edits") or []),
             *(document.get("audio_edits") or []), *(document.get("retention_zones") or []),
             *(document.get("editor_patterns") or [])]
    for beat in (document.get("story") or {}).values():
        items.extend(beat)
    for item in items:
        if item.get("source") not in {"detector", "derived", "llm", "human"}:
            raise ValueError("Analysis item missing valid provenance source")
        confidence = item.get("confidence")
        if not isinstance(confidence, (float, int)) or not 0 <= confidence <= 1:
            raise ValueError("Analysis item missing confidence in [0,1]")
        if not isinstance(item.get("evidence"), list):
            raise ValueError("Analysis item missing evidence list")
    if any(item.get("decision") not in {"KEEP", "MOVE", "UNKNOWN"} for item in document.get("alignment") or []):
        raise ValueError("Invalid alignment decision")
    diagnostics = document.get("diagnostics") or {}
    if diagnostics and diagnostics.get("schema_version") != "1.0":
        raise ValueError("Unsupported alignment diagnostics schema")
    for key in ("per_evidence_similarity", "ambiguity", "ambiguous_phrase_warnings",
                "per_alignment_evidence", "unmatched_final_ranges", "unmatched_source_gaps"):
        for item in diagnostics.get(key) or []:
            if (item.get("source") not in {"detector", "derived", "llm", "human"}
                    or not isinstance(item.get("evidence"), list)
                    or not isinstance(item.get("confidence"), (int, float))
                    or not 0 <= item["confidence"] <= 1):
                raise ValueError("Diagnostic item missing provenance")
    for correction in document.get("human_corrections") or []:
        validate_correction(correction, document)


def save_analysis(document: dict[str, Any], directory: str | Path) -> Path:
    """Persist beside job artifacts; never silently replace an existing analysis."""
    return save_analysis_to_path(document, Path(directory) / ARTIFACT_NAME)


def save_analysis_to_path(document: dict[str, Any], path: str | Path) -> Path:
    """Exclusive, atomic publish to an explicit JSON path."""
    validate(document)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    try:
        temp.write_text(json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def load_analysis(path: str | Path) -> dict[str, Any]:
    document = json.loads(Path(path).read_text())
    validate(document)
    return document


def load_job_artifacts(job_dir: str | Path) -> dict[str, Any]:
    """Read existing checkpoint envelopes without modifying jobs or stages."""
    job_dir = Path(job_dir)
    result = {}
    for stage in ("ingest", "asr", "diarize", "events", "source_analysis"):
        path = job_dir / f"{stage}.json"
        if path.exists():
            payload = json.loads(path.read_text())
            result[stage] = payload.get("data", payload)
    return result


def analyze_media(*, short_path: str | Path, short_id: str, mode: str,
                  source_path: str | Path | None = None, source_id: str | None = None,
                  candidate_sources: list[AssetSignature] | None = None,
                  short_analysis: dict[str, Any] | None = None,
                  short_transcript_segments: list[dict[str, Any]] | None = None,
                  **metadata: Any) -> dict[str, Any]:
    """Small-media convenience entry point; no ASR/OCR/model downloads.

    For richer short-only results, pass existing source_analysis + ASR artifacts.
    """
    short = signature_from_media(short_path, asset_id=short_id,
                                 transcript_segments=short_transcript_segments)
    source = signature_from_media(source_path, asset_id=source_id or Path(source_path).stem) if source_path else None
    observations = short_analysis if short_analysis is not None else cheap_short_analysis(short_path)
    return analyze(short=short, mode=mode, source=source, candidate_sources=candidate_sources,
                   short_analysis=observations, short_transcript_segments=short_transcript_segments,
                   **metadata)


__all__ = ["AssetSignature", "analyze", "analyze_media", "signature_from_media", "rank_candidates", "save_analysis", "save_analysis_to_path", "load_analysis",
           "load_job_artifacts", "validate", "with_human_correction", "SCHEMA_VERSION"]
