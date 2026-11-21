# Reusable graphic semantic boundary validation v1

## Decision

**CONTINUE EXPERIMENT; do not promote or change production.** Pre-extraction masking
improves this exposed pilot from26/59 to27/59 source-label recoveries, with0/13
false-source claims. That is one additional target in one Bobby family, not proof
that graphic semantics, boundaries, source timing or generalization are solved.

One of the exact seven frozen recurring identities passes the preregistered operational
overlay rule. Six remain UNKNOWN. There are **zero confirmed scene-content identities**:
the real plant is safely UNKNOWN, and all six proposed physical-content controls are
UNKNOWN/unmasked. We do not manufacture scene confirmation just to satisfy a control.

The active mask mostly follows the Bobby channel artwork, but a six-pixel component
appears on a real window edge. Consequently semantic mask precision is unmeasured and
the mask is not established as production-safe. The human80 benchmark labels video
provenance, **not graphic masks or individual correspondences**.

## Inputs, independence and preservation

- Same75 targets /820 fixed candidate-source-view pairs:59 source,13 inserted,3 mixed.
  Five missing-candidate UNKNOWN targets remain excluded. Source truth retains41 EXACT
  and18 TRANSFORMED labels; ordinary crop/reframe is not relabeled TRANSFORMED.
- Exact seven identities from `artifacts/reusable_graphic_identity_v1/`; no recurrence
  rediscovery, candidate retrieval, source-time change, new decode, model or download.
- Reuse48 independent source samples plus one existing Anton source preview for a
  negative control. No source media or frame cache is overwritten.
-1,115 prior experiment, review and production files are hash-pinned in `input_audit.json`.
  Frozen80 snapshot remains
  `da65856cd85f2dce4a26e17c4546e05fb7e938b59fbb87a3a1ae4e41e8fe16c4`.
- Policy SHA, fixed before semantic execution and final truth evaluation:
  `f5f605e3ea3723bf9febd5e571874a08b768237f7c40193712107485db47cb8c`.

The worker's Python file-open allowlist rejects human evidence reads, including
hash-only reads. The external audit/scorer checks preservation hashes. This is
Python I/O isolation, **not an operating-system sandbox**. Semantic/mask outputs were
sealed before the separate feature ablation; predictions were sealed before human
truth was parsed. No thresholds changed after either stage or after scoring.

Labels and failure examples were already exposed in prior tasks. This is retrospective
research, not a fresh holdout, and targets share moments, source families and graphics.

## What the deterministic layer test measures

Each frozen template is localized in its previously supporting, temporally separated
source frames. It is compared with its immediate surrounding ring. No input name such
as “plant,” “face” or “logo” is passed to the classifier.

| Evidence | Recorded measurement |
|---|---|
| Screen position | Normalized center standard deviation |
| Scale / orientation | Scale coefficient of variation and rotation standard deviation |
| Stable appearance | Across-frame RGB range and grayscale standard deviation |
| Stable contours | Canny edge persistence in a one-pixel neighborhood |
| Independent backdrop | Ring grayscale change and edge disagreement |
| Scene relationship | Affine fit on surrounding-ring features versus candidate position |
| Missing evidence | Original-source timed OCR and alpha/compositing records remain UNKNOWN |

Pixel comparisons use normalized **screen coordinates**, not a patch alignment that
would artificially make a moving scene object stable. Ring transforms are far-frame
geometric comparisons, not optical flow, a continuous motion track or camera truth.
Local face/body motion can also affect them; a ring disagreement is not semantic proof.

### Preregistered semantic rules

- At least3 independent frames,30s separation,120s within-source span and2 recorded
  appearance-context groups. Context groups are proxies, not verified scene IDs.
- Screen-lock limits: position std<=.0075, scale CV<=.04, rotation std<=2°.
- Stable support: RGB range<=18, grayscale std<=5, edge persistence>=.85,>=24 supported
  pixels, original-box support ratio>=.005. Small components below4 pixels are removed.
- At least2 changing rings: mean grayscale difference>=.08 and edge disagreement>=.35;
  ring-to-core change ratio>=3.
- Layer witness: at least one valid surrounding-ring model disagrees with the patch
  by>=.02 normalized distance, **or** support spans two original source assets. Ring
  fits require12 inliers,>=.60 residual support and two-axis span>=.05.
- Scene-content confirmation requires measurable position/scale change and>=2 ring
  models following that change with>=75% agreement. Otherwise semantic state is UNKNOWN.

SCREEN_LOCKED only describes observed coordinate stability. A microphone in a fixed
camera view can also appear screen-stable. In particular, stable physical controls
with insufficient independent context remain UNKNOWN, never overlays.

`CONFIRMED_GRAPHIC_OVERLAY` is the experimental rule's operational output, not a
human-confirmed semantic annotation or calibrated probability. It applies to refined
support pixels, never the whole original recurrence bbox.

## Seven-identity result

