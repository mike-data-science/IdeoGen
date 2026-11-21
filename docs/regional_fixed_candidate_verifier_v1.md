# Fixed-candidate crop-aware regional verification v1

## Decision

**CONTINUE_EXPERIMENT. Regional geometric verification is a demonstrated bottleneck
within this fixed-candidate cohort. Retrieval quality outside it remains unmeasured.**
No production implementation or threshold changed. No model was downloaded or run.

The most useful controlled result is **the unchanged strict gate with bounded source
crops**: source recall increased from 11/59 to 26/59, without a source claim on any
of the 13 labeled inserts. This is a retrospective pilot, not a promotion result.

## Inputs and independence

The frozen Contract v2 benchmark has 80 completed regional reviews. Its snapshot
SHA-256 remains `da65856cd85f2dce4a26e17c4546e05fb7e938b59fbb87a3a1ae4e41e8fe16c4`.
All protected live/frozen review ledgers, old experiment inputs and existing
production/matcher modules were checked before and after (21 files).

75 targets had source media and a pre-review recorded candidate: 41 exact-source,
18 transformed-source, 13 inserted and three mixed targets. These represent **23
edited moments, seven assets and five source-family groups**, not 75 independent
videos. Ric Flair and four unrelated-long-source control items had no recorded
candidate and were excluded; all five happen to have human UNKNOWN truth. Candidate
availability, not that label, determined exclusion. There is consequently no real
human-UNKNOWN example in the selected cohort; UNKNOWN metric behavior is unit-tested.

The deterministic candidate priority was frozen before implementation: pre-review
candidate, timing prior, then saved strict/tentative/pHash candidate timestamps,
deduplicated and capped at six. No new retrieval, surrounding-time sweep or human
timestamp correction was used. All negative targets with available candidates were
retained. Composition is context only, never an input to the verifier.

Preparation writes an allowlisted `machine_inputs.json`. A separate worker reads
that file and the frozen policies, not human answers. Its outputs, code hashes,
frames and policy identity are sealed before evaluation joins human truth. The
22 reviewer-confirmed pre-review timestamps are used only for post-hoc reporting;
they are machine-assisted confirmations, not independent blind localization truth.

Existing calibration/holdout family assignments are retained. Every label and prior
diagnostic was already exposed before this task; these are **retrospective split
breakdowns**, not fresh independent holdout validation. No thresholds were changed
after metrics or failure images were inspected.

## Compared policies

All policies compare the **frozen edited target bbox**, never substitute the whole
canvas for a regional target. Source views are bounded to canvas/top/bottom/left/right.
Source and query features reuse the existing 900-feature, masked 512-letterbox ORB.
Matching uses ratio .77 / Hamming <=72 and similarity-affine RANSAC at 4 px, seed 0.
No homography, learned feature, embedding index or pixel-segmentation model is used.

| Policy | Source views | Rule |
|---|---|---|
| current_strict_gate | Whole source | Unmodified existing verifier, including inner 50% and outer 60% gates |
| crop_coverage_aware_gate | Five bounded views | Exactly the same verifier and thresholds; only source feature views differ |
| absolute_inlier_plus_geometry_gate | Five | >=24 inliers, >=35%, query axes >=.25 / support area >=.12, source axes >=.08, residual <=2.5 px, rotation <=20°, scale .25–6 |
| spatially_distributed_inliers_gate | Five | >=16 inliers, >=50%, query axes >=.30 / area >=.15, >=4 of 9 cells across >=2 rows/columns, same residual/rotation/scale limits |

The last two are explicitly uncalibrated geometric hypotheses. Their values and
rationales were registered before new metrics in `preregistered_policies.json`
(SHA `9257710da8b68699ffa1337b99d0eafee91cbf21651368bdbe9b18e89eb98b0a`).
Research files motivated crop/scale correspondence and gate diagnostics, not numeric
claims: `claudev2.md`, `geminiv2.md`, and the prior benchmark research crosswalk.
In particular, a saved research claim that the ratio denominator is *all detected
keypoints* disagrees with code: it is **ratio-test matches**. It was not adopted.

## Results

Binary source truth combines EXACT_SOURCE and TRANSFORMED_SOURCE **for this task
only**; raw labels remain separate in every result. INSERTED is the negative class.
Mixed and UNKNOWN are outside that binary denominator.

| Policy | TP | FP | FN / source abstentions | Recall | Precision on known claims | All abstentions |
|---|---:|---:|---:|---:|---:|---:|
| Strict whole-source | 11 | 0 | 48 | 18.6% | 11/11 | 64/75 |
| Same gate + source crops | 26 | 0 | 33 | 44.1% | 26/26 | 49/75 |
| Absolute inlier + geometry | 28 | 0 | 31 | 47.5% | 28/28 | 46/75 |
| Spatial distribution | 22 | 0 | 37 | 37.3% | 22/22 | 52/75 |

