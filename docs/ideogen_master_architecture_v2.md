# IDEOGEN Master Architecture v2

**2026-10-13 · Planning/audit only · [Machine-readable plan](ideogen_master_architecture_v2.json)**

IDEOGEN is three engines over the existing application: **REVERSE** explains professional editing from evidence; **CREATE** selects stories and constructs executable edits; **LEARN** turns verified references, approved outputs, corrections and outcomes into better policies. Implement this by extending the current pipeline and Dataset Factory, not by rebuilding IDEOGEN or introducing three services.

This document sets the target engine boundaries and the next quality-focused migration. It updates the engineering priorities in [Architecture Freeze v1](ideogen_architecture_freeze_v1.md) and [Master/UX Convergence v1](ideogen_master_architecture_ux_convergence_v1.md). Existing identity, storage, compatibility and UX decisions remain valid. Proposed contracts below are planning specifications, not implemented schemas. This task adds only this document and its JSON companion; it does not authorize implementation, media rendering, model installation, refactoring, staging or committing.

## 1. Audit basis and current reality

Audited working checkout: `main`, HEAD `e100fb3b13684e925eab5dfef297b4318084694f`, with extensive pre-existing staged, modified and untracked work. HEAD alone does not describe current functionality. Evidence comes from direct source reads, existing reports/tests, and read-only Graphify navigation over its 6,233-node graph. Graph queries were truncated navigation hints, not proof of runtime behavior; source files decide current status. No graph regeneration or live pipeline execution was performed.

| Finding verified in current files | Architectural implication |
|---|---|
| `backend/server.py:_stages` runs ingest → ASR → diarize → events → clipping_evidence → candidates → score → retention_edit_planner → micro_speech_cleanup → safe_edit_execution → camera → render → source_analysis. | Retention editing already runs in production; do not propose promoting it from scratch. Deep whole-source enrichment remains after renders. |
| `cli.py:_stages` has the same main order, plus VisualJoinTreatment and AiEditPlan stages before render. | Audit both entry points when integrating policy; their presentation paths differ. Do not silently enable the extra CLI stages in the backend. |
| `candidates/stage.py` invokes `clip_plan.evaluate_selection`; its batch prompt selects stories **and** proposes conservative/retention edits and headlines. `ScoreStage` projects the v2 portfolio. | Selection and construction are separate stages in name but still partly coupled in the batch contract. Move semantic edit authority to the existing downstream retention stage. |
| `retention_semantic_decision.evaluate` enforces one selected story per call; `RetentionEditPlannerStage` loops over selected candidates. | Reuse one semantic analysis per selected story for every variant; do not run three model calls per story. The earlier selection batch is an additional call, not part of this one-call budget. |
| Production imports packaged Context Minimality, Variant Decision Planner and safety guards. It routes a unique dominating safe variant; ambiguous choices fall back. Later model removals are then guarded. | Existing routing is a foundation, not a complete edit-quality Critic over a consistent final variant set. |
| `reference_profiles.py` requires latest explicit approval and source spans. `editorial_hints` takes the first three profiles, with mostly duration/span/style statistics. | Add relevance retrieval and operation-specific trust. Approval alone does not establish professional provenance or verified alignment. |
| Dataset `SourceAlignment` accepts unavailable/weak/aligned/known_generation. Reference Shorts also recognizes external `verified_alignment`; generic aligned remains partial. | Introduce a verification overlay referencing unchanged v1 records. Do not pretend the typed v1 contract already accepts a verified status. |
| `clipping_styles.py` executes timed speaker/split/full-B-roll layouts using tagged local assets; camera supports bounded beat punches. `dynamic_layout_plan` is a projection of executable `layout_plan`. | Motion/B-roll exist today, but cadence is largely fixed and metadata driven. Extend these plans instead of building another compositor. |
| `CompositionGraph` appears in planning documents, with no runtime contract/executor found. | Phase 2 needs only a narrow derived projection for current capabilities, not an engine migration. |
| Legacy UI retirement is recorded in the 2026-10-11 parity ledger; compatibility routes and underlying Analyzer/Dataset APIs remain. | Legacy screens have already left normal navigation. Preserve infrastructure and redirects; backend deletion is later work. |

The existing production-retention report records an approved **generated** edit with known-generation mapping. That is useful approved-edit guidance, but does not automatically become a Tier A professional example. The saved Anton/Boxer/Lacy experiments show that necessary context depends on the chosen opening, and that missing ASR words or partial visual matches do not prove a source cut. Gold comparisons are evaluation evidence, not automatic permission to retrieve held-out edits.

Sources: [production-retention evidence](../artifacts/retention_edit_production_v1/README.md), [Context Minimality findings](../gold/retention_planner_v1/context_minimality/report.md), [variant-routing findings](../gold/retention_planner_v1/variant_decisions/report.md), [latency/count audit](production_clipping_count_latency_fix_v1.md), [legacy retirement](video_intelligence_legacy_ui_retirement_v1.md). Historical tests and render timings in those reports were not rerun here.

## 2. Engine ownership and visual system

