# Video Intelligence Analyzer Multimodal v2

## Boundary and architecture

This extends existing Reverse Edit / ReferenceDNA and the collection inspector.
It does not change CREATE, Editor Brain, candidate selection, renderer, templates,
discovery/download, worker behavior or source-match thresholds. No new models or
packages are installed. The live collection is not paused or restarted.

```mermaid
flowchart LR
  E[Existing hash-bound ASR / diarization / audio / OCR / scenes / transforms] --> F[Deterministic v2 evidence fusion]
  M[Existing match / Reverse Edit / validated gaps] --> F
  F --> T[MultimodalEditingTimelineV2]
  F --> O[ObservedEditOperationV1]
  F --> D[ReferenceDNA v2 summary + artifact refs]
  T & O & D --> C[Existing Dataset Assets + versioned stage cache]
  C --> I[Existing reference inspector / sample insights]
  H[Explicit selected DEEP reference] --> V[Optional cached CLIP: max 8 frames / CPU / offline]
  V --> C
```

Production `_reverse` retains v1 DNA/timeline and eligibility unchanged and adds
cache-only FAST enrichment. Existing completed items use the bounded enrichment
CLI; no collection state is reset to force work. Read APIs only load compatible,
hash-verified artifacts. They never run models, ASR, scene detection or alignment.
The existing API/worker process naturally loads updated code on its usual next
load; no service or collection restart is issued by this task.

## Evidence hierarchy

1. Existing identity/source-match verdicts remain authoritative for pair scope.
2. Verified gap artifacts must bind analysis, source and short IDs, exact candidate
   gap bounds, and adjacent retained evidence before becoming REMOVE_SOURCE.
3. Existing detector observations support descriptive categories, not editor intent.
4. Geometry, image transforms, text timing and signal transients are candidates.
5. Missing evidence remains UNKNOWN. Conflicting or missing input artifacts remain
   explicit in provenance; they are not silently replaced by a full analysis run.

Generated origin does not become professional provenance. Exact pairing is not
human approval. Eligibility is preserved, never promoted by enrichment. Final-only
references expose no source KEEP/REMOVE/MOVE or compression decisions.

## Contracts

### MultimodalEditingTimelineV2

`schema_version: multimodal_editing_timeline_v2`, reference ID, final duration,
observational intent, ordered segments and named tracks. Tracks include story,
speech, caption, headline, graphics, layout, motion, B-roll, music, SFX, scene and
source alignment. IDs link intervals to observations; original wording stays in
the speech/text tracks. Per-track interval confidence is a conservative minimum
of available observation support, not a calibrated probability.

Exact scene boundaries are retained. Other structural changes coalesce within
500 ms; individual ASR/caption words do not split the structural intervals. Exact
caption/sound timestamps remain on tracks. This is an **observational** timeline,
not an EditTimeline replacement and not executable renderer code.

### BrollObservationV2

Final interval, mode FULL/SPLIT/OVERLAY/PIP/UNKNOWN, origin
SOURCE_VISUAL/INSERTED_VISUAL/UNKNOWN, semantic type, status, confidence,
verification state and evidence refs. Semantic types include literal,
illustrative, product/demo, screen/demo, reaction, decorative, meme and unknown.
Only directly supported types are populated.

Candidates combine ongoing speech with observed layout transitions, speaker
disappearance and/or scene novelty; supported screen-demo evidence can help.
Cached paired audio-alignment coverage plus actual comparable visual mismatch
strengthens an insertion hypothesis. Mismatch alone never proves B-roll.
Final-only origin remains unknown. A supported insertion hypothesis remains
CANDIDATE verification unless separately verified source evidence exists.

B-roll occupancy metrics include candidates and are labeled accordingly. No
candidate is equivalent to UNKNOWN, not proven zero B-roll.

### Motion and graphics

