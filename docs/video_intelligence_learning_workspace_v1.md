# Video Intelligence Learning Workspace v1

Sprint: Analyzer + Dataset UI Convergence, Task 2/3. Implemented 2026-10-10. Legacy Dataset and Analyzer navigation, components, APIs and records remain.

## Ownership and routes

Dataset Factory owns reference shorts, training examples, appended human labels, preferences, repair lineage and raw performance. Video Intelligence reads projections and orchestrates explicit intake through that infrastructure. There is no additional learning database, label vocabulary, quality score or training action.

- `#video-intelligence/learning`: Overview, Sources, Feedback and Dataset Health; examples, preferences, performance and saved drafts are secondary drill-downs.
- `#video-intelligence/source/{identity}/learning`: References, Examples, Human feedback, Preferences, Performance and Intakes.
- Reference links use canonical `source/{identity}/short/{short}` and source-scoped Compare. Review opens the same Short Detail with its existing Review inspector. Back retains mounted source Learning sections/pages.
- Optional `?intake={batch_id}` preserves an explicit saved-draft handoff through reload. It does not attach, download or analyze on navigation.

## Read contract

`learning_projection_v1` returns `source_identity`, `counts`, `review_status_counts`, `section`, `items`, `total`, `offset`, `limit`. Default page size is 20; API limit is 1–100. No portfolio count or style count is encoded. Storage remains JSONL; server scans the registry to construct counts, while responses and visible lists are paged.

| Endpoint | Behavior |
|---|---|
| `GET /api/video-intelligence/learning` | Global paged learning projection; `section`, `offset`, `limit` |
| `GET /api/video-intelligence/library/{identity}/learning` | Same projection restricted to native Dataset sources belonging to this canonical identity |
| `GET /api/video-intelligence/learning/health` | Recorded snapshot protection and current registry-file coverage; no Azure operation |
| `POST /api/video-intelligence/library/{identity}/reference-intakes` | Explicit multiple URL intake, structured metadata and existing evidence-build options |
| `POST .../reference-intakes/upload` | Secondary multipart intake using existing bounded upload/probe helper |
| `GET .../reference-intakes/{batch}` | Per-reference progress; stopped workers are interrupted, never reported running forever |
| `POST .../reference-intakes/{batch}/resume` | Explicit retry, using the same batch builder and lock |
| `POST .../reference-intakes/{batch}/attach` | Explicit saved-draft source attachment and build; rejects incompatible existing relationships |

Counts cover registered learning sources, reference shorts, examples, human judgments, preference pairs, performance records, unreviewed shorts, latest Needs Fix judgments and shorts without recorded performance. `source_groups` additionally includes pending source drafts, distinguishing them from registered sources.

Examples expose a human title, source/short relationship, recorded DNA availability, alignment, current review, creation date and expandable technical provenance/ID. Nonempty supported cached fields can be available; missing fields remain unknown. There is no inferred editorial quality.

## Feedback and performance

Current review and history reuse Review Projection v1: standalone append order determines current judgment, with its existing embedded-label fallback. Historical labels, reasons, issues, notes and timestamps remain readable. Needs Fix means **correction needed**, not an automatically created repair request or successor. Existing Short Detail provides the explicit Repair Request action and lineage. Approval/rejection do not promote examples or mutate media.

Preferences retain `A>B`, `B>A`, `tie`, `reject_both`, reason tags, timestamps and provenance. Latest appended pair decision is highlighted; all older decisions remain. Compare's existing same-source/story checks and write endpoint are unchanged. Cannot Compare performs no write. Successful Review/Compare writes invalidate source Learning caches explicitly; browsing/playback do not.

Raw performance exposes recorded platform metrics, followers at post, dates and supported watch/completion values separately from judgments. Missing values are Unknown, not zero. Short Detail adds Performance to its existing compact inspector, using the same detail read rather than another screen. Views never imply quality.

## URL-first reference intake

