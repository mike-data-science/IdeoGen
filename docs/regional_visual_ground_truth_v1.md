# E3 — Regional Visual Provenance Human Ground Truth v1

## What is ready

Open **System Lab → Experiments → Regional visual provenance v1 → Review ground truth** (`#/system-lab/experiments?review=regional`). The existing shell, graph and run trace remain unchanged outside this panel. This is human annotation of existing media, not analysis or classifier improvement.

The frozen queue has 80 candidate regional items: all 40 E2 queries, 12 Anton, 12 Boxer, 12 additional Lacy and four long-source comparison controls with no declared edit relation. Six source families are separated into 49 calibration and 31 holdout items; Bobby and Boxer are reserved for holdout. Pairwise controls link both participating families to prevent leakage. These references have historical exposure: the split does not create a fresh independent confirmation set.

Targets include source-only, transformed/cropped, inserted, native/mixed split, difficult UNKNOWN and E2 disagreement cases. These are **sampling hypotheses, not labels**. Native split, true mixed and inserted exemplars are unconfirmed until reviewed. The queue contains Bobby 77.250s with 42/75 inliers rejected by the frozen E2 gate. Machine strata and previous broad review labels are never shown as blind truth.

## Review rhythm

1. Enter your reviewer name once. Inspect the frozen edited crop, full frame and ±750 ms neighbors.
2. **Step 1 of 2 · Blind review:** describe **what is visible** separately from any origin judgment. Choose “Cannot know yet” when the edited video cannot establish provenance; High confidence is valid for confidently insufficient evidence. Visual-content choices never select provenance. Notes are optional.
3. Save the blind decision. The API has not sent machine predictions, candidate times or scores to the browser.
4. Finish without comparing, or select **Compare with source**. **Step 2 of 2 · Verify against source** shows the available source candidate and reveals saved evidence. Reveal appends a separate immutable revision. Final provenance starts unselected; the blind answer stays visible and unchanged.
5. Inspect source candidates inside frozen ±5 s windows. No full-source search is exposed. “No” can be recorded without inventing a corrected timestamp. To provide a correction, inspect a frame then explicitly select **Use inspected source time**. Scrubbing is not a label.
6. Adjust provenance boundaries if supported, using 250 ms edited-frame stepping. Leave both boundaries unknown otherwise. Existing source content can contain native multi-panel compositions; a seam or failed match alone does not prove insertion.
7. **Save source verification**, or finish blind. There is no auto-submit or automatic verdict transfer to another region. Save and Next are separate actions.

### Context frames are not answer choices

The frozen neighboring frames are explicitly labeled **Before / Target / After**. Target remains visually strongest. Clicking a neighbor or stepping ±250 ms changes only inspection time; the item ID and label target timestamp stay fixed. The target is repeated above the frame, with a separate inspection-time notice when inspecting elsewhere. Boundaries remain optional and secondary.

### Compatible content/provenance mapping

`visual_content` is a new **optional** decision field: `TALKING_HEAD`, `SUPPORTING_FOOTAGE`, `STILL_IMAGE`, `COMPOSED_LAYOUT`, `GRAPHIC`, `SCREEN_RECORDING`, `OTHER_VISUAL`, or `CANNOT_TELL`. It is not a provenance label and is not consumed by scoring. Old decisions without this field continue to load unchanged; their content is shown as not recorded rather than inferred.

| Blind UI origin | Existing classification | Existing regional provenance |
|---|---|---|
| Clearly source-like | UNKNOWN | SOURCE |
| Clearly inserted | INSERTED_VISUAL | INSERTED |
| Mixed | MIXED_SOURCE_AND_INSERT | UNKNOWN |
| Cannot know yet | UNKNOWN | UNKNOWN |

“Source-like” does not certify exact/cropped source correspondence. The regional contract has no MIXED enum, so the existing frame/composition classification records Mixed while the individual-region origin remains Unknown until separately verified. The verified phase retains the established exact/transformed/native-layout/inserted/mixed/unknown choices. No scoring, dataset, detector or historical label semantics have changed; the existing evaluator still interprets regional SOURCE as the reviewer’s blind origin judgment, not independently verified proof.

Labels concern the displayed region; Mixed/native-layout interpretation uses the full-frame context. The original blind classification, region label, confidence, notes and optional blind interval are preserved. Assisted decisions and intervals remain distinguishable. Human “Exact source” means visually unchanged content/framing; it is not a decoded pixel-equality certificate.

## Contracts and storage

`RegionalVisualGroundTruthV1` lives in `pipeline/ideogen_pipeline/regional_ground_truth/ground_truth_v1.schema.json`; runtime validation is in `schema.py`/`store.py`. Cross-field checks validate normalized boxes, label consistency, time ranges, source windows and review sequencing. Timestamps are milliseconds; UI numeric fields display seconds.

Authoritative experimental data: `data/experiments/regional_visual_ground_truth_v1/`.

