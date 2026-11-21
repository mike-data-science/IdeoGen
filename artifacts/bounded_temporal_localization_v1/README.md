# Bounded Temporal Localization v1

Completed isolated offline experiment; no production changes or promotion.

- 80 fixed SSCD video identities; 22 T4 nominal-point diagnostics (17 development, five holdout). T2 excluded.
- Best visual variant: recorded-prior ORB, median 0.500 s / P90 3.834 s, 14/22 within 1 s, 22/22 within 5 s.
- Prior-only control: median 0.0335 s / P90 0.5478 s, 22/22 within 1 s. Candidate-confirmation bias prevents claiming independent visual localization gain.
- Downstream unchanged geometry: seven accepted T4 timestamps, five within 1 s; zero holdout acceptance.
- SSCD video R@1 remains 59/62. No new embeddings, downloads or model execution.

Read [the report](../../docs/bounded_temporal_localization_v1.md). Protocol → sealed predictions → evaluator-only truth join. `attempt_01_integrity_hash_scope/` preserves the unevaluated initial integrity-scope attempt; corrected predictions are identical. `baseline/` preserves shared pre-task code. `cases/` uses existing real frames only.

Read-only UI: `/#/system-lab/experiments?experiment=bounded-temporal-localization`. No staging or commit.
