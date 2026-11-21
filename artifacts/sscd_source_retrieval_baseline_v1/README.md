# SSCD source retrieval baseline v1

**EXPERIMENTAL · completed · no production change or promotion**

80 region queries, ten source videos, exactly 3,869 cached source timestamps. Per-query/per-mode pools remain identical to ORB, not the union of refinements. Both predictions were sealed before truth access.

## Video ranking

| Mode | Split (eligible) | ORB R@1 | SSCD R@1 | SSCD R@3 | SSCD R@5 | SSCD MRR |
|---|---|---:|---:|---:|---:|---:|
| no_prior | ALL (62) | 38.7% | 95.2% | 96.8% | 96.8% | 0.9640 |
| no_prior | DEVELOPMENT (35) | 45.7% | 100.0% | 100.0% | 100.0% | 1.0000 |
| no_prior | HOLDOUT (27) | 29.6% | 88.9% | 92.6% | 92.6% | 0.9173 |
| recorded_prior | ALL (62) | 43.5% | 95.2% | 96.8% | 96.8% | 0.9640 |
| recorded_prior | DEVELOPMENT (35) | 51.4% | 100.0% | 100.0% | 100.0% | 1.0000 |
| recorded_prior | HOLDOUT (27) | 33.3% | 88.9% | 92.6% | 92.6% | 0.9173 |

R@10 is 100% for both representations in a ten-video pool; it is not a useful safety claim. No SSCD similarity threshold is fitted. No-candidate rate is zero because this is an unthresholded ranking experiment, not evidence of safe abstention.

## Paired video outcomes

| Mode | SSCD-only top-1 wins | ORB-only wins | Both correct | Both fail | Oracle union R@1 / R@3 |
|---|---:|---:|---:|---:|---:|
| NO_PRIOR | 35 | 0 | 24 | 3 | 95.2% / 96.8% |
| RECORDED_PRIOR | 32 | 0 | 27 | 3 | 95.2% / 96.8% |

Oracle union is **ORACLE / NOT IMPLEMENTABLE RESULT**. It provides no video-rank gain over SSCD here. Lower-rank improvements and Pearson rank correlation are saved separately. All three remaining video misses are full/top/bottom regions of one blurred Boxer moment, not three independent videos. Other root causes remain UNKNOWN.

## T4 nominal point diagnostics — not source-window recall

| Mode | ORB median / P90 | SSCD median / P75 / P90 | SSCD >15s error |
|---|---:|---:|---:|
| no_prior | 422.045s / 1197.274s | 348.224s / 933.669s / 1757.825s | 21/22 |
| recorded_prior | 0.875s / 1087.050s | 286.179s / 933.669s / 1757.825s | 18/22 |

T2 is excluded. There are zero verified source windows. Point diagnostics use the highest-scoring frame in the correct video, never the nearest answer. The 15s flag is the pre-existing global sampling interval, not invented truth tolerance. SSCD selects the correct video but often the wrong instance; recorded-prior samples are available but do not receive a ranking bonus.

## Separate unchanged RANSAC

| Mode | Correct-video frames survive | Wrong-video frames rejected | Queries with accepted correct-video geometry |
|---|---:|---:|---:|
| NO_PRIOR | 59/585 (10.1%) | 35/35 | 10/62 |
| RECORDED_PRIOR | 68/589 (11.5%) | 31/31 | 12/62 |

The unchanged gate is still vulnerable on the old forced artwork pair; SSCD moves it out of the checked shortlist. SSCD has zero accepted wrong-video fits among the eligible positive queries’ checked top-ten frames (35/31 wrong-video candidates). This is not global provenance precision. Accepted correct-video query counts are 10/62 and 12/62 versus ORB’s 9/62 and 12/62. Holdout accepted-correct-video recovery is 0/27 in both SSCD modes. Correct video does not establish correct time or whole-region pixels.

## Artwork, negatives and UNKNOWN

Mark bottom control: ORB’s wrong episode had 98/104 tentative matches at 370/379s. SSCD cosine at those same wrong frames is 0.1409/0.1395; it ranks the original source video first (top frame 1260s, cosine 0.2393), with the old wrong video second. The correct nominal point is 1137.000s: wrong-video ranking fixed, 123.000s temporal error remains. See `cases/mark_wrong_video_sscd_diagnostic.json` and the real comparison panels.

Inserted targets (N=13) have median top cosine 0.1700, p10–p90 0.1440–0.2152. Exact-source targets have median 0.3156/0.3213 and transformed targets 0.4093/0.4111. These distributions are not a calibrated decision threshold. Four relationship-unestablished UNKNOWN controls have similarity 0.9858–0.9909. They remain UNKNOWN, not automatically negative truth or newly confirmed source labels. For the 13 INSERTED targets, both modes rank the original source first twice, but accept zero original-source geometric fits. Five other-video fits remain origin-unlabeled; UNKNOWN controls account for another 40 accepted frames. This is not global 0-FP provenance. See `negative_verification_analysis.json`. No ORB-wins gallery can be shown because there are zero unique ORB video wins.

## Runtime / storage

- T4 float32 model inference + batch transfer/normalization: 34.583s for 3,949 images.
- Source/query cache creation wall (includes decode, replay validation, preprocessing, preview writes): 1235.587s.
- Cached retrieval mean: 2.426ms; cosine + sort mean: 1.234ms. Neither includes inference or RANSAC.
- Cold worker wall: 1437.721s. Model load: 0.350s. Inherited compressed ORB-index reconstruction adds CPU overhead.
- Embedding NPZ cache: 7.14 MiB; lossless inspection frames: 792.74 MiB; single checkpoint: 94.22 MiB.
- Peak allocated/reserved CUDA memory: 859.9/1166.0 MiB; process RSS peak 1.93 GiB.

The measured worker timer excludes Python/import/input verification, protocol preparation and checkpoint download. Do not compare cold SSCD wall with ORB per-query matching as equivalent workloads. Cached ranking does not measure live single-image embedding latency. Reusable embeddings and previews live in the narrowly ignored `data/experiments/sscd_source_retrieval_baseline_v1/` cache.

## Decision / next experiment

SSCD is materially stronger for closed-pool source-video identity, not temporal instance retrieval or final provenance. ORB has no unique top-1 video wins here, but ORB + recorded prior has much better nominal-point localization. There is no evidence for a video-rank-fusion retriever from the oracle union.

**Next: SSCD video shortlist → recorded-machine-prior bounded temporal localization → unchanged local/geometric verification.** Keep representation and frame pool fixed first; preregister temporal selection before evaluation, using no human timestamp in candidate generation. Compare against both current SSCD and ORB + prior. Require improved T4 median/P90 with no new accepted wrong-video/artwork fits. This is a separate future experiment, not implemented here. No DINOv2, CLIP, FAISS, masking or hybrid retriever is executed.

## Trust limits

The holdout has historical exposure. Regions share 28 cached images; they are not 80 independent videos. Three failures are one Boxer moment; the 22 point labels and five holdout points are small, machine-assisted nominal-point truth. The fixed refinements were ORB-selected. Ten-video closed-pool recall does not demonstrate open-world originality, exact instance matching, or safe provenance classification. No production promotion.

## Inspection / validation

Open `/#/system-lab/experiments?experiment=sscd-retrieval-baseline`. Explicitly load evaluated truth to enable disagreement/branding/timing filters. All images are real saved frames; endpoints are GET-only. `validation.json` and `files_changed.json` record final checks and the task boundary. Human truth, prior sealed artifacts and production verifier hashes remain protected.
