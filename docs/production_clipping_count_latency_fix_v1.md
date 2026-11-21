# Production clipping count and latency fix v1

## Verified production input

URL: https://www.youtube.com/watch?v=KIYhV0pLaSE

Latest original job/project: `20261012-184153-93508c`; duration 1301.621s (21:41). Although DB source_type is file after laptop acquisition, original/canonical URL and platform ID are preserved in source_provenance_json. Project ID is the job ID; there is no separate clips persistence database.

GenerationConfig: version 1, profile ideogen-default, target_clip_count null, clip_length min/max null, ideogen_square style, maximal 1:1 crop on 9:16 canvas, karaoke_pop captions, existing manual headline/logo settings, balanced B-roll. Settings: clipping mode, qwen3:8b/Ollama, large-v3-turbo ASR. Full immutable config snapshot is in artifacts/production_clipping_fix_v1/old_job_audit.json. No visual settings were changed for validation.

Pipeline provenance: e100fb3b13684e925eab5dfef297b4318084694f plus dirty working tree. Original checkpoint versions: ingest1, asr1, diarize2, events3, source_analysis9, candidates6, semantic_compression2, safe_edit_execution1, score3, camera2, render6. There is no single reliable version label for this uncommitted pipeline; checkpoint versions and recorded revision are the precise evidence.

## Exact cause of three clips

`candidates/selection.py:duration_contract()` previously returned min_duration_ms=null for Auto. `select_portfolio()` could therefore spend all twelve slots on 1.563–9.682 second exceptional-scoring seeds. The saved original top twelve were all under ten seconds.

`candidates/clip_plan.py:apply_plans()` independently enforced a ten-second default minimum. It discarded every original fallback and retained only three accepted model-expanded edits. Thus no literal max=3 caused this result. Renderer received, rendered and persisted all three; ProjectClips displayed all three.

Original funnel, reconstructed with the saved artifacts and replayed deterministic logic before edits:

- 9 stories / 292 semantic units.
- 142 distinct constructed and scored candidates.
- No duration gate at this point (null minimum).
- 127 after the combined semantic/temporal dedupe (15 removed).
- Quality buckets after dedupe: 18 exceptional, 66 strong, 39 usable, 4 weak.
- 12 after portfolio cap; all twelve were shorter than ten seconds.
- 9 source stories in one cached model batch; 3 accepted expanded edits, 1 rejected for required context/payoff trimming.
- 0 valid original fallback cuts under the later ten-second gate.
- 3 after edit preparation, 3 scored, 3 camera trajectories, 3 sent to render, 3 verified, 3 persisted, 3 exposed in UI.

The fix gives Auto the same existing ten-second edit minimum and applies it **before dedupe and portfolio selection**. Explicit configured shorter durations remain supported. No quality threshold, continuity rule, visual style, dynamic layout or model choice changed.

Same deep evidence replay after the fix: 142 constructed → 24 duration-valid → 23 after dedupe → 12 selected → 12 valid fallback cuts. New real-job evidence and funnel are recorded separately below.

## Count-reduction ledger

Complete scoped searches are stored in `count_path_search.txt` and `reduction_sites.txt` under the artifact directory.