```mermaid
flowchart TD
  RAW["RAW SOURCES: media + source identity"] --> E["Existing evidence extraction: speech/story, visual, captions, audio"]
  PRO["PRO REFERENCES: final only OR source + final"] --> R
  E --> R
  subgraph REVERSE["REVERSE — how was this edited?"]
    R["Existing Reverse Edit + source analysis"] --> A["Audio / transcript / visual alignment + gap validation"]
    R --> O["Story, edit, visual, Motion, B-roll, caption, audio, Attention DNA"]
    A --> D["Verified EditorDecisionDNA — Tier A operations only"]
  end
  O --> K
  D --> K
  subgraph KNOWLEDGE["KNOWLEDGE — existing Dataset Factory + artifact references"]
    K["ReferenceDNA + ProfessionalEditExample + verified decisions"] --> P["Versioned EditingProfile + bounded retrieval"]
  end
  E --> RECALL
  P --> RANK
  P --> SEM
  P --> PRESENT
  subgraph CREATE["CREATE — selection and construction stay separate"]
    RECALL["Candidate Recall: story windows + evidence"] --> RANK["Candidate Ranking: source story quality + portfolio"]
    RANK --> SEM["Selected story → ONE semantic analysis"]
    SEM --> V["Deterministic Safe / Tight / Aggressive plans"]
    V --> CR["Edit Critic: vetoes + winner / abstention"]
    CR --> CLEAN["Mechanical audio/join cleanup + final safety"]
    CLEAN --> PRESENT["Presentation Policy: captions, headline, audio + layout"]
    PRESENT --> PLANS["MotionPlan + BrollPlan + LayoutPlan"]
    PLANS --> ET["Canonical EditTimeline: source spans, speech, captions, audio"]
    ET --> CG["Derived CompositionGraph: layers, layout, motion, B-roll"]
  end
  ET --> RENDER["RENDER: existing FFmpeg adapter"]
  CG -. "current supported subset; future adapters later" .-> RENDER
  RENDER --> QA["QA: timing, joins, framing, captions, asset availability"]
  QA --> REV["REVIEW / PERFORMANCE: judgments, corrections, preferences, outcomes"]
  subgraph LEARN["LEARN — evidence eligibility before policy updates"]
    REV --> L["Existing learning records + versioned summaries"]
    L --> POL["Story/edit policy + creator/style/story-specific cadence"]
  end
  L --> K
  POL --> P
  POL --> RANK
  POL --> SEM
  POL --> PRESENT
```

REVERSE and CREATE share observations and identity; they never share authority over an already rendered edit. KNOWLEDGE is data owned by existing Dataset Factory/artifacts, not a fourth service. RENDER executes plans, and Review/Compare record decisions without automatically rendering or retraining. Existing Video Intelligence remains the inspection surface for Reverse and Learn; Projects/Clips/Editor remains Create.

Motion/B-roll feasibility is carried in evidence, candidate metadata and semantic analysis before the visible final planning step. The final step resolves their timing against the winning cleaned edit; it is not the first point at which they are considered.

## 3. REVERSE: reconstruct the professional edit

Question: **“How was this video professionally edited?”** Return observed grammar, alignment and evidence-backed decisions, with uncertainty on every unsupported dimension. Extend `reverse_edit/short_only.py`, its alignment/gap workflows, existing source analysis and `video_dna.py` projections.

| DNA | FINAL VIDEO ONLY: observable target | FULL SOURCE + FINAL: additional target |
|---|---|---|
| Story DNA | Opening, context, proof, escalation, payoff, CTA in the final story | Source story and semantic anchors; what opening/context/proof was selected |
| Edit DNA | Final cuts, spoken segment lengths, pauses and apparent joins | Retained source spans, verified removals, source-order changes and compression |
| Visual DNA | Framing, crop, color/layout, overlays, graphics and transitions | Source-vs-added visual evidence; altered framing where corroborated |
| Motion DNA | Zoom/punch, pan/reframe, text/object animation and transition cadence | Source camera motion versus editorial motion when correspondence supports it |
| B-roll DNA | Inserts, subject/content, placement, semantic relationship, cadence | Proven source reuse versus external insert; asset origin if documented |
| Caption DNA | Grouping, placement, emphasis, entrance/exit, typography approximations | Timing relative to source speech and retained units |
| Audio DNA | Speech, music, SFX, pauses, dynamics/ducking hypotheses | Audio source alignment, removed speech and join treatments where supported |
| Attention DNA | Visual changes, novelty, first change, interrupts and event coordination | Changes associated with retained/moved semantic units; still no audience-retention claim |

**Evidence level A — final only.** Tier B/C can learn presentation, pacing, motion, caption and audio grammar. Final Story DNA is descriptive; no source KEEP/REMOVE/MOVE, source compression ratio or omitted-context explanation is allowed. Displaying a fast-paced final does not prove that the editor removed source speech.

**Evidence level B — full source + final.** Reuse exact/probable source resolution, spectral/audio alignment, transcript alignment, local visual corroboration and gap validation. Store hook reconstruction, source-to-final mapping, verified KEEP/REMOVE/MOVE, compression, and contextual/causal hypotheses as EditorDecisionDNA only on verified regions. Availability of both files alone does not grant Tier A. Current raw `CUT`/gap vocabulary maps to target `REMOVE` only after matching gap validation or explicit verified editor operations; preserve the original label/artifact.

Source identity confidence, temporal alignment confidence, removal verification, professional origin and semantic-reason confidence are independent. Keep unmatched source head/tail as unselected material, not negative cut labels. Unknown or cropped frame mismatches are not proof of inserted B-roll. Missing words in ASR are not proof of removed video. A verified cut tells us **what** happened; “removed because redundant” remains a hypothesis until supported by source semantics or human review. Audio and visual channels may use different source intervals; an overlay or visual-only KEEP cannot establish spoken KEEP/REMOVE.

## 4. Reference knowledge and trust

| Concept | Definition and relationship | Existing foundation |
|---|---|---|
| **ReferenceDNA** | A versioned, artifact-backed description of one final reference across eight DNA families. Includes evidence level, trust tier, coverage and unavailable dimensions. Aggregates reference multiple DNA IDs rather than overwrite observations. | Video DNA, Reverse Edit short-only observations, Dataset DNA fields |
| **ProfessionalEditExample** | A verified professional final with provenance, final ReferenceDNA and optional full-source/verified-alignment/EditorDecisionDNA links. It can be final-only and is not automatically Tier A. | ShortRecord, SourceRecord, TrainingExample, batch/reference intake |
| **EditorDecisionDNA** | Operation-specific source-to-final decisions plus opening/context/dependency/compression explanations and uncertainty. Only Tier A professional examples teach KEEP/REMOVE/MOVE semantics. | SourceAlignment, gap validation, EditOperation, human correction overlays |
| **EditingProfile** | A high-level, versioned policy selecting story, hook, compression, pacing and presentation behavior. References supported DNA aggregates and eligible examples; never embeds another video's source speech/timestamps. | GenerationConfig, approved reference profiles, clip styles/templates and policy helpers |

