# Regional source provenance v1

## Scope

This experiment answers only whether visible pixels derive from the currently matched source: `SOURCE_MATCH`, `INSERTED_VISUAL`, or `UNKNOWN`. It does not infer B-roll semantics, alter source matching, or modify captions, motion, audio, source narrative operations, human reviews, or production canonical v1.1.

Entry point: `reverse_edit.regional_source_provenance_v1.build_provenance(assets, frozen_entry, cached_result, uncalibrated_layout)`.

## Evidence and cascade

1. Read frozen **current** collection source-match/alignment ArtifactRefs and the matching CAS media. Gold examples use their existing verified media binding and cached alignment. NO_MATCH or missing alignment remains explicit; there is no global brute-force fallback.
2. Sample at most 32 reference frames and 96 aligned source frames. Source comparisons use the cached expected source position and local -500/0/+500ms samples within a 750ms radius. FFmpeg decodes local windows at 4fps, 320 pixels wide; analysis is sparse, not dense 30fps processing. Sampling is driven by cached detector/layout boundaries and coarse coverage, never human-corrected timestamps.
3. **Stage A:** independent perceptual/difference hashes, low-resolution luminance and edge correlation accept clear global copies. Low-information flat frames cannot establish identity. A global mismatch alone is never insertion evidence.
4. **Stage B:** reuse the existing ORB, descriptor ratio test and affine RANSAC. Measure inlier spread in the **displayed reference region**, rather than requiring a universal source-pixel span. Check transformed appearance using transient grayscale canvases and robust correlation, to reject geometrically matching repeated text/logos on unrelated content. The canvases are not saved. A plausible partial geometric fit that fails verification stays UNKNOWN; it is not a negative.
5. No embedding fallback is enabled. No new model, ASR, VLM, LLM, OCR or audio processing is introduced.

The global source-match verdict/confidence is preserved separately from these local measurements. Local scores are measurements, not calibrated probability; `confidence` remains null rather than fabricated. Each observation records source timestamp, expected timestamp, offset, temporal anchor ID, source-match confidence, geometry/appearance evidence and reason.

## Regional evidence

Always evaluate canvas, top, bottom, left and right. Existing uncalibrated panel boxes replace default half-frame boxes where supplied. Per-panel source identity can support an independently proposed split, but does not create a layout classification.

All regional alternatives remain available. The canonical-compatible `visual_provenance_track` uses only the canvas or panels selected by existing layout evidence, avoiding five overlapping primary rectangles. Layout, captions, motion, audio and source story operations remain separate. Two source-matching panels never imply inserted footage.

## Temporal provenance

A source match needs strong image evidence. A local mismatch becomes INSERTED_VISUAL only with reliable source/timing support and at least two neighboring mismatches spanning 750ms. A PROBABLE global match requires independent cached audio/ASR timing plus a positive visual match somewhere in the reference before negatives may become inserted candidates. No new audio/ASR work is run.

Short uncertainty can bridge only between consistent states. A single noisy sample does not switch a stable state. Internal cuts do not terminate provenance; a positive return to source does. Long unsupported gaps remain UNKNOWN. Tracks retain observed intervals, inferred short gaps, supporting timestamps, evidence refs and boundary uncertainty. This is local provenance, not proof that a visual never occurs elsewhere in a long source.

No image/video subtype is asserted without additional evidence. In particular, an inserted candidate is not automatically B-roll, and an unmatched camera angle may remain UNKNOWN.

## Cache and storage

Use existing Dataset CAS and registry contracts. Cache identity includes media SHA, timestamp, normalized bbox and algorithm version. Persist compact hashes, 16×16 luminance/edge signatures and compressed ORB descriptors/quantized keypoints. Signature and ORB payloads have separate immutable refs; expensive features are requested only after Stage A is inconclusive.

The result cache additionally keys current alignment/source ArtifactRefs, configuration, code, raw baseline and layout input. A restart reuses signatures and descriptors; a full result hit avoids decoding entirely. No media copy, frame-image collection, second acquisition database or model cache is created. Derived provenance results are registered using the existing `media_knowledge` temporal-fusion contract.

## Validation design

`benchmark_split.json` freezes all twelve reviewed references, original review hashes/lineage and the latest cached source inputs before implementation evaluation. Calibration: Baltimore Ravens, Mark Sanchez, Khloe/Lamar, Lacy. Holdout: Bobby Green, both Cris Carter examples, Ric Flair/Hogan, Ric Flair/Wilt, Michael Jordan, Anton and Boxer. Split unit is the whole reference.

All 31 existing B-roll/provenance review judgments are retained. Only explicit visual-origin judgments are scored. Source KEEP facts and “speaker fills frame” layout labels are **not** manufactured into visual provenance ground truth. Ambiguous corrections stay unscorable. No human reviews are submitted by this runner.

Historical limitation: these clips were used in previous calibration tasks. They are prospectively held out for this implementation, not historically unseen media. Current cached source inputs are frozen before either phase, unlike the preceding experiment that used stale alignments on several examples.

The comparator is the previous **failed visual-repair experiment on the same cohort**, not human-corrected canonical v1.1. Its artifact hashes are frozen too. Improvements can reflect both fresh alignment inputs and local verification changes; this experiment cannot isolate their causal contributions.

