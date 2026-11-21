# Uncommitted dependency chain and preservation order

This is a Git checkpoint order, not an execution graph. Import evidence is in `artifacts/migration_readiness_v1/import_edges.json`; exact path lists are in `commit_plan.json`.

```text
Private-file boundary / ignore rules
  → shared pipeline + reverse edit + Analyzer views + edit contracts
  → regional provenance contracts + frozen teaching/benchmark metadata
  → System Lab trace/review UI + isolated sandbox runner
  → central backend + remaining application integration
  → research, startup tooling and migration documentation
```

The core is an actual dependency cluster: `edit_timeline.py` and `generation_config.py` import style-learning contracts; reverse-edit code uses dataset/ASR helpers; Analyzer engine lazily imports backend views; views consume those same evidence contracts. Splitting these into isolated historical feature commits without reconstructing intermediate source would be unsafe. Their existing working-file versions are checkpointed together.

The central `backend/server.py` imports both ground-truth and sandbox routers. The final SystemLab component imports the trace, review workspace and sandbox components. Therefore the central integration files follow providers, even if historical feature descriptions suggested the opposite order.

System Lab metadata additionally needs a bounded set of frozen scientific summaries, root research files and generated run projections. Those are explicitly included; live review ledgers, machine cache locators, model weights and media are not newly added. Fifteen major node boundaries remain audited; checkpointing code is not model promotion.

Focused intermediate checks validate their own groups. The application is a coherent deployment only after all integration checkpoints; deterministic metadata also pins the final backend source bytes. Full current-state validation and clean-clone data requirements are reported separately.

Remaining agent skill installs and scratch files are not runtime dependencies: preserve through the small pre-checkpoint source archive/private optional backup. No uncertain code is deleted.