Relationship: professional final → ReferenceDNA; professional source/final + verified mapping → ProfessionalEditExample with EditorDecisionDNA; eligible examples/aggregates → EditingProfile guidance; selected source story + profile → CREATE plans; reviewed outputs/corrections → LEARN updates. An approved generated edit stays an approved-output example unless professional provenance is explicitly verified. It may teach presentation and preferences; generated KEEP/REMOVE/MOVE must not be recycled as professional editing truth.

| Tier | Admission | Permitted teaching | Excluded teaching |
|---|---|---|---|
| **A** | Full source + professional final + verified identity/alignment overlay with reviewer/version/artifact hashes | Presentation grammar and verified KEEP/REMOVE/MOVE on covered regions; evidence-backed opening/compression/context decisions | Unverified gaps, uncovered source regions, guessed editor motives |
| **B** | Multiple final references consistently attributed to one creator/style | Presentation, pacing, motion/B-roll cadence, captions, layout, audio; distributions and variation | Source KEEP/REMOVE/MOVE and causal removal rules |
| **C** | Single final/inspiration reference, including paired media not yet verified | Tentative presentation grammar for the observed reference | General creator rules or source KEEP/REMOVE/MOVE |

Tier is not quality approval. Positive retrieval additionally requires the latest explicit approval; rejected/needs-fix/unreviewed records remain excluded from positive guidance. Negative and preference learning uses those labels explicitly, without treating rejected presentation as desirable. Final-only references must not need a fake source record: preserve the native short/media identity and attach final-only DNA by artifact reference; existing paired-reference intake remains the paired path until final-only attachment is extended.

**Reference DNA v1 minimum contract:** `schema_version`, DNA/example/native IDs, creator/style/story/language metadata, final media and analysis ArtifactRefs, optional source/alignment/verification refs, `evidence_level`, `trust_tier`, latest-review ref, eight DNA sections, per-field evidence/confidence/status, coverage/sampling resolution, detector/prompt versions, created time and limitations. Use append-only sidecars first; no v1 JSONL rewrite or table replacement. Add an explicit verification overlay because typed SourceAlignment v1 cannot represent `verified_alignment`; do not derive verification from its generic `aligned` status or a numerical score.

**Professional-edit retrieval v1:** filter latest approval → professional provenance → operation-specific tier → compatible story/language/style and source format → rank structural relevance → take up to three distinct examples → emit bounded structural hints and evidence refs. Creator match is useful only with actual coverage; fall back to broader profile guidance or no hints. Use current local registry scans and deterministic features first. No vector database, embedding job or new model is required. Exclude same-source/story evaluation examples and held-out creators according to the evaluation split. Source-level hashing/splits prevent the same edit appearing in train and evaluation under different IDs. Snapshot eligible IDs, review/verification versions, profile version and hashes into the plan/cache signature; revoked approval must invalidate reuse.

## 5. CREATE: one semantic decision, deterministic variants

Target pipeline:

**Evidence extraction → Candidate Recall → Candidate Ranking → Edit Construction → Edit Critic → Mechanical Cleanup → Presentation Policy → Motion/B-roll Plan → canonical EditTimeline + CompositionGraph → renderer → QA.**

| Stage | Owns | Reuse / near-term change |
|---|---|---|
| Evidence extraction | ASR/word timestamps, turns, audio curves, semantic anchors, cached visual/asset opportunities and uncertainty | Keep ClippingEvidence fast path; use cached deep analysis when available; do not block first output on whole-source enrichment |
| Candidate Recall | Broad distinct source-story windows with sufficient setup/proof/payoff | Existing `candidates/selection.py` and window fallback; carry visual/asset evidence without editing the speech |
| Candidate Ranking | Source-story merit, quality/duration gates, dedupe/diversity and portfolio | Existing selection/scoring; separate its batch response from retained-span edit proposals |
| Edit Construction | One selected story's semantic unit classifications, required dependencies, opening/payoff and proposed omissions | Existing `retention_semantic_decision.py` and `retention_edit_production.py`; one semantic analysis per selected story |
| Edit Critic | Compare variants of the **same** story; explain winner, tie, hold or reject | Extend Variant Decision Planner; no second candidate selector |
| Mechanical Cleanup | Word-safe filler/false-start/pause cleanup and audio/join execution | Existing micro cleanup + Safe Edit; rerun final continuity/duration gates after cleanup |
| Presentation Policy | Resolve profile + manual overrides; grounded headline, caption/audio policy, layout preferences | Existing creative variants, caption/styles/templates and layout helpers |
| Motion/B-roll Plan | Resolve semantic/audio anchors and available assets on final output time | Extend current layout and camera plans; output structured MotionPlan/BrollPlan/LayoutPlan |
| Timeline / composition | One executable editorial state and derived visual layer state | Keep EditTimeline; add small CompositionGraph projection with matching timeline revision |
| Renderer / QA | Execute supported state; verify streams, duration, joins, framing, captions and assets | Current FFmpeg + output validators; supervised audition/visual checks for quality |

**Editor Brain v2 is the evolution of the existing retention stage and guards, not a new agent, model or service.** The ranking batch may judge source merit/headline support but must not decide compression or emit variants. Its selected-story handoff contains immutable candidate/story IDs, source envelope, evidence/dependency refs, duration contract, ranking rationale and optional grounded headline basis. The construction stage cannot add/drop stories or change the ranked portfolio; zero/one/many selected stories remain supported.

One bounded semantic call returns source-owned unit IDs, class (`required_core`, `required_context`, `useful_optional`, `redundant`, `compressible`, `uncertain`), removal eligibility/confidence/evidence, dependencies, opening/payoff anchors, and visual-support opportunities. Complete omitted entries deterministically as **keep/unknown**, not inferred removals. Match current local sentence IDs to native story/ASR refs before sharing them with motion plans. Do not synthesize words or timestamps.

| Variant | Deterministic construction from the same analysis | Safety |
|---|---|---|
| **Safe** | Retain selected source order and necessary setup/proof/payoff; optional already-verified later entry only with sufficient context | Conservative baseline; uncertainty stays explicit |
| **Tight** | Remove high-confidence verified redundancy/optional material without dependencies | Same guards, required units and ending as Safe |
| **Aggressive** | Additional supported compression at verified sentence/phrase boundaries | Confidence standards never lower; hold if phrase/dependency evidence is inadequate |