Source media must already be local. Use Library Add Source/download first, then **Add reference shorts** in Source Learning:

1. Paste any number of supported URLs, one per line. Optional explicit public metadata preview uses the existing Library preview; preview failure does not block acquisition.
2. Choose existing origin vocabulary. Optional title, creator, origin detail, notes and raw performance are structured metadata, not invented labels. Uploads are secondary.
3. Explicit **Download & build evidence** uses existing `ingest/ytdlp.py` with `allow_cookies=False`; no browser-cookie import, new downloader or creator crawl.
4. Media is stored durably under `DatasetRegistry.root/batches/{batch}/downloads/{short}/media.mkv`. Uploads use existing registry upload storage. SHA-256 is computed for each newly ingested media.
5. Existing Dataset batch builder probes/registers media and invokes the existing Reverse Edit/example builder. Cached source/job artifacts are reused when their media relationship is verified. Missing-ASR and local visual extraction are off by default and require explicit checkboxes. No source analysis is triggered by visiting Learning.
6. Each short independently reaches queued/downloading/aligning/ready/partial/failed; failures preserve successful shorts/examples. Partial means actual incomplete evidence, not duration. Known generation, verified alignment, candidate gaps and unavailable mappings retain their existing semantics.

Stable normalized URL/platform ID and media hash are checked against registered and pending references. Already attached references are reported Existing. Other-source matches are Possible, never silently moved or merged. Ambiguous existing learning-source ownership blocks registration. The registry's duplicate ID/hash guards remain final enforcement.

There is one nonblocking filesystem worker lock per batch, following existing Dataset build infrastructure; repeat submission is deduplicated before registering references. UI in-flight guards prevent duplicate clicks. Worker status uses the existing `analysis_status_v1.json`; a restart releases its lock and is projected Interrupted until explicit resume. A batch is not a new analysis-job system.

## Saved groups and draft continuation

Global Learning exposes existing mutable intake drafts. Continue uses the existing Library Add Source modal with recorded URL/title, or secondary upload; opening it makes no external request. Acquiring a source is a separate explicit action. Then the source Learning route asks for **Attach & build evidence**.

The backend validates local source media, recorded hash or source URL, canonical ownership, current draft revision and any registered Dataset source. It cannot reassign an existing source record or attach a draft owned by another identity. Exact existing registered sources are reused; unresolved/probable counterparts are not selected automatically. Only an unregistered draft's internal source reference may resolve to an existing verified native record. Registered source/short/example records remain immutable. Unverifiable or incompatible saved drafts remain protected and visible, with a controlled error.

## Dataset Health and backup

Health reads the recorded snapshot manifest, validates its content-addressed identity, and compares current JSONL hashes with snapshot file hashes. It performs **no cloud verification**, upload or restore and does not hash historical media. Later changes are explicitly marked not covered. Missing protection is Unknown; unreadable/corrupt state is a recoverable read error.

Intake manifests, Reverse Edit outputs and registered artifact references already participate in Dataset snapshots. The existing portable batch-file allowlist now also includes `analysis_status_v1.json`, so recovery receipts survive snapshots. Locks and credentials remain excluded. Failed/unregistered downloads remain local until successfully registered; they are not advertised as backed up. Library intake and job/catalog stores remain outside Dataset snapshot coverage.

Backup creation/restore/operator controls remain in existing tooling. Their relocation to Settings/Data & Storage is a retirement gate, not another Learning tab.

## Request ownership and UX review

One stable request per section/page is cached by the mounted Learning owner. Tab changes reuse loaded pages; Source Learning remains mounted when another source inspector is selected. Playback/seek/zoom never fetch Learning. Polling runs only for a genuinely running reference batch and stops at terminal/interrupted state. Explicit terminal intake or successful human writes refresh counts; no timers poll completed data.

