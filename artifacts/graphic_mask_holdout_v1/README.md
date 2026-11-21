# Graphic mask precision + descriptor footprint v1

**NO PROMOTION.** Independent mask precision/recall/IoU remain UNKNOWN.

- Four source groups,39 bounded frames; two new-show groups, two same-show episodes.
- No recurring identity passed the unchanged external proposal rules. Empty masks do
  not establish mask safety. Twelve semantic strata remain unlabeled.
- Separate exposed75-target regression: baseline26TP/current27/eroded28/expanded26;
  every arm0FP on13 inserted targets. Three mixed targets remain separate/abstained.
- Nominal descriptor footprints can still overlap excluded graphic support even when
  centers do not. These are patch proxies, not exact BRIEF dependencies.
-65 raw ORB frame/view records,8 real-frame galleries; isolated empty truth ledger
  and36 UNREVIEWED geometric proposals in sibling `graphic_mask_holdout_truth_v1/`.

See [the report](../../docs/graphic_mask_holdout_v1.md),
`architecture_decision.json` and `validation.json` for limitations and preservation.
`execution_seal.json` freezes predictions before truth; post-seal raw diagnostics and
positive temporal regression do not change those predictions. No frontend/production
change,review edits,downloads,inference,staging or commit.
