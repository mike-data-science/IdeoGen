# Video Intelligence convergence audit v1

**Status:** proposed product and architecture path, 2026-10-08. This is a read-only audit against the [architecture freeze](ideogen_architecture_freeze_v1.md). No current route, job, dataset record, edit, or renderer behavior changes.

## Recommendation

Make **Video Intelligence** one workspace for acquiring and understanding media. Keep Dataset Factory as the durable learning store and keep normal Projects/Editor as the creation surface. Use one source identity to navigate from a creator catalog or pipeline job to source evidence, related shorts, reviews, comparisons, and learning records. Do not merge the underlying job database and append-only registry merely to remove two navigation entries.

```mermaid
flowchart LR
  U[URL, creator/channel, or local media] --> L[Library: source + related shorts]
  L --> A[Analyze: source runs + short evidence]
  A --> R[Review: verdicts + corrections]
  R --> C[Compare: same-source edits]
  C --> D[Learning records: Dataset Factory]
  A --> P[Create: Project / Clip Editor]
  P --> D
```

### Current product boundary

`App.tsx` uses an in-memory `View` union, not a URL router. Studio currently exposes separate **Analyzer** and **Dataset** entries. Analyzer has Videos, Creator sources, and Research queue. Dataset has Overview, Collections, Review, Comparisons, and Backups. Existing `/api/analyzer/*` and `/api/dataset/*` paths are distinct backend contracts; the proposed navigation does not imply changing either now. [App](../app/src/App.tsx), [Studio navigation](../app/src/components/RedesignedStudio.tsx), [Dataset workspace](../app/src/components/DatasetExplorer.tsx).

## 1. Existing Analyzer capability map

| Capability | Current implementation and evidence | Keep because |
|---|---|---|
| Completed job browser | `/api/analyzer/videos` lists completed **short-form** jobs only; `analyzer_summary` requires a valid ingest and, for clipping jobs, score checkpoint, and excludes sources over 180 seconds. Research jobs require source analysis. | Fast entry to existing source jobs, with job status and model provenance. The 180-second filter is a real library coverage limit. |
| Source inspection | `AnalyzerVideoDetail` plays the source and seeks transcript, speaker turns, scenes, OCR/layout, visual units, caption tracks, PANNs/audio curves, and story/semantic units. It labels observed source evidence separately from AI interpretation and generated camera/render outputs. | This is the richer **whole-source evidence** viewer; the separation of detection, interpretation, and execution is worth preserving. |
| Versioned analysis | `analysis_runs` records version/config/provenance and persists immutable `video_dna` per run; legacy checkpoints can still be normalized for display. Pilot QA corrections are displayed read-only. | Run history and detector uncertainty should survive a UI move. |
| Creative interpretation | Candidate cards show selected ranges, scores and interpretation; generated camera statistics, trajectories and render links are displayed separately. Research mode suppresses stale candidate/edit artifacts. | Useful bridge from source evidence to normal Projects, but scoring remains outside Dataset Factory. |
| Creator/channel research | YouTube @handle/channel metadata, Videos + Shorts tabs, video catalog, raw views/likes/comments, creator-relative strong/average/weak labels, manual labels, reference flags and selection. Catalog fetch uses flat playlist metadata, not media download. | The only existing creator collection workflow. Keep catalog selection distinct from a human verdict on an edited short. |
| Research queue | Selected creator videos become durable, deduplicated sequential research jobs through a laptop download worker. Research stages stop at ingest, ASR, diarization, events and source analysis; they do not score or render clips. | Reusable acquisition and whole-source analysis path. |

Sources: [Analyzer UI](../app/src/components/Analyzer.tsx), [Analyzer projection](../backend/analyzer_views.py), [Analyzer endpoints](../backend/server.py), [creator catalog](../pipeline/ideogen_pipeline/creator_sources.py), [research queue](../pipeline/ideogen_pipeline/research_queue.py), [analysis runs](../pipeline/ideogen_pipeline/analysis_runs.py).

## 2. Existing Dataset capability map

