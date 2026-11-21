# Experiment roadmap v1

## Order and limits

These are **five bounded proposals**, not jobs started by this audit. Run E1 first. E2 is the prerequisite for E3; E4 and E5 can follow independently once their inputs/labels are frozen. Do not implement every comparator simultaneously.

The existing 12-reference set is a regression/development set now. Prior reference-level holdouts were repeatedly exposed during successive repairs. Do not reuse their scores as independent confirmation of the next architecture.

No exact future holdout IDs are invented: where fresh labels are required, the deterministic selection rule below defines the set, and execution is blocked until its actual IDs/hashes/labels are frozen. Insufficient eligible source groups is a valid blocking result. This audit does not ask anyone to auto-submit human reviews.

## Statistical reading

Accepted precision is correct accepted decisions divided by accepted decisions; zero accepted means **undefined**, not 100%. Overall correct coverage divides correct decisions by all eligible labeled queries, so all-abstain systems cannot appear successful. False SOURCE and false INSERTED use their appropriate labeled opposite-class denominators. Report sample and source-group counts with confidence intervals.

Zero errors in three source controls is weak evidence: even the simple rule-of-three approximation gives an upper bound too broad to be useful. Zero in 100 independent controls still only supports an approximate 3% upper bound; correlated queries reduce effective sample size. Proposed 95% point-precision pilot gates are not proof of production safety. Recall is appropriate only for an exhaustively labeled retrieval query set; previous review-only precision cannot imply recall.

## E1. Read-only RunEvidenceManifest and lineage conformance

**Hypothesis:** A typed manifest can distinguish saved evidence from execution without running any stage or changing artifacts.

**Baseline:** System Lab composite snapshots + mutable job/stage status + manually seeded graph.

**Candidate:** Read-only manifest builder with EXECUTION_RUN versus COMPOSITE_EVIDENCE_SNAPSHOT, typed edges, exact artifact identities, coverage and explicit unknown execution/cache disposition.

### Frozen inputs and holdout

- **status:** EXISTING_INPUTS; future manifest must pin hashes
- **calibration reference ids:** reference_3eceb9db08d504, reference_534fd99cbeda52
- **holdout reference ids:** reference_1e8df1f2ae5b6e, manual_short_03
- **additional case:** One existing CREATE job selected deterministically by sorted job ID with saved EditTimeline; record ID and hashes before testing. If unavailable, explicit missing-case failure.
- **label source:** Artifact identities and recorded metadata, not human visual labels
- **note:** Conformance regression split, not an ML accuracy holdout.

**Metrics:** resolvable artifact refs; truthful recorded/derived/human/unknown authority; event time-domain consistency; no execution inference from file presence; byte-identical protected inputs.

**Success:** 100% listed refs resolve or are explicitly unavailable; 0 fabricated executions/timings; 0 writes outside experiment outputs; deterministic output except declared audit timestamp.

**Stop/failure:** Any invented runtime/cache claim, cross-run timestamp without scope, protected mutation, or unresolved ref silently treated absent.

**Runtime budget (estimate):** CPU <1 s/reference after filesystem cache target, not measured; no frame/model decoding.

**Effort (estimate):** 2–4 engineering days including focused tests.

**Rollback:** Discard shadow manifests; current System Lab and production stages remain untouched.

**Unlocks:** Honest Run/Moment lineage and reusable sandbox input identity.

**Promotion:** Read-only projection only after conformance; no algorithm promotion.

## E2. Query-complete regional provenance benchmark and unchanged-method baseline

**Hypothesis:** Coverage and spatial-scope repair explain part of the all-UNKNOWN failure before any new descriptor is needed.

**Baseline:** Frozen regional_source_provenance_v1, same algorithm/gates; 0/19 strict agreement, 19 UNKNOWN on previously exposed cases.

**Candidate:** Interval-driven query manifest, explicit panel boxes/support masks, decode/anchor/gate diagnostics; unchanged ORB result compared with a predeclared SIFT/AKAZE baseline only after coverage is complete.

### Frozen inputs and holdout

