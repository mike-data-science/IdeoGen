# Reusable graphic identity + masked geometric refit v1

**DO NOT REPLACE BASELINE.** Same75 targets/820 fixed pairs. All five policies:
26TP/0FP/33FN,44.1% source recall,49 abstentions. Primary confirmed-only is a no-op:
0 confirmed identities;7 likely recurring patches, including a real set plant.

Likely masks remove117/128 Bobby and154/155 Mark correspondences; too few points
remain for accepted refits. Anton face/mic control remains intact. No target gains,
losses, prevented final false positives or model performance improvement are claimed.

- `input_audit.json`:1,018 protected file hashes and initial Git state.
- `preregistered_policies.json`:unchanged thresholds/discovery rules, sealed before scoring.
- `sealed_graphic_identities.json`:independent catalog; machine confidence, not semantic truth.
- `discovery_frame_manifest.json`:48 source-only samples, no retrieval.
- `sealed_pair_diagnostics.json`, `sealed_predictions.json`, `execution_seal.json`:label-free predictions.
- `worker.log`, `execution_resume.json`, `worker_resume.log`:preserved import-guard failure and pinned resume.
- `evaluation.json`, `ablation.json`, `failure_analysis.json`:post-seal truth join.
- `posthoc_identity_inspection.json`:separate visual notes; never changes sealed identity states.
- `cases/graphic_galleries/`:7 actual recurrence galleries.
- `cases/case_*.jpg`:9 actual diagnostic panels, including Bobby,Mark,Anton and mixed.
- `system_lab_projection.json`:read-only inspection data, no execution controls.
- `architecture_decision.json`:no promotion, no embedding gate passed.

Resumed worker3.10s; first attempt/discovery runtime UNKNOWN.48 PNGs10.30MiB.
Full rationale and run commands: `docs/reusable_graphic_identity_verifier_v1.md`.
Human labels, prior experiments and production code remain unchanged. This is an
exposed retrospective pilot; it does not establish production safety or a fresh holdout.