Lists page 20 records; intake result rows progressively reveal 20 at a time. Existing cached Analyze and single source timeline are reused, not duplicated. Vertical reference previews use contain/full frame proportions. Neutral surfaces, existing accent, human titles, expandable IDs, keyboard focus, native modal focus/escape behavior and narrow-screen controls follow the installed frontend-design, ui-ux-pro-max, implement-apple-web-ui and review-hig-compliance skills.

## Dataset UI parity ledger

| Existing capability | Status | Replacement / owner |
|---|---|---|
| Overview counts and review readiness | REPLACED | Global Learning |
| Collections / registered source groups | REPLACED | Learning Sources → canonical source Learning; internal grouping retained |
| Pending intake drafts | REPLACED | Saved drafts → explicit Library acquisition → source attachment/build; unverifiable relationships remain blocked |
| New Collection source acquisition/upload | REPLACED | Existing Library URL-first Add Source with secondary upload |
| Multiple reference URLs / uploads, metadata, partial build results | REPLACED | Source Learning intake; current builder/registry beneath |
| Source reference listing and detail | REPLACED | Learning References and canonical Short Detail |
| Training examples / recorded DNA / provenance | REPLACED | Learning Examples; supported facts with technical disclosure |
| Review, filtering, reasons/issues/notes/history | REPLACED | Existing VI Review/Short Detail plus Learning history |
| Compare, compatibility, decisions and append-only history | REPLACED | Existing source Compare plus Learning preferences |
| Performance read | REPLACED | Source/global Learning drill-down and Short Detail Performance |
| Protection visibility | REPLACED | Dataset Health, scoped to recorded snapshot coverage |
| Snapshot creation, verification, restore and Azure configuration | INFRASTRUCTURE ONLY | Existing backup tooling; relocation/access gate before hiding legacy navigation |
| Source/short alignment and model execution | INFRASTRUCTURE ONLY | Existing Dataset/Reverse Edit builders; no second engine |

No ordinary current capability is intentionally dropped or designated LEGACY ONLY. This is an implementation ledger, **not authorization to retire either shell**. Task 3 must validate legacy saved-draft handoff with browser fixtures, operators' backup access outside the retired shell, old-route redirects and real-data/browser parity. Unverifiable historical relationships cannot be forced through a retirement gate.

## Read-only real-data receipt

`source_identity_186ad3ede7866fa0`, 2979.021s (49:39): 3 registered shorts, 1 training example, 5 historical reviews, 1 preference, 0 performance records. Latest judgments: 1 Approved, 2 Rejected, 0 Needs Fix/Unreviewed. Both recuts retain three known-generation spans; baseline remains mapping unavailable. Historical DNA remains missing; this task does not backfill or rerun it.

Global scope contains one registered learning source plus two preexisting source intake drafts. The recorded restore-verified snapshot is `62986007afd990d2151dfe685b3eca6c2cb102885fa713725845e3249d2ebec6`; current human-label file does not match it. No current backup guarantee is inferred from that old restore receipt.

Validation uses isolated synthetic metadata/media, mocked downloader/probe/Reverse Edit and fixture browser POST responses. No real registry, media, jobs, catalog, reviews, preferences, examples or mappings are written; no real download, analysis, render or Azure upload is run.

Next task: **Analyzer + Dataset Legacy UI Retirement v1** (Task 3/3). Do not begin it as part of this slice.

## Implementation files

### Backend and Dataset infrastructure

- `pipeline/ideogen_pipeline/video_intelligence/learning.py`
- `pipeline/ideogen_pipeline/dataset_factory/reference_intake.py`
- `backend/video_intelligence_learning_api.py`
- `pipeline/ideogen_pipeline/dataset_factory/batches.py`
- `pipeline/ideogen_pipeline/dataset_factory/backup.py`
- `pipeline/ideogen_pipeline/video_intelligence/identity_index.py`
- `pipeline/ideogen_pipeline/video_intelligence/reference_shorts.py`
- `backend/video_intelligence_api.py`

### Frontend

