# Source Match Calibration Benchmark v1

## Decision

**CALIBRATE_LATER. INSUFFICIENT_EVIDENCE for a safe threshold adjustment.**

Production matching and thresholds are unchanged. This is a cached-evidence, offline benchmark, not a matcher replacement. No media decoding, downloads, ASR, Reverse Edit execution, model calls, collection writes, or worker actions were performed.

The benchmark is **not calibration-ready**: cached trusted positive alignments exist, but cached fine alignments for the wrong-source controls do not. Reporting perfect precision or concluding a relaxed EXACT gate is safe would be unjustified. The Double Coverage catalog is also incomplete. Existing alignment algorithms/versions and explicit source declarations must not be confused with independent human judgments of matching accuracy.

## Reproduce

```bash
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_source_match_calibration.py
PYTHONPATH=pipeline:. .venv/bin/python -m pytest pipeline/tests/test_source_match_calibration_v1.py -q
```

The script reads Gold files directly and snapshots the collection through the existing SQLite `mode=ro`, `query_only=ON` reader. It never constructs the collection engine or DatasetRegistry. Output is confined to `artifacts/source_match_calibration_v1/`. Re-running refreshes the live snapshot; the collection may legitimately advance between runs.

## Production policy audited

`pipeline/ideogen_pipeline/video_intelligence/automated/matching.py:source_match`:

1. Retrieve top 3 source signatures (bounded configuration allows 1–20).
2. Fine alignment only when retrieval score >= 0.28.
3. Accept comparisons with temporal alignment coverage >= 0.50.
4. Sort by temporal coverage, retrieval score, source ID.
5. If the two best accepted coverages differ by < 0.10: **AMBIGUOUS**.
6. Otherwise **EXACT_SOURCE** requires temporal >= 0.90, transcript >= 0.85, audio >= 0.85.
7. Accepted below exact gates: **PROBABLE_SOURCE**. No accepted comparison: **NO_MATCH**.

The benchmark copies only this small gate predicate for offline sweeps; a regression test replays the real production function with stubbed, cached-style evidence to check equivalence. No production function or gate is edited. The source SHA-256 is recorded and checked before/after the run.

### Signal interpretation

- Retrieval score: available weighted mean of coarse audio fingerprint overlap (0.5), transcript trigram overlap (0.4), optional speaker embedding (0.1). These are retrieval signals, not identity proof.
- Temporal, transcript, audio, visual coverage: production `alignment_evidence`, based on union of accepted final-video intervals divided by final duration. **Transcript coverage is not literal percent of matching words.**
- Audio coverage includes spectral/raw/vocal evidence; the benchmark records supported evidence kinds, not invented separate vocal scores.
- Visual coverage 0 means no accepted visual corroboration, not no visual content.
- Candidate rank, duration relation, gap diagnostics, artifact paths/hashes, and existing confidence/evidence remain available in JSON. Missing fine alignment is `null`/UNEVALUATED, never 0.
- Losing fine alignments are not retained by the collection matcher. Their absence prevents reconstructing all ambiguity checks or complete retrieval→alignment performance from saved winners.

## Evaluation set

| Group | Count | Label/evidence |
|---|---:|---|
| Anton manual 01–05 | 5 | Curated exact-source manual Gold, saved alignment |
| Boxer manual 01–02 | 2 | Curated exact-source manual Gold, saved alignment |
| Lacy manual 03–05 | 3 | Curated exact-source manual Gold, saved alignment |
| Cross-recording wrong sources | 6 | Each import-manifest reference paired with the other two unrelated Gold source recordings |
| Double Coverage stress cases | 2 | Ric Flair GOAT; Mystic Zach/Cowboys; **unlabeled**, excluded from supervised metrics |

The first three positive recordings are tied to the existing persistent import manifest. Additional manual shorts use their curated exact-source artifacts and matching cached signature media names. This is provenance-based source ground truth, not newly reviewed matching labels. Same-topic or same-creator wrong-source **independent labels and cached fine alignments are not available** in this inspected set. Do not fabricate them.

The six negative controls are not merely absent-text controls: coarse retrieval scores are about 0.46–0.54, above the 0.28 fine-alignment gate, despite being different recordings. All six therefore need cached/new authorized fine alignments before false-EXACT safety can be measured. They are included as pending hard controls rather than falsely declared rejected by production.

### Current threshold replay — conditional pair gates

| TRUE_PAIR result | Count |
|---|---:|
| EXACT | 1 |
| PROBABLE | 6 |
| AMBIGUOUS | Not reconstructable without competing fine alignments |
| NO_MATCH | 3 |
| Wrong-source fine alignments unevaluated | 6 |

Gate-only confusion counts: **TP 1, FN 9, FP 0, TN 0**, with **6 unevaluated negatives**. Conditional positive recall **10%**, F1 **18.18%**. Arithmetic precision on the measured positive-only subset is 100%, but **validated precision and false-positive rate are unknown**, explicitly null in JSON. These are not end-to-end production metrics. No negative has been measured well enough to claim zero false positives.

The importer's EXACT designation establishes a caller-supplied pair; it was not used as a classifier prediction. Positive replay uses actual cached alignment features. Boxer manual01 passes all gates. Several other pairs lack sufficient independently supported audio/word coverage even though their provenance identifies the source.

## Offline sweep

25 combinations: temporal 0.80 / 0.85 / 0.88 / 0.90 / 0.92 × audio 0.70 / 0.75 / 0.80 / 0.85 / 0.90. Word gate remains 0.85, retrieval/acceptance/ambiguity policy unchanged.

