# Content support versus overlay support — regional verifier v1

## Decision

**REJECT the combined policy as a replacement. Keep crop-aware strict as the baseline;
retain residual/support diagnostics for research. No production behavior changed.**

ORB/RANSAC remains useful as a **second-stage correspondence verifier**, not a claim
that every pixel came from the source. Neither retrieval embeddings nor a new learned
model are justified by this experiment alone. The next bounded experiment should test
**native-ROI cropping before downscaling**, with identical candidates and unchanged gates.

## Frozen inputs and scope

We reused all **820 fixed pairs / 75 targets** from the prior experiment: 59 source
targets (41 EXACT_SOURCE,18 TRANSFORMED_SOURCE),13 inserted and three mixed. They cover
23 moments, seven assets and five frozen source families. Five missing-candidate items
remain excluded; all happen to have human UNKNOWN truth. There is no real UNKNOWN
truth in the eligible cohort, no native-split/PiP truth and no interval boundary truth.

The frozen80-label snapshot hash remains
`da65856cd85f2dce4a26e17c4546e05fb7e938b59fbb87a3a1ae4e41e8fe16c4`.
The audit pins541 files: the prior experiment, frozen/live review evidence, existing
verifier code and13 pre-review raw text/graphic artifacts. No review was changed,
reinterpreted or passed to the worker. Labels were joined after predictions were sealed.

Source identities, target bboxes, center timestamps, source views and candidate pool
are unchanged. No retrieval, new model, model download, GPU inference or network
inference occurred. Nearby source samples are diagnostics around the same center;
they never replace the output candidate timestamp. Current labels were already exposed:
all split breakdowns are **retrospective**, not a new independent holdout.

## Preregistration

Policy SHA:
`5f0e24a8ba184c9041c8f8e47b7684122c9ee966e0e8cd03c83d94b466919a7b`.
It was written before implementation and unchanged after scoring.

| Policy | Test |
|---|---|
| A baseline_crop_strict | Exact saved crop-aware strict decision and original selection order |
| B residual_consistent_gate | Same thresholds on final-transform residual<=4px inliers |
| C non_overlay_support_gate | B plus available mask evidence and sufficient unmasked support |
| D distributed_content_support_gate | C plus4x4 distribution, >=4 cells,2 rows/columns, entropy>=.5 and spatial separation |
| E temporal_content_consistency_gate | B plus coherent support in >=3 of five nearby source samples |
| F combined_content_verifier | D AND E |

B/C preserve >=16 inliers, >=60% of **all original ratio-test matches**, query axes
>=.18, query bounding support area>=.06, source span45x35 pixels, scale .25–6.
No denominator reduction after masking, no lowered production gate. Refit uses the
existing source-to-query similarity affine, RANSAC4px/1000 iterations/.995/seed0.
Forward residuals are measured in query letterbox pixels; we do not project through
the matrix in the wrong direction. Original and fresh masks are both recorded.

Temporal offsets are -250,-125,0,+125,+250ms; no retrieval expansion. Coherence limits
are log-scale .1, rotation5°, normalized translation .05 and support-grid Jaccard .5.
E/F are confirmation-only; they cannot rescue a failed center by relaxing its gate.

## What support means

The4x4 map records cell area, residual-inlier counts/mass, occupied cells, normalized
entropy, four-connected components, axis spans and bounding/hull support. These are
**point support proxies**, not semantic video segmentation or pixel coverage.

Raw text/graphic boxes are used only when the observation interval covers the target
and a recorded frame lies within500ms. Untimed canonical bbox samples and prior human
caption calibration are not silently promoted to exact masks.57 targets have usable
raw box records; source-side OCR/logo masks are unrecorded.

Masks are KNOWN only with independently recorded VERIFIED/HUMAN_CONFIRMED state.
All actual masks in this run are **SUSPECTED**. An additional preregistered suspicion
rule marks compact residual support: >=16 points, bbox area<=.12, >=75% mass in two
adjacent cells. It detects localization, **not a semantic logo**. Missing masks are
UNKNOWN, never NOT_OBSERVED. Outside a mask is not proven video content.

Across820 pair hypotheses:585 have SUSPECTED masks and235 remain UNKNOWN. There are
no KNOWN or verified NOT_OBSERVED examples. The “overlay-present” breakdown means
**machine mask availability**, not human-confirmed overlay presence.

