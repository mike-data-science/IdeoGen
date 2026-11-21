# Target architecture v1 — modular evidence, explicit decisions

**PROPOSAL**, introduced incrementally over the existing code. This document does not authorize a new service, worker, model or learning run.

## 1. Smallest useful system model

```mermaid
flowchart LR
  AS[Asset + timebase] --> OB[Observed signals]
  OB --> CO[Correspondence / interpretations]
  CO --> CT[Canonical analysis view]
  CT --> RV[Human review ledger]
  RV --> VF[Eligible validated facts]
  VF -. future .-> LP[Population policy / Editing DNA]
  OB --> ST[Source story evidence]
  ST --> BC[Best Clip: choose story]
  BC --> RP[Retention: construct edit]
  LP -. scoped preferences .-> RP
  RP --> EP[Resolve presentation + safe assets]
  EP --> ET[EditTimeline]
  ET --> RE[Renderer + realized-edit checks]
  RE --> PU[Export / publish receipt]
  PU --> ME[Observed outcomes]
  ME -. controlled evaluation .-> VF
```

Every result can link to a run/attempt, exact inputs, implementation/config/model identity, time domain, spatial support, coverage and authority. Not every result needs the same payload. A source match, OCR observation, human judgment and renderer command are intentionally different contracts.

### Names that must stop colliding

| Name | Meaning |
|---|---|
| MediaAsset | Exact bytes/streams with content hash and timeline origin |
| SourceIdentity | Logical full source/episode identity; may have multiple encodes |
| SourceAlignment | Temporal correspondence between reference and source; not pixel identity |
| RegionalCorrespondence | Spatial support + source time + verification; negative search scope explicit |
| Observation | Measured/model-produced signal, not an approved fact |
| Interpretation | Derived assertion over identified inputs, with uncertainty |
| CanonicalAnalysisTimeline | Materialized analysis dimensions; implementation/schema versions separate |
| ReferenceEvidenceView | What is observed in one reference; compatibility alias for multimodal ReferenceDNA v2 |
| ReferenceEligibilityView | Which reference facts may guide a particular operation; compatibility alias for ReferenceDNA v1 retrieval |
| ValidatedFactView | Hash-bound human approval/correction at declared field/range scope |
| EditingPolicy / Editing DNA | Future population-level distributions with support and applicability, not a detector output |
| EditTimeline | Executable plan for a new clip; always distinct from analysis |

Do not rename files wholesale. Add explicit semantic identities in manifests and document old schema aliases first.

## 2. Minimal stage/sandbox boundary

A stage adapter needs only these declarations:

```text
StageSpec
  stage_id, implementation_id, implementation_digest
  input_contract_versions[], output_contract_versions[]
  model_refs[], config_schema_version, resource_class

StageInvocation
  attempt_id, run_id, spec_ref, inputs{port: ArtifactRef}
  config_ref, dataset_manifest_ref?, budget, output_namespace

StageResult
  status = completed | cached | failed | skipped | not_applicable | unknown
  outputs{port: ArtifactRef}, input_refs, implementation/config/model refs
  coverage, warnings, metrics_ref?, started_at?, finished_at?
```

These are proposed contracts, not new implementation code. Existing `Stage.run(ctx)` can be adapted at selected boundaries; no immediate rewrite of all stages. Implementations may emit multiple artifacts. Python function calls can remain local. Run identity includes the ordered/conditional plan; an attempt records actual disposition. A cache hit refers to the original producing attempt and is a distinct current-attempt result.

**Do not store giant arrays in envelopes.** Payloads keep their own typed schemas; tensors/descriptors/curves live in hashed blobs. A universal “event dictionary” would erase array shape, timestamp precision and object identity.

### Sandbox lifecycle

1. Select a real snapshot and clone **references to immutable inputs**, not production job state.
2. Choose one compatible implementation; version and license/weights/preprocess identities required.
3. Resolve an isolated output namespace and resource budget. Candidate has no production DB/review write capability.
4. Run calibration inputs only; record config/rules hash. Freeze the rules before opening holdout.
5. Run benchmark through a separate evaluator with label access. Stage adapter never receives Gold/holdout truth.
6. Compare per-case outputs, abstentions, failures, cost and uncertainty, not one aggregate score.
7. Human records ADOPT / KEEP EXPERIMENTAL / FAIL / PARK decision. Promotion changes an explicit version pointer after compatibility and regression gates.
8. Rollback points back to the previous version; outputs/history remain immutable.

No live “swap model” button should mutate an active CREATE job. “Clone → replace → benchmark → compare” is the correct future interaction. Expensive jobs need explicit user action and a budget; read-only System Lab views never execute them.

## 3. Storage and identities

### Current strengths to reuse

