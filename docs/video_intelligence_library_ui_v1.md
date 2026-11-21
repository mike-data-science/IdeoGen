# Video Intelligence Library UI v1

The first Video Intelligence screen is a read-only Library inside the existing Studio shell. Analyzer and Dataset remain separate, reachable from the same sidebar. No legacy route or record is replaced.

## Flow

- Studio sidebar → **Video Intelligence** → Library grid or compact list.
- Library list uses `GET /api/video-intelligence/library`. Search and filters operate on that response. Opening a source fetches `GET /api/video-intelligence/library/{identity_id}` on demand.
- Source details show available analysis, learning records, media state, identity evidence, and contextual links to existing Analyzer, Dataset, creator research, or project screens. Dataset links open the matching source collection. Long-form sources remain visible even when the legacy Analyzer list hides them.
- **Add source** opens a dedicated URL-first Library intake dialog. It previews public metadata and can accept a local video upload. This flow does not create a clipping project or run analysis.

## Identity and partial data

Possible duplicate records stay separate and show the evidence in source details. Conflicts are visible but never resolved by this UI. Missing thumbnails, media, analysis, and learning records have explicit states. Technical IDs and missing evidence live under **Technical metadata**.

## Intake and immediate refresh

`POST /api/video-intelligence/sources/preview` accepts YouTube video, TikTok video, and Instagram post/reel URLs. It uses the existing yt-dlp metadata extractor with cookies disabled. If public metadata is unavailable, the link can still be saved as a metadata-only source. `POST /api/video-intelligence/sources` saves a URL record; `/sources/upload` saves a local file after video probing and SHA-256 verification. Both write only to the Video Intelligence intake store, not jobs or Dataset Factory.

The base Source Identity snapshot stays unchanged. Each Library read overlays the small append-only intake collection onto it and projects the result. A successful add therefore appears on the next Library request without a manual index rebuild or global media hashing. Verified existing sources and exact upload hash matches are opened instead of duplicated. Probable URL/platform matches require an explicit **Add separately** choice and remain separate identities. This per-request overlay is intentionally small-scale; cache or index it when collection size warrants it.

Local uploads are currently VM-local and need a future durable media backup path. The UI does not offer **Add & analyze** because no safe Library-only analysis trigger exists yet.

## Next migration boundary

Add a shared Video Intelligence Analyze entry that can open existing jobs from Library while preserving old Analyzer routes. Migrate Review, Compare, and Learning only after each has a shared read model; keep Dataset Factory as the durable data layer.
