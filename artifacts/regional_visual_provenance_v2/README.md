# Completed human provenance benchmark v2

**80 human items frozen; no new model inference and no production promotion.**

Read [the report](../../docs/regional_visual_provenance_human_benchmark_v2.md).

## Source of truth

- `human_ground_truth_v1.json`: raw latest completed answers + explicit field-only view.
- `human_ground_truth_manifest.json`: identity, reviewer, time range, file/image hashes.
- `frozen_sources/reviews.jsonl`: complete original 243-revision ledger, hash-chain checked.
- `frozen_sources/ground_truth_manifest.json`, split/groups: original 80 targets.
- `frozen_sources/e2_results.json`: pre-review machine predictions, hash pinned before labels.
- `frozen_sources/machine_contexts.json`: E1-hash-pinned canonical/alignment context;
  may include older human calibration, not a fresh raw layout prediction.

The original active ledger and all previous artifacts are untouched. Snapshot files
are read-only; hashes are checked on every replay. Human labels are evaluation
only and must never be inputs to a detector. All final labels were machine-assisted
and the current source-group split is historically exposed.

## Results

`benchmark_summary.json`, `per_item_results.json`, `confusion_matrices.json`,
`failure_clusters.json`, `coverage.json`, `architecture_diagnosis.json`.
Forty targets have no saved E2 prediction: NOT_RECORDED is separate from UNKNOWN.
Confidence probabilities, independent source-native composition predictions and
interval-boundary truth are absent; do not invent metrics for them.

`research_crosswalk.md/json` contrasts eight saved source files and 15 techniques
against actual code. `next_experiment_plan.json` ranks at most three experiments;
first is fixed-candidate crop-aware local verification, not a new embedding model.

## System Lab preparation, not a new UI

`system_lab_projection.json` is the 80-row read-only payload.
`system_lab_artifact_index.json` supplies typed evidence/context edges and recorded
frame pairs when available. Frame images remain in the original E3/E2 data locations,
are not copied or added to Git, and require the Data Pack for future visual inspection.
No inference/write endpoint or frontend change was added.

## Reproduce

```bash
PYTHONPATH=pipeline .venv/bin/python -m publikclip_pipeline.regional_ground_truth.benchmark_v2
PYTHONPATH=pipeline .venv/bin/python -m pytest \
  pipeline/tests/test_provenance_human_benchmark_v2.py \
  pipeline/tests/test_regional_provenance_contract_v2.py \
  pipeline/tests/test_regional_visual_ground_truth_v1.py -q
```

Frozen metric replay needs no live media, source-index decoding or original ledger.
An isolated export test covers the new source + curated scientific JSON fixtures.
The source-pair index tests candidate timestamp/hash metadata; actual existing image
bytes were verified separately during this audit and recorded in validation.json.

No Git staging/commit occurred. `git_add_command.txt` is an explicit manual selection
of code/docs and frozen scientific fixtures, excluding media/logs/runtime/draft output.
Review data contains reviewer identity; use only an authorized private repository or
keep the data in the Data Pack instead. Do not add the live ledger or unrelated files.

The initial audio-alignment cluster mistakenly counted an UNKNOWN interval as source
evidence. Its draft and corrected report are retained in `analysis_revisions/`; the
final cluster uses explicit KEEP/MOVE with a source time. Human labels, predictions
and all benchmark metrics were unchanged by that report correction.

**Migration:** the old Data Pack manifest captured an empty active review ledger.
It is now stale for this newly completed truth. Preserve this directory and the
current ledger as P0 in a refreshed transfer; a local freeze alone is not off-VM safety.
