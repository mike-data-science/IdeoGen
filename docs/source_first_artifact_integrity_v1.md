# Source-first scheduling and artifact integrity v1

## Live safety and activation

No service, collection, or laptop worker was restarted or paused. Existing processes 2123 (backend) and 2220 (collection worker), both started before these changes, remained running. The active Python worker keeps its already imported engine; scheduling/cache/writer changes are **not hot-applied**.

New `work`, `start`, `resume`, and `retry` CLI processes use the shared incremental scheduler. A new acquisition-triggered worker may load it after the old worker releases the resource lock naturally. Do not start another worker to interrupt the current one. Refresh the backend and collection worker after current work/upload activity finishes so every server-side writer uses the fixed code. The frontend status strip uses the existing collection response; no extra endpoint or polling was added.

## Before profile

Snapshot: 2026-10-15T12:42:15.899411+00:00. Registered media: 203/211. Sources: 10/32 indexed, 24 downloaded, 14 downloaded but not yet indexed. GPU utilization sampled at 0%, worker CPU at 98.3% of one core, disk usage 26%, sampled I/O wait 0–1%. This supports CPU-bound fine alignment and dependency ordering as current constraints; it is not a full hardware saturation study.

Queue projections use valid registered structured artifacts, durable item state and the collection current-stage marker. They measure execution availability, not semantic coverage. Verification was performed when this report was built; the row snapshot is frozen. Audio/visual/story/source-index substage timing is not separately recorded inside fast analysis, so it remains unknown.

| Stage | Queued | Running | Completed | Blocked | Recent mean |
|---|---:|---:|---:|---:|---|
| download | 0 | 0 | 203 | 8 | 0.018s (n=20) |
| asr | 79 | 0 | 121 | 11 | Not separately recorded |
| audio | 0 | 0 | 121 | 90 | Not separately recorded |
| visual | 0 | 0 | 121 | 90 | Not separately recorded |
| story | 0 | 0 | 121 | 90 | Not separately recorded |
| source_index | 0 | 0 | 10 | 22 | Not separately recorded |
| match | 25 | 1 | 85 | 68 | 33.864s (n=20) |
| reverse | 26 | 0 | 85 | 68 | 0.172s (n=20) |

The download timing is cached handoff/ingest bookkeeping, **not network transfer latency**. Laptop acquisition is independent: {'FAILED': 2, 'COMPLETE': 182, 'DOWNLOADING': 1, 'QUEUED': 5}.

Recent bundled fast-analysis means (last 20 attempts): sources 274.584s, references 25.622s. Overall recorded source mean was 228.82s across 24 attempts; fine matching recent mean 33.864s. Do not fabricate ASR/audio/visual breakdowns from those bundle durations.

## Scheduler

One existing OS lock still bounds resource work. The CLI executes one durable stage at a time and re-evaluates dependencies between stages. It does not preempt a stage, create another model queue, or change quality.

1. Sources with demand in existing saved coarse top-K retrieval results.
2. Other source download/transcript/index completion.
3. Match-ready reference work and reverse engineering.
4. Remaining reference acquisition/analysis.
5. Non-blocking deep enrichment.

For source ties, count distinct unmatched reference shortlists mentioning that source. Unknown source demand remains unknown/zero scheduling evidence; no source relevance is invented before a signature exists. Completed, non-pending items are skipped. Every fourth resource slot serves an aging reference; every twelfth serves the oldest pending work across priorities. Durable `scheduling_cursor` and per-item `scheduled_at` preserve fairness across restart. These are fair **stage slots**, not a wall-time SLA: a long source stage can still take minutes.

Catalog revision changes trigger cheap retrieval first. A reference is requeued only if its eligible top-K IDs/scores or recorded source-signature versions changed. New catalog members outside the shortlist do not force fine alignment. Existing NO_MATCH, PROBABLE and AMBIGUOUS states remain separate. Unchanged catalog revisions are skipped before reading source signatures.

## Persistent comparison cache

`AlignmentCache` memoizes the existing fine analyzer, before verdict aggregation. Key: reference signature content/hash, source signature content/hash, transcript/observation hashes, and matcher/Reverse Edit implementation digest. Adding an unrelated source does not invalidate an existing pair. All top-K comparison results, including negative ones, are cached as verified Dataset objects; a small atomic index is persisted beside the existing registry. It is regenerable cache, not a second knowledge database. Corrupt cache entries cause recomputation from valid inputs, not a weaker verdict.

Current .28 retrieval, .50 acceptance, .10 ambiguity and .90/.85/.85 EXACT gates are unchanged. Cache use only wraps the expensive pair analysis; production evidence aggregation, ambiguity handling, and trust promotion remain authoritative.

Historical losing fine comparisons were not persisted. Those cannot be recovered retroactively: the first genuinely changed-shortlist recheck can still compute old uncached competitors once; subsequent identical comparisons reuse the persistent cache. No claim is made that historical missing cache entries already exist.

