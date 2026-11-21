# Video Intelligence — Analyzer parity audit v1

**2026-10-09 · Read-only audit and proposed architecture.** No migration, behavior, data, analysis, or media changes. This document complements the [Review + Compare convergence audit](video_intelligence_review_compare_convergence_v1.md). No old Analyzer entry is ready for removal as a complete product surface.

## 1. Conclusion and scope

Preserve **creator/catalog discovery, explicit source selection, acquisition/research infrastructure, cached evidence, provenance and run history**. Present them through one Video Intelligence workspace using SourceIdentity links. Retire redundant Analyzer screens only after these capabilities and failure paths are reachable there.

Current Video Intelligence replaces much of single-source inspection, not creator research. It does not yet expose all structured Video DNA, run/version information, or catalog operations. Clipping candidate scores, generated-edit diagnostics and pilot labels must not be promoted into whole-source perception evidence.

Disposition vocabulary: **KEEP** useful contract/capability; **MERGE** use existing implementation behind unified UI; **REPLACE** presentation/projection needs replacement; **DEPRECATE** retire after parity; **INTERNAL_ONLY** retain infrastructure/debug function; **UNKNOWN** semantics or capability cannot be established from current contracts.

## 2. Inventory: frontend, API, storage and execution

### User surfaces

[Analyzer.tsx](../app/src/components/Analyzer.tsx) defines `AnalyzerVideos`, `CreatorSources`, `CreatorSourceDetail`, `ResearchQueue`, `AnalyzerVideoDetail` and their separate AnalyzerShell. [App.tsx](../app/src/App.tsx) switches local view state among `analyzer`, `analyzer-detail`, `analyzer-sources`, `analyzer-source-detail`, `analyzer-research-queue`; job/creator IDs are held in state. These are not shareable hash routes. Video Intelligence uses hash routes and still links real creator references back into the legacy creator detail.

| Capability | Actual behavior | Disposition |
|---|---|---|
| Analyzer landing | Lists completed short-form analysis, fetch once on mount; original source thumbnails/metadata and counts. No creator discovery from an individual video URL here. | MERGE into Library, DEPRECATE duplicate shell after parity. |
| Creator lookup | YouTube handle/channel lookup, metadata refresh, persistent creator list. | KEEP backend, MERGE into Discover. |
| Catalog | Profile/subscribers; video rows; views/likes/comments/duration/date; reference flags, manual performance labels and analysis state. | KEEP fields, REPLACE dense bespoke UI. |
| Sorting/filtering | Client sorts views descending or newest; filters All, reference/editing-reference, analyzed/not analyzed, performance label. Server catalog defaults views descending, date descending. | KEEP supported filters, extend only where real fields exist. |
| Multi-selection | Persistent selected_for_analysis and reason; Select all visible, Clear, Auto-select sample, Queue selected. | KEEP selection semantics, REPLACE coupled add/download/analyze affordance. |
| Research queue | Lists durable queue, polls every 5 seconds even when idle; failed-only Retry, completed-only Open analysis. | MERGE compact activity/status into Discover; INTERNAL_ONLY claim details. |
| Detail | Source player/metadata, source timeline, transcript/layout/OCR/audio, semantic/visual/text/audio DNA sections, candidate interpretations, generated edits, pilot QA. | MERGE evidence, DEPRECATE repeated presentation; route creation/QA data to proper owners. |
| Candidate/score/render diagnostics | Clipping mode only; research deliberately hides old candidate/score/camera/render outputs even if on disk. | INTERNAL_ONLY or Create/Project handoff; should not migrate into source evidence. |
| Entire-channel download | Not an automatic lookup behavior; only selected videos queued. | KEEP explicit selection boundary. |
| Niche/saved-search discovery | No implemented niche search, cross-platform discovery or related-short finder in these components. | UNKNOWN current support; intentionally future, not parity claims. |

### Existing public endpoints

All are implemented in [backend/server.py](../backend/server.py), called by [api.ts](../app/src/api.ts):

| Method / route | Responsibility |
|---|---|
| GET `/api/analyzer/videos` | Up to 500 jobs normalized by analyzer_summary, then filtered. |
| GET `/api/analyzer/videos/{job_id}` | Legacy cached detail plus pilot_qa_labels; inherits short-form filter. |
| GET / POST `/api/analyzer/sources` | List creators / fetch and upsert one creator catalog. |
| GET `/api/analyzer/sources/{creator_id}` | Stored profile, videos and selection summary. |
| POST `/api/analyzer/sources/{creator_id}/refresh` | Explicit public metadata refetch. |
| PUT `/api/analyzer/source-videos/{video_id}/performance` | Mutable manual creator-relative performance label. |
| PUT `/api/analyzer/source-videos/{video_id}/references` | Mutable reference/editing-reference flags. |
| PUT `/api/analyzer/sources/{creator_id}/selection` | Select/deselect video IDs with validated selection reason. |
| POST `/api/analyzer/sources/{creator_id}/selection/clear` | Clear selection. |
| POST `/api/analyzer/sources/{creator_id}/selection/auto` | Creator-relative sample, preserves manual selections. |
| POST `/api/analyzer/sources/{creator_id}/research-queue` | Queue selected sources, deduplicate active/completed, report failures. |
| GET `/api/analyzer/research-queue` | Current durable queue items, default limit 200. |
| POST `/api/analyzer/research-queue/{item_id}/retry` | Failed-only retry/resume of same job. |

