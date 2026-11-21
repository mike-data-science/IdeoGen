# Collection Sources operations UX v1

## Open

Video Intelligence → Analyze → Double Coverage → Sources.

## Read contract

`GET /api/video-intelligence/collections/{collection_id}/sources/operations`
returns one lightweight source snapshot, collection header metadata and counts.
`GET .../sources/operations/{item_id}` returns operational detail and collapsed technical metadata on demand.

The reader uses SQLite `mode=ro`, `query_only=ON` and a short transaction.
It joins all collection acquisition tasks instead of truncating at 100, and never constructs CollectionEngine, DatasetRegistry or an analyzer.
No record, scheduler, downloader, matching threshold or analysis behavior is changed.

Primary states: DISCOVERED, QUEUED, DOWNLOADING, DOWNLOADED, INDEXING, INDEXED, ANALYZING, READY, WAITING_FOR_WORKER, FAILED.

- Active local acquisition overrides an old cloud failure. A terminal failed laptop task overrides stale LOCAL_WORKER_PENDING.
- DOWNLOADED requires local media evidence; it does not imply indexing.
- INDEXING requires an explicit current indexing stage. ANALYZING requires current collection item/stage evidence.
- INDEXED means a usable registered signature is locally present. READY additionally requires recorded available deep source analysis. Both are ready for matching, not a claim that every modality has perfect coverage.
- A failed source is not presented as active simply because the collection's previous activity marker is latched.
- WAITING_FOR_WORKER represents queued/leased/authentication/interaction work; an expired transfer lease is not presented as an active download.

Independent flags: media_available, transcript_ready, audio_ready, visual_ready, story_ready, match_ready, integrity_issue.
Partial/unknown modality coverage stays unknown. Audio event checkpoint availability can establish execution readiness even before the richer audio projection exists.
Presence checks are bounded filesystem metadata checks: no full transcript, ReferenceDNA, frame evidence or media reads. This is **not a fresh SHA audit**. Missing/zero local artifacts and recorded integrity failures are flagged; optional modality problems do not erase a valid source index.

## Presentation

Thumbnail cards have a platform label and one operational status pill. Green means matching-ready; purple marks transfers, blue marks analysis/indexing, amber marks laptop waiting and red marks failure. Only compact accents are colored.

Every card has Media / Transcript / Analysis / Index stages with explicit complete/running/waiting/failed labels as well as color. Percentages are shown only for finite recorded values in [0,1]. Missing progress is indeterminate. UPLOADING is labeled “Uploading from laptop.”

Summary filters and card filters share one grouping contract: All, Ready, Processing, Downloading, Waiting, Failed. Ready combines READY/INDEXED; Waiting includes discovered, queued, downloaded and worker-waiting states. Platform filters and sorting run locally over the same snapshot. Active work sorts first, then blocked/waiting work, then ready sources. Up to three active sources appear above the grid.

The native dialog contains bounded operational detail, modality states, current task, update time, provenance and the existing canonical Source Workspace link. Technical IDs/errors/hashes are collapsed; storage locators are omitted. Escape, Back/Forward and direct reload work. Source-specific retry writes were not added: Retry is disabled during active work; the drawer points to existing collection controls when idle.

## Requests

Sources uses one initial projection for **both header and grid**, followed by one request every five seconds while the collection is active. There is no per-card evidence fetch and no legacy items-grid fetch. Existing full collection metadata is cached across tab switches. Operational detail is fetched only when opened and cached for that document session; direct browser reload correctly fetches it again.

The production-preview browser run recorded three overview requests across initial load, a reload and timed polling; two detail requests across two document sessions; zero `/evidence` requests and zero writes. General app shell reads are recorded separately in `request_validation.json`.

## Real validation

Snapshot: 2026-10-15T17:55:47.366632+00:00.

| Primary state | Count |
|---|---:|
| DISCOVERED | 0 |
| QUEUED | 0 |
| DOWNLOADING | 0 |
| DOWNLOADED | 1 |
| INDEXING | 0 |
| INDEXED | 27 |
| ANALYZING | 1 |
| READY | 1 |
| WAITING_FOR_WORKER | 0 |
| FAILED | 2 |

Ready for matching: 28/32. Active example: Cris Carter Picks Seahawks To Win Super Bowl, Touts Stafford As MVP + NFL Wild Card Weekend Preview — Visual / story evidence.

Screenshots and snapshots are under `artifacts/source_operations_ui_v1/`. All requested screenshots use real records except `source_downloading.png`, whose title explicitly labels the fixture. Widths 390, 1024, 1440 and 1920 were checked with no horizontal document overflow. The application's existing main pane scrolls; screenshots capture the viewport to avoid misleading black space from full-page capture of a nested scroll container.

The analysis worker remained PID 2204, started 2026-10-15 16:50:39 UTC. No active worker was restarted or paused. Development API reloads did not restart that worker. Live counts can naturally change after this snapshot.

## Validation and limits

35 focused backend tests (source operations plus existing Analyzer quality projections), two frontend unit tests and two browser tests pass. Production frontend build passes; the existing bundle-size advisory remains. The full suite was not run.

Limitations: readiness reflects recorded checkpoints/local presence, not new evidence verification; missing thumbnails retain a placeholder; fine analysis substages without explicit current evidence remain waiting/unknown; per-source retry is not introduced by this read-only task.