| Location | Can reduce count? | Behavior |
|---|---|---|
| CreativeSetup → API payload → generation_config | Explicit legacy/API target only | Auto is null; no normal count control. Config validation allows 1–12 for compatibility. |
| worker upload / queue.create_job | No count cap | Source changes from URL to locally acquired file with URL provenance. |
| candidates/selection._seed_sets/_candidate | Yes | Story/seed availability, intro/sponsor exclusions, bounded source intervals and construction constraints. |
| duration_contract + pre-dedupe duration filter | Yes | Auto minimum10s, maximum90s unless explicitly configured; now consistent with edit preparation. |
| deduplicate/duplicate_reason | Yes | Combined semantic overlap and temporal/topic overlap; one operation, not two independent passes. |
| select_portfolio | Yes | Weak quality excluded, story diversity, explicit target or internal cap12. |
| candidate_pool | Model input only | Bounded to eight source stories and at most ten entries; does not cap output portfolio. |
| apply_plans | Yes | Up to ten edit proposals, required context/payoff checks, known source boundaries, duration and final duplicate guards; valid original portfolio remains available as fallback. |
| ensure_headlines | No count cap | Adds metadata without selecting a new portfolio. |
| semantic_compression / safe_edit_execution | Edit operations | Skip unsafe removal decisions; preserve candidates rather than replacing portfolio with one retained plan. |
| scoring/stage._selection_v2_output | No additional cap | Projects every portfolio item. Legacy fallback uses scored[:target] with target default12. |
| camera trajectories | Infrastructure completeness | Every final candidate gets a trajectory. |
| RenderStage | Every selected clip | Missing trajectory previously silently continued; now fails explicitly instead of hiding output loss. Verified outputs are persisted incrementally. |
| render.json → studio_jobs → ProjectClips | No cap | Counts existing output files; UI maps all persisted outputs. User search/review/duration filters can temporarily hide cards. |
| candidates/windows.py legacy fallback | Yes, legacy only | 15–75s, IoU dedupe .55, candidate discovery cap35. Not used by this real semantic job. |
| retention planner | Not this path | Does not replace Source portfolio in these jobs. |
| backend/server.py top_clips[:3] | Display-only, unrelated | Campaign hook-template statistics; not generated-project outputs. |
| story secondary_roles[:3], rubric bait[:3], ai_edit entities[:3], range(3) | Not output caps | Annotation/reason/antecedent/retry bounds; no clip-count reduction. |

Clip Styles and DynamicLayoutPlan do not read or modify selected count. All count defaults on the normal production clipping path are null/12, not three.

## Original stage timings

Times below are UTC, from SQLite stage_runs, not rounded frontend labels. Full timestamps/device/library provenance are preserved in old_job_audit.json.

| Stage | Start | End | Wall | Device | Artifact | Required before first clip? |
|---|---|---|---:|---|---|---|
| Laptop download/upload/wait | 18:41:53.998 | 18:44:10.839 | 136.841s | external worker; finer split unrecorded | media.mkv / media.info.json | yes, media acquisition |
| Ingest/probe | 18:44:10.839 | 18:44:18.112 | 7.273s | CPU/FFmpeg | ingest.json, audio16k.wav | yes |
| ASR | 18:44:18.139 | 18:45:26.486 | 68.347s | Tesla T4 CUDA float16 | asr.json | yes |
| Diarization | 18:45:26.515 | 18:45:30.654 | 4.139s | Tesla T4 / CAMPPlus | diarize.json, embeddings | current path yes |
| Audio/events | 18:45:30.691 | 18:45:51.423 | 20.732s | Tesla T4 / PANNs + SER | events.json, curves.json | current RMS/channel dependency yes |
| Source analysis aggregate | 18:45:51.456 | 18:50:29.530 | 278.074s | CPU + CUDA + Ollama | source_analysis.json | **no; now after rendering** |
| Candidate discovery + batch | 18:50:29.561 | 18:50:30.156 | .596s | CPU + cached model response | candidates.json, clip_selection_v2.json | yes |
| Edit preparation | 18:50:30.193 | 18:50:30.225 | .032s | CPU | semantic_compression.json | yes |
| Safe execution | 18:50:30.252 | 18:50:30.288 | .036s | CPU | safe_edit_execution.json | yes |
| Score projection | 18:50:30.317 | 18:50:30.345 | .028s | CPU; no new score model | score.json | yes |
| Camera/editing | 18:50:30.373 | 18:50:30.408 | .035s | cached evidence | camera.json, trajectories | yes |
| Render aggregate, three clips | 18:50:30.440 | 18:51:31.820 | 61.380s | CUDA scaling / NVENC | MP4 + ASS + timelines + render.json | yes per clip |
| Total creation → pipeline end | 18:41:53.998 | 18:51:31.820 | 577.822s | mixed | completed project | — |

Scene detection, OCR/visual, story, dedupe and portfolio are nested stages rather than separate stage_runs rows. They cannot be assigned fabricated independent start/end timestamps. Artifact mtime records scene output approximately .127s into source analysis; exact scene execution time was not saved. The original first clip's media mtime is 540.901s after job creation; per-clip finish boundaries derived from file mtimes are evidence bounds, not independently logged stage timestamps.

## Source analysis internals

Original measured substage totals:

