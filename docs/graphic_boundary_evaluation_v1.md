# Graphic boundary post-review evaluation and decision workbench v1

## Current status

**WAITING FOR HUMAN REVIEW — 0/49 complete.** No real benchmark was evaluated in
this implementation task. Synthetic tests are not evidence of detector quality.

Open **System Lab → Experiments → Graphic boundary evaluation**:
`/#/system-lab/experiments?review=graphic-evaluation`.
The existing review page remains
`/#/system-lab/experiments?review=graphic-boundary`.
The workbench only makes GET requests. It never saves labels, freezes, fits geometry,
extracts ORB features or runs an experiment.

## After finishing the reviews: one explicit command

```bash
cd /data/IDEOGEN
PYTHONPATH=pipeline .venv/bin/python scripts/evaluate_graphic_boundary_workbench_v1.py \
  --freeze-reviewer Mike \
  --snapshot data/human_reviews/graphic_boundary_truth_v1/freezes/workbench-v1/truth.json
```

This explicitly requests an immutable private freeze, then evaluation. Default output
is `artifacts/graphic_boundary_evaluation_v1/`. Refresh the workbench after it succeeds.
**This command has not been run on your real ledger.**

If a snapshot was already frozen, omit `--freeze-reviewer`:

```bash
PYTHONPATH=pipeline .venv/bin/python scripts/evaluate_graphic_boundary_workbench_v1.py \
  --snapshot data/human_reviews/graphic_boundary_truth_v1/freezes/workbench-v1/truth.json
```

All **36 holdout** items must be COMPLETE. The 13 development controls may be skipped;
missing controls are listed, never inserted into denominators. Completing all49 is
recommended. Required coverage is not a CLI option that can be quietly reduced.

An existing freeze/result is never overwritten. If the ledger changed, explicitly
make a new freeze name and pass a new `--output` directory. The default UI reads the
default result directory; `IDEOGEN_GRAPHIC_EVALUATION_ROOT` can select another
immutable result directory on the review service. Changing only the manifest or
forging counts cannot bypass ledger revision validation.

## Preconditions and integrity

Before opening frozen answers the evaluator checks the preregistered decision protocol,
review manifest hash, prediction seal hash/timestamp, digest of all frozen review items,
and every pinned prediction/frame/mask/descriptor dependency. Every referenced image
and raw descriptor bundle must itself be pinned by the seal.

After those checks it verifies:

- An explicit `truth.json` and sibling freeze `manifest.json` exist.
- Frozen truth checksum, schema, manifest reference and completion counts agree.
- The live ledger SHA-256 equals the SHA recorded at freeze. Even an append for another
  reviewer requires a new freeze; this deliberately conservative rule detects stale truth.
- IDs are unique and known; every holdout ID is complete.
- Every answer equals the latest hash-chained ledger revision for the frozen reviewer.
- Blind semantic seal is after prediction seal; final answer is before freeze;
  blind metadata explicitly says machine evidence was hidden.
- Target/frame/bbox and review hash match. Boundary geometry passes the existing validator.
- The ledger hash still matches immediately before writing results.

Recorded blind-seal time is the available truth-access proxy; first visual inspection
is not separately instrumented. SHA-256 detects accidental change, not a malicious party
who can rewrite every file and checksum on the VM. No signature/authentication system
is introduced. The existing private review service should remain on a trusted VM.

## Frozen policies and truth strata

Only **unmasked/current/eroded/expanded** are scored. No erosion radius, semantic
threshold, ORB budget or RANSAC gate changes. The implementation consumes saved PNG
masks and NPZ descriptor bundles. A missing bundle yields UNKNOWN, not a rerun.

Every result separates HOLDOUT from DEVELOPMENT_CONTROL, source family, semantic
class and boundary quality. Windows from the same frame and same show are correlated.
The four source groups are not four independent shows: two share Double Coverage;
Brett shares a speaker with development. Counts are descriptive, not significance claims.

### Semantics and mask decision

Graphic truth is GRAPHIC; physical object, scene text, person and background are
non-graphic. MIXED and CANNOT_TELL are excluded **with counts**. Frozen confirmed graphic
or scene predictions are scored; UNKNOWN abstains. The unmasked policy makes no graphic
detection claim. Detection semantics are shared by the three frozen mask arms; erosion
changes boundary contact, not the detector's semantic answer.

