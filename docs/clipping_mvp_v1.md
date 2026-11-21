# Clipping MVP v1 — styles, approved references and cached selection

## Visible changes

Creative Setup → Frame begins with six Clip Styles. Their shared renderer-neutral
contract is `pipeline/ideogen_pipeline/clip_styles_v1.json` (schema version 1).

| Preset | Media region in 9:16 canvas | Presentation |
| --- | --- | --- |
| ideogen_clean | Full 9:16 | No inset, square corners, top headline, Creator captions |
| ideogen_square | Centered 1:1 | Rounded corners, top headline, Creator captions |
| ideogen_portrait | Centered 3:4 | Soft corners, top headline, Creator captions |
| podcast_focus | Centered 1:1 | Cached speaker position, rounded corners, Clean captions; existing wide-context events |
| split_broll | Full subject with existing split events | Only relevant, provenance-tagged local assets |
| educational | Centered 3:4 with existing insert events | Contextual headline, Documentary captions |

The normal preset configures source crop and matching media frame together.
Explicit user crop, format/layout, font, captions, headline, logo and individual
inset/corner/background overrides remain authoritative. Switching styles changes
only defaults owned by the style. Existing configs without a Clip Style retain
their previous interpretation. Backend legacy Settings still explicitly use
Hormozi; the new creative preset uses Creator.

Grouping, emphasis and font definitions reuse the existing caption presets.
Creator uses Montserrat Black; Clean and Documentary use Inter. No font downloads,
new render engine, arbitrary renderer code or new model was added.

## Geometry correction

Generated headlines previously shrank media to 80% and moved it down to reserve
a title band. New presets explicitly use an overlay headline; that implicit
shrink no longer applies. Preview follows the same choice. Legacy configs retain
their existing title-band behavior.

For 1920×1080: square source crop is [420,0,1080,1080]; portrait 3:4 is
[555,0,810,1080]. In a 1080×1920 canvas their media regions are respectively
1080×1080 and 1080×1440, centered. Surrounding space is deliberate canvas.
Clean uses the full 1080×1920 region with zero inset.

Matching source crop/frame geometry resamples directly. This avoids extra
cover cropping and the 1–2 pixel bars caused by even-pixel crop rounding under
contain. Unmatched/custom geometry keeps contain/cover support. Source crop,
media region, canvas and fit remain distinct internal contracts.

## Human approval and ReferenceEditProfile

`dataset_factory/reference_profiles.py` reuses the canonical append-order review
history. Standalone appended labels take precedence over embedded historical
labels. Latest Approved alone enables `reference_eligible`. Needs Fix is
diagnostic only; Rejected remains negative/preference evidence; Unreviewed is
excluded. Separate selection/edit verdicts are null because today's durable
review contract does not record separate judgments. Overall approval does not
fabricate either verdict.

Mapped approved shorts produce read-only `reference_edit_profile_v1` projections.
The projection reuses source mappings and hash-verified cached timelines, exposes
retained order/timing, recorded removals, verified removals separately, candidate
gaps, known duration, retained joins, recorded presentation and review provenance.
Unknown headline/crop/style/payoff fields remain null. Retained joins are not a
claim about the total number of cuts within a source passage.

Current real registry: three shorts, five applicable historical review entries;
one latest Approved, two latest Rejected. Exactly one positive mapped profile.
The approved IDEOGEN recut retains three spans; its mapping is known generation,
not independently verified reverse-edit evidence. The baseline is unavailable;
the rejected diagnostic recut is excluded despite having mapping evidence.

The active earlier selection path did not read Dataset shorts as positive
few-shot examples. It used general editorial-pattern hints; experimental Gold
research is not the active clip construction path. Existing candidate caches are
generated plans, not automatic approval of reference shorts.

## Generation integration

Internal `evaluate_selection(..., reference_edit_profiles=None)` accepts optional
approved projected profiles. External generation config accepts at most three
`reference_edit_profile_ids`; the candidate stage resolves those IDs against
current Dataset approval. No competing persistence path exists.

Only bounded structure enters the prompt: duration, retained span count, segment
length, join count, recorded preset ID and mapping state. Unrelated words and
source timestamps are excluded. These are editorial examples, not ranking/viral
ground truth. Candidate selection remains based on the current source. Unit IDs
ground all boundaries; existing context, antecedent, duration and payoff guards
remain enforced. An optional reference cannot authorize an unsafe omission.

Prompt version: `clip-selection-hook-v2.1-approved-editorial`. It explicitly
separates SOURCE MOMENT QUALITY from FINAL EDIT POTENTIAL. Existing Qwen3:8b
performs one batch, without thinking, instead of one call per small unit. Without
approved-reference input the current behavior remains available.

## Cached fast path

`clipping_fast.py` never invokes acquisition/ASR/diarization/source analysis.
It reads cached evidence, discovers/ranks candidates, constructs a deterministic
timeline, applies the selected style and renders. Saved candidate plans bypass
the LLM entirely. Each report includes discovery, ranking, edit construction,
timeline, render and total milliseconds plus evidence cache hits/misses.

