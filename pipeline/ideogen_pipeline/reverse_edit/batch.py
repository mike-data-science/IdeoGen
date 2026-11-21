"""Sequential Antonv1 dataset runner around the existing exact-source analyzer."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from . import load_analysis
from .compare import run_compare
from .preparation import file_fingerprint, prepare_asset
from .vocals import prepare_vocals

ORIGINS = {"manual": ("human_manual", True), "opus": ("opus", False),
           "submagic": ("submagic", False), "vizard": ("vizard", False)}
DEFAULT_ROOT = Path("/data/IDEOGEN/gold/Antonv1")
COLUMNS = ("short_id", "origin", "gold", "duration", "aligned_coverage",
           "transcript_coverage", "vocal_supported_coverage", "visual_supported_coverage",
           "KEEP_count", "MOVE_count", "unresolved_count", "removed_range_candidate_count",
           "warnings", "runtime", "cache_hits", "status", "result_path")


def discover(root: Path) -> tuple[Path, list[tuple[str, Path]]]:
    source_dir = root / "source"
    sources = sorted(p for p in source_dir.iterdir() if p.is_file()) if source_dir.is_dir() else []
    if len(sources) != 1:
        raise ValueError(f"Expected exactly one source file in {source_dir}; found {len(sources)}: "
                         + ", ".join(p.name for p in sources))
    shorts = [(folder, p) for folder in ORIGINS
              for p in sorted((root / folder).glob("*.mp4")) if p.is_file()]
    return sources[0], shorts


def _provenance(source: Path, short: Path, folder: str) -> dict[str, Any]:
    origin, gold = ORIGINS[folder]
    return {"source_id": source.stem, "short_id": short.stem, "origin": origin,
            "gold": gold, "media_fingerprints": {"source": file_fingerprint(source),
                                                 "short": file_fingerprint(short)}}


def _row(document: dict[str, Any], path: Path, status: str) -> dict[str, Any]:
    provenance = document["dataset_provenance"]
    diagnostics = document["diagnostics"]
    preparation = document.get("preparation") or {}
    vocal = preparation.get("vocal_extraction") or {}
    hits = {key: bool(preparation.get(key)) for key in (
        "source_asr_cache_hit", "source_signature_cache_hit", "short_asr_cache_hit",
        "short_signature_cache_hit", "short_observations_cache_hit", "source_prepared_reused")}
    hits["source_vocal_cache_hit"] = bool(vocal.get("source_cached"))
    hits["short_vocal_cache_hit"] = bool(vocal.get("short_cached"))
    decisions = [item.get("decision") for item in document.get("alignment", [])]
    return {"short_id": provenance["short_id"], "origin": provenance["origin"],
            "gold": provenance["gold"], "duration": round(document["short_duration_ms"] / 1000, 3),
            "aligned_coverage": diagnostics.get("aligned_coverage_percent"),
            "transcript_coverage": diagnostics.get("transcript_matched_coverage_percent"),
            "vocal_supported_coverage": diagnostics.get("vocal_audio_coverage_percent"),
            "visual_supported_coverage": diagnostics.get("visual_supported_coverage_percent"),
            "KEEP_count": decisions.count("KEEP"), "MOVE_count": decisions.count("MOVE"),
            "unresolved_count": decisions.count("UNKNOWN"),
            "removed_range_candidate_count": len(document.get("removed_ranges", [])),
            "warnings": document.get("batch_warnings", []),
            "runtime": document.get("batch_runtime_seconds"), "cache_hits": hits,
            "status": status, "result_path": str(path)}


def _write_summary(results: Path, source: Path, rows: list[dict[str, Any]],
                   failures: list[dict[str, str]], source_preparation: dict[str, Any]) -> None:
    results.mkdir(parents=True, exist_ok=True)
    payload = {"dataset_root": str(results.parent), "source_id": source.stem,
               "source_fingerprint": file_fingerprint(source), "source_preparation": source_preparation,
               "rows": rows, "failures": failures}
    json_path = results / "batch_summary.json"
    csv_path = results / "batch_summary.csv"
    json_temp = json_path.with_name(json_path.name + f".{os.getpid()}.tmp")
    csv_temp = csv_path.with_name(csv_path.name + f".{os.getpid()}.tmp")
    try:
        json_temp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
        with csv_temp.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS)
            writer.writeheader()
            for row in rows:
                writer.writerow({**row, "warnings": json.dumps(row["warnings"]),
                                 "cache_hits": json.dumps(row["cache_hits"], sort_keys=True)})
        os.replace(json_temp, json_path)
        os.replace(csv_temp, csv_path)
    finally:
        json_temp.unlink(missing_ok=True)
        csv_temp.unlink(missing_ok=True)


def run_batch(root: Path = DEFAULT_ROOT, *, force: bool = False) -> dict[str, Any]:
    root = root.resolve(strict=True)
    source, shorts = discover(root)
    results = root / "results"
    rows: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    pending = []
    for folder, short in shorts:
        output = results / folder / f"{short.stem}.reverse_edit_v1.json"
        provenance = _provenance(source, short, folder)
        if output.exists() and not force:
            try:
                existing = load_analysis(output)
                if existing.get("dataset_provenance") != provenance:
                    raise ValueError("valid result has different or missing dataset provenance; use --force")
                rows.append(_row(existing, output, "skipped_existing"))
                print(f"SKIP {folder}/{short.name}: valid result", flush=True)
                continue
            except (ValueError, KeyError, json.JSONDecodeError) as error:
                message = f"existing result cannot be reused ({error}); use --force"
                failures.append({"short_id": short.stem, "origin": folder, "error": message})
                print(f"FAIL {folder}/{short.name}: {message}", file=sys.stderr, flush=True)
                continue
        pending.append((folder, short, output, provenance))

    source_preparation: dict[str, Any] = {"prepared_once": False, "shorts_reusing_source": 0}
    if not pending and (results / "batch_summary.json").exists():
        try:
            previous = json.loads((results / "batch_summary.json").read_text())
            if previous.get("source_fingerprint") == file_fingerprint(source):
                source_preparation = previous.get("source_preparation") or source_preparation
        except (OSError, ValueError, json.JSONDecodeError):
            pass
    prepared_source = None
    prepared_vocals = None
    if pending:
        started = time.monotonic()
        prepared_source = prepare_asset(media_path=source, asset_id=source.stem, role="source",
                                        artifact_dir=results, include_visual=False, generate_asr=True,
                                        asr_progress=lambda _, message: print(f"[source ASR] {message}", flush=True))
        vocal_warning = None
        try:
            prepared_vocals = prepare_vocals(media_path=source, artifact_dir=results)
        except (RuntimeError, ValueError, FileNotFoundError, OSError) as error:
            vocal_warning = str(error)
        source_preparation = {"prepared_once": True, "shorts_reusing_source": len(pending),
                              "asr_cache_hit": prepared_source.asr_cache_hit,
                              "signature_cache_hit": prepared_source.cache_hit,
                              "vocal_cache_hit": prepared_vocals.cached if prepared_vocals else False,
                              "signature_artifact": str(prepared_source.signature_path),
                              "asr_artifact": str(prepared_source.asr_path) if prepared_source.asr_path else None,
                              "vocal_artifact": str(prepared_vocals.artifact_path) if prepared_vocals else None,
                              "vocal_warning": vocal_warning,
                              "runtime_seconds": round(time.monotonic() - started, 2)}
        print("Source prepared once; beginning sequential short analysis", flush=True)

    for index, (folder, short, output, provenance) in enumerate(pending, 1):
        print(f"[{index}/{len(pending)}] {folder}/{short.name}", flush=True)
        temp_output = output.with_name(output.stem + f".{os.getpid()}.tmp.json")
        try:
            run_compare(source_path=source, short_path=short, output_path=temp_output,
                        source_id=source.stem, short_id=short.stem,
                        source_artifact_dir=results, short_artifact_dir=results,
                        generate_asr=True, vocal_isolation=True, local_visual=True,
                        prepared_source=prepared_source, prepared_source_vocals=prepared_vocals,
                        source_vocal_warning=source_preparation.get("vocal_warning"),
                        result_provenance=provenance)
            document = load_analysis(temp_output)
            output.parent.mkdir(parents=True, exist_ok=True)
            if force:
                os.replace(temp_output, output)
            else:
                os.link(temp_output, output)
                temp_output.unlink()
            rows.append(_row(document, output, "processed"))
            print(f"DONE {folder}/{short.name}", flush=True)
        except Exception as error:
            failures.append({"short_id": short.stem, "origin": folder, "error": str(error)})
            print(f"FAIL {folder}/{short.name}: {error}", file=sys.stderr, flush=True)
        finally:
            temp_output.unlink(missing_ok=True)
            _write_summary(results, source, rows, failures, source_preparation)

    _write_summary(results, source, rows, failures, source_preparation)
    return {"processed": sum(row["status"] == "processed" for row in rows),
            "skipped": sum(row["status"] == "skipped_existing" for row in rows),
            "failures": failures, "summary_json": str(results / "batch_summary.json"),
            "summary_csv": str(results / "batch_summary.csv")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="reverse-edit-batch")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--force", action="store_true", help="replace existing results after successful analysis")
    args = parser.parse_args(argv)
    try:
        outcome = run_batch(args.root, force=args.force)
    except (FileNotFoundError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(outcome, indent=2))
    return 1 if outcome["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