- **status:** PLANNED; requires new human provenance labels; no fabricated holdout IDs
- **diagnostic reference ids:** reference_3eceb9db08d504, reference_5a7d81c5d64174, reference_6ed84f2b55c77b, reference_534fd99cbeda52, reference_d1c88b57ac372d, reference_645b31f44429ba, reference_9557e93247d105, reference_d4e91dad27cd39, reference_1e8df1f2ae5b6e, manual_short_02, manual_short_01, manual_short_03
- **fresh selection:** From existing collection shorts excluding all 12 calibration references and their source/near-copy families used in development. Freeze 12 references from at least 6 source episodes, independently verify candidate source; sort eligible episode hashes and alternately assign 3 episode groups calibration, 3 holdout. No source family crosses split. If fewer than 6 eligible groups exist, stop and report insufficient independent evidence.
- **cases:** 10 panel/time queries per fresh reference: target 5 source and 5 inserted, where actually labelable; retain unknown separately. At least 8 split and 8 aggressive crop/overlay cases per split. Do not force semantic labels to fill quotas. Record any shortfall.
- **sampling:** At least 3 supported samples per labeled nonzero interval and explicit boundary probes where cached/decode access permits; sample coverage is a metric. No whole-collection analysis.
- **label source:** Human pixel/panel provenance with source time and boundary uncertainty, blinded to candidate output. Source-native alternate camera and unrelated same-topic footage included.

**Metrics:** query coverage; panel label completeness; positive geometric support; gate rejection histogram; SOURCE/INSERTED accepted precision; UNKNOWN count; false-source and false-inserted rates; temporal IoU/boundary error where labels support them.

**Success:** 100% query coverage or explicit unavailable reason; no unlabeled panel treated truth; spatial contradictions 0. For candidate advancement: >=10 percentage-point correct-coverage gain versus unchanged ORB with no additional false attribution on frozen holdout.

**Stop/failure:** No improvement after coverage is fixed; method still all abstain; apparent gain comes only from weaker thresholds on exposed holdout; wrong whole-canvas propagation.

**Runtime budget (estimate):** CPU 1–10 min for 12 short references planning budget; existing baseline 33.83 s/reference cold and 5.60 ms cached. Measure rather than promise.

**Effort (estimate):** 3–5 engineering days plus independent annotation time.

**Rollback:** Experimental outputs only; canonical v1.1 unchanged.

**Unlocks:** Distinguish sampling, anchor, spatial-support, gate and descriptor failures; fair E3 input.

**Promotion:** Not sufficient for broad deployment; this establishes a valid benchmark.

## E3. Copy retrieval ablation at fixed false-attribution operating point

**Hypothesis:** Regional SSCD proposals improve correspondence coverage over query-complete ORB/SIFT without sacrificing false-match safety.

**Baseline:** Best frozen E2 deterministic baseline.

**Candidate:** One pinned SSCD ResNet50 descriptor, whole/region views, exact matrix top-K; aligned source window first then bounded same-source fallback. Conditional SIFT verification. DINO patch or LightGlue is a later ablation only if a specific failure persists.

### Frozen inputs and holdout

- **status:** PLANNED; E2 prerequisite
- **calibration:** E2 calibration source groups only; include unrelated same-subject/camera negatives and low-information overlays.
- **holdout:** E2 holdout not inspected while tuning E3; if E2 results were used to choose/tune E3 behavior, mark exposed and freeze an additional 6-reference/3-new-source-group confirmation set before promotion.
- **negative controls:** Aim >=100 independently grouped source and non-source region controls for candidate pilot; report group counts and confidence intervals. Region count is not independent source count.
- **exclusions:** Gold and prior 12-case development set excluded from confirmation accuracy; retained as regression only.

**Metrics:** top-K true-correspondence retrieval recall on exhaustive query labels; accepted-source precision; accepted-inserted precision; correct coverage; abstention; false attribution by negative family; panel support IoU; ms/query and bytes/source-hour.

**Success:** Predeclare calibration operating point; holdout correct coverage +20 percentage points versus E2 with accepted precision >=95% for each reported class, no more false attribution than baseline, and no known source-return regression. Small-sample confidence interval must be reported; pilot-only until enough independent groups support safety.

