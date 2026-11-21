# System Lab Experiment Runner v1

## What executes

`CACHED_ONLY` and `LOCAL_EXECUTION` admit only the two same-implementation deterministic JSON adapters. CACHED_ONLY means saved detector inputs, not a claim that the transformation itself was cached. Underlying ASR, OCR, visual retrieval and models do not run. `DRY_RUN` prepares a pinned plan; it never invokes a candidate. SSCD is preparation-only.

1. Validate ExperimentSpecV1 against registered nodes, implementations, dataset IDs, independent metrics and bounded resources.
2. Create an exclusive run directory under `artifacts/system_lab_experiments/run_<spec-hash>_<nonce>/`.
3. Copy/hash normalized inputs. Record original byte hashes and source paths, the spec, NodeContract, implementation source closure and architecture snapshots.
4. Invoke the allowlisted worker with CPU/memory/file/time limits. Landlock permits filesystem writes only in that run's `work/`; seccomp denies sockets, child processes, exec, mounts, ptrace and io_uring. Unsupported facilities fail closed.
5. Reject stale services whose loaded sandbox source snapshot differs from disk, then verify source code hashes before and after replay, compare normalized JSON and record actual measurements. Write ExperimentRunManifestV1 and an E1-compatible RunEvidenceManifestV1.
6. Seal files/directories read-only; API has no overwrite/update/delete action. Future manual tampering is detected by hashes. This is application immutability, not a privileged-user-proof WORM filesystem.

The namespace is server-owned. The UI cannot supply paths, commands, modules, executables or weights. Review/Gold/source/canonical paths are never writable by the worker. Inputs are pinned once; later review changes do not change an old result. Existing absolute frozen artifact locators are rebased by their `artifacts/` suffix for isolated checkout portability, then hash-verified.

## Contracts

ExperimentSpecV1 includes target node, baseline/candidate, one registered run/dataset, registered input selection, truth version, metrics, CPU resource limits, seed, execution mode, fixed output namespace and System Lab origin. Unknown/additional fields, arbitrary input paths, GPU activation and incompatible implementations are rejected.

Wall time covers catalog validation, input pinning and execution/comparison up to manifest finalization; final file sealing is outside that measured window.

ExperimentRunManifestV1 records hashes for spec, contract, source closure, interpreter, implementation registry entries, inputs, outputs and architecture; start/end, wall runtime, child CPU time and peak RSS, exit/errors, stage timings, independent metric results and UNKNOWN resource/quality fields. CPU time is child process time, not utilization; RSS is not VRAM. Preparation records actual preparation time, while candidate timing is null/NOT_RUN.

Temporal replay compares saved E2 `C_prior_orb_ransac` intervals against the unchanged fusion function with original child cuts. Evaluator replay runs the same v2 evaluator twice against a pinned active review snapshot and saved E2 predictions. The latter is self-reproducibility, not comparison with a historical evaluator result. UNKNOWN truth stays out of precision/recall denominators; no archived/reset review is reintroduced.

`output_agreement` means exact normalized output equality. It is not accuracy. Quality metrics remain independent, and absent truth produces null/UNKNOWN. V1 decision is KEEP_BASELINE on reproducible equality, NEEDS_MORE_DATA on differences or preparation, FAILED on execution failure. Other decision states are contract vocabulary for later evaluated alternatives, not an automatic promotion system.

## Interfaces

- `GET /api/system-lab/sandbox-v1/catalog`: boundaries, implementations, datasets, research and snapshots.
- `GET /execution/{asset_id}`: hash-verified E1 execution truth, UNKNOWN without a manifest.
- `POST /runs`: same-origin JSON, validated plan, one concurrent local worker.
- `GET /runs`, `GET /runs/{id}`: immutable manifest, verified hashes, saved outputs.

`backend/system_lab_sandbox_api.py:app` is a standalone worker-free development app. Main backend receives only a router registration. No background jobs start automatically. Deployment authentication remains the host application's responsibility; this is a closed trusted adapter runner, not a host for adversarial third-party code.

CLI: `PYTHONPATH=.:pipeline .venv/bin/python scripts/build_system_lab_sandbox_v1.py` exports metadata only; `--replay` explicitly creates the two safe replay runs. No production analysis command is invoked.
