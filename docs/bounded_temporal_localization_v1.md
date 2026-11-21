# Bounded Temporal Localization v1

Offline experiment. **No production change or promotion.** All predictions were sealed before the evaluator joined frozen truth.

## Existing architecture and scope

SSCD keeps its sealed top-1 source identity; no human source substitution and no ORB/SSCD global retrieval fusion. The 80 query regions and ten-source pool are unchanged. Source-video R@1 remains 59/62 (95.2%), development 35/35 and holdout 24/27. Source-video retrieval and temporal localization are separate outcomes.

Existing `reverse_edit/visual_alignment.py` already performs ASR-anchor local search with 500 ms samples within ±5 seconds, ORB900, geometry and neighboring hits. This experiment reuses its feature/matching primitives and search constants, without invoking or altering production. Its whole-canvas, geometry-coupled ranking is not silently reused as a region retrieval score. `visual_provenance/temporal.py` merges intervals; it does not locate source moments.

## Frozen policies

- A `SSCD_ONLY`: exact historical no-prior timestamp, using existing embeddings only.
- B `ORB_COARSE_FINE`: within the SSCD-selected video, 15 s coarse grid, top two peaks, ±15 s at 1 s.
- C `SSCD_COARSE_ORB_FINE`: existing cached SSCD uniform coarse samples, top two peaks, ±15 s ORB refinement at 1 s. No new embedding calls.
- D `RECORDED_PRIOR_ORB`: compatible historical machine prior ±5 s; 500 ms ORB coarse grid, top two ±1 s refinements on absolute 250 ms grid, clipped to the original bound. Missing, invalid or source-incompatible prior abstains.
- `PRIOR_ONLY_CONTROL`: return the recorded compatible prior without claiming visual proof.

Tentative ORB score is good matches / query descriptors. No RANSAC term or learned weighting. Ties choose earlier timestamps. The current 16-match support diagnostic does not turn any candidate into a provenance decision. The unchanged verifier tests at most ten ranked candidates. Raw ranking never changes; first accepted geometry is a separately evaluated output. No threshold search.

## Truth and denominators

Only the 22 T4 nominal-point diagnostics are measured (17 development, five holdout). T2 approximate windows never enter point metrics; there are no T3 verified windows. Within-threshold rates count all eligible targets, including abstentions and wrong videos. Quantiles use available correct-video timestamps, with coverage reported. These nominated-point confirmations do not establish native decoded PTS accuracy, exact pixel equality or independent source-window truth.

The 80 region queries reuse only 28 distinct edited frames, so they are correlated. The holdout was historically exposed in earlier experiments; this is a frozen pilot, not fresh generalization evidence. Methods/windows were fixed before the final truth join. All 22 eligible T4 targets have `FULL_FRAME` composition; split/mixed and blurred examples are inspected but cannot support numerical point claims.

## Results: raw timestamps

Seconds; rates use the full eligible denominator.

| Method | N | Median | P75 | P90 | ≤0.5s | ≤1s | ≤2s | ≤5s | ≤15s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SSCD_ONLY | 22 | 348.224 | 933.669 | 1757.825 | 0.0% | 0.0% | 0.0% | 0.0% | 4.5% |
| ORB_COARSE_FINE | 22 | 610.865 | 1054.375 | 1264.411 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| SSCD_COARSE_ORB_FINE | 22 | 299.705 | 977.664 | 1828.700 | 0.0% | 4.5% | 4.5% | 4.5% | 4.5% |
| RECORDED_PRIOR_ORB | 22 | 0.500 | 1.465 | 3.834 | 54.5% | 63.6% | 77.3% | 100.0% | 100.0% |
| PRIOR_ONLY_CONTROL | 22 | 0.034 | 0.125 | 0.548 | 86.4% | 100.0% | 100.0% | 100.0% | 100.0% |

### Development and holdout

