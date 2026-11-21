# Selected Catalog Sources to Library v1

Add/link, acquisition and analysis remain three explicit intents. Existing creator/catalog, Dataset learning, research worker and execution stores stay separate.

## Handoff

Catalog bulk Add returns each native result plus `identity_id`, `media_state`, `analysis_state` and `source_route`. Added records are metadata-only. Existing records are reused; probable matches remain possible matches, with their own inspection link. A compact result summary leads to the canonical Source Workspace; no bulk downloads.

Source Overview chooses its primary action:

- No local media: **Download source**; original URL and Back to creator are secondary.
- Local media, no completed analysis: **Analyze source** (or explicit retry when failed).
- Completed analysis: **Open analysis**.

Downloading never starts analysis. Analyze uses the existing analysis-only endpoint and canonical `#video-intelligence/source/{identity_id}/analyze` route.

## Acquisition

`POST /api/video-intelligence/library/{identity_id}/acquire` validates the selected source and its original supported URL, returns existing local media or starts the existing `_acquire_source` background task. The existing intake status endpoint reports real downloading/probing/saved/failed states; only a running operation is polled. Duplicate active requests reuse its intake ID. There is no new queue, downloader or worker.

The existing yt-dlp public download runs without browser cookies, probes the media, computes full SHA-256 for that one download, and stores media under the configured IDEOGEN home at `video_intelligence/library_media/{sha256}.mkv`. An existing matching-hash local artifact is reused. Library intake remains the existing append-only JSONL file; metadata upgrades preserve native intake ID, creator provenance and original creation time.

For a catalog-only identity, the new intake row explicitly records `source_identity_id` and catalog references. The live identity overlay attaches its media/reference to that existing identity rather than constructing another source. Library-owned identities keep their derived route ID after hash discovery. Independent existing identities remain addressable; an exact-hash relationship is recorded without rewriting their subsystem IDs. Probable counterparts stay separate and receive no borrowed media. The existing SourceIdentity matcher rejects conflicting recorded hashes or incompatible durations before saving the download.

Source state refresh reads the item once after success. Playback and navigation do not request acquisition. Leaving the source stops frontend polling; the existing background operation continues. As with existing intake, transient progress/failure state is process-local; after server restart Library's durable media/intake records are authoritative.

## Failure and platform semantics

Supported video URLs reuse existing YouTube/TikTok/Instagram validation/downloading; creator catalog discovery itself supports YouTube only. This does not promise that every public URL is downloadable. Authentication/private-media classification uses the existing downloader detector; private videos may correctly be classified as authentication-required. Known unavailable/removed media and generic download failure have separate safe summaries. Unsupported URLs fail before download. A failed acquisition leaves metadata valid and never reports local media available.

## Validation and next task

Fixture-only acquisitions cover metadata registration, stable identities/provenance, exact hashes, probable separation, long-form media, failure categories and active double-submit protection. Browser fixtures cover catalog → Source → Download → explicit Analyze, history navigation and stable request counts. Current real catalog/registry validation is read-only; no real media was downloaded and no real jobs were started.

Deferred: bulk acquisition, credential handling, research queue UI, run history and DNA changes. Next master task: **Duration-independent DNA Persistence v1**.
