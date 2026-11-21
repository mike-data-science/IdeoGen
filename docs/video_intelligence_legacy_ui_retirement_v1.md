# Video Intelligence Legacy UI Retirement v1

Date: 2026-10-11. Sprint: Analyzer + Dataset UI Convergence, Task 3/3.

## Outcome and parity gate

**Both legacy UI shells are retired from normal navigation.** The machine-readable [parity ledger](video_intelligence_legacy_ui_retirement_v1.json) records 44 capabilities, zero BLOCKING capabilities, retained infrastructure and the initial six blockers. This is navigation retirement, not API/storage deletion.

The initial gate was recorded **before** navigation changes. It identified catalog annotations/saved research selection, research activity/retry, omitted source-DNA summaries, unresolved intake draft routing, operator backup access, and legacy route handoffs. All were closed with existing infrastructure and fixture/read-only checks. Four production browser checks passed before the entries were hidden. Final checks additionally cover retired navigation and canonical Back/Forward.

### Final architecture

```text
Video Intelligence
  Library · Discover · Review · Compare · Learning
Source Workspace
  Overview · Analyze · Shorts · Learning
  Contextual Compare and canonical Short Detail from related shorts
Underneath, retained separately
  SourceIdentity · Jobs/Analysis Runs · Creator Catalog · Research Queue
  Dataset Factory · media artifacts · Object Store/Azure Backup
Separate creation surface
  Projects / Clips / Editor
```

Analyze has no global destination in normal navigation. Its old source-less URL normalizes to Library; source-specific legacy Analyze URLs normalize to the canonical source route. Compare's global entry is a source chooser; comparisons remain source-contextual. No Review, Compare or Short Detail implementation was duplicated.

## Retirement ledger

| Legacy capability | Replacement | Status | Infrastructure retained? | Legacy UI reachable? | Notes |
|---|---|---|---|---|---|
| analyzer: Creator lookup | Video Intelligence Discover / Creator | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Creator catalog | Video Intelligence Discover / Creator | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Ranking and metadata | Video Intelligence Discover / Creator | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Catalog source selection | Video Intelligence Discover / Creator | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Catalog annotations and saved selection | Discover / Creator / Activity | REPLACED | Yes | No (compatibility redirect only) | Discover Creator advanced controls reuse existing reference flags, manual creator-relative metadata, saved selection and explicit research queue APIs; fixture browser writes only. |
| analyzer: Research activity and retry | Discover / Creator / Activity | REPLACED | Yes | No (compatibility redirect only) | Discover Activity reads existing research queue; failed retry uses existing endpoint; polls only active work. |
| analyzer: Source list | Library / Source Workspace | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Source acquisition | Library / Source Workspace | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Analysis launch | Library / Source Workspace | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Analysis status | Library / Source Workspace | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Long-form support | Library / Source Workspace | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Source routing | Library / Source Workspace | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Reference shorts | Library / Source Workspace | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Transcript | Source Analyze / Intelligence / Runs | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Story | Source Analyze / Intelligence / Runs | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Visual | Source Analyze / Intelligence / Runs | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Audio | Source Analyze / Intelligence / Runs | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: DNA summary | Source Analyze / Intelligence / Runs | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Run history | Source Analyze / Intelligence / Runs | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Retry | Source Analyze / Intelligence / Runs | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Run provenance | Source Analyze / Intelligence / Runs | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Source DNA field coverage | Source Intelligence / cached inspectors | REPLACED | Yes | No (compatibility redirect only) | Persisted DNA summary preserves speech signals, story beats, shots, scalar metrics and cross-modal counts; Technical cached artifact exports preserve raw drill-down. Generated output diagnostics remain Projects/operator artifacts. |
| analyzer: Worker claims leases and queues | Existing research_queue / jobs | INFRASTRUCTURE_ONLY | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| analyzer: Candidate scores render diagnostics pilot QA | Projects / Editor and operator artifacts | OPERATOR_ONLY | Yes | No (compatibility redirect only) | Output diagnostics are not source evidence; no algorithm or artifact removed. |
| analyzer: 180-second presentation gate | Duration-independent Video Intelligence | DEPRECATED | Yes | No (compatibility redirect only) | Legacy compatibility endpoints retain filter; user-facing path bypasses it. |
| dataset: Source groups | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Reference shorts | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Training examples | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Human reviews | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Review history | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Needs Fix | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Preferences | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Compare | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Performance | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Source-short alignment | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: URL intake | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Bulk intake | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Partial failures | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Dataset Health | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Backup status | Learning / Review / Compare / canonical Short Detail | REPLACED | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| dataset: Saved unresolved drafts | Canonical intake route | REPLACED | Yes | No (compatibility redirect only) | Native verified owner routes to source Learning intake; unresolved/conflicting drafts remain directly accessible via VI intake route without mutation. |
| dataset: Backup verify restore | Existing Dataset CLI | OPERATOR_ONLY | Yes | No (compatibility redirect only) | Existing Dataset CLI backup, verify-backup and restore retained; local fixture roundtrip passed, no Azure operation. |
| dataset: Registry snapshots artifacts and Reverse Edit | Existing Dataset Factory | INFRASTRUCTURE_ONLY | Yes | No (compatibility redirect only) | Validated current projection; original infrastructure retained. |
| routes: Legacy Analyzer and Dataset routes | Native-ID resolver to canonical VI or controlled unresolved state | REPLACED | Yes | No (compatibility redirect only) | Native-ID resolver or controlled unresolved context; redirects replace history entries, no probable-counterpart lookup. |