Independent mask-decision truth is MASK versus DO_NOT_MASK; PARTIAL/UNKNOWN are
reported as unsupported binary truth. A nonempty policy mask contacting the target is
a mask claim. Empty mask with no explicit no-mask evidence abstains; unmasked explicitly
chooses not to mask. Abstention is not a false claim, but an abstention on a positive
remains a miss in recall. Precision, recall, F1, positive/negative/unknown counts,
coverage and abstention denominators remain explicit.

False physical masking is **region contact** on human physical Do-not-mask targets.
It is not pixel-level scene loss. Categories use saved control-role metadata and human
semantics; a generic PERSON answer cannot distinguish face from clothing by itself.
Unresolved subtype metrics stay UNKNOWN rather than being inferred from appearance.

### Pixel compatibility

Only GRAPHIC/MIXED plus MASK/PARTIAL with **exact_polygon or approximate_polygon**
can supply graphic pixel truth. Full precision/recall/IoU and over/under-mask require
explicit `outside_polygon=SCENE_CHECKED`. A conservative outline alone does not label
all outside pixels scene. Box/semantic-only/unknown annotations never supply pixel IoU.

Exact and approximate polygons are reported separately, on the pinned preview grid
and clipped to the review window. Micro pixel counts give precision=TP/(TP+FP),
recall=TP/(TP+FN), IoU=TP/(TP+FP+FN). Empty denominators are UNKNOWN. Over-mask/scene
pixel loss=FP; under-mask/graphic leakage=FN. No exact/approx pooled score exists.

### Temporal compatibility

Same-object persistence and screen-fixed correctness require explicit presealed machine
predictions and nonunknown independent human answers. Existing49 targets have no such
machine predictions: correctness remains UNKNOWN. No time-indexed human polygons or
appearance/disappearance predictions were collected, so boundary/centroid/area drift
and appearance/disappearance correctness are UNKNOWN. Stationary-mask self-IoU is not
human temporal truth. The workbench does not manufacture these missing signals.

### Descriptor centers and footprints

Saved ORB points, sizes, angles, octaves and bytes identify unchanged descriptors.
Nominal enclosing disks distinguish:

- Center inside human graphic outline.
- Center outside but patch overlaps the human outline.
- Fully outside the graphic (only when outside-outline scene was checked).
- Outside/crossing the reviewed domain: UNKNOWN.
- Baseline descriptor identities removed, graphic descriptors remaining, and checked
  scene descriptors lost. Identity churn is descriptive, not proof of causal usefulness.

These are **nominal patch-support proxies**, not exact BRIEF/pyramid dependencies.
Semantic-only controls cannot provide graphic pixel/footprint truth. Without checked
outside pixels, scene descriptor loss is UNKNOWN. The UI disables footprint overlays
when sizes were never recorded.

### Geometry stays separate

No frozen pair-aligned ORB/RANSAC outcomes or source-provenance truth exist for these49
review windows. Current holdout source recovery, false-source claims and RANSAC metrics
therefore remain UNKNOWN. Explicit recorded geometry fields can be displayed when present;
mask/semantic answers cannot supply source-provenance truth.

The older75-target source-geometry summary is linked/copied **as a separate exposed
development reference** after real evaluation. It never fills49-target holdout cells
or contributes to promotion. No source matcher is rerun.

## Failure taxonomy

Each case can have multiple supported flags:

`DETECTION_MISS`, `BOUNDARY_TOO_SMALL`, `BOUNDARY_TOO_LARGE`, `SCENE_PIXEL_DAMAGE`,
`DESCRIPTOR_FOOTPRINT_LEAK`, `TEMPORAL_IDENTITY_FAILURE`, `GRAPHIC_MOVES_WITH_SCENE`,
`SCENE_TEXT_CONFUSION`, `PERSON_OR_CLOTHING_FALSE_MASK`, `ORB_NO_FEATURES`, `ORB_BAD_MATCH`,
`RANSAC_REJECTED`, `UNKNOWN_TRUTH`.