| Frozen identity suffix | Result | Relevant evidence |
|---|---|---|
| ee43… | UNKNOWN | Three samples; insufficient stable core and ring change |
| 0215… MYBOOKIE | UNKNOWN | Screen-stable; no independent geometric layer witness |
| 12d7… broad Bobby channel patch | CONFIRMED_GRAPHIC_OVERLAY | Eight samples; changing ring; one disagreeing ring model |
| 4dcc… tighter Bobby channel patch | UNKNOWN | Screen-stable, but its available ring model agrees |
| ec68… broad sponsor/background patch | UNKNOWN | No layer witness |
| 09f9… Mark channel patch | UNKNOWN | Screen-stable, but ring geometry unavailable |
| 957a… real plant | UNKNOWN | Position std .0694; zero stable edge core; no reliable ring model |

Wide and tight proposals can describe the **same artwork**; seven IDs are not seven
independent semantic objects. Their different neighboring rings yield different rule
outcomes. This context sensitivity is a limitation, not a reason to silently merge or
reinterpret the frozen catalog.

The plant is not masked. Its appearance does not remain screen-stable across the
supporting views, and no stable pixel core survives. Without reliable neighboring
geometry we cannot positively call it SCENE_LOCKED/CONFIRMED_SCENE_CONTENT; UNKNOWN
is the correct conservative result. Face, microphone, garment, chair/background and
Anton face/microphone proposals also remain unmasked. These are inspection rectangles,
not newly collected human semantic ground truth; some contain several physical objects.

## Boundary construction and quality

Refinement intersects independently stable RGB pixels, persistent-edge support and
the original bbox. Cleanup only removes tiny components. It does not fill an entire
box, infer alpha, expand an uncertain silhouette or mask UNKNOWN candidates.

The sole active anchor mask retains **1,940 of23,128 bbox pixels:8.39%**. Its connected
components are1,934 pixels on the artwork and a6-pixel vertical segment that visually
appears to be window background. This is an agent inspection finding, not a human mask
IoU measurement. Pixel stability is insufficient to guarantee semantic boundary precision.
The artifact was preserved unchanged; no after-the-fact component threshold was added.

Masks are projected by independent template localization with nearest-neighbor sampling,
then clipped to the localized original polygon. All semantic witness frames must remain
outside the current pair's query media/source±30s vicinity. This stricter independence
veto can only withhold a mask. Current-pair evidence never confirms graphic identity.

Unknown masks are stored as zero active masks; candidate-support previews are distinctly
separate. No physical-content control can enter the eligible mask catalog.

## Pre-extraction ablation

| Policy | TP/59 | FP/13 | FN | Recall | Precision on known claims | Abstentions/75 | Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original crop strict |26|0|33|44.1%|26/26|49|34.7%|
| Old post-match exclusion |26|0|33|44.1%|26/26|49|34.7%|
| Pre-extraction confirmed mask |27|0|32|45.8%|27/27|48|36.0%|

The old post-match arm is the **exact prior confirmed+likely masked-refit output**,
including its broad-mask limitations. It is not reinterpreted as a new confirmed-mask
policy. New extraction uses only the one semantically accepted refined mask.

All three mixed targets abstain; whole-region source remains UNKNOWN. There are no
explicit inserted predictions or true negatives: insert abstention is not negative
proof. Observed zero false-source claims on13 correlated inserts is not deployment
safety validation.

Original and new ORB both use900 features,512 letterboxing, edgeThreshold12 and
fastThreshold8. The new path intersects the original content-validity mask with graphic
exclusions **before detection**. It does not paint black pixels into the image or add
synthetic edges. Pixel values and crops are unchanged. Matching, ratio .77/Hamming72,
source-to-query similarity RANSAC4px/1,000 iterations/.995/seed0, inner8/.50/source span
45x35/scale .25–6 and outer16/.60/axis .18/area .06 remain unchanged.

Matching and geometry are recomputed from scratch, never from the baseline transform.
Unmasked views reuse pinned original descriptors; masked views save their new descriptors.

### Feature allocation

-26 masked view variants among365 variants /355 distinct source/query crop views.
- Physical frames touched:2/23 edited moments (**8.7%**),8/56 source moments (**14.3%**).
-7,248 original feature centers lie inside applied exclusions; zero returned feature
  centers remain there. With the budget filled, outside-mask centers increase by7,248.
- Outside the **original broad bbox**, feature centers increase by5,808.
- These totals sum overlapping crop views, not independent videos or unique scene points.
  Features outside a mask are candidates, not proven useful content.
- Detector-center exclusion has **no unvalidated descriptor halo**. Descriptors centered
  outside supported pixels may still include unmasked graphics. Octaves/orientations
  were not recorded by the existing FrameFeatures contract.

Pair acceptances:81 baseline,83 old filter,87 pre-extraction. Pre-extraction adds six
accepted hypotheses and loses none, but adds only **one source-labeled target**.

### Bobby, Mark and the recovered target

| Diagnostic fixed pair | Before matches / inliers | After matches / inliers | Result |
|---|---:|---:|---|
| Bobby high-inlier top |128 /111|22 /14|Still abstains |
| Mark high-inlier right |155 /150|155 /150|Unchanged; badge UNKNOWN/unmasked |
| Anton genuine face/microphone |33 /21|33 /21|Preserved |