Saved split judgments generally do not identify exact panel boxes. Report unspecified-panel visual-origin agreement separately and leave real panel-identification accuracy unavailable. Synthetic known-source/crop/split tests establish controlled behavior, not real-world panel accuracy.

Metrics report strict agreement including abstentions, class agreement, false SOURCE_MATCH on inserted labels, false INSERTED_VISUAL on source-native labels, temporal IoU, corrected start/end error and missing boundary matches. No recall or fabricated dense ground truth is reported. An absent boundary estimate is not zero error. Overlap is measured against saved review intervals and is not frame-accurate annotation.

Before the held-out phase, material improvement was defined as at least two additional correct judgments and ten percentage points higher strict agreement, with no increase in either false-provenance rate. This is an experiment gate, not a change to production matching thresholds. An additional input-coverage cohort reports intervals with a source media binding and cached alignment covering at least half their duration. It separates unavailable timing/source evidence from classifier behavior; the full-cohort result remains visible.

The evaluator uses canvas evidence for full-frame judgments. For split judgments without panel-specific labels, it checks whether either panel supports insertion or both panels support source identity for at least half the reviewed interval. This does not establish which particular panel the human intended. The old experiment is evaluated with exactly the same logic. Every original review and prediction hash remains unchanged.

## Run and safety

```bash
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_regional_source_provenance_v1.py --phase calibration
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_regional_source_provenance_v1.py --phase freeze-rules
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_regional_source_provenance_v1.py --phase holdout
```

The held-out phase checks frozen code/config/split/comparator hashes and refuses a second evaluation. Original review/registry JSONLs are checked before/after; only additive derived knowledge and local cache records are allowed. The active collection is opened read-only and its document digest is recorded before/after. Nothing is staged or committed.

After one held-out pass, stop. If there is no material improvement without increased false provenance, keep v1.1 and write `research_needed.md` with demonstrated failure classes. Do not stack new thresholds or tune on the holdout. Even a promising small-set result does not automatically replace the production timeline.

## Outputs

See `artifacts/regional_source_provenance_v1/` for frozen inputs, metrics, per-reference results, experimental tracks, regional examples, failure causes, runtime/storage measurements, source changes and exact Git status. Runtime distinguishes initial extraction, local comparison, compact-object persistence and result-cache replay. CPU-first execution uses two OpenCV threads and two FFmpeg decode threads; GPU is not used. Process RSS excludes subprocess memory.

## Final measured decision

**Failed material-improvement gate. Stop implementation and retain canonical v1.1.**

| Holdout measurement | Previous failed experiment | Regional v1 |
|---|---:|---:|
| Strict reviewed-hypothesis agreement | 0/19 | 0/19 |
| Source-native agreement | 0/3 | 0/3 |
| Inserted agreement | 0/16 | 0/16 |
| False inserted on native controls | 2/3 | 0/3 |
| False source on inserted hypotheses | 0/16 | 0/16 |
| UNKNOWN | 17/19 | 19/19 |
| Input-covered cohort agreement | 0/10 | 0/10 |

The safer negative behavior is abstention, not demonstrated accuracy. Nine held-out intervals are Ric Flair/Wilt with no source match. Two of the three source-native controls have no sampled reference frame inside their reviewed interval. The third has strong crop geometry and registered appearance but fails the frozen inlier-fraction gate. No threshold was changed after observing this failure.

Real panel-identification accuracy is unavailable: existing reviews do not label exact panels independently. Eight corrected held-out boundaries have no estimate, so start/end error is unavailable, not zero. Regional/canvas consistency also fails: 64 sample/panel warnings require a spatial-support audit before any integration. These warnings are not fabricated human labels.

Calibration shows limited useful behavior: Mark Sanchez's two explicitly source-native controls are recovered (0/2 to 2/2), while three of five Baltimore inserted hypotheses agree. Baltimore's first candidate is 8.750–11.750s against the saved 8–12s review interval. Overall calibration agreement falls from 6/11 to 5/11. These calibration cases are not independent successes.

There are 63 passing focused tests, including 15 new matcher/cache/evaluation tests. Controlled crop, scale, overlay, regional, temporal and shared-text negatives pass; synthetic success does not override the failed real holdout.

Twelve references used 249 reference frames and 510 local source frames. Mean first-run cost is 33.83s/reference (13.22–54.50s), with 126.76ms/local regional comparison including feature/cache work. Warm result replay averages 5.60ms with 12/12 hits; first-run and warm latency are not interchangeable. Source matching did not benefit from Stage A accepts in real examples (zero); Stage B ran for 910 regional queries. Unique compact signatures occupy 66,399,935 bytes in 3,166 CAS objects. Peak CLI RSS is about 367MiB, excluding ffmpeg. No GPU, ASR, OCR, LLM, VLM or model downloads were used.

All 185 reviews and prediction hashes remain valid. Original registry rows and live collection document digest are unchanged. New derived cache/knowledge records are additive and explicitly versioned as experimental; no production caller consumes this version automatically. No UI, downloader, worker, captions, motion, audio or KEEP/REMOVE/MOVE changes were made.

`artifacts/regional_source_provenance_v1/research_needed.md` contains the exact failures and targeted questions. Do not start Editing DNA or another heuristic pass automatically.
