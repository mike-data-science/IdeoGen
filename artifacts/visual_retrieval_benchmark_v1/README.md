# Visual source retrieval benchmark foundation v1

**Benchmark foundation ready — No retrieval benchmark executed.**

80 old pilot queries,28 pinned cached frames,10 source assets. Zero joined retrieval
truth and zero metric-eligible queries. All quality/runtime result fields are UNKNOWN/null.
No model, decoder, FAISS build or production source matching runs in this task.

`retrieval_protocol_v1.json` pins query/source/split/mask/sampling/method/metric rules.
Seven method descriptors do not imply executable adapters. Exact NumPy search is tested
only on synthetic vectors. Human answers and incomplete graphic reviews are not read.

The four external sources are pool-only, not scored independent holdout. The80 old
pilot targets are exposed development, including old unverified controls and missing
candidate cases. Candidate sources and distractors are not manufactured ground truth.

Current protocol revision2 preserves/supersedes the first task-internal draft under
`protocol_history/`; the correction prevents RANSAC scores from masquerading as retrieval.
No outcome or truth-driven tuning occurred. Each protocol's bytes/hash remain inspectable.

Validate with:
`PYTHONPATH=pipeline .venv/bin/python scripts/prepare_visual_retrieval_benchmark_v1.py --validate`

UI: `/#/system-lab/experiments?experiment=visual-retrieval`.
Docs: `docs/visual_retrieval_benchmark_v1.md`, `docs/visual_retrieval_architecture_v1.md`.