All four abstained on all 13 labeled inserts. There were no false positives to render.
**There are no explicit negative predictions or true negatives**: specificity is
unavailable, and insert abstentions are not described as correct inserted detection.
Source misses count as FN for recovery/recall while retaining their UNKNOWN decision.
Neither inlier ratio nor retrieval similarity is reported as calibrated confidence.

The absolute and spatial policies each accept one mixed target (Bobby left at 10s),
which does contain source content. This is partial correspondence, **not** a correct
pure-source label. Mapping it to whole-region EXACT_SOURCE would introduce an overclaim.
The API/output therefore always keeps `whole_region_provenance: UNKNOWN`.

| Human class | Strict recovered | Same gate + crops | Absolute | Spatial |
|---|---:|---:|---:|---:|
| EXACT_SOURCE (41) | 4 | 14 | 15 | 12 |
| TRANSFORMED_SOURCE (18) | 7 | 12 | 13 | 10 |

Crop-aware strict gains 15 targets across all five families and loses no baseline
acceptances. Group recovery for crop-aware strict: shared Double Coverage family
7/10, Bobby 2/15, Lacy 12/13, Boxer 2/9, Anton 3/12. No source-native split/PiP/overlay
truth or interval boundaries exist here; those capabilities cannot be validated.

### Confirmed-candidate control

Post-hoc scoring restricts **already sealed per-pair decisions** to exactly the
pre-review candidate timestamp the reviewer confirmed. Across 22 source-positive
targets: strict recovers **5/22**, same gate + crops **13/22**, absolute **12/22**,
spatial **9/22**. No timestamps are supplied from labels to generate predictions.
This is direct evidence that retrieval replacement alone would not fix these misses.
This subset has no negatives and cannot independently establish precision.

### Saved E2 comparison

On the common 39 eligible E2 targets (26 source, ten inserted, three mixed):

| Saved E2 method | Source TP | False source on inserts | Mixed pure-source claims |
|---|---:|---:|---:|
| Prior + pHash | 0 | 0 | 0 |
| Prior + tentative ORB | 12 | 4 | 0 |
| No-prior tentative ORB | 22 | 5 | 3 |
| Prior + ORB/RANSAC | 3 | 0 | 0 |
| No-prior + ORB/RANSAC | 3 | 0 | 0 |
| New fixed candidates + strict whole source | 3 | 0 | 0 |
| New fixed candidates + same gate/source crops | 10 | 0 | 0 |
| New fixed candidates + absolute gate | 12 | 0 | 1 partial correspondence |

Historical E2 used different candidate filtering/top-K and its original decoded
frames. It is not a controlled gate-only comparison. The **new strict vs new crop
comparison** shares identical decoded bytes and candidate pools and is controlled.

## Why things fail

Crop-aware strict's 49 abstentions: 24 insufficient inliers, 11 low inlier ratio,
12 poor spatial coverage, one insufficient source-space span, and one insufficient
support after final residual checking. Every attempted fit retains all rejection
reasons, descriptors/keypoints, match/inlier counts, support axes/hull/grid,
source/query points, transform, scale/translation/rotation and residuals.

The generic `current_gate_rejected` diagnostic on one selected Bobby-bottom fit is
resolved in `rejection_diagnostics.json`: its returned RANSAC mask spans a broad
area, but support from final residual <=4 px occupies only .024 of the query and
.092 on the vertical axis, below the unchanged gate. OpenCV's returned mask can
retain points outside the threshold after affine refinement. **The last two offline
policies use that mask**, so their broad-support evidence needs caution. This was
discovered after scoring and was documented without changing policies or outputs.

The real false-negative Cris example shows repetitive LED/background correspondences
and insufficient consistent support; many tentative matches are not sufficient.
Its selected rejected hypothesis is not the human-confirmed time; the exact-confirmed
time is separately scored from sealed attempts, rather than presumed identical.
The inserted example has scattered matches without coherent distributed geometry.
These images justify those diagnoses only, not blanket claims about every abstention.
Gold and Bobby misses still need candidate correctness/support diagnostics; absence
of a match does not establish whether retrieval, texture or geometry caused each one.

Two additional **confirmed-time** examples make the safety tradeoff clear:
Bobby top has111/128 inliers but only .049 query support area; Mark right has150/155
but vertical support .161. Both fail the unchanged spatial gate. Their real match
images show inliers concentrated on the **same channel logo**, including a logo
relocated from source-top to edited-bottom in Mark. Those correspondences establish
shared branding, not correspondence of the underlying video. These numerical source
misses do **not** justify weakening the gate. `cases/diagnostic_index.json` also shows
the original Bobby42/75 pair and the accepted partial source inside a mixed target.

### Bobby high-inlier case

