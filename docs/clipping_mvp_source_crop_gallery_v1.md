# Source Crop, Caption Gallery and Style Preview v1

Implemented 2026-10-11. No clip selection changes, new models, source analysis, downloads, Video Intelligence changes, or editor redesign.

## Where to click

1. **Home → Magic Clips → Upload file** (or paste an already cached source URL and choose **Create clips**).
2. In **Creative setup → Frame → Crop source**, choose **Free / 1:1 / 3:4 / 4:3 / 9:16**. Move the rectangle or resize its edges/corners. Arrow keys move it; Shift increases the step. **Reset** restores the original full image; **Confirm crop** saves.
3. Still under **Frame**, choose the separate **Media frame** and **Contain / Cover**. The output canvas remains 9:16. For the requested example choose **1:1 source crop**, **1:1 media frame**, **Contain**.
4. **Style → Captions** contains twelve visual cards. Selection immediately changes speech preview, typography, emphasis, grouping and placement. Font remains available below the gallery.
5. **Frame → Clipping style** contains **Talking Head / Podcast / Split B-roll / Educational** preview cards, plus Automatic. **Brand → Upload logo** preserves the logo.
6. **Save & create** sends the crop and choices through the existing generation configuration path.

A fresh URL with no local cached video uses a clearly labeled sample preview. Crop confirmation is disabled for that sample: an unrelated demo cannot define source coordinates. Upload or acquire/cache the actual source first. No download starts from opening Creative Setup.

## Exact root cause

Previously `render_clip` applied the portrait camera crop and scaled it to a portrait canvas before `_timeline_video_graph` fitted/cropped it into the selected media viewport. A square frame therefore received already portrait-cropped media. The old Ratio control changed frame placement, not a source crop. The preview also used generic cover placement. This removed vertical context and could apply another cover crop.

## Separation and persistence

| Concept | Contract / owner | Meaning |
| --- | --- | --- |
| Source crop | `generation_config.source_crop`, copied to EditTimeline video track | Rectangle in original source coordinates, before placement |
| Output canvas | EditTimeline `canvas` | Final 9:16 image; 1080×1920 fast render or existing legacy resolution |
| Media frame | `layout.frame_aspect_ratio` → video `viewport` | Region occupied by media within the output canvas |
| Fit | `layout.fit_mode`: contain / cover → viewport fit / fill | Placement of already-cropped media into the frame |

```json
{"crop_version":1,"preset":"1:1","x":0.21875,"y":0,"width":0.5625,"height":1,"rotation_deg":0}
```

The backend validates version, preset, finite coordinates, positive dimensions, source bounds, and supported rotation. Generation snapshots retain the rectangle. Renderer applies the source rectangle directly, bypassing portrait-first camera cropping and pre-scaling. Explicit crop clears legacy viewport crop offsets. Matching square crop/frame with Contain scales without a second crop. Cover remains an explicit fit choice.

An explicit source crop stays static and disables automatic crop zoom/reframing for this path. Automatic style geometry yields to manual crop/frame. Without an explicit crop, existing automatic camera behavior stays compatible. No person detector is added or rerun.

### Landscape geometry: 1920×1080

| Preset | Left | Top | Width | Height | Normalized x / width |
| --- | ---: | ---: | ---: | ---: | --- |
| Free | 0 | 0 | 1920 | 1080 | 0 / 1 |
| 1:1 | 420 | 0 | 1080 | 1080 | 0.21875 / 0.5625 |
| 3:4 | 555 | 0 | 810 | 1080 | 0.2890625 / 0.421875 |
| 4:3 | 240 | 0 | 1440 | 1080 | 0.125 / 0.75 |
| 9:16 | 656.25 | 0 | 607.5 | 1080 | 0.341796875 / 0.31640625 |

Normalized geometry is exact; actual video crop pixels round down to even coordinates/dimensions for chroma compatibility. Geometry helpers also support 16:9 and 4:5 without adding those controls to this crop gallery.

## Twelve original caption presets

The existing five IDs remain compatible. All presets use the shared `captions/styles_v2.json` configuration for gallery and renderer; no proprietary templates/assets or new fonts were downloaded.

| ID | Name | Distinguishing presentation |
| --- | --- | --- |
| clean | Clean | Calm Inter phrases, restrained outline, semantic accent |
| creator | Creator | Large Montserrat Black, current-word yellow |
| punch | Punch | Archivo Black, short uppercase bursts and pop |
| documentary | Documentary | Smaller subtitle phrases, restrained background |
| gaming | Gaming | Condensed Anton, short high-energy groups and background |
| bold_white | Bold White | Large single-line uppercase white, heavy outline, no shadow |
| punch_red | Punch Red | Red base / white accent, short Archivo Black groups |
| word_highlight | Word Highlight | Single-line Inter, current-word cyan, letter spacing, light outline |
| boxed_minimal | Boxed Minimal | Black Inter on a white box, minimal outline/shadow |
| karaoke_pop | Karaoke Pop | Large Anton, lime current word and pop, no box |
| minimal_lower | Minimal Lower | Small single-line lower subtitles, no semantic accent |
| editorial | Editorial | Spaced uppercase Inter phrases, soft shadow, no outline |

Presets vary beyond color: font, size, case, grouping, line count, background, outline, shadow, position, active-word behavior and pop. Thumbnail rendering uses actual configured font/color/outline/background opacity and one emphasized word. Browser fonts reuse bundled legal font files. Rendering keeps existing deterministic grouping and timing.

