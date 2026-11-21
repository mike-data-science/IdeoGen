# Graphic boundary evaluation workbench v1

**WAITING FOR HUMAN REVIEW — 0/49 complete at implementation.**

No real evaluation, policy score or promotion decision is stored here yet.
`decision_protocol.json` is an evaluation gate preregistration, not a benchmark result.
`input_audit.json` protects prior artifacts/code and records the initial Git state.
`baselines/` preserves the four existing integration/CLI files before this task.

After reviews, run the explicit freeze+evaluate command in
`docs/graphic_boundary_evaluation_v1.md`; results are immutable. All36 holdout items
must be complete. Human answers remain private. Development controls are separate.
The49 targets lack pair-aligned source geometry and time-indexed boundary truth;
unsupported cells will remain UNKNOWN even after completion.

Synthetic validation lives in `/tmp`, never in the real evaluation output files.
No ORB/model execution, production inference, human-label mutation, staging or commit.
