# SSCD source retrieval baseline v1

This is an offline representation comparison, not a production source matcher.

## What stays fixed

The 80 query records, normalized target boxes, ten-video source pool, human truth freeze, split and metric denominators are byte-identical to the completed ORB baseline. Each query/mode searches **its own original ORB score-log frame set**. The 3,869-frame union is an embedding cache, not a larger pool exposed to every query. No new timestamp is sampled. Recorded priors remain original machine signals; human-confirmed timestamps are evaluator-only.

The ORB-selected refinements favor the incumbent's sampling strategy. This benchmark measures representation quality conditional on those samples. It does not measure SSCD's own coarse-to-fine localization strategy.

## Representation

One official `sscd_disc_mixup.torchscript.pt` checkpoint (ResNet50, 512 dimensions) is used. Meta recommends this default in its [official documentation](https://github.com/facebookresearch/sscd-copy-detection#pretrained-models). The isolated worker uses the documented square preprocessing: direct RGB resize to 320×320, bilinear interpolation, ImageNet mean/std, float32 inference, L2 normalization. No whitening, centering, test-time augmentation, or score normalization is fitted.

The checkpoint hash is recorded in `model_manifest.json`. The upstream repository declares MIT licensing; the reference is recorded rather than inventing a separate checkpoint license. No dependency installation or second model download is needed.

SSCD ranks by cosine dot product only. Ties use source identity then timestamp. Source-video rankings use each video's highest-scoring frame, exactly as ORB does. There is **no calibrated similarity abstention threshold**. Returning a ranked video is not a source/provenance claim. Negative similarity distributions are diagnostics, not a newly fitted gate.

## Pixel and cache controls

Source frames use the original decoder and requested timestamp. Every reconstructed source frame must reproduce the saved ORB keypoint positions and descriptors byte-for-byte; a mismatch aborts. SSCD sees the decoded native frame, while lossless 512-pixel previews are separately cached for inspection. PTS is recorded where OpenCV exposes it; FFmpeg fallback PTS remains UNKNOWN.

Query crops use the same pinned JPEG and crop function as ORB. Source embeddings are cached once under `data/experiments/sscd_source_retrieval_baseline_v1/`, with per-frame identity, tensor/pixel/embedding hashes and model hash. Preview images and checkpoint are local data assets, not Git source. Resuming completed source caches verifies model, schedule and NPZ hashes.

## Evaluation boundary

The worker does not import the truth bridge or evaluator. It seals both modes, their embedding manifest and runtime before the separate evaluator opens frozen truth. The evaluator calls the **unchanged** ORB `score_rows` implementation. Video recall denominators are 62 overall, 35 development, 27 holdout. T4 nominal point diagnostics use 22/17/5 items. T2 intervals are excluded. Verified source-window recall remains unsupported.

Point error uses the highest-ranked frame in the correct video, never the nearest frame to the answer. These are requested nominal timestamp diagnostics, not native frame PTS accuracy. The historical holdout has been evaluated in earlier experiments; it is not fresh validation.

The paired outcome categories refer to top-1 video success: SSCD_WINS, ORB_WINS, TIE (both correct), BOTH_FAIL (both wrong). Lower-rank improvements and Pearson correlation of correct-video ranks are separate. Oracle union Recall@1/@3 selects whichever model was right using truth: **ORACLE / NOT IMPLEMENTABLE RESULT**.

## Geometry and negatives

The unchanged ORB900/local-RANSAC verifier processes SSCD's top ten frame hits after ranking. Correct-video survival, wrong-video rejection and accepted correct-video query counts do not establish correct temporal instance or whole-region provenance. Ranking metrics are never recomputed after verification.

INSERTED truth negates the reference's original source, not all possible distractor footage. UNKNOWN remains unknown. Repeated show artwork may appear in an overlay or on a physical studio screen; this experiment does not invent new graphic semantic truth.

## Commands

```bash
PYTHONPATH=pipeline .venv/bin/python scripts/freeze_visual_retrieval_truth_v1.py --verify
# Prepare once after installing the single documented checkpoint at the recorded model path:
PYTHONPATH=pipeline:. .venv/bin/python scripts/run_sscd_source_retrieval_v1.py --prepare
PYTHONPATH=pipeline:. .venv/bin/python scripts/analyze_sscd_source_retrieval_v1.py --prepare
CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONPATH=pipeline:. .venv/bin/python scripts/run_sscd_source_retrieval_v1.py
PYTHONPATH=pipeline:. .venv/bin/python scripts/analyze_sscd_source_retrieval_v1.py
```

Existing sealed files are never overwritten; a new attempt requires a separate experiment version. The evaluator also refuses changed code, manifest, model, schedule or prediction hashes.

## Inspection

System Lab → Experiments → SSCD retrieval baseline v1:

`/#/system-lab/experiments?experiment=sscd-retrieval-baseline`

Only GET endpoints are added. Truth/correctness filters require a verified saved evaluation and an explicit “Load evaluated truth” action. Panels show real query crops and recorded top-three source-video frames. Missing evidence is never synthesized. No execution control is present.

Results and limitations are recorded in the experiment README after the sealed evaluation. Runtime separates decoding/preprocessing wall, model inference, cached similarity/ranking, RANSAC and model loading. Parallel source decoding sums are not additive wall time.

The cache-creation wall also includes ORB replay validation and preview writes. The cold run reloads the existing compressed ORB indexes for downstream verification; those helpers repeatedly decompress arrays while reconstructing features. That inherited CPU overhead is not SSCD inference or cached similarity cost. No production/helper refactor is made to improve this timing comparison.

## Research checked against code

| Saved idea | This experiment |
|---|---|
| `claudev2.md`: copy-specific SSCD shortlist, then local geometry | Implemented experimentally here with exact NumPy cosine search and unchanged downstream ORB/RANSAC. Multi-crop indexing remains untested. |
| `perplexity2.md`: SSCD is not temporal/panel attribution by itself | Preserved: video ranking and T4 point diagnostics remain separate from provenance. Temporal Hough/DTW and regional DINO tokens remain research. |
| `geminiv2.md`: high similarity thresholds, precise speed forecasts and strong overlay robustness claims | Not adopted. No threshold is borrowed, actual timing is measured, and the repeated-artwork control is evaluated explicitly. |
| Existing foundation SSCD/FAISS provider slots | Frozen historical descriptors remain untouched. This standalone TorchScript experiment does not make production adapters available. FAISS is not used. |

The upstream README confirms the selected checkpoint, dimensions, normalization and preprocessing. It does not establish IDEOGEN precision or immunity to shared artwork. No claim from research notes substitutes for this benchmark's recorded results.
