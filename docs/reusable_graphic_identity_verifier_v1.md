# Reusable graphic identity + masked geometric refit v1

## Decision

**Do not replace the crop-aware strict baseline.** This isolated pilot measures no
target-level improvement. Independent recurrence localizes the Bobby/Mark branding
mechanism in the exploratory arm, but recurrence also finds a real plant and broad
background patches. Reliable graphic identity and mask boundaries remain unresolved.
No production behavior, review, model, retrieval candidate or prior artifact changed.

## Frozen inputs and preregistration

- Same75 eligible targets,820 fixed candidate/view pairs:59 source,13 inserted,3 mixed.
  Five missing-candidate targets remain excluded; their frozen human truth is UNKNOWN.
- Source includes41 exact and18 transformed labels;23 moments/seven edited assets/five
  frozen families. Six distinct original source files are available for discovery.
- Frozen80 snapshot SHA remains
  `da65856cd85f2dce4a26e17c4546e05fb7e938b59fbb87a3a1ae4e41e8fe16c4`.
- Input audit pins1,018 prior experiment/review/production files. The old sealed fixed,
  content-support and native-ROI outputs are preserved byte-for-byte.
- Policy SHA, registered before worker execution and unchanged after scoring:
  `0290ca74b8469b81eb33b02d9a9b64ccd16b1b18a27893581cb73b906797a41e`.
- No new retrieval, source timestamp, source crop, native-ROI input or pair feature
  extraction. Existing512-thumbnail/900-feature inputs and raw ratio-test matches
  are reused. New source frames are **discovery evidence only**, never candidates.

These labels and families were already exposed during previous experiments. This is
a retrospective, correlated pilot, not independent holdout validation or a promotion.

## Independent discovery

Eight uniformly spaced source frames per original source:48 bounded FFmpeg seeks,
no full-video decode. The schedule is `(i+.5)*duration/8`, independent of target times
and human answers. Each frame uses the existing900-feature ORB description.

Nine overlapping windows propose patches. A patch must have recurring descriptors
and geometrically consistent localization in at least three temporally separated
frames; compactness, OCR, high contrast and persistence alone cannot qualify it.
Minimum separation30s, within-source span120s; context variation requires both an
outside-patch pHash distance>=12 and mean grayscale difference>=.12. These are
preregistered appearance proxies, **not recorded scene IDs or semantic labels**.

LIKELY requires>=3 independent frames and>=2 context groups. CONFIRMED additionally
requires>=4 frames,>=2 original source assets and>=3 context groups. A current pair
cannot confirm an identity: query media and source samples within30s of its candidate
are excluded; the anchor and sufficient independent support must survive exclusion.
Current-pair matching can only *localize* the independent template.

The catalog contains **7 LIKELY identities,0 CONFIRMED**, from25 qualifying proposals
before deduplication. They have3–8 samples,507–2,247s spans and2–4 context groups.
One has two original source assets but insufficient samples/context for confirmation.
True cross-scene counts and OCR identities are UNKNOWN, not fabricated.

Actual galleries expose both useful and incorrect hypotheses:

| Independent recurring patch | Inspection finding |
|---|---|
| Tight MYBOOKIE sponsor and channel badges | Reappear across different speakers, framing and an outdoor ad |
| Bobby channel-art patch | Repeated artwork, localized separately into query/source |
| Mark/Baltimore channel-art patch | Repeated artwork across distant source times |
| Two broad patches around graphics | Include real window/plant/background pixels; overbroad masks |
| One plant patch | A real set object, **not a graphic** |

These are agent inspection notes on actual saved images, not new human benchmark
labels. Sealed confidence states were not changed after inspection. This is why the
likely arm is exploratory and the confirmed-only arm correctly does nothing here.

## Masking and geometric refit

Independent templates are localized separately into each fixed edited crop and source
view. A match is excluded if either endpoint lies in an eligible graphic polygon.
UNKNOWN/insufficient identities are never masked. Outside masks means only **content
candidate**, not proven underlying video. No features are replenished or reallocated.