- `app/src/components/VideoIntelligenceLearning.tsx`
- `app/src/components/VideoIntelligenceReferenceIntake.tsx`
- `app/src/components/VideoIntelligenceLearning.css`
- `app/src/api.ts`
- `app/src/types.ts`
- `app/src/components/VideoIntelligenceSource.tsx`
- `app/src/components/VideoIntelligenceShortDetail.tsx`
- `app/src/components/VideoIntelligenceCompare.tsx`
- `app/src/components/VideoIntelligenceLibrary.tsx`
- `app/src/components/RedesignedStudio.tsx`
- `app/src/components/VideoIntelligenceAddSource.tsx`
- `app/src/components/videoIntelligenceRoute.ts`

### Focused tests

- `pipeline/tests/test_video_intelligence_learning_v1.py`
- `app/tests/videoIntelligenceLearning.browser.mjs`
- `app/tests/videoIntelligenceRoutes.test.mjs`

### Documentation

- `docs/video_intelligence_learning_workspace_v1.md`
- `docs/ideogen_master_architecture_ux_convergence_v1.md`
- `docs/video_intelligence_review_compare_convergence_v1.md`

## Validation receipt

- Focused backend: 62 passed across Learning/intake, backup portability, batch builder, Short Detail, Review and Compare fixtures. No full suite.
- Routes: 5 passed, including source Learning and reload-safe saved-intake context.
- Browser: 4 focused regressions passed: real read-only navigation/history, 11-URL partial-failure fixture, 125-reference paging/cache, explicit saved-draft attachment/deep-link reload.
- Production build: TypeScript and Vite passed; the existing 500 kB chunk warning remains.
- UI review: frontend-design, ui-ux-pro-max and implement-apple-web-ui applied; review-hig-compliance reviewed hierarchy, native modal focus/Escape return, visible focus, narrow layouts, 44 px mobile controls, readable inputs and unknown/error states. No screen-reader audit or live-platform verification is claimed.
- Request receipt: one Learning request per visited section/page and one Dataset Health request despite revisits; terminal intake polling stopped. No playback-driven requests or analysis/download on navigation. Existing uncached Short Detail requests may repeat if navigation cancels the initial load; loaded evidence is cached.
- Safety: 17 protected Dataset file hashes and all 33 analysis-run rows matched the before snapshot. Creator/job/queue rows and intake/identity/registry hashes also matched. No real writes, media work, models or Azure operations.
- Task-scoped diff/whitespace checks are clean. Whole-tree `git diff --check` still flags preexisting CRLF whitespace in untouched `app/src/components/Studio.tsx`; it was left unchanged. Git index unchanged; nothing staged or committed.
- Required `graphify update .` completed using AST only. Its extractor reports partial parsing of the new TSX intake component; TypeScript production compilation succeeds. No semantic graph regeneration.

## Final retirement gates closed — 2026-10-11 (Sprint Task 3/3)

[Retirement receipt](video_intelligence_legacy_ui_retirement_v1.md) closes saved-draft/operator-access/route/browser gates. Verified compatible intake ownership opens source Learning with intake context. Unresolved/conflicting historical batches remain accessible at `#video-intelligence/intake/{batch_id}` using the existing Learning continuation dialog; no records are rewritten. The operator path is the existing Dataset Factory CLI for backup, verify-backup and restore, validated with a local portable fixture rather than cloud writes. Dataset Health remains informational.

All ordinary Dataset capabilities are REPLACED; registry/artifacts/Reverse Edit are INFRASTRUCTURE_ONLY; durability operations are OPERATOR_ONLY. Dataset sidebar/App shell mounts are retired, but DatasetExplorer code, write APIs, durable records, backups and snapshots remain. Real 49:39 source retains 3 shorts / 1 example / 5 reviews / 1 preference / 0 performance. No ordinary BLOCKING retirement gate remains. Future legacy file/API cleanup requires its own dependency gate; do not start it as part of retirement.
