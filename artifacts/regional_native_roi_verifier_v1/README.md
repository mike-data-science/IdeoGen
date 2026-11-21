# Native ROI follow-up — REJECT

This separately preregistered sampling experiment continued solution research after content-support v1. Same75 targets/820 pairs and strict gate.

| Input | TP/59 | FP/13 | Abstentions/75 |
|---|---:|---:|---:|
| Thumbnail baseline |26|0|49|
| Native query ROI |24|2|49|
| Native source ROI |28|2|45|
| Native query + source |26|2|47|

All native variants fail the no-added-false-source gate. Real panels show shared logo matches between podcast and football footage; one nominal source gain also matches the logo. Another matches actual shirt lettering, showing why compactness alone is not an overlay detector.

[Full solution report](../../docs/regional_provenance_solution_followup_v1.md) · [Policies](preregistered_policies.json) · [Metrics](evaluation.json) · [Real cases](inspection_cases.json) · [Decision](architecture_decision.json).

75.57s CPU,140 bounded ROI frames; no new models, thresholds or production behavior. No third classifier was tuned after these results. The80 human labels and earlier sealed experiments remain unchanged. Label files are integrity-hashed by the worker but never parsed for generation; see worker_input_semantics.json.
