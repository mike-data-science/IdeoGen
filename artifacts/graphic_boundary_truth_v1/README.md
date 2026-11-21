# Graphic boundary human ground truth v1

49 prepared items:36 frozen holdout windows +13 separately marked development
controls. **0 real human reviews collected by this task.** No model,ORB or production
inference changes. No automatic evaluation on save.

Open System Lab → Experiments → Graphic boundary ground truth,or
`/#/system-lab/experiments?review=graphic-boundary`.

- `review_manifest.json`: frozen queue and recorded machine evidence; generated
  metadata,not human answers. Includes cached point arrays and is not a small Git fixture.
- `prediction_seal.json`: predictions/assets pinned before human decisions.
- `blind_protocol.json`: isolated three-step review and disclosure rules.
- `evaluation_schema.json`: honest metric eligibility,including UNKNOWN boundaries.
- `screenshots/`: browser fixture actions only,not real human labels.
- `input_audit.json`,`validation.json`,`files_changed.json`: preservation and checks.

Actual answers and freezes belong in the ignored private directory
`data/human_reviews/graphic_boundary_truth_v1/`. Include it in the migration Data Pack
after labeling. Do not copy human answers into Git artifacts by default.

See [review protocol and commands](../../docs/graphic_boundary_truth_v1.md).