## Concrete gap closure

- Discover → Creator now exposes collapsed catalog annotations and saved research selection using existing Analyzer APIs: manual/derived creator-relative performance labels, reference/editing-reference flags, load/save/clear selection, existing automatic sampling, and explicit queue-selected research. These labels remain catalog metadata, not quality or Dataset judgment. Local filtering never writes or refreshes externally. Queueing requires confirmation and is distinct from metadata-only Add to Library; no research was queued against real data.
- Discover → Research activity is a compact, paginated read projection over the existing queue. It exposes recorded status/stage, source navigation where native membership resolves, and failed-only explicit retry through the existing retry endpoint. Polling runs only while recorded active work exists, including active work outside the visible page, and stops on terminal state. Workers/leases/stage execution remain unchanged.
- Source Intelligence now preserves recorded speech signals, story beats, shots, all scalar summary metrics and cross-modal relationship counts. Technical source-evidence drill-down opens only fixed cached source_analysis/curves/events/scenes artifacts; it performs no normalization or analysis. Missing artifacts return unavailable. Output candidate scores/render/pilot QA diagnostics remain with Projects and operator artifacts, not source evidence. No DNA schema or detector changed.
- Saved intake activity has a canonical unresolved route and reuses existing Learning/Add Source/attach-resume controls. Operator durability remains reachable via the existing CLI below.

## Route migration and identity safety

The historical App selected Analyzer/Dataset screens through local state; it did not have independently canonical hash routes for every screen. Native-ID aliases below also accept stored/imported historical links. We do not pretend browser history can reconstruct an absent old ID.

| Legacy entry / alias | Canonical destination | Resolution |
|---|---|---|
| #analyzer (home/list/videos) | #video-intelligence/library | static_replace |
| #analyzer-sources / #analyzer/catalog | #video-intelligence/discover | static_replace |
| #analyzer-source-detail/{creator_id} | #video-intelligence/creator/{creator_id} | native_creator_id |
| #analyzer-detail/{job_id} / #analyzer/detail/{job_id} | #video-intelligence/source/{identity}/analyze | unique_native_job_membership |
| #analyzer-research-queue / #analyzer/queue | #video-intelligence/discover/activity | static_replace |
| #dataset (overview/collections) | #video-intelligence/learning | static_replace |
| #dataset/review | #video-intelligence/review | static_replace |
| #dataset/compare | #video-intelligence/compare | static_replace_source_chooser |
| #dataset/compare?a={a}&b={b} | #video-intelligence/source/{identity}/compare?a={a}&b={b} | unique_shared_native_dataset_source |
| #dataset/source/{dataset_source_id} | #video-intelligence/source/{identity}/learning | unique_native_dataset_source_membership |
| #dataset/collection/{batch_id} / #dataset/intake/{batch_id} | #video-intelligence/source/{identity}/learning?intake={batch_id} OR #video-intelligence/intake/{batch_id} | compatible_native_owner_or_preserved_unresolved_draft |
| #dataset/short/{short_id} / #dataset/collection/{batch_id}/short/{short_id} | #video-intelligence/source/{identity}/short/{short_id} | native_source_and_optional_context_match |
| #dataset/backups | #video-intelligence/learning | health_information_in_learning_operator_operations_via_cli |
| #video-intelligence/analyze | #video-intelligence/library | static_replace |
| #video-intelligence/analyze/{identity} | #video-intelligence/source/{identity}/analyze | canonical_normalization |

Static aliases normalize with replaceState. Record-specific redirects resolve once through `GET /api/video-intelligence/legacy/resolve`, then replace the same history entry and announce/focus the destination. A failed backend read offers explicit retry; missing, conflicting or context-mismatched records produce a controlled compatibility surface with Open Library, Open Learning and expandable technical context.

