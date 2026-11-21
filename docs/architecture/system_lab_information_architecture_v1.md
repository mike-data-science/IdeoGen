# System Lab information architecture v1

**Conceptual redesign only. Preserve the current visual shell, graph renderer, shared cursor, timeline and evidence inspector.**

## 1. What System Lab represents

System Lab is an **evidence and experiment workbench over the actual system**. It should not imply that all architecture nodes ran for every video, that every saved output is correct, or that every library mentioned in research is installed.

The first question depends on context:

- **System:** What capabilities exist, and how could they connect?
- **Run:** What actually happened in this execution—or what saved evidence was assembled into this snapshot?
- **Moment:** What is supported at this timestamp, in this spatial region, and where did that support come from?

Keep those three modes. Add **Compare** as an experiment context, not a fourth universal mode. Avoid more primary navigation.

## 2. One typed graph, several lenses

Do not create seven separately maintained graph catalogs. Keep one registry of entities and typed relationships; each lens selects permitted edge types and labels its semantics. Runtime graph instance and static capability graph share stage IDs but are different objects.

| Lens | Nodes | Edges mean | Must not imply |
|---|---|---|---|
| Execution | Run attempts/stage invocations | Actual prerequisite/order and artifact handoff | A code import or artifact presence means execution |
| Evidence lineage | Measurements, interpretations, regions, judgments | This result used these inputs, at this time/region | Correlated outputs are independent support |
| Creation | Selection, construction, safety, style, EditTimeline, render | Decision responsibility and actual compilation/execution | Best Clip ranking is retention construction |
| Validation and learning | Predictions, review scopes, eligible facts, policies | Approval/correction/eligibility/training dependence | Every child field of a reviewed aggregate is approved |
| Experiment comparison | Dataset/rules/baseline/candidate/evaluator/decision | Frozen lineage, comparator and promotion history | Proposed model has measured results |
| Assets and persistence | Media, artifacts, indexes, aliases, replicas | Derivation, content identity and storage location | Local path is canonical identity or remote backup exists |

**Tools/models** are a selectable overlay joining stages to pinned implementations/weights; imports alone are shown only inside implementation detail. Graphify supplies “open implementation / callers / related docs,” not user-facing pipeline arrows.

The required architecture JSON edge types—`data_flow`, `evidence_flow`, `execution_dependency`, `artifact_dependency`, `learning_dependency`, `experiment_dependency`—remain distinct. Optional `implements`, `uses_model`, `stored_as`, `supersedes` relations can be added later without changing data-flow meaning.

### Example: the same arrow in different contexts

ASR → Source matching:

- System lens: transcript contract is a possible input.
- Execution lens: this invocation read this exact transcript artifact (if recorded).
- Evidence lens: these particular words support this source window.
- Tool overlay: the transcript producer identifies WhisperX/model/weights only when saved.
- Validation lens: source identity approval does not approve regional pixel provenance.

## 3. Sections and questions

| Section | Primary question | Data authority | Information shown first |
|---|---|---|---|
| Explore | How does this part work? | Typed capability registry + code evidence | Stage purpose, inputs/outputs, implementation status, related stages |
| Runs | What happened to this asset? | Immutable run manifest; composite snapshot clearly marked | Actual stage disposition, available/omitted evidence, errors, producing attempt |
| Experiments | What changed, and did it help? | Frozen experiment/data/rules/evaluator artifacts | Baseline → candidate → per-case metrics → decision/limitations |
| Models & tools | What does this tool contribute here? | Implementation/model registry plus research evidence | Actual uses, alternatives, weights/config identity, deployment scope |
| Signals | What was measured? | Raw measured artifact and producer | Real value/units/shape/time/coverage before interpretation |
| Learn | What does this term mean here? | Progressive concept registry linked to actual facts | One sentence + real example + technical detail on demand |
| Future Sandbox | Can this implementation improve this stage? | Isolated clone manifest and explicit budget | Compatible alternatives, input/data scope, run cost, benchmark gate |

No production mutation from Explore/Run/Moment. Sandbox execution is a distinct future action, not a side effect of node selection or scrubbing.

## 4. System / Run / Moment semantics

### System mode

Show only verified capabilities plus clearly planned/experimental/failed entries. “Implemented” and “production” are different facets. Link every stage to an actual implementation path/version; architectural proposals are dashed and labeled. Separate current backend, CLI, research and collection paths. A single linear pipeline cannot describe them all.

Collapse tools into the stage by default. Expand a node to distinguish raw measurement, interpretation and projection. ReferenceDNA should expose whether the user is seeing multimodal observations or eligibility/retrieval, not an unexplained universal DNA stage.

### Run mode

A **recorded execution** needs attempt-level metadata. A **composite evidence snapshot** can combine a frozen Analyzer output, later human-constrained canonical timeline and current job history. Both are useful; only the first may report coherent execution order/runtime.

Disposition vocabulary:

- EXECUTED: this attempt has a producing record.
- CACHED: this attempt records reuse and points to producer.
- SAVED EVIDENCE: artifact exists; attempt disposition unknown.
- SKIPPED / NOT APPLICABLE / FAILED: explicit recorded state.
- UNKNOWN: missing or incompatible telemetry.