At edited77.25s, source1899.500s, whole-source strict reproduces **42/75 =56%**,
scale2.191, broad query support, median RANSAC-mask residual1.31px. The original
saved <=4px proxy reported1.23px; the residual populations differ. The fit fails
the unchanged 60% outer gate, not spatial extent.

At pre-recorded prior1899.426s, the source right-half view yields **83/127 =65.35%**
and passes the original gate. The old 1899.500s pair also remains in the fixed pool.
At **exactly1899.500s**, the right-half view yields70/117=59.83% and still fails
the unchanged60% gate. The successful fit therefore uses another timestamp already
in the preregistered machine-only pool,74ms earlier; it is not a same-time42-to83
comparison. Both new policies had that identical timestamp pool. The canvas review
did not independently confirm either timestamp; sibling confirmations are not propagated.
The spatial offline policy accepts its 42/75 whole-source fit. This supports source
crop normalization, rather than globally lowering the production ratio threshold.
The real picture pair is saved with matched points and projected source geometry.

## Cost and limitations

- CPU wall38.32s; no GPU/model/network work.
- 79 bounded frame decodes23.38s; 355 unique feature views2.54s.
- 820 pairs, matching/geometry11.14s (~13.6ms/pair); gate evaluation13.5ms total.
- Feature cache10.99MiB, bounded lossless frames16.17MiB; peak process RSS331.7MiB.
- Phase timings share decode/extraction caches; they are not independent timings
  for each policy. Requested frame times are pinned; exact decoded PTS is UNKNOWN.
- Input media uses recorded full media identity plus bounded size/mtime/head-tail
  checks, not a new full rehash of large source videos. Output PNG/feature files are hashed.
- Ordinary crop/reframe is EXACT under Contract v2. A similarity affine does not
  distinguish exact from materially transformed; strict provenance accuracy is N/A.
- Five bounded source views do not cover arbitrary segmentation or severe perspective/
  anisotropic warping. Inlier bounding area is not pixel coverage or a segmentation IoU.
- Thirteen correlated inserts and previously exposed families cannot establish a
  production false-positive rate. Correct nearby source time is not exhaustively labeled.

## Single next experiment

**Preregister content-support versus shared-logo/overlay support for the fixed-candidate
ORB verifier**, reusing these pinned frames. Compare the strict crop baseline against
an overlay-aware feature-support adapter, using only pre-existing independently
recorded watermark/OCR masks where available; missing masks remain UNKNOWN. Require
final-residual-consistent diagnostics, keep partial correspondence distinct from
whole-region provenance, and include hard same-logo/background and mixed negatives.
Do not infer masks from human provenance answers or unrecorded model outputs.
No threshold tuning on the exposed family split; later promotion needs unseen
source-family truth. This is option1 (improve verifier), not evidence for adding
SSCD/DINO/CLIP/FAISS now. Do not implement that next experiment here.

## Reproduction and System Lab

Use a new namespace (existing outputs deliberately reject overwrite). Copy the
unchanged registration and audit first; `prepare` verifies the protected inputs:

```bash
EXPERIMENT_OUT=artifacts/regional_fixed_candidate_verifier_v1_replay
mkdir "$EXPERIMENT_OUT"
cp artifacts/regional_fixed_candidate_verifier_v1/preregistered_policies.json "$EXPERIMENT_OUT/"
cp artifacts/regional_fixed_candidate_verifier_v1/input_audit.json "$EXPERIMENT_OUT/"
PYTHONPATH=pipeline .venv/bin/python scripts/run_fixed_candidate_verifier_v1.py prepare --output "$EXPERIMENT_OUT"
PYTHONPATH=pipeline .venv/bin/python scripts/run_fixed_candidate_verifier_v1.py run --output "$EXPERIMENT_OUT"
PYTHONPATH=pipeline .venv/bin/python scripts/run_fixed_candidate_verifier_v1.py evaluate --output "$EXPERIMENT_OUT"
PYTHONPATH=pipeline .venv/bin/python scripts/run_fixed_candidate_verifier_v1.py render --output "$EXPERIMENT_OUT"
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_fixed_candidate_verifier_v1.py --output "$EXPERIMENT_OUT"
```

`system_lab_projection.json` is a prepared **read-only artifact**, with real pairs,
matches, decisions, truth and runtime. It does not wire a new UI route or enable
execution. Real cases are in `cases/index.json`; false_positive is explicitly absent.
`SOURCE_CORRESPONDENCE` is an experimental evidence tag, not a new canonical or
Contract v2 provenance enum. No consumer receives it as a production classification.
No frontend or production files changed; no frontend build or full suite was needed.
The feature/frame/debug caches belong in the Data Pack, not an indiscriminate Git add.
No files were staged or committed. The completed human snapshot and this experiment
remain local until the migration backup/transfer is refreshed.
