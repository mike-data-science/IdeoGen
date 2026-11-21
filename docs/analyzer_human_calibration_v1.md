# Analyzer Human Calibration v1

## Scope

Adds an append-only human judgment layer over the twelve frozen Analyzer
Multimodal v2.6 references. No Analyzer decisions, source matching thresholds,
ASR, Editor Brain, CREATE, templates or renderer are changed. No detector/model
is run or installed. The active collection/worker is not paused or restarted.

## Immutable prediction baseline

`calibration_baselines_v1.jsonl` lives in the existing Dataset Registry. Each row
contains reference/population identity, duration, optional collection/item route,
media hash, and content-addressed refs to the exact original DNA, timeline,
operations and full result JSON. Existing source-match, Reverse Edit and validated
gap objects are also frozen when available. Gold has no standalone source-match
artifact in this input; its existing paired reverse/gap evidence remains distinct.

Baseline IDs bind the exact output bytes and source-evidence hashes. Freezing
reuses files under `artifacts/analyzer_multimodal_v2/`; no regeneration occurs.
`review_baseline.json` records the source file hashes. Originals are never edited.
Every review read/write verifies frozen CAS hashes and agreement between the
result and its DNA/timeline/operations. There is no read-time inference fallback.
Media is the existing cached final reference, never a source video guessed by name.

## MultimodalObservationReviewV1

Canonical append-only file: `multimodal_observation_reviews_v1.jsonl` (created on
first actual human submission). Fields:

- review_id, baseline_id, observation_id, reference_id, modality;
- immutable prediction, prediction_sha256, prediction_confidence;
- human_verdict: CORRECT / INCORRECT / PARTIAL / UNVERIFIABLE;
- optional corrected_label and paired corrected_start_ms/corrected_end_ms;
- notes, optional false_positive_cause, reviewer, server reviewed_at (timezone);
- schema_version.

The server takes predictions/confidence from the frozen baseline, not request
payloads. It rejects stale baseline/hash IDs, unrelated observations, blank
reviewer names, invalid verdicts, out-of-video/reversed corrections and unknown
causes. Correct/unverifiable judgments cannot contain corrections. Registry
append validation repeats prediction binding even for direct library callers.
Files use the existing advisory lock, flush and fsync. Earlier rows remain intact.
The last appended judgment for a baseline/observation is the current view;
server timestamps are audit evidence rather than a client-controlled ordering key.

Reviewer names are self-reported within the existing application access boundary;
this does not add independently authenticated reviewer accounts. No AI-generated
or browser-test judgment is written to the real registry. Observation approval is
not whole-reference approval and does not change ReferenceDNA trust/eligibility.

## Review experience

Video Intelligence → Analyze → reference detail → **Review observations**.
Alternatively Video Intelligence → Learning → **Double Coverage editing profile**
→ Review queue. All twelve frozen references, including Gold, are playable through
the existing CAS media. Choose modality, click prediction to seek, inspect its
range/confidence/evidence and choose Correct / Partial / Wrong / Cannot verify.
Partial/Wrong reveal a small type/time correction form. Wrong includes a cause.

The inspector remains a bounded scrolling workspace. Timeline clicks seek and
select the corresponding review modality. Queue pages contain at most20 entries.
Only the opened reference fetches observations; switching modality does not
refetch. Reviews use explicit POST; opening tabs/learning never writes labels.
The Learning refresh button recomputes from durable reviews. Partial corrections
stay visible for adjudication; they are not silently promoted to full confirmation.

## Precision and confidence

Per modality: Motion, B-roll, Caption/Text, Music, SFX, Layout, Source/Edit operations.
Counts report current reviewed predictions and append-history count separately.
Strict precision = CORRECT / (CORRECT + PARTIAL + INCORRECT). UNVERIFIABLE is
excluded from that denominator and reported separately. With no verifiable labels,
precision is null. Partial has no arbitrary fractional weight. No recall is
computed because there is no exhaustive negative/missed-event ground truth.