**Stop/failure:** Gain disappears at fixed false-match budget; semantics match wrong footage; source-wide fallback cost exceeds declared budget; all UNKNOWN; universal cosine threshold copied from research.

**Runtime budget (estimate):** One T4 offline batch; budget <=10 min/12 shorts excluding initial source indexing, <=100 MB/source-hour pooled multi-view descriptors target. Unknown until measured.

**Effort (estimate):** 4–7 engineering days after E2; model/weights terms checked first.

**Rollback:** Retain existing matcher and canonical v1.1; candidate index in experiment namespace only.

**Unlocks:** Whether copy embeddings deserve a regional-evidence adapter; no global source policy change.

**Promotion:** Only after fresh confirmation and compatibility checks; no automatic switch.

## E4. Caption ownership and layout boundary repair with field-specific labels

**Hypothesis:** Explicit region ownership and boundary-local evidence outperform further generic track-merging heuristics.

**Baseline:** Unassisted frozen canonical v1.0 plus human-constrained v1.1 shown separately; failed visual-repair candidate retained.

**Candidate:** Cached OCR/style/speech identity tracks and local boundary support; unchanged detector outputs; masks distinguish embedded TV text from creator captions.

### Frozen inputs and holdout

- **status:** PLANNED with existing diagnostic inputs
- **diagnostic reference ids:** reference_3eceb9db08d504, reference_5a7d81c5d64174, reference_534fd99cbeda52, reference_d1c88b57ac372d, manual_short_01, manual_short_02, manual_short_03
- **fresh set:** 8 additional cached references from >=4 source groups not used to tune rules: 4 calibration/4 holdout, 2 source groups each; 24 text objects and 24 layout boundaries per split if evidence supports them. Otherwise report insufficient labels.
- **label fields:** text role, editor/source ownership, placement, observed intervals, unknown gaps, panel boxes, boundary uncertainty
- **evaluation rule:** Never compare copied human corrections against the same labels as autonomous accuracy.

**Metrics:** creator-caption ownership precision; track duplicate count; placement agreement; observed vs inferred coverage; layout IoU; boundary MAE; false split rate.

**Success:** On frozen independent split: ownership/placement agreement +15 points over unassisted baseline; layout boundary MAE -25%; no additional false split/lower-third approvals; unknown long gaps preserved. Each field reported separately, no composite fake score.

**Stop/failure:** Only corrected-baseline replay improves; long gaps filled without evidence; lower-third/watermark absorbed; accuracy gain lacks independent cases.

**Runtime budget (estimate):** Cached projection target <500 ms/reference; bounded frame boundary reads measured separately; no new OCR/ASR model.

**Effort (estimate):** 3–5 engineering days plus field annotation.

**Rollback:** Candidate projection only; preserve original IDs/reviews and v1.1.

**Unlocks:** Narrow caption/layout evidence reliable enough for later descriptive style learning.

**Promotion:** Independent improvement and migration-safe field semantics required.

## E5. Review-to-learning eligibility and population isolation audit

**Hypothesis:** Field-scoped approval prevents aggregate judgments and correlated references from becoming unsupported execution rules.

**Baseline:** Raw observation reviews in style_learning; canonical reviews in current calibration; conditional source/job exclusion in reference retrieval.

**Candidate:** Read-only ValidatedFact eligibility report with exact field/range authority, population, source-family and split; no style activation/training.

### Frozen inputs and holdout

- **status:** EXISTING_INPUTS
- **review ledger:** data/dataset_registry/ideogen_dataset/multimodal_observation_reviews_v1.jsonl
- **frozen review count:** 185
- **canonical observations:** 157
- **regression sets:** Gold Anton, Gold Boxer, Gold Lacy
- **calibration:** Documented review-scope policy examples; no detector threshold tuning.
- **holdout:** Separately authored adversarial conformance cases: compound beat approval, PARTIAL caption range, same-source alternate encode, generated reference, missing source_id, absent split, contradictory creator patterns. These are synthetic contract tests, not human video ground truth.

**Metrics:** eligible fields with exact approval scope; unsupported hard-rule count; cross-group leakage; preserved review hashes; unchanged CREATE decisions.

