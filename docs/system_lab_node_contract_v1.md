# System Lab NodeContract v1

A contract describes a stage boundary, not proof it ran. `pipeline/ideogen_pipeline/system_lab_sandbox/contracts.py` validates JSON contracts; `registry.py` derives implementation files, versions and hashes from repository-backed System Lab entries and explicitly audited substage boundaries.

## Readiness

| State | Meaning |
|---|---|
| SANDBOX_READY | Closed, installed, deterministic replay adapter exists; no media/model execution |
| NEEDS_ADAPTER | Useful saved input/output boundary exists, but replay isolation/reconstruction is not implemented |
| NOT_SAFE_YET | Protected source/edit semantics, external side effects, model/planner or render execution must be isolated first |

The 19 audited boundaries include the requested 15 major subsystems and four narrower experimental stages. Only **provenance interval fusion** and **provenance truth evaluation** are executable. The whole production Temporal Fusion node is not made interchangeable by exposing an E2 substage.

Required fields: `id`, name/category, input/output contracts, implementation identity/version, determinism, required/optional artifacts, CPU/GPU/VRAM/network requirements, cached-input support, side-effect policy, independent evaluation dimensions, visualization contract, readiness/reason and implementation file proofs. Unknown implementation/runtime requirements stay UNKNOWN or null.

Implementation maturity (`PRODUCTION`, `IMPLEMENTED`, `EXPERIMENTAL`, `RESEARCH_CANDIDATE`, `FAILED`, `SUPERSEDED`), availability (`AVAILABLE`, `NOT_INSTALLED`, `INCOMPATIBLE`, `UNKNOWN`) and benchmark status (`RECORDED`, `REPLAY_TESTED`, `NOT_TESTED`) are independent. Registration does not promote a method. Existing E2 methods are experimental, not production source-match replacements.

## SSCD contract only

Normalized RGB region → pinned SSCD encoder/checkpoint → fixed descriptor → FAISS top-K source windows → existing local/geometric verifier. Descriptor dimension, preprocessing and checkpoint license/version must be fixed before execution. No checkpoint, vector index or inference adapter is installed by v1. Retrieval proposes candidates; geometric consistency supports correspondence but does not establish whole-region coverage, semantic B-roll or native composition.

## Replacement boundary

V1 is deliberately a closed adapter allowlist, not arbitrary Python plugins. Multiple implementations may register compatible node contracts; only two same-implementation reproducibility checks currently execute. Each future alternative needs frozen input reconstruction, isolated execution, independent metrics and a new explicit allowlist admission. No production replacement field exists in ExperimentSpec.
