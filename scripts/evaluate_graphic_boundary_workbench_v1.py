#!/usr/bin/env python3
"""Explicit post-review freeze + scoring, or synthetic-only dry-run. No inference."""
import argparse
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import Store, MANIFEST, LEDGER, freeze
from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import OUTPUT, check_coverage, evaluate, dry_run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', type=Path)
    parser.add_argument('--freeze-reviewer', help='Explicitly freeze this reviewer before scoring; complete holdout required')
    parser.add_argument('--manifest', type=Path, default=MANIFEST)
    parser.add_argument('--ledger-root', type=Path, default=LEDGER)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    try:
        if args.dry_run:
            if args.snapshot or args.freeze_reviewer:raise ValueError('Dry-run never accepts human truth or freezes')
            output = args.output or Path(tempfile.mkdtemp(prefix='ideogen-graphic-evaluation-')) / 'synthetic'
            result = dry_run(output)
            print('SYNTHETIC TEST DATA — NOT REAL BENCHMARK RESULTS')
        else:
            if not args.snapshot:raise ValueError('Specify an explicit --snapshot; add --freeze-reviewer only when ready')
            if args.freeze_reviewer:
                if args.snapshot.name != 'truth.json':raise ValueError('--snapshot must name truth.json inside the new freeze directory')
                if args.snapshot.parent.exists():raise ValueError('Freeze directory already exists; select a new immutable freeze name')
                store = Store(args.manifest, args.ledger_root)
                check_coverage(store.manifest['items'], store.queue(args.freeze_reviewer)['items'])
                freeze(store, args.freeze_reviewer, args.snapshot.parent, allow_partial=True)
            output = args.output or OUTPUT
            result = evaluate(args.snapshot, args.ledger_root, output)
        print(result['status'], '·', result['decision']['decision'], '· output:', output)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(2, 'ABORT: ' + str(error) + '\n')


if __name__ == '__main__':main()