Do not backfill `EXECUTED` from the latest SQLite `done` row. Do not add timings from different attempts and call them a run duration. Show sampling/normalization limits and input identity changes. An old successful stage is not evidence that a new model version executed.

### Moment mode

One cursor continues to control all views. Time domain must be visible when source and reference differ. A source time is a mapping with uncertainty, not a second independent UI cursor.

At a moment, separate:

1. **Measured:** actual saved transform, OCR box, spectral curve, word time.
2. **Interpreted:** candidate zoom, layout, text role, music/SFX type.
3. **Reviewed:** specific human statement/correction and approved scope.
4. **Missing:** not sampled, no saved artifact, unresolved source window, unknown provenance.

Select a fact to highlight its actual input path. A whole-canvas correspondence highlights only the pixels supported by that match; absent support in another panel stays UNKNOWN. Show raw evidence and current projection side by side when a human correction differs.

A useful real teaching example is the Bobby match at 77.25 s: 41 inliers, inlier fraction 0.5775, gate 0.60, result UNKNOWN. Explain **why it was rejected**; do not secretly reinterpret it as a confirmed source match. The exact raw artifact is the authority for displayed values.

## 5. Inspector contract

Default order:

1. **What is claimed?** Value, time/region and state.
2. **What supports it?** Actual frame/signal, source ref, coverage and disagreement.
3. **Who/what produced it?** Stage/implementation/model and exact version if recorded.
4. **What consumed it?** Typed downstream links, not every import.
5. **How was it validated?** Review scope, holdout membership, experiment outcome.
6. Collapsed: payload schema, code paths, hashes, configuration, score definitions.

Keep RECORDED / DERIVED / UNKNOWN / ILLUSTRATIVE for evidence presentation, but add orthogonal authority: HUMAN_CONFIRMED / HUMAN_CORRECTED / UNREVIEWED. A human-corrected timeline is both a recorded artifact and a human-derived projection. One enum cannot express both.

Confidence display requires `metric_name`, `value`, `scope`, `calibration_ref?`. Alignment coverage 0.95 is not “95% likely correct.” A fixed heuristic .65 is not calibrated probability. Missing confidence stays missing.

## 6. Experiments and alternatives

Show baseline/candidate inputs, differing implementation/config, frozen dataset groups, coverage, false attribution, UNKNOWN and resource cost. Preserve failed cases. A comparison should answer “What decision did this experiment unlock?” and “Was its holdout already exposed?”

A model alternative is eligible only if input/output contract compatibility is declared. SSCD candidate retrieval and LightGlue geometric verification are not interchangeable roles. FAISS is an index, not an embedding model. DINO/CLIP cannot be displayed as installed alternatives solely because research mentions them.

Promotion records should link to exact rules and dataset hashes. A new candidate is not a new default. Rollback changes a production pointer only after a separate authorized action.

## 7. Progressive learning taxonomy

Organize concepts by question, not alphabet alone:

1. **Objects and time:** asset, frame, timestamp, timebase, region, interval.
2. **Signals and models:** feature, ASR, OCR, embedding, flow, spectral flux.
3. **Correspondence:** fingerprint, retrieval, alignment, attribution, geometry.
4. **Evidence and uncertainty:** observation, inference, confidence, UNKNOWN, provenance.
5. **Evaluation:** ground truth, precision, recall, false positive, abstention, holdout.
6. **Editing:** story, selection, retention, source operation, analysis timeline, EditTimeline.
7. **System operation:** stage, run, artifact, cache, model identity, experiment, promotion.

Each concept record needs: beginner sentence, technical definition, actual producer/consumer links, a visual-example template, recorded-example refs if present, prerequisite terms and common misconception. A template is illustrative unless populated from saved evidence. The UI copy itself is not authored here.