Internal worker endpoints also exist: GET `/api/worker/jobs`, POST `/api/worker/research/{item_id}/status`, POST `/api/worker/source/{job_id}/status`, POST `/api/worker/upload-source/{job_id}`, POST `/api/worker/upload-research/{item_id}`. Keep these execution interfaces separate from future Library/Discover UI; do not expose claim tokens as normal metadata.

Contracts: `AnalyzerVideoSummary`, `AnalyzerVideoDetail`, `CreatorSource`, `CreatorSourceDetail`, `CreatorSourceVideo`, `ResearchQueueItem` in [types.ts](../app/src/types.ts); backend projections in [analyzer_views.py](../backend/analyzer_views.py). Canonical store is job SQLite via [queue.py](../pipeline/ideogen_pipeline/jobs/queue.py), with creator_sources/creator_videos, research_queue_items, analysis_runs, stage_runs and job artifact directories. Creator flags/manual classifications are mutable catalog state, not Dataset HumanLabels or preferences.

## 3. Current user flows

1. **Creator → catalog → selected sources → analyze.** Add handle/channel URL; metadata lookup/upsert only. Inspect and sort Videos/Shorts catalog, select individual/all-visible/sample; Queue selected creates `job_mode=research` URL jobs. Laptop worker acquires/uploads source; server runs research stages. Queue opens the legacy job detail on completion, which can still reject long-form jobs.
2. **Known URL/source → acquisition → analyze.** Legacy Analyzer has no dedicated single-video intake form. Normal `POST /api/jobs` defaults to clipping and may download via laptop for YouTube; it is **not** a safe replacement for analysis-only intake. Current VI Add Source already provides URL preview/download/probe/hash/Library record, followed by explicit Analyze source. Preserve that separation from Create.
3. **Existing job → inspect.** AnalyzerVideos lists done jobs with ingest plus source_analysis for research or score for clipping; opens by job_id. Legacy detail cannot inspect incomplete jobs or >180-second jobs. VI opens a source identity directly, exposes cached evidence without the duration filter and can show partial/error states.
4. **Background research.** Queue selected snapshots catalog provenance, skips active/completed items and asks user to retry failed items. Worker claims queued download, uploads, heavy research runs sequentially. UI polls; server startup recovery resumes/reclassifies interrupted research. Keep this flow, present human-friendly activity and source handoffs.

Useful: all four intents, but known-source intake should stay in VI; catalog discovery is the primary missing UI capability. No analysis was invoked to reconstruct these flows.

## 4. Creator/channel infrastructure and future platform boundary

[creator_sources.py](../pipeline/ideogen_pipeline/creator_sources.py) accepts YouTube `@handle`, bare handle, `/channel/`, `/c/`, `/user/` channel URLs; rejects individual `/watch`, `/shorts`, `/embed`, `/playlist` input. It fetches `/videos` and `/shorts` independently through the existing yt-dlp wrapper using flat public metadata, treats absent tabs as normal, and deduplicates entries by platform video ID. Refresh upserts stored rows and retains richer cross-tab metadata; lookup does not acquire video bytes. Errors remain explicit; no guaranteed metadata completeness.

Reusable fields:

- Creator: integer catalog ID, platform, external_creator_id, handle, display_name, channel URL, thumbnail, subscribers, first_seen_at/last_refreshed_at, video_count.
- Video: integer catalog ID, external_video_id, creator_source_id, canonical URL, title, published_at, duration_sec, views/likes/comments, thumbnail, tab_origin/content_type, metadata refresh time; selections/reference flags and linked job/queue state.
- Backend creator listing/detail/refresh, selection and provenance are reusable. `_existing_job_for_video` links URL jobs by exact extracted YouTube ID; that is a catalog association, not byte-identical media proof.

**Ranking is performance context, not quality:** `_classification` excludes uploads younger than 7 days; uses views/day when date is known, raw views otherwise; fewer than five candidates means unclassified. Creator median defines strong ≥1.75×, weak ≤.55×, else average. Mixed metric/date coverage is a limitation. Manual label overrides derived label. UI offers only views/recency sorting, not engagement/duration/platform sorting today. Likes/comments exist where available but no general engagement ranking is implemented.

`auto_select_sample` currently targets **5 strong / 3 average / 3 weak**, ranked by views, preserving manual/reference selections and replacing only its own prior choices. This is a research sampling heuristic, **not a shorts portfolio rule**. Keep it optional/advanced with its limits stated; future collection/output counts must be dynamic and must not inherit these quotas.

**Recommendation: Library → Discover**, a contextual subview, separate from URL-first Add Source. Discover → Creators → Creator catalog. Add Source remains the fast known-video path. A Creator shortcut may lead to Discover, not add channel URLs to the individual-video downloader.

