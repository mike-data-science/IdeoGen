# Visual evidence repair and independent revalidation v1

## Status and safety

This is a bounded, label-blind **candidate**, not a replacement for production canonical v1.1. The promotion result is recorded in `artifacts/visual_evidence_repair_v1/independent_revalidation.json`. A failed gate leaves v1.1 and the existing Teach IDEOGEN queue unchanged. Editing DNA is not started.

The implementation adds three files of production/evaluation logic:

- `reverse_edit/visual_evidence_repair_v1.py`: sparse evidence extraction and candidate timeline/review projection.
- `video_intelligence/visual_revalidation_v1.py`: saved-label scoring, isolated from inference.
- `pipeline/benchmark_visual_evidence_repair_v1.py`: calibration, prospective rule freeze, one held-out evaluation, integrity checks and reports.

It reuses existing frame decoding, seam metrics, ORB/RANSAC crop matching, perceptual fingerprints, glyph geometry, registry/CAS, ASR timestamps and frozen source alignment. No discovery, download, matching, ASR, KEEP/REMOVE/MOVE, renderer, or worker changes are made.

## Frozen evaluation design

`frozen_split.json` selects all canonical WRONG/PARTIAL layout, caption/text and inserted-visual reviews, plus all comparable CORRECT controls. There are 80 selected reviews from 12 references: 41 calibration reviews from six references and 39 revalidation reviews from six different references. The original 185-review file, prediction hashes, baseline IDs and reference/media identities are preserved.

Calibration: Cris Carter Top Trends, Bobby Green/Arman, Khloe/Lamar, Ric Flair/Hogan, Anton, Boxer.

Revalidation: Baltimore Ravens, Cris Carter All-American, Mark Sanchez, Michael Jordan, Ric Flair/Wilt, Lacy.

**Independence limitation:** the preceding v1.1 human-constraint implementation used these reviews. This split is prospectively held out for the NEW repair rules, not historically unseen data. v1.1 is a human-assisted comparator and its agreement must not be described as detector accuracy on unseen videos. Candidate inference receives the frozen analyzer output and uncalibrated timeline, not reviews or corrected boundaries. Reviews enter scoring only after candidate construction. They enter the proposed review queue only to preserve previous confirmations/history.

After calibration, `--phase freeze-rules` hashes the candidate module, evaluator, benchmark runner, config and split. `--phase revalidate` refuses a changed freeze and refuses a second evaluation of the same holdout. No rule changes are made after held-out evaluation. A new experiment and a fresh holdout are required for subsequent tuning.

## Layout repair

Frame sampling is bounded to 128 reference frames, at width 320. It combines coarse 2-second samples with 250ms samples within one second of existing uncalibrated layout/visual boundaries. These are analysis resolution targets, not an assertion of 250ms boundary accuracy; frame limits can leave coarse regions sparsely sampled.

A split requires at least three neighboring samples with compatible orientation/seam, independent panel content, texture and sustained edge support. One seam alone stays UNKNOWN. Brief seam dropout can bridge only with compatible seam and persistent pane fingerprint evidence. A continuing established split can retain a weak terminal sample with structural/pane support. An internal cut is not itself a layout boundary.

Opening/closing estimates use sampled structural support, not a global timing offset or human-corrected boundaries. Supporting timestamps, seam geometry, uncertainty and child evidence remain available. Confidence is null when no calibrated probability exists. Full canvas coverage alone does not establish a talking head or source provenance. `presentation_state=SPEAKER_FULL` additionally requires cached face and source-match evidence.

This remains limited by the existing single-candidate seam extractor. A textured background, caption edge or weak seam can still cause false structure or abstention. Independent results determine whether it is safe to promote.

## Regional source identity

At most 32 reference anchor samples and 96 source frames are compared. Source timestamps come from existing cached alignment, with local offsets of -500/0/+500ms and a 750ms lookup radius. Source media is resolved by content SHA; verified bindings override ambiguous legacy source names. PROBABLE alignment may supply a search candidate, but regional matching never promotes the global source pair.

For canvas/panel crops, the existing ORB/RANSAC implementation supplies crop/scale-tolerant positive verification with spatially spread inliers. A perceptual similarity alone is not proof. Output includes source timestamp, normalized region, fit measurements, similarity and evidence refs.

`NON_SOURCE_VISUAL` requires independent cached ASR/audio anchoring and multiple textured local mismatches. A failed feature match without these anchors stays UNKNOWN. This output is still only an **inserted-visual candidate**, never automatic B-roll semantics. Different source camera angles, occlusion, sparse anchors and extreme crops can remain unknown or cause errors; false-inserted and abstention counts are reported separately.

