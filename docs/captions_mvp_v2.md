# Captions MVP v2

## Scope and audit

Existing word timestamps, cached diarization, EditTimeline and libass remain the caption pipeline. No selection, scoring, source analysis, B-roll, or Video Intelligence behavior changed. Existing styles_v2.json contained twelve presets. All twelve IDs remain readable; Creative Setup exposes five curated entries through `curated_presets`.

The audit found arbitrary second-word preview highlights, a continuously looping browser pop, legacy static emphasis in Punch, and trailing singletons caused by phrase budgets. These now use measured wrapping, selective emphasis and one entrance per phrase. RenderStage schema is incremented to invalidate old rendered captions only; upstream analysis schemas are unchanged.

## Curated presets

| UI label | Durable ID | Typography | Emphasis / background |
|---|---|---|---|
| IDEOGEN Clean | clean | Inter Bold, 70px | White with subtle stroke/shadow; one pale semantic emphasis |
| IDEOGEN Punch | punch | Archivo Black, 94px, uppercase | Selected meaningful current word turns yellow |
| IDEOGEN Minimal | minimal_lower | Inter Bold, 48px | Smaller white text; no automatic emphasis |
| IDEOGEN Box | boxed_minimal | Inter Bold, 62px | Compact dark 88% opacity block; one pale emphasis |
| IDEOGEN Pop | karaoke_pop | Anton, 88px | Selected meaningful current word turns lime; phrase scale 96% → 100% in 110ms |

All five allow at most two lines. Font assets already in the project are reused; system fallback remains Inter → DejaVu Sans → Liberation Sans. No proprietary templates or new font downloads.

## Exact grouping rules

- Preserve transcript words and source-derived timings. Existing invalid/duplicate/overlapping timing sanitation remains.
- Nominal four-word groups, with character budgets 20–26 and duration limits 1.2–1.9s depending on preset.
- Sentence punctuation ends a group; comma/colon/semicolon can end a phrase after three words.
- Speaker changes and pauses above each preset's 0.28–0.55s limit are hard boundaries.
- Function words, numbers and consecutive capitalized name tokens can attach the next word, bounded by duration, measured width and at most two extra words.
- Move trailing function words into the following phrase when timing/speaker budgets allow. Rebalance an accidental singleton with the preceding word when no hard boundary requires it.
- Real font metrics choose the most balanced split fitting the safe width; oversized text shrinks rather than gaining a third line. Safe width uses left/right 9% margins and the actual caption x coordinate, less stroke width.

## Emphasis

Rank numbers first, then negation/contrast, then recorded semantic/acoustic emphasis, configured information words and proper names, then other non-function words longer than four characters. Select at most one word per group (zero for Minimal). Stop words/auxiliaries are excluded even when loud. Punch/Pop color that selected word only while it is current; other words stay white. Static styles show their selected semantic word throughout the phrase. Text is never paraphrased; uppercase is a presentation setting only.

## Preview and overrides

Gallery and Live Preview read the same shared JSON as ASS. The browser uses the same measured balanced two-line rule, ranking fallback, colors, typefaces, stroke, box opacity, and 110ms entrance semantics. Browser glyph rasterization may differ slightly from libass. The gallery uses sample wording; final captions use recorded speech.

Manual font/color/other caption edits are tracked by field, survive preset switches and remain higher priority than preset defaults. Older configs with the previous manual-settings flag preserve their settings conservatively. Legacy preset IDs remain supported. Cached face-based placement remains in the final timeline; sample previews cannot promise real face tracking without recorded evidence.

## Validation and comparison

Same cached 12s source interval 910.046–922.046 from job 20261009-112552-7c0100; 1080×1920 output, unchanged square composition and headline in all five. Outputs under `artifacts/captions_mvp_v2/`:

- caption_clean.mp4
- caption_punch.mp4
- caption_minimal.mp4
- caption_box.mp4
- caption_pop.mp4

Adjacent ASS, EditTimeline and report files expose exact settings/timing. `comparison.json` records render timings and hashes confirm source JSON artifacts unchanged. `creative_setup_gallery.png` shows the five choices and manual override check.

Focused validation: caption backend tests, frontend contract/ranking tests, production-browser selector/manual override test and production frontend build. No full suite, ASR or model calls. Brief single-word speech separated by genuine pauses remains intentionally isolated. Preview uses illustrative text, not the uploaded clip's transcript.

## Files changed in this task

- pipeline/ideogen_pipeline/captions/styles_v2.json
- pipeline/ideogen_pipeline/captions/ass.py
- pipeline/ideogen_pipeline/render/stage.py
- app/src/creativePresets.ts
- app/src/captionPreview.ts
- app/src/components/CaptionPresetPreview.tsx
- app/src/components/CreativeSetupV2.tsx
- app/src/components/CreativeSetupV2.css
- pipeline/tests/test_caption_styles_v2.py
- app/tests/captionsMvpV2.test.mjs
- app/tests/captionStylesV2.browser.mjs
- docs/captions_mvp_v2.md

Validation result: 39 backend tests, 2 frontend unit tests and 1 production-browser test passed; frontend build and scoped whitespace checks passed. Graphify AST update completed without API calls (zero token cost); it reported a pre-existing unrelated parser warning in VideoIntelligenceReferenceIntake.tsx. No files staged or committed.