MotionObservation exposes CUT, PUNCH_IN, ZOOM_IN/OUT, REFRAME, directional pan,
layout/text/overlay changes and UNKNOWN where supported. v1 ORB/RANSAC results
are reused. Four reliable consecutive affine fits can support slow cumulative
scale changes missed by the v1 pair threshold: >=24 inliers, >=75% inlier fraction,
rotation <=.02 rad, center movement <2.5%, consistent scale changes >.8% per pair
and >=5% cumulative change. Blank/static/failed fits never create fake zooms.

Image motion does not establish physical camera vs digital editing origin;
`motion_origin` stays UNKNOWN absent explicit support. SHAKE and arbitrary
transition graphics are not reliably inferred from 2fps data.

GraphicObservationV1 records supported headline/card/lower-third/callout/watermark
and cached graphic visual units, zone, visibility, animation confidence and refs.
Text appearance/disappearance is not proof of animation. Emoji/sticker identity,
progress-bar reconstruction and arbitrary After Effects animation remain unknown.

### Caption / text grammar

Roles: CAPTIONS, HEADLINE, LOWER_THIRD, CALLOUT, WATERMARK, OTHER_TEXT.
Cached OCR roles are retained. Geometry-only caption candidates remain useful
without transcription. Nearby transcript lexical overlap can support caption
classification; small single-word top candidates do not automatically become
headlines. Timing, zone, line/word counts, case, approximate size, box, stroke,
shadow and active-word state are recorded only when available.

OCR tracks take precedence over spatially/temporally overlapping geometry tracks
(>=70% interval coverage), preventing duplicated caption cadence. Geometry shape
changes remain distinct from exact word counts. No transcription or font identity
is invented; active-word highlighting and box/shadow often remain unknown.

### Audio

Reuses cached PANNs/AudioSet, music regions, RMS/flux, dynamics and beat observations.
MusicRegion records speech overlap and approximate dominance. SFX categories
normalize impact/hit, whoosh, riser, pop, click/shutter, beep/notification,
applause/laughter, other and unknown. Existing class labels, duration and nearby
signal peaks corroborate observations; exact asset identity remains unknown.

Unclassified energy/flux peaks are stored as **signal transients**, not flooded
into the SFX track as fictional effects. Natural laughter is a vocal observation,
not proof of an inserted laugh track. Music/SFX source addition remains UNKNOWN
without adequate comparison to the paired original. No exact meme/SFX recognition
or automatic asset download exists.

Existing optional Demucs vocal extraction is audited, not launched across the
collection. Its current vocal-only cache can help alignment but does not by itself
provide reliable added/preserved music identity. No new stem run was required.

`AudioReferenceLibraryV1` remains optional: licensed/user-supplied asset SHA,
category, provenance, fingerprint/embedding refs, duration and sample rate. The
Analyzer works without it.

### ObservedEditOperationV1

KEEP_SOURCE, REMOVE_SOURCE, MOVE_SOURCE, REFRAME, PUNCH_IN, ZOOM, INSERT_BROLL,
SPLIT_LAYOUT, ADD_CAPTION, ADD_HEADLINE, ADD_GRAPHIC, ADD_MUSIC, ADD_SFX,
VISUAL_TRANSITION, AUDIO_TRANSITION, UNKNOWN. Every operation has final timing,
optional source span, evidence refs, confidence and verification state.

Source operations require existing verified pair scope. REMOVE needs independently
validated exact gaps; unresolved gaps stay separate. Presentation `ADD_*` names
are descriptive **candidate grammar**, with `source_change: UNKNOWN` unless a
source change is supported. They are not instructions to CREATE or claims that
an effect was absent in the original source.

### ReferenceDNA v2

Preserves identity, trust, eligibility, original evidence provenance and supported
story/edit fields; adds caption/audio/motion/B-roll/attention summaries, source
alignment summary and pointers to timeline/operation/substage artifacts. It does
not duplicate the full v1 timeline. Current large sampled DNA is about35KiB,
while detailed tracks live separately. No professional status or training
eligibility is inferred from observational enrichment.

