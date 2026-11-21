# ArchitectureSnapshot v1

A snapshot is a small immutable description of audited node contracts, implementation assignments, source/version hashes, typed relationships and capability statuses. It references implementation files; it does not duplicate media or the repository. `snapshot_id` is a content hash, not wall-clock time or the current Git HEAD of a dirty tree.

System Lab's existing registry arrows are labeled **architectural_dependency**, not silently relabeled as execution. Added retrieve→verify, verify→interval and interval→evaluation boundaries carry `data_flow`, `evidence_flow` and `artifact_dependency` respectively. Evaluation consumes predictions, never treats them as human truth.

Experiment manifests pin the current snapshot and the candidate snapshot. An old run's snapshot file remains readable even when the catalog changes. The API does not pretend that historical reference runs had this newly captured architecture identity; only an experiment created now receives this pin.

The first read-only diff changes only `source_retrieval` from frozen pHash/ORB to the SSCD+FAISS contract. ORB/RANSAC verification remains unchanged. Proposed checkpoint/index dependencies are highlighted; they are not executed nodes. The snapshot supports added/removed/changed nodes and typed edges, with unchanged nodes explicitly listed.

Separate views:

- **System**: capabilities, contracts, installed implementations and research proposals; not telemetry.
- **Run**: E1-proven executed stages only. Cached reference snapshots can legitimately have zero proven executed nodes; a clear link opens saved evidence in Moment.
- **Moment**: saved evidence at the existing shared cursor, independent of stage execution.
- **Experiment**: baseline/candidate plan and immutable sandbox outputs; DRY_RUN is explicitly NOT TESTED.

Sports and long-form are separate RESEARCH BLUEPRINT / NOT IMPLEMENTED branches. They propose future contracts and required ground truth; their boxes are never included in a real run's execution graph.