**Success:** 0 unsupported executable fields; 0 missing-split/Gold/generated records promoted; 100% original hashes preserved; explicit insufficient-evidence outputs.

**Stop/failure:** Blanket Yes approves hidden font/origin fields; canonical/raw identity mismatch silently drops or upgrades review; own-source guidance enters held-out planning.

**Runtime budget (estimate):** CPU seconds for 185 rows, target <1 s/reference report; no models.

**Effort (estimate):** 2–4 engineering days plus review-scope clarification if old questions were ambiguous.

**Rollback:** Read-only report removable; production eligibility unchanged until explicit follow-up.

**Unlocks:** Exact evidence contract for future Editing DNA; does not start learning.

**Promotion:** Contract/eligibility changes need explicit user follow-up; no new learned rules.

## Backlog, not parallel commitments

- **Motion source-origin comparison:** Needs paired visual correspondence and dense local transform ground truth; not just camera tracks from CREATE.
- **Audio SFX versus speech/percussion:** Music 7/7 and beats 17/18 cannot supervise impact/riser taxonomy; label independent audio negatives first.
- **Source-aligned music/SFX addition:** Requires verified source event-presence/absence coverage; use cached signatures then selected stems.
- **Shot detector challenger:** Compare PySceneDetect/TransNetV2 only on annotated dissolves/flashes; no broad detector swap.
- **Long-form chapter/dependency pilot:** One cached hour; preserve cross-chunk context; no full dense feature stack.
- **Sports replay/scoreboard pilot:** One bounded match with game clock/identity labels; no tactical inference claims.
- **Rendering adapter/export benchmark:** Only after a concrete unsupported composition/export request; preserve EditTimeline.
- **Outcome-aware editing hypothesis trial:** Needs assignment/exposure/context; engagement correlation is not edit-quality ground truth.

## Lifecycle and evidence requirements

| State | Required evidence | Allowed behavior |
|---|---|---|
| Research candidate | Named problem, primary/saved source, expected contract, rights/dependency/compute questions | Discussion only; not labeled implemented |
| Prototype | Working isolated adapter, fixed inputs, output contract and tests | Development examples; no accuracy claim |
| Experimental | Immutable run/config/model/data manifest, frozen comparator, failure handling, calibration/holdout separation | Isolated benchmark; no production mutation |
| Adopted | Independent benefit at stated operating point, regression/cost/compatibility gates, documented decision | Explicit opt-in or shadow production path |
| Production | Operational readiness, resource bounds, monitoring/rollback, known coverage, consumer compatibility, owner sign-off | Default for declared scope only |
| Superseded | Replacement identity and retained reproducibility/history | Historical access; no default selection |
| Failed | Frozen failure metrics/classes and stop rationale | Valuable evidence; no silent retry under same experiment identity |
| Parked (workflow label) | Explicit missing data/rights/budget condition | Does not imply tested failure or adoption |

A method can be production for one scope and experimental for another. OpenCV use in CREATE does not make regional provenance production. An experiment can fail while its code remains useful as a baseline. Reopening a failed approach creates a new version/hypothesis and new confirmation set.

## Exact first implementation task for GPT-6 Sol

**Build a read-only `RunEvidenceManifestV1` shadow exporter for four cached reference snapshots (Cris Carter Top Trends, Bobby Green, Ric Flair/Chamberlain, Lacy) and one existing CREATE job.**

Reuse DatasetRegistry artifact resolution and existing System Lab normalization. Do not change its shell, stage algorithms or production outputs. Record snapshot kind, component artifact hashes, actual producing identities where recorded, source/reference time domain, measured/derived/human authority, sampled/omitted coverage, and typed lineage. Missing attempt/cache telemetry must remain UNKNOWN. Test that the four snapshots cannot claim a single execution when they combine frozen and later projections. Include an explicit manifest showing that CREATE consumes EditTimeline while canonical analysis remains descriptive.

Acceptance: all refs resolve or explicitly explain absence; deterministic projection; zero fabricated execution facts; reviews/Gold/source bytes unchanged; focused tests only. No model download, frame decoding, pipeline run, dataset write or automatic promotion. This is a 2–4 day estimate, not a promised duration.