## Integrity and write safety

`ArtifactIntegrityV1`: VALID / MISSING / ZERO_BYTE / HASH_MISMATCH / PARSE_FAILED / UNKNOWN. Checks include file existence, nonzero length, expected SHA-256, and JSON parseability for structured artifacts. Invalid references are rejected rather than used as paths.

A reproducible storage bug was found: `Assets.put` hard-linked mutable input files into the content-addressed object store. Truncating the input consequently truncated the registered object. New storage uses an independent streamed copy, unique temp file, fsync, hash validation, atomic replacement and directory fsync under a per-hash lock. Existing valid objects are not rewritten. Integrity lock files are excluded from artifact inventories.

ASR/signature cache publication also used PID-only temp names and omitted fsync. It now uses unique, fsynced temp files and fsynced exclusive atomic publication. Existing cached outputs are not overwritten; extraction semantics are unchanged.

The historical truncating process is **not proven**. Two references have numerous zero-byte canonical objects and zero-byte local signature/observation envelopes; this is broader than two missing paths. Current VM boot was 2026-10-15 08:50 UTC; without a causal log this does not prove crash-related data loss. The inspected worker log supplied no ENOSPC or I/O-error explanation.

## Recovery policy and real recovery

Recovery accepts only an independent hash-verified copy or cached checkpoint/signature data that serializes to the **exact original registered hash**. No model runs, media analysis or guessed evidence are used. Corrupt bytes are preserved in quarantine; a PREPARED repair receipt is persisted before atomic replacement and marked COMPLETED after verification/registration. A restart can finalize a prepared receipt against verified restored bytes.

Restores retain the original artifact hash. Registry evidence rows and collection artifact references need no replacement because their original content identity is restored atomically. Broader regeneration producing a different hash is deliberately unsupported in this version; it needs validated lineage and stage-specific inputs.

One real diarization artifact (`66465ff0…`) was restored from `20261014-213807-18476e/diarize.json` after an exact hash comparison. Quarantine and receipt are under the existing registry; a copy is in `artifacts/source_first_integrity_v1/live_repair.json`. No collection row was changed or requeued during this live recovery.

**Both source-signature objects remain unrepaired.** Across their two owning references, 19 distinct registered structured objects still fail integrity checks. Cached signature envelopes are also zero bytes. One ASR job checkpoint is readable but does not serialize to the registered ASR hash; the other is empty. Do not substitute either for original evidence. Restoring these needs verified backups or a separately authorized, stage-specific regeneration path; no ASR/model rerun occurred.

On future worker boundaries, failed consumers and owners of referenced failed hashes are checked/recovered. Matching/reverse failures are requeued only after required inputs verify; valid ASR or unrelated stages are not rerun. Failed fast/deep stages without a verified recovery remain attention items. A bad source signature prevents consumers from being blindly retried. Repair summaries count completed receipts and affected items; detailed hashes/paths remain in audit artifacts, not the normal UI.

## Observation after implementation

Window: 2026-10-15T12:42:15.899411+00:00 → 2026-10-15T12:57:40.251321+00:00.

| Metric | Before | After |
|---|---:|---:|
| Sources ready | 10 | 10 |
| Waiting/recheck flags | 19 | 1 |
| References ever checked | 113 | 113 |
| EXACT | 3 | 3 |
| PROBABLE | 20 | 20 |

The unchanged old worker updated match timings on 25 references. Cleared waiting flags do not prove new verified sources or pairs. Source throughput was zero newly indexed sources in this window. **No speedup is claimed:** new scheduling was not active, and no post-activation performance measurement exists.

## Compact UI

The existing progress area now shows indexed/total full sources and recorded waiting-reference count. Before activation it says source readiness unlocks matching; after a scheduler cursor is recorded it says source analysis is prioritized. Repair counts appear once the worker publishes `integrity_summary`. No extra requests, new controls, raw paths or hashes were added.

## Validation

Focused scheduling/integrity tests plus existing automated-analyzer and calibration tests cover priority, fairness, incremental CLI completion, cache reuse/version invalidation, source-triggered bounded rechecks, zero/hash/parse/missing detection, exact-byte recovery/refusal, atomic replacement, crash-journal completion, completed-work preservation, Dataset-record immutability, and unchanged matching gates. Production frontend build passes. No full suite, full collection replay, ASR or Reverse Edit rerun was performed.

For activation, let the current collection worker finish its current run and refresh the normal backend/worker services during an idle window. The worker command is the existing `python -m ideogen_pipeline.video_intelligence.automated.cli --db /home/azureuser/.ideogen/db.sqlite3 --registry /data/IDEOGEN/data/dataset_registry/ideogen_dataset work`. Do not launch another full collection or use a retry-all command merely to load these changes.
