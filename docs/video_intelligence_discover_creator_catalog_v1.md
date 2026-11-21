# Discover Creator Catalog v1

Video Intelligence projects the existing `creator_sources`/`creator_videos` catalog. Legacy Analyzer and research infrastructure remain intact.

## Explicit operations

- **Find creator / Preview creator** checks local profiles using the existing YouTube input normalizer. Supported inputs: `@handle`, YouTube channel URLs (`/channel/`, `/c/`, `/user/`). It performs no platform fetch.
- An existing creator offers **Open creator**. An unknown creator offers **Add creator & fetch catalog**. The existing backend has no independent remote-profile preview; unknown avatar/name/subscriber metadata stays unknown until this explicit fetch.
- **Refresh catalog** reuses `creator_sources.refresh_creator`, which fetches public flat-playlist metadata for Videos/Shorts and upserts the existing catalog. It does not download source media, create analysis jobs, or enqueue research. Existing selection/reference flags remain unchanged.
- The existing refresh operation is synchronous. UI reports Refreshing / Updated / Failed and the stored last-refreshed timestamp. There is no invented job progress or polling; research-worker queue controls remain legacy.
- **Select videos → Add to Library** resolves each native catalog video independently. Selection is local UI state, independent of `selected_for_analysis` and research queue selection.

## Endpoints

- `POST /api/video-intelligence/creators/lookup` — `{source}`; local existing/not-in-catalog preview.
- `POST /api/video-intelligence/creators` — `{source}`; reuse existing creator or explicitly fetch/save public catalog metadata.
- `POST /api/video-intelligence/creators/{creator_id}/refresh` — explicit existing catalog refresh.
- `POST /api/video-intelligence/creators/{creator_id}/library` — `{video_ids: [...]}`; independent result per selected video: `already_in_library`, `added`, `possible_match`, `could_not_resolve`.

Supported catalog acquisition is **YouTube only**. No claim of TikTok/Instagram creator crawling.

## Library and identity safety

Existing canonical catalog identities are already Library projections; selecting them returns Already in Library. Probable counterparts remain Possible existing source and require inspection; they are never merged. Conflicts and missing/unsupported URLs return Could not resolve without blocking other selections.

A genuinely missing source uses the existing metadata-only Library intake record (`url_record` + `append_source`), with explicit native creator/video provenance. The live projection attaches this recorded catalog relationship without rewriting IDs or rewriting the persisted identity index. Probable counterpart evidence remains probable. Deterministic intake IDs and existing file locks prevent duplicate intake rows. No media, jobs, Dataset learning records or outputs are created by this handoff.

Local search, filters, sorting, selection and progressive rendering do not fetch. Initial page load reads once; successful explicit refresh or bulk handoff reloads the projection once. Routes remain `#video-intelligence/discover`, `#video-intelligence/creator/{creator_id}`, and canonical source-context links.

## Remaining parity

Explicit per-source acquisition/Analyze handoff is now provided by [Selected Catalog Sources to Library v1](video_intelligence_selected_catalog_sources_v1.md); bulk acquisition remains deferred. Research enqueue/retry/worker controls, saved selection/reference flags, manual performance labels, analysis run/version provenance and whole-source DNA coverage remain separate migration slices. The long-form DNA persistence duration gate is unchanged. Analyzer retirement still requires the approved parity gates.
