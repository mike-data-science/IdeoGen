# IDEOGEN redesign implementation

The design is enabled in the shipped frontend. Rebuild with `VITE_IDEOGEN_REDESIGN=0` to restore legacy screens while retaining route compatibility. The previous production build is preserved in the local design evidence directory after the release swap.

| Slice | Delivered | Remaining contract or verification work |
|---|---|---|
| Home and navigation | One source launcher, shared project cards, explicit shortcuts, Performance and Advanced, shared private saved-job proof | Public showcase awaits documented footage rights |
| Setup and lifecycle | Source frame or labeled fallback, grouped settings, maximum clip count, device-local preset, five phases, retry and access to saved partial clips | Adjustable source search range, moment prompt consumption, calibrated ETA and live transcript streaming need backend support |
| Projects and clips | Status and friendly failure reason, frame fallbacks, filters, list/grid, multi-selection downloads through individual links, comparison limited to saved variants | Generic expiry, server-side bulk export and cross-session review-state reads have no current contract |
| Clip detail and editor | Source and edited time, source transcript with recorded cuts, measured checks, named caption samples, draft undo/redo and render confirmation | Detailed ending, join and source-support assessments appear only when a suitable verdict exists. Current feedback handler is pinned to score checkpoint schema 1 while the current scorer saves schema 3. Save errors are shown and no approval is fabricated. Publishing stays unavailable |
| Templates, Performance and Advanced | Availability labels, existing gaming path, explicit preview playback, honest channel empty states, Source Library fallback to an associated job thumbnail | Football tracking, character voices, Remotion and game-background web flows remain previews or planned formats. Standalone sources without associated imagery still need thumbnail generation |

The design uses the existing React/Vite app and does not change backend, generation, clip scoring or render operations. The optional showcase exporter in `scripts/build_showcase_manifest.py` filters rights before opening job files and exports hashes, recorded bounds and edit evidence using relative asset locators. The workspace proof reads saved jobs. The public example manifest is empty until an owned or licensed entry is cleared.

## Verification and rollback

- Existing baseline was 166 passing frontend tests with no failing IDs. The additional regression tests cover time mapping across a removal and the failed-project route with partial clips.
- Final Vite production build passed with the existing chunk-size warning. Frontend results were 168 passed, zero failed and zero skipped. The Home, Setup/Lifecycle and Clips/Editor slice test logs are retained alongside the final run.
- Browser evidence under `artifacts/design-redesign/` uses the same local job IDs and captures at 1440, 1024, 768 and 390 px. The served release passed all 48 screen checks with no horizontal overflow. The checks included saving no edits during the browser review, opening the render confirmation, fetching an existing MP4 download and seeing both Retry and finished clips on a failed project. Before the redesign a failed job with rendered clips navigated to its clips instead of the lifecycle view.
- The manifest exporter was checked against a saved gaming job. It produced source and clip hashes for a private manifest and excluded the same internal-only item from a public manifest.
- Restore the prior build from `artifacts/design-redesign/previous-dist/`, or rebuild with the feature flag set to `0`. Keep the existing backend process and saved jobs.
- A browser can display existing output that was produced before the redesign. Those frames may contain legacy crops, captions or graphics. A frontend change does not alter existing videos.