| Term | Beginner explanation | Technical meaning | IDEOGEN location / useful visual |
|---|---|---|---|
| Canonical | The agreed representation for a particular purpose | Versioned authoritative projection/contract, not universal truth | Analysis dimensions beside executable EditTimeline; label purposes |
| Provenance | Where this result or content came from | Evidence/asset/producer lineage; pixel origin is one subtype | Reference region linked to source crop and producing artifact |
| Source attribution | Which original supplied this content | Identity decision with declared temporal/spatial scope | Short region ↔ source frame; unsupported pixels masked |
| Temporal alignment | How two recordings line up in time | Mapping between time domains, potentially piecewise | Reference/source timelines connected by spans |
| Temporal segment matching | Finding copied passages across videos | Similarity paths linking subsequences, allowing gaps/multiple spans | Real or labeled illustrative query-source similarity matrix |
| Embedding | A compact numeric description for comparison | Learned vector with task-dependent distance geometry | Nearby candidates with actual similarity and wrong-neighbor example |
| FAISS | A tool for searching many vectors | Vector index/search library, not descriptor or truth | Query vector → ranked stored candidates |
| ORB | A way to find distinctive image points | Binary local feature detector/descriptor | Actual saved matched keypoints; never invented flow arrows |
| RANSAC | Finds a geometric fit despite bad matches | Robust model estimation from hypothesized subsets/inliers | Inliers/outliers plus actual fit/gate |
| Optical flow | How visible points appear to move | Dense/sparse displacement field between frames | Real vectors only if saved; otherwise ILLUSTRATIVE |
| Homography | Maps a planar view to another view | Projective 3×3 mapping, not always valid for a whole 3D scene | Grid warp with clearly stated planar assumption |
| Perceptual hash | A small signature of image appearance | Lossy fingerprint; distance is not identity probability | Same crop/resize versus unrelated visual hash distances |
| Regional retrieval | Search using part of a frame | Region-conditioned candidate ranking | Top panel query → source crop candidates |
| Split-screen attribution | Check where each panel came from | Independent spatial correspondence under one layout | Both-source and source-plus-insert examples |
| Fingerprint | A reusable compact content signature | Deterministic or learned identity-oriented descriptor | Asset → signature ref → match; exact hash separate |
| Evidence | Something recorded that supports a claim | Typed measurement/model output with identity and coverage | Raw transform → zoom interpretation |
| Inference | A conclusion drawn from evidence | Model/heuristic interpretation, possibly wrong | Derivation ladder with uncertainty |
| Confidence | A score whose meaning must be stated | Probability only if calibrated; often similarity/coverage/heuristic | Label score type beside value, not generic percent certainty |
| Precision | How often accepted detections are right | TP/(TP+FP) under specified labels and policy | Correct/wrong accepted counts with UNKNOWN outside denominator |
| Recall | How much real content was found | TP/(TP+FN), requiring exhaustive positives | Only display with labeled search space; otherwise unavailable |
| False positive | A claim made when it is wrong | Accepted positive against a labeled negative | Source crop wrongly declared inserted |
| Abstention | The system declines to decide | UNKNOWN output rather than accepted class | Coverage/accepted correctness alongside unknown count |
| Holdout | Examples kept out of tuning | Frozen independent evaluation split with group isolation | Source-family groups separated; exposed set marked development |
| UNKNOWN | There is not enough evidence to decide | Explicit epistemic state, not empty/negative label | Unsampled interval distinct from verified absence |
| Artifact | A saved result with an identity | Bytes plus hash/schema/producer manifest | Artifact chip → exact producing inputs |
| Pipeline | A connected set of processing steps | Conditional execution plan, not every architecture edge | Backend CREATE path versus research path |
| Stage | One responsibility with inputs and outputs | Replaceable implementation behind a domain contract | Input → method → signal → output |
| Run | One identified execution or declared snapshot | Frozen plan/input identity plus attempts; composite scope explicit | Attempt timeline/cache reuse origin |
| Model | A trained function producing predictions | Weights + preprocessing + runtime identity | Name, exact digest and stage use |
| Feature | A measurable description used by another stage | Scalar/vector/box/time series with units and shape | Actual scale delta, OCR bbox or RMS curve |
| ASR | Turns speech into timed words | Speech recognition plus alignment | Saved waveform/words; missing words not invented |
| OCR | Finds and reads visible text | Text detection/recognition, separate from role identity | Actual box/text then caption/brand role |
| Scene boundary | A physical change between shots | Cut/transition timestamp evidence | Before/after frames and uncertainty window |
| B-roll | Supporting visuals used around the main story | Semantic editorial role, not synonymous with non-source pixels | Provenance label separate from role |
| Source-native | Visible content came from the matched source | Verified source-region correspondence, perhaps reframed | Same source shown full/panel without inserted label |
| Inserted visual | Content not established as coming from the source | Provenance claim requiring sufficient source-search evidence | Candidate/verified insertion with search scope |
| Motion transform | How image geometry changed | Estimated scale/translation/rotation with fit quality | Actual transform values → semantic candidate |
| EditTimeline | Instructions for creating a video | Executable, validated editing IR | Source spans + captions/camera → rendered receipt |
| ReferenceDNA | A summary of a reference's observed editing | Existing v1 eligibility and v2 multimodal views need disambiguation | Evidence summary plus operation eligibility, not one magic node |
| Editing DNA | Future reusable patterns learned from trusted examples | Population-scoped distributions/policies with support and uncertainty | Supporting independent videos, contradictions and unknown fields |
| Cache | Reuse a result when its inputs are unchanged | Keyed output reuse with producer identity | Current cached attempt linked to original executed attempt |
| Promotion | Choosing a tested implementation for a defined scope | Explicit version pointer after quality/cost/compatibility gates | Baseline/candidate/holdout/decision chain |

## 8. Truthfulness acceptance checklist

- No execution edge without recorded execution evidence; static capability arrows labeled as such.
- No model/tool listed as used merely because installed or imported.
- No run duration inferred from mixed attempts.
- No unseen samples treated as negative evidence or continuity.
- No derived or human-corrected field displayed as directly measured.
- No semantic similarity displayed as regional pixel identity.
- No experiment decision silently changed by graph rebuild.
- No source native versus inserted claim without scope and uncertainty.
- No automatic analysis, sandbox execution or production writes from the explorer.

These are information-model requirements; they do not require another visual redesign.
