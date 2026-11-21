# Solution follow-up: native ROI resolution ablation

This is the separately preregistered follow-up authorized after content-support v1.
It changes **input sampling only**, not production, source candidates, labels or gates.

## Why test it

Current code downsamples whole frames to512, crops a region and resizes that region
again for ORB. Metadata-only inspection of13 media files found up to1.78x linear
sampling headroom. That is a real preprocessing limitation, not proof that correcting
it would improve provenance. We therefore preregistered query-only, source-only and
both-side native-crop-before-resize variants before generating their predictions.

Policy SHA: `ae119959fd0a88fad469a85dd8432f14e3310933f72f652c8fd687d5cb0ee5c9`.
Same75 targets/820 fixed center pairs; no new retrieval, temporal search, overlay mask,
threshold change, model, dependency or download.900 ORB features and the original
16-inlier/60%/spatial-support gate remain unchanged. Headroom<=1 reuses old thumbnails.

## Result: reject all three replacements

| Representation | TP/59 | FP/13 | Precision on known claims | Recall | Abstentions/75 |
|---|---:|---:|---:|---:|---:|
| Saved thumbnail baseline |26|0|26/26|44.1%|49|
| Query native ROI |24|2|24/26|40.7%|49|
| Source native ROI |28|2|28/30|47.5%|45|
| Both native ROIs |26|2|26/28|44.1%|47|

Every candidate violates the preregistered no-added-false-source gate. Source-only
adds two nominal source recoveries in **one Bobby family**, not the required three
across two families. No variant accepts mixed targets. No whole-region proof is claimed.

The two false-source targets are Baltimore bottom regions at separate moments:
`item_9ed39b10f21cb867c075e883`, `item_15d3575dd1c22562d6d682f9`.
Actual saved image pairs show **podcast source vs football insert**, with correspondence
concentrated on the same channel-logo artwork. Native inputs make that false footage
evidence stronger. Two correlated counterexamples are not an estimated deployment rate,
but they are sufficient to reject these variants under the fixed safety gate.

The two nominal source gains are also informative:

- `item_269d0b7a9d182ceffeca647c`: predominantly channel-logo support. A correct binary
  SOURCE label does not validate this particular source moment or footage transform.
- `item_8f91ac3b2bb78cb353dd5ef9`: matches the shirt lettering/garment in actual footage.
  A reusable texture printed on clothing is **not automatically an editor overlay**.

Neither selected time was independently confirmed. On targets with a confirmed
pre-review candidate, recoveries are13/22,12/22,13/22,12/22; selected times can differ,
so this target subset must not be called exact-time validation.

## What this rules out

- More detail alone does not solve the content-versus-branding problem.
- More inliers, a good affine or a slightly larger inlier box do not establish footage
  provenance. We did **not** move the area threshold to fit the two false positives.
- Removing every compact cluster is also wrong: the previous Anton face/microphone
  example is genuine footage, and clothing graphics may be real scene content.
- SSCD/CLIP/FAISS retrieval is not shown to solve these fixed-candidate failures.

## Best next bounded experiment

**Reusable-graphic identity before geometry, plus independent content support.**

1. Freeze a tiny reusable-graphic/template set from **independent pre-review source
   artifacts or source-side repeated patches across distinct recorded shots**. Do not
   derive templates from human benchmark answers or hand-paint these false-positive
   target masks. A compact cluster by itself cannot enter as verified graphic identity.
2. Keep template identity and mask confidence explicit. Missing identity remains UNKNOWN.
   Do not identify faces, microphones or shirt text as overlays solely from geometry.
3. Mask identified reusable-graphic correspondences **before** geometry estimation;
   fit the remaining raw correspondences, not merely the inliers of a logo-led model.
4. If fewer than16 unmasked raw matches remain (Mark has only two), record insufficient
   evidence. A separate masked/spatially balanced feature-allocation arm may be needed;
   no refit can manufacture the required matches.
5. Preserve current thresholds and partial-only output. Freeze all templates/policies
   before scoring. These observed false positives become regression controls, not a
   new independent holdout. Promotion needs unseen source families/brands and better
   independent spatial truth.

This is a prepared research plan, **not implemented or evaluated**. If independent
graphic identity cannot be built cheaply, retain UNKNOWN and improve the truth/mask
contract before adding another heuristic. A learned local verifier can later be
benchmarked on known pairs; a retrieval model should not be introduced as a substitute
for evidence about which pixels matched.

## Runtime and evidence

75.57s CPU,140 bounded native ROI frames (37.69MiB), zero missing inputs, no GPU/model
or network inference. Native decoding45.14s, verification24.05s; shared caches mean
these are not separate per-arm runtimes. Exact decoded PTS remains unrecorded.

Outputs: `artifacts/regional_native_roi_verifier_v1/` including four real inspection
panels and hashes. The worker does not parse human labels for prediction generation;
its preservation guard hashes protected human files for integrity. The saved legacy
`worker_label_reads:0` denotes label records consumed, **not zero filesystem reads**.
That distinction is documented rather than presented as physical I/O isolation.

No source code was promoted, no review changed and no files were staged or committed.
No third classifier was tuned against these labels after inspecting the failures.
