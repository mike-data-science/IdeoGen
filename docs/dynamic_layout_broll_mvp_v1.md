# Dynamic Layout + B-roll MVP v1

## Ownership and UI

Clip Style controls visual language; the existing deterministic layout planner controls temporal composition. Split B-roll is removed from the five-style gallery, while its durable preset ID and renderer primitives remain readable for older projects.

Creative Setup → Frame exposes Automatic, Speaker, Split when relevant, B-roll full when relevant, Return to speaker. Options retains the explicit Add B-roll toggle and removes Target clips. Style exposes caption Center / Near end / End. Brand exposes vertical and horizontal Start / Center / End plus size. Caption and logo pointer dragging is disabled; headline/crop controls are unchanged.

One initialization bug was also corrected: caption defaults had replaced style-owned crop metadata, preventing later style selections from changing their default geometry.

## Structured intent

`EditTimeline.dynamic_layout_plan` is a versioned projection of the executable `layout_plan`; no CompositionGraph execution or renderer code generation was added.

```json
{"schema_version":1,"events":[{"start_ms":4122,"end_ms":9522,"layout":"split","secondary_asset_id":"recorded asset ID or path","secondary_media":{"asset":"existing local path","kind":"image","provenance":{}},"reason":"Declared local asset tag matches retained speech","confidence":0.65,"semantic_trigger":"application"}]}
```

The execution vocabulary remains full_subject, wide_source, split_top_broll, split_bottom_broll, full_broll. Public intent uses speaker_full / split / broll_full / wide_source. Retained source intervals remain attached to primary media.

All five styles can receive this plan. The planner starts with at least four seconds of speaker, uses 4–6 second inserts, leaves at least four seconds between optional sections and before the ending, permits at most two inserts and one secondary visual at a time, and caps B-roll occupancy at 30% (35% for Educational). Known reactions are protected. Podcast wide views require recorded multiple-face evidence. Educational prefers dominant B-roll; other styles prefer split unless explicitly overridden.

## Assets and provenance

Only supplied, existing local assets with provenance and topic tags matching retained speech can be inserted. The same local asset manifests used by the earlier clipping renderer remain the input. Source alternate shots are supported when already supplied as tagged local media. Asset ID/path, tags, provenance, source timestamp/offset, retained trigger and heuristic confidence remain in the plan.

No internet asset search, fabricated asset, downloads, models, new frame extraction pipeline or alignment engine. An absent/irrelevant asset or B-roll Off leaves the source speaker. Authentication/source acquisition behavior is untouched.

## Geometry and placement

`layout_placements_v1.json` owns the actual dynamic media rectangles. The renderer and Python placement resolver consume it; TypeScript consumes its safe margins and matches static placement formulas in cross-language tests.

- Center: caption block center aligns with the current visible media region center.
- Near end: bottom anchor sits 2.5% above that media region's bottom, clamped to the normal 17% canvas-bottom safety band.
- End: when an intentional footer fits the caption block plus spacing, place the complete block immediately below the media. That footer keeps an 8% bottom margin. Otherwise use Near end. Thus End below square media differs from canvas-bottom placement.
- Split: captions resolve against the speaker region; dominant B-roll resolves against its visual region. ASS dialogue is split at layout boundaries and uses per-layout positions without changing word timings.
- Logo: deterministic 3×3 canvas alignment, size-aware 4% horizontal / 5.5% top / 17% bottom margins. Tall logos are bounded to 30% canvas height. Logos composite after dynamic visuals so inserts cannot cover them; they remain stable across sections.

Legacy coordinates remain authoritative when no semantic placement exists. Old preset IDs remain supported. Explicit manual crop rectangles are preserved and contained inside split panels; style-owned crops may use the panel's maximal source crop. Dynamic panels clear the old full-screen background to prevent duplicated faces. Failed optional layouts rebuild speaker-only intent and caption placement, preserving speech.

## Automatic clip counts and performance

Automatic mode previously imposed duration targets of 3 / 5 / 8. It now retains existing quality, duration, semantic-overlap and diversity rules with the existing 12-clip safety cap. Explicit legacy/API target_clip_count remains readable; normal Creative Setup has no count selector. Styles never read or modify clip count. No quality thresholds changed.

Read-only cached source: 2979.021 seconds (49:39).