Variants are plan alternatives, not three required output videos. Identical variants collapse; Aggressive may be held or equal Tight. “Aggressive” never means “remove uncertain context.” For Phase 1, only already-supported sentence omissions execute; phrase compression and spoken MOVE stay later. All variants preserve claims, causality, question/answer subjects, antecedents, meaningful emotional reactions and source order. A weak baseline is held for review rather than relabeled safe.

**Critic v1:** deterministic hard vetoes first: valid source IDs/times, protected-unit/dependency coverage, self-contained opening, causal continuity, proof/payoff/ending, duration contract, word boundaries and supported joins. Then compare verified redundancy removed, opening clarity, information flow, pause balance and cut burden, with profile-specific priorities and explainable feature deltas. Choose a uniquely supported improvement; ties/unknown evidence fall back to the safest valid baseline with an abstention. Shortest duration or maximum cut count is never the objective. The current dominance planner supplies the first comparison rule; Phase 1 does not need a new weighted model or LLM Critic.

Critic input includes available visual support, expected layout interruptions and audio/join risks, so it can penalize a cut that loses essential demonstration/reaction evidence. B-roll cannot rescue missing speech context. A post-presentation validation checks actual cadence/occlusion and can simplify optional motion; it cannot reopen candidate selection. Save `winner_variant_id`, alternatives, hard gates, feature deltas, reasons, profile/retrieval/analysis versions and fallback status.

**Cost contract:** preserve cheap recall and at most one bounded ranking batch where currently used; one semantic analysis per selected story; zero model calls for variant generation, Critic v1, cleanup and baseline presentation. Reuse the analysis for all three variants and plans. Cache by source/evidence/candidate/profile/retrieval/review/prompt versions. No automatic per-variant retry loop. On provider failure, keep the existing valid conservative portfolio/plans and explicit limitations. Existing cold semantic latency is material; do not run this call on every recalled candidate or start another deep analysis.

## 6. Motion, B-roll and attention across every layer

| Layer | Motion / B-roll responsibility |
|---|---|
| Evidence / REVERSE | Timed observed events, asset/subject hypotheses, speech/audio relation, confidence, sampling limits |
| KNOWLEDGE | Per-reference events and creator/style/story-type cadence distributions with evidence coverage |
| Recall / Ranking | Demonstration/reaction/visual-support opportunities and asset availability; story merit remains primary |
| Construction | Required visual proof/reaction anchors; omission effects; potential meaningful emphasis tied to retained units |
| Critic / cleanup | Veto removal of required visual evidence; carry join risks; remap surviving anchors after cleanup |
| Presentation | Joint caption/motion/B-roll/layout/audio attention budget; manual crop/frame and B-roll Off remain authoritative |
| Timeline / CompositionGraph | Structured, validated output-time events and layer targets; source/asset provenance |
| Renderer / QA | Capability checks, safe geometry, semantic timing, asset availability, visual/caption conflicts and realized cadence |
| LEARN | Approved event timing, edits/preferences and cadence conditioned on creator/style/story type |

**B-roll observations:** start/end and duration; subject/content; relation to exact spoken units; source type (`source_reuse`, external footage, screenshot, graphic, unknown); full-screen/split/overlay placement; transition in/out; frequency/occupancy; semantic purpose (proof, demonstration, illustration, context, contrast, cover join, unknown). Origin and purpose each require their own evidence. No origin inference from a frame mismatch.

**Motion observations:** zoom/punch-in, pan, crop/reframe, text entrance/exit, scale and position animation, graphic-object animation, transitions and animated emphasis; target, start/end, keyframe/easing evidence where available, and offsets to speech/audio events. Separate editorial motion from camera/subject motion. Sparse samples do not establish a continuous trajectory; subsecond animation timing remains unknown without dense/manual evidence.

**Attention observations:** visual change frequency, novelty, motion cadence, first visual change and pattern interrupts. Count grouped visual events once when simultaneous caption/B-roll/zoom changes form one interrupt; keep caption-only changes separately so karaoke does not inflate scene cadence. Record observed coverage, event interval distributions and timing by hook/context/proof/payoff. Attention DNA is an edit descriptor, never measured audience retention.

### Structured CREATE contracts — specification only

All three plans carry `schema_version`, plan/candidate/profile IDs, timeline revision/hash, evidence refs, confidence, semantic/audio anchors, output `start_ms/end_ms`, source/asset references and fallback reason. Semantic anchors use native unit IDs plus offset; final times are derived after chosen spans and cleanup. If an anchor is removed, drop the optional event or flag a required anchor for review; never shift it blindly to the next sentence.

| Plan | Minimum event fields | Existing adapter |
|---|---|---|
| **MotionPlan** | event ID, approved motion type, target track/component, semantic/audio anchor and offset, normalized transform/keyframes, duration/easing, purpose and constraints | Camera trajectories/beat punches; existing caption ASS entrance/emphasis capabilities; unsupported object motion is recorded/held |
| **BrollPlan** | event ID, declared asset ID/hash/ref, kind/origin/provenance/usage rights, asset in/out, semantic relation/purpose, placement, transition in/out, priority | Existing local asset manifests and `build_layout_plan`; licensed/local assets only; no new retrieval pipeline |
| **LayoutPlan** | complete non-overlapping interval partition, primary/secondary IDs, normalized rectangles, layout ID, transition, caption-safe regions and manual constraints | Current executable `layout_plan`; `DynamicLayoutPlan` stays its compatibility projection |

One planner coordinates the plans so split layout, B-roll and camera do not independently override one another. Use current layout IDs and caption component capabilities as the initial allowlist. Keep current cadence/occupancy defaults when evidence is thin; do not adopt one reference's timings as universal constants. Required proofs cannot be replaced by unrelated stock visuals. Missing optional assets revert to speaker; missing required proof goes to review. Disable optional motion that conflicts with caption legibility, faces, protected reactions or explicit crop/frame choices.

### Canonical timing and composition

Evidence uses native source/final times and declares its time domain. Normalize new executable plans to half-open output milliseconds; retain source milliseconds in EditTimeline and explicit conversion for existing seconds-based helpers. Captions, audio, semantic anchors, camera and B-roll must use the **same** retained-span remap. Preserve legacy camera pixel-coordinate adapters; do not rewrite them to normalized geometry during this migration.

