# Motion + Sound Design Intelligence v1

## Scope

Incremental enrichment over immutable Analyzer Multimodal v2 and Temporal Coherence + Source-aware Visual Identity v2. No Editing DNA, CREATE, matching, renderer, worker, selection or KEEP/REMOVE/MOVE change. No collection control operation, full-collection sweep, ASR, diarization, model inference, model installation, or new dependency. Only five selected cached Double Coverage references plus Lacy receive missing motion/sound stages; Anton/Boxer use frozen projection regression checks.

`cached scenes / ORB / text / faces / PANNs / music → bounded motion trajectories + audio-first candidates → semantic events → editorial beats → read-only review projection v5`

New work runs only through the explicit benchmark/enrichment entrypoint. GET review requests load compatible hash-verified CAS records; they never decode media or execute detectors. Existing canonical Dataset Assets and media_knowledge records persist the new payloads. The small analysis_work index is a locator, not the only authoritative artifact. No second acquisition/analysis database.

## Stack audit and decisions

- REUSE existing OpenCV ORB features, spatially distributed RANSAC affine fits and scene cuts. Add sparse 4fps candidate windows, at most 12 windows of ±750ms. Reuse validated split panel geometry for panel transforms, without adding a layout detector.
- REUSE cached face evidence and existing camera/ASD infrastructure. Saved camera trajectories contain crop frames and summary speaker statistics; frozen references do not contain jointly verified source-subject/viewport trajectories. Face motion alone cannot establish SUBJECT_TRACK. The conservative tracking function accepts consistent subject/viewport observations when available; absent here stays UNKNOWN.
- REUSE cached PANNs AudioSet labels and existing beat observations. Most selected references have no cached impact/whoosh labels. No classifier/model rerun or embedding model added.
- ADOPT installed NumPy/scipy 10ms spectral-flux, RMS, centroid, low/high-band and envelope candidates. No LLM event classification. Existing librosa beat output is reused; no second beat stack.
- REUSE compact spectral fingerprints for event windows, with gain-normalized shape and separate exact PCM SHA. No music recognition or downloaded SFX packs.
- REJECT optical-flow rollout and Demucs rerun for this pass: existing transforms and cheap audio signals suffice to prepare calibration; mixture ambiguity remains explicit. PANNs embeddings are not persisted in these frozen examples; downloading another embedding model is not justified before human labels.
- PROTOTYPE speed-ramp timing inference only behind independently verified continuous visual/audio anchors. No example qualifies; no exposed speed-ramp event. Dissolve/wipe/complex transition and arbitrary graphic animation stay unknown unless existing evidence supports them.

Full machine-readable taxonomy/tool audit is in `technology_audit.json`. Taxonomy support does not claim every category was detected in the sample.

## Contracts

### MotionTransformV1 / motion_event_v1

Transforms retain start/end, relative scale start/end/delta, normalized translation, signed rotation, inlier ratio, confidence and evidence refs. Unreliable/localized feature fits never become motion. Raw transforms stay technical evidence.

Semantic trajectories distinguish abrupt concentrated scale steps from smooth cumulative zoom; short translation jumps from continuous directionally consistent pans; alternating robust global jitter from static scenes. No pixel-difference-only motion. A cut remains EDIT_TRANSITION and can coexist with punch/zoom/reframe.

Source attribution is SOURCE_NATIVE / EDITORIAL_ADDED / UNKNOWN. A verified pair alone is insufficient: require local reference/source feature correspondence and comparable source trajectory. Static source plus reference transform supports editorial addition; matching source/reference trajectories support source-native motion. Panel motion origin remains UNKNOWN without panel-specific verified correspondence. Actual sample motion origins remain UNKNOWN; source attribution is tested with controlled evidence, not claimed measured here.

Graphic motion requires the same actual text/object plus geometric change. Caption phrase replacement is not animation. Frozen geometry-only fragments do not justify fabricated TEXT_POP labels. Flash/blur/fade candidates use bounded temporal brightness/sharpness evidence around cuts; all remain candidates. Camera shake does not claim physical versus added origin.

### SoundEventCandidateV1 / sound_design_event_v1