Compression uses the matched source envelope, and remains unknown when internal
source gaps are unresolved. Opening relocation is asserted only when output order
actually starts later than another retained source span; a clip starting minutes
into a full source is not evidence of a relocated hook. Payoff preservation remains
unknown without supported semantic evidence.

## Coverage and cadence

States: COMPLETE, PARTIAL, UNKNOWN, NOT_AVAILABLE, FAILED. Output includes transcript,
speakers, audio, scenes, visual, text, motion, B-roll, story and source alignment.
Ratios have explicit bases: speech occupancy, observed text occupancy, supported
transform fraction, candidate B-roll occupancy, etc. They do not measure detector
recall/accuracy. Wholly unsupported transforms are UNKNOWN, not zero motion.

Attention contains measured cut/visual/motion/B-roll/caption/SFX/layout cadence,
first visual change, longest observed change-free interval and music/B-roll
occupancy. No virality/retention score exists. Unknowns are null. Exact event
absence is not inferred from missing detections.

Collection Insights reads tiny cache-index summaries for coverage-qualified
sample statistics. It does not fetch every reference's full evidence or create a
creator EditingProfile. Denominators are visible; candidate B-roll is labeled.

## Cache, durability and active-run safety

Stage key = media SHA + analyzer version + relevant input artifact hashes +
config hash + relevant model version + paired source media SHA. Input identity
keeps reference IDs separate even when topics/titles resemble each other.

Existing Dataset `Assets` stores immutable hash-addressed outputs; native source,
short, example, review and preference records are not rewritten. Stage refs and
compact read indexes use fsynced atomic JSON under
`<registry>/analysis_work/analyzer_multimodal_v2/`. Stage locks are independent
of the collection worker; no global pipeline queue is paused. Completed DEEP
projections are not downgraded by a later FAST request for the same evidence.

Geometry and embedding stages have independent keys. Cache hits do not run models.
The optional embedding key includes cached CLIP revision/Transformers version and
sampling version. The model is strictly local-files-only, CPU, max8 frames;
no weights are downloaded and no GPU contention is introduced. Full-result and
substage hashes are verified using the existing asset store. New backend processes
reuse the same refs/index. Portability backups already inventory the registry's
CAS objects and atomic sidecar indexes; no second database or storage backend.

FAST automatically normalizes cached evidence only. `--analyze-missing` explicitly
authorizes bounded missing reference geometry; ASR/diarization/audio models are
never rerun by this path. DEEP requires an exact pair, explicit human selection
or selected training item. Embeddings additionally require their explicit flag.
No default full-source VLM, Demucs or whole-collection deep pass is added.

## Operations

```bash
cd /data/IDEOGEN
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.reverse_edit.multimodal_cache --collection-id analysis_collection_928f7302bcae4be9 --item-id collection_item_36e5513bcb3b2d
# Explicit selected deep reference only; no ASR or matching rerun:
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.reverse_edit.multimodal_cache --collection-id analysis_collection_928f7302bcae4be9 --item-id collection_item_36e5513bcb3b2d --deep --visual-embeddings
```

Each CLI invocation requires explicit item IDs, at most12. It reads the collection
DB in read-only mode and writes only new derived assets/cache refs. No collection
state transition or source-match mutation occurs. Existing worker `_reverse`
adds FAST enrichment for new normal work without resetting completed stages.

## Validation and runtime

Artifacts: `artifacts/analyzer_multimodal_v2/` contains a frozen9-item collection
sample, 3 Gold regression cases, DNA/timeline/operation JSONs, coverage, timing,
technology audit, contact sheets and inspector screenshots. No source analysis,
ASR, diarization, source download, fine alignment or Reverse Edit rerun occurred.

The bounded sample is3 exact pairs,3 probable,2 unmatched and1 separately selected
visually complex unmatched reference. Probable/unmatched clips never gain source
operations. Anton/Boxer/Lacy are regression datasets, not active campaigns.

