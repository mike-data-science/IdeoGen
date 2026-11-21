# Reference Video Reverse Engineering v1

## Scope and ownership

This is a read-only observational extension of **ReferenceDNA v1**. Dataset Factory remains owner of reference records and append-only reviews. Reverse Edit remains owner of source matching and gap evidence. No CREATE stage, Editor Brain, candidate scoring, renderer, presentation template or UI changes. No aggregation, new model/dependency, vector database or training.

Existing `dataset_factory.reference_dna.build_reference_dna` now adds observed sections through `reverse_edit.reference_video.enrich_reference_dna`. `project_reference_dna` and the existing read-only ReferenceDNA API receive additive fields automatically; operation-specific eligibility remains unchanged. Historical records and existing scalar fields stay readable. There is no new collection or migration.

## Two evidence modes

**Final video only** can describe recorded final shot changes, text/caption appearance, measured media layout, annotated motion/B-roll and audio events. Final-only mode has empty source retained/removed spans, no source ordering, no compression and no opening source position. Source-like findings from a paired artifact are withheld when evaluating the final-only mode. A spoken hook/title candidate is not proof of visible headline text.

**Verified source and final media pair** additionally exposes Reverse Edit temporal match observations and independently validated transcript omission gaps. Exact file pairing is distinct from temporal certainty, canonical SourceIdentity verification and professional-reference eligibility. A supplied exact source with hash-bound cached media is not evidence that every match or inferred removal is correct.

Professional trust remains the existing ReferenceDNA contract: latest explicit approval plus operation-specific recorded evidence, with reviewed professional/source scope required for positive selection/retention guidance. Generated or provider origin does not become professional provenance. Manual/Gold folder membership does not imply human approval. Reconstruction does not automatically grant any eligibility.

Probable/conflicted canonical identities never acquire source operations through a media-binding overlay. Canonical identity IDs are not invented or merged. Gold files use their existing locally scoped IDs and artifact namespace/media hashes rather than being registered as new global sources.

## Additive ReferenceDNA structure

The existing schema identifier remains `reference_dna_v1`; the extension records `provenance.observation_version: reference_video_reverse_engineering_v1`.

| Section | Fields added or reused |
| --- | --- |
| identity/trust/eligibility | Existing IDs, approval/professional/identity state and operation-specific eligibility preserved |
| story | Timed final role observations, recorded text/confidence and evidence references |
| edit | Existing verified retained/removed units, ordering, durations and compression semantics preserved |
| presentation.captions | Presence/unknown, approximate words/group, line distribution, position, case, box/highlight observations, cadence, timed tracks and coverage |
| presentation.headline | OCR-supported visible text, observed persistence/coverage, zone, lines/size; unsupported spoken candidates separate; animation unknown |
| presentation.layout | Timed supported layout classifications; existing style/config family remains distinct from observed geometry |
| motion | Versioned event observations; existing verified-learning summaries unchanged |
| broll | Versioned candidates/verified observations; source relation and insert hypothesis separate |
| audio | Existing final music/SFX/gain observations and sparse/unknown coverage |
| attention | Descriptive cadence measurements with explicit coverage and unknowns |
| source_alignment | Pair state, observed retained spans, validated gaps, unresolved final spans/gaps, ordering evidence, opening position, compression and learning eligibility |
| provenance | Input artifact hashes, byte-bound media pairing, method/uncertainty and zero observation model calls |
| reference_timeline | Ordered observational structural segments, not renderer commands |

No fields are inferred from a rendered-success flag, a model quality score or high views. Unsupported values remain null/unknown; absence of detector output is not absence of captions, music or B-roll.

## Presentation measurements

Reuses `reverse_edit.short_only.analyze_short` to normalize cached source-analysis fields without transcript/model execution. Rich caption statistics come directly from existing `caption_system` OCR tracks: words/group, line counts, capitalization and placement. Background-box fields require explicit observed/verified evidence; the existing OCR pipeline generally marks them unavailable. Color/size emphasis alone does not establish synchronized active-word highlighting.

Headline observations require OCR title-role tracks. Persistence is descriptive span coverage≥70%, not an inferred editorial motive. Size classes use recorded relative font size: small<3.5%, large≥7%, otherwise medium. Entrance/exit animation remains unknown. These are bounded observational heuristics, not renderer presets.

Layout vocabulary: `speaker_full`, `speaker_framed`, `split`, `full_broll`, `picture_in_picture`, `graphic_full`, `unknown`. Explicit observed labels are accepted. Existing talking-head classification plus measured full/embedded content geometry supports speaker full/framed candidates. Mixed video, screenshots or content mismatch do not automatically prove a split or full B-roll state. There is no new layout detector.

## MotionObservationV1

`schema_version: motion_observation_v1`, `event_id`, `start_ms`, `end_ms`, `type`, `target`, `magnitude`, `confidence`, `status`, `original_type`, `evidence_refs`.

Types: cut, zoom_in, zoom_out, punch_in, reframe, pan, layout_change, text_enter, text_exit, overlay_enter, overlay_exit, unknown_motion. Times are final-video milliseconds; instantaneous cut/change observations may have equal start/end. Invalid/out-of-video timestamps are omitted. Sorting is deterministic by start/end/type/ID.

