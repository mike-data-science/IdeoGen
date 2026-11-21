# ORB source retrieval baseline v1

Experimental CPU baseline, with production source matching unchanged. No learned models, weights, embeddings or FAISS are used.

## Boundaries

1. **Query extraction:** existing frozen JPEG plus explicit normalized target box. The target crop is described with the existing ORB900/512 preprocessing. No human answer determines a crop.
2. **Source sampling:** every one of the ten registered source assets is retained, including four distractor-only sources. Size/mtime plus inherited full media hashes identify inputs; videos are not copied. Duration is probed from existing media container metadata.
3. **Tentative matching:** existing BF Hamming k=2, ratio <0.77 and distance <=72. This is appearance support, not geometric proof.
4. **Ranking:** `good_match_count / query_descriptor_count`. Tie order is count descending, source ID ascending, requested source time ascending. Neither inliers nor human truth enter this score. Frame rankings and source-video rankings are separate; each video's best frame determines video rank.
5. **Localization:** uniform 15s global sampling; two highest-ranked machine frame seeds per query receive +/-15s at 1s. This is the same for both modes. No temporal sequence score is invented.
6. **Verification:** the unchanged `local_verify.verify` / affine-RANSAC spatial gate checks the top ten frame hits after ranking. It cannot alter the saved raw retrieval ranking. Correct-source-video survival is not proof of the correct timestamp or whole region.
7. **Evaluation:** a separate command verifies both prediction seals and only then joins evaluator-only frozen truth.

## Two modes

**NO PRIOR:** searches all ten sources using only globally ranked features and machine-selected refinement seeds. It does not use the recorded source/time hint to choose refinement.

**RECORDED PRIOR:** same global pool and refinement, plus +/-1s at 250ms around the original pre-review ASR/source prior for its recorded source. Human-confirmed times are never substituted. This measures conditional assistance from existing machine evidence, not independent global retrieval.

**Mask policy: NONE.** Current graphic masks are not sufficiently independently validated to assume safe retrieval preprocessing.

## Abstention

Fewer than 16 good tentative matches yields `NO_RELIABLE_CANDIDATE`, matching the existing experimental tentative ORB support threshold. This is not a calibrated probability or provenance assertion. Raw ranks remain recorded even when the support gate abstains. Margin is recorded but never thresholded or tuned.

## Integrity and decoding

Protocol, source pool, query inputs, implementation hashes and environment versions are frozen before execution. Source descriptors are cached in content-version-aware NPZ files under this experiment only. Every scored frame candidate is logged in compressed JSONL. Real thumbnails are saved only for the three top source-video representatives per query/mode.

The first indexing attempt hit OpenCV's unsupported AV1 decoding path. It was stopped before ranking/sealing/evaluation and preserved in `attempt_01_cv2_decoder_failure/`. A superseding protocol records a CPU FFmpeg/libdav1d fallback. Sampling, match parameters, feature budget and gates stayed unchanged; no label-based tuning occurred. Frame decode failure now aborts instead of silently removing source evidence. FFmpeg-fallback native decoded PTS remains UNKNOWN; requested timestamps are explicit.

## Metrics and limitations

- Recall@1/@3/@5/@10 and MRR: only the 62 positive source-video eligible queries, with development and original holdout separately.
- Ranking metrics are separate from support-gated top-1 recall and wrong-video supported top-1 rate.
- No-candidate rate covers all 80 queries.
- INSERTED and UNKNOWN are reported separately. An inserted label negates the nominated original source for that selected region; it does not establish that no distractor video contains the inserted pixels. A retrieved candidate is not a false provenance claim by itself.
- T4's 22 human-confirmed nominal points support a **POINT LOCALIZATION DIAGNOSTIC**: highest-scored frame within the correct video, never the closest retrieved frame to the human answer. Median/p75/p90 are conditional on finding that video's representation; missing cases are counted explicitly.
- An additional oracle-only, post-seal sampling diagnostic measures distance from the human point to the nearest actually searched correct-video frame. It never chooses predictions or tunes sampling.
- T2 intervals are excluded from exact timing. Verified source-window recall remains UNKNOWN because T3 is empty and T4 has no verified interval boundaries.
- Recall@10 is easy in a ten-video pool. This pool is not large-scale retrieval validation.
- The original holdout has historical exposure. No model promotion or fresh-generalization claim is permitted.
- Full-source ORB extraction is intentionally the baseline; small crop support, repetitive studios and graphic contamination remain known risks, not automatically assigned diagnoses.