**EditTimeline remains canonical** for selected source spans, speech order, executed removals/joins, caption/audio tracks, config snapshot and approved presentation. **CompositionGraph is a deterministic derived projection** of that same revision for visual layers, layout rectangles, B-roll and approved motion references. No independent editable duplicate of timing. Future edits write canonical state and regenerate the graph; graph duration/media/track targets must agree with the timeline. Phase 2 only projects video/text/image or local video layers, normalized transforms, z-order and supported motion metadata. Keep FFmpeg consuming the existing timeline/layout adapter until graph consumption has parity. Unsupported graph nodes cause a recorded optional fallback or a required-effect hold, never silent arbitrary code generation.

## 7. EditingProfile: editorial policy, not a visual template

Proposed versioned contract: profile ID/version/family, evidence/eligible-reference refs and coverage, ten policies below, priorities/constraints, allowed components/assets, capability fallbacks and resolved override provenance. Resolve **explicit user choices → selected profile → existing compatible defaults**; safety and factual integrity apply throughout. Snapshot the resolved policy with GenerationConfig and the plan. A Clip Style/template remains a presentation option underneath the profile. `ideogen-default` GenerationConfig profile ID is not proof that this ten-policy object exists.

| Policy | Decisions |
|---|---|
| Story | Story type, completeness/proof requirements, exclusions |
| Hook | Allowed source openings, question/claim context, opening visual policy |
| Compression | Protected dependencies, removal eligibility, permitted variant aggressiveness |
| Pacing | Semantic rhythm, pause treatment, cut burden and cadence ranges |
| Caption | Grouping, emphasis, typography, position, entrance/exit and legibility |
| Motion | Meaningful triggers, cadence/intensity, allowed primitives and face/crop constraints |
| B-roll | Semantic purposes, relevance/source rules, occupancy/cadence and proof protection |
| Layout | Speaker/split/full insert preferences, transitions and safe regions |
| Audio/SFX | Natural joins, speech priority, music/SFX/ducking intent and supported fallback |
| Headline | Grounded source basis, wording/length, persistence/placement and manual authority |

Example families are hypotheses to validate, not profiles to implement in this task:

| Family | Editorial center | Motion/B-roll/layout tendency |
|---|---|---|
| IDEOGEN | Direct supported claim, sufficient context, intact payoff | Restrained semantic emphasis; evidence-matched split/full inserts |
| SaaS Founder | Problem → concrete product/result → proof | UI/screenshot/product demonstration on claims; readable metrics |
| Podcast Punch | Question/stance → tension → complete answer/reaction | Speaker/reaction visibility; restrained punches; contextual cutaways |
| Educational | Concept → mechanism → example → takeaway | Demonstration/diagram as proof; explanation-paced layout changes |
| Tech Review | Evaluation criterion → shown evidence → qualified verdict | Product footage/comparisons aligned with feature and limitation claims |

Do not hardcode five family implementations in Phase 1. Start with one resolved IDEOGEN policy backed by existing defaults; add families when approved examples justify distinct behavior.

## 8. Existing-system disposition

KEEP = retain as owner; EXTEND = narrow additive behavior; MERGE = converge decision ownership while retaining current compatibility; DEPRECATE LATER = retire only after caller/artifact parity; DO NOT TOUCH = infrastructure/data outside this migration. These are future dispositions, not edits performed here.

