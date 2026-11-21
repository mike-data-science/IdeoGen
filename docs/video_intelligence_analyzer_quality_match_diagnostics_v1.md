# Analyzer Quality + Match Diagnostics v1

Read-only presentation over AnalysisCollectionV1, recorded source_match_v1 and operation eligibility. No analysis, alignment, acquisition, trust policy or threshold changes.

## Read-only boundary

`backend/analyzer_quality.py` opens the existing jobs DB with SQLite `mode=ro` and `PRAGMA query_only=ON`, takes a short transaction snapshot and closes it immediately. It reads optional review/performance JSONL directly and only reads a single hash-addressed source-match artifact when detail opens. It never initializes CollectionEngine/DatasetRegistry, registers artifact locations, writes caches or runs models. No records or stage checkpoints are updated.

The existing collection-detail response gains `quality`, so Overview and Insights reuse one summary response. Summary aggregation uses item metadata only: no full transcript, frame, ReferenceDNA or alignment payload for every video. Existing active collection polling remains parent-owned. The compact Matches list is paginated (12), filterable and cached by query. It is a deliberately labeled list snapshot; explicit Refresh updates it. Detail is fetched on open and cached for reopen. Native video evidence and alignment remain accessible through Open video evidence.

Additional read endpoints:

- `GET /api/video-intelligence/collections/{cid}/quality`
- `GET /api/video-intelligence/collections/{cid}/quality/references?stage=references&diagnostic=PROBABLE&offset=0&limit=12`
- `GET /api/video-intelligence/collections/{cid}/quality/references/{item_id}`

## Diagnostic mapping

Stored verdicts remain untouched. Derived categories: EXACT, PROBABLE, AMBIGUOUS, NO_MATCH, WAITING_FOR_SOURCE, INSUFFICIENT_TRANSCRIPT, INSUFFICIENT_AUDIO, ALIGNMENT_FAILED, OTHER.

Exact/probable/ambiguous recorded verdicts take precedence. Recorded waiting/recheck flags distinguish a pending source check from a failed search. Explicit unavailable/failed modality facts can explain missing transcript/audio. Fine alignment attempted without any retained accepted candidate maps to ALIGNMENT_FAILED; this does not assert a specific missing alignment percentage. Unchecked references remain separately counted, even if their list category is Other/not checked. Outcomes counts describe checked references only.

Funnel: references → transcript evidence ready → retrieved candidates → fine alignment **attempted**, followed by separate probable/exact outcomes. Probable is not a mandatory predecessor of exact; no stage invents successful alignment. Retrieval candidate count alone does not mean a candidate passed the retrieval gate.

## Evidence semantics

Text similarity is stored transcript-trigram overlap. Word/audio/visual values are recorded aligned-duration support ratios. These are not calibrated identity probabilities or quality scores. Missing measurements display Unknown. Recorded visual zero means no corroborated duration in that matcher output; it cannot distinguish absent detection from failed visual matching and does not mean “no visual content.”

Read-only exact gates mirror existing source_match_v1: total supported temporal coverage ≥90%, ASR-supported coverage ≥85%, audio-supported coverage ≥85%, with the existing competing-source ambiguity separation. No visual threshold is required by the current matcher. Below-gate probable examples are labeled CALIBRATION_CANDIDATE for inspection, not automatically promoted.

The matcher retains a shortlist and the winning accepted evidence, but does not preserve detailed losing-source fine-alignment scores for a failed search. Diagnostics cannot reconstruct those absent measurements without rerunning alignment, which this task does not do.

## Analyzer coverage

Per video: Transcript, Speakers, Audio, Scenes, Visual, Text/OCR, Motion, B-roll, Story, Source match, Reverse engineering.

States: COMPLETE, PARTIAL, UNKNOWN, NOT_AVAILABLE, FAILED, WAITING. COMPLETE reflects recorded available analysis—not perfect detection or transcript accuracy. Artifact presence alone is PARTIAL. Explicit UNKNOWN is never upgraded merely because an artifact exists; its unsupported ratio stays unknown. Final-only reverse reconstruction is PARTIAL for source/edit purposes. Earlier good evidence remains visible when a later stage fails.

