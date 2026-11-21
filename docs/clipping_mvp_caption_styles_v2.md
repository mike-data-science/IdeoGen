# Clipping MVP: Captions + Layout Styles v2

## Current problems and change

The legacy output defaulted to one-word groups, had nearly identical presets, alternated emphasis by word index, and browser defaults replaced preset fonts/backgrounds. A second one-word default in generation configuration also suppressed phrase grouping. These defaults are now replaced for new generation; saved legacy presets remain readable.

`pipeline/ideogen_pipeline/captions/styles_v2.json` owns the five versioned renderer-neutral presets. Creative Setup and the clip editor use those choices; EditTimeline resolves the saved style, and the existing ASS/libass/FFmpeg path executes it.

| Preset | Bundled font | Target group | Treatment |
| --- | --- | --- | --- |
| Clean | Inter Bold | 2–4 words | White, one warm accent, light outline/shadow |
| Creator (default) | Montserrat Black | 2–4 words | Bold, current-word accent, dark outline |
| Punch | Archivo Black | 1–3 words | Uppercase, restrained group entrance, one key accent |
| Documentary | Inter Bold | Longer phrases | Smaller subtitles, translucent fitted box |
| Gaming | Anton | Short groups | Uppercase, current-word accent, translucent box |

Budgets are targets, not fixed word counts. Function words can attach to their content phrase; punctuation, recorded speaker changes, pauses, duration and measured width bound groups. Overlapping/duplicate words are normalized on copies, with no ASR changes. Lines are explicitly balanced and font-fitted, capped at two. Numeric, contrast/negation, hook terms, recorded emphasis and informative tokens determine at most one static emphasis per group; Creator/Gaming additionally highlight the current spoken word. No caption-group LLM calls.

## Hook, placement and fonts

The existing generated clip-plan headline persists for the clip duration. Long text is fitted into two lines. New caption styles reserve a top headline band using the existing video viewport; captions remain in lower-middle safe areas above bottom platform controls. Cached face boxes are projected through retained ranges, camera crop and actual viewport. Where a sampled face intersects placement, a safe alternate position is selected. Missing face evidence remains missing; collision provenance reports unresolved placement rather than inventing a face.

Fonts already bundled in the repository are reused, with no downloads. The requested Montserrat face is explicitly `Montserrat Black`; libass otherwise chose DejaVu Sans for the regular-weight family request. Inter requests its actual Bold weight. Fallback: the requested bundled face → Inter Bold for measured unsupported-font fallback → installed DejaVu Sans/Liberation Sans through fontconfig/libass. Browser fonts are bundled by Vite.

## Preview and validation

Five comparisons are under `artifacts/caption_styles_v2/`, with a saved ASS and EditTimeline alongside each MP4. All use the same cached 33.891-second source passage (910.046–943.937), centered crop, retained range, and source-backed headline from Clip Selection v2. No source download, analysis, model call or record rewrite is involved. This passage has no face observation inside its retained range and therefore uses default safe placement.

`comparison.json` records actual render duration, A/V verification, placement provenance, and unchanged hashes for the cached ingest, diarization, source-analysis and curves artifacts. Output is the existing 2160 × 3840 production resolution. Inspect sampled frames as well as the ASS timing bounds; source shots/B-roll change naturally within this passage.

Focused checks cover preset propagation, fonts, grouping/context, speaker/pause boundaries, safe wrapping, timing normalization, restrained emphasis, backgrounds, cached face protection and headline separation, plus legacy ASS/EditTimeline behavior. The fixture-only production-preview browser test selects all five presets and asserts their typography/backgrounds, one style load, and no processing POST.

Limitations: default safe placement cannot guarantee mouth avoidance when cached face evidence is absent. Incorrect cached ASR text remains incorrect. Gaming's placement is designed for split-layout use but does not create a split layout. No B-roll/motion engine or full editor work is included.

Final measurements: each 33.9-second 2160 × 3840 comparison took about 26–30 seconds. Caption grouping/ASS generation took 10–30 ms per style (90 ms across all five) without model calls. Probed A/V delta was 15 ms. Sampled rendered frames show fitted text, separate headline/caption zones, readable contrast and compact boxes; automated width/timing checks confirm bounded lines and non-overlapping caption events. Number phrases such as “one click” stay together even when the word target is reached.
