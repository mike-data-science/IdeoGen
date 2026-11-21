# RunEvidenceManifestV1

## What actually ran versus what IDEOGEN merely knows

A saved transcript proves that transcript evidence exists. It does not prove ASR ran in the execution currently being inspected. A later canonical timeline may combine that transcript, older predictions and human corrections. This exporter describes those distinctions without executing the Analyzer or changing any input.

E1 adds a standard-library Python exporter, a JSON Schema and a pure opt-in System Lab status adapter. The current System Lab views, shell and production stages are unchanged. No models, media decoders, workers or application database helpers are imported.

## Contract and identities

`pipeline/ideogen_pipeline/run_evidence_manifest_v1.schema.json` describes the contract. `run_evidence_manifest.py` validates identities, states, lineage references and the manifest's content digest.

- `run_identity`: schema, stable snapshot identity, snapshot kind, project/collection, reference/job, media/source identities and known versions/time domains.
- `stage_records`: stage/role, recorded implementation/model information, disposition, time/runtime, inputs/outputs, neighbors, evidence and explicit uncertainty.
- `artifact_records`: original reference/path, byte SHA where known, availability/verification, declared consumers, unknown producer attempt and snapshot marker.
- `lineage_edges`: typed dependencies, including UNKNOWN when exact production/consumption is unproven.
- `execution_summary`: all dispositions, missing runtimes, telemetry completeness and warnings. Completeness describes run-bound dispositions; a proven cache hit can have complete disposition telemetry while having no execution runtime.

A snapshot is not presented as an original run UUID. Reference cases use `COMPOSITE_EVIDENCE_SNAPSHOT`. CREATE uses `RECORDED_TIMING_WITH_CHECKPOINT_SNAPSHOT` when a saved timing invocation exists. The stable invocation identity is derived from that timing file's byte hash; original run/attempt UUID remains null.

The filename and `manifest_id` are content-addressed. Serialization has no wall-clock export timestamp. Equal inputs produce equal bytes. `write_manifest` uses temporary-file + atomic create-only linking, verifies an existing identical output and refuses different existing bytes. Original artifacts are not copied or made physically immutable: `immutable_snapshot` means the shadow record pins their current content hash. Their original path may remain mutable. Large media uses its recorded SHA without decoding or rehashing; this is labeled `RECORDED_HASH_NOT_REHASHED`.

## Dispositions

| Status | Accepted evidence |
|---|---|
| EXECUTED | Explicit stage runtime plus cache-miss membership in a saved timing invocation; record is bound to its stable invocation and stage |
| CACHED | Saved cache-reuse flags, or an explicitly supplied saved artifact reused by the snapshot; original execution remains unknown |
| DERIVED | Saved `normalization_only=true` provenance; no underlying analyzer execution asserted |
| COMPOSITE | ReferenceDNA provenance explicitly declares component artifact references |
| NOT_RUN | Explicit run-bound non-execution record; never inferred from a missing file |
| UNKNOWN | Insufficient execution/reuse evidence, conflicting disposition, unbound runtime, or missing input |

These are stage dispositions, separate from artifact availability. A historical cached artifact can now be unavailable. A model name recorded in a checkpoint is not automatically attached to a timed invocation: CREATE exposes it as `saved_checkpoint_model` with `model_execution_binding=UNKNOWN`. Normal implementation knowledge such as “ASR usually uses WhisperX” is never substituted for recorded execution identity.

Artifact states RECORDED/DERIVED/COMPOSITE describe their saved provenance, not current execution. A checkpoint's `stage` name associates an output with a logical stage, but cannot establish the producing attempt; `producer_stage` remains null and its production edge UNKNOWN when that binding is absent.

## Important hash-domain finding

Canonical `provenance.frozen_result_sha256` is the existing calibration hash of **compact normalized JSON**. Frozen Dataset artifacts hash **stored file bytes**. The two values differ even for identical payloads.

The exporter computes the existing normalized-JSON identity locally, records both hash domains and checks payload identity. All four reference cases match their canonical input by content. It does not try to retrieve a JSON-content digest as a CAS byte object or declare a false mismatch. A genuinely different/unavailable content identity remains an unresolved `json-content-sha256:` reference. No stored hash is altered.

## Five representative results

The active paths and manifest hashes are in `artifacts/run_evidence_manifest_v1/case_index.json`; `validation.json` records the checks. Counts include saved projection/contract roles, not just potential physical detector stages. NOT_RUN is zero throughout.

| Case | Stages | Executed | Cached | Derived | Composite | Unknown | Runtime coverage | Artifacts | Edges |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Cris Carter Top Trends | 16 | 0 | 12 | 1 | 1 | 2 | 0/16 | 22 | 35 |
| Bobby Green / Arman | 15 | 0 | 11 | 1 | 1 | 2 | 0/15 | 21 | 33 |
| Ric Flair / Wilt Chamberlain | 14 | 0 | 11 | 1 | 1 | 1 | 0/14 | 19 | 30 |
| Lacy Gold | 13 | 0 | 8 | 1 | 1 | 3 | 0/13 | 18 | 28 |
| CREATE `20261013-091529-77877a` | 14 | 13 | 1 | 0 | 0 | 0 | 13/14 | 26 | 37 |