## Provenance continuity

Provenance is tracked per canvas/panel independently of cuts and narrative source operations. Same-state supported samples can continue across internal cuts. A very short unknown gap can bridge only between independently supported inserted candidates; a positive return to source closes the inserted interval. No camera-angle difference is automatically called B-roll. SOURCE, INSERTED candidate and UNKNOWN remain distinct.

The candidate preserves source operations byte-for-byte in the in-memory structure and leaves audio, motion and text/brand evidence intact. Its non-overlapping primary segments carry independent layout, caption IDs, panel provenance and source-operation IDs. A KEEP operation can coexist with an inserted visual.

## Caption continuity and ownership

Existing lexical OCR anchors are reused first. Glyph geometry adds sparse presence/placement evidence without inventing words. Vertical/size affinity forms candidate lanes; shared lexical anchor identities reconcile phrase boxes and glyph lines belonging to the same caption system. Materially different positions/anchor populations remain separate. Persistent brand boxes and extreme lower-third geometry are excluded from promotion; an unanchored changing glyph lane remains CAPTION_CANDIDATE.

Short gaps up to 1.5 seconds bridge only when surrounding style/position evidence agrees and cached speech covers at least 80% of the gap. Long gaps remain explicit UNKNOWN. Directly observed intervals and supported bridges remain separate; placement distinguishes center, lower-middle and bottom. Color stays unknown unless observed. No text is generated for missing OCR samples.

When compatible cached lexical evidence is insufficient, at most eight selected frames use the **already-installed local RapidOCR weights**, with one intra-op thread pool bounded to two threads and no CUDA. There are no new weights, downloads, ASR, VLM, or LLM calls. Genuine OCR words are compared with nearby cached speech to anchor ownership. This is missing-evidence repair, not a full-video OCR rerun. Remaining broadcast/source-text ambiguity is reported rather than relabeled to fit saved answers.

## Cache and persistence

Content-addressed derived artifacts use the existing Dataset `media_knowledge` registry and CAS. Original source/reference/review rows are untouched. Stage keys include media/source SHA, frozen result/alignment identity, raw-extractor version, code hash, sampling config and installed OCR weight hashes. Compatible raw evidence can be reused for a fusion-only revision without decoding or OCR again. Raw extraction version must change when extraction/matching/sampling behavior changes. No frame images are persisted in the index.

Canonical v1.2 candidates remain explicitly versioned as `canonical_editing_timeline_v1.2_candidate`, with no automatic production activation. Original reviews and prediction hashes continue to address their original observations.

## Candidate revalidation queue

The exported queue asks about the changed whole layout, changed/unverified caption style tracks and supported regional visual-origin changes. It does not ask one question per fingerprint, OCR word or unknown source sample. It includes old/new interpretations, reason, evidence and `prior_human_review_preserved=true`. Unchanged confirmed captions/visual regions are skipped. These are proposed candidate questions, not submitted human reviews or an activated new UI queue.

## Metrics and promotion

Saved explicit label/range corrections define ground truth. Free-form ambiguous judgments are unscorable, not guessed negatives. Layout reports exact and compatible agreement separately; unspecified SPLIT cannot earn exact orientation credit. Captions report role, placement and an active-coverage proxy. This proxy does not prove dense ground-truth caption presence. Provenance reports source-native/inserted agreement, overlap, false-inserted rate and unknown/absent predictions. No recall is calculated.

Corrected boundary MAE uses matched intervals only, with missing matches reported separately and a paired cohort for promotion. Missing matches do not receive zero error. Reports retain old/new spans and signed human-relative boundary deltas. No global offset is applied.

Promotion requires non-regression in modality agreement, caption placement/coverage, false-inserted rate, missing boundary matches and paired boundary MAE, plus at least one genuine improvement. A failed gate keeps production v1.1. A passing gate still requires a manual evidence audit before activation.

## Commands and outputs

Run from the repository root with the existing environment:

```bash
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_visual_evidence_repair_v1.py --phase calibration
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_visual_evidence_repair_v1.py --phase freeze-rules
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_visual_evidence_repair_v1.py --phase revalidate
```

The last command is intentionally single-use for the frozen holdout. Completed reports live in `artifacts/visual_evidence_repair_v1/`. Runtime distinguishes first evidence construction, compatible raw-feature reuse, warm cache hits and pure projection. Peak memory is cumulative CLI-process RSS and excludes ffmpeg subprocesses.