- `ground_truth_manifest.json`: immutable candidate media/region identities, query-image hashes, E1 references and hidden saved machine evidence.
- `images/`: 131 content-addressed small JPEGs, approximately 3.6 MB. No full videos are copied.
- `reviews.jsonl`: new append-only ledger, separate from all existing human reviews.
- `source_groups.json` / `holdout_split.json`: fixed families and assignments.
- `protocol_revisions/initial_unreviewed_hash_split/`: preserved initial allocation, corrected **before any reviews** to include Bobby/E2 source controls and Boxer in holdout. No human labels were observed during that correction.

Each ledger revision has a content-derived ID, previous-record identity, server UTC timestamp, reviewer ID, benchmark version, media/image hashes and per-reviewer/item revision number. File locking, stale-revision checks and fsync prevent concurrent silent overwrites. A new benchmark version cannot reinterpret old records. Multiple reviewers remain separate; conflicts are excluded from consensus instead of being silently voted away. No adjudication UI is implemented.

The UI remembers only reviewer identity locally. Backend GETs read frozen metadata/media. POSTs can only append to the isolated E3 ledger. Other production evidence, source decisions, old reviews, Analyzer, ReferenceDNA, canonical timelines, scoring, retention and rendering are untouched. The read-only production boundary does not prohibit explicit human annotation of this new experiment.

Source previews reuse the existing bounded frame decoder, cached by file identity/time. No worker, model, ASR, OCR or classifier runs. Exact decoded PTS is not available; requested seek times are recorded. The API is additive in `backend/regional_ground_truth_api.py`; its standalone app has no production worker startup. Same-origin JSON write checks and server-side reveal gating are enforced. Reviewer names are self-reported, not authenticated identities; do not expose the annotation API as a public crowdsourcing service.

## Evaluation and freeze

```sh
PYTHONPATH=pipeline .venv/bin/python pipeline/benchmark_regional_visual_ground_truth_v1.py --prepare
# Refresh reports from saved human labels and saved E2 predictions only:
PYTHONPATH=pipeline .venv/bin/python pipeline/benchmark_regional_visual_ground_truth_v1.py
# Explicitly freeze labels only after the gates pass:
PYTHONPATH=pipeline .venv/bin/python pipeline/benchmark_regional_visual_ground_truth_v1.py --freeze
```

Exports live under `artifacts/regional_visual_ground_truth_v1/`: manifest, full review-revision copy, source groups, split, coverage and E2 re-evaluation. Labels remain authoritative in the isolated data ledger. An explicit freeze creates an immutable content-addressed `freezes/labels_…/` snapshot; candidate preparation alone is **not** a completed ground-truth freeze.

Readiness minima were fixed before reviews: 50 accepted HIGH/MEDIUM blind items, at least four source families and both subsets; at least 10 source and 10 inserted regional labels, 10 verifiable panel labels, three mixed interpretations, five validated source times and five interval boundaries, plus confirmed native layout/transformed/inserted/UNKNOWN examples. This is a coverage gate, not a statistical guarantee of production accuracy. UNKNOWN is retained but excluded from binary denominators. LOW-confidence judgments remain stored and reported, but are excluded from primary metrics.

E2 predictions exist only for the original 40 queries. The 40 added items have no E2 predictions; they are not silently labeled or analyzed. Evaluators score the reviewed intersection, separately by split and blind/assisted channel. They report binary source precision/recall, false-source rate on inserted negatives, inserted precision, abstention, region/panel accuracy, native/mixed layout agreement, source-time MAE and boundary MAE when applicable. Recall applies only to selected labeled benchmark items. Source-time verification occurs after reveal and is labeled **model-assisted**, even when compared alongside blind provenance labels. Multiple reviewers must agree on timestamps/boundaries for those errors to be scored. Initial blind intervals are separate from assisted intervals.

Before real reviews, all metric coverage states are NOT_READY and denominators are zero/null. Fixture submissions do not count as human reviews. Old E2 labels and Analyzer predictions are never automatically imported as new truth.

## E4 boundary

Do not run SSCD or tune a threshold in E3. After an immutable label freeze, E4 should compare ORB, ORB+RANSAC, one SSCD retrieval implementation and SSCD+the same local verification under equal frame/window budgets. Tune only on calibration families; keep holdout families sealed. Use blind provenance as primary truth, report assisted/time labels separately, and report false-source error with sample counts/uncertainty, source recovery, panel accuracy, abstention, latency and index bytes. Capture E1-compatible execution provenance. No production promotion follows from a small zero-error sample alone.

## Git boundary

E3 task edits are isolated, with pre-task snapshots and an E3-only patch under its validation directory. That patch targets the pre-task working tree, not current HEAD. A standalone E3 checkpoint is currently blocked by uncommitted E2 and System Lab trace/v4 prerequisites; preserve those dependencies separately first. No staging or commit was performed.