Candidate fields: timestamp and interval, attack/decay, centroid, flux, low/high-band energy ratio, speech/music overlap, periodicity, envelope rise and compact fingerprint. Candidate detection is audio-first. Visual timestamps do not enter onset detection.

Classification uses cached AudioSet support or conservative morphology: spectrally novel low/mid-band attack for impact/bass; sustained energy and centroid rise for riser; short high-band sweep envelope for whoosh; very short high-band transient for click. Speech overlap and periodic music hold unsupported labels. Morphology-only impacts over a known music bed remain unknown without class evidence. Visual association never creates an audio class. Laughter remains a vocal observation, not proof of an inserted laugh effect.

Attack is measured from envelope onset, not arbitrary pre-roll. Regression tests caught and fixed a 40ms pre-roll that made the <=30ms impact branch unreachable. Duplicate suppression requires positive matching fingerprint/shape evidence, not two absent fingerprints or merely overlapping class windows. Coarse classifier fallback is suppressed when a supported onset already covers the event.

Events are CANDIDATE; confidence is a heuristic support value, not calibrated accuracy. Measured onsets have a10ms grid and32ms uncertainty from the FFT window. Near-silence flux peaks cannot inherit a precise AudioSet class. Cached classifier-only fallback retains coarse interval uncertainty; a sound with uncertainty larger than the association radius cannot form a precise beat. Full PANNs windows are not primary review items.

### Music / KnownSoundAssetV1

MUSIC_BED stays separate and uses existing v2 fusion with explicit internal gaps. MUSIC_STING is a short musical accent, not another extended bed. No real sting was established in this sample; the distinction is covered by focused tests.

KnownSoundAssetV1 stores asset ID, fingerprint artifact ref, optional embedding ref, label, source and confidence. These observed signatures describe mixed audio windows, not licensed isolated SFX assets. Exact PCM reuse is deterministic; shape similarity is a reuse candidate. The three observed sound-window records are nested in canonical stage artifacts and their fingerprints are content-addressed. No fabricated asset library or copyrighted-pack acquisition.

Audio origin is SOURCE_AUDIO / EDITORIAL_AUDIO_ADDITION / UNKNOWN. Bounded local source waveform comparison can support preserved audio. Mismatch never proves addition; verified source-event absence and aligned speech would be required. Actual sample sound origins remain UNKNOWN. No Demucs stems or source transcription were rerun.

### EditorialBeatV1

A bounded visual anchor links visual/audio event IDs, intervals, optional layout/text/B-roll members, confidence and evidence. Default association radius 250ms; no transitive temporal chaining. Riser association uses its end; other SFX use onset. Store beat-relative offsets and pairwise audio-to-visual start/end deltas with sampling uncertainty.

Examples measured in this frozen sample:

- Ric Flair / Wilt: CUT 26.233s + ZOOM_IN beginning26.250s (17ms interval-start offset; visual sampling uncertainty remains250ms).
- Ric Flair / Hulk Hogan: cached CLICK interval24.320–25.280s has480ms timing uncertainty. The near-silence onset candidate was rejected; this coarse sound is NOT associated with the cut as a precise beat.

A beat is association evidence, not proof of editor intent or correctness. Original child event IDs remain inside canonical artifacts and beat summaries. Primary Review collapses associated children into one beat; confirming it does not automatically approve every child, migrate old reviews or activate styles.

## Cached validation

| Reference | New motion | Named SFX candidates | Editorial beats |
|---|---|---|---:|
| Baltimore Ravens | No supported new motion | No supported named SFX | 8 |
| Bobby Green / Arman | REFRAME_LEFT ×1 | WHOOSH ×1 | 1 |
| Khloe / Lamar | No supported new motion | No supported named SFX | 2 |
| Ric Flair / Hulk Hogan | No supported new motion | CLICK ×1 | 0 |
| Ric Flair / Wilt Chamberlain | REFRAME_RIGHT ×1, PAN_LEFT ×1, ZOOM_IN ×1, REFRAME_DOWN ×1 | No supported named SFX | 8 |
| Lacy regression | No supported new motion | WHOOSH ×1 | 2 |

5 semantic motion events, 3 named sound candidates, 21 beats across six references. Impact/riser were not established in the real sample; synthetic signal/negative fixtures verify their detection paths. Do not invent them to fill the taxonomy. Coarse Bobby global zoom was not confirmed by dense full-frame fits; new evidence supports a panel reframe while the archived v2 prediction remains replayable.

