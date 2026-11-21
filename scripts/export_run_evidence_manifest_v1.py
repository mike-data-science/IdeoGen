"""Export immutable shadow manifests from saved references and CREATE checkpoints only."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from ideogen_pipeline.run_evidence_manifest import (  # noqa: E402
    export_create, export_reference, read_rows, write_manifest,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=ROOT / "data/dataset_registry/ideogen_dataset")
    parser.add_argument("--canonical-dir", type=Path, default=ROOT / "artifacts/human_validation_calibration_v1")
    parser.add_argument("--reference-id", action="append", default=[])
    parser.add_argument("--create-job", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.reference_id and not args.create_job:
        parser.error("Select --reference-id and/or --create-job; no analysis is started.")
    output = args.output.resolve()
    protected = [args.registry.resolve(), args.canonical_dir.resolve(), (ROOT / "gold").resolve(),
                 (ROOT / "data").resolve(), *[p.resolve().parent for p in args.create_job]]
    if any(output == p or output.is_relative_to(p) for p in protected):
        parser.error("Output must be a separate shadow directory, outside registry/Gold/job inputs.")
    baselines = {r["reference_id"]: r for r in read_rows(args.registry / "calibration_baselines_v1.jsonl")}
    results = []
    for rid in args.reference_id:
        if rid not in baselines:
            parser.error(f"No saved baseline for {rid}")
        manifest = export_reference(baselines[rid], args.registry,
                                    canonical_path=args.canonical_dir / (rid + ".timeline_v1_1.json"))
        path = write_manifest(manifest, output)
        results.append({"asset_id": rid, "path": str(path), "summary": manifest["execution_summary"]})
    for job in args.create_job:
        if not job.is_dir():
            parser.error(f"Missing job directory: {job}")
        manifest = export_create(job)
        path = write_manifest(manifest, output)
        results.append({"asset_id": job.name, "path": str(path), "summary": manifest["execution_summary"]})
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