Future platform adapter contract should retain platform+external creator/video IDs, canonical URL, optional metrics with refresh time, content type, unknowns and capability flags (catalog lookup, metadata refresh, source download). Wrap the existing YouTube implementation first. TikTok/Instagram are future adapters, not silently routed through YouTube normalization; individual URL acquisition support does not imply channel catalog support. Related top-performing short discovery remains future and requires explicit source-match evidence.

## 5. Source-analysis parity matrix

[VI evidence endpoints](../backend/video_intelligence_api.py) read linked cached artifacts and Dataset references. Parent [Source Workspace](../app/src/components/VideoIntelligenceSource.tsx) owns resource caching; [Analyze](../app/src/components/VideoIntelligenceAnalyze.tsx) uses one viewer/timeline/selected evidence inspector. Status availability is reconciled against the readers. The table distinguishes actual field coverage from whether an algorithm exists.

| Evidence / metadata | Current VI parity | Remaining scope / recommendation |
|---|---|---|
| Title/creator/platform/URL/duration/media | Already, with missing-value fallbacks | Resolution/probe details and complete catalog context only partial. Keep metadata provenance. |
| Transcript/ASR language/speaker text | Already | Cached wording/search/speaker filter/seek. Do not duplicate raw transcript UI. |
| Diarization / speaker turns | Partially | Transcript labels and Audio Speakers exposed; full run/model provenance and speaker-structure summary not surfaced. |
| Story segments/semantic units | Already for cached supported fields | Grouped story/unit views, roles/confidence/method; preserve unknowns. |
| Hooks | Partially | Story endpoint exposes cached hooks; no dedicated rich hook-summary parity. Source OCR title hooks are a different concept. |
| Payoff relationships | Partially | Endpoint returns setup/payoff relationships; current Story view primarily units/segments, not complete relationship inspection. |
| Visual observations | Partially | Categories/time/confidence/method; not all structured entity/environment/action/ratio summaries. |
| Camera/framing | Partially | Source layout/reframes exposed. Generated camera trajectories are editorial output, not source perception; keep in short/project detail. |
| OCR/text | Partially | Cached text tracks in Graphics/Text; not full raw-to-block/title/caption-style/source-layout provenance. |
| Source editing signals | Partially | Cuts/shots/transitions/reframes/zoom observations; richer pattern interrupts, cross-modal relationships, metrics/limitations not fully shown. |
| Audio events | Already for populated cached event groups | Measured signal / detector output / interpreted label remain separate. |
| Music | Partially | Cached presence/segments; richer metrics/relationships and capability limits not fully displayed. Unknown is not absence. |
| SFX | Partially | Cached labels; no exhaustive detection claim, no synthesis/insertion. |
| Pauses / speakers | Already for supported timed events | Optional speaker structure/capability summaries can stay compact. |
| Dynamics | Partially | Measurements/peaks/change observations and curve summaries; legacy full RMS/flux/arousal curves/metrics not equivalent. |
| Whole-source Video DNA | Missing as unified summary | Preserve internal structured contract; expose compact source summary, not another giant page. |
| Source-level editing/structural signals | Partially | Cadence/ratios/relationships only when recorded and labeled derived; no quality claim. |
| Candidate scores/model candidate summary | Should not migrate | Belong to Create/Project; not source-level evidence or a source quality score. |
| Performance/manual catalog labels | Partially | Some catalog metadata/links, not full creator-relative classification UI. Keep separate from evidence and judgment. |
| Analysis provenance | Partially | Panel artifact/job/method and status profile; no unified component/version history. |
| Analysis version / run history | Missing user-facing parity | Library latest_run subset exists; no history selector/staleness contract. |
| Run status | Partially | Live profile stage/error and evidence availability; no full queue/run timeline. |
| Retry/error | Partially | Owned VI jobs can resume, legacy incomplete jobs return conflict; failed research retry remains legacy. |
| Pilot QA labels/human corrections | Should not migrate into evidence | Preserve data, hand off to appropriate Review/Learning projection; not model ground truth. |

These statuses do not mean every source has each artifact. No fields may become Available merely because a path/ref exists without successful reading.

## 6. What Video DNA means; product decision

[video_dna.py](../pipeline/ideogen_pipeline/video_dna.py) normalizes **Video DNA schema v2**, not a new detector. Inputs are source metadata, ASR, speakers/scenes, source_analysis, audio, catalog performance, provenance and pilot corrections. `feature` wraps value/source/status/confidence/evidence/model_or_detector. Sections: source, provenance, speech_story, text_system, layout, visual, source_editing, audio, performance, uncertainty, human_corrections.

