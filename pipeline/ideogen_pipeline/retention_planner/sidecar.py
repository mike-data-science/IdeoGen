"""Explicit, non-rendering CLI for one completed Clip Selection v2 job.

Normal pipeline stages never import this module. Guard code is packaged with
the planner and requires no Gold workspace code at runtime.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from ..file_hash import sha256_file as _sha256

from .contracts import PlannerDecision
from .input_adapter import planner_input_from_job_candidate
from .orchestrator import run_experimental_planner

VERSION = "experimental_planner_sidecar_v1"
_REQUIRED_CHECKPOINTS = ("score", "ingest", "diarize", "source_analysis")




def _checkpoint(job_dir: Path, stage: str) -> tuple[Path, dict]:
    path = job_dir / f"{stage}.json"
    if not path.is_file():
        raise FileNotFoundError(f"required completed job artifact is missing: {path}")
    envelope = json.loads(path.read_text())
    if envelope.get("stage") != stage or not isinstance(envelope.get("data"), dict):
        raise ValueError(f"{path} is not a completed {stage} checkpoint")
    return path, envelope["data"]


def _reject_gold_path(path: Path, label: str) -> None:
    if "gold" in (part.lower() for part in path.parts) or "manual_short" in str(path).lower():
        raise ValueError(f"{label} must not point to Gold/manual edit data")


def run_sidecar(*, job_dir: str | Path, candidate_id: str, output_dir: str | Path) -> PlannerDecision:
    """Run once for one already-selected clip; fail if the output path exists."""
    job_dir, output_dir = Path(job_dir).resolve(), Path(output_dir).resolve()
    _reject_gold_path(job_dir, "job_dir")
    _reject_gold_path(output_dir, "output_dir")
    if not candidate_id or not candidate_id.strip():
        raise ValueError("--candidate-id is required")
    if output_dir.exists():
        raise FileExistsError(f"planner sidecar output already exists: {output_dir}")
    checkpoints = {stage: _checkpoint(job_dir, stage) for stage in _REQUIRED_CHECKPOINTS}
    score_path, score = checkpoints["score"]
    if score.get("selection_version") != "clip-selection-v2" or not isinstance(score.get("clips"), list):
        raise ValueError("score.json does not contain selected Clip Selection v2 clips")
    matches = [(index, candidate) for index, candidate in enumerate(score["clips"])
               if candidate.get("candidate_id") == candidate_id]
    if len(matches) != 1:
        raise ValueError(f"candidate ID must identify one selected score.json clip: {candidate_id}")
    candidate_index, candidate = matches[0]
    planner_input = planner_input_from_job_candidate(candidate, job_dir)
    started = datetime.now(timezone.utc).isoformat()
    try:
        decision = run_experimental_planner(planner_input, output_dir=output_dir)
    except Exception as exc:
        # Preserve a clear failed invocation beside any partial orchestrator
        # artifacts. Never resume or switch candidate automatically.
        if output_dir.is_dir():
            manifest_path = output_dir / "run_manifest.json"
            manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
            manifest["sidecar"] = {
                "version": VERSION, "source_job_dir": str(job_dir),
                "score_artifact_sha256": _sha256(score_path),
                "selected_candidate_id": candidate_id, "candidate_index": candidate_index,
                "invocation_mode": "candidate_id", "output_dir": str(output_dir),
                "started_at_utc": started, "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                "status": "failed", "error": str(exc),
            }
            manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        raise
    # Check the persisted canonical boundary, then attach sidecar provenance.
    saved = PlannerDecision.from_dict(json.loads((output_dir / "decision.json").read_text()))
    if saved != decision:
        raise ValueError("persisted PlannerDecision differs from the orchestrator result")
    manifest_path = output_dir / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["sidecar"] = {
        "version": VERSION, "source_job_dir": str(job_dir),
        "score_artifact_sha256": _sha256(score_path),
        "selected_candidate_id": candidate_id, "candidate_index": candidate_index,
        "invocation_mode": "candidate_id", "orchestrator_version": manifest["orchestrator_version"],
        "output_dir": str(output_dir), "started_at_utc": started,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(), "status": "completed",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return decision


def main() -> None:
    parser = argparse.ArgumentParser(description="Opt-in experimental planner sidecar; no media render")
    parser.add_argument("--job-dir", type=Path, required=True)
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        decision = run_sidecar(job_dir=args.job_dir, candidate_id=args.candidate_id,
                               output_dir=args.output_dir)
    except (FileNotFoundError, FileExistsError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(decision.to_dict(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
