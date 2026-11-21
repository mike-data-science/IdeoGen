# Source Intelligence and Run Management v1

Sprint task 1/3. Video Intelligence is the source-facing projection; jobs, creator research,
Dataset Factory and immutable analysis snapshots retain their existing responsibilities.
No legacy UI or API is retired by this slice.

## Workspace

Canonical route: `#video-intelligence/source/{identity}/analyze`.
The existing viewer → evidence timeline → moment inspector remains intact. One inspector
is visible: Transcript, Story, Visual, Audio, **Intelligence**, or **Runs**. Source-level
actions and status remain compact; no new sidebar destination or repeated evidence stack.

Intelligence groups recorded Story, Visual, Audio, Editing signals, Text/layout and Source
layout fields where the persisted contract supports them. Items show a bounded factual value,
recorded confidence/method/artifact and an action to inspect the existing evidence panel.
Recorded scalar metrics are retained without inventing an overall score. Lists show counts
and a short existing text/type excerpt when available; no model summarizes or rewrites text.
Unsupported fields remain Unknown. Limitations and technical provenance are expandable.

When no persisted DNA exists, the panel explicitly says **Cached evidence · no persisted
DNA snapshot** and summarizes only readable cached evidence counts. These are not a newly
persisted DNA/version. No backfill happens on read.

## Projection and ownership

`GET /api/video-intelligence/library/{identity}/intelligence` returns:

```text
schema_version: source_intelligence_runs_v1
source_identity_id
status: existing source_analysis_status_v1 (unchanged identity/run vocabulary)
summary_origin: persisted_dna | cached_evidence
summary: groups of label/value/evidence_class/confidence/source/method/artifact/inspect
limitations
runs: ordered recorded run metadata, compact snapshot summary and provenance
retry_supported: actual safe execution eligibility
```

The projection reuses `video_intelligence/run_status.py` for read-only job/run/stage reads
and snapshot validation. Ordering is descending `(created_at, analysis_run_id)`; jobs use
`(created_at, job_id)`. Paths must remain under the job directory, and snapshot run ID/schema
must match the durable run. Probable identities are not traversed to borrow evidence.

No DNA body/raw artifact arrays or raw subprocess error is sent. Each run includes its ID,
job, timestamps, recorded analyzer/pipeline/schema versions, configuration fingerprint,
source duration if recorded in its snapshot, DNA availability, snapshot evidence metadata,
scalar component provenance and safe failure summary. No new run ID/version system.

Mutable `stage_runs` describe only the latest attempt for that job. Older runs receive
`stage_state_scope: unavailable`; the UI never assigns today's failed stage to an older
successful snapshot. Per-run evidence badges say **Recorded in snapshot**, not that the
current detail endpoint has switched versions. Inspect always opens current cached evidence.

## Evidence hierarchy

| Class | Meaning |
|---|---|
| Observed | Recorded ASR/signal/detector output; detector output is not ground truth. |
| Inferred | Existing interpreted structure/role/classification or recorded derived metric. |
| Human-labeled | Feature explicitly attributed to a human. Review/preference records remain separate. |
| Generated | Feature explicitly attributed to generated editing output. Not independent verification. |
| Unknown | Missing/unsupported evidence; not a negative finding. |

Feature status/source and recorded confidence drive the DNA summary. Cached fallback counts
describe record availability only; they do not strengthen individual evidence claims.

## Runs and previous success

Runs shows current execution, latest attempt, latest successful run and DNA owner using the
canonical status projection. History initially renders 10 rows with Show more; detail expands
inline. Technical IDs, configuration and component provenance stay under disclosure.

If A succeeded and B failed, B remains Latest, A remains Latest successful/DNA owner, and
the source says **Latest run failed — previous analysis available**. **Use previous analysis**
opens the retained intelligence snapshot; it neither rolls back records nor changes versions.
Unrecorded historical runs remain absent rather than receiving synthetic IDs/timestamps.

## Explicit retry

`POST /api/video-intelligence/library/{identity}/retry` adapts the existing
`_run_library_analysis` path and named `video_intelligence_analysis_v1` profile. Required
stages remain ingest, ASR, diarization, events and source_analysis. No scoring, candidates,
rendering or project generation is added.