Bobby source features stay900 total:468 centers were in the applied mask, then0;
outside the original bbox increases by370. The edited query mask was not localized:
its graphic-region count is **UNKNOWN**, not zero graphic content. No accepted content
fit emerges for this particular high-inlier diagnostic after freeing source features.

Mark's unconfirmed candidate support still contains642/900 source feature centers before
and after. These are **diagnostic appearance-region counts**, not validated overlay truth.
We do not force a semantic label to free that budget. Query localization is also missing.

New recovery: `item_a44df703493a1b8d01cc3780`, Bobby canvas at72.750s, fixed source1899.500s,
right source view. Same-pair baseline26/55 inliers becomes34/45. The actual after panel
shows correspondence principally on the speaker's **garment/printed shirt**, rather
than the channel artwork. Printed clothing is physical scene content, not automatically
an editor overlay. New inlier centers are far from the applied graphic mask (minimum
277.9 letterbox pixels), which supports this specific distinction.

The final human label is HIGH/EXACT_SOURCE, but source timestamp verification is UNKNOWN.
The result does not independently prove exact time, dynamic footage identity, all pixels,
or a whole-frame transform. On the22 reviewer-confirmed candidate targets, recovery is
**13/22 for all three arms**. The gain is entirely in the unconfirmed-time subset.

## Failure analysis and architecture answers

32 source-label abstentions remain. Raw gate failures and mask availability are saved
per item. Their causal categories—no graphic issue, graphic removed but insufficient
texture, uncertain mask, scene confusion, wrong timestamp, small crop, perspective,
low texture, retrieval failure—remain UNKNOWN where unsupported. Fixed candidates
cannot estimate the percentage attributable to retrieval versus verification.

What is supported:

1. Source-side branding can consume hundreds of a900-feature budget.
2. Pre-extraction masking really reallocates that budget and recovers one target here.
3. The plant/control masks were safely withheld without guessing their scene semantics.
4. Semantic coverage, mask boundaries and edited-query localization remain limited.
5. Region-level source truth does not validate every accepted source timestamp or point.

ORB/RANSAC remains a **second-stage correspondence verifier**, not primary whole-region
attribution. The experiment does not isolate how much of remaining recall comes from
descriptor weakness. It demonstrates one budget-allocation effect, not a causal census.

**Learned-embedding gate: not met.** Graphic contamination is not controlled across all
identities, boundaries lack independent truth and the confirmed-time subset did not
improve. Do not introduce a model merely because32 source targets still abstain.

| Future research method | Possible role; not implemented/tested here |
|---|---|
| SSCD | Copy-candidate retrieval or reranking |
| DINOv2 | Regional appearance hypotheses / reranking |
| CLIP | Semantic retrieval; not exact-origin proof |
| DINOv2 + FAISS | Indexed regional candidate retrieval |
| SSCD + FAISS | Indexed copy-candidate retrieval |

A regional retrieval → candidate shortlist → graphic-aware preprocessing → local
geometry → temporal/source fusion cascade is a **future hypothesis**, not validated
by this fixed-candidate experiment. No measured model ranking is claimed.

**Single next experiment:** independent graphic-mask precision and descriptor-footprint
benchmark outside the exposed80 provenance items. Include real logos, garment text,
plants, faces/microphones, duplicate wide/tight proposals and screen-locked physical
objects. Freeze semantic pixel support and source-group holdout before comparing masks.
Measure boundary leakage and residual descriptor contamination, not just provenance
scores; test identity-feature anchoring for components rather than raising a size
threshold to remove the observed6-pixel error. No new human labels were collected here.

## Inspection, performance and commands

`galleries/` contains13 real semantic/control panels plus two real ring-geometry witnesses.
`cases/` contains7 real ablation panels plus the newly recovered target. Read-only
System Lab projections reference these saved images and measurements, with no route
redesign, execution button or production write path. Supplemental diagnostics are
post-seal and never change semantic states, masks, predictions or scoring thresholds.

CPU semantic stage1.10s; feature ablation13.45s, including0.41s actual masked extraction;
peak RSS395.3MiB. These are worker phase timings, not total documentation/test wall time.
No new video decode, GPU work, network inference or model download. Existing PNGs are
reused; requested frame times remain recorded, decoded PTS remains UNKNOWN.

```bash
PYTHONPATH=pipeline .venv/bin/python scripts/run_graphic_boundary_validation_v1.py prepare
PYTHONPATH=pipeline .venv/bin/python scripts/run_graphic_boundary_validation_v1.py semantics
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_graphic_boundary_validation_v1.py gallery
PYTHONPATH=pipeline .venv/bin/python scripts/run_graphic_boundary_validation_v1.py ablate
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_graphic_boundary_validation_v1.py evaluate
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_graphic_boundary_validation_v1.py cases
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_graphic_boundary_validation_v1.py supplement
```

Outputs refuse overwrite. A repeat requires a new namespace with the original policy
and audit; source ownership/imports follow the existing uncommitted experimental chain.
Nothing was staged or committed. Focused checks and exact file ownership are recorded
in `artifacts/graphic_boundary_validation_v1/validation.json` and `files_changed.json`.