| Component | Disposition / engine | Evidence path(s) | Concrete action / boundary |
|---|---|---|---|
| Video Intelligence | KEEP / Reverse + Learn surface | `video_intelligence/`, `backend/video_intelligence_api.py`, `app/src/components/VideoIntelligence*.tsx` | Reuse Library/Analyze/Shorts/Review/Compare/Learning; no new Reverse product shell |
| Legacy Analyzer UI | DEPRECATE LATER / compatibility | `Analyzer.tsx`, `video_intelligence/legacy.py`, retirement API | Normal navigation already retired; later delete residual UI only after redirects/callers are checked |
| Analyzer backend + Video DNA | KEEP / shared evidence | `backend/analyzer_views.py`, `analysis_runs.py`, `video_dna.py` | Preserve duration-independent snapshots and latest-attempt/latest-usable semantics |
| Dataset UI remnants | DEPRECATE LATER / compatibility | `DatasetExplorer.tsx`, `components/dataset/`, retirement ledger | Do not rebuild it; current VI projections own normal access |
| Dataset Factory | EXTEND / Knowledge + Learn | `dataset_factory/contracts.py`, `registry.py`, `importers.py`, `reference_profiles.py` | Sidecar DNA/trust/profile metadata, eligible retrieval, richer cadence; keep v1 records/readers |
| Reverse Edit | EXTEND / Reverse | `reverse_edit/__init__.py`, `short_only.py`, `aggregation.py`, `human_review.py` | Eight-family DNA projections; explicit final-only/pair capabilities |
| Gap validation | KEEP / Reverse | `reverse_edit/gap_validation.py`, `dataset_factory/importers.py` | Only matching verified gaps can teach removals; hypotheses remain separate |
| Audio/transcript/visual alignment | KEEP / Reverse | `reverse_edit/alignment.py`, `transcript_alignment.py`, `visual_alignment.py`, `vocals.py` | No replacement aligner/model; dense/global search later |
| Source analysis | EXTEND / evidence | `source_analysis/{stage,story,visual,editing,captions}.py` | Reuse observed story/audio/visual/caption events; motion/B-roll metadata with honest coverage |
| Cheap clipping evidence/cache | KEEP / Create | `clipping_evidence.py`, `cached_source.py` | Maintain first-output path; no forced deep-analysis rerun |
| Candidate recall/ranking | EXTEND / Create | `candidates/selection.py`, `stage.py`, `scoring/stage.py` | Immutable story handoff; selection does not decide compressed retained spans |
| Clip-plan construction + retention | MERGE / Create ownership | `candidates/clip_plan.py`, `retention_edit_production.py`, `retention_semantic_decision.py` | Move editorial compression/variant authority downstream incrementally; retain legacy artifacts/fallbacks |
| Retention Planner package | EXTEND / Create | `retention_planner/orchestrator.py`, `contracts.py`, `input_adapter.py` | Already partly production reused; extend existing production orchestration |
| Experimental sidecar / Gold wrappers | DO NOT TOUCH / evaluation | `retention_planner/sidecar.py`, `render_sidecar.py`, `gold/retention_planner_v1/` | Preserve source-only evaluation and held-out fixtures; no production routing through wrappers |
| Context Minimality + continuity/opening/causal guards | KEEP / Create | `retention_planner/context_minimality_v1.py`, `*_guard_v1.py`, opening/causal/safety modules | Protect required context and uncertainty; no broad optional-context removal |
| Variant Decision Planner | EXTEND / Critic | `retention_planner/variant_decision_planner_v1.py` | Consistent Safe/Tight/Aggressive comparisons with winner/hold reasons |
| Safe Edit / micro cleanup | KEEP / Create | `safe_edit_execution.py`, `micro_speech_cleanup.py`, production safety stage | Word alignment, duration contract, post-cleanup revalidation and fallback remain mandatory |
| Legacy compression stages | DEPRECATE LATER / compatibility | `semantic_compression_stage.py`, `safe_edit_execution_stage.py` | Normal pipeline uses retention replacements; shared helpers/old checkpoints still needed |
| EditTimeline + remap | EXTEND / canonical Create state | `edit_timeline.py`, `edits/timeline.py` | Add versioned plan refs; keep config snapshot and source/output time semantics |
| CompositionGraph planning | EXTEND / derived composition | `docs/ideogen_architecture_freeze_v1.md` | No runtime today; minimal current-capability projection in Phase 2 |
| Caption system | KEEP / Create + Reverse | `captions/ass.py`, `styles.py`, `source_analysis/captions.py`, `captionPreview.ts` | Reuse grouping/placement/animation; map supported motion to existing capability |
| DynamicLayoutPlan | EXTEND / Create | `clipping_styles.py`, `layout_placement.py`, `layout_placements_v1.json` | One executable layout owner; retain compatibility projection and manual choices |
| B-roll | EXTEND / all engines | `clipping_styles.py`, `clipping_fast.py`, `render/renderer.py` | Structured semantic purpose/cadence over existing declared local assets |
| Camera / motion | EXTEND / all engines | `camera/`, `clipping_styles.py:cached_camera`, caption ASS | Supported MotionPlan adapter; conservative sparse-evidence geometry |
| Creative style/template policy | EXTEND / Create | `creative_variants.py`, `clip_styles.py`, `creative_templates.py`, `generation_config.py` | EditingProfile above these; preserve IDs/manual overrides; no gallery rebuild |
| Audio intelligence | KEEP / evidence + Create | `events/intelligence.py`, `events/stage.py`, `music/brief.py`, renderer | Reuse curves/events/joins; detected music/SFX are not an implemented production mixing policy |
| Creator catalog | KEEP / reference context | `creator_sources.py`, `video_intelligence/creators.py`, Discover | Reuse creator/style attribution; popularity is not edit approval |
| Review | EXTEND / Learn | `video_intelligence/review.py`, Dataset label writer, VI Review UI | Separate latest quality approval, alignment verification and policy-target eligibility |
| Compare | KEEP / Learn | `video_intelligence/compare.py`, VI Compare UI, Dataset preferences | Preserve same-source/story compatibility and reason/history semantics |
| Professional-reference workflow | EXTEND / Reverse + Knowledge | `dataset_factory/reference_intake.py`, `batches.py`, `video_intelligence/reference_shorts.py` | Pair intake reuse; optional final-only attachment; provenance + verification overlays |
| Renderer / editor rerender | KEEP / Render | `render/{stage,renderer}.py`, `edits/render_clip.py` | Apply supported plans to both generated and edited clip paths; FFmpeg stays current |
| Identity / jobs / storage / backup | DO NOT TOUCH / shared | source identity/index, job queue, object store, backup, source archive/removal | No source merges, data rewrites, queue replacement or infrastructure migration |

Paths without a prefix are under `pipeline/ideogen_pipeline/`, except named UI files under `app/src/`. Phase task scopes below identify the limited future callers/tests. No exports or runtime config change is required to publish this plan.

## 9. Fast migration roadmap

Estimates assume one engineer using existing cached artifacts and focused fixtures. They cover narrow increments, not a complete professional reverse-engineering system. If data/verification is missing, ship conservative capability/abstention behavior inside the estimate and keep uncertain examples excluded.

### Phase 1 — 1–2 days

**P1.1 — Reference DNA v1 + eligibility overlay (3–4h).** Extend reference projections over cached Video DNA/Reverse/Dataset artifacts; record eight families with explicit unknowns, professional provenance and span-scoped verification. Keep latest approval independent from tier. Start with existing references, no media rerun. Likely files: `dataset_factory/reference_profiles.py`, proposed `dataset_factory/reference_dna.py` contract/projector, and `test_retention_edit_production_v1.py` / `test_video_intelligence_reference_shorts_v1.py` (at most five).

- Acceptance: final-only output has no source operations; approved generated output is not Tier A; generic aligned mapping cannot qualify; verified Tier A exposes only supported spans/gaps; old records remain readable and unchanged.
- Verification: focused synthetic/cache-only tests for final-only, partial, known-generation, verified pair, revocation and missing artifacts; before/after fixture hashes.
- Dependencies: none. If no existing verified professional pair qualifies, retrieval returns no professional edit hints; no shortcut promotion.

**P1.2 — Relevant professional-edit retrieval (2–3h).** Replace first-three guidance with filtered, deterministic relevance ranking over existing registry data. Record IDs/scores/reasons and review/verification versions. Likely files: `reference_profiles.py`, `retention_edit_production.py`, existing reference/retention test file.

- Acceptance: top-k excludes unapproved/held-out/nonprofessional semantic examples; B/C contribute presentation only; profile/review changes invalidate cache; empty retrieval works.
- Verification: deterministic ordering, stale approval, same-source evaluation exclusion and no-copy speech/timestamp fixtures.
- Dependencies: P1.1.