Native job, Dataset source, batch and short IDs are resolved through the existing Library/SourceIdentity membership. No title matching, platform-ID-only normalization or traversal into probable counterpart identities occurs. Conflicting/ambiguous owners are rejected. The 49:39 identity itself has an aggregate probable state due to a separate counterpart; its own explicit Dataset/job relationship is retained and does not merge that counterpart. Archived sources resolve directly without restore. Removed/unknown metadata records remain controlled unresolved states.

Projects/Clips/Editor callbacks and execution are preserved. Old App entry callbacks now open canonical VI (or the native-ID compatibility resolver); obsolete shells are not imported/mounted by App. The unmounted Analyzer and DatasetExplorer shells were removed in the November 11 maintenance cleanup; native-ID compatibility resolution and shared components remain. The former 180-second Analyzer presentation filter remains only in compatibility backend/old code; the canonical user path bypasses it.

## Saved intake drafts

A registered batch with a unique compatible native source relationship opens Source → Learning with its intake ID. A recorded Library identity must exist and must not contradict native ownership. Probable counterpart URLs do not create verified ownership. Conflict/missing ownership remains unresolved.

Unresolved historical batches are directly addressable at `#video-intelligence/intake/{batch_id}`. The focused Learning projection filters to that saved batch before paging. It exposes original metadata and Continue saved intake without rewriting it. Continuation opens the existing source intake dialog, prefilled with the recorded source URL. It performs no external preview/download on opening. Escape closes the native dialog and returns focus. Acquiring/resolving its source and attaching/building references remain explicit, existing operations with media/identity guards; unavailable media disables attach. Fixture tests cover valid attach, incompatible sources, probable separation and original-record preservation. Real drafts were only opened/read.

A source workspace receives an intake query through its existing pending-draft handoff. No historical source/short/hash is altered to make a route succeed. Both real unresolved saved batches remain present and addressable.

## Operator backup / verify / restore

Learning → Dataset Health remains informational: recorded snapshot, verification scope and post-snapshot changes. Low-level backup operations use the **existing Dataset Factory CLI**. There is no new cloud UI, credential surface, service or backup implementation.

Run from the repository with the operator's existing server environment:

```bash
PYTHONPATH=pipeline .venv/bin/python -m ideogen_pipeline.dataset_factory.cli --registry /path/to/registry backup --backend azure
PYTHONPATH=pipeline .venv/bin/python -m ideogen_pipeline.dataset_factory.cli --registry /path/to/registry verify-backup --backend azure --snapshot-id SNAPSHOT_ID
PYTHONPATH=pipeline .venv/bin/python -m ideogen_pipeline.dataset_factory.cli --registry /path/to/registry restore --backend azure --snapshot-id SNAPSHOT_ID --output /path/to/new-restored-registry
```

Azure uses the existing `IDEOGEN_DATASET_STORAGE_ACCOUNT` / `IDEOGEN_DATASET_CONTAINER` configuration and server credentials; values are never shown in the ordinary product. Restore into a fresh destination. The existing full Azure restore also records verification through its existing code; no new semantics were added. Metadata-only restore is not full media recovery verification.

The focused test runs the same three CLI commands with `--backend local --store-root <temporary-store>` over a portable fixture registry and verifies the fresh restored directory. **No real Azure backup, verification or restore was executed.** Existing durability APIs/storage and portable manifests remain intact.

## Read-only real-data receipt

Source `source_identity_186ad3ede7866fa0`: duration 2979.021s (49:39), 3 reference shorts, 1 training example, 5 historical reviews, 1 preference, 0 performance records. Current visible judgments: 1 Approved, 2 Rejected. The two recuts retain their three known-generation spans; baseline mapping remains unavailable. Known generation is not independently verified reverse-edit alignment; candidate gaps are not verified removals.

Transcript, Story, Visual and Audio resolve as available. Historical persisted DNA and historical current/latest/successful/DNA-owning run IDs are missing; no backfill/run invention/re-analysis occurred. Source Analyze/Intelligence honestly displays cached evidence without a persisted DNA snapshot.

The current local catalog has 1 creator / 22 videos / 4 verified catalog→analysis links. Research activity has 22 historical items and no active work. The all-visibility Library read contains 27 identities, including 19 metadata-only sources, 5 verified, 2 probable and 20 unresolved identities. There are currently no real archived sources; archived direct resolution is covered by a fixture instead of mutating a real source. Two unresolved saved intake batches remain accessible. No fixed short/catalog count is used in production contracts.

## Validation