Confidence buckets are HIGH >=.85, MEDIUM >=.60, LOW <.60, UNKNOWN for unavailable
confidence. They summarize detector support against human labels; these boundaries
are report buckets, not changed detection/matching thresholds. Fewer than20
verifiable examples yields INSUFFICIENT_EVIDENCE. Larger samples recommend manual
calibration inspection; no automatic threshold update is implemented.

Wrong-prediction causes are human-selected: scene-boundary confusion, camera vs
editorial motion, OCR duplication, caption/headline confusion, visual mismatch
mistaken for B-roll, audio transient misclassification, music/speech overlap,
layout false positive, source alignment uncertainty, other. No root cause is
invented from confidence alone.

## ValidatedReferenceDNAViewV1

Contains confirmed observations with their review IDs, high-trust source facts,
held observations grouped by UNREVIEWED/INCORRECT/PARTIAL/UNVERIFIABLE, and original
trust/eligibility. Only CORRECT predictions enter confirmed observations. Wrong
corrections remain held, even when a corrected label was supplied. A future
adjudication can append another explicit judgment; it cannot overwrite prediction.

Existing source operations qualify as high-trust facts only with verified paired
scope and VERIFIED operation state/source span. The v2 frozen operation builder
already requires hash/identity-bound validated gaps. SUPPORTED KEEP/MOVE is not
silently made VERIFIED. Disputed/partial/unverifiable facts are withheld from
this fact path; an incorrect human label cannot be bypassed via cached alignment.

## Current real evidence (2026-10-16 UTC)

12 references frozen: Double Coverage9, Anton1, Boxer1, Lacy1. **0 human observation
reviews; 0 confirmed observations; precision unknown in all seven modalities.**
No empirical detector false-positive cause or confidence calibration conclusion
is available. This is an intentionally honest empty calibration baseline.

993 predictions are available for review (see review_queue.json for per-reference
and per-modality counts; regenerate the report for the authoritative current sum).
The source-paired reconstruction set has6 references. Verified internal removal
facts are available in4: Ravens, Anton, Boxer, Lacy. Their source selection/opening
remains PARTIAL; unreviewed presentation dimensions remain UNKNOWN. Mechanical
verification is not a human professional-quality judgment.

## Operations, artifacts and portability

```bash
cd /data/IDEOGEN
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_analyzer_human_calibration_v1.py
```

This idempotently registers frozen baselines, persists versioned profile snapshots
and exports current reports under `artifacts/analyzer_human_calibration_v1/`.
It never creates human labels. Runtime truth is in the registry and CAS, not the
export folder. Individual review/profile snapshots survive process restart.

Existing registry snapshot/backup traversals include the three new optional
collections and all referenced hashes. Older backups/registries without these
files remain readable. The portable restore toolkit includes the new record
contract. No full cloud backup is claimed by this task; run the existing approved
backup workflow before replacing the VM.

API under `/api/video-intelligence/learning/calibration`:

- GET base: lightweight structured report/queue/profile, no frame/transcript dump;
- GET `/references/{reference_id}`: one opened frozen prediction inventory;
- POST `/references/{reference_id}/reviews`: explicit append, then profile snapshot;
- GET `/references/{reference_id}/media`: existing content-addressed final media.

Profile snapshot failure does not lose a successful review or invite resubmission:
the response marks snapshot persistence pending; the deterministic report remains
rebuildable from canonical reviews. Snapshot provenance binds the exact review
IDs used, avoiding later concurrent labels being attributed to an older report.

## Validation and limits

49 focused backend tests, seven frontend workspace tests, real-data hash checks,
a successful production frontend build and one
Chromium interaction test cover this workflow. Browser-test submissions are
intercepted locally; real review history remains unchanged. Playback media range
availability is checked separately; automated tests do not pretend to judge sound
or professional visual quality. See test logs and screenshots in the export folder.

Main evidence gap: a human still has to watch and judge predictions. Sparse OCR,
layout and overlapping text tracks may be wrong; no detector is modified without
those labels. The prediction queue supports event selection even when timeline
markers overlap. Negative annotations/missed events are needed for recall or
creator-wide absence/frequency claims.