**P1.3 — Separate selection from edit construction (3–4h).** Narrow ranking batch to selected story envelopes/rationales and supported headline basis; move compression authority to current Retention Edit Planner. Preserve valid deterministic fallback portfolios, IDs, dynamic count, duration/quality/dedupe/diversity behavior and old checkpoint reading. Likely files: `candidates/clip_plan.py`, `candidates/stage.py`, `retention_semantic_decision.py`, `test_clip_plan_v2.py`, `test_production_clipping_fix_v1.py`.

- Acceptance: ranking emits no compressed variant; downstream construction edits only selected stories; provider failure preserves valid outputs; one semantic call per selected story, zero per variant.
- Verification: mocked call counts and 0/1/many portfolio fixtures, old/new handoff compatibility, duration/context and no-fabrication checks.
- Dependencies: P1.1; P1.2 guidance can be attached after this boundary works.

**P1.4 — Editor Brain v2 variants + Critic v1 (4–5h).** Produce deduplicated Safe/Tight/Aggressive plans from one semantic record; extend current Variant Decision Planner's hard gates/dominance to a final consistent set. Keep final micro-cleanup/safety after the winner. Likely files: `retention_edit_production.py`, `retention_planner/variant_decision_planner_v1.py`, two existing retention/planner test files, `selection_trace.py`.

- Acceptance: unsafe/uncertain variants held; no shortest-duration objective; winner/reason/fallback saved; cleanup cannot break required context or count; failed baseline remains review-only.
- Verification: cached Anton/Boxer/Lacy source-only comparisons plus synthetic question/antecedent/payoff/tie/provider-failure fixtures; no Gold/manual leakage or rendering during this planning task.
- Dependencies: P1.3 and P1.2. Phase gate: complete focused checks on the existing production stage path and show readable before/after **plans**. Do not require a new UI or renderer to land this phase.

Highest immediate quality effect: coherent opening/context/compression plus choosing the best supported edit. Motion/B-roll metadata is admitted in P1.1, but detector quality and composition breadth cannot displace these tasks.

### Phase 2 — 2–4 days

**P2.1 — Motion/B-roll/Attention DNA and conditional cadence (0.5–1 day).** Enrich cached observations and existing approved examples with the event fields above, speech/audio offsets, coverage and creator/style/story-type distributions. Files: `reverse_edit/short_only.py`, `aggregation.py`, `dataset_factory/reference_dna.py`, relevant Reverse/Dataset tests (≤5). Accept unknown trajectories/origins, keep sparse observations honest; verify final-only/pair fixtures and simultaneous-event grouping. Depends on P1.1.

**P2.2 — Structured plans integrated into existing layout/camera (1–1.5 days).** Use one resolved IDEOGEN policy and semantic anchors to output MotionPlan/BrollPlan/LayoutPlan; adapt supported camera/caption motion and local B-roll to `clipping_styles.py`. Files: proposed `presentation_plans.py` contract/planner, `clipping_styles.py`, `generation_config.py`, `test_dynamic_layout_mvp_v1.py`, `test_creative_variants_v1.py` (≤5). Accept asset-off/missing/provenance failure fallbacks, manual crop/frame precedence, required demonstration protection and post-cleanup remapping. Verify caption safety, insert timing and no increase in model calls. Depends on P1.4 and P2.1.

**P2.3 — Minimal CompositionGraph projection and caller parity (0.5–1 day).** Resolve supported plans into canonical EditTimeline plus derived graph refs, integrating the normal render and manual-rerender entry points. Files: `edit_timeline.py`, proposed `composition_graph.py` projector, `render/stage.py`, `edits/render_clip.py`, timeline/adapter test file (≤5). Accept same source spans/duration/track targets across documents and unchanged legacy timelines. Verify structured fixture round-trip, source-gap remapping and unsupported-feature abstention. Depends on P2.2. Keep current FFmpeg interface; no new renderer.

**P2.4 — Quality checkpoint + learning record (0.5 day).** Use current QA and Review/Compare to record selected plan, realized presentation, corrections/preferences and evidence limitations. Files: Dataset importer, learning projection, focused Dataset/learning tests (≤4). Accept plan/hash/profile/retrieval linkage and no automatic approval/retraining. Verify schema/read compatibility; future implementation validation may render a small authorized cached comparison set and audition joins, but no media is rendered in this task. Depends on P2.3.

Phase gate: supported motion/B-roll improves relevant reviewed clips without changing factual speech, output counts or manual settings; missing assets produce explicit conservative fallback. Report paired review outcomes and latency, not a fabricated retention uplift. If the gate fails, retain Phase 1 and disable optional presentation integration.

### Phase 3 — later

Expand professional-reference coverage and manually verified alignments; prototype dense/local motion and B-roll observation only where coverage limits matter. Evaluate small rankers once preference labels support source/creator-held-out evaluation. Prototype HyperFrames and Remotion on the same frozen graph fixture after an existing-renderer limitation is demonstrated; preserve the earlier preference for HyperFrames as first prototype, with no final engine decision. OTIO interchange, rich graphics/Lottie, additional profile families, spoken MOVE execution and fine-tuning follow measured need. No six-month rewrite or mandatory infrastructure foundation.

## 10. Research backlog and decision gates

Primary sources checked on 2026-10-13. The dispositions are IDEOGEN planning judgments, not evidence that these tools have been integrated or benchmarked here.

