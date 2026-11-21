# Video Intelligence Source Identity Bridge v1

**Scope:** read-only links over existing records. This bridge does not rewrite IDs, copy media, run analysis, or change an API/UI. The generated [index](../data/video_intelligence/source_identity_index_v1.json) is a snapshot of the stores inspected on 2026-10-08, not a production database.

## Contract and match policy

[`SourceIdentity`](../pipeline/ideogen_pipeline/video_intelligence/identity.py) has schema `source_identity_v1`. Its bridge `source_id` is deterministic from the linked subsystem references; existing job, Dataset, creator and project IDs remain unchanged. Optional fields carry a full media SHA-256, normalized original URL, platform/media ID, creator IDs, duration, local media references, durable artifact references, linked subsystem IDs, match status/method/confidence, missing evidence and provenance. A bridge ID can change if previously separate groups acquire verified links; consumers must keep subsystem IDs for durable references.

The index keeps individual `SourceEvidence` records and pairwise `MatchResult` states:

| Evidence, in priority order | Result | Limit |
|---|---|---|
| Equal **full** media SHA-256 | verified | Exact bytes at the time each hash was recorded. |
| Explicit existing cross-reference, with no contradictory hash/duration | verified | Links records, without asserting an un-hashed download has identical bytes. |
| Exact platform + media ID | probable | Same platform item; downloaded bytes or version may differ. |
| Normalized URL and compatible duration | probable | URL is not a byte identity. |
| Matching meaningful title and duration | unresolved | Weak metadata never merges records. |
| Same URL/ID/reference with different full hashes, or incompatible duration | conflict | Never merge. A shared meaningful title with incompatible duration is also flagged. |

Only **verified** edges group records. Probable, unresolved and conflict edges remain visible separately. The builder refuses a transitive group if any member pair conflicts. Missing full hashes, unavailable local media, missing durable references and dangling explicit references stay explicit. YouTube watch, Shorts, live and short links normalize to a watch URL; generic URL query parameters are preserved except known tracking keys because some identify media. Ingest's `source_hash` is a **16-character size/first-MiB staleness fingerprint**, not a full SHA-256. Job `source_provenance.source_hash` has no proven full-media semantics here and is not promoted either. No bulk media hashing occurs.

## Current identity fields by store

| Store | Fields usable now | Boundary |
|---|---|---|
| Analyzer jobs (`jobs` SQLite) | `id`, `source_type`, `source`, `title`, `campaign_dir`, `source_provenance_json` (`canonical_url`, `external_video_id`, `creator_source_id`, `creator_video_id`) | Read through SQLite `mode=ro`; job IDs remain local to Jobs. |
| Ingest/source analysis checkpoints | `ingest.data.media_path`, `probe.duration_sec`, sampled `source_hash`; `source_analysis.json` and `diarize.json` under job directory | Source analysis contains evidence, not a full media hash. Checkpoint location is resolved by job ID under the caller's jobs root. |
| Analysis runs | `analysis_run_id`, `job_id`, `creator_video_id`, `source_identity` (platform ID or URL) | Existing `source_identity` is a string, not a full SHA; run history stays attached to the job. |
| Dataset Factory `SourceRecord` | `source_id`, `media.sha256`/logical URI/object URI, `source_url`, `duration_s`, `provenance.job_id`; local cache locator JSONL | Full media hash is trusted as recorded, without rehashing 455 MB of current source media. Local locator may be stale. |
| Creator catalog/research | `creator_sources.id`, `external_creator_id`, `handle`; `creator_videos.id`, `platform`, `external_video_id`, `creator_source_id`, `canonical_url`, `duration_sec`, `analysis_job_id`; research job provenance also stores `creator_video_id` | Catalog entries can exist without a download or analysis job. Creator relative performance is not identity evidence. |
| Project/Editor | project is reached through job ID and clip index; EditTimeline carries `source_job_id`, `candidate_id` and a source asset path | No independent stable project-source identifier is indexed in v1. `project_ids` remains empty rather than inventing one. |

No underlying store is mutated. The builder reads Dataset JSONL/cache locators and the existing SQLite database, then writes only a new index output. It does not call `DatasetRegistry`, which would create directories, or `jobs.queue._connect`, which performs migrations.

## Real snapshot

Command used:

```bash
PYTHONPATH=pipeline python3 -m ideogen_pipeline.video_intelligence.identity_index \
  --registry-root data/dataset_registry/ideogen_dataset \
  --jobs-db /data/ideogen/db.sqlite3 \
  --jobs-root /data/ideogen/jobs \
  --output data/video_intelligence/source_identity_index_v1.json
```

The snapshot contains **1 Dataset source, 7 Analyzer jobs, 22 creator videos**: 30 input records, 26 bridge identities, 4 verified links, 1 probable link, 0 observed conflicts. The four verified links join creator catalog videos `5`, `12`, `17`, `22` to their explicitly referenced research jobs. They have no full media SHA in either record, so byte identity remains unverified. The Dataset source `source_a13911e3f49547cc` and normal job `20261006-180604-c6d80b` share YouTube media ID `jr9ESVOtyMo` and a 2979.021 s duration: **probable**, not merged, because the current job lacks a trusted full hash. The Dataset source also names earlier job `20260928-164338-84acac` in provenance, but that job and its local media are absent from the current jobs store/filesystem; the index records `referenced_record_unavailable`. No real full-hash cross-subsystem link was available to verify, and no conflict appeared in the inspected records.

## Future Library read boundary

The unified Library can read this index and join by the preserved subsystem IDs to Analyzer state, Dataset learning state, creator metadata and Project/Editor handoff. A Library card should distinguish `verified`, `probable`, `unresolved` and `conflict`, plus whether media is currently accessible. It must not display probable platform matches as byte-verified source duplicates. Analyzer and Dataset routes remain intact; a read-only Library facade can be added later without duplicating these stores. Project and analysis-run link coverage can expand after explicit IDs are exposed, without a record migration.

## Analyzer's 180-second limit

[`backend/analyzer_views.py`](../backend/analyzer_views.py) defines `SHORT_FORM_MAX_SECONDS = 180.0` at line 15. `analyzer_summary` returns `None` when ingest duration exceeds that value at line 323; `analyzer_detail` depends on that summary. This hides long completed sources from Analyzer listing/detail, including research jobs. It is an **API presentation/projection limit**, not an analysis-stage limit: the 2979.021 s normal job has ingest, diarization, source analysis and score checkpoints. A future unified Library must use the bridge/job store directly or change this projection explicitly; it must not inherit the filter invisibly. No limit was changed in this task.

## Next narrow step

Add a read-only Library API projection over this index and existing stores, exposing match status and availability while leaving all current Analyzer/Dataset routes and UI behavior unchanged. Validate one long source and one creator research link before changing navigation.
