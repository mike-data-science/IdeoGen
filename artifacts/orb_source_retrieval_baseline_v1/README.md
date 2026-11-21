# ORB source retrieval baseline v1

First real, CPU-only retrieval baseline. Protocol frozen before execution/scoring. Production matching, human reviews and prior scientific outputs are unchanged.

- Full registered pool: ten videos, including four distractor-only sources.
- Both modes share a 15s global scan and two machine-ranked refinement seeds (+/-15s at 1s).
- RECORDED_PRIOR adds the original pre-review ASR prior (+/-1s at 250ms) only for its recorded source. It does not substitute a human-confirmed timestamp.
- Score = good tentative ratio/Hamming matches / query descriptors. No RANSAC feature enters ranking.
- Support gate: original experimental 16-match threshold, not calibrated confidence. Raw ranking metrics remain distinct.
- Existing RANSAC/spatial gate runs separately on top 10 ranked frames.
- Only after BOTH prediction files are sealed does the evaluator join frozen truth.
- T2 never enters timestamp metrics. T4 is a nominal-point diagnostic, not source-window recall.
- Recall@10 has a trivial ceiling in a ten-video pool; prioritize top-1, MRR, support/abstention and timestamp error.

Real candidate previews and score logs are generated evidence; do not stage bulk index/cache/media. `sealed_evaluation.json` will mark evaluation availability. No learned models are used.

## Measured outcome

| Mode | Video R@1 | R@3 | R@5 | R@10 | MRR | No candidate |
|---|---:|---:|---:|---:|---:|---:|
| NO PRIOR | 38.7% | 74.2% | 80.6% | 100% | 0.587 | 0% |
| RECORDED PRIOR | 43.5% | 82.3% | 87.1% | 100% | 0.632 | 0% |

62 eligible video positives; 22 T4 nominal-point diagnostics. Median conditional point error: 422.045s vs 0.875s, with P90 1,197.274s vs 1,087.050s. These are not source-window recall or end-to-end timestamp accuracy.

RANSAC rejected 380/381 and 363/364 wrong-video hits, but one unique reused-artwork Mark fit survived both modes. Original-source accepted geometry on 13 INSERTED targets: 0. Correct-video support is not whole-region provenance.

Cold valid run: 1,706.33s CPU, including both modes and 194 real previews. Source feature indexes: 88.53 MiB. No learned inference/download or production promotion.

Read `benchmark_summary.json`, `architecture_decision.json`, and [the full report](../../docs/orb_source_retrieval_baseline_v1.md). A future SSCD comparison must use the same per-query candidate schedules, not expose the union of all queries' refinements as a larger candidate pool. Respect the graphic-boundary truth gate first.
