# Architecture risk register v1

Scope: architecture and evidence integrity, 2026-10-18 working tree. This is not a complete security audit. **No P0 incident was demonstrated.** Several P1 issues are release blockers for broad autonomous Editing DNA; that does not make the existing read-only inspection workflow unusable.

Severity:

- **P0:** demonstrated imminent data loss, unauthorized mutation or invalid automatic production action.
- **P1:** materially misleading decisions/evaluation, unreliable reproducibility or unsafe future learning boundary.
- **P2:** maintainability/clarity/efficiency debt with a bounded workaround.

“Observed” describes the evidence, not an assertion that every possible failure has occurred. No fixes were implemented by this audit.

## Prioritized register

| ID | Priority | Finding and evidence | Consequence / uncertainty | Smallest corrective action and verification |
|---|---|---|---|---|
| R01 | P1 | **Composite snapshots called runs.** `scripts/build_system_lab_visual_v2.py:normalize_reference` joins frozen baseline, local human-calibrated timeline and current job/run metadata | Misleading causality/runtime/model attribution; file existence is not execution | E1 manifest distinguishes execution vs composite snapshot; record component run/producer refs and unknown disposition |
| R02 | P1 | **No universal input/model cache identity.** `jobs/queue.py:read_checkpoint` uses schema check; ASR stage lacks custom `artifacts_ok`; Render/Retention have stronger signatures | Changing model/input/preprocess may reuse checkpoint unless caller invalidates. This audit did not reproduce a wrong cache hit | Add shadow cache-key conformance report, then stage adapters incrementally; test changed model/config/media and valid reuse |
| R03 | P1 | **Mutable last-stage bookkeeping.** Job/stage status is upserted; cache-hit attempts need not replace the historical producer row | System Lab `done→EXECUTED` may misattribute reuse to current run | Separate immutable producing attempt from current cache reuse; do not invent missing historical telemetry |
| R04 | P1 | **Holdout exposure and weak grouping.** Regional `benchmark_split.json` explicitly limits independence to that implementation phase; all 12 refs appeared historically; split unit is reference_id | Repeated holdout inspection and same-source variants can inflate later improvement claims | Mark old set regression/development; freeze fresh source/near-copy grouped sets before E2/E3/E4 |
| R05 | P1 | **Sparse sample coverage defeats validation.** Regional report records 8 intervals with no query samples, 19 UNKNOWN, 0/10 anchored accepted | Accuracy conflates missing input, sampling, matcher and gate failures | Query-driven sampling manifest and coverage denominator before changing models or thresholds |
| R06 | P1 | **Review scope does not equal field authority.** `video_intelligence/style_learning.py:_reference/put` assigns CONFIRMED to extracted fields when aggregate raw observation has CORRECT review | Hidden font/face/origin fields could gain unjustified authority; raw/canonical review identities diverge | E5 field/range eligibility report; ambiguous historical scope stays human-only/unknown; no auto-activation |
| R07 | P1 | **Incomplete split coverage.** Dataset registry has one `splits_v1.jsonl` assignment for 33 source records/182 shorts; same-source/job retrieval exclusions exist but depend on identifiers being supplied (`retention_edit_production.py:241,256`) | Future training/evaluation leakage; source ID may be absent. No actual Gold leakage proved | Fail-closed learning eligibility for missing group/split; logical episode/encode/asset-family groups; independent evaluator label access |
| R08 | P1 | **Spatial scope contradiction.** Regional failure report: 64 canvas/panel consistency warnings; partial canvas match can coexist with inserted-panel classification | Source-native split and B-roll false attribution | Correspondence support mask and panel-local provenance; do not propagate canvas result beyond support; preserve UNKNOWN |
| R09 | P1 | **Local mismatch overclaimed as insertion.** Bounded source window may miss earlier/later reused source visuals; ASR anchor is not visual timing proof | Source camera cutaway or displaced source visual mislabeled external | Local-first then bounded same-source fallback; explicit searched scope/coverage. Negative feature match alone cannot certify insertion |
| R10 | P1 | **Human-assisted benchmark mistaken for autonomous accuracy.** v1.1 explicitly applies saved review constraints; visual repair compared against this corrected view | “Improved” accuracy can simply replay truth; no honest detector generalization claim | Report raw baseline, human-constrained view and new candidate separately; independent labels for promotion |
| R11 | P1 | **Working tree is not reproducible from HEAD.** `artifacts/system_lab_checkpoint_v1/result.json` and candidate/build logs record incomplete isolated checkpoint and missing mixed dependencies | Cannot reliably reproduce deployed-looking UI from branch SHA alone | Separate source manifest from HEAD; later authorized coherent checkpoint/dependency cleanup. No commit/reset in this audit |
| R12 | P1 | **Evidence quality insufficient for broad learning.** Layout 40.6%, captions 41.2%, B-roll 48.4%; provenance all abstain; motion only one verifiable canonical review | Unsupported visual behavior could become universal style rule | Keep broad Editing DNA blocked; narrow field-approved descriptive facts only after E5; require independent visual improvement |
| R13 | P2 | **Graph status/edge semantics manually seeded.** `build_system_lab_v1.py` uses NODE_SEEDS/EDGE_SEEDS, target file hashes, hardcoded LIVE→production | Research, capability and execution can appear equivalent | Typed graph lenses and explicit status scope; code pointer is evidence of implementation only |
| R14 | P2 | **CLI/backend stage drift and UI lists.** CLI adds VisualJoinTreatment/AiEditPlan; backend normal list differs; Studio progress includes semantic_compression | Different output behavior depending entrypoint; confusing lifecycle | Snapshot registered plans per entrypoint; compare intent before consolidating. No broad refactor required |
| R15 | P2 | **Representation/naming drift.** VideoDNA, ReferenceDNA v1/v2, fused versions, canonical v1 schema/v1.1 implementation, older Gold editor_dna | Consumers may assume versions are sequential of one contract | Add schema/implementation/semantic-purpose aliases; derive views from immutable refs; deprecate naming only after adapters |
| R16 | P2 | **Brittle paths and local report dependencies.** Lab builder reads artifact report paths and translates `/home/azureuser/.ideogen`; Gold docs contain absolute paths | VM migration or file movement breaks lineage despite content identity | Resolve through existing artifact registry first; locations are hints; missing refs explicit. Remote restore still unverified |
| R17 | P2 | **Confidence is heterogeneous.** Matching marks alignment coverage; motion uses inlier-derived score; sound heuristic .65; graph extraction 1.0 | UI users may interpret incompatible numbers as probabilities | Metric name/scope/calibration metadata; no global confidence threshold or cross-modality averaging |
| R18 | P2 | **Time/geometry units differ.** ASR/planner source seconds, reverse/canonical ms, camera frame indices, normalized bbox variants | Wrong source joins, off-by-one intervals, mismatched crops | Adapter-level explicit time domain/timebase/bbox schema; half-open intervals; retain source PTS; focused conversion tests |
| R19 | P2 | **Coverage truncation in Lab projection.** Builder caps words, OCR, transforms, audio rows for UI | Later timeline looks empty though source evidence exists | Declared retained/omitted ranges/counts; lazy bounded artifact reads; no fabricated continuous evidence |
| R20 | P2 | **Heuristic stacking across projection versions.** Fusion/coherence/canonical/calibration each resolves text/layout/regions | Repeated rules can undo one another; difficult attribution of gain | Keep raw evidence; version pure projections; per-rule ablation on frozen cases; retire superseded default paths only after equivalence |
| R21 | P2 | **Reverse-edit helpers import calibration utilities.** Canonical/motion modules import digest/asset helpers from `video_intelligence.calibration`; calibration locally imports projections | Responsibility coupling and potential import fragility. No import crash or runtime cycle proved | Extract only genuinely shared identity/resolve helpers when E1 needs them; preserve behavior; avoid gratuitous module rewrite |
| R22 | P2 | **Duplicate product acquisition/analysis paths.** Campaign `clip_analyzer.py` has OCR/transcription alongside core stages | Same media may be reprocessed, identities/roles diverge | Asset/hash manifest across paths; use cache when identities truly match, not filename-based reuse |
| R23 | P2 | **Method taxonomy outruns measured capability.** Motion/sound taxonomies support tracking/speed ramps/origin with missing frozen trajectories | Declared class appears measured/implemented everywhere | Capability matrix: contract-supported vs code path vs recorded example vs validated accuracy |
| R24 | P1 | **Dormant automatic ranking calibration has weaker promotion boundaries.** `insights/calibration.py:534–629` fits four legacy constants with media-ID folds and automatically appends a version after improvement; `sync` invokes it. Read-only DB has 0 fitted versions/0 linked clips | Source/creator/time-correlated outcomes may leak across folds; views are confounded. No erroneous fitted model observed | Audit source/creator/time grouping, exposure and explicit promotion scope before activation; keep legacy ranking separate from Retention/Editing DNA |
| R25 | P2 | **Future worker/model resource contention.** ASR, audio, ASD, optional embeddings and semantic models share T4-class resources | Peak memory/latency unknown; theoretical VRAM sums misleading | Resource-class budget and measured peak concurrency before new worker architecture |