Existing shot changes map to cut; cached reframing evidence maps to reframe. Sparse generic `zoom_punch_in` hypotheses remain **unknown_motion**, since the existing reverse adapter loses direction and does not establish a confirmed digital zoom. ORB/RANSAC source matching is reused as matching evidence only: cached results do not contain a reliable continuous zoom/pan trajectory or source→final transform, so none is fabricated. No optical-flow stack is installed or run.

## BrollObservationV1

`schema_version: broll_observation_v1`, event ID, final start/end, mode(full/split/overlay/unknown), source_relation(source_visual/inserted_visual/unknown), semantic_relation(literal/illustrative/product/demo/reaction/decorative/unknown), status, hypothesis, confidence, audio alignment references/coverage, visual mismatch and evidence references.

Existing visual classifiers produce candidates. A verified paired source with reliable audio/ASR alignment covering≥70% of the candidate plus at least2 comparable visual samples with<30% matches supports an **inserted_visual hypothesis**. It remains supporting evidence, not proof: crop, overlay, timing error and poor matching remain alternatives. Missing comparisons are not mismatch. Visual mismatch alone is insufficient.

Human/verified final B-roll annotations can establish observable insertion intervals/modes without asserting source origin. Source relation stays unknown in final-only mode. A verified inserted-source relation requires its own explicit evidence and paired scope. No semantic purpose or asset is invented.

## Attention measurements

- First recorded visual edit change(ms).
- Cuts, layout changes, motion events and caption changes per10s.
- Verified observed B-roll time ratio, using interval union to prevent double counting.
- Longest interval without a detected edit change(ms).

“Static” means no recorded editorial change, not physical stillness or audience boredom. Sparse coverage remains explicit. Missing detectors yield unknown metrics rather than zero. These values are descriptive; no attention/virality score exists.

## Source alignment and gap safety

Reuses `reverse_edit_to_alignment` and `project_alignment`. Raw candidate gaps stay candidate/unresolved. Only matching `reverse_edit_validated_gaps_v1` statuses become verified removal observations. Transcribed material found in the short remains **transcript_conflicted_gap**; uncertainty is retained.

Validation checks reference/source IDs and exact candidate gap bounds in addition to analysis ID. This matters because Gold documents can share locally scoped analysis IDs. The runner also binds dependency paths and existing fingerprints to the current reverse/ASR artifacts before accepting cached validation. It hashes full source/final media for output provenance, without decoding or rerunning analysis.

Observed retained matches are not automatically reviewed KEEP units. Reorder candidates are not MOVE teaching. Compression remains null for incomplete/unresolved scope; inherited verified-envelope compression means fraction removed from that matched source envelope, not final duration divided by entire source length. Payoff preservation and opening position remain unknown where their supporting scope is missing. Positive learning still requires existing eligibility.

## ReferenceTimelineV1 and future aggregation

`schema_version: reference_timeline_v1`, reference ID, duration, `intent: observations_only_not_renderer_commands`, ordered segments. Each segment has start/end, story role, layout, headline/caption visibility when supported, motion types, B-roll relation and event references. Boundaries come from recorded observations; segments cover the final timeline without overlap. Unsupported states stay unknown/null. It does not execute in EditTimeline or CompositionGraph.

Versioned event types, stable source-relative units, final timestamps, durations, confidence, coverage and explicit nulls can later support3–10-reference statistics: hook duration, caption/cut/layout/B-roll/motion cadence. **EditingProfile aggregation and CREATE integration are not implemented.**

## Cached real validation

Run:

```sh
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_reference_video.py
```

| Case | Existing reference | Duration | Motion/cut events | Transcript-verified gaps | Conflicted/unresolved gaps | Cuts/10s |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Anton |manual_short_02|39.300s|8|2|3|2.0356|
| Boxer |manual_short_01|32.740s|10|1|1|3.0544|
| Lacy |manual_short_03|39.311s|4|3|4|1.0175|
| Final-only |Anton Submagic7; source deliberately withheld|45.995s|8|0|0|1.7393|

Anton opens with recorded “Wait, how many?” / “300 million people?” evidence. First visual change1.533s, longest observed edit-change gap7.8s. Two transcript-supported omissions total7.835s; three conflicted gaps remain separate. Full compression and payoff preservation are unknown.

Final-only Submagic7 shares that spoken opening, first change1.433s and longest observed edit-change gap14.5s. It exposes no retained/removed source decisions, ordering or compression. Provider origin is preserved, not professional trust. This is an intentional final-only evaluation; it does not claim the source file is physically unavailable.

All four lack cached OCR/deep audio evidence: captions/headlines/boxes/highlight/layout/music/SFX/B-roll coverage remain unknown. No dense motion or transform was inferred. All four have no recorded approval/professional verification supplied, so no new positive learning eligibility is granted.44 protected Dataset/evidence/media files were hashed unchanged. Zero new ASR, source-analysis, model or media-processing runs.

Each case has a DNA JSON, timeline JSON and Markdown report under `artifacts/reference_reverse_engineering_v1/`, plus validation hashes and focused test results. Existing Dataset records and cached evidence are never rewritten.

## Limitations / next step

This foundation reconstructs the **supported portion** of editing grammar. Missing OCR/audio/dense layout evidence prevents a complete visual reconstruction. Cached frame matching cannot prove editor intent, audience attention or exact audio joins. Human-approved professional source/edit scope remains sparse. The next EditingProfile task should aggregate only compatible measured fields, track coverage/trust, and retain operation-specific eligibility; it must not average unknowns into zero or learn REMOVE/MOVE from final-only videos.
