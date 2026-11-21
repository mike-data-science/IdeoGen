# IDEOGEN: current architecture audit v1

Audit date: 2026-10-18. Scope: the **working tree**, not just committed HEAD.

## Verdict

**The architecture has a sound core and an unreliable shared description of that core.** Keep the pipeline, contracts, rendering path, caches and append-only reviews. Correct run identity, evidence authority, evaluation isolation and cross-projection learning eligibility before adding another broad intelligence layer. A rewrite is not justified.

This is an audit, not a deployment certification. No inference, video reanalysis, application/database initialization, pipeline changes, Gold changes or review changes were performed. Binary videos were not replayed. Saved test/benchmark results are historical evidence, not tests rerun here. Deployment availability, remote object-store completeness and hardware throughput remain unverified.

### Evidence vocabulary

- **FACT**: inspected code or saved record; code existence does not prove execution or accuracy.
- **SAVED RESEARCH**: a proposal or external claim preserved in the repository.
- **INFERENCE**: architectural conclusion drawn from those facts.
- **PROPOSAL**: future design or experiment, not implemented by this audit.

The machine-readable [inventory](../../artifacts/architecture_review_v1/architecture_inventory.json) contains directory counts, hashes, 250 production Python AST inventories, 18 research/architecture source indexes, three technology audits and the 12 calibration identities. Seven large research reports were indexed in full and their methods, contradictions and later recommendations inspected thematically. This is not a claim that every citation in those reports has been independently verified. The prior synthesis's 121 ideas are retained in the [research matrix](../../artifacts/architecture_review_v1/research_matrix.json), alongside current implementation checks.

## 1. Real execution paths

### Normal CREATE

`backend/server.py:_stages` registers:

```mermaid
flowchart LR
  I[Ingest] --> A[ASR] --> D[Diarization] --> E[Audio events]
  E --> C[Cheap story evidence] --> S[Best Clip selection]
  S --> F[Score/finalize] --> R[Retention construction]
  R --> M[Micro speech cleanup] --> G[Safe execution]
  G --> K[Speaker camera] --> T[Resolve EditTimeline and render]
  T --> V[Deep source analysis]
```

**FACT:** Best Clip selection evaluates source stories; retention construction follows selection and does not rescore the selected story. Current `candidates/clip_plan.py` retains a historical v2 reader but gives new selection plans `construction_authority='retention_edit_planner'`. `scoring/stage.py` passes through v2 selections while retaining a legacy scoring branch. Preserve this separation. A generic “Planning” node hides it.

**FACT:** `render/stage.py:203–242` resolves and saves `EditTimeline`, then calls `renderer.render_timeline`. This is an actual execution boundary, not merely a design aspiration. Captions, camera, retained-range remapping, safe removals and render verification already exist.

**FACT:** deep `SourceAnalysisStage` runs after rendering on a cold normal CREATE path. Earlier selection consumes `ClippingEvidenceStage` or previously cached source analysis. A graph that always puts deep analysis before selection is misleading.

### Other paths

| Path | Verified entry/implementation | Important difference |
|---|---|---|
| Backend research job | `backend/server.py:_research_stages` | Ingest → ASR → diarize → events → source analysis; no clipping/render |
| CLI CREATE | `pipeline/ideogen_pipeline/cli.py:_stages` | Adds VisualJoinTreatment and AiEditPlan before Render; not identical to backend registration |
| Secondary API module | `pipeline/ideogen_pipeline/api.py` | Imports CLI stages; actual launcher `backend/run.py` / `start-ssh.sh` targets `backend/server.py`; do not present both as one deployed path |
| Automated reference collection | `video_intelligence/automated/engine.py` | Durable collection/items orchestration; source/ref cache registration; v2 matching; reverse edit; optional multimodal enrichment |
| Reverse analysis/calibration | `reverse_edit/*`, `video_intelligence/calibration.py` | Cached evidence → fusion → canonical → review; explicit bounded scripts for later experiments |
| Campaign analysis | `campaigns/clip_analyzer.py`, backend campaign endpoints | Separate acquisition/OCR/ASR workflow and campaign storage; shared media does not guarantee shared analysis identity |
| System Lab | `scripts/build_system_lab*.py`, `SystemLab.tsx`, `systemLabTrace.ts` | Static normalized artifact snapshots plus read-only media access; does not execute the graph |