| Capability | Current implementation and evidence | Keep because |
|---|---|---|
| Collections | Wizard groups one source with any number of finished shorts; local source/short upload or existing source is supported. Source and short URLs can be saved as **references only**; Dataset does not download them. Optional ASR and local visual alignment are explicit. | This is the current source-to-many-shorts organization and competitor/human/IDEOGEN origin capture. |
| Short evidence | Side-by-side source/short players, trusted seek mapping, aligned spans, verified versus unresolved gaps, edit operations, story roles, visual/caption/audio DNA, synchronized moment inspector, raw performance. Missing evidence remains unknown. | Canonical **finished-short and source↔short** inspection, which Analyzer does not provide. |
| Review | Pending/needs-fix queue and short detail append `HumanLabelRecord` with status, tags and note. | Durable review labels without overwriting prior judgments. |
| Compare | Same-source A/B players and evidence table; known different stories are rejected. Preferences append A>B, B>A, tie or reject-both with tags. | Existing comparison/learning path; no fabricated quality score. |
| Learning and durability | Typed `TrainingExample`, source/short records, performance records, preference and human-edit contracts, hash-addressed assets, JSONL registry and object-store backup. Importers accept Reverse Edit or known generated EditTimeline evidence. | Durable infrastructure under the workspace, not a separate consumer product. |

The UI does **not** yet capture a `HumanEditLog`, ingest a URL as media, or automatically import every normal job. The Dataset build endpoint calls `build_batch` without `source_job_dir`, so its collection flow does not automatically attach a matching normal job's cached source analysis. It can still run Reverse Edit on local media and reuse its own cache. [Dataset UI](../app/src/components/DatasetExplorer.tsx), [wizard](../app/src/components/dataset/CollectionWizard.tsx), [evidence](../app/src/components/dataset/EvidenceWorkspace.tsx), [compare](../app/src/components/dataset/Comparison.tsx), [API](../backend/dataset_api.py), [batch builder](../pipeline/ideogen_pipeline/dataset_factory/batches.py), [registry](../pipeline/ideogen_pipeline/dataset_factory/registry.py), [importers](../pipeline/ideogen_pipeline/dataset_factory/importers.py).

Campaigns has a third, narrower short-URL analyzer: it can fetch metadata, download a short, inspect an opening frame/OCR and transcribe an audio hook, then deletes its work video. That result is useful campaign research, but is neither a durable short media record nor a source↔short alignment. Keep it separate until a verified media handoff exists. [Campaign short analyzer](../pipeline/ideogen_pipeline/campaigns/clip_analyzer.py).

## 3. Duplication and canonical owners

| User capability | Analyzer today | Dataset today | Recommended owner / convergence rule |
|---|---|---|---|
| Browse a source | Completed-job cards; creator catalog | Source/collection cards | **Shared Library projection** over both stores. Do not create a third source database. |
| Inspect source speech, story, visual, captions, audio | Full source `Video DNA` plus raw checkpoints | Limited source snippets/units when linked artifacts exist | **Analyzer analysis-run artifacts** own whole-source evidence; expose them in one Analyze view. Dataset keeps references, not a second normalization. |
| Inspect a finished short and its edit | Generated outputs/camera summary, no source↔short comparison | Reverse Edit or known-generation alignment, edit/visual/audio/caption DNA | **Dataset evidence workspace** owns short-to-source inspection. Link a generated short to its job/plan when verified. |
| Source media and URL identity | Job source/provenance, YouTube catalog IDs | Source/short ID and full media SHA-256 | **Shared identity resolver**: verified content hash is strongest; platform+external ID/URL only proposes a match until media is verified. Preserve both original IDs. |
| Analyze / acquire URL | Normal job URL flow and research queue; campaign clip flow is separate | URL references only | Reuse **job/worker acquisition** for source research; plan a separate consented short URL acquisition adapter. Never imply Dataset URL-only entries are analyzed. |
| Performance | Creator-relative labels and raw catalog fields | Raw short `PerformanceRecord` | Preserve catalog labels as **discovery metadata**; Dataset Factory owns time-stamped raw posted-short records. Do not equate a creator-relative label with review approval. |
| Human judgment | Read-only pilot QA; Project clip feedback writes campaign feedback | Append-only short labels and preferences | Dataset Factory owns future **Video Intelligence** labels/preferences. Keep existing campaign feedback and pilot QA intact, with explicit provenance if later imported. |
| Analysis progress | Job/research queue status | Batch/short build status | One UI status vocabulary with distinct job and batch IDs; do not merge the schedulers. |
| Create/edit | Analyzer only displays generated edit evidence | Dataset offers no Project/Editor handoff | **Projects/Clip Editor** remain the editing owner. Video Intelligence links to them by verified job/candidate/short identity. |
| Backup | Job checkpoint persistence | Hash-addressed registry snapshots | Dataset Factory remains durable learning/archive owner; normal job cache remains operational storage. |