Eight ±1s motion/sound evidence windows reference original cached media and exact event IDs. `sound_evidence.png` shows actual waveform/spectrogram windows for click and whoosh candidates. Current screenshots show the cut+zoom association and the coarse click candidate separately. The old cut_click_beat.png is retained as a superseded prototype debug artifact, not current evidence. None is human ground truth.

`false_positive_cases.json` separates guards and suspected calibration risks from human-confirmed errors (none labeled). Morphology-only whoosh can be music or ambience; listening is required. The prototype duplicate click bug and near-silence flux snap were fixed; source/native motion, speech consonant, periodic drum, ambient sweep, caption replacement and timing negatives are tested.

## Performance and storage

CPU-only measured missing-stage motion: 1.33–3.36s per video minute. Audio: 0.48–0.68s/min. Cached rerun: 36.5–51.8ms. Source-audio/artifact and association times are separate in runtime.json. No GPU invocation; GPU utilization and whole-machine CPU utilization were not profiled. FFmpeg is bounded to two decoding threads.

Stage JSON totals 2,748,750 bytes, 403.5 KiB/video-minute in this sample, excluding separate tiny fingerprint objects and debug PNGs. No sampled frame image is stored in the index. Raw held candidates dominate payload size; normal UI receives semantic projections only. Do not extrapolate this to an entire creator without measuring duration/content mix.

Cache key: media SHA + frozen result SHA + fused-v2 SHA + grammar SHA + source media SHA + motion/audio/stage versions + bounded sampling config. Stage records survive restart in existing CAS/registry; original inputs and old stage versions remain untouched. Cache-only reads reject incompatible context/version and fall back to v2; they do not silently recompute.

## Review integration and safety

Existing Teach IDEOGEN gains compound summaries and precise subsecond timing for these new event schemas. No page redesign. Motion, Audio and existing categories remain. Graphic motion uses Text & graphics. Priority scores emphasize useful uncertain beats, SFX, motion, B-roll and source cases; static layout comes last. Details/evidence remain collapsed. Fast play/pause AbortError is ignored rather than shown as a playback failure.

`regions` projects v5; `regions_v2`, `regions_v1` and raw retain historical views. Old human judgments remain attached to immutable old predictions. New IDs use motion_event_v1 / sound_design_event_v1 / editorial_beat_v1. Modality contract adds Editorial beats without changing existing verdict semantics. No review submission, profile generation, Editing DNA or CREATE activation was performed.

Frozen 12-reference queue remains available. Six examples have the new stage; other references retain compatible cached v2 projections. Prepared queue contains 126 primary items across the six examples. Human validation is the next step, not part of this run.

## Verification and operations

106 focused Python tests pass, including unchanged old v1/v2 reviews and predictions, real signal-to-classifier reachability, spectral duplicate identity, source/native fixture attribution, music/sting, compound timing, cache-only UI reads and append-only fixture reviews. Frontend tests/build and read-only browser checks pass. No real reviews submitted. Benchmark verifies original registry JSONL records and live collection documents unchanged; only new knowledge/cache artifacts are appended.

Reproduce selected cached examples:

```bash
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_motion_sound_design_v1.py
```

Review: Video Intelligence → Review → Teach IDEOGEN. Start with the cut+zoom beat and coarse click candidate screenshots, then listen to the whoosh candidates. Human validation should establish precision, origins and failure causes before further detectors or Editing DNA work.

## Limits

No measured precision/recall or subjective sound-quality claim. No verified real source-native/editorial motion attribution in this selection, no proven impact/riser or sting, and no reliable real graphic animation/subject-track/speed-ramp example. Sparse motion may miss very fast punches or panel-only effects. Missing OCR/object identity limits animation classification. Mixture fingerprints cannot reliably identify an isolated SFX under changing speech/music. Camera versus crop and preserved versus added audio remain unknown without independent comparison.

Loaded browser validation passed with12 references, zero page errors and zero review submissions. A background Instagram-sync POST was blocked by the browser test. Precise event timing is shown to milliseconds with an explicit approximation note. The development server used its existing reload mechanism; no collection reset, pause or explicit service-restart command was issued.