Three controls per tier:

1. Original strict baseline.
2. Remove graphic matches, reuse the old transform and returned inlier membership.
3. Remove matches **before** estimating a new source-to-query similarity affine.

All geometry stays fixed: ratio .77/Hamming72, RANSAC4px/1,000 iterations/.995/seed0,
inner8/.50 and45x35 source span, outer16/.60, query axis .18/area .06, scale .25–6.
The denominator after exclusion is remaining original ratio-test correspondences;
the .60 threshold is unchanged. Both original and remaining denominators are recorded.
The subtract control can improve its fraction without changing the transform; such
an acceptance is not proof of new content correspondence.

Every pair records original/remaining counts, OpenCV and residual-consistent masks,
query/source support, grid support, scale/translation/rotation, residuals and precise
rejection reasons. Baseline acceptance is reproduced against all820 saved decisions.

Accepted output is `PARTIAL_SOURCE_CORRESPONDENCE`, with whole-region provenance
UNKNOWN. `WHOLE_REGION_SOURCE` is intentionally disabled. Failure never means INSERTED.
The three human MIXED targets remain outside the binary source/insert denominator.
Existing EXACT/TRANSFORMED labels are preserved: a crop or affine fit does not itself
mean TRANSFORMED_SOURCE. Ordinary crop/resize/reframe is permitted by Contract v2 EXACT.

## Results and ablation

| Policy | TP/59 | FP/13 | FN | Recall | Precision on claims | Abstentions/75 |
|---|---:|---:|---:|---:|---:|---:|
| Baseline crop strict |26|0|33|44.1%|26/26|49|
| Confirmed subtract only |26|0|33|44.1%|26/26|49|
| Confirmed masked refit — primary |26|0|33|44.1%|26/26|49|
| Confirmed+likely subtract only |26|0|33|44.1%|26/26|49|
| Confirmed+likely masked refit |26|0|33|44.1%|26/26|49|

Coverage34.7% for all arms. Zero source targets gained/lost; zero mixed claims. No
explicit negative predictions: abstentions are not true negatives, specificity is
unmeasured. Thirteen correlated negatives do not establish production precision.

The primary is a **no-op due to no confirmed identities**. It cannot establish whether
good confirmed masks would help. The likely arm masks216/820 pair hypotheses;76 pairs
across20 targets have>=50% overlap with recurring-patch masks. These are not measured
branding frequencies. Three pairs lose all recorded points;325 pairs retain>=16 raw
unmasked correspondences versus422 originally. Remaining points are not proven content.

Pair-level acceptances:81 baseline;84 likely subtract-only (+7/-4);83 likely refit
(+6/-4). All changes belong to already recovered targets. Removing support from some
branding-led pairs does not eliminate other selected hypotheses for the same target.
Zero final false-source claims were prevented because baseline already had zero.

### Bobby and Mark

- Bobby high-inlier:111/128 original inliers; likely identities remove117 matches,
  leaving11. Full refit has8 inliers and fails the unchanged minimum/spatial gate.
- Mark high-inlier:150/155 original inliers; likely identity removes154 matches,
  leaving1. Refit abstains before fitting.
- Both were already strict-gate rejections: do not report two prevented false positives.
- Baseline-accepted Mark-bottom diagnostic:60/68 inliers,66 likely matches removed,
  leaving2. That **pair** is blocked, but another pair still accepts the target.
- Anton face/microphone: no identity localized,0/33 matches removed;21 inliers and
  the source correspondence survives. This fixes the previous compactness control
  on this pinned pair, not a general guarantee for all faces/scene objects.

Real content can still be masked: the plant identity is scene content and broad
graphic-adjacent boxes include background. Exact valid-content match counts remain
UNKNOWN without per-point mask truth. No target-level source claim was lost.