This is partial functional overlap, not duplicate implementations of the same contract. In particular, source `Video DNA` and short `TrainingExample` represent different subjects and should not be flattened into one untyped JSON blob. [Video DNA normalization](../pipeline/ideogen_pipeline/video_dna.py), [Dataset contracts](../pipeline/ideogen_pipeline/dataset_factory/contracts.py).

## 4. Unified navigation and object model

**One top-level entry: Video Intelligence.** Inside it:

1. **Library** — sources, creator/channel collections, related shorts, statuses and verified identity links; primary add action accepts a source URL, short URL(s), a supported creator/channel, or a local file.
2. **Analyze** — source evidence and analysis runs; a selected short adds source↔short alignment, edit and presentation evidence. Keep detected, interpreted and generated evidence visibly distinct.
3. **Review** — pending, needs fix, approved and rejected shorts; append labels and, later, timestamped correction deltas.
4. **Compare** — A/B edits from one verified source and, when known, one story; raw performance is context, not a winner score.
5. **Learning** — dataset coverage, provenance, preference/human-edit records, unresolved evidence and backup/export readiness. This may be an advanced view; do not expose the label “Dataset Factory” to ordinary users.

**Source** is the media identity, not a project. **Creator collection** catalogs source candidates and their external IDs. **Collection** groups a source and its known shorts; it may be virtual for imported records. **AnalysisRun** versions whole-source observations and references a normal job. **Short** is a finished output with origin, media hash and optional posted URL. **TrainingExample** links one source and one short with evidenced edit decisions. **Project/Clip** is a creative work item; it may reference the same source or short without changing Dataset record identity. Keep job ID, source ID, creator video ID, short ID, candidate ID and media hash as separate fields joined through provenance; never synthesize an equality between them.

## 5. Acquisition and analysis flow

| Entry | Current state | Proposed unified behavior, after verification |
|---|---|---|
| Source URL | `POST /api/jobs` accepts URLs; YouTube URLs are routed to the laptop worker, other URLs to generic yt-dlp ingest. | Create/locate a source Library item, then choose **Analyze source** (research stages) or **Create clips** (normal stages). Show download and analysis separately. |
| Many short URLs | Dataset saves references; Campaigns has a separate clip-URL analyze flow. No Dataset bulk URL download. | Attach many short references to one source, acquire each with a supported adapter, verify its source match, then run Reverse Edit. Failed/unmatched references stay visible and out of strong training labels. |
| Creator/channel username | Analyzer supports YouTube handles/channel URLs only, metadata-first; user selects catalog videos for research queue. | Treat creator as a Library collection; retain metadata-only preview, explicit selection and deduped worker queue. No automatic download of an entire channel. |
| YouTube / TikTok / Instagram | YouTube creator catalog is implemented. Generic individual URL ingestion uses yt-dlp but platform success depends on downloader/worker conditions. There is no creator catalog for TikTok or Instagram here. | Add platform-specific URL validation/capability indicators; do not promise channel discovery or media availability where unimplemented. |
| Local upload | Normal job and Dataset collection uploads both exist. | Keep as a secondary acquisition path; once bytes are hashed, present the same Library and analysis flow. |

**Job flow:** creator selection or source URL → download/upload → `job_mode=research` for whole-source ingest/ASR/diarization/events/source analysis → versioned Video DNA → Analyze. Normal clipping jobs additionally run candidate construction, safety/compression/scoring, camera and render, then Projects/Editor. **Short flow:** local/acquired finished short plus verified source → Reverse Edit/validated gaps or known-generation EditTimeline → `TrainingExample` → Analyze/Review/Compare. Do not rerun expensive source analysis merely to connect the two flows. [normal and research stage lists](../backend/server.py), [Reverse Edit importer](../pipeline/ideogen_pipeline/dataset_factory/importers.py).

## 6. Review, compare, learning, and create handoff

Source/short evidence should open the existing Review queue with exact media and evidence IDs. A verdict appends a label; a human edit later records `AI plan → operation delta → final plan` alongside, rather than rewriting the source analysis. Compare only verified same-source shorts and respect known story mismatch. Keep raw performance snapshots and creator-relative catalog labels distinct.

