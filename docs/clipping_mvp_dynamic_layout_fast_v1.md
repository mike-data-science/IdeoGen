# Clipping MVP — Dynamic Layout + B-roll + Fast Render v1

## Scope and entry points

Four bounded styles execute through the existing FFmpeg EditTimeline renderer. No new model, downloader, arbitrary renderer code, CompositionGraph executor, or storage system.

Creative Setup → Frame now has **Clipping style**: Automatic, Talking Head, Podcast Dynamic, Split B-roll, Educational. New Creative Setup generation uses the explicit 1080 × 1920 fast profile; older documents retain their existing 2160 × 3840 default. Selecting Educational chooses Documentary captions; other styles choose Creator. Manual caption choices remain supported.

The independent cached-only entry point does not enter source-analysis stages:

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.clipping_fast \
  20261009-112552-7c0100 \
  --plans artifacts/clipping_mvp_v2/20261009-112552-7c0100.json \
  --candidate 0 --styles split_broll educational \
  --assets artifacts/clipping_dynamic_v1/assets.json \
  --output-dir artifacts/clipping_dynamic_v1
```

Omitting `--plans` reuses existing structured candidates or deterministically selects cached story windows and adds source-excerpt headlines. It does **not** call an LLM. For strongest plans, pass the existing Clip Selection v2 output. `--quality legacy` retains the previous resolution.

## Styles and selection

| Style | Base | Optional composition | Captions |
|---|---|---|---|
| Talking Head | Cached face-centered portrait; center fallback | Up to 5% beat punches where a recorded face fits safely | Creator |
| Podcast Dynamic | Same cached portrait | Brief full-source context when multiple faces are recorded | Creator |
| Split B-roll | Speaker stays visible | Local asset above or below, then return to speaker | Creator, divider position only during inserts |
| Educational | Clean source base | Brief full-region local insert, clear foreground over small blurred asset background | Documentary |

Automatic: multiple recorded speakers → Podcast Dynamic; a single-speaker explanatory/claim/proof window plus a relevant local asset → Educational; otherwise Talking Head. Split is an explicit variant. No universal content/style taxonomy or fixed clip count.

## Layout contract

`EditTimeline.layout_plan` is additive, version 1:

- `requested_style`, `style_id`, `caption_preset_id`, `meaningful_beats_s`, `fallback_reasons`, policy provenance.
- `events`: contiguous clip-relative `start_s`, `end_s`, `layout_id`, `primary_media`, optional `secondary_media`, `semantic_trigger`, `reason`, `confidence`.
- Vocabulary: `full_subject`, `tight_subject`, `wide_source`, `split_top_broll`, `split_bottom_broll`, `full_broll`.
- Primary media records the source asset and retained source ranges. Secondary media records local asset, kind, declared topic tags, provenance, optional video source offset.
- Confidence for topic-triggered placement is the deterministic policy's heuristic confidence (0.65), **not an observed alignment or quality score**. Face confidence is the original recorded detector confidence.
- Plans contain no FFmpeg expressions or arbitrary execution instructions. The renderer owns fixed component geometry.

Crop motion lives in the existing camera trajectory, including restrained punches; `tight_subject` remains a supported base layout ID rather than a separate engine.

## Evidence and B-roll safety

Faces are reused only within 1.25 seconds of their recorded timestamp. Single supported faces guide crop centers; sparse/unknown frames use the conservative center. No active-speaker identity is invented from a face box. Existing source edits remain in the media; recorded confident cuts and retained-range seams can trigger crop cuts. Small movement eases; distant changes cut rather than sweeping across people.

Local assets require declared topic tags and provenance. Exact word matches in retained speech trigger inserts after the opening, before the ending. Maximum two inserts, each at most 3.5 seconds, at least seven seconds between starts, and at most 22% of clip duration in total. Recorded laugh/gasp/scream/shout/cheer windows suppress inserts. There is no asset search or automatic claim that arbitrary footage is relevant.

The demo asset is an explicitly curated alternate **frame at source second 925**, the real software dashboard already present in cached media. It is not a newly verified Reverse Edit mapping. The earlier reaction graphic at second 923 was rejected during inspection. Source assets and evidence were not modified.

Registered local assets can also be passed in generation configuration as `broll.local_assets`. There is no new asset-upload/search interface. Missing tagged assets make Split fall back to Talking Head.

## Rendering, captions, audio and quality gates

- Existing subtitle burn, headline track, normalized coordinates and caption preset fonts remain canonical.
- Hook occupies the reserved top band. Split captions use timed divider positions, returning to the existing safe caption position outside the insert. A phrase crossing a layout boundary is partitioned into adjacent, non-overlapping ASS intervals.
- Wide shots clear their backdrop before drawing source context; they do not duplicate a portrait underneath.
- Full B-roll preserves the readable asset rather than cropping a landscape software screen into an illegible portrait. Its backdrop uses the same asset, blurred at 240 × 426 and upscaled; still assets are evaluated at 1 fps rather than 25 fps.
- Source speech is the only audio input. Existing loudness normalization and true-peak target remain; secondary asset audio is not mixed. Existing natural-join/crossfade handling remains.
- Validate timing coverage, local media existence/kind/provenance and finite offsets. A video asset must contain a video stream and cover its declared interval.
- Fast outputs must contain both streams, remain within the existing duration tolerance, have A/V delta <120 ms, and have no sustained (>150 ms) nearly black media-region interval. Matte/title bands are excluded from the black-frame scan.
- Optional composition failure falls back once to a conservative Talking Head camera, regenerates captions from saved timeline words, records the reason, and rechecks output. A failed conservative output remains an error.
- Face/gesture and collision assurance is limited by cached evidence. No new face, gesture or emotional-reaction model runs; frame inspection remains necessary before publication.

## Cached fast path and timings

Cached ingest/ASR/story/visual/audio/RMS → cached Clip Selection v2 plan → deterministic layout + camera → caption/heading EditTimeline → FFmpeg → quality gates.

The normal CameraStage also bypasses vision model loading when the clipping style is selected. RenderStage rebuilds the final trajectory on the final retained-range clock. Manual trim/restyle preserves the same layout policy and cached-camera route.

Measured final demos on this machine:

| Output | Source range (s) | Duration | Render wall time |
|---|---|---:|---:|
| Talking Head | 829.697–855.766 | 26.08s | 10.13s |
| Podcast Dynamic | 943.957–976.412 | 32.44s | 17.31s |
| Split B-roll | 910.046–943.937 | 33.88s | 22.75s |
| Educational | 910.046–943.937 | 33.88s | 15.03s |

Cached plan loading takes ~0.06s, cached artifact reading ~0.07–0.13s, layout/camera ~0.004–0.006s, timeline <0.001s and caption/document construction ~0.024–0.037s. Render is the bottleneck. Split/Educational final timing includes automated quality verification; the first two render timings precede their separately run successful black-frame checks. Educational blur optimization reduced the measured render from 55.61s to 15.03s. Prior 4K Creator render of the same 910.046–943.937 selection took 28.83s; new compositions are not a controlled same-style benchmark.

Podcast uses an explicitly bounded cached anecdote and a transcript-grounded demonstration headline. It does not represent a new LLM selection evaluation. The long source's cached face samples are sparse, so the output demonstrates conservative/wide context rather than claiming continuous active-speaker tracking.

## Outputs and validation

Watch **Split B-roll**, **Educational**, then **Talking Head** first:

- `artifacts/clipping_dynamic_v1/clip_split_broll.mp4`
- `artifacts/clipping_dynamic_v1/clip_educational.mp4`
- `artifacts/clipping_dynamic_v1/clip_talking_head.mp4`
- `artifacts/clipping_dynamic_v1/clip_podcast_dynamic.mp4`

Each has saved ASS, EditTimeline and report JSON. `batch_report.json` consolidates measurements. `quality_contact.jpg` shows before/during inserts; selected frames were inspected for face/headline/caption safety. All four have no sustained black frames; A/V differences are 1–15 ms. Cached job JSON fingerprints are preserved by the CLI before/after assertion; media SHA-256 still equals the existing content-addressed filename. No real job, Dataset, learning or source artifact was rewritten.

Focused validation: 46 backend tests (including actual image/video layouts, caption boundary placement, model-free camera, fallback and black-frame rejection); two production-preview browser tests; frontend production build. Build has the pre-existing large-bundle advisory. No full suite. Graphify AST-only update ran as required by AGENTS; its existing extraction warning for ReferenceIntake was not a TypeScript build failure.

## Files

New: `pipeline/ideogen_pipeline/clipping_styles.py`, `pipeline/ideogen_pipeline/clipping_fast.py`, `pipeline/tests/test_clipping_styles_v1.py`, `app/tests/clippingStylesV1.browser.mjs`, this document, demo artifacts.

Modified: `pipeline/ideogen_pipeline/camera/stage.py`, `pipeline/ideogen_pipeline/render/stage.py`, `pipeline/ideogen_pipeline/render/renderer.py`, `pipeline/ideogen_pipeline/captions/ass.py`, `pipeline/ideogen_pipeline/edits/render_clip.py`, `pipeline/ideogen_pipeline/generation_config.py`, `app/src/components/CreativeSetupV2.tsx`, `app/src/types.ts`. Existing dirty work was preserved. Graphify artifacts updated under the repository rule. Nothing staged or committed.

## Limits

No live B-roll discovery, continuous speaker tracking with sparse observations, music/SFX intelligence, synchronized model-driven motion, arbitrary renderer code, Remotion, HyperFrames, CompositionGraph execution, or training. The source's recorded visual sampling does not provide reliable continuous shot/face coverage; unknown periods remain conservative. Tonight's B-roll demonstration is a tagged local still; video asset execution is covered by the controlled render fixture.