- Failed/interrupted sources can retry with readable local media and stable provenance.
- Partial sources can retry when required profile output is missing; missing optional coverage
  after a compatible completed profile does not trigger an ineffective rerun.
- Active or complete sources reject retry with 409. No force **Re-analyze** action is exposed.
- Reuse a VI-owned job; otherwise create the normal analysis-only job linked to a stable
  source record, preserving a foreign legacy job. Every actual attempt creates a new AnalysisRun.
- Existing checkpoint validation/resume remains unchanged. This is not forced recomputation
  of successful stages. Earlier immutable DNA snapshots and run history are preserved.
- Server locking/active execution ownership blocks duplicate starts. The UI also blocks a
  double submit. Before the runner begins, an accepted execution is queued, not falsely running.
- Failure text uses a safe recorded classification/stage; technical output remains server-side.

## Fetching and states

Source Workspace owns source, canonical status, four evidence resources, reference shorts
and Intelligence/Runs data. Management data loads once when inspection is first visited,
then refreshes on active/terminal run revision or explicit reload. Inspector switches, playback,
seek, zoom and run expansion do not fetch. Status polls every two seconds only queued/running,
and stops at terminal state. One parent owns this loop.

Loading, readable cached evidence without DNA, absent historical runs, partial evidence,
unknown evidence, failed latest attempt with prior success and projection errors have distinct
states. No 180-second condition is introduced. Archived direct source routes remain supported.

## Real 49:39 validation (read-only)

`source_identity_186ad3ede7866fa0`, 2979.021s, resolves explicit job
`20261009-112552-7c0100`. Canonical state is complete. Transcript, Story, Visual and Audio
are available; DNA/current/latest/successful/DNA-owner run remain historically absent.
Fallback summary: 706 transcript segments, 706 semantic units, 49 story segments,
48 hooks, 32 payoff relationships, 5 visual groups and 6 audio groups. Three reference shorts
remain visible. The probable older job is not included. No rerun or backfill.

Production browser counts: one request each for source, status, reference shorts, Transcript,
Story, Visual, Audio and Intelligence. Seeking, zooming, inspector switching, run expansion
and source Back/Forward add no management/evidence request. Reload loads fresh state normally.
The page stays below 2200px scroll height in the tested desktop fixture, with no horizontal
overflow at 760/1440/1920px. Development Strict Mode deliberately replays mount effects;
the exact single-request regression uses production preview rather than suppressing React checks.

## Validation and remaining parity

Focused backend fixtures cover persisted/cached summaries, long-form, previous success,
safe failed-stage summaries, deterministic ordering, queued/running, partial eligibility,
double submission, a new retry run and byte-preserved older snapshots. No clip/score/render
outputs are produced. Production browser fixtures cover explicit retry, terminal polling,
details, cached tabs, Back/Forward, reload and the real source without real writes.

43 focused backend checks passed (3 already-known malformed-checkpoint tests excluded),
plus 2 production browser tests. A final narrowed run checks the added queued-before-start
case and summary excerpt. Frontend production build passes with the existing bundle-size warning.
HIG review retained neutral tokens, bounded content, keyboard tab selection, visible focus,
non-color status labels and 44px inspector actions at narrow widths.

Browser test: `app/tests/sourceIntelligenceRuns.browser.mjs`, using an existing Playwright
installation through `PLAYWRIGHT_MODULE`. Build/preview on port 4174; API defaults to 8000
(override with `READ_ONLY_API_URL`). Validation used a temporary GET-only API on 8002.
The real-source case blocks all writes; retry responses are browser fixtures. No production
API restart or deployment was performed.

Source-level DNA coverage remains partial: this compact summary does not migrate every legacy
curve, cross-modal field or diagnostic. Research-worker retry/queue controls, historical version
switching and external worker liveness remain separate parity decisions. No successful-stage
force rerun, historical stage reconstruction or DNA backfill. Legacy Analyzer/Dataset remain.

**Exact next task 2/3: Video Intelligence Learning Workspace v1.**