`backend/studio_jobs.py:PIPELINE_STAGES` also contains a `semantic_compression` progress entry absent from the normal backend stage list. It is a UI lifecycle representation, not authoritative execution telemetry.

## 2. Analyzer/evidence path

```mermaid
flowchart TD
  C[Cached source and reference evidence] --> M[ASR-first source identity/alignment]
  C --> O[Visual/text/audio observations]
  M --> S[Source KEEP/REMOVE/MOVE evidence]
  O --> F[Temporal fusion / coherence]
  S --> F
  F --> T[Canonical analysis timeline v1.0]
  T --> P[Frozen review projection]
  P --> H[Append-only human reviews]
  T --> U[Canonical v1.1 projection]
  H --> U
  U --> L[Read-only inspection and future field-approved learning view]
  C -. isolated .-> X[Visual repair / regional provenance experiments]
  X -. failed promotion .-> B[Benchmark history only]
```

The feedback arrow is versioned input into a new projection, not mutation of the original prediction. `canonical_editing_timeline_v1.py:339` invokes `human_timeline_calibration_v1.py` only for calibrated projection. v1.1 includes local human constraints; it is **not an independently improved detector**. Filename v1, schema v1 and implementation v1.1 coexist. This is defensible compatibility but must be exposed as separate schema and implementation identities.

Independent dimensions already exist: layout, visual provenance/regions, captions/text/brand, motion, audio, source operations. Preserve them. `KEEP` is a narrative/audio operation; it does not certify visible pixels as source-native. Source matching confidence is not regional visual identity. Canonical analysis timeline is not executable CREATE `EditTimeline`.

## 3. What saved evidence actually establishes

| Evidence | Recorded result | Valid conclusion / limit |
|---|---|---|
| Latest source v2 benchmark | 179 refs, 32 catalog sources; 9 EXACT / 92 PROBABLE / 78 NO_MATCH → 9 / 139 / 31 | 47 additional probable hypotheses, 9 exact preserved. Not 139 independently verified pairs |
| Source runtime in this benchmark | 70.452 s invocation; 41.160 s recorded new work; old latest recorded work 176.627 s | Different cache/history scopes; not a controlled end-to-end speedup. Mean fine alignments 0.935 across 170 verified attempts; old mean 1.039, not an observed 32→3 comparison |
| Review ledger | 185 rows: 114 correct, 33 partial, 25 incorrect, 13 unverifiable; 12 references | 157 canonical observations, 28 earlier raw reviews. Do not pool OCR-word approvals into modality performance |
| Canonical layout | 13 correct / 32 verifiable = 40.6% | Weak visual layout benchmark |
| Captions | 7 / 17 verifiable = 41.2% | Weak placement/identity/continuity evidence |
| Inserted/B-roll | 15 / 31 = 48.4% | Pixel provenance and boundaries remain weak |
| Source edits | 20 / 25 = 80% | More useful, still field/range-specific |
| Music / SFX | Music 7/7; SFX 1/3; combined audio 8/10 | Tiny music sample, no general 100% claim; sound design remains weak |
| Editorial beats | 17 / 18 = 94.4% | Compound judgment does not independently validate every child effect |
| Motion | 0 correct / 1 verifiable, 2 unverifiable | Insufficient evidence, not a stable 0%-quality estimate |
| v1.1 projection | 157 → 153 review items; 125 unchanged, 28 new/changed | Review reduction and local corrections, not independent detector uplift |
| Visual repair candidate | Layout labels 7/7 unchanged, IoU 1.0→0.405; caption exact roles 8/9→3/9; placement 7/8→4/8; provenance strict 19/19→5/19 | Failed promotion. Baseline is human-assisted; not fair evidence of autonomous v1.1 accuracy |
| Regional provenance | Strict 0/19, all 19 UNKNOWN; 0/3 false inserted source controls | Failed utility despite safe abstention. Abstention is not accuracy; no accepted precision estimate |

Sources: `artifacts/source_matching_v2/benchmark.json`; `human_validation_calibration_v1/{modality_metrics,before_after_queue}.json`; `docs/visual_evidence_repair_v1.md`; `artifacts/regional_source_provenance_v1/{holdout_results.json,research_needed.md}`. Exact reports should be compared by their frozen input/rules hashes, not by directory name alone.

