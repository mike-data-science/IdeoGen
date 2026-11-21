# Video Intelligence Library API v1

**Status:** read-only Library projection with a separate, opt-in source intake. Existing Analyzer and Dataset routes, records, jobs, analysis, UI, and media remain unchanged.

## Contract and sources

[`LibraryItem`](../pipeline/ideogen_pipeline/video_intelligence/library.py) uses `schema_version: "library_item_v1"`. It carries identity and pairwise match evidence; title, creator, platform, URL, duration and thumbnail; local/durable media state; Analyzer job and latest-run state; source-analysis, transcript, story, visual and audio evidence presence; Dataset source IDs and raw record counts; creator catalog state; and existing `source_job_id`/EditTimeline references. It also exposes `long_form` and `legacy_analyzer_hidden` separately. `project_ids` remains empty unless a real stable link exists. No quality or performance score is computed.

The projection reads the [Source Identity index](source_identity_bridge_v1.md), current `jobs`/`analysis_runs`/creator catalog SQLite tables in **read-only mode**, job checkpoints and canonical clip EditTimelines, and existing Dataset JSONL collections. It does not call write-capable job or Dataset registries. Media availability checks only whether a referenced local file currently exists. `durable_available` requires an explicit object URI; a logical `artifact:sha256:` reference alone does not prove remote availability or remote readability. A Dataset analysis artifact reference counts as evidence known, even when its local bytes are unavailable; `analysis_status: "artifact_reference"` distinguishes that case from a completed Analyzer run.

Identity states are intentionally conservative. Verified SourceIdentity members share one Library item. A **probable** platform/URL link remains two items, each with `identity_state: "probable"` and `match_evidence` naming the other subsystem reference and method. A conflict also remains separate and is exposed on both items. Weak metadata never merges records. The response includes stored absolute local paths for operator handoff but never serves those files through these endpoints.

## Endpoints

| Endpoint | Result |
|---|---|
| `GET /api/video-intelligence/library` | `{schema_version, count, items}` |
| `GET /api/video-intelligence/library/{identity_id}` | One `LibraryItem`, or 404. |

Basic filters: `platform`, `creator` (name/ID substring), `analysis_status`, `media_available`, `dataset_available`, `identity_state`, `long_form`. Sorts: `newest` (default), `title`, `duration`, `analysis_updated`, `dataset_activity`. Missing timestamps or durations sort last where relevant; identity ID breaks ties deterministically. Unknown sort/state values return 422.

```text
GET /api/video-intelligence/library?long_form=true&sort=duration
GET /api/video-intelligence/library?identity_state=probable&dataset_available=true
GET /api/video-intelligence/library/source_identity_186ad3ede7866fa0
```

The API reads the index at `data/video_intelligence/source_identity_index_v1.json`, overridable by `IDEOGEN_SOURCE_IDENTITY_INDEX`. It reads Dataset JSONL from `IDEOGEN_DATASET_REGISTRY` or the existing repo default, and jobs from `IDEOGEN_HOME`. The base identity index remains a snapshot. Video Intelligence intake records are projected over it on each Library read, so new Library sources appear immediately without rewriting existing identities. If the base index is missing, Library returns 503 rather than silently returning an empty collection. No Library read hashes media or runs analysis.

The dedicated intake endpoints are `POST /api/video-intelligence/sources/preview`, `POST /api/video-intelligence/sources`, `GET /api/video-intelligence/sources/intakes/{intake_id}`, and `POST /api/video-intelligence/sources/upload`. URL intake downloads, probes, and hashes media before saving a Library record; it does not create clipping jobs. See [URL intake](video_intelligence_url_intake_v1.md).

## Real-data validation (2026-10-08)

The current index projects **26 items**: 4 verified, 2 probable, 20 unresolved, 0 conflicts. Eight have a current local media file; 18 are metadata-only by these checks. Eight have source-analysis evidence or a Dataset semantic artifact reference; 7 carry Analyzer job IDs; 1 carries a Dataset source ID. Three are long-form; 2 of those have Analyzer jobs hidden by the legacy 180-second Analyzer projection. No item has an explicit durable object URI in the current source records, so `durable_available` is false for all 26; this does **not** negate the separately verified Dataset backup.

The Dataset source `source_a13911e3f49547cc` and Analyzer job `20261006-180604-c6d80b` remain **two probable items** linked by YouTube media ID `jr9ESVOtyMo`. The Dataset item keeps its shorts, example, labels and preference; the Analyzer item keeps its live analysis. Neither borrows the other's state. Four creator catalog ↔ job pairs are verified through explicit references. No real conflict was present; focused fixtures cover conflicts and missing media.

## Convergence role

This API is the first shared read surface for a future **Video Intelligence → Library** view. A UI can navigate from an item to the existing Analyzer source detail, Dataset short/learning detail, creator catalog, or Project/Editor handoff using the preserved subsystem IDs. It should show probable/conflict evidence and availability before offering a combined view. It must not inherit Analyzer's >180-second listing filter. Existing routes stay available throughout any later navigation migration.

**Next task:** add a shared Video Intelligence Analyze handoff for collected sources, while preserving existing Analyzer and Dataset routes.
