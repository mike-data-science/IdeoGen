# Visual Editing Grammar Extraction v1

## Scope and entry points

`reverse_edit.visual_grammar.analyze_visual_grammar` explicitly samples a **final reference video**, then returns geometry/feature observations and bounded debug frames. It never runs SourceAnalysisStage, ASR, OCR inference, face inference, a VLM or an LLM. Existing scene boundaries, final-video ASR speech intervals, OCR and face observations are reused when available. No model/dependency is installed.

`apply_visual_grammar` enriches existing ReferenceDNA/ReferenceTimeline without changing identity, reviews, source alignment or operation eligibility. `dataset_factory.reference_dna.build_reference_dna(..., visual_grammar=...)` accepts this artifact. The existing projection can load a hash-verified `provenance.artifact_refs.visual_grammar` sidecar through its existing cache reader; **read APIs do not decode videos**. No real Dataset sidecar registration/write or UI is added.

CREATE, Editor Brain, selection, renderer and templates are unchanged. The existing `visual_alignment.match_features` returns its affine matrix/spatial spread in addition to its original metrics. RANSAC/matching acceptance thresholds and source alignment behavior remain unchanged.

## Observation contracts

### VisualStateObservationV1

Final start/end milliseconds, layout, subject_count, face_count, dominant_face_count, text_presence, text_zones, content_bbox, panel evidence, frame_change_confidence, evidence_refs and uncertainty.

Layouts: speaker_full, speaker_framed, split, picture_in_picture, screen_demo, full_visual, unknown. Subject count remains unknown without supporting annotations; detected faces are not unique people. Missing face cache is unknown, not zero. Speaker labels require cached face evidence. `full_visual` means measured visual coverage, **not B-roll or semantic purpose**. Explicit cached layouts/screen-recording evidence are reused. There is no general new screen/PiP semantic detector.

Repeated sampled states collapse into intervals. One-sample layout changes become unknown. Full/framed geometry uses the existing content-bounds helper. Split candidates require either two substantial image regions or a strong straight seam between textured regions. Weaker seams require three position-consistent samples plus an observed scene transition. Natural room/window/UI edges can mimic panels: these are candidate observations with confidence0.6–0.7, not professionally verified labels.

### Motion / transform evidence

Diagnostics classify static, zoom_in/out, punch_in, pan_left/right/up/down, reframe, hard_cut or unknown. Reuses existing OpenCV ORB descriptors, distributed feature matches and affine RANSAC. Blank/failed fits abstain. A supported static fit is a non-motion diagnostic; it creates no edit event and frame-change confidence is0.

Continuous motion needs at least two consistent adjacent estimates. Zoom candidates require scale>1.025 or<0.975 with stable center; pan requires translation≥2.5% with near-unit scale. Fits need≥16 inliers,≥65% inlier fraction and rotation≤0.06rad. An isolated≥12% same-content scale jump needs≥24 inliers,≥75% inlier fraction and a following supported stable sample before becoming a punch candidate. Existing cached face displacement can support a candidate reframe after two consistent shifts, but may be subject movement.

`MotionObservationV1` retains the existing contract: pan plus a direction field. Pan diagnostics describe **screen-space image movement**, not physical camera heading. Global scale cannot distinguish digital editing from physical lens/camera motion. Missing/sparse evidence is not proof that a video has no zooms. Confidence values are bounded support heuristics, not calibrated probabilities.

### Text / caption geometry

Existing OCR text, caption tracks, line counts and explicit box evidence are reused. Without OCR, aligned bright-glyph components produce geometry-only candidates: position, approximate line count, sampled shape-change cadence and persistence. No transcription is invented. Adjacent compatible text lines form blocks.

Zones: top, center, near_end(inside the lower media region), end(below measured media). Persistent top tracks can support headline candidates. Changing lower tracks, or short centered tracks overlapping cached speech, can support caption candidates. Logos, printed clothing, highlights and background details may yield false candidates. Purple/dark/low-contrast glyphs and very short words may be missed. Geometry changes include text pop/highlight changes; they are not exact word-change counts.

Box/background presence remains unknown unless explicit cached evidence supports it. Long stable tracks≥5s with≤1 sampled shape change are descriptively persistent; other tracks temporary. Neither persistence nor an upper position establishes editorial intent.

### BrollObservationV1

Candidate/support/unknown status, full/split/overlay/unknown mode, final interval, confidence, evidence references, source_relation and semantic_relation. Final-only candidates require ongoing cached speech plus scene novelty and corroborating speaker disappearance/layout switching/screen-demo evidence. Visual change alone is insufficient. Missing face data never becomes speaker disappearance. Final-only source origin and semantic purpose remain unknown.

Existing source-paired audio-match/visual-mismatch observations can strengthen an overlapping candidate to supported only when they cover≥70% of its interval. Previously verified source insertion evidence is preserved. A supported hypothesis still does not prove source origin; only an existing verified relation may be inherited. Eligibility is unchanged.

### PatternInterruptObservationV1

Type(cut, zoom, reframe, layout_change, broll_enter/exit, text_change, graphic_change, unknown), start/end, confidence and evidence_refs. Only supported types are emitted; no psychology or retention claim.

Metrics use unique observed onsets: first change, median inter-change interval, longest interval without an observed edit change, events/10s. Simultaneous events count once for cadence. Caption-geometry changes can dominate these measurements; they do not measure viewer attention or physical stillness.