The 13 CREATE executions are **historical recorded executions**, not work started by E1. The additional cached role groups the existing executable EditTimeline artifacts into one contract view; it is not an extra executed pipeline stage or one stage per clip. Its runtime is unknown. Best Clip `candidates`/`score` and Retention `retention_edit_planner` remain separate records.

The four reference cases do not claim any stage executed in one coherent run. Existing Analyzer normalization and ReferenceDNA assembly are represented as derived/composite evidence. Their original saved processing metrics stay in metadata, not invented stage-runtime fields. Lacy's source alias `source` is baseline-scoped and marked unresolved, not globally verified identity.

### Manually inspected Cris Carter example

```text
Saved media identity [CACHED]
  -> ASR [CACHED: explicit cache_reused.asr flag]
  -> Source Match [CACHED: frozen match artifact]
  -> ReferenceDNA [COMPOSITE: declared component references]
  -> Canonical Timeline v1.1 [CACHED: existing human-constrained view]
```

This summarizes available evidence roles, not a fresh execution sequence. Only the typed manifest edges claim a documented dependency. All five artifacts are available. ASR records model `small` but no tool family is invented. Source-match verdict/confidence basis stay in metadata; neither source identity nor alignment proves regional pixel origin. The canonical timeline's compact-JSON input digest matches the frozen result payload despite differing file-byte SHA. Human constraint review IDs remain explicit and unchanged. Missing input-observation execution histories remain UNKNOWN.

## Generic API and CLI

The schema is not tied to these five assets:

- `export_reference(baseline, registry_root, canonical_path=...)` accepts an existing calibration baseline and optional saved canonical projection.
- `export_create(job_dir)` accepts saved stage checkpoints and optional timing metadata.
- `build_manifest(identity, stage_specs, saved_artifacts, edges)` supports additional saved-artifact adapters.
- `system_lab_states(manifest)` returns exact dispositions and recorded runtimes for future opt-in use. No existing System Lab node mapping or view is replaced.

Example:

```bash
.venv/bin/python scripts/export_run_evidence_manifest_v1.py \
  --reference-id reference_3eceb9db08d504 \
  --create-job /data/ideogen/jobs/20261013-091529-77877a \
  --output artifacts/run_evidence_manifest_v1/manifests
```

Repeat `--reference-id` / `--create-job` for more cases. Registry/canonical paths are configurable. The CLI rejects output within registry, Gold, data, canonical inputs or selected job roots. Missing artifacts are records with null/unknown fields and warnings; there is no download or regeneration fallback.

## What remains UNKNOWN

- Original producing attempt IDs and exact input/output binding for most historical artifacts.
- Model/tool/version used by a particular timed attempt when only an unbound checkpoint identifies a model.
- Reference-stage start/end times and execution runtimes. Saved normalization elapsed time is not a whole-run duration.
- Absolute start/end timestamps for the CREATE timing invocation; only its per-stage elapsed durations are saved.
- Source-global identity for unresolved Gold aliases; regional provenance is not inferred.
- Full producing DAG for canonical/fusion artifacts where only summary provenance survives.
- Completeness outside saved sampling/coverage. Existing coverage/configuration is passed through; no continuity or negative evidence is invented.

Old mutable SQLite `stage_runs` rows are deliberately not used to backfill these gaps. The exporter does not connect to the database.

## Why this matters

- **System Lab:** can distinguish saved knowledge from actual execution, rather than turning every artifact into a running/completed detector.
- **Experiments:** can pin exact inputs and distinguish a candidate computation from cached baseline evidence.
- **Reproducibility/model swapping:** versions and compatible artifacts can be compared without claiming unsupported historical model identity.
- **Future Editing DNA:** human-constrained projections and unreviewed predictions remain distinguishable; this manifest does not authorize learning or CREATE activation.
- **Debugging:** missing files, unresolved producer bindings and different hash domains become visible instead of causing misleading pipeline stories.

## Validation and safety

Focused tests cover missing/bound telemetry, cache versus execution, derived/composite states, explicit NOT_RUN, invalid runtimes, missing/corrupt artifacts, deterministic generation, create-only output, typed lineage, hash domains, representative cases and the opt-in Lab adapter. The existing System Lab projection tests run as regressions. JSON Schema validation uses the already installed system validator; no project dependency was added.

Protected Gold/registry/canonical metadata is hashed before/after. The CLI/exporter has no model, decoder, worker or pipeline execution imports. The focused run passed 28 tests (19 E1 + 9 existing System Lab projection tests), plus four real-reference subtests. No frontend change or build is needed. No source thresholds, canonical contracts, reviews, Analyzer outputs, Best Clip, Retention or renderer logic changed. Graphify's required post-code update is AST-only.

Earlier implementation drafts remain separately labeled under the task's draft directory; only `case_index.json` identifies the five active examples. This preserves create-only output history rather than silently rewriting manifest bytes.

## Recommended E2 boundary

E2 should take a manifest-pinned selection of source/reference artifacts, alignment windows and coverage metadata, then write an **experimental regional provenance artifact in its own namespace**. The entry point is after existing `source_match`/`reverse_alignment` evidence and before any canonical promotion. Preserve source/reference time and regional support; freeze calibration/holdout query manifests separately. Do not feed E2 results into production canonical timelines or change source matching. E1 does not implement E2.