Geometry flags require explicit frozen rejection reasons. No flag is invented from a
zero/absent match count. An empty flag list means no **supported** failure flag, not
proven success. The visual “Correct case” filter means this limited no-flag subset.

## Conservative decision gate

`artifacts/graphic_boundary_evaluation_v1/decision_protocol.json` was written at0/49
complete. It pins the exact gate hash; evaluator and API refuse a changed protocol.
These are **evaluation sufficiency/safety criteria**, not detector tuning parameters:

- Independent holdout only; complete holdout, never development-only promotion.
- At least5 mask-positive and10 physical-negative items, positives and negatives each
  spanning at least2 source groups.
- At least5 compatible polygons from at least2 source groups in an exact/approx quality group; supported groups
  must each have observed pixel precision ≥99%.
- Physical scene false-mask rate0; checked scene descriptor loss fraction ≤1%.
- At least5 explicit temporal predictions with ≥95% agreement.
- Pair-aligned source truth for at least10 source and10 inserted targets, with0 false
  source claims. Historical75-target metrics cannot satisfy this requirement.

Missing evidence → INSUFFICIENT_EVIDENCE. Both fully supported but unsafe policies →
REJECT_MASKING_APPROACH. A safe eroded arm with strictly lower scene-descriptor loss,
noninferior source recovery and noninferior supported polygon recall relative to safe
current → PROMOTE_ERODED (a **review recommendation**, never production replacement).
If a safe arm still misses source targets → RUN_RETRIEVAL_BENCHMARK_NEXT; otherwise
KEEP_CURRENT_EXPERIMENTAL. Expanded is a stress test, never promoted.

A safe eroded arm without a safe current comparator does not trigger an automatic switch.
The current49-item contract cannot satisfy all these requirements by itself. Completing
all49 will enable valid semantic/boundary scoring, **not guaranteed promotion**. Missing
geometric/temporal evidence must remain visible. Zero observed errors in this small,
correlated dataset is not a population precision guarantee.

Only after independent safety passes may a new instance-retrieval comparison of SSCD,
DINOv2 and CLIP (with FAISS indexing) be recommended. Otherwise improve graphic
localization/boundary truth and the missing independent evidence first. No models or
embedding code are added here.

## Outputs and privacy

Real evaluation creates immutable aggregate/ID/hash-based files:
`evaluation.json`, `policy_comparison.json`, `failure_cases.json`,
`descriptor_analysis.json`, `family_breakdown.json`, `decision.json`, `result_seal.json`.
The completion seal is written last; partial directories are never displayed as results.

Human answers/polygons stay in the ignored private freeze with `workbench_private.json`.
Raw labels, notes and reviewer identity are not copied into the aggregate Git artifacts.
Aggregates and failure flags can still reveal information by inference; treat them as
project research data. The API exposes human overlays only from a verified frozen
snapshot, rechecking the live ledger and saved result checksums. No new auth system.

System Lab provides policy selection, original/overlay side-by-side views, exact/approx
pixel groups, family breakdown, failure filters, descriptor layers and deterministic
recommendation cards. Missing recorded layers remain disabled with UNKNOWN explanations.

## Synthetic dry-run and focused validation

```bash
PYTHONPATH=pipeline .venv/bin/python scripts/evaluate_graphic_boundary_workbench_v1.py --dry-run
# Or choose a fresh temporary output directory:
PYTHONPATH=pipeline .venv/bin/python scripts/evaluate_graphic_boundary_workbench_v1.py \
  --dry-run --output /tmp/graphic-boundary-evaluation-synthetic-v1
```

Synthetic files are marked **SYNTHETIC TEST DATA / NOT REAL BENCHMARK RESULTS**.
They exercise the same seal verification, freeze/coverage, scoring and projection
structure, using only hand-made fixture images/reviews. Dry-run rejects human snapshot
arguments and cannot write into the real results root or real ledger. No real ledger
is read by the fixture generator. API refuses to publish synthetic CLI output as a
real evaluation. Browser test fixtures are separately marked, GET-only transport mocks.

Focused tests cover the integrity failures, coverage, UNKNOWN, truth compatibility,
scene damage, center/footprint difference, gate branches, deterministic metrics,
immutable output and input preservation. No full suite, inference or downloads.
