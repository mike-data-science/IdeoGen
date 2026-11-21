# Graphic mask precision and descriptor footprint benchmark v1

## Decision

**CONTINUE EXPERIMENT; NO PRODUCTION PROMOTION.** Independent mask precision remains
UNKNOWN. Existing provenance labels are not pixel-mask annotations. No reviews,
production code, detector thresholds, prior artifacts or model installations changed.

This experiment separates three kinds of evidence:

1. External-source sampling with unchanged recurrence/semantic rules.
2. Exposed development-cohort regression of current/eroded/expanded masks.
3. Descriptor centers and nominal descriptor support, which are not semantic truth.

## Holdout and missing truth

39 existing-media frames, 13 center moments, four source groups:

| Source group | Frames | Independence |
|---|---:|---|
| Brett Malinowski / Lovable interview |12|New show/interview; Anton speaker also appears in development|
| scout2015 pet clip |3|New creator/content; short clip cannot meet 120-second semantic span|
| Teofimo Lopez |12|New source, same Double Coverage show/branding|
| Justin Gaethje |12|New source, same Double Coverage show/branding|

Development hashes and show overlap are explicit in `holdout_manifest.json`. The
two Double Coverage episodes are **not cross-show holdout evidence**. Speaker overlap
also prevents claiming wholly independent people/subjects for the Brett interview.
Long videos use fixed 15%,38%,62%,85% centers and ±250ms neighbors. The pet clip uses
its center and ±250ms. No downloads, retrieval or broad analysis were performed.
Requested times are recorded; exact decoded PTS remains UNKNOWN.

The unchanged nine-window recurrence proposal stage admitted **zero identities** on
these far-center frames. Therefore all three external mask policies are empty.
This is an admission/coverage observation, not proof that these videos lack overlays.
Pixel precision/recall/IoU and semantic graphic suppression/scene loss are UNKNOWN.
Empty masks do not count as perfect precision, stability or scene protection.

All 12 requested semantic strata are UNLABELED: logos, watermarks, badges/lower-thirds,
text overlays, garment text, faces, microphones, plants, chairs, studio backgrounds,
screens/posters, other physical objects. Real footage visibly includes several
controls, but agent inspection is not substituted for independent human truth.
No independent positive graphic masks or negative physical pixel masks exist here.

A **separately registered post-primary-seal transfer diagnostic** also tried the
previously frozen operational graphic template on all39 frames, with its unchanged
localization gate. It localized on0/39. This neither replaces the primary result nor
proves absence of graphics; it establishes that this catalog/gate supplies no
external active-mask coverage on the sampled frames. Its policy,predictions,masks
and seal are separate `catalog_transfer_*` artifacts. No external truth was read.

An isolated **empty** `artifacts/graphic_mask_holdout_truth_v1/reviews.jsonl` ledger,
schema manifest and 36 fixed-grid UNREVIEWED proposals are prepared. Proposals have
no semantic or pixel truth. A later reviewer should label graphic/scene/unknown blind
to predictions, then trace boundaries only where defensible. Unknown pixels stay
unknown. Region names must never become all-positive pixel masks automatically.
The worker's Python input allowlist denies ledger access, even to hash it. This is
not an OS sandbox or protection against a deliberately malicious subprocess.

## Preregistration and execution

Policy SHA-256:
`6d818016b8c8ffc06268d0767721b0a85a1b5cdd5f8a63e3fea39489972b4e96`.

All prior semantic and recurrence thresholds are reused byte-for-byte. Policies:

- Current: confirmed support unchanged.
- Eroded: one 3×3 binary erosion, zero border.
- Expanded: one 3×3 binary dilation, stress test only.

The 900 feature cap, ORB preprocessing, candidate pairs, crops, ratio/Hamming tests,
RANSAC and strict acceptance gate remain unchanged. An unexpected OpenCV over-cap
result fails rather than silently truncating features. RGB/gray pixels are never
painted before detection; only the feature-center validity mask changes.
UNKNOWN/scene identities are never masked. Geometry is independently recomputed.
Each current-policy pair acceptance reproduced the prior pre-extraction experiment.