`dataset_factory/registry.py`, `object_store.py`, `analysis_runs.py`, `multimodal_cache.py` already implement much of the required machinery: atomic or append-only storage, hashes, immutable run snapshots, local/Azure object adapters and cache-aware enrichment. Extend these rather than introducing another artifact store.

| Identity | Proposed definition | Immutable? |
|---|---|---|
| Asset identity | SHA-256 of bytes; stream/timebase descriptor separately hashed | Bytes yes; aliases/locations append |
| Logical source | Stable episode/source ID + equivalence links between encodes | Record versions yes; identity merge is explicit event |
| Frame identity | Asset hash + stream + decoded PTS/timebase + decode/preprocess spec; requested ms stored separately | Yes |
| Model identity | Family + exact weights digest + inference/preprocess implementation + precision/runtime constraints | Yes; name alone insufficient |
| Config identity | Canonical serialized config hash including defaults, sampling, thresholds and units | Yes |
| Artifact identity | Bytes hash + typed manifest, schema/version, producer and input refs | Yes |
| Evidence identity | Producer artifact + local record identity + temporal/spatial scope | Yes |
| Prediction identity | Exact payload hash + schema/projection version; scoped to reference/run | Yes |
| Review identity | Append-only review ID targeting exact prediction hash, field/range scope and reviewer/time | Yes; supersession separate |
| Run identity | Run ID + frozen input/config/code manifest; each retry gets attempt ID | Yes manifests; status projection mutable |
| Dataset identity | Hash of item IDs, source/creator/asset groups, inclusion rules, label snapshot and split assignment | Yes |
| Experiment identity | Baseline/candidate specs + dataset manifest + frozen rules + evaluator + execution attempts | Yes |
| Policy identity | Training/aggregation inputs + eligibility/split/config/code + population + support/uncertainty | Yes |
| Render identity | EditTimeline hash + assets/fonts/runtime/config + realized media hash | Yes |

### Placement and retention

| Class | Authority | Regenerate / deduplicate |
|---|---|---|
| Raw source/reference media | Content-addressed object store + logical asset registry | Never silently replace bytes; dedupe exact bytes; alternate encodes linked, not identical |
| Audio proxies/frames/stems | Derived blobs keyed by asset/time/preprocess | Rebuildable; sparse frames reused across tools; stems retained only if expensive/useful |
| Model outputs/signatures | Immutable producing artifacts | Recompute only on identity change; same-input reuse permitted; negative results cached with search/coverage scope |
| Raw observations | Immutable artifacts | Never rewritten by fusion or human corrections |
| Canonical/reference views | Versioned materialized snapshots | Rebuild from exact evidence + policy + review snapshot; old snapshots retained while referenced |
| Human reviews | Append-only canonical Dataset registry | Never inferred, overwritten or garbage-collected while referenced |
| Gold/holdout | Evaluation-only namespace and immutable split/label manifests | No planner/generator label access; exposed holdouts become development sets |
| Experiments | Isolated immutable manifests/results | Failed outputs preserved; bulk temporary derivatives may expire under explicit retention |
| Learned profiles/Editing DNA | Canonical policy registry with provenance | Materialize from eligible facts; population/field versioned; invalidate stale policy eligibility |
| Renders | Object storage + receipt | Content hash; derivatives regenerated from frozen plan if economical |
| DB/search/vector indexes | Derived indexes/status/access metadata | Rebuildable; not sole repository of labels or model outputs |
| System Lab JSON/screenshots | Presentation/build outputs | Regenerable, never authoritative evidence |

**Current gaps:** `local_cache_index_v1.jsonl` contains 15,330 locator rows; that is not 15,330 unique assets. `media_knowledge` stores canonical projections under a broad fusion kind. Local report paths are used by the Lab builder even where CAS refs exist. Repository `artifacts/` alone is not migration-safe authority. Remote durability is **UNKNOWN** until object existence/restore is independently tested; adapter code is not proof of an operational backup.

### Temporal and spatial contracts

- Keep original decoder PTS/timebase, source seconds and reference time explicitly. Normalize UI/evidence lookup to integer milliseconds without discarding the original rational timestamps.
- Use half-open intervals `[start,end)`. Boundary operations are points with a separate removed **source** interval.
- Every correspondence carries both source and reference ranges. Reordered/multi-span mapping is a list, not one global offset.
- Bbox schema declares `xywh` versus `xyxy`, normalization, canvas/panel coordinate space and transform to parent.
- A partial frame match validates only its support region. Whole-canvas SOURCE cannot be inferred from one face match.
- Record `OBSERVED`, `SUPPORTED_BRIDGE`, `UNKNOWN`, `NOT_SAMPLED`, `SEARCH_INCOMPLETE`, and `NOT_APPLICABLE` distinctly where useful. None are silently negative labels.

## 4. Review and learning boundary