| Step | Count |
|---|---:|
| Discovered/scored valid distinct candidates | 252 |
| Dedupe removed | 20 |
| After dedupe | 232 |
| Quality/duration removed | 199 |
| Diversity removed | 0 |
| Safety cap removed | 21 |
| Final deterministic portfolio | 12 |

Cached evidence candidate discovery and feature scoring took approximately 2 seconds; deterministic portfolio ordering took under 1ms. This validation made zero LLM calls. These are candidate plans, not twelve rendered/fully human-judged outputs.

Previous stored guided ranking used qwen3:8b, one batch of eight candidates, an 18,265-character prompt (~4,566 prompt tokens), plus a 3,836-character schema. Its measured model-call wall time was 136.872 seconds. That one local structured-generation call remains the minute-scale bottleneck; there is no repeated per-caption or per-layout LLM call to remove. No ranking-system redesign or new inference was performed.

## Demonstration and validation

`artifacts/dynamic_layout_mvp_v1/demo_clean_dynamic.mp4`: cached source 910.046–940.046 (30s), with speaker 0–4.122s → software UI split 4.122–9.522s → speaker 9.522–30s. B-roll is the existing source-derived `lovable_source_ui.jpg`, timestamp 925s. Final output passes A/V duration and black-frame checks. Timing is in the adjacent report, approximately 13s per 30s demo render. `safety.json` confirms source JSON hashes unchanged.

Screenshots:

- clean_dynamic_split.jpg: actual rendered dynamic section
- clean_setup.png: Clean + automatic behavior
- square_end_setup.png: Square + captions End
- portrait_near_end_setup.png: Portrait + captions Near end

All live under the same artifact directory. Adjacent timelines preserve transitions and source-specific placement.

Focused tests cover five-style eligibility, source crop preservation, missing/irrelevant/provenance-free assets, explicit Off, timed intent, legacy coordinates, semantic geometry, 3×3 logo alignment, variable clip counts and actual FFmpeg layout fixtures. Frontend tests compare Python/TypeScript formulas; production-browser tests verify gallery, placements, disabled caption dragging, no target selector and local request counts. Production frontend build and scoped whitespace checks are required. No full suite or real source analysis rerun.

## Remaining limits

Tag relevance is deterministic and only as good as asset metadata; it is not a semantic visual model. Assets must already be declared via existing local asset manifests/config. No automatic internet retrieval or fresh source-shot extraction. The planner is deliberately sparse, not a professional timeline editor; it does not continuously identify the active speaker. Setup previews show static source geometry, while the rendered screenshot demonstrates the real transitions. Logo alignment is stable; semantic content-overlap avoidance beyond the safe margins remains limited.

## Files changed

- app/src/clipStyles.ts
- app/src/layoutPlacement.ts
- app/src/components/CreativeSetupV2.tsx
- app/src/components/CreativeSetupV2.css
- app/src/types.ts
- app/tests/clipStylesMvpV1.test.mjs
- app/tests/dynamicLayoutMvpV1.test.mjs
- app/tests/dynamicLayoutMvpV1.browser.mjs
- pipeline/ideogen_pipeline/clip_styles_v1.json
- pipeline/ideogen_pipeline/clip_styles.py
- pipeline/ideogen_pipeline/clipping_styles.py
- pipeline/ideogen_pipeline/layout_placement.py
- pipeline/ideogen_pipeline/layout_placements_v1.json
- pipeline/ideogen_pipeline/edit_timeline.py
- pipeline/ideogen_pipeline/clipping_fast.py
- pipeline/ideogen_pipeline/edits/render_clip.py
- pipeline/ideogen_pipeline/render/renderer.py
- pipeline/ideogen_pipeline/render/stage.py
- pipeline/ideogen_pipeline/generation_config.py
- pipeline/ideogen_pipeline/candidates/selection.py
- pipeline/ideogen_pipeline/candidates/stage.py
- pipeline/tests/test_clipping_styles_v1.py
- pipeline/tests/test_multiclip_portfolio_v1.py
- pipeline/tests/test_dynamic_layout_mvp_v1.py
- docs/dynamic_layout_broll_mvp_v1.md

Graphify AST output is refreshed as required by repository instructions. No staging or commit.

Final validation: 99 focused backend tests, 5 frontend unit tests, 2 production-browser tests, frontend build and scoped whitespace/JSON checks passed. The final 30s demo render took 15.094s after visual fixes. Source artifact hashes remained unchanged; Graphify update was AST-only (zero API/token cost). No staging or commit.