| Method | Development median / P90 | Dev ≤1s | Holdout median / P90 | Hold ≤1s |
|---|---:|---:|---:|---:|
| SSCD_ONLY | 335.858s / 1687.750s | 0/17 | 360.589s / 1235.936s | 0/5 |
| ORB_COARSE_FINE | 792.500s / 1500.950s | 0/17 | 248.411s / 567.589s | 0/5 |
| SSCD_COARSE_ORB_FINE | 251.500s / 1899.250s | 1/17 | 320.411s / 407.589s | 0/5 |
| RECORDED_PRIOR_ORB | 0.500s / 2.907s | 11/17 | 0.500s / 4.018s | 3/5 |
| PRIOR_ONLY_CONTROL | 0.067s / 0.452s | 17/17 | 0.000s / 0.374s | 5/5 |

**Interpretation:** D is the strongest visual variant by preregistered development selection, but the prior-only control is substantially better. It obtains 22/22 within one second while D obtains 14/22. This is evidence of nominated-candidate selection bias and local visual ambiguity, not independent proof of visual recovery. Do not promote or describe D as improving the machine prior.

## Downstream geometry

| Method | Accepted T4 timestamps | ≤1s / all 22 | Median on accepted | P90 on accepted |
|---|---:|---:|---:|---:|
| SSCD_ONLY | 5/22 | 0/22 | 335.858s | 1420.050s |
| ORB_COARSE_FINE | 4/22 | 0/22 | 949.305s | 1940.750s |
| SSCD_COARSE_ORB_FINE | 5/22 | 1/22 | 347.858s | 1441.850s |
| RECORDED_PRIOR_ORB | 7/22 | 5/22 | 0.500s | 1.941s |

D accepts seven of 22 timestamps; zero of five holdout points survive. It improves one raw timestamp and worsens one; it abstains on eight raw predictions already within one second and seven raw predictions outside one second. Of eleven tested candidates exactly at the confirmed nominal point, eight are rejected (72.7%); of 66 within 500 ms, 47 are rejected. These are nominal-point/proximity rejection diagnostics, not a pixel-ground-truth false-rejection estimate. Geometry also accepts some distant repeated-scene correspondences, so acceptance cannot establish temporal identity.

## Failure evidence

Ten actual-frame galleries live in `artifacts/bounded_temporal_localization_v1/cases/`; no extra truth-guided decoding occurred.
- Cris full frame: same speaker and studio retrieved roughly 1,875 s away by A; D is 0.5 s away and geometry accepts. This is a repeated-view example, not proof of a repeated exact sequence.
- Bobby top: same speaker and background at distant moments; D lands on the nominated point but the frozen geometry gate rejects. Reused branding is visible, but its contribution to each correspondence is not inferred from the image alone.
- Mark bottom: branding, microphone and garment dominate the crop. A is 123 s wrong; D moves five seconds away to another speaker. The machine prior is 1,136,625 ms; the confirmed nominal point is 1,137,000 ms. Geometry rejects D.
- Anton bottom: C is 623 ms away; first accepted C geometry moves to 352,250 ms (373 ms away). A correct local instance can survive; this does not generalize to all region crops.
- Boxer blurred development-independent holdout control: SSCD selects the wrong video; no T4 point truth exists, and the incompatible recorded prior abstains. It is not counted as a temporal point failure.
- Mixed Bobby and inserted Ravens controls remain contextual/abstention analyses, not binary source or timestamp truth.

There are 21/22 A, 22/22 B and 21/22 C errors over 15 seconds; none for D. Distinguishing wrong repeated instance, repetitive scene, logo confusion or crop-induced descriptor mismatch requires visual/correspondence/sequence evidence. Numerical timestamp errors alone do not identify those causes. No source-window truth supports a retrieval-versus-verifier percentage.

## Negative and mixed safety diagnostics

