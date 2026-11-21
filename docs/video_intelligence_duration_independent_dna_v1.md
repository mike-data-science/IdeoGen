# Duration-independent Video DNA persistence v1

## Root cause and previous behavior

`backend/server.py::_run_pipeline_thread` created an AnalysisRun, executed the normal stages,
then used `backend/analyzer_views.py::analyzer_detail` to obtain its DNA snapshot.
That presentation helper called `analyzer_summary`, whose `SHORT_FORM_MAX_SECONDS = 180`
gate returned no result for longer sources. Successful long-form jobs therefore finished with
an `unavailable` run and no DNA artifact, even when their cached evidence existed.

There was a second gap: `backend/video_intelligence_api.py::_run_library_analysis` executed
the dedicated analysis profile without recording an AnalysisRun/DNA snapshot at all.

The cached detail helper also referenced `semantic_compression` without reading it locally;
the read lived in the summary helper. Moving that read to its consumer prevents snapshot
construction from failing for short and long sources alike.

## Persistence rule and separation

Both completion paths now use `source_video_dna(job, analysis_run)`, a shared cached builder
that does not call the duration-filtered presentation helper. It normalizes current artifacts
against the explicit current run, never a previous run's persisted DNA.

- **Presentation:** legacy Analyzer summary/detail still exclude sources above 180 seconds.
- **Persistence:** successful eligible jobs can persist at any source duration. The existing
  research eligibility requires a done job, ingest duration and source-analysis artifact;
  clipping-mode eligibility still requires its existing score completion artifact.
- **Execution:** stage selection, scoring, selection and rendering are unchanged. Video
  Intelligence retains its required-output compatibility check before persisting.
- **Compute safeguards:** sparse sampling, semantic windows and stage batching remain intact.

The Video Intelligence runner now creates the existing AnalysisRun before execution and
completes or fails it through the existing run store. This is capture for future executions,
not a historical backfill, new job mode, status UI or automatic rerun.

## Contract, versioning and idempotency

No DNA schema or database migration is introduced. Both short and long snapshots retain
Video DNA schema **2**, Analyzer **2.3.0**, and the existing pipeline/config version fields.
Canonical sections remain `source`, `provenance`, `speech_story`, `text_system`, `layout`,
`visual`, `source_editing`, `audio`, `performance`, `uncertainty`, and `human_corrections`.

Existing provenance retains job/run identity, source identity, component evidence,
pipeline/analyzer versions and config fingerprint. Envelope creation time and run start/end
times remain recorded. No new artifact hashing/provenance system is added.

Each run owns `jobs/<campaign?>/<job_id>/analysis_runs/<analysis_run_id>.video_dna.json`
under the configured IDEOGEN home, with its relative path stored in `analysis_runs`.
Repeating persistence of the same completed run and identical envelope content returns the
existing record without changing artifact bytes or timestamps. Different DNA cannot replace
an existing snapshot; wrong-job and non-running new writes are rejected.
Later failed/unavailable runs leave older successful rows and artifacts intact. Latest-attempt
and latest-usable-version selection remain separate concerns for the next projection task.

## Partial and failure semantics

Duration is never used as evidence-completeness classification. Existing unavailable
features/capabilities and recorded uncertainty remain unavailable or limited; missing optional
visual/audio evidence does not become a positive detection or fake complete coverage.
The existing run vocabulary is `running`, `completed`, `failed`, `unavailable`; there is no new
durable `partial` enum. Completed execution can contain partial evidence in the DNA contract.
Missing required Video Intelligence outputs and stage exceptions produce failed runs without
DNA. An ineligible completed legacy job produces an unavailable run without DNA.

## Validation

Synthetic **42-second** and **2979.021-second** cached sources both build and persist the same
contract/version, with correct current run provenance. The Library resolves each through its
existing job/SourceIdentity relationship and exposes `latest_analysis_run.artifact_path`.
The long fixture remains hidden from legacy Analyzer. Tests cover the actual legacy runner,
Video Intelligence completion, repeat persistence, conflicting writes, optional missing evidence,
required-stage failure and preservation of older successful snapshots. No media is processed.

Focused result: **42 passed**. Three additional pre-existing malformed-checkpoint tests in
`test_video_intelligence_analyze_handoff_v1.py` fail because read projections return errors
instead of the expected fallback payloads; all three also fail with the original HEAD Analyzer
helper loaded. They are not persistence regressions and were not changed in this task.

### Real 49:39 source (read-only)

`source_identity_186ad3ede7866fa0`, duration **2979.021 seconds**, has three reference shorts.
Its explicitly linked research job `20261009-112552-7c0100` has cached source analysis and
completed evidence but **no AnalysisRun or DNA snapshot**: the former VI runner gap.

The separate probable platform-ID counterpart `20261006-180604-c6d80b` has cached source
analysis and run `ar-fff1b062191945fda7ccdcefe31d106c`, schema 2 / Analyzer 2.3.0,
status `unavailable`, no artifact path, and recorded error
`Job is outside the current Analyzer detail scope.` This directly corroborates the old
duration-dependent persistence failure. These two jobs are not silently merged.

Neither job was rerun or backfilled. Read-only database snapshots and SHA-256 checks of their
existing JSON artifacts verify inspection did not rewrite them. Creator/job/queue rows and
Dataset/Library files were also checked for unchanged content.

## Backward compatibility and remaining limits

Old short-source snapshots and Analyzer/Video Intelligence consumers retain their contracts.
No frontend code changes or build are required. Existing long-form sampling is sparse:
source analysis caps representative samples at 64 and semantic frames at 24; story processing
uses bounded overlapping windows (650 words / 28 units). These are coverage/compute controls,
not persistence eligibility. The dialogue-oriented analysis profile's required transcript
behavior remains unchanged. Existing missing historical DNA is not repaired automatically.

Next master task: **Source Run and Status Projection v1**.