## Commands

```bash
# Verify existing truth before execution.
PYTHONPATH=pipeline .venv/bin/python scripts/freeze_visual_retrieval_truth_v1.py --verify

# New output namespace only: prepare then execute. Existing seals cannot be overwritten.
PYTHONPATH=pipeline .venv/bin/python scripts/run_orb_source_retrieval_baseline_v1.py --prepare
PYTHONPATH=pipeline .venv/bin/python scripts/run_orb_source_retrieval_baseline_v1.py --run

# Explicit evaluation, after both mode prediction files and prediction_manifest.json are sealed.
PYTHONPATH=pipeline .venv/bin/python scripts/evaluate_orb_source_retrieval_baseline_v1.py
```

Do not repeat preparation/evaluation over completed outputs. Preserve old namespaces and preregister a new version for any changed policy.

## System Lab

**Experiments → ORB retrieval baseline v1**

`/#/system-lab/experiments?experiment=orb-retrieval-baseline`

The page reads artifacts only. Compare NO PRIOR / RECORDED PRIOR, then enable ORB + RANSAC to inspect separate verifier evidence. Per-query truth starts hidden; **Load evaluated truth** becomes available only after a verified sealed evaluation exists. No inference, review, execution or production-write controls are exposed.

## Real measured result

80 queries were executed against ten videos (352.82 source minutes). Source-video recall uses 62 positives; nominal-point diagnostics use 22 T4 queries. There were 1,416 global source frames and 2,453 additional refinement frames. 61 queries had an original machine prior; 19 did not.

| Mode / subset | Positive N | R@1 | R@3 | R@5 | R@10 | Video MRR |
|---|---:|---:|---:|---:|---:|---:|
| NO PRIOR / all | 62 | 38.7% | 74.2% | 80.6% | 100% | 0.587 |
| RECORDED PRIOR / all | 62 | 43.5% | 82.3% | 87.1% | 100% | 0.632 |
| NO PRIOR / development | 35 | 45.7% | 82.9% | 82.9% | 100% | 0.649 |
| RECORDED PRIOR / development | 35 | 51.4% | 88.6% | 94.3% | 100% | 0.700 |
| NO PRIOR / historical holdout | 27 | 29.6% | 63.0% | 77.8% | 100% | 0.507 |
| RECORDED PRIOR / historical holdout | 27 | 33.3% | 74.1% | 77.8% | 100% | 0.543 |

**No-candidate rate was 0% in both modes.** All 13 INSERTED and all five UNKNOWN queries exceeded the old tentative support threshold. Consequently, that threshold cannot be used as confidence or reliable global-search abstention. Among positive video queries, supported top-1 expected-video mismatch was 38/62 (61.3%) without prior and 35/62 (56.5%) with prior. These are candidate ranking errors, not production provenance claims.

### Point localization diagnostic — not source-window recall

| Mode / subset | T4 N | Median error | P75 error | P90 error |
|---|---:|---:|---:|---:|
| NO PRIOR / all | 22 | 422.045s | 885.036s | 1,197.274s |
| RECORDED PRIOR / all | 22 | 0.875s | 600.813s | 1,087.050s |
| NO PRIOR / development | 17 | 687.000s | 1,106.500s | 1,462.916s |
| RECORDED PRIOR / development | 17 | 238.864s | 699.142s | 1,146.844s |
| NO PRIOR / historical holdout | 5 | 254.411s | 495.589s | 567.589s |
| RECORDED PRIOR / historical holdout | 5 | 0.574s | 1.000s | 153.047s |