## Sampling, timeline and provenance

One360×640 aspect-preserving FFmpeg decode at2fps, max160 frames. Longer references increase sampling stride. Neighboring feature fits use one stable content window to reduce persistent header/matte influence. Sparse observations have timing uncertainty of one sample interval(500ms here).

ReferenceTimeline keeps existing v1 identity and observational intent. It splits at scene cuts and meaningful confirmed layout/motion/B-roll/headline/story boundaries. Added boundaries within750ms of existing landmarks are omitted; individual caption words/frame samples do not create timeline segments. Actual scene cuts remain authoritative even when closer together. Resulting benchmark timelines have16–25 segments rather than65–92 frame samples.

Media SHA-256, reference ID and duration bind enrichment to the final artifact. All source-side evidence, review history and learning eligibility remain unchanged. Unsampled tails are counted as unknown coverage. `layout_unknown_pct` describes layout labels; `transform_unknown_pct` describes motion-classification abstentions, while `affine_unavailable_pct` separately describes missing fits. Face/subject coverage is separate from coarse layout coverage.

## Real cached benchmark

```sh
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_visual_grammar.py
```

| Reference | Duration(s) | Cuts | Layout changes | Motion events | Text / caption candidates | Headline candidates | B-roll candidates | Timeline segments |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Anton manual02 |39.300|8|2|0|25 /19|2|0|16|
| Boxer manual01 |32.740|10|0|0|9 /4|2|0|23|
| Lacy manual03 |39.311|4|2|0|23 /23|0|0|19|
| Submagic7 final-only |45.995|8|0|0|11 /11|0|0|25|

No sustained zoom/reframe passed validation. No B-roll candidate met the available evidence rule. **This is abstention, not proof of absence.**

| Reference | Layout unknown | Motion class unknown | Affine unavailable | Face / subject unknown |
| --- | ---: | ---: | ---: | ---: |
| Anton |83.46%|10.26%|15.38%|100% /100%|
| Boxer |86.26%|6.25%|7.81%|100% /100%|
| Lacy |0%|2.56%|3.85%|100% /100%|
| Submagic7 |0%|14.29%|9.89%|100% /100%|

Framed video remains unknown when no face evidence supports speaker_framed. Lacy/Submagic's known full_visual coverage does not imply known subjects. Boxer has a240ms unsampled tail included in unknown coverage. None of these caches has face/OCR observations; model-free glyph geometry provides new text evidence.

## Measured runtime

CPU/OpenCV + FFmpeg, cached scene boundaries. Values are measured milliseconds, not estimates. Scene time below is cached filtering, not a fresh full scan. Debug image/JSON output is included only in end-to-end.

| Reference | Scene cached | Sampling | Motion fits | Text/layout | Aggregation | Pass total | End-to-end |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Anton |0.006|950.345|1125.269|641.806|8.097|2725.529|2813.586|
| Boxer |0.005|668.244|624.805|439.559|4.611|1737.229|1823.479|
| Lacy |0.004|1230.340|820.005|607.612|10.126|2668.091|2732.993|
| Submagic7 |0.005|657.283|905.982|557.206|9.159|2129.639|2213.576|

Zero model, ASR or SourceAnalysisStage calls. Full scene detection remains an existing optional fallback and is not included in these cached timings.

## Useful examples and artifacts

Anton: detected two-line top-headline geometry, changing captions below the framed media, and a stacked-panel interlude around3.5–5.5s. Lacy: full visual coverage changes to a temporally supported split candidate around29–36.5s, then returns to full_visual; centered/lower caption geometry stays observable. Other pane candidates may be internal graphic/UI seams and require review.

`artifacts/reference_visual_grammar_v1/` contains four visual grammar JSONs, enriched ReferenceDNA JSONs, ReferenceTimeline JSONs, annotated contact sheets and Markdown reports. `benchmark.json` records stage timings, coverage and unchanged protected hashes. Contact sheets distinguish media bounds(blue) from candidate text geometry(yellow); no new app UI.

88 focused tests pass across visual grammar, existing visual alignment, reverse ReferenceDNA and eligibility/retrieval. Coverage includes actual scene-cut detection, no static fake zoom, consistent scale/face movement, failed-fit abstention, text without OCR, multi-line/pane geometry, temporal seam support, final-only/pair B-roll separation, deterministic cadence, bounded timeline, media binding, no models and Dataset immutability.49 protected files remain unchanged. No full-suite/frontend build; no frontend changes.

## Limitations / EditingProfile

This model-free pass is intentionally incomplete. Missing faces limits speaker/PiP/B-roll inference; missing OCR prevents exact wording and reliable box/style classification. Content-bounds and pane seams can mistake natural scenery/UI structure for an edit. Glyph geometry can confuse watermarks/clothing with captions. Feature fitting can miss subtle punches, parallax, nonrigid motion and short effects. Events are observations/candidates, not renderer instructions or approved reference truth.

Future EditingProfile aggregation should retain coverage, uncertainty, sample resolution and operation eligibility, aggregate compatible structural measurements, and weight/review candidate labels. Do not average missing fields into zero or use this pass to infer source REMOVE/MOVE decisions. Aggregation and CREATE integration are not implemented here.
