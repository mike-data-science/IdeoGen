# Video Intelligence UX v2

2026-10-14. Visual/interaction update over the existing collection engine. Library, Discover, Analyze, Review, Compare and Learning retain their routes and ownership. The existing Source Workspace remains canonical for sources with a resolvable SourceIdentity.

## Analyze workspace

- Home uses real thumbnail mosaics, collection state, source/reference counts, progress and an explicit New collection action. Raw URLs and the always-visible form are removed.
- A native dialog collects a name, creator profiles and optional reference URLs. Preview is a read-only metadata operation: it does not create a draft, persist metadata or start analysis. Only explicit Start creates the collection and invokes the existing discover/start path. Preview and actual discovery may differ if the remote catalog changes.
- Detail has four primary totals and one five-stage pipeline. A blocked discovery input has an unknown total and partial label, not false 100% completion. Matching progress counts assessed references; the verified-pair metric is separate.
- Overview, Sources, References, Matches and Insights are deep-linked collection views. Source/reference grids are paginated (12) and scroll bounded. Advanced state/trust/creator/media filters remain under More filters.
- Issues are grouped by platform/classification, collapsed by default, with existing retry/discovery actions. Authentication and rate limits remain visible; the redesign does not bypass them.

## Source → edit relationships

Verified source relationships use the persisted matched source and EXACT_SOURCE verdict. Unmatched records never attach to metadata-only sources just because both record IDs are absent. Four reference thumbnails are shown per relationship, with overflow count and navigation; pages do not create hundreds of nodes.

Source cards show recorded retained-span positions when available. Matches compare source and edit posters plus retained, verified removal and reorder intervals; unresolved counts stay explicit. A probable relationship does not expose verified removals. Alignment data is a compact read projection of existing Reverse Edit artifacts, not a new matching decision.

When a catalog source has no SourceIdentity yet, it opens a collection metadata inspector. Resolved sources retain the canonical Open Source Workspace link. The UI does not invent an identity or register/download a source to make navigation work.

## Bounded video inspector

A native dialog contains source/reference playback, one evidence panel and an eight-track timeline: Story, Speech, Music, SFX, Captions, Motion, B-roll and Cuts. Events seek the player. Transcript/event lists are paginated; timeline glyphs are bounded to 180 per track. Sparse, candidate and low-confidence observations are distinguished with text/dashes. Story model interpretations are labeled inferred.

Story, Transcript, Visual, Audio, Motion, B-roll, Source match and DNA share one cached response. Technical IDs, URLs, provenance and JSON are collapsed. DNA exposes compact recorded facts and operation eligibility; it never infers professional provenance or approval.

A cached compatible ASR/SourceAnalysis checkpoint can be read for display without running analysis or writing artifacts. Cached media can play even before collection media ownership has been persisted. Browser codec failures leave existing evidence usable. There is no transcoding, new model or analysis work in this UI path.

## Read-only backend additions

`video_intelligence_collection_views.py` projects thumbnails from recorded platform snapshots, counts/progress/issues, compact alignment and lazy measured insights. Collection overview reads metadata/summary projections, not every video's full evidence. Insights aggregate at most 50 existing ReferenceDNA artifacts and report sample counts; unsupported metrics stay Unknown. Final-only evidence is not upgraded to source-edit facts.

`POST /api/video-intelligence/collections/preview` uses the existing adapter and estimator with an in-memory read view. It creates no collection or Dataset object. Existing collection, item and evidence responses remain compatible and gain presentation fields. The collection engine, downloader, matching, analysis, ReferenceDNA and Dataset records are unchanged.

## Navigation and requests

Collection view and inspected item query parameters survive canonical route normalization. Back/Forward and direct reload restore the view/inspector. Page and evidence caches survive tab switches and closing/reopening a detail. A single parent polling loop runs only during queued/running work, loads final item state and stops at terminal state. No separate child status requests.

Production-preview validation measured one collection read across all five tabs, zero evidence requests from inspector-tab switches and zero terminal polling. Explicit browser reload makes another initial collection/evidence read. Media range requests are separate from evidence/status requests.

## Real-data validation

Collection `analysis_collection_928f7302bcae4be9` already had PARTIAL status at the start of this task: 211 videos, 32 full sources, 179 references, 22 cached/processed references, zero verified pairs and 189 failed acquisitions plus a rate-limited discovery input. These states were displayed, not changed. The new UI did not start a real collection.

The real collection demonstrates honest empty match states. The already persisted cached Anton/Boxer/Lacy acceptance collection separately demonstrates verified relationships and source/edit alignment; those screenshots are explicitly labeled cached validation, not Double Coverage matches.

Before/after screenshots and request counts: `artifacts/video_intelligence_ux_v2/`. The older home screenshot includes the prior validation server's additional cached collections; the real Double Coverage detail/count comparison uses the same collection in both versions.

## Validation / HIG review

Focused backend: 72 checks; frontend units/routes: 9; browser scenarios: 4. Production build passes with the existing bundle-size advisory. Checked 1920, 1440, 1024 and 390px, keyboard tab navigation, native modal focus/Escape, non-color status labels, touch targets, reduced motion, bounded DOM and no horizontal overflow. Real Dataset/SourceIdentity files and jobs/runs/catalog/collection/item rows were hash-identical before/after. No production implementation outside the read projections and UI was changed.

Remaining limitations: unknown/missing evidence remains unknown; sparse motion/B-roll cannot become reliable through a redesign; metadata-only full sources cannot play before acquisition; legacy codecs may need a separate playback solution; Insights are a bounded sample, not a learned EditingProfile or quality score. No new mass download, model run, external access workaround or remote backup operation was performed.