The provenance report explains failures that a model swap alone will not solve:

- A 32-frame whole-video cap leaves **8 reviewed intervals without samples**.
- Nine holdout rows lack usable matching/anchors; Ric Flair input availability is a separate problem from image matching.
- Bobby at 77.25 s has 41 inliers and 0.5775 inlier fraction, just below a 0.60 gate. This motivates diagnosis, not lowering that gate on the exposed holdout.
- Whole-canvas partial correspondence can coexist with contradictory panel decisions: 64 consistency warnings. A match needs an explicit spatial support mask.
- Human B-roll reviews are not complete panel-level copy-identity ground truth.
- The holdout is independent only for that implementation phase; all 12 references have appeared in earlier work. It is no longer a fresh architecture-level holdout.

## 4. Boundaries: keep, split, redefine

All paths below are relative to `pipeline/ideogen_pipeline/`. E = evidence, D = decision, X = execution, V = view/validation. “Replaceable” means behind an adapter/contract; it does not claim a plugin system already exists.

| Subsystem / action | Responsibility; must not do | Input → output | Kind / method | Independent benchmark / replacement; consumers |
|---|---|---|---|---|
| Media: keep | Acquire/probe/identify; not infer edit intent | URI/bytes → media hash, streams, timebase, audio refs | X/mixed | Yes; ingest adapter; all evidence |
| ASR: keep | Words/times; not story quality | Audio → word/segment records | E/learned | WER + timing; adapter; story/matching/captions |
| Diarization: keep separate | Speaker IDs; not identify a face automatically | Audio/words → speaker segments | E/learned | DER/turn errors; adapter; story/camera |
| Audio base: keep | Measured signals/class proposals; not editorial intent | PCM → curves/classes | E/mixed | Labeled events; adapter; sound/selection |
| Sound design: separate consumer | Short semantic audio events; not assume added origin | Signals/classes → SFX/sting/bed + origin UNKNOWN | E/heuristic | Event timing/type negatives; replaceable; fusion/review |
| Shots: keep | Physical boundaries; not story joins | Frames → cut/transition evidence | E/heuristic | Boundary tolerance, flash negatives; adapter; motion/fusion |
| Reverse motion: separate from camera | Transform → semantic motion; not infer editorial origin without source | Pairs/source tracks → transforms/events/origin | E/mixed | Transform and event labels separately; fusion |
| CREATE camera: keep | Choose viewport for new source; not analyze professional intent | Faces/active speaker/selected span → crop track | D/mixed | Subject framing and jitter; EditTimeline |
| Layout: redefine producer | Persistent panel geometry; not provenance/B-roll | Seams/boxes/tracks → layout intervals/regions | E/heuristic | Boundary/panel IoU; canonical |
| OCR/text: split raw and track roles | Recognize text then identify objects/roles; not invent missing words/font | Frame → OCR → identity/ownership/style tracks | E/mixed | OCR vs track/role benchmarks; fusion/style |
| Source identity/alignment: keep | Which source and temporal mapping; not prove pixel origin | Transcripts/audio/local visual → candidates/anchors | E/mixed | Pair/window agreement; sourceops/provenance |
| Regional provenance: isolate | Which pixels match which source/time; not call every mismatch B-roll | Region + source candidates → correspondence/unknown | E/experimental | Panel identity/coverage; future canonical only after gate |
| Source edits: keep separate | Narrative retained/removed/moved spans; not visual overlays | Verified alignment/gaps → operations | E/mixed | Operation/boundary truth; canonical/retrieval |
| Temporal fusion: keep pure | Group compatible evidence; not create independent certainty | Raw refs → tracks/regions + children | V/deterministic | Identity/boundaries + no evidence loss; canonical |
| Canonical analysis: keep explicit | Resolve non-overlapping states per dimension; not renderer commands | Fused tracks + context → analysis timeline | V/deterministic | Invariants + human labels; review/Lab |
| ReferenceDNA: redefine naming | Materialized reference summary + operation eligibility; not new ground truth | Typed evidence/validation → reference views | V/deterministic | Traceability/eligibility; guidance/Lab |
| Story semantics: keep | Dependencies/context/payoffs; not rank and edit in one decision | Source evidence → semantic units | E/mixed | Dependency/opening labels; selection/retention |
| Best Clip selection: keep independent | Rank/select worthwhile source stories; not construct internal cuts | Story evidence/brief → immutable ranked portfolio | D/mixed | Source-held-out story rankings; retention |
| Retention Planner: keep independent | Construct safe variants of selected story; not change Best Clip scores | Selected story/units → retained spans/variants | D/mixed | Safety + blinded craft review; safe execution |
| Edit planning: clarify ownership | Resolve story/style/asset choices; no hidden re-selection | Accepted construction + scoped style → plan | D/mixed | Plan conformance; EditTimeline |
| EditTimeline: keep | Executable IR/time remapping; not store uncertain observations as actions | Resolved plan/assets → tracks | D/deterministic | Contract/realization; renderer |
| Renderer: keep | Realize/verify commands; not make story decisions | IR + licensed assets → video/receipt | X/mixed | Duration/audio/frame checks; export |
| Review: keep ledger | Human field/range judgments; not mutate prediction | Frozen fact/hash → append review | V/human | Integrity/adjudication; constrained view |
| Editing DNA: not started | Future scoped distributions/policies; no unreviewed universal rules | Eligible independent facts → versioned style policy | D/future | Holdout utility and uncertainty; planner only |
| System Lab: keep read-only | Explain typed evidence/run reality; not infer execution from file presence | Manifests/views → inspector/trace | V/deterministic | Truthfulness/lineage; human understanding |
| Experiment layer: add thin boundary | Compare isolated implementations; not auto-promote | Frozen inputs/config → outputs/metrics/decision | V/mixed | Reproducibility; registry/Lab |

