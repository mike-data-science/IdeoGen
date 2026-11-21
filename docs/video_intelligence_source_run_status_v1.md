# Source Run and Status Projection v1

## Contract and API

`GET /api/video-intelligence/library/{identity_id}/analysis-status` now returns
`source_analysis_status_v1`. Library API items embed the same projection as
`source_analysis_status`; their legacy `analysis_status`, latest run and evidence flags
are populated from it. The pipeline Library builder remains a low-level storage projection;
API consumers receive the canonical resolved status.

Fields: `source_identity_id`, `analysis_state`, `current_run`, `latest_run`,
`latest_successful_run`, `dna_run`, `dna_run_id`, `dna_schema_version`, `dna_created_at`,
`evidence_availability`, `has_usable_previous_analysis`, `can_analyze`, `can_retry`.
Existing `status`, `job_id`, `current_stage`, `progress`, `evidence`, `evidence_states`,
and friendly `error_summary` remain for compatibility. No DNA body or raw error logs are returned.

## States and selection

- `never_analyzed`: no linked job/run and no readable evidence.
- `queued` / `running`: current active execution, or legacy recorded pending/running state.
- `interrupted`: a VI-owned pending/running job has no active worker in this process,
  or a running run has a terminal job. No durable record is rewritten during projection.
- `failed`: latest recorded run failed, or a job without run history failed. Readable previous
  evidence does not override this attempt state.
- `complete`: all four evidence detail projections actually return populated evidence.
- `partial`: some evidence or a readable DNA snapshot/successful execution exists, while
  current detail coverage is incomplete.
- `unknown`: linked records/output cannot establish a safer state.

Runs sort descending by `(created_at, analysis_run_id)`, not filesystem order.
`latest_run` is the first durable run. `latest_successful_run` is the first `completed` run
record; this records execution success, not a guarantee that its artifact remains readable.
`current_run` selects the newest running run for the active job; an interrupted run is not
reported as currently executing. Jobs tie-break by `(created_at, job_id)`.
Missing historical runs remain null: no synthetic run ID or backdated history is created.

## DNA ownership and previous success

Completed runs are scanned in deterministic order for a readable immutable DNA envelope.
The path must remain inside the job directory; envelope run ID and schema version must match
the durable run and the DNA body must be a dictionary. `dna_run` is the first valid owner.
Corruption is unknown, absence is missing; an older valid snapshot remains selectable.

If A succeeded and B failed, latest is B, successful/DNA owner can be A, state is failed,
and `has_usable_previous_analysis` is true. It is also true when detail endpoints resolve
available evidence from a demonstrably older linked job. Unversioned same-job evidence is
not assigned to an earlier run without proof. History and snapshots are never changed.

## Evidence and compatibility semantics

Transcript, Story, Visual and Audio availability is determined by invoking the existing
cached detail readers, without network/model/media processing. Populated detail data means
`available`; an empty successful result means `missing`; unreadable/ambiguous data means
`unknown`. Missing evidence becomes `failed` only for an applicable recorded failed stage.
No checkpoint filename, hint, job-done flag or source duration proves availability.

DNA availability comes from the validated persisted envelope, independently of panel evidence.
Legacy `status` aliases remain: complete/partial → completed, interrupted → failed,
never_analyzed → not_analyzed. New UI labels use `analysis_state` to distinguish partial results.
Legacy `evidence_states` retains analyzing/failed/not_yet display aliases for absent evidence;
`evidence_availability` is the factual contract and does not imply every absent optional module failed.
`can_retry` requires local media and failed/interrupted state. `can_analyze` requires local
media and a terminal state other than complete; the existing analyze API can reuse compatible
cached evidence rather than forcing execution. No new retry UI is added.

## UI, requests and long-form

Library cards, compatibility drawer and Source Workspace use the same label helper.
Failed-latest plus previous-success reads “Latest run failed — previous analysis available”.
Analyze receives the existing parent-owned status and evidence state. Source Workspace's
identity/explicit-refresh effect still owns one status load; polling every two seconds occurs
only for queued/running and stops at any terminal state. Playback, seeks and tabs add no
effects or status/evidence requests. No layout or route change is made.

There is no 180-second condition in the projection. Synthetic 42-second and 2979.021-second
DNA snapshots use the same selection rules. No historical DNA is backfilled.

## Real source, read-only

`source_identity_186ad3ede7866fa0` (2979.021 seconds) resolves its explicit job
`20261009-112552-7c0100`. Current/latest/successful/DNA run are all null historically.
Transcript, Story, Visual and Audio are available; DNA is missing; canonical state is
`complete`, displayed as “Analysis complete”. The separate probable older job is not included.
Library and dedicated status output were checked for equality. No rerun or persistence occurred.

## Validation and limits

Focused fixtures cover never/queued/running/complete/partial/failed/interrupted, older usable
DNA, corrupted latest DNA, historical missing DNA, deterministic tie-breaking, duration
independence and stage-specific failure semantics. API tests check Library/status agreement
and no clip/project side effects. Frontend unit tests check canonical shared labels; build runs.
Three previously documented malformed-checkpoint tests remain unrelated and excluded.

No browser tooling package was available for an interaction run; request ownership was checked
in the unchanged effect and existing API regressions. Legacy worker liveness beyond persisted
job state is not inferred. Optional sparse evidence is not a coverage guarantee. Storage reads
remain proportional to the small current collection; no process-lifetime cache can hide completed runs.

Remaining Analyzer parity: user-facing run history/version selection, research retry/activity
controls and richer supported DNA summaries; legacy retirement still requires the master parity gates.
Next master task: **Source Summary and Evidence Hierarchy v1**.