Unchanged geometry accepts one of 13 original-source INSERTED targets in B (`item_9ed39b10f21cb867c075e883`, Ravens bottom): 238/252 inliers at 24 s. The actual frame comparison shows reused Double Coverage artwork, not the underlying football footage. A, C and D have zero acceptances on these 13 controls. B also accepts one of three MIXED targets; that is partial correspondence, not a whole-region claim. Four of five UNKNOWN controls are accepted by A/B/C but remain UNKNOWN truth; they are not treated as negatives. See `verification_safety_diagnostic.json`.

## Cost and reuse

- Cached SSCD embeddings and original ORB descriptors reused; zero new model/embedding calls, CPU only.
- Initial cache build: 3,776 bounded source frames (216 prior coarse, 3,560 fine). Bounded extraction wall 442.682 s; summed raw decoder timers 1690.180 s overlap across four workers. No additional source videos copied.
- Initial worker 569.405 s; final cached replay 127.501 s. Replay performs no new decoding. Cache 847.6 MiB; final peak RSS 639.5 MiB.
- Per-query stage timers exclude upfront loading/coarse-plan work; geometry is cached across variants. They are cache-aware recorded costs, not independent cold benchmarks for each method. Entire worker wall is authoritative.

## Integrity correction

The first unscored run hashed protected human/evaluation files as part of an overly broad preservation audit. It did not parse labels or use them in prediction generation. That attempt is preserved byte-for-byte and remains unevaluated in `attempt_01_integrity_hash_scope/`. The corrected worker whitelists candidate-only inputs; its CLI blocks file access to human/evaluated-answer paths. Full preservation auditing occurs only in the evaluator after seals. The exact same config was replayed from source caches before truth access: all 80×5 variant predictions and previews are identical. See `replay_equivalence.json`. No tuning followed evaluation.

Prior experiment artifacts remain unchanged. Shared UI/API source files legitimately evolve; their exact earlier bytes were retained in `baseline/` to resolve historical SSCD code hashes. Do not claim historical code hashes still match the changed live UI.

## System Lab

Open `/#/system-lab/experiments?experiment=bounded-temporal-localization`. Read-only GET projection: target region, fixed source video, actual score samples (no interpolation across unmeasured gaps), top candidate frames, unchanged geometry and explicit evaluated-truth reveal. Aggregate metrics load after the evaluation seal; per-query holdout truth is absent from the default response. No execution or production-write control.

## Reproduction

```bash
PYTHONPATH=pipeline:. .venv/bin/python scripts/freeze_visual_retrieval_truth_v1.py --verify
# Original frozen run already exists: exclusive writes intentionally prevent overwriting it.
# For a separately versioned experiment directory, prepare before executing:
PYTHONPATH=pipeline:. .venv/bin/python scripts/run_bounded_temporal_localization_v1.py --prepare
PYTHONPATH=pipeline:. .venv/bin/python scripts/run_bounded_temporal_localization_v1.py
PYTHONPATH=pipeline:. .venv/bin/python scripts/analyze_bounded_temporal_localization_v1.py
```

The scripts intentionally refuse to replace existing seals; do not delete or overwrite this experiment to rerun it. Source frames/features and embeddings are private Data Pack assets, not Git media.

## Decision and single next experiment

**Do not promote.** SSCD is effective at video identity, not reliable moment identity. ORB is more useful inside a valid recorded time bound than as a global retriever, but neither ORB nor the current geometry gate proves the exact temporal instance.

Next: **preregister a bounded multi-frame temporal-sequence verification experiment**, with the prior-only control and independent source-window confirmation reserved for evaluation. Keep SSCD video identity and conservative geometry fixed; test whether neighboring edited frames support one coherent source-time offset rather than the same studio/logo recurring. Any new decoded query/source samples must be generated without truth. Establish independently confirmed windows and native decoded timestamps before claiming temporal generalization. Do not add another global embedding model or learned fusion weights.

Not measured: exact repeated-sequence identity, decoded-PTS accuracy, independent source-window recall, split-screen point accuracy, reliable blur timing, or production latency.