For Creative Setup using an existing cached URL, the existing preview lookup
passes an explicit cached source job ID. Backend validates the exact input and
readable artifacts before creating the output job. Small checkpoint copies retain
the original evidence and schema provenance; hash-checked `cached_source_v1.json`
records reuse. The runner skips all five source stages even if current stage
schema versions differ. Candidate scene context reuses recorded source-editing
evidence rather than decoding the entire source again. Invalid/tampered cache
fails closed, without automatic expensive reanalysis. It also bypasses the laptop
download queue. This does not match uploads by filename or merge probable sources.

Normal pipeline runs write `clipping_timing_v1.json`; source-stage cache hits and
misses remain explicit. Repeated uploaded files do not gain a new identity lookup
in this slice. Use the explicit cached-source/CLI path for repeat generation.

## Real read-only comparison

Artifacts: `artifacts/clipping_mvp_v1/`. One cached 49:39 source; both outputs use
IDEOGEN Square and 1080×1920 rendering.

| Stage | Baseline | Reference guided |
| --- | ---: | ---: |
| Candidate discovery | 2014.070 ms | 1982.339 ms |
| Ranking / batch judgment | 0 ms | 136871.913 ms |
| Edit construction | 125.200 ms | 94.300 ms |
| Timeline construction | 0.400 ms | 0.400 ms |
| Render | 12390.000 ms | 15644.000 ms |
| Total | 14563.858 ms | 154611.124 ms |

Baseline: 229.943–251.941s, 21.998s planned, excerpt headline
“What is that like for you now to be”. Guided: 910.046–943.937s, 33.891s planned,
“Lovable Lets You Build a Software App”. Watch the guided output first.

Both pass stream/duration/black-frame gates. A/V delta: 0 ms baseline, 15 ms
guided. ASR, diarization, source analysis, events and curves are cache hits;
source-analysis execution count is zero. One initial batch judgment was used.
The baseline uses existing deterministic selection; the guided version uses the
updated batch prompt plus approved structural hints. This is not an isolated
causal measurement of reference benefit or proof of improved quality.

Repeat saved-plan load: 0.217 ms; construction: 132.539 ms; zero model/source
analysis calls. Rendering still costs approximately 12–16 seconds for these clips.

The approved profile JSON is the snapshot used for this generation; future
projections can expose additional recorded detail. All source JSON/registry JSONL
hashes were unchanged across the real generation. No Gold/reference, reviews,
preferences, examples, mappings or original media were rewritten.

Repeat the guided plan without inference into a **new** output directory:

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.clipping_fast \
  20261009-112552-7c0100 \
  --plans artifacts/clipping_mvp_v1/candidate_plans.json \
  --styles ideogen_square --candidate 0 \
  --output-dir artifacts/clipping_mvp_v1/repeat
```

## Validation and limits

Focused backend checks cover geometry, old configs, manual precedence, latest
approval, exclusion, profile projection, safe prompt hints, cached stage skipping,
tamper rejection and API cache handoff. Frontend checks cover six styles,
normalization, save/load, preserved manual choices and stable request counts.
Production frontend build passes (existing large-chunk warning remains).

Reference selection is available through generation configuration/CLI; a visible
approved-reference picker is the next smallest UI task. No automatic positive
example promotion, scores, training, analysis reruns, new downloads, motion engine
or Video Intelligence navigation change was introduced. No staging/commit.

## Files touched in this slice

- Shared presets/config: `pipeline/ideogen_pipeline/clip_styles_v1.json`,
  `clip_styles.py`, `generation_config.py`; `app/src/clipStyles.ts`,
  `creativeFormat.ts`, `types.ts`, `components/CreativeSetupV2.tsx`.
- Geometry/construction: `pipeline/ideogen_pipeline/edit_timeline.py`,
  `clipping_styles.py`, `render/renderer.py`, `render/stage.py`.
- Approval/prompt: `pipeline/ideogen_pipeline/dataset_factory/reference_profiles.py`,
  `video_intelligence/review.py`, `candidates/clip_plan.py`,
  `candidates/selection.py`, `candidates/stage.py`.
- Cached generation/timing: `pipeline/ideogen_pipeline/cached_source.py`,
  `clipping_fast.py`, `jobs/queue.py`; `backend/server.py`.
- Focused checks: `pipeline/tests/test_clipping_mvp_v1.py`,
  `test_source_crop_v1.py`, `test_generation_config.py`;
  `backend/tests/test_clipping_mvp_cache_api_v1.py`;
  `app/tests/clipStylesMvpV1.test.mjs`, `clippingStylesV1.browser.mjs`,
  `sourceCropV1.browser.mjs`.
- This document and new comparison artifacts. Graphify updated AST relationships
  as required by repository instructions; no semantic/model scan.