Current canonical v1.1 is safe as a **human-constrained inspection view**, not sufficient for broad autonomous Editing DNA. Existing source edits and some music/beat observations can support narrow descriptive questions, with their exact review scope and sample counts.

A future ValidatedFact projection should expose:

```text
prediction_ref, field_path, value, time/region scope
judgment_ref, judgment_scope, corrected_value?
authority = measured | model | derived | human_confirmed | human_corrected
eligibility_by_operation, population, source_family, split
uncertainty, contradictions, supporting_reference_ids
```

Rules:

- Aggregate “Yes” only approves the stated question, not hidden font, audio-origin or motion-origin fields.
- PARTIAL remains field-specific. Unspecified parts remain uncertain.
- A corrected boundary does not approve discarded tails or newly inferred pixels.
- Confirmed music presence does not establish licensed asset identity or editorial addition.
- Confirmed cut+impact beat does not independently verify impact subtype or source origin.
- Same-source/cross-encode/near-duplicate references must share evaluation groups. The existing source/job exclusion in `reference_hints` remains; add group/split eligibility rather than remove it.
- Editing policies need denominators: eligible references, observed time, unavailable regions, support and contradictions. Ten agreeing fragments from one video are one reference of support.
- Do not learn causality from creator cadence or raw engagement. Performance is confounded by topic, creator, exposure, audience, publication time and platform changes. Existing Instagram sync already contains a conditional auto-fit for four legacy ranking constants; it has no fitted rows in the inspected DB. This is a separate mechanism, not future Editing DNA. Review its media-ID cross-validation and automatic promotion before enabling outcome-driven policy changes.

## 5. Model strategy and compute hierarchy

Costs below are relative estimates. No new hardware/model benchmark was run.

| Layer | Runs when | Placement / critical path | Cost/control |
|---|---|---|---|
| Deterministic metadata/CV/DSP | New asset or affected bounded region | CPU first; necessary metadata in critical path | Hash/probe/lexical search/signal summaries; hard sample/pair budgets |
| Task models: ASR, VAD, diarization, OCR, faces, PANNs | Once per asset/spec or selected missing evidence | T4 batch; ASR needed for dialogue selection, sparse visual analysis can be lazy | Cache outputs; unload/schedule models; no duplicate ASR per product surface |
| Copy/semantic embeddings | Source indexing once; reference candidate queries | T4 offline/on-demand; never UI scrubbing | Copy identity and semantic relevance use different indexes/metrics |
| Local multimodal model | Only a bounded ambiguous semantic question with measurable benefit | Optional offline/enrichment | Not frame-by-frame provenance; preserve abstention and prompt/model identity |
| Large reasoning model | Architecture, source-grounded story proposal, difficult offline critique | Human/offline or bounded selected-story calls | Not per-event labeler; deterministic guards remain final authority |
| VLM unique-asset enrichment | Unique asset lacks useful description | Asynchronous opt-in; no normal render dependency | Analyze once per asset; semantic description is not source-match proof |
| Future sports models | A selected sports capability pack | T4 selective object/scoreboard/replay inference | Domain training/labels needed; no generic YOLO claim of ball/player identity correctness |
| Rendering | Accepted EditTimeline | CPU/NVENC/local/cloud selected by capability | Plan/duration/asset gates before execution; receipt after |

### Hardware plan

- **CPU-only:** metadata, transcript retrieval, cached fusion, ORB/SIFT, regional verification on bounded candidates, DSP, manifest building, rendering fallback. ASR on CPU is possible but latency must be measured; do not promise interactive full-source analysis.
- **T4:** one controlled GPU-heavy phase at a time by default; batched ASR/OCR/audio/features, small descriptor candidate experiments, selected clip ASD. Sparse DINO/LightGlue feasibility is plausible, not measured here. Do not sum model weights and call that peak VRAM.
- **A10:** larger batch/concurrency after profiling; same contracts. It does not solve sparse-query coverage or missing labels.
- **A100/stronger:** long-form/high-volume indexing or justified training later. No current quality blocker requires it.
- **Laptop worker:** existing authorized local media/transport work remains unchanged. Future adapter must declare device, model digest and output parity; do not trust laptop/cloud results as identical by name alone.
- **Cloud worker:** immutable input manifest, scoped output namespace, capability lease, retry/timeout and cost budget. Add only when measured jobs need isolation/scale.

Parallelize independent CPU preprocessing and independent assets. Serialize competing GPU models until measured headroom exists. ASR, OCR, signatures and source indexes are highly cacheable. Regional dense sampling, source-audio comparisons, exact font crops and semantic asset descriptions should be lazy. Canonical projection remains CPU-only and cheap. Long-form needs bounded chunks plus explicit cross-chunk story/speaker identity, not dense copies of the short-form sampler.