- OCR: 26.1033s, 64 RapidOCR/PP-OCRv3 CPU samples (~.408s/sample).
- Layout/framing rules: .1173s.
- UltraFace visual sampling: 2.2881s across 64 samples (~.0358s/sample), CUDA provider available.
- Advanced audio intelligence: .0854s; input audio events were reused.
- Story semantics: 235.9071s (annotation loop runtime235.7823s).
- qwen3:8b: **12 sequential windows/calls**, maximum650 words / bounded transcript units, overlap3 units; **4 failed calls**. Loop average19.6485s/call including failure/overlap bookkeeping. Historical per-window latencies and native token counts were not recorded; they remain unknown.
- VLM/CLIP semantic inference: zero in clipping mode (research-only branch); no VLM work is blamed for the delay.
- Remaining aggregate time includes decode, model load, scene handling and artifact construction. Original individual decode/load totals were not saved. New runs record them explicitly.

This is twelve sequential semantic windows, not an unspecified “dozens.” The expensive work is still present after rendering. New per-window instrumentation records model, wall seconds, prompt characters, approximate prompt tokens, input units and success/failure. Approximate tokens are not native provider token counts. Native generation/evaluation counters are not exposed by the current generate_json contract.

Old top three end-to-end bottlenecks: source-analysis LLM loop235.9s; laptop acquisition/upload/wait136.8s (not separable from saved timestamps); ASR68.3s. Rendering61.4s and OCR26.1s follow. For source-analysis itself, story annotations dominate, then OCR, then the uninstrumented decode/load/remainder; face inference is only2.3s.

## Critical path change

BLOCKING: ingest/probe → ASR → diarization → existing events/curves → cheap ClippingEvidenceStage → candidates → semantic compression → safe execution → score projection → camera → per-clip render.

BACKGROUND, scheduled after renders in the same existing worker: full SourceAnalysisStage, extensive OCR, face/source visual observations, deep multi-window story annotation, advanced audio intelligence, full DNA enrichment. Research pipelines remain unchanged. No second queue/service was introduced.

OPTIONAL: scene information when already present; fast selection uses ASR/story boundaries and reports missing scene evidence unavailable rather than claiming zero observed cuts. No new scene decode is required before first output. VLM is absent in clipping mode. B-roll/styles/caption execution remains untouched.

Events remain blocking because current feature selection consumes its RMS/curve channels; this task does not replace that audio model or change scoring weights. Source-stage reordering is the smallest safe dependency change. It avoids the long source analysis before first output without deleting deep analyzers.

Cached source reuse was also repaired to resolve relative audio paths against the original job directory. New cached-input projects copy only clipping-required source checkpoints, preserving provenance; deep source enrichment executes independently afterward.

## selection_trace.json

Every clipping run initializes and updates a versioned trace from actual stage outputs. Counts unknown before their stage are null, not guessed. Temporal overlap and semantic duplicate removal are one real operation, explicitly marked combined_overlap_dedupe; after_overlap and after_dedupe therefore share the same result.

The trace includes duration/quality/dedupe/diversity/cap counts, edit proposal validation, final candidate IDs and source timestamps, sent-to-render count, verified/persisted output count and milestones. Partial render.json persists only verified clips; stage DB status remains running until rendering completes. Resume cannot mistake that partial checkpoint for a finished stage. Failures preserve already verified outputs.

## Validation and files

New real project/job: `20261012-190706-cdd378`, created through the production POST /api/jobs using the same URL, saved visual configuration and existing cached source evidence. It is a new project, not a resume of the old project. Backend reload restarted the worker before creation. No new source download or ASR run was needed. These are **cached-input timings**, not a claimed cold-start benchmark.

Observed funnel: 5 stories / 292 semantic units → 103 constructed/scored candidates → 23 duration-valid and quality-passing → 21 after combined dedupe → 21 before cap → 12 capped → 12 after edit construction → 12 sent to render → 12 verified → 12 persisted → **12 real browser cards**.

Milestones from creation: source ready .337s; ASR ready .338s (both reused); cheap clipping evidence .410s; candidate batch complete46.887s; final score/selection47.106s; first verified clip64.241s; all renders335.676s. Current ranking used one qwen3:8b batch46.4s. Render aggregate288.437s for twelve outputs, with CUDA scaling/NVENC; individual completion times are recorded in artifacts. Deep background completion and call-level timings are appended after completion.