Across cached positives, relaxing temporal/audio does **not recover another EXACT**: TP stays 1 for audio gates through 0.85; raising audio to 0.90 loses the one EXACT. Word coverage or much weaker audio is limiting the other examples. Negative false-promotion effects cannot be quantified without their fine evidence. This does not justify changing global gates.

### Ric Flair — GOAT

Frozen observed case `collection_item_21df6e7b44772e`:

- Temporal/transcript coverage 0.880804; audio 0.810076; visual 0.
- Current pair gates: PROBABLE.
- Temporal 0.88 + audio 0.80, with word 0.85: **would pass the EXACT pair gates**.
- Nine of the 25 relaxed cells pass this pair. This does not independently verify identity or replay missing competing alignments.
- We cannot establish that those same gates avoid false EXACT elsewhere; negative fine alignments and independent labels are missing. Do not promote manually.

### Mystic Zach — Cowboys

Frozen case `collection_item_3e4bc91da4c472`:

- Temporal 0.832124; transcript coverage 0.823503; audio 0.114326; visual 0.
- Remains PROBABLE under every sweep cell; word and especially audio support fail exact requirements.
- Strong text/coarse audio-hash overlap is not sustained fine audio alignment.
- This is a weak-alignment stress case, **not a ground-truth wrong-source negative**. It is excluded from precision/recall labels.

## Double Coverage: catalog completeness versus matcher quality

Snapshot: **2026-10-15 09:10 UTC**, RUNNING, 179 references, 32 sources, **7 indexed**, 13 source media downloaded. The earlier supplied observation had 3 indexed and zero EXACT; the collection naturally progressed without any action by this benchmark.

Funnel: **179 → 114 transcript-ready → 89 retrieved → 89 attempted fine alignment → 14 PROBABLE, 2 EXACT**. An attempt is not proof that fine alignment succeeded.

Diagnostic partition in the saved snapshot:

| Outcome | Count |
|---|---:|
| EXACT | 2 |
| PROBABLE | 14 |
| Unresolved/deferred because source availability changed | 63 |
| NO_MATCH with incomplete catalog | 32 |
| Artifact unavailable/hash-invalid | 2 |
| Unchecked | 66 |

**25/32 sources not indexed.** At least 63 items have explicit pipeline deferral/recheck flags; another 32 NO_MATCH outcomes were assessed against an incomplete catalog. Thus 95 unresolved assessments are exposed to catalog incompleteness, not 95 proven missing true sources. The actual number whose correct source is absent is **unknown**. Do not put these unlabeled outcomes into FN counts. PROBABLE/EXACT remain distinct even when a new catalog revision schedules rechecking.

Two newly recorded EXACTs have approximately 98.73% and 99.10% temporal coverage. They are production verdicts, not independently labeled benchmark positives.

## Artifact failure audit

| Reference | Registered signature | Current finding |
|---|---|---|
| Mike Tyson Mad (`collection_item_57d581b2059aeb`) | `d375e8cf…` | Registered canonical file exists, **0 bytes**, SHA mismatch |
| DeSean Jackson / Andy Reid (`collection_item_58f290de95a54c`) | `bae6b96e…` | Registered canonical file exists, **0 bytes**, SHA mismatch |

`DatasetRegistry.resolve_local_asset` checks every registered locator against its SHA and correctly raises “no verified local copy.” Both locators point to this VM's canonical object store, so this is **registered object corruption/truncation**, not evidence of a foreign-path portability error. The process that emptied the files is **not established**. No evidence proves a laptop synchronization cause. `Assets.put` can hard-link staged files, which is a possible mutation hazard, not a demonstrated cause of these two events. No repair, re-registration, re-analysis, or retry was performed.

## Recheck plan — not wired by this task

Existing `_queue_source_rematches` already uses a catalog revision derived from source identity/signature hashes and skips an unchanged revision. A changed catalog can still repeat alignments against old shortlist sources.

For a future controlled change:

1. Trigger on a new indexed source or changed transcript/signature/analyzer version hash; coalesce changes.
2. Recheck WAITING_FOR_SOURCE and NO_MATCH_WITH_INCOMPLETE_CATALOG, plus existing probable/ambiguous rechecks as supported today.
3. Run cheap retrieval against the updated catalog, top-K=3. Use the existing bounded matching queue.
4. Cache each fine comparison by **reference artifact hashes + source transcript/signature hashes + matcher/version hash**, including negative results.
5. Reuse unchanged pair results even if an unrelated source enters the catalog; align only cache misses.
6. Hash the sorted catalog inputs to deduplicate scheduling. The pure `recheck_key` helper demonstrates deterministic keys but does not schedule or write jobs.

## Future calibrator

A deterministic policy remains appropriate. Ten provenance positives and zero fine-evaluated negatives are insufficient for logistic regression, LightGBM, or a pairwise model. First label same-creator/wrong-episode and similar-topic hard negatives with a completed source catalog, preserve all top-K fine comparison features, and split evaluation by source/creator. Later consider a regularized logistic calibrator only if independent held-out data demonstrates a benefit, with false EXACT rate as the primary constraint. No ML implemented.

## Validation and safety

14 focused tests cover real cached Gold reads, production-predicate replay, weak audio, missing-source separation, pending-probable distinction, offline sweep/input immutability, missing evidence abstention, ambiguity, artifact separation, deterministic recheck hashes, unchanged Gold/policy hashes, and a byte-identical read-only fixture database snapshot. No full suite or frontend build: no frontend or production code changed.

Outputs: `benchmark.json`, `threshold_sweep.json`, `hard_cases.json`, `doublecoverage_snapshot.json`. Production policy SHA-256 is embedded in the first two. Real collection data may advance independently; no claim is made that a running database remains byte-identical.