Outputs are experimental: PARTIAL_SOURCE_CORRESPONDENCE, NO_VERIFIED_SOURCE or
UNKNOWN. WHOLE_REGION_SOURCE is represented but deliberately disabled: sparse points
cannot prove a whole region. No rejected fit becomes INSERTED. MIXED remains a separate
human class; none of the six policies accepts these three mixed targets in this run.

## Results and ablation

These are binary **source-correspondence** metrics, not whole-region label accuracy.
TP combines exact/transformed for recovery only; raw categories remain separate.

| Policy | TP | FP | FN | Recall | Precision on known claims | Abstentions/75 |
|---|---:|---:|---:|---:|---:|---:|
| A baseline |26|0|33|44.1%|26/26|49|
| B residual |26|0|33|44.1%|26/26|49|
| C mask exclusion |15|0|44|25.4%|15/15|60|
| D distribution |8|0|51|13.6%|8/8|67|
| E temporal |25|0|34|42.4%|25/25|50|
| F combined |8|0|51|13.6%|8/8|67|

All policies abstain on all13 inserted targets. There are no true negatives or
specificity measurements: NO_VERIFIED_SOURCE is not an explicit negative judgment.
Observed100% precision on few correlated claims is not a production guarantee.
Coverage is34.7%,34.7%,20.0%,10.7%,33.3%,10.7% respectively. On22 reviewer-confirmed
center timestamps, recoveries are13,13,6,3,13,3. Those confirmations were machine-assisted.

Full breakdowns by family, target region, composition, exact/transformed label, mask
availability, candidate confirmation, target area and frozen split are in `evaluation.json`.

## What we learned

### Residual consistency improves measurement, not target recovery here

593/820 pairs have an estimated transform. Fresh residual checking removes65 points
across56 pairs and adds382 across163. Re-estimated OpenCV masks reproduce the old
masks exactly. Pair acceptances increase81 ->88 (**seven newly accepted pairs**),
but these belong to already recovered targets: **zero new targets and zero lost**.
A real newly accepted-pair visualization is in `cases_supplement/`; it is not reported
as a new target recovery. The eight main cases include a corrected residual measurement
and explicitly state that no target-level residual-recovery case exists.

### Overlay filtering mostly exposed missing evidence

C loses11 source recoveries relative to B. **Nine lack usable masks**; this is an
availability restriction, not evidence of overlay contamination. Two are actually
filtered by SUSPECTED masks:

- Mark bottom: real matches concentrate on the moved channel logo. The baseline accepts
  this pair even though its evidence supports branding, not the underlying footage.
- Anton canvas: the supposedly suspicious compact matches are visibly on the **real
  face and microphone** inside an inset video. Compactness incorrectly masquerades as
  overlay evidence. The human source label is retained unchanged.

Thus the same geometric heuristic can suppress a real video match and reject a
branding-only fit. It must not be promoted as a semantic logo detector.

### Bobby and Mark diagnostics

- Bobby top: original111/128 inliers ->110 residual inliers; all residual support lies
  inside a SUSPECTED localized region; zero unmasked residual inliers.
- Mark right: original150/155 ->151 residual inliers; again100% masked, zero unmasked.
- Both were already rejected by the strict spatial gate. Blocking these two diagnostic
  fits does **not** add two prevented final false positives.
- Bobby's original42/75 whole-source fit becomes40 residual inliers (39 unmasked);
  it still fails the unchanged ratio gate. This does not undo the successful source-crop
  hypotheses in the previous experiment.

The benchmark labels these videos SOURCE, so a branding-only fit can coincide with a
correct binary answer. Human provenance labels are not per-correspondence truth. We
cannot derive a precise logo false-support rate without more independent spatial truth.

### Temporal consistency is not a semantic discriminator

91/820 pair hypotheses pass the temporal confirmation rule. Median support flatness
is.75. E loses one source target and recovers none; F retains D's eight. The source
window compares one fixed edited image to nearby source frames: it is not optical flow,
edited-video temporal tracking, or independent far-time negative evidence. A stationary
logo and a stationary scene can both look coherent. Do not infer “logo” from flatness.

### Causal attribution is limited