Every correct video was represented for these 22 diagnostics. **The evaluator selects the highest-scored frame inside the known correct video.** This is not end-to-end top-1 timestamp accuracy. The sharp overall median change reflects the mixed population: 12/22 prior-mode errors were <=1s, while ten remained >15s. The five-point holdout quantiles are descriptive only.

The nearest actually searched correct-video frame had median nominal gap 3.5s without prior and 33.5ms with prior. All ten remaining large prior-mode errors had a sample within **0–125ms** of the confirmed nominal point. This establishes a ranking/content-support limitation beyond sparse timing coverage. It does not invent exact source-window truth.

### Separate verifier ablation

| Measure | NO PRIOR | RECORDED PRIOR |
|---|---:|---:|
| Frame hits checked | 800 | 800 |
| All candidate survival | 15.5% | 16.8% |
| Correct-video candidate survival | 75/239 (31.4%) | 85/256 (33.2%) |
| Wrong-video candidate rejection | 380/381 (99.7%) | 363/364 (99.7%) |
| Positive queries with accepted correct-video hit | 9/62 (14.5%) | 12/62 (19.4%) |
| Historical holdout with accepted correct-video hit | 1/27 | 1/27 |
| INSERTED queries with accepted original-source hit | 0/13 | 0/13 |

A single unique Mark Sanchez bottom-region fit against the wrong episode survives in both modes: 98 tentative matches, 69 existing-gate inliers, 0.7041 inlier fraction. The saved real correspondence panel shows support on reused **Double Coverage artwork**, rather than the speaker/underlying footage. The artwork also appears on a physical studio display: do not silently turn this inspection into new screen-overlay human truth. Final-transform residual recomputation supports 74 points; that diagnostic does not change the frozen gate or predictions.

Source-video identity is not frame correctness. Rejection is useful, but geometry accepted cannot become a whole-region provenance claim. This baseline provides no final provenance precision estimate across all possible inserted sources.

### Cost and next experiment

Valid cold execution: **1,706.33s (28.44 minutes)**, CPU only, including both modes, decoding, indexing and candidate previews. This is 21.33s per target for both modes together, or 10.66s per query-mode amortized over 160 evaluations. Query matching/ranking/verification/logging mean wall durations were 14.68s NO PRIOR and 14.74s RECORDED PRIOR; shared global query matching was concurrent, so these are not additive serial stage costs. Feature indexes occupy 92,832,177 bytes (88.53 MiB). There are 194 real candidate previews.

**Do not replace production matching with this ORB ranking.** The first representation experiment should compare SSCD candidate retrieval against ORB on the **same frozen source frame pool**, with the same regions and mask NONE. Exact NumPy search can isolate representation before adding FAISS. Keep existing ORB/RANSAC as a separate verifier ablation and explicitly challenge reused artwork. Respect the outstanding graphic-boundary truth gate before executing a learned experiment. No learned inference/download was done here.

CLIP semantic similarity is not the first experimental question; DINOv2 regional features remain an alternative research slot. Neither model has measured performance here. More temporal sampling alone is not the first recommendation because the residual prior-mode misses already have nearby source frames. The historically exposed pilot and five holdout time points cannot justify production promotion.

### Next experiment discipline

The **method-selection basis is development data**: nine of its 17 T4 cases still have large prior-mode errors despite source samples within 0–125ms. Holdout statistics are reported for transparency, not used to fit thresholds or choose policy variants.

The next SSCD comparison must preserve each query/mode's **actual searched timestamp set** from the compressed score logs. The 3,869-frame cache is a union of different queries' refinements; exposing that entire union to every SSCD query would change the experiment. An embedding cache may cover the union, but query eligibility masks must match the ORB candidate schedules. Report a uniform-only 1,416-frame control separately; ORB-seeded refinement is conditional, not a standalone SSCD refinement policy. Pin decoded pixels/decoder identity and an ORB replay control before attributing gains to representation. Mask NONE and the independent geometric ablation stay fixed. See `architecture_decision.json`.