Stage timings distinguish cached observation normalization from new model
inference. `shot_detection_ms: 0` means reused cached evidence, not a new zero-cost
detector. OCR timing is cached text fusion, not OCR inference. See
`stage_timings.json` and `benchmark.json` for measured per-case values and repeat
cache timings. Debug contact-sheet decoding is separate from enrichment timing.

Two CPU CLIP experiments (complex Ric Flair and Lacy) used the already cached
ViT-B/32 model on8 frames. Results and measured timings are retained separately
in `visual_embedding_prototype.json`; final fusion benchmarks do not rerun those
experiments. Similarity/prompt-relative scores are advisory, not calibrated object
classification or B-roll/source proof. Demucs was not run. AutoShot and TransNetV2
weights/integration are absent, so no dishonest AutoShot runtime/accuracy comparison
or production scene-detector replacement is reported.

## UI

Open Video Intelligence → Analyze → Double Coverage → References → a selected
reference. The existing player/inspector now has Story, Transcript, Visual, Audio,
Motion, B-roll, Source match, Reverse engineering and DNA tabs. Only one inspector
panel is visible. Nine tracks add Text/Graphics alongside Story, Speech, Music,
SFX, Captions, Motion, B-roll and Cuts. Clicking observations seeks the player.

Reverse engineering shows existing source/edit alignment strips plus supported
operations, keeping candidate/provenance details collapsed. Coverage states are
available per modality. The browser regression uses the real cached Ravens
projection, blocks writes/media acquisition and verifies one detail request,
keyboard navigation and390/1024/1440/1920 responsive layouts. It does not claim
subjective playback or perfect detector accuracy.

## Limitations and next learning step

Sparse OCR/face/transform observations miss rapid animation, dark text, active-word
styling, complex masks and small overlays. Physical camera vs editorial motion,
semantic B-roll intent and source-relative added music/SFX often remain UNKNOWN.
Geometry can mistake room seams for panels or printed text for overlays. Review
candidate B-roll/layout/text labels before learning professional grammar from them.

**Next single task:** human-annotate these12 frozen multimodal timelines for
caption/headline identity, B-roll intervals, motion origin and audio events, then
measure per-modality precision/coverage before building EditingProfile consensus.
No training/fine-tuning or CREATE integration is justified by this sample alone.

## Measured frozen sample (2026-10-15 UTC)

The running Double Coverage worker remained PID1731 throughout validation. No
collection pause/restart or worker restart was performed. The existing API's
development file watcher reloaded the read projection after its backend file
changed; collection execution continued in the separate unchanged worker process.
The live GET projection serves `analyzer_multimodal_v2.6`; the additive automatic
worker hook takes effect when that worker normally next loads code. Existing
completed items are not silently bulk reprocessed.

| Case | Match | Duration s | Text intervals | Motion observations | Candidate B-roll | Music regions | Verified removals |
|---|---|---:|---:|---:|---:|---:|---:|
| dc_1 | EXACT_SOURCE | 33.461 | 57 | 3 | 0 | 0 | 0 |
| dc_2 | EXACT_SOURCE | 44.201 | 113 | 11 | 5 | 1 | 1 |
| dc_3 | EXACT_SOURCE | 57.181 | 98 | 0 | 0 | 0 | 0 |
| dc_4 | PROBABLE_SOURCE | 145.301 | 30 | 9 | 0 | 31 | 0 |
| dc_5 | PROBABLE_SOURCE | 54.741 | 12 | 0 | 0 | 1 | 0 |
| dc_6 | PROBABLE_SOURCE | 43.061 | 2 | 1 | 0 | 1 | 0 |
| dc_7 | NO_MATCH | 49.561 | 5 | 0 | 0 | 1 | 0 |
| dc_8 | NO_MATCH | 60.601 | 31 | 0 | 0 | 1 | 0 |
| dc_9 | NO_MATCH | 77.761 | 7 | 2 | 0 | 1 | 0 |
| anton | EXACT_SOURCE | 39.300 | 25 | 2 | 0 | 0 | 2 |
| boxer | EXACT_SOURCE | 32.740 | 8 | 3 | 0 | 0 | 1 |
| lacy | EXACT_SOURCE | 39.311 | 23 | 2 | 0 | 0 | 3 |