The33 B-source misses have overlapping flags:25 poor query support,23 low inlier ratio,
15 insufficient inliers,14 poor source support and two implausible transforms. Every
miss has at least ten tentative matches somewhere in its fixed pool, but these may be
logos or repetitive textures; this does not prove useful local features exist.
Wrong candidate time versus missing true content features cannot be apportioned:
there are no human-verified INCORRECT timestamp controls. Nine misses remain even on
the22 confirmed source timestamps. We do not invent causal percentages.

## Continued solution investigation

After sealing/scoring, read-only diagnostics found two concrete avenues:

1. **Input resolution:** current decode scales the entire image to512, then crops the
   target/source view, then ORB resizes that crop to512 again. Metadata-only audit of13
   media files finds potential sampling headroom in280 source-pair views and450 query
   views, up to1.78x linear detail. Enlarging a thumbnail cannot restore that detail.
   This is a code/metadata finding, **not measured classifier improvement**.
2. **Wrong transform hypothesis:** C discards inliers after fitting the original model;
   it never refits against the unmasked *raw* matches. Bobby's logo case leaves17 raw
   unmasked correspondences but zero current-model inliers. A masked refit could be
   tested. Mark leaves only two raw unmasked matches, so a refit alone cannot meet the
   unchanged16-inlier minimum; feature extraction/detail must change first.

**First next experiment:** fixed-candidate **native ROI before resize** versus the
current thumbnail-first representation, independently ablating query/source/both.
Keep the same timestamps, views,900-feature budget, strict gate and partial-only
semantics. Do not add the failing compactness veto. A prepared plan is saved; no new
predictions for it were generated. Learned retrieval remains unsupported as the first fix.

## Runtime, failure handling and preservation

One partial worker stopped on an empty FFmpeg image near EOF, before sealing or
human scoring. Its log, manifest/code identities and129 frame hashes are retained.
The runner was corrected to treat unavailable neighbors as missing evidence and
resume only hash-pinned images. **Policies did not change**. Final metrics were computed
once after the successful seal; the pre-execution revisions document runtime/error
handling changes rather than hidden threshold tuning.

Successful resumed pass:40.70s CPU,3210 neighbor comparisons,2142 neighbor fits,
185 bounded neighbor frames total (129 reused from the failed attempt,56 newly decoded),
39.76MiB neighbor PNGs and550.2MiB peak RSS. The failed attempt's wall time is UNKNOWN,
so40.70s is **not cold-run or complete end-to-end cost**.70 unavailable neighbor requests
are recorded:60 negative-time requests and ten empty decoded images. No evidence is
filled in for them. All79 previous frames are reused; no media/full-video copies.

## Run / inspect

```bash
PYTHONPATH=pipeline .venv/bin/python scripts/run_content_support_verifier_v1.py prepare
PYTHONPATH=pipeline .venv/bin/python scripts/run_content_support_verifier_v1.py run
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_content_support_verifier_v1.py evaluate
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_content_support_verifier_v1.py render
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_content_support_verifier_v1.py diagnose-solutions
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_content_support_verifier_v1.py audit-resolution
```

Existing sealed outputs reject overwrite; a repeat requires a new namespace with
the original policy/audit and `--output`. No repeated holdout tuning was performed.
`system_lab_projection.json` prepares real source/target/match/support panels for
read-only inspection. It does not enable a UI route, execution controls or production
writes. Technical details and uncertainty remain explicit; illustrative telemetry is absent.

Focused tests cover hashes, fixed-pair identity, residual determinism, synthetic shared
logos, true crops, unrelated images, partial-vs-whole semantics, source gating, worker
label isolation, EOF handling and real preview hashes. No frontend change/build or
full repository/GPU suite was needed. Nothing was staged or committed.

## Subsequent authorized follow-up

The native-ROI experiment proposed above was separately preregistered and then run
after this v1 scoring. It failed its safety gate: native-source sampling gives28/59
source recoveries but introduces two logo-led false claims on football inserts.
All native variants are rejected. See `docs/regional_provenance_solution_followup_v1.md`
and `artifacts/regional_native_roi_verifier_v1/`. The initial recommendation above is
retained as experiment history, not the current next action. The next prepared step
is independent reusable-graphic identity before geometry; no third classifier was run.
