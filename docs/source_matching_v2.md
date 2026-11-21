# Source Matching v2 — ASR-first cascaded retrieval

## Completed-run gate and preservation

Work began only after the queued Double Coverage pass completed. At the 2026-10-16 13:29 UTC freeze, all 211 items were COMPLETE and no matching/analysis stage was pending. The preceding pass ended at 12:14:54 UTC. PARTIAL collection status reflected public discovery limitations, not an active matching pass.

Original counts: **9 EXACT_SOURCE / 91 PROBABLE_SOURCE / 0 AMBIGUOUS / 79 NO_MATCH / 0 FAILED**, with 32 indexed full sources. The immutable original snapshot is `artifacts/source_matching_v2/initial/baseline.json`, SHA-256 `f30d3837f91a777185150149e2e6a75e27201f004607920685e770035de7cc37`, also registered as a content-addressed Dataset artifact.

The initial v2 iteration produced 9/92/78. Its complete predictions, baseline and application checkpoint remain under `initial/`. The refinement froze that completed state as a new baseline (`baseline.json`, SHA-256 `be09833c3b269fcf964f0a9dcbad424ed3034367de2899673f2dc00f6b4c2b07`). Its manifest links the earlier snapshot. Collection metadata references the baseline CAS chain; per-reference history retains old match/DNA and artifact references. No historical evidence was deleted.

## Production architecture

`CollectionEngine._match` uses the existing acquisition/analysis evidence through `matching_v2.source_match_v2`:

1. Reuse timed ASR, raw/vocal spectral signatures and visual signatures. Cache the source transcript index until signature identities change.
2. Normalize case/punctuation, conservative English numeric expressions, adjacent repeats and a small retrieval-only filler set. Stored speech and verifier wording remain untouched. Negation/content remain. Names/product terms benefit from rarity; no NER/embedding model is added.
3. Search source transcripts with weighted lexical support, rare terms, numbers and ordered phrases. After the strongest phrase, search residual reference words against the SAME source for up to four distant/reordered windows.
4. Return at most **three sources**, with original global source start/end times and text/ordered-phrase scores. Merge overlapping windows, preserve meaningful gaps.
5. Run existing local word alignment only on those windows; restore original source-word indices. Skip audio/visual when ordered evidence is insufficient: below 0.35 temporal coverage AND without >=0.50 matched-word coverage plus >=3 strong anchors. Word-count support avoids mistaking timestamp drift for total ASR failure.
6. Reuse cached vocal evidence, then raw audio. Audio that contradicts strong, unambiguous ASR localization cannot corroborate it; preserve rejected audio spans and reasons in `verification_scope.conflicted_audio_spans`. Reuse the existing 800ms offset compatibility rule. Cached visual work is deferred until audio provides no support.
7. Pass precomputed evidence to existing Reverse Edit fusion/continuity guards. The default `analyze` / `align_with_details` callers retain their old behavior. Full-source provenance remains available; an unsearched gap is never automatically a verified removal.
8. Persist via existing match and cached reverse/DNA projection paths. No download, ASR, separation, model or deep-analysis rerun is triggered.

### Two demonstrated verification bugs corrected

- A brief, contradictory spectral coincidence could suppress a much longer supported ASR span in windowed fusion. Such conflicts are now explicit and cannot masquerade as corroboration. Strong ASR can remain PROBABLE; disagreement cannot promote EXACT.
- A short audio anchor could tag an entire fused ASR span as audio-supported. V2 now caps audio coverage by the union of actual, unfused audio/vocal intervals, recorded as `independent_audio_coverage_v2`. A 500ms anchor cannot supply forty seconds of independent audio evidence.

Window bounds are stored in `verification_scope`, not added as an evidence kind: adding a descriptive kind could bypass existing vocal-only safety checks. Regression tests cover all three issues.

### Acceptance thresholds retained

Viability remains temporal coverage >=0.50; ambiguity remains competing viable coverage within 0.10. EXACT requires temporal >=0.90, transcript >=0.85 and audio >=0.85, without an ambiguous competitor. Audio duration accounting is stricter; thresholds were not lowered. Text alone cannot produce EXACT.

NO_MATCH requires a complete configured source catalog and a failed bounded search. Incomplete/truncated catalogs produce WAITING_FOR_SOURCE. Complete configured catalog does not prove every external episode is present. Existing verified EXACT pairs bypass reevaluation and cannot be downgraded by this migration.

## Caching and rechecks

Retrieval caches reference timed-transcript hash + source timed-transcript hash + retrieval version, including negative searches. Corpus rarity scores are recalculated from cached match indices without repeating unchanged pair searches. Fine alignment additionally keys source/reference evidence hashes, verifier version and exact window bounds. Corpus-dependent ranking scores do not invalidate fine caches.

Source-ready rechecks use the ASR index and existing source-revision/shortlist bounds. Existing EXACTs remain protected. Read-only rediscovery independently retrieved all nine original verified sources at rank 1.

## Real final results