Worker predictions, masks, sampled frames, raw geometry and policy were sealed before
the analyzer opened the frozen human provenance table. An audit parent hashed human
files for preservation; those paths are not worker inputs. No thresholds were tuned
after truth reveal. Post-seal supplements retain raw ORB metadata, galleries and a
cached temporal positive control; they do not alter predictions or policies.

## Development regression: not independent mask validation

820 fixed pairs; 75 targets: 59 source,13 inserted,3 mixed. No retrieval rerun.

| Policy | TP | FP | FN | Abstentions | Source recall | Claim coverage |
|---|---:|---:|---:|---:|---:|---:|
| No-mask strict baseline |26|0|33|49|44.1%|34.7%|
| Current confirmed mask |27|0|32|48|45.8%|36.0%|
| Eroded confirmed mask |28|0|31|47|47.5%|37.3%|
| Expanded confirmed mask |26|0|33|49|44.1%|34.7%|

All three mixed targets abstain in every policy. Nonclaims are not verified negatives;
TN/specificity are unavailable. Accepted fits mean **PARTIAL_SOURCE_CORRESPONDENCE**,
not whole-region provenance. Strict provenance classification and timestamp uniqueness
do not follow from a local fit. Zero FP here is 0/13 exposed negative targets, not a
population safety guarantee or external holdout result.

Family differences (TP/positive targets):

| Development source family | Baseline | Current | Eroded | Expanded |
|---|---:|---:|---:|---:|
| Bobby |2/15|3/15|4/15|2/15|
| Lacy |12/13|12/13|12/13|12/13|
| Cris source-family group |7/10|7/10|7/10|7/10|
| Anton |3/12|3/12|3/12|3/12|
| Boxer |2/9|2/9|2/9|2/9|

The improvement is confined to Bobby. Erosion additionally accepts
`item_c4cb440b2eeb7f5a1c781bcb`; the current-mask gain is
`item_a44df703493a1b8d01cc3780`. Expanded masking loses that current-mask target gain.
These are exposed regression examples, not a basis for tuning or promotion.

## Descriptor footprint: center exclusion is incomplete

Actual ORB KeyPoint coordinates, size, octave, angle and descriptor bytes are retained
for 65 frames/views under `cases/*.npz`:39 external frames and26 masked development
crop-view variants. Extraction is deterministic and matches the prior extractor.

The footprint test uses an enclosing disk of the nominal rotated KeyPoint.size
square. **It is a patch-overlap proxy, not the exact BRIEF sample pattern or the full
pyramid/filter dependency footprint.** Orange points in galleries mark this proxy.
No validated descriptor halo was introduced.

365 correlated development crop-view variants,26 touched by the current mask:

| Measurement against original current mask | Current | Eroded | Expanded |
|---|---:|---:|---:|
| Summed excluded pixels |57,525|41,718|68,829|
| Centers inside original mask, after |0|943|0|
| Center suppression |100%|87.0%|100%|
| Nominal footprints touching original mask, after |1,407|2,361|1,216|
| Nominal-footprint suppression |83.3%|71.9%|85.5%|
| New descriptor identities outside original mask |7,507|6,501|7,607|
| Lost descriptor identities outside original mask |259|196|359|
| Net outside-mask identities |+7,248|+6,305|+7,248|

Before masking:7,248 centers and8,400 nominal footprints touch the current support.
Totals include overlapping views and are not counts of unique real-world features.
Descriptor identity includes point,size,angle,octave and all bytes; churn need not
mean a physical feature was destroyed. Outside-mask is not proven scene content.
The requested descriptive safety score remains UNKNOWN because its semantic
components—graphic suppression and physical-scene loss—are UNKNOWN. Both components
are stored separately; they are not hidden behind a numerical quality score.

Erosion excludes27.5% less area; expansion excludes19.6% more area and incurs more
outside-mask descriptor churn. This does not measure a semantic precision change.
The prior six-pixel background leak is a known qualitative warning, not enough truth
to compute mask precision/IoU. No scene/face/microphone/garment damage rate can yet be
estimated on independently annotated pixels.