Numbers count observations, not manually established detector accuracy. Multiple
fragmented music regions do not imply multiple songs. Motion includes text
visibility/layout events, not just zoom. No detected music/SFX in sparse cached
evidence remains UNKNOWN. Laughter may be natural source audio, not added SFX.

Double Coverage examples: Cris Carter trends; Ravens disappointments; Cris Carter /
Tim Brown / Michael Irvin; Bobby Green / Arman Tsarukyan; Mark Sanchez; Khloe /
Lamar; Ric Flair / Hulk Hogan; Michael Jordan one-on-one; Ric Flair / Wilt
Chamberlain. Exact IDs/titles and frozen artifact identities are in benchmark.json.

Gold source KEEP counts are Anton6, Boxer3, Lacy9. Verified REMOVE counts are
Anton2, Boxer1, Lacy3, taken only from existing bound validation artifacts. Their
cached audio/diarization is unavailable in this regression input, so those
modalities remain UNKNOWN. Boxer/Lacy B-roll remains UNKNOWN despite historical
expectations; this increment does not invent a source relation to fill that gap.

### Runtime

CPU only; final cached-evidence enrichment, including hash checks and asset I/O:

| Stage | Median ms | Meaning |
|---|---:|---|
| Shot detection | 0.000 | Cached scene reuse; no new detector pass |
| OCR/text | 0.984 | Normalize cached OCR/geometry; no OCR model call |
| Motion | 1.064 | Fuse cached transforms/layout/text |
| Visual embeddings | 0.000 | Disabled in standard final fusion run |
| Audio/music | 0.689 | Normalize existing classifier/signal evidence |
| B-roll | 1.132 | Evidence fusion |
| Timeline | 5.746 | Aggregate tracks/operations |
| Total | 522.616 | Includes artifact read/hash/persistence |
| Repeat cache | 183.427 | Revalidate/reuse same versioned artifacts |

Total range: 450.841–740.961ms. Separate optional CLIP CPU prototype (8 sparse frames each): dc_9 14.099s model path / 14.453s measured stage, lacy 3.576s model path / 3.604s measured stage. These are measured experiments, not the fast-path cost. No model downloads, Demucs execution or GPU work occurred.

### Coverage before / after

On the9 Double Coverage references, v1 DNA exposed known music presence for1;
v2 exposes cached music observations for7 and known sound categories for2
(CLICK in the Hulk Hogan clip; LAUGHTER in the Wilt clip). This is improved
artifact exposure, not proof of new detector accuracy. Native collection coverage
is retained under `before_native`; old geometry coverage under `before`.

Across12 references: transcript/text/motion/story/visual PARTIAL12; scene cached
pass COMPLETE12; audio/speakers PARTIAL9 and UNKNOWN3; paired alignment PARTIAL6
and UNKNOWN6; B-roll PARTIAL1 and UNKNOWN11. The Ravens reference has5 candidate
B-roll intervals,21.49% candidate occupancy, not verified inserted-source truth.
No missing modality is represented as zero-event. Occupancy/transform support
ratios measure coverage basis, not subjective quality or precision.

### Focused verification

104 backend tests passed across multimodal v2, reference reverse v1, visual grammar
v1 and collection engine v1. Seven frontend contract/workspace tests and one
Chromium inspector test passed. Browser evidence uses the real cached Ravens
projection: nine tracks, one detail request across tabs and polling, no write
requests, keyboard navigation, no overflow at390/1024/1440/1920. Media fetching is
blocked in that browser fixture; it is not a playback-quality claim.

Frontend production build passed, retaining the existing >500kB bundle warning.
Native registry record hashes were unchanged; the disposable asset-cache locator
index may append entries. Tests/benchmark do not issue ASR, matching, source
analysis, acquisition or Reverse Edit calls. The full suite and all179-reference
deep run were deliberately not run.