| Bucket | Candidate | Practical decision and promotion gate |
|---|---|---|
| IMPLEMENT NOW | Professional edit reverse engineering | Extend current Reverse/verification/DNA projections; no new aligner. Use verified decisions, not inferred source cuts. |
| IMPLEMENT NOW | Retrieval from approved edits | Deterministic local retrieval with latest approval and tier/professional/split filtering. Add richer retrieval only after relevance errors are measured. |
| IMPLEMENT NOW | Reference DNA / Editor Brain / variants / Critic | P1 tasks; highest near-term quality effect from current code. |
| IMPLEMENT NOW | Motion/B-roll plan integration | P2 existing-capability integration, with no detector/model installation. |
| PROTOTYPE | Lighthouse / Moment-DETR family | Query-conditioned moment retrieval/highlight saliency could add **recall** candidates. Benchmark missed story recall, context completeness and cost on local held-out examples before adoption; it is not edit construction. [Lighthouse](https://github.com/line/lighthouse), [Moment-DETR](https://github.com/jayleicn/moment_detr). |
| PROTOTYPE | Multimodal highlight detection | Isolated candidate-evidence experiment using cached visual/audio features first. Promote only if recall improves without a worse first-output path; do not replace semantic guards. |
| PROTOTYPE | HyperFrames | HTML/CSS/media rendering candidate; first renderer prototype only after graph fixture and current FFmpeg gap. Test supported timing/fidelity/determinism/resource use in an isolated worker. [Official project](https://github.com/heygen-com/hyperframes). |
| PROTOTYPE | Remotion | React video composition; matched benchmark on the same fixture, not immediate replacement. Check actual license terms before adoption. [Docs](https://www.remotion.dev/docs/), [license](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md). |
| PROTOTYPE | OTIO | Editorial interchange with external media refs, not a renderer or complete graphics model. Verify cuts/timing round-trip; unsupported captions/motion need sidecars or explicit loss reporting. [Official docs](https://opentimelineio.readthedocs.io/en/latest/). |
| RESEARCH LATER | VEU-Bench | Editing recognition/reasoning/judging taxonomy useful for Reverse/Critic evaluation, not a production KEEP/REMOVE/MOVE teacher. Turn selected tasks into internal evaluation questions before any expert-model training. [Paper](https://arxiv.org/abs/2504.17828). |
| RESEARCH LATER | HIVE | Here HIVE means the multimodal narrative **video editing** framework with highlight/opening-ending/pruning decomposition and DramaAD; study its decomposition/domain-transfer limits. It is not the unrelated instructional image-editing HIVE. No reproduction/training now. [Author paper](https://aclanthology.org/2025.emnlp-industry.185/). |
| RESEARCH LATER | Motion Canvas | Generator-driven vector animation/voice-over authoring reference. Consider only when approved component authoring needs exceed current primitives; no third runtime engine now. [Official docs](https://motioncanvas.io/docs/). |
| RESEARCH LATER | Lottie | Animated-vector asset format/component inside CompositionGraph, not editorial intelligence. Validate a licensed asset and renderer support before choosing a player. [Format documentation](https://lottie.github.io/). |
| RESEARCH LATER | Small learned rankers | Preference-based story ranker or same-story variant Critic must be distinct models/targets. Start with simple interpretable features after enough labels; beat deterministic baselines on source/creator-held-out data and report uncertainty. |
| RESEARCH LATER | Eventual fine-tuning | Only after stable contracts, verified operation labels, rights, split hygiene and retrieval/ranker baselines. Require reproducible held-out gain and cost justification. No training-size claim without coverage data. |
| AVOID NOW | Three expensive LLM calls per candidate/variant | One selected-story semantic analysis; deterministic alternatives and Critic. |
| AVOID NOW | Wholesale renderer rewrite / broad CompositionGraph runtime | FFmpeg covers current layouts/B-roll; a minimal graph projection is sufficient. |
| AVOID NOW | Arbitrary per-short React/HTML/renderer code | Structured plans and approved capability IDs only. |
| AVOID NOW | New models, vector database, auto web B-roll, synthetic media, RL or automatic fine-tuning | No demonstrated immediate need; first measure retrieval/coverage failures. |
| AVOID NOW | Global source alignment rewrite, unattended spoken MOVE, destructive legacy/data cleanup | Verification, source-order execution and compatibility gates remain unresolved. |

## 11. LEARN, validation and rollout limits

Reuse existing TrainingExample, HumanLabelRecord, Preference, HumanEditLog and PerformanceRecord. Link source/final IDs and ArtifactRefs, AI plan and variant set, Critic choice, profile/retrieval snapshot, actual output, human operation delta and accepted final plan. Preserve successive reviews and corrections; the latest explicit verdict controls positive eligibility. Approval of an entire short is not verification of every alignment or a separate selection/edit verdict.

Learn cadence distributions for B-roll insert intervals/occupancy/duration/purpose; motion type/intensity/intervals; layout transition preferences; and offsets to semantic units, caption emphasis and audio beats. Condition by creator, profile/style, story type and media format only when coverage supports it; otherwise inherit broad conservative defaults. Count unique references/sources and verified observed duration, not just raw event rows. Treat missing events as unknown when sampling could miss them. Start with transparent summaries and versioned policy guidance; an automatic trained policy is not currently present in VI Learning.

Keep candidate-selection feedback (“wrong story”) separate from edit-construction feedback (“right story, too much setup”) and presentation feedback (“obscured captions/unrelated B-roll”). Preferences compare compatible source/story edits; performance retains platform/date/audience/distribution context. Observed views or retention correlate with many variables and do not prove that a zoom or cut caused the outcome. Do not train source-operation semantics from B/C or approved synthetic/generated decisions.

Roll out additively through the existing config/checkpoint/version mechanism. Missing new sidecars use current defaults. Preserve raw candidates, original artifacts, v1 registry records, source identity, approved generated mappings and old timeline replay. Cache keys include all policy/evidence/retrieval versions; regenerate downstream plans for changed spans, not source evidence. Revert by disabling the new policy/plan integration for new runs and continuing to read old artifacts; never overwrite accepted outputs. Deprecation follows verified backend/CLI/editor/fixture parity, not naming cleanup.

Future implementation acceptance must cover source facts/dependencies, no fabricated coordinates, dynamic output counts, ASR boundary uncertainty, final-only trust, approval revocation, missing assets, explicit B-roll Off, caption readability, crop constraints, source-gap remap, same-revision graph/timeline timing and provider/renderer fallback. Use current focused tests; for this planning-only task, validation is document/JSON consistency, local evidence links and unchanged Git index/production diff. No test/build/model/media execution was needed to audit the contracts.

Material limits: sparse visual/OCR observations cannot reconstruct precise professional motion; current source alignment is partial on examples; exact editor motives are often unknowable; acoustic joins need audition; cold per-story semantic calls add latency; profile family policies and quality gains remain unvalidated. Resolve these with focused evidence/review, not new infrastructure.
