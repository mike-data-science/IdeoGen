# Maintenance cleanup — 2026-11-11

Started November 11 and packaged November 12 (UTC). Applied to the existing working tree after the November 9–10 cleanup and November 11 semantic-editing work. This is a completed cleanup, not a new clipping algorithm or implementation of future templates.

## Changes

- Removed the unmounted `Analyzer.tsx` and `DatasetExplorer.tsx` screens: 586 lines. Searches found no application imports or direct test consumers. Native-ID compatibility resolution, backend APIs and saved records remain intact.
- Removed `DatasetExplorer.css`, whose only importer was the removed shell, and the obsolete 526-line `RedesignedStudio.tsx.bak`. The active Studio is unchanged.
- Corrected the Page Tree's unsupported claim that `AnalyzerQuality.tsx` was redundant. VideoIntelligenceCollections imports it; it remains active. Removed the stale deleted-screen entry and warning rather than leaving a misleading deletion recommendation.
- Expanded compressed production-template configuration and timeline code into readable statements, with docstrings explaining copy/in-place behavior. Preserved manual override precedence, geometry, typography, defaults, output mappings and legacy object identity. No renderer, editing-policy, prompt, threshold or cache-version changes.
- Kept all five frontend template demos. Catalog and editor now explicitly identify sample clips/scores and simulated export. This is a presentation clarification; no new generation capabilities were added.
- Updated legacy-screen retirement documentation to distinguish removed shells from preserved compatibility infrastructure.

The deleted files are backed up with SHA-256 hashes in the external baseline. The incremental patch describes only this cleanup, not the many pre-existing working-tree changes. TemplateShell.tsx and templates.css also changed concurrently: their rollback copies preserve that other work and remove only this cleanup’s exact demo notices. Original session bytes remain in before-source.zip; concurrent-files.json records this distinction.

## Rendering contracts and future template foundation

The existing production layout catalog (`pipeline/ideogen_pipeline/templates_v1.json`) and the frontend demo catalog serve different purposes. The demos are not a promise that those workflows are implemented by the backend.

Keep these existing responsibilities separate:

1. Source analysis supplies observed transcript, camera and media evidence.
2. Selection and retention decide source moments and executed speech ranges. Presentation changes must not silently alter these decisions.
3. Production template configuration, camera/crop planning and dynamic layout planning assemble presentation instructions in the edit timeline. Manual crop ownership and explicit split/b-roll intent remain distinct.
4. The renderer consumes timeline instructions; captions, split transitions, audio mix and final loudness retain their existing behavior.

Future work should build on these boundaries, with reviewed contracts when implementation starts:

- **Streaming reframe:** facecam and gameplay may be two regions of the same synchronized source. Facecam absence needs an explicit future fallback; do not fabricate a second source now.
- **Source plus background gameplay:** the source clip and independent Minecraft/GTA/Roblox footage have different media identities and timing. This is not the same operation as cropping a streamer video into two regions.
- **Full Remotion video:** a future generated-scene renderer, not a reason to rewrite the current clipping pipeline during cleanup.
- **Character stories and voices:** a future script/character/voice workflow with its own inputs and synchronized presentation.
- **Football editing:** a future sports-specific analysis and presentation workflow; existing podcast/source-selection assumptions do not establish player or ball tracking.

No future template engines, voice generation, gameplay acquisition, football tracking or speculative plugin interfaces were implemented. Existing framing, split animation, audio, captions and b-roll specifications remain available. B-roll improvements are separate future work.

## Verification

| Check | Before | After |
|---|---|---|
| Focused Python suite (10 files) | 165 passed, 3 failed, 1 skipped | 165 passed, 3 failed, 1 skipped |
| Frontend `node --experimental-strip-types --test tests/*.test.mjs` | 160 passed, 5 failed | 160 passed, 5 failed |
| Production frontend build | Passed | Passed |

Exact failure identities match; `failure-comparison.json` records all eight. No assertions were weakened or test files deleted. Python failures are the three previously known retention/editor-brain cases. Frontend failures include the old physical package path, working-directory-dependent Python lookup, style synchronization and deep-link expectations. They were reproduced before this cleanup and were not repaired by changing expectations.

Additional verification:

- 420 before/after configuration cases across all production templates, fanout and legacy configuration: identical values, unchanged inputs and preserved legacy object identity.
- 56 full timeline and ASS-caption comparisons: identical instructions.
- Real FFmpeg rendering for `minimal_punch` and `bold_black_header`, before and after: all decoded video frames and audio samples identical, four-second outputs, final loudness −13.99 LUFS. These synthetic 180×320 comparisons check rendering equivalence; they are not creative-quality or full-resolution performance benchmarks.
- Real CPU zoom with image overlay regression: passed.
- CLI help/import check and cleanup-patch whitespace check: passed. An unrelated concurrent edit to CreativeSetupV2.css has trailing whitespace; it is not changed or included in this cleanup.
- Browser check: catalog and direct template-export route display demo notices; API reads mocked. This does not certify real job acquisition/export or human listening quality. Initial browser console showed a missing favicon; no application exception was associated with it.

The full Python repository suite was not run. Production build still warns about large chunks. Existing broad-suite and UI issues are not claimed fixed. Graphify has no graph in this checkout and its executable is unavailable; the required update attempt is recorded.

## Deliberately retained

Source archives/media, gold references and the gold symlink, evaluation truth and evidence, research documents, model caches, skills, credentials, one-off render scripts, shared dataset widgets, backup/recovery APIs and compatibility package names remain. Missing imports alone do not prove an operator script or historical evidence is disposable. No training/review labels were changed.

## Delivery and rollback

Evidence directory: `/home/mike/ideogen-maintenance-cleanup-2026-11-11/`.

The delivery ZIP contains the incremental patch, before-files, final changed files, removal/hash manifests, complete source baseline, test logs, differential-check scripts and render evidence. Restore only affected paths from before-files after checking for subsequent edits; do not overwrite unrelated working-tree work with the whole baseline.

Skills applied: graphify (availability checked), senior-frontend (bounded React cleanup), playwright (browser smoke). No design-system rewrite, performance claim or external publishing was performed.