## Failure taxonomy and architecture answer

The33 source abstentions remain. Saved rejection flags distinguish too few remaining
matches, low fraction, weak spatial span, implausible transform and missing baseline
geometry. They cannot establish mutually exclusive causal counts for wrong timestamp,
blur, crop size, texture or semantic graphics. The causal register preserves UNKNOWN;
it does not convert overlapping flags into invented percentages.

Independent recurrence localizes the Bobby/Mark *appearance* mechanism in the likely
arm; it does not validate semantic graphic masks. After exclusion these controls have
too few features for the unchanged gate. Masked refit cannot manufacture evidence.
ORB/RANSAC remains appropriate as a **second-stage point-correspondence verifier**,
not primary whole-region attribution. This experiment does not measure retrieval.

The learned-model gate has **not passed**: graphic identity and mask tightness remain
uncontrolled, while the primary is underpowered. Do not introduce embeddings merely
because this refit failed to improve recall. If later justified, a hybrid could use
embeddings for candidate reranking/regional hypotheses and local geometry for supporting
correspondence. SSCD(+FAISS) would address copy retrieval; DINOv2(+FAISS) regional
appearance is another research hypothesis; CLIP semantic similarity is not pixel proof.
None was installed, run or performance-ranked here.

**Single next bounded experiment:** independent graphic-mask precision/tightness
validation, including repeated logos across unrelated source clips versus genuine
plants, faces, microphones and garments. Freeze those external masks separately from
the80 provenance answers. Only after that, compare **mask-before-ORB extraction with
the same900-feature budget** against post-match masking on these fixed candidates.
Do not tune thresholds or paint masks to fit the current80 labels.

## Isolation, failures, performance and inspection

The worker uses an explicit Python file-open allowlist: only pinned machine files,
source media, code and its own output namespace. Human files, even hash-only reads,
are denied. The scorer verifies1,018 preservation hashes and prediction/catalog/
diagnostic seals **before** loading human labels. This is Python I/O isolation, not
an OS process sandbox. Fixed FFmpeg subprocesses only decode the planned source paths.

The first attempt decoded48 frames and sealed the catalog, then the guard blocked a
lazy standard-library `cp437` codec import while opening an NPZ. That traceback and
initial manifest are preserved. A separately recorded execution revision permits
standard-library code imports and pins the original catalog/frames; no discovery,
policy or threshold changed. No human evaluation happened before the successful seal.

The resumed worker took3.10s CPU wall time,2.45s for localization/refits,215MiB peak RSS.
The failed attempt's complete duration and cold discovery time are UNKNOWN.48 saved
source PNGs total10.30MiB; no video copies. Recorded frame times are requested seek
times; decoded PTS remains UNKNOWN. No GPU, model download, network inference or new
retrieval. No frontend changes or build were required.

Seven real identity galleries and nine real3x3 case panels are indexed under
`artifacts/reusable_graphic_identity_v1/cases/`. They show actual crops, source candidates,
mask polygons, raw/excluded/remaining correspondences and baseline/refit transforms.
`system_lab_projection.json` is inspection data only: no new route, execution control
or production write path. Semantic inspection notes are separate from sealed outputs.

## Commands

```bash
PYTHONPATH=pipeline .venv/bin/python scripts/run_reusable_graphic_verifier_v1.py prepare
PYTHONPATH=pipeline .venv/bin/python scripts/run_reusable_graphic_verifier_v1.py run
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_reusable_graphic_verifier_v1.py gallery
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_reusable_graphic_verifier_v1.py evaluate
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_reusable_graphic_verifier_v1.py render
PYTHONPATH=pipeline .venv/bin/python scripts/analyze_reusable_graphic_verifier_v1.py diagnose
```

Outputs reject overwrite; reruns require a new namespace with the original audit and
policies. `prepare-resume` exists solely for a failed, unsealed worker, retaining the
first manifest/log and hash-pinned catalog. No files were staged or committed.