Overview percentages count videos with COMPLETE or PARTIAL recorded evidence divided by eligible video count. They do not average unknown observations as zeros, estimate actual event frequency, or produce an overall quality/virality score. Counts of unknown/partial remain next to the bars. Source match/reverse engineering use reference-only denominators.

Ready for learning uses existing operation-specific eligibility (`eligible: true` only), verified pair verdicts, actual human-review IDs and raw performance snapshots. Downloaded/analyzed does not mean approved. Missing eligibility projections are explicitly counted.

## Double Coverage snapshot

Artifacts under `artifacts/analyzer_quality_match_diagnostics_v1/` freeze the read-only audit, examples and request counts. Live values naturally continue changing.

- 211 videos: 32 full sources, 179 references; only 3 source signatures indexed, 11 source media downloaded at the live check.
- 113 checked references; 66 not checked.
- Funnel: 179 → 114 transcript-ready → 89 retrieved → 89 fine-alignment attempts → 4 probable / 0 exact.
- Checked diagnostic outcomes: 4 PROBABLE, 22 NO_MATCH, 52 WAITING_FOR_SOURCE/recheck, 35 ALIGNMENT_FAILED; all other checked categories zero. No AMBIGUOUS example exists.
- Top blockers: 29 unindexed sources, 52 waiting/recheck references, 66 unchecked references.
- Strongest: Ric Flair “GOAT” → Ric Flair full episode. Temporal 88.08%, word 88.08%, audio 81.01%; fails temporal and audio exact gates.
- Mystic Zach/Cowboys: text retrieval 78.01%, fine word coverage 82.35%, fine audio only 11.43%. A high coarse audio fingerprint overlap (90.48%) is not fine audio verification.
- No evidence establishes that the entire source catalog is wrong, that thresholds should be lowered, or that all unmatched references lack a real source. The catalog is incomplete and rechecks are underway.

Potential controlled follow-up: inspect coarse audio-fingerprint specificity (some competing unrelated candidates also have very high overlap), fine alignment boundary coverage, and near-gate probable pairs against manually verified source/edit evidence. Keep current exact thresholds until that experiment is designed.

## Safety and tests

The existing analysis worker PID/start time was checked before/after; it remained the same and running. No collection pause/resume/retry action, stage rerun, worker routing or download command was issued. Read-only API tests assert the DB and registry remain unchanged, deny writes in the snapshot connection, ensure no engine initialization and no all-video evidence reads. Coverage/state/filter/detail/eligibility tests are deterministic. Browser checks verify one summary read, lazy detail, cached reopen, filters, keyboard focus, responsive width and no request loop. Production build passes; no full suite.

Browser screenshots use a frozen real collection metadata snapshot; writes are rejected and match detail requests use the live read-only diagnostic endpoint. Fixture acquisition status is neutral to avoid polling unrelated endpoints. They are not claims that collection progress stopped or that its actual worker disconnected.

Two recorded matching failures were local artifact-resolution failures (`no verified local copy`), distinct from the 33 attempted alignments without accepted coverage. These are diagnosed, not repaired. Existing source-match thresholds and workers remain unchanged.

## Snapshot coverage counts

Recorded means COMPLETE + PARTIAL; source-match/reverse denominators exclude full sources. Unknown-only coverage is displayed as Unknown, never 0%.

| Modality | Recorded | Complete | Partial | Unknown | Waiting |
| --- | ---: | ---: | ---: | ---: | ---: |
| Transcript | 117 / 211 | 116 | 1 | 22 | 72 |
| Speakers | 117 / 211 | 0 | 117 | 22 | 72 |
| Audio | 116 / 211 | 116 | 0 | 23 | 72 |
| Scenes | 116 / 211 | 116 | 0 | 23 | 72 |
| Visual | 113 / 211 | 14 | 99 | 26 | 72 |
| Text/OCR | 115 / 211 | 0 | 115 | 24 | 72 |
| Motion | 116 / 211 | 1 | 115 | 23 | 72 |
| B-roll | 0 / 211 | 0 | 0 | 139 | 72 |
| Story | 116 / 211 | 0 | 116 | 23 | 72 |
| Source match | 111 / 179 | 0 | 111 | 0 | 66 |
| Reverse engineering | 113 / 179 | 0 | 113 | 0 | 66 |