Implementation index and full typed arrows are in [architecture_graph.json](../../artifacts/architecture_review_v1/architecture_graph.json). Some proposed boundaries currently span multiple files; this does not require splitting services.

## 5. Graphify audit

**FACT:** snapshot contains 9,276 nodes and 25,360 edges: 9,409 `calls`, 6,779 `contains`, 3,410 `imports`, 2,435 `imports_from`, 1,482 `references`, 795 `rationale_for`, plus methods/uses/inheritance. This is useful navigation, not an executable media pipeline.

A query for System Lab/source analysis/canonical timeline returned generic `System`, test `analysis()` and test `source()` alongside real symbols; 362 nodes matched and the output was truncated. Generic names and test/docs communities can dominate broad queries. Narrow qualified paths are necessary.

- Imports and `contains` must not become media data-flow arrows.
- A documentation `references` edge is a written assertion, not a runtime consumer.
- AST confidence `EXTRACTED=1.0` means extraction confidence, not architectural correctness or model accuracy.
- Dynamic plugins, subprocess payloads, SQLite/JSONL relationships, content hashes, cache hits, conditional modes, actual model weights, human review scopes and failed promotion are not reliably encoded by call/import edges.
- The snapshot is heterogeneous and may lag dirty files. This audit did not rebuild it because no implementation changed. File freshness must be shown per node, not inferred from graph presence.
- No complete edge-by-edge correctness claim is made. Verified misleading *interpretations* above suffice to reject using this as a user-facing pipeline graph without a semantic layer.

## 6. System Lab audit

**FACT:** `build_system_lab_v1.py` manually seeds 23 nodes/31 edges, labels all seeded nodes implemented, sets production from the selected LIVE status and attaches file hashes. A file hash proves file identity, not stage execution, deployed readiness or edge contract.

Concrete corrections needed:

1. `scenes → text` says boundaries guide sparse sampling; `source_analysis/stage.py:_timestamps` actually samples regularly with a bounded cap. A documented architectural dependency is not this runtime data flow.
2. The generic planning node conceals Best Clip selection versus retention construction.
3. Media→audio→matching needs to distinguish PANNs labels from raw/vocal signatures used in matching.
4. Reverse motion and CREATE speaker framing are different responsibilities; the existence of CREATE tracks does not prove reverse reference tracking was measured.
5. Missing review→v1.1 edge conceals human-assisted baseline output.
6. `build_system_lab_visual_v2.py:normalize_reference` joins frozen analyzer result, a local v1.1 timeline report and latest job/run records. That is a **composite evidence snapshot**, not necessarily one immutable execution.
7. `systemLabArtifacts.ts:recordedStage` maps historical stage status `done` to EXECUTED. A resumed attempt may have reused a checkpoint while the old stage row remains done.
8. Normalization limits words/OCR/transforms/audio rows. Coverage beyond retained rows must be reported as omitted/unavailable, not absent evidence.

