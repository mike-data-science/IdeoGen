# Video Intelligence URL intake v1

Library **Add source** is separate from Create Clips. It does not create a job, project, score, clip, or render.

## Acquisition

`POST /api/video-intelligence/sources/preview` validates a public HTTP(S) video URL and tries anonymous yt-dlp metadata extraction. A failed preview is labeled `metadata_status: unavailable`; it does not save a record and does not prevent a download attempt.

`POST /api/video-intelligence/sources` starts an intake and returns an `intake_id` (or an existing verified Library identity). `GET /api/video-intelligence/sources/intakes/{intake_id}` reports `downloading`, `probing`, `saved`, or `failed`, progress, and a concise error. Previewing and ready are client states. In-progress status is process-local; after a server restart, inspect Library and retry if needed. A failed download never becomes a metadata-only success.

The existing [`ingest/ytdlp.py`](../pipeline/ideogen_pipeline/ingest/ytdlp.py) downloads anonymously, without browser or file cookies. The existing media probe checks the result. One SHA-256 is computed for the newly acquired file. The media is stored at `IDEOGEN_HOME/video_intelligence/library_media/<sha256>.mkv`; a temporary directory in that same root is removed on failure. URL, platform ID, title/creator/thumbnail when available, probe result, full hash, and local path are recorded in `data/video_intelligence/library_sources_v1.jsonl` (overridable with `IDEOGEN_VIDEO_INTELLIGENCE_INTAKE`). Older metadata-only Library rows gain an append-only media revision under the same Library source ID. The Library projection reads the latest revision on every request, so it refreshes without rebuilding the frozen base index. No historical media is bulk hashed.

Validated URL shapes: YouTube video/Short, TikTok video or vm/vt short link, Instagram post/reel. These are URL acceptance rules, not a guarantee that a platform permits anonymous acquisition. Private, region-restricted, login-required, or unavailable posts fail clearly. Public metadata and download availability can differ. On 2026-10-09, an anonymous public TikTok video downloaded, probed, and reopened from Library. A YouTube test video returned unavailable and a second YouTube public example encountered an anonymous bot challenge from this VM; Instagram download remains untested.

Exact full media hashes verify identity. A matching local file is reused. A matching historical hash without local media can gain a Library media reference; the read-only projection links it by exact SHA-256. A probable platform-ID or URL match remains separate until bytes verify it; different hashes under the same URL become a conflict. Existing subsystem IDs are not rewritten.

The next handoff is an explicit **Analyze source** action that reuses normal source-analysis jobs without running ScoreStage or RenderStage. It is intentionally outside URL intake v1.