Storage arithmetic: one 512D float32 vector is 2,048 bytes; at 1 fps that is 7,372,800 bytes/hour before metadata/index/crops. Six views are ~44.2 MB/hour decimal. This is a calculation, not a measured SSCD index. DINO patch tokens can be orders of magnitude larger; retain only selected frames/pooled regions unless a benchmark justifies patches. Current regional experiment actually stored ~66.4 MB/12 references, including source signatures; do not advertise it as only a few hash bytes.

## 6. Promising product uses

All are **proposals**; “coverage” means existing primitives, not completed product support.

| Use case / user value | Signals + existing coverage | Missing component | Smallest MVP | Risk / reuse |
|---|---|---|---|---|
| Source-to-short explanation | Existing alignments/KEEP and canonical visual tracks | Reliable regional provenance | One verified pair with human-supported overlay intervals | Wrong pixel attribution; reuse current review/Lab |
| Creator style fingerprint | Captions/layout/music/beat tracks | Field-approved population aggregation | One creator, five independent reviewed videos, descriptive ranges only | Style/context confounding; reuse style contracts |
| Editing rhythm comparison | Cuts/beat timing/source speech | Coverage-normalized distributions | Compare two reviewed references; no effectiveness claim | Missing events bias cadence; reuse timeline |
| Caption presentation transfer | Existing caption renderer/style fields | Reliable ownership/placement and approval scope | Confirmed placement/size preset with new words | Embedded TV text; reuse ASS/fonts |
| Edit-quality diagnostics | Render receipts, source words, safe cuts | Unified issue evidence view | Explain clipped words, invalid joins, missing assets | Quality ≠ engagement; reuse safety guards |
| Reference deviation report | Reference geometry + new render frames | Explicit supported-target tolerances | Show bbox/caption placement deviations | No pixel-clone promise; reuse normalized geometry |
| Asset reuse/rights ledger | Content hashes, asset refs | Rights/usage metadata and approximate-match review | Exact repeated insert assets and usage map | Hash does not prove copyright ownership; reuse CAS |
| Transcript-to-edit audit | Source words + TimeRemap | Concise source/final correspondence report | Click final phrase → original span and removed context | ASR errors; reuse alignment/receipt |
| Caption accessibility audit | OCR/rendered captions/ASR | Reading-speed/contrast/coverage rubric | One render with missing-caption and unsafe-area checks | Text ownership ambiguity; reuse caption tracks |
| Multicamera podcast reframe | UltraFace/LR-ASD/crop tracks | Multi-source synchronization/identity | One already synchronized two-camera session | Wrong speaker; reuse camera and source clocks |
| Long-form story map | ASR, semantic windows, selection | Cross-chunk dependencies and entity continuity | One hour, cached transcript chapters + evidence links | Summaries lose context; reuse story contracts |
| Search by editing behavior | Motion/layout/text/beat indexes | Validated structured search | Find reviewed punch+impact or split examples | Missing evidence mistaken for absence; reuse typed events |
| Sports highlight shortlist | Existing audio/shots/ASR | Game clock, replay, scoreboard and domain labels | One match, human review of candidate goals/plays | Crowd noise alone is not highlight truth; shared media/events |
| Player-focused compilation | Future detector/tracker, jersey identity | Reliable identity and occlusion handling | One game, one manually chosen player, assisted track review | Ball/player identity shifts; domain track payload |
| Commentary synchronization | ASR/audio plus event time | Sports clock-to-video alignment | Link commentator phrases to reviewed plays | Broadcast delay; reuse temporal alignment |
| Replay/duplicate suppression | Copy fingerprints/local matching | Replay-specific temporal validator | Flag repeated segments for review | Slow-motion/camera angle differences; reuse correspondence |
| Revision impact explorer | Immutable EditTimeline versions | Field-level diff + render receipt links | Compare two edit plans without rerendering | Plan diff ≠ realized quality; reuse CAS/Lab |
| Controlled edit hypotheses | Performance records + policy versions | Exposure-aware experiment design | One A/B caption presentation trial with assignment recorded | Confounding/insufficient sample; never train blindly on likes |
| Source context integrity report | Story dependency + removed passages | Independent factual/context rubric | Flag edits that omit a necessary answer qualifier | LLM judgment uncertainty; deterministic source anchors |
| Evidence availability planner | Coverage + cost/latency history | Budgeted acquisition policy | Show cheapest missing evidence needed for one UNKNOWN | Must not auto-run jobs; reuse manifests |

## 7. Evolution gates

Short-form first: trustworthy evidence → narrow descriptive style → controlled template transfer. Long-form adds chunk/context identity. Sports adds domain entities/clocks/replays. Publishing/measurement adds outcome provenance and causal discipline. None requires changing the core evidence/decision/execution separation.

A domain pack is admitted only with an explicit question, input/output schema, labeled dataset, failure policy and resource budget. “A model is available” is not a product requirement.