| Verdict | Original completed run | Initial v2 | Refined v2, persisted |
|---|---:|---:|---:|
| EXACT_SOURCE | 9 | 9 | 9 |
| PROBABLE_SOURCE | 91 | 92 | 139 |
| AMBIGUOUS | 0 | 0 | 0 |
| NO_MATCH | 79 | 78 | 31 |
| FAILED | 0 | 0 | 0 |

Direct original→final transitions: **55 NO_MATCH→PROBABLE**, **7 PROBABLE→NO_MATCH**, 84 PROBABLE unchanged, 24 NO_MATCH unchanged, 9 EXACT unchanged. The refinement alone recovered 47 additional probable results without losing any initial-v2 probable result. There are **zero newly promoted EXACT pairs**; new probable sources are hypotheses, not human-validated true positives.

All 211 current items remain COMPLETE. All nine original EXACT item documents compare equal to the original frozen records, including their artifact references. No collection/worker restart or mass acquisition occurred. Persistence encountered a temporary SQLite lock and resumed from its item checkpoint without rerunning ASR/deep work.

### Remaining failures

`remaining_failures.json` reads existing fine-cache evidence only:

- 14: no credible ASR window;
- 11: bounded alignment below the unchanged minimum;
- 5: conflicted/incomplete alignment;
- 1: insufficient ordered ASR evidence.

An offline local sliding-window fallback was tested on all 14 retrieval misses. It recovered **zero**, so it was not adopted. This does not prove source absence; metadata/source-catalog and transcript audits remain necessary.

Seven original probable results remain regressions, not proven previous false positives. Prior evidence is preserved. Do not lower gates to restore counts.

### Trusted cached regressions

Ten curated Anton/Boxer/Lacy manual shorts retrieved and aligned to the correct source as PROBABLE; all twenty cross-source negatives returned NO_MATCH. No source was mislabeled EXACT. These are curated source-identity labels, not human validation of every predicted span; the negative set is small. See `gold_regression.json`.

## Timing and reduction

For 170 non-EXACT references: **159** fine source comparisons, **0.935/reference**, versus three previously (about 69% fewer). Mean selected source-window duration is **54.12s**, versus **2669.03s** mean full candidate source duration—about **2.03%** of source time searched.

The final benchmark invocation took **70.45s** including preparation/artifact persistence. Matching calls summed **41.16s**, with retrieval pairs already cached from prior validation and fine comparisons cold for this verifier version. Recorded stage totals:

| Stage | Total |
|---|---:|
| ASR retrieval | 484.63ms |
| Window search, warm cache | 0ms |
| Word alignment | 10,851.40ms |
| Vocal verification | 4.22ms |
| Raw audio verification | 1338.93ms |
| Visual verification | 0.82ms |

Serialization, cache-key hashing and reverse projections explain additional wall time; stage timers do not sum to invocation time. The separate persistence replay is excluded. The original latest-per-reference timing sum was **5530.84s (92.18min)** across historical runs/cache conditions. This is **not a controlled speedup claim**. Trusted Gold regression execution took 2.17s; no new ASR/model calls occurred.

## UI and reproduction

The existing lazy match inspector shows ASR-first retrieval, source title, global source window and passage count. Support is qualitative; scores stay in Technical details. No-match explanations distinguish absent retrieval from failed bounded verification. A diagnostic calibration suggestion requires every signal to be within 0.05 of its gate; weak-audio probable results are not recommendations to lower thresholds. This projection does not change matcher gates.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=pipeline:. \
  .venv/bin/python pipeline/benchmark_source_matching_v2.py
```

Default benchmark mode reads frozen input and writes derived CAS artifacts/caches only. `--apply` explicitly replays normal persistence, validates baseline/verifier identity, requires quiescence, takes the existing worker lock, preserves EXACTs and checkpoints per item. It never starts discovery/download/ASR/deep stages.

Focused tests, production build and browser checks are recorded under `artifacts/source_matching_v2/`. The inspector makes one detail request on open and reuses it on reopen. No full suite was run.

## Next limitation to resolve

Independent audio corroboration remains weak for edited/musically overlaid speech, and some transcripts may lack their real source episode. Review the remaining hypotheses and seven regressions against playback before any calibration. Four-window limits, English number normalization and lexical (not semantic-model) retrieval remain explicit limits. No claim of professional edit transfer follows from source matching alone.

## Lightweight collection overview

The normal collection GET previously invoked the complete dry-run artifact reader, reopening every transcript/signature. Its local HTTP measurement was 14.50s. The UI projection now calls `collection_preview(..., lightweight=True)`, checking recorded checkpoint metadata and nonempty local objects without reopening analysis payloads. The measured HTTP request became 2.51s; source/cache/transcript/analysis/deep counts and duration estimates were unchanged. Separate local phase timings are saved in `collection_overview_performance.json`.

This UI preview explicitly reports `evidence_basis: REGISTERED_NONEMPTY_LOCAL_CHECKPOINTS`; it is not a fresh integrity/compatibility audit. Missing/zero-byte objects do not count. Transcript readiness additionally requires recorded available/partial coverage; absent evidence remains unconfirmed. Operational dry-run/creation preview keeps the default full reader and existing behavior. Scheduling, acquisition, matching policy and analysis state are unaffected. These are single local latency measurements, not an SLA or controlled collection throughput result.