- Raw detector observations: ASR/diarization, scenes, OCR tracks/raw visual/audio observations, model outputs. Detector output is evidence, not infallible truth.
- Measured signal: media probe/canvas geometry, RMS/flux and recorded timing/counts; geometric interpretations can still be heuristic.
- Derived/interpreted: story roles/hooks/payoffs, speech signals, visual unit/B-roll/entity/action summaries, text blocks/caption style/emphasis, likely reframe/zoom/transition/pattern-interrupt classifications, music/SFX groupings and cross-modal relations.
- Separate contextual data: creator performance metrics/derived or manual classifications; human corrections. They must not be flattened into perception or automatically treated as preferences.
- Capability/uncertainty: status and limitations explicitly describe sparse/experimental/limited support. No perfect object/action/B-roll/SFX/speed-change capability implied.

Source producers remain [SourceAnalysisStage](../pipeline/ideogen_pipeline/source_analysis/stage.py), [story.py](../pipeline/ideogen_pipeline/source_analysis/story.py), [visual.py](../pipeline/ideogen_pipeline/source_analysis/visual.py), [editing.py](../pipeline/ideogen_pipeline/source_analysis/editing.py), [captions.py](../pipeline/ideogen_pipeline/source_analysis/captions.py) and [audio intelligence](../pipeline/ideogen_pipeline/events/intelligence.py). Artifacts read by legacy detail: ingest, asr, diarize, events, curves, scenes, source_analysis; clipping-only candidates/score/semantic_compression/camera/render remain separate.

Legacy `_source_analysis_view` can reconstruct **derived** OCR tracks/blocks/title classifications, missing caption-system interpretation, and missing audio intelligence on GET from existing detector data/curves. It does not rerun media models, but the GET representation is not always a byte-for-byte persisted interpretation. `analyzer_detail` prefers compatible persisted DNA, otherwise normalizes a fallback. A migration must label derived-on-read normalization/method and avoid silently assigning it the original run's version. Current VI readers primarily project cached artifacts directly.

**Choose B: compact Source summary**, with DNA remaining the internal structured envelope. Put profile/evidence coverage and a few supported structural facts in Source Overview/Analyze metadata; detailed fields stay in existing inspectors. No additional “Video DNA” mega-panel or second evidence timeline. Retain the term in technical/export context if useful, and retain full fields for future learning/export without implying DNA is pure perception.

## 7. Analysis runs, versioning and user-facing status

[analysis_runs.py](../pipeline/ideogen_pipeline/analysis_runs.py) stores UUID run_id, job_id, optional creator_video_id, source_identity string, analyzer_version **2.3.0**, DNA schema **2**, pipeline_version **0.1.0**, truncated config fingerprint, component provenance, started/completed/created time, status/error and artifact_path. Its source_identity is platform:id/URL, **not** a SourceIdentity Bridge identity_id.

Each `create_analysis_run` creates a new row even for the same job. Completion writes `analysis_runs/{run_id}.video_dna.json` once, refusing overwrite; SQL run status is updated. Failures/unavailable have no completed DNA artifact. Job checkpoints are separately reused/updated; they are not immutable copies per run. Latest run is selected by creation time; that can be failed/running/unavailable, not the latest successful evidence. Legacy fallback `legacy-{job.id}` is a read-only synthesized descriptor, not a real recorded run. Public run projection does not expose all component provenance.

Two concrete gaps:

1. Legacy `_run_job` serializes DNA through `analyzer_detail`; its >180s/completion filter can mark a successfully analyzed long source's run unavailable.
2. VI `_run_library_analysis` directly calls `queue.run_stages` and checks compatible outputs; it does **not** call create/complete_analysis_run. Thus new VI evidence can exist without an immutable DNA run record. No version history should be invented from job completion.

Propose read-only **AnalysisRunProjection** over existing rows, stage_runs, artifacts and SourceIdentity links: latest attempt, latest usable evidence descriptor, analyzed_at with provenance, observed version/component/config metadata, stage failure, readable evidence coverage, capability limitations. Preserve explicit job/run IDs in expandable technical details. Do not claim all checkpoint data belongs to the selected old run if checkpoints were later replaced; use immutable DNA snapshot when available, otherwise say “current cached job evidence.” Source header: “Analyzed [date] · profile/version [when known]”; older-run option only when readable recorded outputs exist.

| Proposed user status | Evidence-grounded rule |
|---|---|
| Not analyzed | No required readable evidence or active/failed attempt; missing state cannot safely establish this → Unknown. |
| Queued / Downloading | Actual research/acquisition state, not a fake ASR percentage. Uploaded/waiting is queued for analysis. |
| Transcribing | Running `asr`; diarize can read “Identifying speakers.” |
| Analyzing audio | Running `events`. |
| Analyzing story / visuals | Current `source_analysis` stage does both; show combined wording unless artifact/substage progress records a real distinction. |
| Complete | Required analysis profile outputs readable; not all optional capabilities present. |
| Partial | Some usable evidence; required outputs missing/optional capability shortfalls explained. If attempt failed, keep Failed alongside retained evidence. |
| Failed | Recorded failed/interrupted attempt; show safe error, preserve partial evidence and last usable version. |
| Stale | Independent freshness badge only when known input/config/schema/version mismatch is recorded and a policy supports it. Age/newer attempt alone is not staleness. Unknown version → freshness unknown. |

