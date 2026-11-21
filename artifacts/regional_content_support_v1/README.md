# Regional content-support verifier v1

**Result: reject the combined policy as a replacement. Keep crop-aware strict; retain diagnostics.**

| Policy | TP/59 | FP/13 | FN | Abstentions/75 |
|---|---:|---:|---:|---:|
| A baseline crop strict |26|0|33|49|
| B residual consistent |26|0|33|49|
| C available-mask exclusion |15|0|44|60|
| D + distribution |8|0|51|67|
| E B + temporal |25|0|34|50|
| F combined |8|0|51|67|

Every accepted result is partial point correspondence, not whole-region source proof. No explicit INSERTED output/TN. Five missing-candidate UNKNOWN controls excluded; the80-label freeze is untouched. This is an exposed pilot, not production validation.

- [Full report](../../docs/regional_content_support_verifier_v1.md)
- [Preregistration](preregistered_policies.json), [541-file input audit](input_audit.json)
- [Sealed predictions](sealed_predictions.json), [all820 pairs](pair_diagnostics.json)
- [Evaluation](evaluation.json), [ablations](ablation.json), [failures](failure_analysis.json)
- [Residual findings](residual_findings.json): seven newly accepted pairs, zero new targets
- [Temporal findings](temporal_findings.json): confirmation lost one target, recovered none
- [Real panels](cases/index.json), [extra real cases / solution diagnosis](solution_diagnostics.json)
- [Read-only System Lab projection](system_lab_projection.json), no execution controls/UI changes
- [Architecture decision](architecture_decision.json), [next prepared experiment, NOT RUN](next_experiment_plan.json)
- [Continued solution research](solution_resolution_audit.json): crop-after-thumbnail causes upsampling, not restored detail
- [Runtime](runtime.json), [validation](validation.json), [exact files](files_changed.json)

Nine of11 C-stage losses lack masks; two are mask filtering. The two masked examples show both a moved channel logo (Mark) and genuine face/microphone content falsely suspected as an overlay (Anton). Compactness is not semantic logo identity. The two original high-inlier logo fits were already rejected by baseline; no additional final false-positive benefit was measured.

One partial execution failed on an empty EOF neighbor before scoring; its logs/code/frame hashes are preserved. The successful resumed pass took40.70s CPU, reusing129 pinned neighbor frames and decoding56 more. Failed-attempt runtime is UNKNOWN; do not interpret40.70s as cold/end-to-end runtime. No models downloaded/run, no review/production mutation, no staging/commit.

Continued read-only diagnostics found up to1.78x linear sampling headroom for native-crop-before-resize; this is not a measured classifier improvement. A bounded resolution ablation is prepared, not executed. Frames/debug panels belong in the Data Pack, not a blind Git add.

## Subsequent solution follow-up

The native-ROI proposal was separately preregistered and executed after v1 scoring. All variants were rejected: source-only28/59 with2 false-source claims. See [follow-up disposition](followup_disposition.json) and [full follow-up report](../../docs/regional_provenance_solution_followup_v1.md). The prepared plan above records the recommendation as of v1 scoring, not an unexecuted current next step. No third classifier was tuned.