From **Home/Project**, “Inspect evidence” should open the linked source and generated short in Video Intelligence. From **Analyze**, “Create clips” should hand a selected source to the existing Project flow; “Edit this short” should open an existing project clip only when the job/clip mapping is known. The current `App.tsx` handoff is one-way within Project/Clip Details/Clip Editor and has no Dataset/Analyzer identity link. Project clip approval currently writes campaign feedback, whereas Dataset review writes a different append-only label; neither should be silently mapped to the other. Existing Editor changes are saved as clip edits, not Dataset `HumanEditLog` records. [Project flow](../app/src/App.tsx), [Clip Details](../app/src/components/ClipDetails.tsx), [Clip Editor](../app/src/components/ClipEditor.tsx), [feedback endpoint](../backend/server.py).

Under the architecture freeze, source observations map toward **EvidenceTimeline**; short alignment and edit operations map toward **EditPlan/EditTimeline** only with explicit provenance. A future **CompositionGraph** consumes approved presentation intent downstream. The unified workspace is a viewer and correction entry point, not a second planner or renderer. Keep Clip Selection scoring and Retention Planner edit construction separate.

## 7. Migration boundary and compatibility

**Eventually consolidate UI:** the two Studio sidebar entries, Analyzer's separate shell, and Dataset's separate shell; source cards and source-evidence panels; two notions of review entry. **Potential API aliases later:** `/api/analyzer/videos*`, `/api/analyzer/sources*`, `/api/analyzer/research-queue*`, and `/api/dataset/home|batches|shorts|reviews|preferences`. These are *candidates for a read-only facade or later deprecation*, not removal instructions.

**Do not migrate now:** `analysis_runs`/Video DNA artifacts, creator catalog and queue tables, normal job checkpoints, Dataset Factory JSONL/hash registry, Reverse Edit, campaign analytics/clip analysis, project clip feedback, Clip Editor state, ASR/source analysis, ScoreStage, EditTimeline, renderer or current routes. Preserve old IDs, URL deep links if introduced later, and historical labels. A UI rename must not silently reinterpret creator-relative performance as posted-short performance, candidate score as training preference, or pilot QA as a review decision.

## 8. Smallest safe implementation sequence

1. **Read-only identity bridge:** add an opt-in projection of existing jobs, creator catalog rows and Dataset sources/shorts. Link only verified SHA-256 media or explicit existing provenance; mark URL/external-ID matches as candidates. Test long sources and duplicate URLs. No registry mutation or UI switch.
2. **Unified Library shell:** one Video Intelligence entry with source, creator and collection cards using the bridge. Keep old Analyzer/Dataset views reachable while navigation is evaluated.
3. **Single Analyze detail:** compose the existing Analyzer source panels and Dataset short inspector around one selected source/short, preserving their distinct evidence contracts and uncertainty states.
4. **Review and Compare entry:** reuse Dataset append endpoints and same-source guard; add explicit project feedback provenance before any cross-surface display of verdicts. Keep campaign feedback write behavior unchanged.
5. **Acquisition and learning handoff:** route supported URL/source/short imports through existing workers and Dataset importers with capability checks; then add editor operation logging to `HumanEditLog` as a separate, reviewed task. Expose backup/export in Learning or operator settings, not as a mandatory consumer step.

No fixed portfolio size or single edit style is assumed: one source may have any number of viable stories and multiple supported short variants.

## 9. UX risks and unresolved decisions

- Analyzer's 180-second list filter hides many long source/research jobs even when their artifacts exist. A unified Library must not inherit that filter by accident.
- URL-only Dataset entries look collectible but cannot be analyzed. Acquisition state must distinguish reference, queued, downloaded, analyzed and failed.
- The Dataset wizard can create a new `source_id` for bytes already present in a normal job; naive URL/title matching would duplicate or misattach evidence. Decide identity after verified media hash or explicit provenance.
- Source Video DNA, short TrainingExample, normal candidate score, creator-relative label, campaign clip feedback and Dataset human review have different meanings. The UI must label each provenance and uncertainty state.
- Current Dataset comparison allows same-source shorts when one or both story IDs are unknown; retain that limitation visibly rather than claiming same-story certainty.
- Local media cache and remote backup have different availability. Restored metadata alone may not make a video playable until its hash-addressed asset is restored.
- Decide whether Learning is a main tab or an advanced panel after user testing; backup is likely operator-facing.
- Decide how a normal job becomes a Dataset source/short without duplicating media or mutating imported historical examples; the existing `import_generated_job` helper is explicit, not automatic.
- Decide platform coverage and download/rights policy for TikTok/Instagram and many short URLs before promising one-click acquisition.
- Decide whether future editor corrections can be logged at operation level without changing existing Clip Editor save semantics.

**First implementation task:** build and test the read-only identity bridge. It is the smallest shared layer needed before changing navigation, analysis views or acquisition behavior.