## Risks already mitigated by existing code

- Prediction hashes and append-only review records protect original judgments.
- Canonical v1.1 copies the baseline, records human-constraint provenance and clears misleading original numeric confidence on changed fields.
- Raw layout/provenance/source narrative dimensions remain separate.
- Source v2 preserves existing EXACT pairs and does not make text alone EXACT.
- Source hint retrieval has professional trust, generated-origin and source/job exclusion checks; do not erase these while adding stronger group boundaries.
- Planner input/sidecar contracts reject Gold/manual paths and label markers; these are useful safeguards, though not a substitute for dataset isolation.
- Failed visual repair/regional experiments were not promoted to canonical production.
- Style execution is gated; unreviewed material is not a reason to auto-enable CREATE.
- EditTimeline and renderer verification already form a strong decision/execution boundary.

## What is not established

No observed data corruption, unauthorized review mutation, current Gold contamination, actual false cache-hit incident, complete import-cycle failure, remote backup loss or exploitable security issue was demonstrated in this audit. These must not be presented as incidents. Runtime deployment health, cloud/laptop parity, external platform status and full media-level ground truth were not tested.

## Release gate for broad Editing DNA

**One blocker:** a field-scoped, independently validated visual evidence view is not yet available. This includes layout/caption continuity and regional source identity with sufficient query coverage; adding a new model alone does not remove it.

E1 makes the system inspectable; E2–E4 establish visual evidence; E5 establishes learning authority. Broad learning remains off. When those gates pass, consume only `ValidatedFactView` fields with exact prediction/review hashes, observed/supported/unknown coverage, population/source-group/split identities and operation eligibility—not raw detector dictionaries or the human-assisted canonical view wholesale.