Old first clip540.901s vs new64.241s includes cache savings; the verified architecture change is independently demonstrated by source_analysis starting only after all twelve renders. Do not interpret this as a controlled cold-run speed multiplier.

Focused tests exercise 4/7/12/19 qualified candidates, duration-gate consistency, style independence, stage order, all scored outputs, trace persistence, UI projection and model-free cheap evidence. Real browser validation reads the production backend and asserts all twelve cards. Full suite and frontend build were not run; frontend code did not change.

Changed files:

- backend/server.py
- pipeline/ideogen_pipeline/cli.py
- pipeline/ideogen_pipeline/clipping_evidence.py
- pipeline/ideogen_pipeline/cached_source.py
- pipeline/ideogen_pipeline/candidates/selection.py
- pipeline/ideogen_pipeline/candidates/stage.py
- pipeline/ideogen_pipeline/semantic_compression_stage.py
- pipeline/ideogen_pipeline/safe_edit_execution_stage.py
- pipeline/ideogen_pipeline/jobs/queue.py
- pipeline/ideogen_pipeline/selection_trace.py
- pipeline/ideogen_pipeline/render/stage.py (instrumentation/persistence only; no visual changes)
- pipeline/ideogen_pipeline/source_analysis/stage.py (substage timing only)
- pipeline/ideogen_pipeline/source_analysis/story.py (per-window timing only)
- pipeline/tests/test_clip_selection_v2.py (tiny narrative fixtures explicitly request their short duration)
- pipeline/tests/test_production_clipping_fix_v1.py
- docs/production_clipping_count_latency_fix_v1.md

Graphify AST updates follow repository instructions. Original job JSON hashes are checked before/after. No staging or commit. No Dataset, Video Intelligence, caption, B-roll or style code changed in this task.

## Completed real validation

New job completed successfully. All twelve verified clips are persisted and the browser asserts twelve rendered cards (`new_project_final.png`, `ui_final.json`).

Background SourceAnalysisStage ran 19:12:41.799–19:22:10.050 UTC: **568.251s**, completion approximately **903.984s** after new project creation. This is slower than the original 278.074s; the change is dependency separation, not a claim of cheaper deep analysis.

Measured background breakdown: scene artifact lookup .0015s; model load .4298s; sparse decode12.4636s; OCR28.3770s; layout.1137s; UltraFace2.4279s; advanced audio intelligence.0846s; story semantics523.1029s. Story inference made twelve sequential qwen3:8b calls, four failed, aggregate522.9836s, average43.582s/call. Individual latencies:60.6882,.0005,47.0339,41.4174,58.8259,43.2023,42.1128,57.9067,46.4608,41.8273,59.3663,24.1415 seconds. Prompt sizes range3413–6268 characters (~853–1567 estimated tokens/window); eleven windows contain28 transcript units, last contains17. No native completion-token metrics or precise historical per-window errors are available; failure reasons were not previously saved and are not inferred here.

Current candidate construction uses one six-candidate batch:18,389 prompt characters,3,820 schema characters, ~4,597 estimated prompt tokens,46.040s model-call wall time. Candidate stage total46.448s. No per-candidate repeated calls were introduced. New end-to-end bottlenecks are background story inference523.1s, twelve-clip rendering288.4s, and the single candidate batch46.0s. Deep inference remains a follow-up optimization; clips no longer wait for it.

Final production trace path:
`/home/azureuser/.ideogen/jobs/20261012-190706-cdd378/selection_trace.json`

A copy is stored in the task artifact directory. Its finalized counters were refreshed through the same trace projection from actual persisted stage outputs after completion, preserving recorded milestones; no candidate/render data was rewritten. It distinguishes combined overlap/dedupe and records cap removals under other. Original job JSON hashes remain identical.

Validation:90 focused queue/selection/story/source-analysis fixture tests passed; real browser check passed and displays12 of12 clips. Scoped diff/whitespace checks pass. No frontend code changed, so no frontend build was run. No full suite, staging or commit. Backend worker was reloaded before the validation job and reloaded again after completion to pick up the final trace/guard changes. Graphify update is AST-only with zero API cost.
