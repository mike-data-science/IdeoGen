# Retrieval ground truth bridge v1

Frozen evaluation-only bridge for the 80 existing queries. No retrieval/model execution.

- T0 / T1 / T2 / T3 / T4: **18 / 13 / 27 / 0 / 22**.
- Video / window / nominal timestamp / region eligibility: **62 / 0 / 22 / 22**.
- Original source-family split: 49 development, 31 sealed holdout. Historically exposed; not fresh holdout.
- Full canonical rows are **private**, in `data/experiments/visual_retrieval_truth_v1/truth_snapshot.json`. Back up that ignored directory in the Data Pack.
- Public per-query holdout artifacts and GET projection contain IDs/hashes and edited target metadata only.
- Human labels are evaluation evidence and must not be used as detector input.

Read [the protocol](../../docs/visual_retrieval_truth_v1.md) for level definitions, leakage semantics, limitations and commands. `truth_manifest.json` is sealed; do not edit or overwrite. The original retrieval foundation and review ledgers remain unchanged.