Current profile [analysis.py](../pipeline/ideogen_pipeline/video_intelligence/analysis.py) is `video_intelligence_analysis_v1`: ingest, asr, diarize, events, source_analysis. Compatible completion requires ingest/transcript/diarization/source_analysis; story/visual/audio may still be partial. No duration gate. Retry reuses stage checkpoints when schema and `artifacts_ok` pass via queue.run_stages. There is no general user-selectable “rerun missing stages” or “force new version” API; do not promise these controls. VI reuses compatible linked evidence, resumes its own incomplete jobs, rejects foreign incomplete linked jobs rather than duplicating them. Owned pending/running jobs with no in-process owner are shown interrupted. Silent videos are an actual dialogue-profile limitation.

## 8. Long-form: exact issue and deprecation boundary

- [analyzer_views.py](../backend/analyzer_views.py): `SHORT_FORM_MAX_SECONDS = 180.0`; `analyzer_summary` rejects missing/non-numeric duration or duration >180, also requires done + ingest + mode-specific completion artifact.
- `analyzer_detail` first calls analyzer_summary, so **both list and direct detail** are affected. `/api/analyzer/videos` and `/api/analyzer/videos/{job_id}` therefore hide/reject long-form; completed Research Queue Open analysis can fail too.
- Original short-form scope is explicit in comments/docstrings and landing copy (“completed Shorts”). The exact historical product rationale is not otherwise established by this audit.
- This is not a research-stage computation limit. ASR/events/source_analysis run through research profile on long media. SourceAnalysisStage samples at 1s nominal cadence with **MAX_SAMPLES=64**, so coverage is sparse on long sources; detector completeness must not be inferred.
- `_run_job` reuses this projection for run persistence, causing the DNA availability gap described above. Thus the filter is presentation-originated but has a persistence consequence.
- VI Library/Source evidence readers already bypass it and include the ~49:39 source; `legacy_analyzer_hidden` is technical compatibility metadata, not a reason to hide it.

Future narrow fix: separate duration-independent cached analysis/DNA normalization from legacy short-form list projection, then use that for run persistence. Keep old endpoints unchanged until compatibility/parity decisions permit retirement. Do not remove the filter or regenerate older DNA in this audit. Existing readable evidence does not require detector reruns to remain accessible.

## 9. Research queue and limits

[research_queue.py](../pipeline/ideogen_pipeline/research_queue.py) persists queued → claimed_by_worker → downloading/uploading → uploaded/waiting_for_analysis → analyzing → completed/failed; cancelled is a declared state but no cancel action is surfaced here. Claim tokens/one-hour leases protect ownership; expired download claims requeue. Heavy analysis reserves at most one analyzing research item. Startup recovery checks interrupted analyses and preserves durable queue/job references.

Queue selected skips active/completed or already-done linked jobs and reports existing failed items for explicit retry. Completion-based dedupe can skip a job with incomplete useful evidence: future UI must distinguish job done from readable profile completeness rather than silently requeueing. Failed-only retry checks local `media.mkv`: resume analysis if uploaded, else requeue download, resetting ownership/error state while preserving checkpoints. Creator status/reference/catalog relationships survive.

Worker infrastructure and queue storage: **INTERNAL_ONLY**. User-facing selection, progress, safe errors, Retry/Open source: **KEEP/MERGE**. Replace permanently polling idle queue with current-work polling when eventually migrating; do not alter it now. No queue internals should become a new primary Video Intelligence page.

Limits to document, not turn into portfolio assumptions: list projection 500 recent jobs; Research Queue list default 200; creator catalog loaded/rendered as a whole (no UI pagination); 64 sparse source samples; optional 5/3/3 research sample. No fixed number of generated shorts follows from any of these. Future Discover needs paged catalogs/selection without losing stored selections. Download infrastructure depends on laptop worker availability for legacy research; VI direct acquisition is a different supported path. Authentication/platform outages remain acquisition failures, not “analyzed.”

## 10. Unified insertion points and Discover IA

| Existing surface | Analyzer convergence insertion |
|---|---|
| Library | Compact Discover entry; creator collections, bulk metadata-only Add to Library and explicit optional download/Analyze. Current Add Source stays URL-first. |
| Discover → Creator | Profile, catalog, metrics/date/type/duration filters, persistent multi-selection and metadata refresh. Not a separate Analyzer shell. |
| Source Overview | Probe/context metadata, real creator link, current attempt vs usable evidence, analyzed time/version/coverage summary. |
| Analyze | Existing timeline/inspector; missing DNA field coverage added through narrow projections inside relevant inspectors, no new stacked evidence panels. |
| Shorts | Existing generated/reference mappings; future related-short discovery only after source-match evidence exists. |
| Learning | Explicit exported evidence/provenance and existing Dataset links; catalog manual labels are not silently converted to human preferences. |
| Source activity | Compact download/research/run progress and supported Retry action, with advanced diagnostics collapsed. |

Textual wireframe using frontend-design, implement-apple-web-ui and ui-ux-pro-max guidance:

