# Fixed-candidate crop-aware verification v1

**Experimental / CONTINUE_EXPERIMENT. No production promotion.**

75 targets from23 moments / seven assets / five frozen source families. Pre-review source candidates only; five missing-candidate controls excluded. Human labels remain unchanged and were joined only after predictions were sealed.

| Policy | Source TP/59 | FP/13 inserts | Source misses | All abstentions/75 | Mixed point matches/3 |
|---|---:|---:|---:|---:|---:|
| Current strict, whole source |11|0|48|64|0|
| Same strict gate, five source views |26|0|33|49|0|
| Absolute inlier + geometry |28|0|31|46|1|
| Spatially distributed inliers |22|0|37|52|1|

No method emits INSERTED; TN/specificity unavailable. Accepted matches are SOURCE_CORRESPONDENCE, never automatic whole-region EXACT_SOURCE. The 13 negatives are correlated; zero observed FP does not prove production safety.

## Inspect

- [Full report](../../docs/regional_fixed_candidate_verifier_v1.md)
- [Preregistered policies](preregistered_policies.json), [input audit](input_audit.md)
- [Machine-only requests](machine_inputs.json), [post-hoc labeled set](evaluation_set.json)
- [Evaluation and breakdowns](evaluation.json), [confusions](confusion_matrices.json)
- [Exactly confirmed candidate-time control](confirmed_candidate_only_evaluation.json):5/22 ->13/22 under unchanged gate
- [Every raw attempted fit](worker_results.json), [execution seal](execution_seal.json)
- [Failures](failure_analysis.json), [precise rejection diagnostics](rejection_diagnostics.json)
- [Real case images](cases/index.json): exact, transformed, inserted abstention, false negative, Bobby high-inlier case. No false-positive case exists.
- [Prepared System Lab data](system_lab_projection.json): read-only, no UI execution or new route
- [Architecture answer](architecture_answer.json), [next proposal, NOT RUN](next_experiment_plan.json)
- [Runtime](runtime.json), [validation](validation.json), [exact files](files_changed.json)

CPU wall38.32s;79 bounded decodes;820 source-view pairs. Feature cache10.99MiB and lossless frames16.17MiB. No whole-video scanning, new models/downloads or network inference. Frames/feature caches/debug JPEGs are local experiment data: do not blindly add this directory to Git.

Bobby77.25s reproduces42/75 whole-source inliers, rejected by60% gate. A prerecord source right crop yields83/127 (65.35%) under that same gate. This demonstrates crop-aware verifier value. Remaining misses are not all diagnosed as retrieval failures.

Post-hoc inspection found returned RANSAC masks sometimes retain points outside4px after affine refinement. The looser gates use that mask for support; decisions were NOT revised after this finding. Additional confirmed-time Bobby111/128 and Mark150/155 examples are dominated by shared channel-logo matches: the spatial gate protects against this. Next: preregister content-support versus logo/overlay-support verification with residual-consistent masks, not an embedding replacement yet. See cases/diagnostic_index.json.

This is an exposed retrospective pilot, with no new independent holdout, no real source-native split truth, no boundary labels and no real human-UNKNOWN targets among the eligible75. Exact decoded PTS is unrecorded. The full untouched human benchmark remains80.

No staging/commit. Refresh the migration Data Pack before VM shutdown: these new outputs and the80-label freeze are not an off-VM backup.