## Temporal stability and geometric effects

External empty masks: centroid,IoU and boundary stability are NOT_EVALUABLE. Adjacent
descriptor repeatability is recorded separately; stable descriptors do not prove a
graphic or physical object.

A post-seal positive **development** control independently relocalizes the sole
previous operationally confirmed identity on cached ±250ms source neighbors:
19 comparisons per policy,mean IoU1.0,max centroid drift0px,area drift0px. No new
frames decoded for this supplement. This verifies short-term projected support for
one badge; it does not establish semantic boundary precision or multi-show stability.
The support-distance jitter proxy is directed, not a frame-perfect boundary metric.

`source_geometry_predictions.json` records matches,inliers,inlier ratio,support area,
residuals and strict acceptance for every fixed pair/policy. External source-time
truth is absent, so external geometry FP/recall remain UNKNOWN. Lighting,speaker and
graphic-type subgroup truth is also unavailable; family metrics must not substitute
for these missing strata.

## Architecture answers and next step

- Current mask: retain as sealed experimental evidence only; safety is unestablished.
- Eroded mask: smaller set and promising regression; not independently safer in truth.
- Expansion: stress test only; adds unvalidated pixels and regresses source recovery.
- Bottleneck: independent semantic/pixel truth and descriptor support remain unresolved.
- ORB: keep as conservative second-stage correspondence verifier, with abstention.
- Retrieval: this fixed-candidate experiment cannot quantify its share of errors.
- Embeddings: **gate NOT PASSED**. Do not install/run any now.

**Single next task:** independently annotate the sealed external proposals and real
scene controls at pixel boundaries, with UNKNOWN support explicitly retained; score
the frozen policies once. The current external sample has no admitted graphic
candidates, so additional *existing-media* positive overlay proposals are needed for
a balanced independent precision benchmark. Do not relabel the old80 or tune here.

After that gate, a bounded SSCD instance/copy-retrieval candidate is the first design
to consider, compared with DINOv2 regional features and a CLIP semantic baseline.
Use a small exact FAISS flat top-K index first; no distributed/vector service needed.
Learned similarity proposes candidates, never proves provenance. Keep the geometric
verifier unchanged and score retrieval recall and verified precision independently.
T4 runtime/VRAM/storage are UNKNOWN until measured; saved research timing claims are
not accepted as IDEOGEN measurements. This experiment does not establish crop
robustness for any learned encoder.

## Inspection and reproduction

Read-only `system_lab_projection.json` points to real galleries,metadata,temporal
measurements and geometry; it prepares inspection data without changing the frontend
or enabling execution. No decorative correspondence is presented as real evidence.

```bash
PYTHONPATH=pipeline:scripts .venv/bin/python scripts/run_graphic_mask_holdout_v1.py prepare
PYTHONPATH=pipeline:scripts .venv/bin/python scripts/run_graphic_mask_holdout_v1.py worker
PYTHONPATH=pipeline:scripts .venv/bin/python scripts/analyze_graphic_mask_holdout_v1.py evaluate
PYTHONPATH=pipeline:scripts .venv/bin/python scripts/analyze_graphic_mask_holdout_v1.py gallery
PYTHONPATH=pipeline:scripts .venv/bin/python scripts/analyze_graphic_mask_holdout_v1.py diagnostics
PYTHONPATH=pipeline:scripts .venv/bin/python scripts/analyze_graphic_mask_holdout_v1.py temporal-controls
PYTHONPATH=pipeline:scripts .venv/bin/python scripts/analyze_graphic_mask_holdout_v1.py transfer-controls
```

Outputs are immutable: use a fresh `--output` namespace for reproduction. Do not
overwrite the sealed experiment. Worker runtime65.84s,CPU,peak RSS569.1MiB;39 new
bounded decodes,zero new retrieval/model calls. Preparation hashes and later gallery/
metadata diagnostics are additional wall time, not included in that worker runtime.