```text
LIBRARY                                      [Add source] [Discover]
Discover / Creators                  [Creator handle or channel URL] [Look up]
Profile · platform · refresh time              [Refresh metadata]
Catalog: [Search] [Views / Newest] [Type] [Analysis]  (future duration/metrics filters)
Checkbox  Thumbnail  Title · date · duration · views · truthful availability
N selected       [Add to Library] [Download selected] [Analyze when media ready]
Activity ▸  queued / downloading / analyzing / failed  [Open source / Retry]
```

Actions must be explicit alternatives, not an implicit chain that downloads/analyzes everything on lookup. Add metadata-only sources should reuse creator records/index projection, not manufacture media availability. Show Already in Library for verified links; probable links remain separate with explanation. No fake Top quality badges; views/manual labels are catalog context. No saved searches/niche engine now.

Reuse neutral system tokens, thumbnail-first rows, bounded viewer, small badges and compact controls. Keyboard selection/focus, descriptive action labels, progress/error announcements, no hover-only essential controls, ≥44px touch targets. Medium widths wrap controls; wide desktops use a table-like catalog without giant cards. Source/creator back navigation restores filters/selection/scroll; deep links should use identity/creator context, not local-only App view state.

## 11. Analyzer deprecation matrix

| Old capability | Current VI equivalent | Missing functionality / migration required | Backend reusable? | Ready to remove? |
|---|---|---|---|---|
| Analyzer landing | Library | Resolve all legitimate job-only sources, evidence/run states and archived visibility; redirect with stable identity. | Yes, projection inputs | No |
| Creator search | None; legacy link | Creator Catalog Projection + Discover entry. | Yes, YouTube adapter | No |
| Creator catalog | Some linked catalog metadata | Profile/catalog, filters, refresh, multi-selection/reference flags. | Yes | No |
| Video ranking | No full catalog UI | Views/recency sorting, disclosed derived/manual labels; metric coverage. | Yes, classify as context | No |
| Source download | Library URL acquisition | Research-worker and bulk-source acquisition handoffs/status. | Yes, existing adapters | No |
| Source ingest | Add Source URL/upload | Catalog-to-Library registration and explicit durable source link. | Yes | No |
| Analysis status | Source status/profile | Queue phases, attempt versus usable evidence, component/run metadata. | Yes | No |
| Analysis details | Analyze + Short Detail | Remaining DNA coverage/limitations, corrected provenance; direct long-form detail. | Yes, cached readers | No |
| Video DNA | Partial individual evidence | Compact summary plus recorded run access, preserve full structured contract. | Yes, normalizer | No |
| Transcript | Transcript inspector | Model/version provenance and compatibility coverage validation. | Yes | Replacement present; no isolated removal yet |
| Story | Story inspector | Payoff relationship/hook/structural summary coverage. | Yes | No |
| Visual | Visual inspector | Structured entity/layout/OCR/caption/source-edit context; sparse limits. | Yes | No |
| Audio | Audio inspector | Full dynamics/metrics/cross-modal/capability provenance. | Yes | No |
| Metadata | Source Overview/header | Probe/canonical catalog details, freshness/provenance. | Yes | No |
| Long-form handling | VI includes >180s | Decouple DNA persistence from legacy filter; validate old-queue navigation. | Yes | No |
| Queue/research | Legacy only | Compact discovery activity/retry/source handoff; preserve worker contracts. | Yes | No |
| Retry | VI owned-job resume | Foreign research retry and clear unsupported-force-rerun semantics. | Yes | No |
| Result navigation | Source identity hash route | Creator/queue/job-to-identity links, reload/back state and multiple-run selection. | Yes | No |

Eventually remove AnalyzerShell, duplicate list/detail/creator/queue presentation and sidebar entry. Keep job execution, creator/catalog tables, research queue, stage artifacts, analysis_runs, DNA normalization, API compatibility and Creator reference flags. Candidate/render/QA diagnostics may move to their proper existing owner rather than becoming a parity blocker for source intelligence UI.

## 12. Ownership and duplication

| Owner | Responsibility |
|---|---|
| Video Intelligence | Source-centric projections, Library/Discover/Analyze navigation, evidence/version/status presentation. No independent detector/job store. |
| Job system | Execution profiles, checkpoints/stage_runs, worker claims, retries, progress and errors. |
| Creator research | Public catalog acquisition/refresh, raw metrics, selections/reference flags and catalog IDs. |
| Source Identity Bridge | Conservative subsystem links; hashes/provenance/platform evidence with verified/probable/conflict states. |
| Dataset Factory | Immutable learning/source/short/example/label/preference/performance records and durable artifact references. |
| Create/Renderer | Editing decisions, candidates, scores, plans, renders and project/editor handoff. |