- Focused backend: 61 passing tests across retirement, Learning, creator projection, source intelligence/runs and Compare fixtures; includes deterministic native routing, context rejection, saved drafts, backup roundtrip, append-only preserved infrastructure and variable source counts.
- Frontend routing: 8 passing tests, including encoded source/short IDs, legacy aliases, malformed links, canonical intake/activity and probable separation.
- Production Chromium: 6 passing checks covering Analyzer/job/creator redirects; Dataset overview/Review/Compare/short/intake; controlled unresolved/mismatch; reload; Review/Discover/source/short/Compare Back/Forward; explicit fixture retry/annotations; local search with no requests; stable evidence counts on playback/seek/inspector/zoom; final navigation at 900/1440/1920px.
- Initial Analyze mount: exactly one Transcript, Story, Visual, Audio and analysis-status request. Subsequent seeking, playback time updates, zoom, fit and inspector switches do not increase those counts. Canonical detail inspector changes reuse its loaded evidence. Normal new-route entry/reload may fetch fresh data; this is not a global persistence cache.
- Source polling remains parent-owned only while queued/running. New research polling is likewise active-only; no status system or execution path was duplicated. Retry/annotation writes were intercepted browser fixtures, not real API writes.
- Keyboard focus, native dialog Escape/focus restoration, textual status/identity labels, live route announcements, focus styles and no horizontal overflow were checked. This is a focused HIG/accessibility review, not an independent full accessibility certification. Existing UI tokens/palette remain unchanged.
- Production build passed. The legacy shells are excluded from App's production import graph: JS dropped from approximately 672kB before retirement to 569kB after it. The existing >500kB chunk warning remains; bundling refactoring is outside this task.
- Protected real Dataset/source artifacts, catalog/job/queue records and analysis runs were hashed/read before and after; before/after comparison passed for 58 protected files and 33 analysis-run rows, plus unchanged creator/catalog/job/research-queue rows and Library/index/Dataset state. No full suite, models, media download/render, real review/preference/intake/queue/backup write or Dataset migration.

## Implementation paths

Frontend routing/shell: `app/src/App.tsx`, `app/src/components/RedesignedStudio.tsx`, `app/src/components/videoIntelligenceRoute.ts`, `app/src/components/VideoIntelligenceLegacyRoute.tsx`, `app/src/components/VideoIntelligenceSource.tsx`.

Discover/activity: `app/src/components/VideoIntelligenceDiscover.tsx`, `app/src/components/VideoIntelligenceDiscover.css`, `app/src/components/VideoIntelligenceResearchActivity.tsx`, `app/src/api.ts`, `app/src/types.ts`.

Learning/intelligence: `app/src/components/VideoIntelligenceLearning.tsx`, `app/src/components/VideoIntelligenceSourceIntelligence.tsx`, `backend/video_intelligence_learning_api.py`, `pipeline/ideogen_pipeline/video_intelligence/learning.py`, `pipeline/ideogen_pipeline/video_intelligence/intelligence.py`, `pipeline/ideogen_pipeline/video_intelligence/creators.py`.

Compatibility read API: `backend/video_intelligence_retirement_api.py`, `backend/video_intelligence_api.py`, `pipeline/ideogen_pipeline/video_intelligence/legacy.py`.

Removed deprecated shells (November 11 maintenance cleanup): `app/src/components/Analyzer.tsx`, `app/src/components/DatasetExplorer.tsx`. Originals are in the external cleanup baseline archive; see `maintenance_cleanup_2026-11-11.md`. Tests: `pipeline/tests/test_video_intelligence_retirement_v1.py`, `pipeline/tests/test_video_intelligence_creators_v1.py`, `app/tests/videoIntelligenceRetirement.routes.test.mjs`, `app/tests/videoIntelligenceRetirement.browser.mjs`.

Documentation: this document/JSON plus dated addenda in the master, Analyzer, Review/Compare and Learning architecture documents. The normal build also updates the existing TypeScript build-info output. Repository-required Graphify update completed with AST extraction only and no model/API call. Its extractor warned on the existing ReferenceIntake TSX parser; TypeScript and the production build passed. Semantic relabeling was not run.

## Remaining deprecated code and cleanup candidates

No ordinary user-facing BLOCKING capability remains. Legacy Analyzer/ DatasetExplorer files and APIs deliberately remain for compatibility/rollback, including operator output diagnostics and existing backup endpoints. Deleting them or retiring APIs requires a separate dependency/usage gate. UI retirement does not authorize storage migrations, identity merges, data cleanup, Dataset/Analyzer algorithm changes or Create changes.

Safe rollback: restore the sidebar/App shell mount wiring from the pre-retirement revision; no data migration needs reversal. Keep canonical VI routes and compatibility resolver stable. No new feature is started after this task.