Manual font, caption preset/settings, source crop, frame/fit and logo win over automatic clipping-style defaults. A manual crop/frame prevents style-driven layout replacement. Explicit caption appearance is also preserved during split layout planning.

## Four clipping-style previews

Talking Head, Podcast, Split B-roll and Educational now have visible cards, with immediate representative placement in the main preview. Podcast uses a wider source frame; Split shows the complementary asset region; Educational shows an illustrative supporting-visual region. Missing B-roll is labeled as a requirement, not substituted with fake footage. These are representative layouts, not rendered AI previews; actual generation still uses existing cached evidence/assets and fallback rules. Manual geometry keeps precedence.

## Actual cached-source validation

Source job: `20261009-112552-7c0100`, original landscape 1920×1080, 49:39.021. Reused the existing selected moment around 910–944 seconds and its existing automatic hook. No selection recalculation or new analysis.

Screenshots use a two-second excerpt from that cached media. Source crop area preserves the complete original vertical content. Visual inspection of the square confirms the whole head, shoulders, torso and gestures remain, without a second cover zoom.

Artifacts under `artifacts/crop_gallery_v1/`:

- `crop_free.png`
- `crop_1_1.png`
- `crop_3_4.png`
- `crop_4_3.png`
- `crop_9_16.png`
- `caption_gallery.png`
- `style_talking_head.png`, `style_podcast_dynamic.png`, `style_split_broll.png`, `style_educational.png`
- `source_original.jpg`, `source_preview.mp4`
- `square_source_creator.mp4`, matching `.ass`, `.edit_timeline_v1.json`
- `rendered_square_frame.jpg`, `ideogen_logo.png`, `render_report.json`

**Rendered short:** 1080×1920 canvas, centered 1080×1080 source crop, square frame, Contain, automatic hook “Lovable Lets You Build a Software Product”, original IDEOGEN text logo, Creator captions. Duration plan 33.891 seconds; render about 16.43 seconds. Verified video 33.880 s, audio 33.865 s, 15 ms difference, no black intervals. Logo is above the headline; captions remain below the mouth in the inspected frame.

## Files touched for this slice

Frontend:

- `app/src/sourceCrop.ts`
- `app/src/components/SourceCropDialog.tsx`
- `app/src/components/CroppedMediaPreview.tsx`
- `app/src/components/CaptionPresetPreview.tsx`
- `app/src/components/CreativeSetupV2.tsx`
- `app/src/components/CreativeSetupV2.css`
- `app/src/types.ts`

Pipeline:

- `pipeline/ideogen_pipeline/source_crop.py`
- `pipeline/ideogen_pipeline/generation_config.py`
- `pipeline/ideogen_pipeline/edit_timeline.py`
- `pipeline/ideogen_pipeline/clipping_styles.py`
- `pipeline/ideogen_pipeline/render/renderer.py`
- `pipeline/ideogen_pipeline/render/stage.py`
- `pipeline/ideogen_pipeline/captions/styles_v2.json`
- `pipeline/ideogen_pipeline/captions/ass.py`

Focused tests:

- `pipeline/tests/test_source_crop_v1.py`
- `pipeline/tests/test_caption_styles_v2.py`
- `pipeline/tests/test_clipping_styles_v1.py`
- `app/tests/sourceCropV1.test.mjs`
- `app/tests/sourceCropV1.browser.mjs`
- `app/tests/captionStylesV2.browser.mjs`
- `app/tests/clippingStylesV1.browser.mjs`

Graphify AST outputs updated as required by AGENTS.md; no semantic/model scan. This document and the preview/render artifacts were added. Existing dirty work was preserved.

## Verification

- **72 focused Python tests passed:** geometry, normalized coordinates, bounds/rotation rejection, crop/frame no-double-crop graph, generation snapshot round trip, existing caption/renderer/layout contracts, manual caption preservation.
- **6 frontend geometry tests passed:** all ratios, movement bounds, ratio-preserving resize and free resize.
- **3 production-preview browser tests passed:** original-frame dimensions unchanged across ratios; drag/resize/keyboard move; twelve captions; four styles; manual crop/frame/font/logo/caption persistence; sample cannot save a crop; one save and no processing requests during local interactions. Queue/API counts stayed stable during preview updates.
- Production build passed; existing large-bundle advisory remains.
- Changed-file `git diff --check` passed. Whole-tree diff check still reports unrelated existing whitespace in `Studio.tsx` and `scoring/llm.py`; those files were not changed here.
- Cached real-source JSON hashes matched the prior baseline. Tests mocked API writes or used isolated temporary homes. No real Dataset/review/preference writes, source analysis, new media download, stage or commit.

## Remaining limits

- Rotation stays zero; unsupported values are rejected.
- Explicit crop is a single static source rectangle across shot changes. No new automatic tracking mode was introduced.
- Caption gallery/live speech is representative; final timings, measured wrapping and source-aware caption placement remain owned by the existing ASS renderer.
- Fresh uncached URL crop confirmation requires acquisition/upload first. The sample is never stored as real source geometry.
- Split/Educational previews label illustrative asset placement; actual B-roll depends on real local assets and existing fallback behavior.
- No full suite, broad redesign, or new editor was attempted.