| Duplication | Classification | Smallest consolidation |
|---|---|---|
| Source metadata/URL/platform loaders (analyzer_views, VI library/intake, creator catalog) | Safe temporary, consolidate soon | One read-only source metadata projection with field provenance; retain subsystem stores and acquisition adapters. |
| Status derived from summary completeness, catalog flags, queue status and VI readable evidence | Must consolidate before retirement | Source attempt/evidence/run projection; authoritative job state and detail readability, not catalog “analyzed” alone. |
| Transcript/story/visual/audio readers | Safe temporary until coverage proven | Reuse VI cached resolver; add only missing projection fields; keep legacy adapter normalizing its old contract. |
| Media URL/thumbnail logic | Must consolidate before retirement | Verified local/durable locator projection; job-relative safe media URLs vs Dataset hash refs, no guessed paths or nonexistent availability. |
| `_research_stages` and VI `analysis.stages` | Should consolidate soon; same five stages | Shared named profile after behavior validation, no pipeline rewrite or expansion. |
| Read-time interpretation versus persisted DNA | Must consolidate provenance semantics | Separate raw reads from versioned pure normalization; label fallback method, do not overwrite immutable snapshots. |
| Independent shell/player/timeline/stacks | DEPRECATE UI duplication | Existing VI viewer/timeline/one inspector; no duplicated heavyweight data fetching or playback-triggered requests. |
| Catalog performance vs Dataset performance | Separate valid domains | Raw metadata/provenance handoff only; no automatic HumanLabel or quality-score conversion. |

## 13. Identity mapping without ID rewrites

SourceIdentity and LibraryItem are the bridge, not a replacement primary key in old tables. Preserve job_id, creator_source_id, creator_video_id, external platform ID, canonical URL and analysis_run_id. Existing creator job provenance snapshots those relationships/catalog metrics. Current analysis_runs.source_identity platform:id string must not be cast to a Bridge identity_id.

Map explicit source_ref/source_identity_id provenance and known creator-video→job references; exact media SHA proves media identity when known. Exact URL/platform ID alone can remain probable under current bridge rules; catalog upsert or job URL lookup does not upgrade it to byte identity. Do not traverse probable counterparts to combine evidence or auto-select a winner during conflict. Missing/deleted old job directories remain unresolved links; Library sources remain inspectable where other cached/durable evidence exists.

New creator projection should report each catalog video's Library identity candidates and match state. Bulk Add links existing records conservatively, leaves IDs unchanged, performs no global media hashing and duplicates no media. Analysis/run aggregation must show which legitimate job supplied each evidence family; do not silently assemble an imaginary single run from incompatible sources/versions.

## 14. Narrow migration sequence

The **immediate next task is Video Intelligence Master Architecture + UX Convergence v1**, consolidating this audit with Review/Compare before implementation. Recommended first subsequent implementation: **Creator Catalog Projection v1**.

1. **Creator Catalog Projection v1** — read-only profile/video/metric/selection/identity/queue projection over existing YouTube store. Unknowns/platform capabilities explicit; no downloads or ID rewrites.
2. **Video Intelligence Discover shell v1** — creator lookup/catalog navigation and existing sorts/selection, reload/back state; old UI retained.
3. **Source Analysis Run/Status Projection v1** — latest attempt vs usable evidence, recorded provenance/version, queue/retry eligibility. Includes a separately reviewable plan to remove the duration gate from DNA persistence, not a broad refactor.
4. **Source Summary/DNA Coverage v1** — compact source summary and missing cached fields in existing inspectors, with version/uncertainty and no new detectors. Force-rerun/history write behavior requires separate authorization/spec.
5. **Bulk Catalog → Library v1** — explicit metadata add, optional existing acquisition/Analyze, safe identity dedupe/probable states; reuse existing jobs and source storage.
6. **Analyzer Parity Validation v1** — short + 49-minute source, creator with Videos/Shorts, missing tab/metrics/media, failed queue resume, multiple/absent/unavailable runs, probable links, no downstream clipping, stable request counts and compatibility navigation.
7. **Legacy Analyzer Navigation Retirement** — only after matrix parity and diagnostics ownership are signed off; redirect old entry to VI while keeping backend/data compatibility. No retirement in this audit.

## 15. Unresolved decisions

- Durable run recording for VI executions and long-form DNA normalization; migration of old unavailable runs must not fabricate an original snapshot/version.
- Model/version/config freshness policy, old-run checkpoint ambiguity, latest successful versus newest partial attempt.
- Cross-platform creator catalog adapters/auth/capability limits; niche discovery and related-short finder remain unimplemented.
- Catalog pagination/selection across pages; optional sample quotas and performance-label disclosure versus simplification.
- Worker-dependent acquisition versus direct VI acquisition, safe reuse/retry across foreign incomplete jobs and background ownership after restart.
- Whether pilot QA/corrections need explicit durable Dataset imports; no automatic migration decided.
- Correct handling of generated-edit diagnostics/candidate interpretation outside source evidence.
- Creator catalog/job tables and source media recovery outside current Dataset snapshots: durability of Dataset artifacts does not prove the complete catalog/job database is backed up.

## 16. Validation and non-actions

Validation completed: all 23 local file references resolve and all 18 cited API paths have existing endpoint decorators. This is a static contract/implementation audit, not live creator fetch, credential/worker health verification or detector evaluation. Graphify was unnecessary for these narrow traces and was not regenerated. All 323 inspected code/registry/index files match their pre-document hashes; the git-status delta contains only this new document. No production implementation, record/schema mutation, analysis, download, render, model execution, tests/build, staging or commit.