The saved experiment registry indexes 27 entries, but many default to EXPERIMENTAL with empty metrics even when code is on the default path (for example Editor Brain). Conversely, a historical ADOPTED label does not certify current operation. `docs/reference_style_learning_v1.md` still says zero reviews, while the canonical ledger now has 185; it is a historical readiness statement, not live state.

The shared cursor, real media previews, UNKNOWN handling and `systemLabTrace.ts` measured/derived distinction are valuable and should survive unchanged. Repair metadata truth before more visual redesign.

## 7. Storage and state reality

**Good:** DatasetRegistry has append-only JSONL, fcntl protection, artifact SHA validation, local locator records, snapshots and local/Azure immutable object adapters. `analysis_runs.py` writes immutable per-run VideoDNA snapshots with config/provenance. Multimodal caches key media/input/config/model/version and retain raw evidence. Human reviews bind prediction hashes.

**Gaps:** job `<stage>.json` is a mutable latest checkpoint; `stage_runs` is keyed by job/stage, not attempt. `Stage.read_checkpoint` generally checks schema, with stage-specific input validation of uneven strength. ASR has no universal model/input signature gate; Render/Retention have stronger custom checks. Do not claim all caches are unsafe. There is no one authoritative cross-path run/evidence manifest.

The dataset registry currently has 33 source rows, 182 short rows, 185 observation reviews, 342 media-knowledge rows, 22 learned-style records, 3 style catalogs and **one source split assignment**. Rows may be versions/records, not independent training examples. Only two training-example rows exist. Presence of `gold/editor_dna_v2.json` is descriptive cross-case analysis; it explicitly marks unsupported selection rules and is not a trained Editing DNA system.

`ReferenceDNA v1` (eligibility/retrieval), `ReferenceDNA v2` (multimodal observations) and `VideoDNA` (source analysis) are separate representations with confusing related names. The v1 module's “not CREATE yet” comment is stale: `retention_edit_production.approved_hints` and `retention_semantic_decision.reference_hints` consume it. The latter excludes same source/job and requires verified professional trust; this is a real safeguard. Missing universal source-family/creator/asset split enforcement remains a risk, not evidence that Gold leaked.

Style projection currently matches raw baseline observation IDs, while current human calibration reviews mostly target canonical IDs. Aggregate CORRECT can mark multiple extracted subfields CONFIRMED. This needs explicit field approval semantics before broad learned execution; no claim is made that disabled styles are currently executing.

Campaign/analytics code and 250 performance registry rows exist. `insights/instagram.py` explicitly tracks manually posted Reels; automatic publishing needs a hosting step and is deferred. **An outcome-calibration loop does exist:** `insights/calibration.py:534` refits four clamped legacy scoring constants after at least 20 qualified linked outcomes, using four folds split by sorted media ID, and auto-applies if held-out ranking agreement improves. `backend/server.py:1388` calls sync, which can invoke this fit. It is not future Editing DNA and not causal evidence of editing effectiveness.

A direct SQLite `mode=ro` inspection of `/data/ideogen/db.sqlite3` found **0 scoring_config rows, 0 published_clips rows, 8 ig_media rows, 935 stage_runs and 64 analysis_runs**. Thus the feedback mechanism is implemented but no fitted version is evidenced in this DB. No API sync was called. Media-ID folds are not source/creator/time-group isolation; this dormant auto-promotion policy warrants review before activation. New v2 score pass-through is distinct from the legacy rubric affected by these constants.

## 8. Architectural conclusion

Preserve the working tree and its history, but treat it as an unreleased assembly until a clean checkout can reproduce the intended modules/tests. The failed System Lab checkpoint documented untracked/mixed dependencies; current HEAD alone is not the current application.

Choose [variant B introduced through A](architecture_variants_v1.md): a modular monolith with typed artifact/evidence/run identities and isolated experiments. Do not introduce distributed services, train Editing DNA or swap the renderer to solve metadata and benchmark problems.
