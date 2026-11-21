"""One exact source + one short; ASR runs only when explicitly requested."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

from . import analyze, save_analysis_to_path
from .preparation import PreparedAsset, prepare_asset, prepare_short_observations
from .vocals import PreparedVocals, prepare_vocals
from .visual_alignment import local_visual_candidates


def run_compare(*, source_path: str | Path, short_path: str | Path, output_path: str | Path,
                source_id: str | None = None, short_id: str | None = None,
                source_job_dir: str | Path | None = None, short_job_dir: str | Path | None = None,
                source_asr_path: str | Path | None = None, short_asr_path: str | Path | None = None,
                source_artifact_dir: str | Path | None = None, short_artifact_dir: str | Path | None = None,
                source_visual: bool = False, creator_id: str | None = None,
                dataset_example_id: str | None = None,
                generate_asr: bool = False, vocal_isolation: bool = False,
                local_visual: bool = False, prepared_source: PreparedAsset | None = None,
                prepared_source_vocals: PreparedVocals | None = None,
                source_vocal_warning: str | None = None,
                result_provenance: dict[str, Any] | None = None) -> dict[str, Any]:
    """Prepare/reuse signatures, compare, save JSON, return compact summary."""
    started = time.monotonic()
    output = Path(output_path).resolve()
    if output.suffix.lower() != ".json":
        raise ValueError("--output must be a JSON file path")
    if output.exists():
        raise FileExistsError(output)
    source_path, short_path = Path(source_path).resolve(strict=True), Path(short_path).resolve(strict=True)
    source = prepared_source or prepare_asset(
        media_path=source_path, asset_id=source_id or source_path.stem,
        role="source", artifact_dir=source_artifact_dir or output.parent,
        job_dir=source_job_dir, asr_path=source_asr_path,
        include_visual=source_visual, generate_asr=generate_asr,
        asr_progress=lambda f, m: print(f"[source ASR] {m}", file=sys.stderr, flush=True))
    if source.signature.asset_id != (source_id or source_path.stem):
        raise ValueError("Prepared source ID does not match requested source")
    short = prepare_asset(media_path=short_path, asset_id=short_id or short_path.stem,
                          role="short", artifact_dir=short_artifact_dir or output.parent,
                          job_dir=short_job_dir, asr_path=short_asr_path, include_visual=True,
                          generate_asr=generate_asr,
                          asr_progress=lambda f, m: print(f"[short ASR] {m}", file=sys.stderr, flush=True))
    observations, observations_path, observations_cached = prepare_short_observations(
        prepared=short, media_path=short_path, artifact_dir=short_artifact_dir or output.parent)
    warnings = list(dict.fromkeys([*source.warnings, *short.warnings]))
    baseline = None
    vocal_preparation: dict[str, Any] = {"requested": vocal_isolation, "available": False}
    if vocal_isolation:
        baseline = analyze(short=short.signature, mode="exact_source", source=source.signature,
                           short_analysis=observations, short_transcript_segments=short.transcript_segments)
        began = time.monotonic()
        try:
            if source_vocal_warning:
                raise RuntimeError(source_vocal_warning)
            source_vocals = prepared_source_vocals or prepare_vocals(
                media_path=source_path, artifact_dir=source_artifact_dir or output.parent)
            short_vocals = prepare_vocals(media_path=short_path,
                                          artifact_dir=short_artifact_dir or output.parent)
            source.signature.vocal_frames = source_vocals.frames
            short.signature.vocal_frames = short_vocals.frames
            source.signature.vocal_artifact_ref = str(source_vocals.artifact_path)
            short.signature.vocal_artifact_ref = str(short_vocals.artifact_path)
            vocal_preparation = {"requested": True, "available": True,
                                 "source_artifact": str(source_vocals.artifact_path),
                                 "short_artifact": str(short_vocals.artifact_path),
                                 "source_stem": str(source_vocals.stem_path),
                                 "short_stem": str(short_vocals.stem_path),
                                 "source_cached": source_vocals.cached or prepared_source_vocals is not None,
                                 "short_cached": short_vocals.cached,
                                 "model": source_vocals.model,
                                 "runtime_seconds": round(time.monotonic() - began, 2)}
        except (RuntimeError, ValueError, FileNotFoundError, OSError) as error:
            warnings.append(f"vocal_isolation_unavailable; raw_audio_asr_fallback: {error}")
            vocal_preparation = {"requested": True, "available": False,
                                 "runtime_seconds": round(time.monotonic() - began, 2),
                                 "warning": str(error)}
    document = analyze(short=short.signature, mode="exact_source", source=source.signature,
                       short_analysis=observations, short_transcript_segments=short.transcript_segments,
                       creator_id=creator_id, dataset_example_id=dataset_example_id)
    visual_preparation: dict[str, Any] = {"requested": local_visual, "available": False}
    visual_improved = []
    if local_visual:
        began = time.monotonic()
        try:
            candidates, visual_details = local_visual_candidates(
                source_path=source_path, short_path=short_path, alignment=document["alignment"],
                source_duration_ms=source.signature.duration_ms, short_duration_ms=short.signature.duration_ms)
            revised = analyze(short=short.signature, mode="exact_source", source=source.signature,
                              short_analysis=observations, short_transcript_segments=short.transcript_segments,
                              visual_candidates=candidates, creator_id=creator_id,
                              dataset_example_id=dataset_example_id)
            old_rows = [row for row in document["alignment"] if row["decision"] != "UNKNOWN"]
            for row in revised["alignment"]:
                if row["decision"] == "UNKNOWN" or not any(e.get("kind") == "visual_local_feature_match"
                                                            for e in row["evidence"]):
                    continue
                corroborated = [old for old in old_rows if min(old["final_end_ms"], row["final_end_ms"]) >
                                max(old["final_start_ms"], row["final_start_ms"]) and
                                abs((old["source_start_ms"] - old["final_start_ms"]) -
                                    (row["source_start_ms"] - row["final_start_ms"])) <= 800]
                visual_improved.append({"alignment_id": row["id"], "final_start_ms": row["final_start_ms"],
                                        "final_end_ms": row["final_end_ms"],
                                        "matched_visual_ranges_ms": [[e.get("final_start_ms", row["final_start_ms"]),
                                                                       e.get("final_end_ms", row["final_end_ms"])]
                                                                      for e in row["evidence"] if e.get("kind") == "visual_local_feature_match"],
                                        "effect": "corroborated_existing" if corroborated else "newly_supported",
                                        "baseline_confidence": max((old["confidence"] for old in corroborated), default=None),
                                        "visual_confidence": row["confidence"]})
            document = revised
            visual_preparation = {"requested": True, "available": True,
                                  "runtime_seconds": round(time.monotonic() - began, 2), **visual_details}
        except (RuntimeError, ValueError, OSError) as error:
            warnings.append(f"local_visual_unavailable; audio_asr_fallback: {error}")
            visual_preparation = {"requested": True, "available": False,
                                  "runtime_seconds": round(time.monotonic() - began, 2),
                                  "warning": str(error)}
    document["diagnostics"]["local_visual_search"] = visual_preparation
    document["diagnostics"]["spans_improved_by_visual_evidence"] = visual_improved
    if baseline is not None:
        base_rows = [row for row in baseline["alignment"] if row["decision"] != "UNKNOWN"]
        changed = []
        for row in document["alignment"]:
            if row["decision"] == "UNKNOWN" or not any(e.get("kind") == "vocal_audio_match" for e in row["evidence"]):
                continue
            corroborated = [old for old in base_rows if min(old["final_end_ms"], row["final_end_ms"]) >
                            max(old["final_start_ms"], row["final_start_ms"]) and
                            abs((old["source_start_ms"] - old["final_start_ms"]) -
                                (row["source_start_ms"] - row["final_start_ms"])) <= 800]
            changed.append({"alignment_id": row["id"], "final_start_ms": row["final_start_ms"],
                            "final_end_ms": row["final_end_ms"],
                            "effect": "corroborated_existing" if corroborated else "newly_supported",
                            "baseline_confidence": max((old["confidence"] for old in corroborated), default=None),
                            "vocal_confidence": row["confidence"]})
        document["diagnostics"]["spans_improved_by_vocal_evidence"] = changed
    document["diagnostics"]["vocal_extraction"] = vocal_preparation
    document["preparation"] = {
        "source_signature_artifact": str(source.signature_path),
        "short_signature_artifact": str(short.signature_path),
        "vocal_extraction": vocal_preparation,
        "local_visual_search": visual_preparation,
        "source_asr_artifact": str(source.asr_path) if source.asr_path else None,
        "short_asr_artifact": str(short.asr_path) if short.asr_path else None,
        "source_asr_cache_hit": source.asr_cache_hit,
        "short_asr_cache_hit": short.asr_cache_hit,
        "asr_provenance": {
            "source": {"model": (source.asr_data or {}).get("model"),
                       "language": (source.asr_data or {}).get("language"),
                       "word_count": (source.asr_data or {}).get("word_count")},
            "short": {"model": (short.asr_data or {}).get("model"),
                      "language": (short.asr_data or {}).get("language"),
                      "word_count": (short.asr_data or {}).get("word_count")}},
        "short_observations_artifact": str(observations_path),
        "source_signature_cache_hit": source.cache_hit,
        "source_prepared_reused": prepared_source is not None,
        "short_signature_cache_hit": short.cache_hit,
        "short_observations_cache_hit": observations_cached,
        "missing_evidence": {
            "source_asr": not bool(source.transcript_segments), "short_asr": not bool(short.transcript_segments),
            "short_ocr_visual_analysis": short.short_analysis is None,
            "source_visual_hashes": not bool(source.signature.visual_hashes),
        },
    }
    rows = document["alignment"]
    evidence = sorted({item.get("kind") for row in rows for item in row["evidence"] if item.get("kind")})
    if not source.signature.audio_frames and not source.signature.visual_hashes and not source.signature.transcript_words:
        warnings.append("source_has_no_alignment_evidence")
    if document["diagnostics"]["aligned_coverage"] < .5:
        warnings.append("low_aligned_coverage; review before treating omitted ranges as edits")
    if document["diagnostics"]["ambiguity"]:
        warnings.append("ambiguous_coarse_audio_matches; inspect diagnostics")
    if document["diagnostics"]["ambiguous_phrase_warnings"]:
        warnings.append("ambiguous_repeated_asr_phrases; inspect diagnostics")
    if document["diagnostics"]["raw_vocal_disagreements"]:
        warnings.append("raw_vocal_alignment_disagreement; inspect diagnostics")
    if document["diagnostics"]["vocal_asr_disagreements"]:
        warnings.append("vocal_asr_alignment_disagreement; inspect diagnostics")
    if document["diagnostics"]["visual_disagreements"]:
        warnings.append("visual_audio_asr_disagreement; inspect diagnostics")
    if visual_preparation.get("ambiguous_matches"):
        warnings.append("ambiguous_local_visual_matches; inspect diagnostics")
    if result_provenance is not None:
        document["dataset_provenance"] = result_provenance
    document["short_duration_ms"] = short.signature.duration_ms
    document["batch_runtime_seconds"] = round(time.monotonic() - started, 2)
    document["batch_warnings"] = warnings
    save_analysis_to_path(document, output)
    return {"output": str(output), "source_resolution": document["source_resolution"]["status"],
            "aligned_coverage_percent": document["diagnostics"]["aligned_coverage_percent"],
            "keep_spans": sum(row["decision"] == "KEEP" for row in rows),
            "move_spans": sum(row["decision"] == "MOVE" for row in rows),
            "unresolved_spans": sum(row["decision"] == "UNKNOWN" for row in rows),
            "removed_range_candidates": len(document["removed_ranges"]),
            "evidence_types": evidence, "warnings": warnings,
            "transcript_matched_coverage_percent": document["diagnostics"]["transcript_matched_coverage_percent"],
            "audio_only_coverage_percent": document["diagnostics"]["audio_only_coverage_percent"],
            "raw_audio_coverage_percent": document["diagnostics"]["raw_audio_coverage_percent"],
            "vocal_audio_coverage_percent": document["diagnostics"]["vocal_audio_coverage_percent"],
            "visual_supported_coverage_percent": document["diagnostics"]["visual_supported_coverage_percent"],
            "spans_improved_by_visual_evidence": visual_improved,
            "visual_disagreements": document["diagnostics"]["visual_disagreements"],
            "local_visual_search": visual_preparation,
            "spans_improved_by_vocal_evidence": document["diagnostics"].get("spans_improved_by_vocal_evidence", []),
            "raw_vocal_disagreements": document["diagnostics"]["raw_vocal_disagreements"],
            "vocal_asr_disagreements": document["diagnostics"]["vocal_asr_disagreements"],
            "weak_vocal_candidates_abstained": document["diagnostics"]["weak_vocal_candidates_abstained"],
            "vocal_extraction": vocal_preparation,
            "strong_asr_anchor_count": document["diagnostics"]["strong_asr_anchor_count"],
            "source_asr_artifact": str(source.asr_path) if source.asr_path else None,
            "short_asr_artifact": str(short.asr_path) if short.asr_path else None,
            "source_asr_cache_hit": source.asr_cache_hit,
            "short_asr_cache_hit": short.asr_cache_hit,
            "source_signature_artifact": str(source.signature_path),
            "short_signature_artifact": str(short.signature_path),
            "short_observations_artifact": str(observations_path),
            "source_signature_cache_hit": source.cache_hit,
            "short_signature_cache_hit": short.cache_hit,
            "short_observations_cache_hit": observations_cached}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="reverse-edit-compare")
    parser.add_argument("--source", required=True)
    parser.add_argument("--short", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-id")
    parser.add_argument("--short-id")
    parser.add_argument("--source-job-dir")
    parser.add_argument("--short-job-dir")
    parser.add_argument("--source-asr")
    parser.add_argument("--short-asr")
    parser.add_argument("--generate-asr", action="store_true", help="run existing IDEOGEN AsrStage only if no valid ASR is cached")
    parser.add_argument("--vocal-isolation", action="store_true", help="optionally extract/cache Demucs vocal stems as separate alignment evidence")
    parser.add_argument("--local-visual", action="store_true", help="sample candidate source windows and compare crop-tolerant ORB features")
    parser.add_argument("--source-artifact-dir")
    parser.add_argument("--short-artifact-dir")
    parser.add_argument("--source-visual", action="store_true", help="also sample source frames (off by default for long media)")
    parser.add_argument("--creator-id")
    parser.add_argument("--dataset-example-id")
    args = parser.parse_args(argv)
    try:
        summary = run_compare(source_path=args.source, short_path=args.short, output_path=args.output,
                              source_id=args.source_id, short_id=args.short_id,
                              source_job_dir=args.source_job_dir, short_job_dir=args.short_job_dir,
                              source_asr_path=args.source_asr, short_asr_path=args.short_asr,
                              source_artifact_dir=args.source_artifact_dir, short_artifact_dir=args.short_artifact_dir,
                              source_visual=args.source_visual, creator_id=args.creator_id,
                              dataset_example_id=args.dataset_example_id, generate_asr=args.generate_asr,
                              vocal_isolation=args.vocal_isolation, local_visual=args.local_visual)
    except (FileNotFoundError, FileExistsError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