**Exact next task: Video Intelligence Master Architecture + UX Convergence v1. Do not start it here.**

## 17. Source Intelligence + Run Management v1 — current parity addendum

The preceding inventory records the original audit date, not today's retirement readiness.
Discover/catalog selection, canonical source routing, duration-independent persistence,
source_analysis_status_v1 and Source Intelligence/Runs now supersede parts of that inventory.
See `docs/video_intelligence_source_intelligence_runs_v1.md` for the implemented contracts.

| Source-level capability | Current classification | Evidence / remaining gap |
|---|---|---|
| Source listing | REPLACED | Library resolves active/archived identities with canonical status; job-only/probable edge coverage still belongs to retirement validation. |
| Source detail/navigation | REPLACED | Canonical source and Analyze routes, compact viewer/timeline/one inspector; archived direct access. No old-route redirect retirement yet. |
| Transcript | REPLACED | Cached ASR/diarization panel, speakers, search and shared seek; no rerun. |
| Story | PARTIAL | Cached semantic units, segments, hooks/payoff relationships and summary; exhaustive legacy structural-field coverage not asserted. |
| Visual/audio evidence | PARTIAL | Existing cached categorized panels and snapshot summaries; exhaustive legacy dynamics/layout/cross-modal/curve coverage not asserted. |
| Video DNA | PARTIAL | Persisted schema 2 summary, owner, confidence/method/limitations; historical missing DNA remains missing. Full raw legacy diagnostics are not duplicated. |
| Analysis runs | REPLACED | Deterministically ordered recorded history/current/latest/success/DNA owner, inline detail and versions. Historical absent records stay absent; artifact version selection is not implemented. |
| Retry (source analysis) | REPLACED | Explicit existing-profile retry for failed/interrupted or missing required outputs; new run preserves snapshots, active requests blocked. No forced complete-source reanalysis. |
| Retry (research queue) | LEGACY ONLY | Worker queue retry/bulk operator controls remain legacy; source retry does not replace that infrastructure lifecycle. |
| Creator discovery/catalog | REPLACED | Existing supported YouTube lookup, explicit refresh, selection, metadata Library add and explicit acquisition/source handoff. No unsupported platform parity claim. |
| Research queue execution | INFRASTRUCTURE ONLY | Existing worker/queue/caches remain separate; no second queue. |
| Research queue controls | LEGACY ONLY | Compact catalog refresh activity exists, but full retry/bulk queue controls are not migrated. |
| Run provenance | PARTIAL | Captured run/schema/analyzer/pipeline/config and snapshot component provenance visible. Historical null fields stay unknown; historical stage timing is not reconstructed. |
| Long-form persistence/visibility | REPLACED | Duration-independent persistence and VI visibility validated synthetically; legacy Analyzer presentation gate remains unchanged. |

Real 49:39 source: complete cached four-family evidence and 3 reference shorts; no recorded
run history or DNA for its explicit linked job. No backfill, probable-job borrowing or real retry.
Production browser regression counts one initial request per resource; seeking, zoom, tabs,
run detail and Back/Forward introduce no refetch storm. Fixture retry verifies append-only
run/snapshot history without scoring, clips or rendering.

**Retirement blockers:** validate required legacy DNA fields against this partial coverage,
decide which research operations need user-facing VI entry versus Settings/operator ownership,
prove canonical old-route redirects and real short/long/missing/failed/probable parity, and
finish sprint Task 2 Learning parity plus Task 3 browser/route retirement gates. Preserve backup
access and job/catalog durability ownership. No Analyzer/Dataset navigation, component or API
is removed by Task 1; visual parity alone is not a retirement gate.

**Exact next sprint task 2/3: Video Intelligence Learning Workspace v1.**

## Final source/creator retirement validation — 2026-10-11 (Sprint Task 3/3)

This addendum supersedes earlier PARTIAL/LEGACY ONLY source UX retirement rows. [Final ledger](video_intelligence_legacy_ui_retirement_v1.md): source list/detail/acquisition/status/evidence/summary/runs/retry/provenance are REPLACED; creator lookup/catalog/selection/annotations/activity/failed research retry are REPLACED. Existing research queue claims/leases/workers are INFRASTRUCTURE_ONLY. Candidate/render/pilot QA diagnostics are OPERATOR_ONLY / Projects artifacts. The 180-second presentation gate is DEPRECATED in the canonical user path; compatibility backend behavior remains unchanged.

Required omitted DNA summaries now cover speech signals/story beats/shots, all scalar recorded metrics and cross-modal relationship counts. Technical cached source artifact drill-down preserves raw evidence without rerunning normalization/models. Historical 49:39 missing DNA/runs stay unknown/missing. Analyzer has been removed from normal sidebar/App mounts; native job/creator aliases resolve safely into VI. Deprecated implementation files, catalogs, queue, jobs and APIs remain. No ordinary source-level retirement blocker remains; API/code deletion is a later usage/deprecation task.