Integrity checks compare original registry JSONLs and review hashes, validate frozen prediction hashes, preserve source operations, and record the active collection's read-only document digest before/after. A collection digest change alone could reflect legitimate ongoing processing; this task never schedules jobs or writes collection records.

## Editing DNA gate

Do not consume this experimental projection for automatic learning if revalidation fails. Human-confirmed original observations and trusted, undisputed source facts retain their previous meaning. This task neither creates Editing DNA nor activates learned CREATE styles.

## Measured outcome

**Promotion failed. Production remains canonical v1.1.** All 185 review records and prediction hashes validate; the live Double Coverage item-document digest is identical before/after. There are 66 passing focused tests, including the existing canonical/human-calibration regressions. No stage or commit was performed.

Held-out results, against the human-assisted v1.1 comparator:

| Measurement | v1.1 | Candidate | Interpretation |
|---|---:|---:|---|
| Layout exact/compatible label agreement | 7/7 | 7/7 | No improvement; three additional labels are unscorable |
| Layout mean temporal IoU | 1.000 | 0.405 | Temporal fragmentation remains; no corrected layout timestamps support a boundary MAE |
| Caption exact role agreement | 8/9 | 3/9 | Six candidate tracks remain ownership-unverified |
| Caption compatible role agreement | 8/9 | 9/9 | Includes CAPTION_CANDIDATE; not nine confirmed captions |
| Caption placement | 7/8 | 4/8 | Regression |
| Caption active-coverage proxy | 53.0% | 50.6% | Regression; not recall/dense caption ground truth |
| Caption boundary MAE, same three matched corrected intervals | 1.5ms | 6251.5ms | Regression; v1.1 already contains the human corrections |
| Provenance agreement | 19/19 | 5/19 | Fifteen of twenty candidate examples are unknown/absent |
| False inserted on explicitly source-native labels | 0/2 | 0/2 | Too few negative labels to establish general precision |
| Missing corrected provenance intervals | 0 | 4 | Abstention is not success |

Cris Carter Top Trends' three extraction-level caption lanes reconcile to one via shared lexical anchors, matching the one existing reviewed system. That calibration-only result does not erase the held-out caption failures. Bobby Green's structural candidate still fragments into 51 regions versus 17 human-assisted v1.1 regions. Baltimore has four candidate caption tracks versus one reviewed track; Mark Sanchez gains two unverified caption candidates but source provenance remains incomplete. These are failures to resolve, not improvements to advertise.

The post-evaluation source-input freshness audit records that the three verified Double Coverage pairs use the same source-match/alignment hashes as the current collection. Six other frozen examples now have newer cached matching artifacts in the live collection. They were not silently substituted or re-evaluated after seeing holdout results. Therefore this experiment must not be described as a measurement of the latest source-aware pipeline on all examples. The audit is `current_vs_frozen_source_inputs.json`.

All layout and B-roll WRONG/PARTIAL canonical observations are included. Caption selection concerns actual caption tracks; the four omitted WRONG/PARTIAL Caption/Text records are HEADLINE observations, outside caption-continuity repair. Older raw positive OCR-word reviews remain preserved but are not treated as independent caption-style ground truth.

Candidate projection averages 7.65ms/reference (max 33.31ms); a warm evidence request averages 35.18ms, with 12/12 warm cache hits. First held-out extraction averages 15.42s/reference, including decoding and local feature matching. First calibration extraction measurements are retained separately, up to 31.20s. Final fusion changes reuse compatible raw features for all six calibration references. Total sampled evidence covers 768 reference frames and 741 source frames across the twelve clips; peak CLI RSS is 646MiB, excluding ffmpeg. Existing OCR was invoked only for missing lexical evidence; no ASR, LLM, VLM or model downloads occurred. CPU/GPU utilization was not separately profiled.

There are **41 proposed changed/unverified questions** (17 calibration, 24 held-out), grouped as 12 whole-layout questions, 21 caption tracks and 8 provenance questions. They are exported but **not activated** in Teach IDEOGEN because the candidate failed promotion. No already-confirmed unchanged observation is intentionally requeued and no new reviews were submitted.

The single blocking gate for broad Editing DNA remains **independent visual-evidence reliability**: stable layout extents, correct caption ownership/placement and positive regional source identity have not jointly passed revalidation. Further work needs a prospectively frozen input set including the current cached alignment refs and fresh independently reviewed intervals; the same exposed holdout must not be repeatedly used for tuning. Do not change thresholds or copy review answers into general detector rules to force a pass.
