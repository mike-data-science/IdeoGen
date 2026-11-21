# Collection streaming analysis / handoff correction

2026-10-14. Small orchestration fix over Laptop Worker v2 and the existing Analyzer. No change to ASR models, source-match thresholds, ReferenceDNA rules or rendering.

## Failure found

The deployed backend uses `uvicorn server:app` from `backend/`. `laptop_worker_api.py` therefore runs without a package, but upload completion used a relative import for `launch_worker`. Media storage and the acquisition job's COMPLETE checkpoint succeeded **before** that import failed. Uploaded items had `acquisition_analysis_pending=True`, while the collection hint stayed false. The queue scanner depended on the hint and stranded the items. At audit, 98 uploaded videos had no analysis job.

Regression tests now cover both package and standalone deployment imports.

## Corrected flow

Laptop discovery/download/upload continues independently → Azure persists hash-verified media → existing Analyzer is woken → one acquired item receives ASR/fast analysis/matching/reverse engineering → next uploaded item.

The existing file lock still allows one Azure analysis resource owner. Downloading does not share that lock. Multiple wake-ups safely yield to the existing owner; no additional concurrent GPU model workers are created.

Item checkpoints, not the collection summary hint, are authoritative for restart recovery. The hint is also written during media completion. Acquired work is streamed one item at a time; uploaded sources take priority over pending references. This never authorizes new cloud acquisition or re-downloads failed/queued unrelated items. Valid existing ASR checkpoints are reused.

The collection UI shows queued analysis, transcripts, analyzed count and indexed-source readiness. Cards distinguish Analysis queued / Transcript ready. Technical details remain collapsed. A recorded NO_MATCH against an empty catalog is displayed as **Waiting for sources**, not a definitive unsuccessful source search.

## Source arrivals

Matching still uses existing signature retrieval and Reverse Edit alignment unchanged. A deterministic catalog revision hashes ready source IDs/signature hashes. After source fast analysis, unresolved local-acquisition references are requeued only if that revision changed. Exact matches and historical imported references are left alone. Rechecks reuse transcripts/signatures; they do not rerun ASR. Prior match/DNA evidence remains in history, and refreshed reverse-engineering output follows the new match result. Recheck work has a durable pending checkpoint until completion.

## Live validation

See `artifacts/collection_streaming_analysis_v1/live_validation.json`. On the real Double Coverage collection, acquisition advanced to 105 uploads while analysis advanced from the original 22 cached items to 26 analyzed items. Four newly acquired items completed; another was in ASR. Example job `20261014-211643-4d4bcb` has an actual 67-segment ASR checkpoint, final-only ReferenceDNA and an explicit waiting-for-sources state. At capture, 0 / 32 full sources were indexed, so successful real source matching cannot yet be claimed.

The initial analysis worker was allowed to finish its current checkpoint, then restarted into the streaming scheduler. Laptop acquisition was not paused or restarted. Existing cached human labels/preferences/examples were not edited by this change; the user-authorized ongoing run creates normal new analysis/artifact records.

## Validation / limits

Focused backend: 80 tests. Frontend helper tests and a production-preview browser scenario pass; the latter uses fixture acquisition statuses/writes and verifies visible ASR/catalog progress. Production build passes with the existing bundle-size advisory. No full suite.

ASR/analysis is still bounded to one GPU pipeline at a time; this is download/analysis overlap, not unlimited GPU concurrency. Full-source identification requires source media/transcripts to arrive. The laptop still follows its existing reference-first download priority. No external search or source identity guessing was added.
