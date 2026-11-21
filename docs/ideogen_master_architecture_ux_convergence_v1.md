# IDEOGEN — Master Architecture + Product UX Convergence v1

**As of 2026-10-10 · Architecture/product/UX/migration plan only.** [Machine-readable master](ideogen_master_architecture_ux_convergence_v1.json).

This is the canonical product convergence plan over Architecture Freeze v1 and current contracts. Current code establishes implemented behavior; product-owner requirements establish target intent. This master supersedes conflicting navigation proposals in earlier audits without superseding their schemas or changing their records. FROZEN identifies a boundary/requirement; WORKING HYPOTHESIS identifies a proposed UX choice; OPEN means unresolved; DEFERRED means intentionally delayed. Legacy Analyzer and Dataset are still present and not ready for removal.

Evidence basis: listed architecture/audit documents, targeted source reads and three bounded Graphify queries for identity/registry, creator/queue/run and project/EditTimeline relationships. Graph matches were navigation hints; actual contracts/routes were inspected because neighboring results can be irrelevant. No graph regeneration, media/model work, application/data changes or implementation occurred.

## A. Executive product model

IDEOGEN is an AI Video Intelligence & Creation platform with shared source/media identity and two primary work modes: understanding sources/references, and producing outputs. Discovery, durable learning, publication and measurement complete the loop.

```mermaid
flowchart LR
  D[Discover: catalogs + acquire] --> I[Intelligence: source + reference evidence]
  I --> L[Learn: labels + preferences + corrections]
  I --> C[Create: projects + editor]
  L -. future policy .-> C
  C --> P[Publish: accounts + post linkage]
  P --> M[Measure: raw outcomes + context]
  M --> L
  C --> L
```

Discover owns public creator/video metadata and explicit selection/acquisition. Intelligence owns source-aware inspection. Learning owns durable evidence and target eligibility, not automatic retraining. Create owns candidate/edit decisions, projects, editor and renders. Publish owns platform/account/post linkage and distribution. Measure owns timestamped raw outcomes/context. Publication and unified performance import are partial capabilities; the diagram expresses ownership, not an already working end-to-end loop.

Selection Policy asks which story/moment/hook/payoff deserves a short. Editing/Presentation Policy asks how cuts, compression, framing, captions, layout, graphics and audio work. Future Style/Format Policy chooses suitable families. Current scoring and experimental Retention Planner remain existing decision systems, not already trained replacements. Story/clip/variant/style counts stay dynamic, governed by quality/diversity/deduplication/confidence; no fixed portfolio or weak padding.

The technical North Star preserves separate perception, editorial intent and composition contracts:

```mermaid
flowchart LR
  M[MediaAsset: identity and references] --> E[EvidenceTimeline: perception]
  E --> P[Editing policy plus user intent]
  P --> EP[EditPlan: reviewable intent]
  EP --> ET[EditTimeline: executable intent]
  EP --> CG[CompositionGraph: structured components]
  ET --> X[Execution adapters]
  CG --> X
  X --> O[Output MediaAsset]
```

EditTimeline, current policy/stages and FFmpeg already exist. Unified MediaAsset/EvidenceTimeline and CompositionGraph remain extension contracts; this diagram neither replaces existing artifacts nor claims future adapters are implemented. Dataset Factory retains evidence, judgments, plan references and corrections across this flow.

## B. User-facing information architecture

**Current:** Studio exposes Home, Analytics, API & Integrations, Calendar, Clips, Campaigns, Analyzer, Dataset and Video Intelligence, plus Instagram loop/Download Queue/Transcribe Queue. Projects have lifecycle/clips/detail/editor surfaces. Many legacy screens use App/component state, not reloadable URLs. Integration-card copy does not establish execution support.

**Proposed working shell:** Video Intelligence; Create/Projects; publishing context; analytics context; Settings as utility. Publish/Measure here are ownership names, not frozen sidebar labels. Exact Home/Create/Projects/Clips relationship and Calendar/Campaigns/Analytics grouping remain OPEN. A lightweight Home/Create entry may simplify goal selection without another AI-product taxonomy.

**Eventual:** Analyzer and Dataset leave the sidebar only after their parity gates pass. Analyzer discovery becomes Discover, sources become Library, results become source Analyze/run history. Dataset sources/references/review/compare/learning become Video Intelligence; backups become Settings/Data & Storage. Jobs, catalogs, queues, Dataset Factory and backups retain their infrastructure boundaries. Current entries remain until replacement access and rollback are verified.

Global shell expresses location; a source receives contextual tabs and a breadcrumb/back path, not another application sidebar. Home's Generate Captions / AI Auto Edits / Magic Clips may become Create/New Video goals later. Exact naming/route placement is OPEN.

## C. Video Intelligence information architecture

```text
Video Intelligence
  Library    known sources; URL-first Add source; active/archived/all; Select
  Discover   creator/channel lookup/catalog; explicit acquisition and selection
  Review     cross-source attention queue → source/short detail
  Learning   cross-source records/history/coverage/readiness index

Source Workspace
  Overview   compact source/media/context/evidence/run summary
  Analyze    source viewer → common source timeline → one inspector
  Shorts     reference-use shorts and linked generated outputs, role labeled
  Compare    same-source pair with shared source context
  Learning   same learning projection filtered to this source
```

WORKING HYPOTHESIS: Analyze needs a source; mapped comparison needs a source/pair. Duplicate global Analyze/Compare adds another empty context choice. Global Review is useful because attention spans sources. Global Learning indexes the same records as source Learning, without copying storage. Global Compare remains OPEN; an optional launcher can select source/pair then hand off, without another comparison workspace.

Discover is the working label beside Library. Known-video URL uses Add source; creator/channel URL uses Discover, not the individual downloader. Existing YouTube catalog support is reusable; individual TikTok/Instagram URL acquisition does not imply catalog support. Source-scoped review belongs in Short Detail's Review inspector, entered from queue/Shorts, rather than another source-level tab. Proposed navigation supersedes older global Analyze/Compare audit sketches.

## D. Source Workspace contract

A Source is a projection of SourceIdentity plus legitimately linked subsystem state, not another source database. Native source_id/job_id/creator_video_id/short_id remain canonical in their owners. Full equal SHA and explicit trusted references may verify relationships; exact platform ID/URL can remain probable. No title-only membership or borrowing across probable counterparts.

Direct UI children are Overview/Analyze/Shorts/Compare/Learning. Media refs, metadata, creator refs, jobs/runs, evidence, reference shorts, generated outputs, labels/preferences/examples/corrections, performance and real project/EditTimeline refs are relationships. They are not migrated into a Source table. Opening a relationship creates no training record. Add/Analyze creates no clipping project/output.

Independent state axes: identity confidence; local/durable/metadata-only media; evidence availability; job/run progress; review verdict; learning coverage; active/archived visibility. Archive hides default discovery and preserves all dependencies/direct access. Destructive removal remains restricted by existing eligibility; the 49:39 learning/reference source stays protected.

Bridge IDs are computed from grouped subsystem refs and may change when new verified links group records. Preserve native refs; bookmark alias/rekey policy is OPEN. Never invent a redirect to the probable counterpart to make an old URL appear resolved.

Current naming matters: SourceIdentity.source_id identifies the bridge group; LibraryItem.identity_id exposes that same bridge identity. Dataset SourceRecord.source_id is a separate native identifier linked through dataset_source_ids. Future adapters must preserve this distinction rather than equating identically named fields.

## E. Data / object model map

| Entity | Current implementation / state | Owner | Canonical projection |
| --- | --- | --- | --- |
| MediaAsset | ArtifactRef/SourceRecord/ShortRecord are foundations; unified MediaAsset not implemented; extension | Media identity/storage | Media identity, cache/durable availability |
| SourceIdentity | Conservative bridge links with native subsystem IDs preserved; implemented | Source Identity Bridge | Library membership, match warnings |
| Source | LibraryItem/source workspace projection, not a new canonical store; projection | Video Intelligence | One source context over relationships |
| AnalysisRun | analysis_runs SQL + immutable DNA snapshots; VI run capture incomplete; partial | Jobs/provenance | Latest attempt, last usable evidence, actual version/history |
| EvidenceTimeline | Perception extension over cached artifacts; source UI tracks exist; contract_planned_ui_exists | Analysis producers | Source timeline, factual inspectors |
| StoryEvidence | Cached story_semantics/roles/units/relationships; implemented | Source analysis | Story inspector and supported pattern summary |
| VisualEvidence | Cached scene/layout/OCR/motion/person observations; implemented | Source analysis | Visual inspector with class/method/uncertainty |
| AudioEvidence | Cached PANNs/events/intelligence and measured signals; implemented | Audio/source analysis | Separate measured/detector/interpreted observations |
| Transcript | Cached ASR/diarized wording/time/speakers; implemented | ASR/diarization | Searchable source transcript and seek |
| ReferenceShort | ShortRecord + source mapping/examples; reference is a usage role; implemented_projection | Dataset Factory / VI projection | Reference cards, overlay, detail |
| GeneratedClip | Job/candidate/clip index/render/EditTimeline; implemented | Create/jobs | Project candidate output and editor |
| PublishedClip | Existing campaign/Instagram post link; unified publication projection missing; partial | Publishing/integrations | Actual post/account/time + output performance |
| HumanReview | HumanLabelRecord.label_id + verdict/reasons/issues/note; storage_exists_vi_read_only | Dataset Factory | Current verdict and immutable history |
| Preference | Preference outcomes; same-source/story API guard; storage_exists_vi_write_ui_missing | Dataset Factory | Source-aware pair judgment/history |
| CorrectionRepair | HumanEditLog/HumanOperation; lineage/request/editor capture missing; contracts_exist_capture_missing | Create capture / Dataset learning | AI predecessor, human operations, reviewed successor |
| PerformanceRecord | Raw metrics/context; catalog/Instagram metrics are separate stores; contract_exists_integration_partial | Dataset Factory explicit imports | Collapsed performance context |
| EditPlan | AI/retention/repair plans; no replacement universal executable schema; experimental | Editing policy/Create | Reviewable decisions and gates |
| EditTimeline | Executable v1 intent, tracks and source/output ranges; implemented | Create | Editor/export/exact generation mapping |
| CompositionGraph | Renderer-neutral layered composition, no runtime adapter yet; planned | Composition/Create | Approved components/assets/parameters |
| Project | Job-backed project lifecycle and clips; implemented | Create/jobs | Lifecycle/generated outputs/editor |
| Campaign | Campaign store and output/research relationships; implemented_placement_open | Campaign/publishing | Organization/analytics context; placement open |

JSON entity_roles records each existing implementation path. MediaAsset/EvidenceTimeline/CompositionGraph are extension contracts over existing records/readers, not a replacement monolith. Heavy media/transcripts remain ArtifactRefs; creator identity is linked metadata, not a video hash.

ReferenceShort is an evidence/benchmark usage role; GeneratedClip is a candidate output; PublishedClip has an actual post/performance relation. They may share media identity without becoming semantically interchangeable. A generated output can become learning/reference evidence through explicit registration. Origin human/Opus/Vizard/Submagic/IDEOGEN/unknown is provenance, not a quality verdict.

## F. Analyzer convergence

| Capability | Current | Target / disposition | Dependencies and retirement parity |
| --- | --- | --- | --- |
| landing | AnalyzerVideos / GET /api/analyzer/videos | Library; REPLACE | Library projection; every source remains accessible |
| creator_discovery | CreatorSources / creator_sources.py | Discover > Creators; MIGRATE | YouTube lookup/refresh/errors; unsupported catalogs explicit |
| creator_catalog | CreatorSourceDetail / creator store | Discover catalog; KEEP_BACKEND_MIGRATE_UI | Videos/Shorts, metrics, flags, selection and native IDs |
| ranked_videos | Catalog views/recency and creator-relative classification | Discover controls; MIGRATE | Preserve metric/date/method; no quality inference |
| acquisition | research queue/yt-dlp and VI intake | Library Add source / Add selected; MERGE | Supported workers/direct paths; explicit download, no clips |
| research_queue | ResearchQueue / research_queue.py | Discover activity and source status; KEEP_INFRA | Claims/leases/background recovery stay internal; progress/retry reachable |
| retry | Failed research retry and owned VI resume | Source attempt / catalog activity; MERGE | Same job/checkpoints; foreign incomplete jobs remain guarded |
| run_history | analysis_runs and Analyzer detail | Source Analysis history; MIGRATE | Latest attempt distinct from usable evidence; synthesized descriptors labeled |
| provenance | Video DNA/checkpoints/component metadata | Source technical disclosure; MERGE | Persisted versus derived-on-read provenance explicit |
| video_dna | video_dna.py schema v2 | Compact source summary + existing inspectors; REPLACE_PRESENTATION | Preserve supported field coverage/limitations; no mega-panel |
| long_form | analyzer_summary/detail → _run_job persistence | Duration-independent DNA normalizer; FIX_IN_FUTURE | 49:39 run persistence; old compatibility explicitly preserved/tested |
| evidence | Legacy speech/story/visual/audio stacks | Existing Analyze; MERGE_RETIRE_DUPLICATE_UI | Missing relationships/coverage tracked; no detectors repeated |
| diagnostics | Candidate/score/camera/render and pilot QA | Create/Project or operator tools; explicit Learning imports; INTERNAL_ONLY_OR_HANDOFF | No editorial outputs promoted into source perception; no silent data loss |

Useful creator flow: handle/channel → metadata/catalog → views/recency and stored flags/classifications → selection → durable research queue → source analysis. Lookup does not download an entire channel. Preserve selections/reference flags/manual performance labels, freshness and worker/retry provenance.

Current creator code is YouTube-specific, loads Videos/Shorts and deduplicates platform IDs. Optional auto-selection targets 5 strong/3 average/3 weak research samples, not generated-short counts. Keep it optional/advanced; never transfer those quotas to portfolios. Creator-relative performance classification is discovery context, not HumanLabel review.

**Long-form defect:** backend/analyzer_views.py defines SHORT_FORM_MAX_SECONDS=180.0. analyzer_summary rejects >180 seconds and analyzer_detail starts from that summary. backend/server.py:_run_job calls analyzer_detail after execution to complete DNA, otherwise marks the run unavailable. Thus list/detail eligibility also blocks completed long-form DNA persistence. Research computation has no equivalent duration gate; source visual analysis is still sparse with a 64-sample cap.

Task 11 separates duration-independent cached normalization/persistence from legacy list compatibility. Historical backfill/versioning is OPEN; do not fabricate old snapshots or rerun detectors merely for migration. VI cached readers already bypass the duration filter, but _run_library_analysis does not consistently create immutable AnalysisRun rows. Task 12 exposes this honestly; a separate durable-run capture slice is a retirement blocker if still missing. No repair is made here.

Future run projection separates latest attempt from last readable evidence. Queued/running/current stage comes from actual job state; Complete requires readable required outputs; Partial preserves readable subsets; Failed reflects a failed attempt without hiding prior usable evidence. Interrupted/unknown remains explicit when execution cannot be established. Model/pipeline/version/date comes only from recorded provenance. Stale requires a declared compatibility/freshness rule, not age or the existence of a newer attempt. Existing resume/retry eligibility remains authoritative; do not imply a general force-rerun or missing-stage execution API exists.

## G. Dataset convergence

| Capability | Current | Target / disposition | Retirement parity |
| --- | --- | --- | --- |
| collections | Wizard/batches/virtual imported collections | Source Workspace + reference intake; MIGRATE | Local/existing/URL drafts, build/resume/error/group parity |
| sources | SourceRecord/native IDs/logical refs | Library/Source; KEEP_INFRA_PROJECT | No media copying or probable identity merge |
| shorts | ShortRecord and origins/media | Shorts + Reference Detail; KEEP_INFRA_MIGRATE_UI | Every registered short reachable; no mapping means unavailable |
| alignment | Reverse Edit/Example/EditTimeline | Source overlay and detail; MERGE | Candidate gap != verified removal; known generation != independent verification |
| examples | TrainingExample/import/build | Learning; KEEP_INFRA | Explicit evidence build/import only |
| labels | HumanLabelRecord / POST /api/dataset/reviews | Review + detail + Learning history; KEEP_INFRA_MIGRATE_UI | Verdicts/tags/issues/notes/write/history parity |
| preferences | Preference / POST /api/dataset/preferences | Source Compare + Learning history; KEEP_INFRA_MIGRATE_UI | Source/story guard, all outcomes, append history |
| performance | Raw PerformanceRecord | Short/Compare context + Learning; KEEP_INFRA | No winner/score derived from views |
| human_edits | HumanEditLog contracts; capture missing | Create capture + Learning; KEEP_CONTRACT_EXTEND_LATER | Actual AI/final refs/operations and immutable successor |
| backups | backup/object_store CLI + gated Dataset UI | Settings > Data & Storage / operations; KEEP_INFRA_RELOCATE_UI | Snapshot scope, verification, fresh restore and access parity |

Collection remains a workflow grouping one source and arbitrary shorts, including virtual imported collections; it is not replaced by title matching/folder merges. Preserve batch_id/source_id refs, draft URL-only entries, uploads, origins, per-short progress and interrupted build resume. Current collection build can run Reverse Edit with optional ASR/local visual paths; inspection never invokes it. Future acquisition/alignment follow-ups require explicit controls.

Dataset Factory retains typed records/import/export/split/backup infrastructure. Append JSONL, duplicate ID/hash guards and referential validation remain canonical. Local cache locator is VM-local and excluded from portable snapshots. UI convergence needs no wholesale record migration.

Current inspected registry: 1 source, 3 shorts, 1 example, 5 standalone labels, 1 preference, 0 human edit logs, 0 performance. Older summary counts are historical. Manifest backup status is restore_verified, but that denotes its recorded snapshot, not live cloud health or automatic coverage of later labels, Library media or job/catalog SQLite. Show snapshot/date/inventory scope in future storage UI; operational disaster recovery needs separate coverage.

## H. Review / Compare / Learning flow

```text
Observe immutable source/short
  → Judge exact version (append label)
  → Needs Fix: issues + explicit correction request when supported
  → Create/Edit real successor + operation delta
  → Compare predecessor/successor when eligible (append preference)
  → independently review successor
  → explicit Publish → collect raw performance → learning eligibility/export
```

Stored verdicts: approved, needs_fix, rejected. UNREVIEWED is successful-read absence of labels. Preserve current _short_view precedence: last standalone label by append order, otherwise last embedded label from the last example in current read order. Timestamp sorting is not current semantics. Read failure is independent Unknown/unavailable, never manufactured UNREVIEWED. New verdicts change current display, not history; multi-reviewer authority is OPEN.

| Action | Record | Next product behavior |
|---|---|---|
| Approved | HumanLabelRecord approved | Leave default attention queue; accepted version/history/review next/compare. No auto-example/publication. |
| Needs Fix | HumanLabelRecord needs_fix + issues/tags/note | Stay in attention queue; request correction only when an actual workflow exists. Imported reference may need explicit derived edit plan. |
| Rejected | HumanLabelRecord rejected | Leave default attention queue; retain All/Learning/history as scoped negative judgment. No deletion/cascade. |
| Re-review | New HumanLabelRecord | Same version can be judged again; all evidence remains. |
| A better / B better | Preference A>B / B>A | Saved human preference and history, not objective winner. |
| Tie | Preference tie | Equal preference, not abstention. |
| Neither acceptable | Preference reject_both, advanced explicit action | Pair observation; no two automatic rejection labels. |
| Cannot Compare | No record in current schema | Abstain; explain unavailable context; no fake tie/reject_both. |

Pair writes require distinct registered shorts with identical Dataset source_id; different known story IDs block. Unknown story allows scoped comparison with warning, not same-story proof. Verified bridge grouping across different Dataset source IDs does not bypass current writer guards. Probable membership never qualifies. Missing mapping can allow media-only preference if both media play, but disables mapped claims; missing playback blocks whole-edit judgment.

Three separate layers: Observed Evidence (spans/cuts/observations with provenance); Human Judgment (hook/context/ending preference); Performance Context (views/age/account/platform/collected_at). More views do not establish a better edit, select a winner or create a target label. Existing Preference has no note/reviewer/dimension-winner field; supported reason tags remain exact. Motion-graphics dimensions cannot invent enum values.

Review card: preview/title/source/origin/current verdict/evidence state/actionable unresolved limitation; date/version only where recorded. Default queue UNREVIEWED + NEEDS_FIX; after approval/rejection explain queue departure. Include-archived scope is explicit; history never disappears.

Learning outputs: verdict→HumanLabelRecord; pair outcome→Preference; actual plan/operations→HumanEditLog when captured; explicit new-media registration→ShortRecord; explicit build/import→TrainingExample; explicit metrics adapter→PerformanceRecord. Inspection/seeking/tabs write nothing. Approval never builds an example, proves alignment or labels every semantic unit KEEP/REMOVE. Current review/preference endpoints lack idempotency, so future controls/write adapters need duplicate-submit protection while retaining append history.

## I. Repair learning contract

Reuse HumanEditLog (edit_log_id, short_id, ai_plan, operations, final_plan, created_at, provenance), HumanOperation (operation, source_s, output_s, before, after, reason_tags), HumanLabelRecord.label_id and ArtifactRef plan/timeline/config hashes. Do not invent another review ID.

Future append-only RevisionLink/CorrectionRequest references predecessor_short_id, successor_short_id, native source_id/bridge refs, label_id, optional edit_log_id, actual plan/timeline/config refs, timestamp/provenance. These are proposed extensions, not existing fields. Request pending/in_progress/resolved/cancelled is workflow state, not HumanLabel verdict. Superseded may be a lineage badge after accepted successor; it never erases predecessor review.

Difference record: retained spans before/after; added/removed source spans; reorder; hook; ending; framing; caption words/timing/style; visual/layout/component/asset; audio. Include time-domain units, confidence per field, method/unknown, timestamp and provenance. Human reasons come from actual tags/issues/notes, never inferred just from a difference. Incomparable/missing plans abstain.

Changed bytes receive new short/hash and explicit predecessor. Identical bytes cannot be fake new media because duplicate guards apply. Saving edits does not render/approve; successor review is independent. Presentation-only semantic equivalence must be checked; actual recuts record span/order deltas. Failed correction leaves original Needs Fix and request intact.

Later training joins AI plan → human operations → final plan → reviewed successor → preference/raw performance. Keep selection and edit/presentation targets distinct. Existing splits group native source_id; verified cross-ID duplicates require a coordinated source grouping before training to avoid leakage. Low-confidence alignment/gaps are not strong REMOVE targets. No current editor capture or repair-learning dataset is implied by existing labels.

## J. Evidence Timeline versus EditTimeline

| Representation | Responsibility | Time / UI implications |
|---|---|---|
| EvidenceTimeline extension | Recorded source/reference perception, method/class/confidence/unknown | Source-time seconds in projection; explicit conversion from cached milliseconds; no editorial intent. |
| Source-short overlay/alignment | Observed correspondence or exact-known generation | Same source scale/window, short time where known; verified removal distinct from candidate gap. |
| EditPlan | Proposed story/editorial/presentation intent | Reviewable proposal, not guaranteed executable ordering. |
| EditTimeline v1 | Executable retained ranges/cuts/tracks/source-output mapping | Output-relative milliseconds plus explicit source ranges; actual renderer constraints govern reorder/remap. |
| CompositionGraph extension | Renderer-neutral output visual layers/components/timing | Derived composition, no arbitrary engine code or source observations. |
| Editor timeline | Editable UI over editorial intent | Share temporal math/source refs; never overwrite detector evidence. |

Use common time/mapping primitives, not one blended mutable JSON. Source camera motion is perception; output punch-in is editorial. Source OCR/captions are observations; output caption track is a decision. Human edits never rewrite cached ASR. A future reviewed reverse-to-edit importer needs explicit conversion and gates, never executes uncertain gaps.

Current parent Source Workspace/useSourceEvidence owns cache; timeline/one inspector and per-short details consume shared data. Playback/seek/zoom/tab changes do not request artifacts. Identity/version changes, availability transition and explicit retry may invalidate. Review save invalidates only review projections. Future run selection cannot assemble incompatible artifacts into an imaginary single run.

## K. Create boundary

VI owns source/reference acquisition/inspection/judgment/learning. Create owns moment/story selection, candidate outputs, projects/editor/trim/repair, caption/layout/B-roll/graphics/audio decisions, render/export. Existing ProjectClips/ClipDetails/ClipEditor, EditTimeline, framing/camera/captions and FFmpeg remain owners.

Handoff: source + supported story/moment + user goal/style → current selection or future policy → reviewable EditPlan → executable validated EditTimeline + future CompositionGraph → Project/Editor → explicit render → immutable output → explicit learning registration. Carry native source/job/candidate/story refs where real, plan/config/hash provenance and review gates. Do not fabricate stable project links when only job_id + clip index exists.

Add/Analyze ends at acquisition/evidence. Needs Fix may suggest a supported editor handoff, never generates output merely from verdict. Current selection scores retain their actual meaning; no relabeling as quality/viral percentage. Retention/repair sidecars stay experimental/opt-in. Dynamic useful output and style counts remain a product invariant.

## L. Future motion / graphics extension points

| Technology | Technology Registry status | Role / boundary |
| --- | --- | --- |
| Remotion | secondary_prototype | Mandatory matched secondary benchmark + license review |
| HyperFrames | primary_prototype | Preferred first isolated prototype; not final engine |
| Motion Canvas | study | Study only, no adoption |
| LottieFiles Motion Design Skill | adopt_guidance | Guidance only, no runtime dependency |
| OpenTimelineIO | prototype | Professional interchange prototype; not full CompositionGraph fidelity |
| Mediabunny | prototype | Browser I/O/WebCodecs prototype |
| Canvas Timeline | prototype | Browser timeline prototype, not adopted |

FFmpeg remains current executor. Lottie/Rive approved asset execution and DaVinci/AE professional export are planned adapters. OTIO may need sidecars/unsupported-field reports for layout, captions and motion; no full fidelity promise. Registry statuses are preserved, not re-researched or altered in this task.

CompositionGraph nodes: text/shape/image/video/SVG/Lottie/Rive/group/nested composition/chart/diagram/browser card/shader/particle/camera. Properties: transforms, timing, keyframes/easing, masks, opacity/effects/z-order, component/asset refs, audio-reactive events. MotionComponentRegistry addresses approved component_id@version with typed params/aspect/asset constraints. AssetRegistry records hashes/origin/rightsholder/license/usage/attribution. Catalog proposals are not implemented components or fixed style quotas.

Normal models emit structured plans, template/component/asset IDs and validated parameters. Separate Template Authoring can use coding models under review/version pinning. Third-party engines/templates execute in constrained workers with no default Azure Managed Identity, production secrets, browser cookies or dataset-wide filesystem, and allowlisted assets/bounded resources/network. Compare same-fixture fidelity, determinism, performance, failure, license and sandbox cost before choosing an engine. Final HyperFrames/Remotion outcome, component governance and VLM strategy stay OPEN.

## M. Platform / Publish / Analytics boundary

Campaign organizes output/research groups; Project organizes job/source-derived output. They are not aliases. Calendar scheduling/top-level placement, Campaign global/per-project scope and exact Analytics ownership are OPEN. Platform accounts fit Settings; explicit publication actions fit output context. Current Campaign/Analytics overlap requires a separate inventory, not a broad redesign within core convergence.

Published output needs actual media/short/native job linkage, platform/account/post ID, upload time and provenance. Instagram Loop has account/media/outcome linkage and existing calibration logic; it is not a completed multi-platform publishing product or automatic Dataset performance importer. Future adapters append raw PerformanceRecord context rather than one final score. Catalog classifications, campaign feedback and short preference remain different evidence domains.

Published media can become reference/learning evidence through explicit registration. Performance joins learning as context alongside human judgments and corrections; it does not establish edit quality. Source matching/provenance/license requirements remain separate from public URL availability.

## N. Settings / Operations migration

| Current surface | Proposed eventual access | Preserve before relocation |
|---|---|---|
| API & Integrations | Settings > Integrations | Actual configuration, errors/recovery; no secret export. |
| Instagram account loop | Settings > Accounts + Analytics context | Connect/token lifecycle/sync/media links/outcomes; broader platforms later. |
| Dataset Backups | Settings > Data & Storage / operator access | Snapshot scope/date/inventory, verify, fresh restore and truthful status. |
| Local/durable storage | Settings > Data & Storage | Actual accessibility distinct from logical ref and backup scope. |
| Download/Transcribe Queue | Current-work activity + Operations detail | Ownership/progress/interrupted/retry paths remain reachable. |
| Worker/model/debug details | Operator/debug disclosure | Existing API compatibility/provenance, no claim tokens in source UI. |

Final settings/admin permissions and backup placement are OPEN. Move access before hiding legacy tooling; no queue deletion or credential/configuration change is authorized here.

## O. UX system principles

Use app/src/styles/product-system.css: neutral light surfaces, charcoal primary text, restrained purple action/selection, labeled semantic colors. Retain Public Sans / Martian Mono roles. Skills guide hierarchy/feedback/accessibility; no literal macOS/glass styling or typography rebuild from generic defaults.

| Current bad pattern / owner feedback | Concrete target behavior |
|---|---|
| Duplicate global/source Analyze/Compare | Global scope + source context; no second sidebar or inspector destination. |
| Hash-like title/status dominant | Stored human title or “Untitled YouTube video” platform-aware fallback; IDs/hash in collapsed Technical metadata. |
| Giant empty cards/repeated metadata | Compact source header/viewer; readable 4–5 media cards on wide desktop; quiet missing preview. |
| Cropped portrait reference | Full portrait contain, bounded 9:16 viewport with neutral space and accessible controls. |
| Raw observation counts as default UI | Summary → supported patterns/important events → paged/collapsed Raw evidence; no new invented labels. |
| Stacked enormous evidence page | Source viewer + dominant timeline + one primary inspector; preserve panel/window/time. |
| Decorative arrows/permanent icon clutter | Back/direction only where functional; selection mode/contextual actions. |
| Missing mapping shown as zero | Unavailable/uncertain explicit; counts only when readable mapping exists. |
| Available from path hint | Shared cached reader/status resolution; detail readability required. |
| Review action with unclear next step | Visible accepted/needs-fix/rejected state, history and truthful supported next action. |

Desktop 1440/1920: source viewer + compact metadata beside it, full-width timeline, bounded inspector, calm dense alignment. Medium widths stack metadata beneath viewer. Portrait shorts remain uncropped. Small widths keep horizontally usable tabs and player controls; no forced narrow desktop center column or blanket giant cards. Summary reflects supported stored measurements/roles and uncertainty; no automatic LLM rewriting of transcript.

One dominant action per surface: Add source, Analyze source, Add reference, Save review, Save preference, Create/Render or Publish as appropriate. Show contextual actions only when actual destination/capability exists. No essential hover-only control. Keyboard/focus/semantic labels, ESC and return focus, 44px touch targets, 4.5:1 body contrast, textual uncertainty and reduced motion are acceptance criteria. Timeline needs timestamp/text-list keyboard equivalents. Deep-link/back restores context without autoplay.

Resource states: Loading=request pending; Not yet=successful read finds no output; Analyzing=authoritative stage running; Partial=readable subset with omissions; Failed=actual failure; Unknown=safe state cannot be established; Available=detail can read evidence. Identity/media/review/learning/visibility remain independent. Missing audio is not “none”; missing local media does not discard metadata. Specific scoped recovery messages hide technical subprocess/provider logs.

Adaptive analysis remains planned. Current VI profile runs ingest/asr/diarize/events/source_analysis, excluding scoring/selection/retention/render. Future talking_head/podcast/gaming/streamer/tutorial/documentary/explainer profiles reuse cache and select by capability/intent/cost, with abstention. No every-detector default; sparse observed/model/derived evidence classes remain explicit.

## P. Page / workspace blueprints

Low-fidelity hierarchies only; each uses shared shell and preserved browser context.

```text
1. Library
   Source library                          [Add source] [Discover]
   compact counts · Active/Archived/All · Search/filters/Sort/Select
   media grid → source; selection toolbar Archive / Remove eligible

2. Discover
   Creator/channel input                   [Look up]
   profile + metadata freshness
   Videos/Shorts · views/newest · supported filters
   catalog selection                       [Add selected to Library]
   current-work progress/retry; operator detail collapsed

3. Source Overview
   Back to Library · title · creator/platform/duration/status
   viewer | media/evidence/counts; compact supported summary
   latest attempt/last usable evidence; linked work/learning
   Technical metadata collapsed

4. Source Analyze
   source viewer | compact coverage/provenance
   COMMON SOURCE TIMELINE: Story/Speech/Visual/Audio/References
   Moment context | Transcript/Story/Visual/Audio, one inspector
   Summary / supported patterns / Raw inside selected inspector

5. Reference Shorts
   [Add reference shorts] · origin/evidence filters
   full portrait + title/origin/duration/mapping
   retained count when known; learning availability compact
   Open / contextual Compare / Review when eligible

6. Short Detail
   source context + short title/origin/evidence
   source viewer | full portrait short viewer
   ONE SOURCE SCALE: KEEP / VERIFIED REMOVE / UNRESOLVED / MOVE
   selected moment | Story/Edit/Visual/Captions/Audio/Review
   mapped seeks only where supported; history/provenance expand

7. Review
   Pending + Needs Fix attention queue; include-archived scope
   preview/title/source/origin/state/evidence limitation
   inspect exact version → explicit verdict/reasons/note → Save
   visible next action; request correction only if supported

8. Compare (source context)
   source + choose A/B · eligibility warnings
   bounded portrait A | B · common source mapping where available
   A better / B better / Tie / Cannot compare [Save preference]
   Why: supported tags; evidence differences expandable
   Performance context separate and collapsed

9. Learning
   global/source scope · labels/preferences/corrections/examples/performance
   coverage/unresolved/readiness; append history and actual lineage
   explicit import/export when supported; storage links to Settings

10. Create / Project
   explicit source/story + goal/style; resume project
   compact source/generation status + dynamic clip grid
   selection score secondary; real title/hook/text/duration/range
   existing Open/Edit/Download/Campaign actions

11. Editor
   existing output viewer + editorial tracks/controls
   source refs + output moment + one editing inspector
   AI plan / human ops / final plan capture added later
   explicit revision/render; source evidence remains read-only

12. Campaigns / Analytics boundary
   organization + actual publication/account links
   posts/metrics with time/creator context
   raw outcomes → explicit Learning references
   Calendar/global versus project placement OPEN
```

URL-first replacement flow: choose source → paste MANY short URLs → detect supported platform → best-effort metadata → explicit download → probe/hash/persist → validate source association → optional requested alignment/analysis → explicit registered evidence. Upload is secondary. Public metadata should populate title/creator instead of mandatory manual fields. Unknown origin/match is allowed. Failed downloads do not silently become metadata-only success; each input has own partial/error state. No fixed reference count. Current Dataset URL drafts lack acquisition, so this remains parity work before replacing the wizard.

## Q. Current → future route map

Component-state screens are identified honestly; proposed URLs are not already implemented.

| Screen | Current | Future | Disposition / constraint |
| --- | --- | --- | --- |
| Home | Studio home state | Create goals / resume projects | OPEN; Home/Create/Projects exact relationship pending |
| Analytics | Studio analytics tab + standalone Analytics | Measure/account/project context | OPEN; Both current surfaces retained until inventory/placement decision |
| API & Integrations | Studio integrations tab | Settings > Integrations | MIGRATE; Advertised cards do not prove execution support |
| Calendar | Studio calendar tab | Publish schedule or primary Calendar | OPEN; Top-level placement undecided |
| Clips | Studio clips tab | Output library / Projects or separate Clips | OPEN; Exact Create/Clips relation undecided |
| Campaigns | Studio tab + standalone Campaigns | Global publishing or project context | OPEN; Global versus per-project undecided |
| Analyzer | App analyzer/creator/queue/detail local views | Library/Discover/source Analyze/runs | MIGRATE_THEN_RETIRE; No generic existing Analyzer hash redirect; map native IDs conservatively |
| Dataset | App dataset and local sections | VI source/review/compare/learning + Settings | MIGRATE_THEN_RETIRE; Virtual collections/batches/history remain reachable |
| VI Library | #video-intelligence/library | Same route | KEEP; Active/archived/all and selection safety retained |
| VI Source | #video-intelligence/source/{identity_id} | Same source context | KEEP_EXTEND; Membership and future bridge rekey behavior validated |
| VI Analyze | #video-intelligence/analyze/{identity_id} | Source Analyze; preserve alias | EVENTUAL_REDIRECT; Return/time/window/tab preserved; no global duplicate |
| VI no-source Analyze | #video-intelligence/analyze | Source picker in Library | EVENTUAL_REDIRECT; Never guess source |
| Reference Detail | history.state.viReferenceDetail inside Source | Proposed #video-intelligence/source/{identity_id}/short/{short_id} | MIGRATE_STATE; Not a currently registered URL |
| Projects | #project/{job_id} with optional /lifecycle or /clips | Same lifecycle/output context | KEEP; Existing job identity |
| Clip detail | App clip-details state/job_id + clip index | Create clip context | KEEP_NAMING_OPEN; No invented stable project/clip IDs |
| Editor/trim | App clip-editor / ClipEditor | Create editor + future correction capture | KEEP; Existing EditTimeline/editor retained |
| Instagram loop | App loop / Loop | Settings Accounts + performance context | MIGRATE_LATER; Connect/sync/link/outcome retained; no multi-platform publish claim |
| Download Queue | App queue | Current-work activity + Operations | MIGRATE_LATER; Ownership/retry remains accessible |
| Transcribe Queue | App transcribe_queue | Current-work activity + Operations | MIGRATE_LATER; Existing transcription controls preserved |

Current parser supports library/source/analyze only. Short detail lives in history.state.viReferenceDetail; source Shorts/Learning tabs are local state. Task 2 proposes source/short/review and pair route state with encoded IDs/membership/reload checks. Future global routes: #video-intelligence/discover, #video-intelligence/review, #video-intelligence/learning. Pair proposal: #video-intelligence/source/{identity_id}/compare?shortA={id}&shortB={id}. Canonical source-tab syntax beyond current routes requires validation.

Preserve existing source/analyze aliases before cleanup. Legacy Analyzer/Dataset have no general shareable hashes to redirect; retain App entry points and resolve native IDs conservatively. Project/clip deep-link evolution is OPEN; no guessed route can be presented as a working action.

## R. Migration dependency graph

```mermaid
flowchart TD
  R1[1 Review projection] --> R2[2 Source routes]
  R2 --> R3[3 Integrated review]
  R3 --> R4[4 Review queue]
  R1 --> R5[5 Compare projection]
  R5 --> R6[6 Source Compare]
  R2 --> R6
  R3 --> R7[7 Repair lineage contract]
  C8[8 Catalog projection] --> C9[9 Discover]
  C9 --> C10[10 Catalog to Library]
  C8 --> A11[11 Long-form DNA persistence]
  A11 --> A12[12 Run/status projection]
  A12 --> A13[13 Summary hierarchy]
  C10 --> D14[14 Reference intake slices]
  R2 --> D14
  R4 --> G15[15 Parity ledger]
  R6 --> G15
  R7 --> G15
  A13 --> G15
  D14 --> G15
  G15 --> Fix[Resolve missing gates: run capture, storage access, fields]
  Fix --> Hide[Separate legacy navigation retirement with rollback]
  Hide --> Compat[Validate compatibility entry points and consumers]
  Compat --> UI[Separate unused UI deletion]
  UI --> API[API retirement only after usage/deprecation gate]
```

No big-bang rewrite. Projections precede UI writes/moves; catalog work can follow its own read projection independently. Passing task count alone never authorizes hiding legacy entries. Storage access, immutable VI run capture and missing field/collection parity become explicit follow-up blockers. UI convergence does not require record migrations/database consolidation; old APIs may remain indefinitely for CLI/workers.

## S. Retirement gates

Both legacy UIs are NOT ready to remove today. Gates are measured pass/fail conditions.

### Analyzer UI

1. Creator lookup/refresh/profile/Videos+Shorts/sorts/flags/manual labels/selections/queue/retry usable in Discover; unsupported platforms explicit.
2. Every useful job/creator/queue entry maps through actual identity or explicit unresolved compatibility; no probable merge.
3. Short and 49:39 real source have readable evidence, latest attempt versus usable history; DNA persistence no longer inherits 180-second projection.
4. Failed/interrupted/partial/missing-media sources retain prior readable evidence and supported recovery; VI run-capture gap resolved explicitly.
5. Every useful DNA field has summary/inspector/export/operator ownership; candidate/render/pilot diagnostics remain reachable appropriately.
6. Browser reload/back/seek/zoom/tab requests stable; source acquisition/analysis produces zero clips/scores/renders.
7. Product-owner parity acceptance and rollback; navigation removal before separate UI deletion; old APIs retained until consumer/deprecation gate.

### Dataset UI

1. Every registered source/short/example and virtual imported collection reachable without mutation; protected removal/archive semantics preserved.
2. Review writes same label contract with tags/issues/notes, append history and current-state precedence; read failure is Unknown.
3. Compare preserves same-source/known-story/distinct-short guards, all four outcomes and abstention semantics; performance selects no winner.
4. Collection local upload/existing source/URL drafts/origins/raw metadata/build/resume/errors have replacements; URL-first many-reference flow usable.
5. Repaired/diagnostic 3-span known-generation mappings retained; baseline unavailable; candidate gaps not removals; partial mappings honest.
6. Learning exposes histories/examples/preferences/performance/readiness without automatic writes; explicit import/build remains separate.
7. Backup/verify/fresh-restore access exists in Settings/operator tooling with snapshot scope; no orphan Backups function.
8. Browser direct/back/save failures tested on active/archived/probable/partial/missing-media cases; original counts and history unchanged.
9. Product-owner feature/route/real-data parity acceptance and rollback; old APIs remain until measured consumer/deprecation gate.

### Old APIs

1. Inventory internal/external API/CLI/worker consumers and provide versioned replacements or compatible adapters.
2. Agree deprecation period and usage threshold (OPEN); preserve rollback and old native-ID access.
3. UI convergence never authorizes registry/worker/database/storage deletion.

Acceptance ledger names real sources/pairs/routes, missing fields, write receipts/history parity, request counts and recovery. Every applicable row passes before navigation hiding. Hiding/redirecting/UI deletion/API retirement are separate reversible decisions. Fixtures cover missing real-data origins/platforms. Completed editor repair learning and publishing redesign are not hidden prerequisites for simple review parity; current collection/history/backup capabilities are genuine retirement blockers.

## T. Risks / contradictions / open questions

| Risk | Concrete issue | Resolution boundary |
|---|---|---|
| Technical | 180-second gate affects DNA; VI run capture incomplete | Tasks 11/12 + separate real run capture, no backdated history. |
| UX | Earlier global Analyze/Compare conflicts with source-first requirements | Master source-context hypothesis; validate queue/source return. |
| Data/identity | Bridge rekey/dangling refs/probable matches/different Dataset source IDs | Native refs preserved; no auto-merge or writer-guard bypass; aliases OPEN. |
| Learning | Append time vs label time; no reviewer authority/preference supersession; no capture | History and provenance; actual deltas before training. |
| Evidence | DNA mixes measurements/detector/derived/performance/human; sparse samples | Keep semantic classes, confidence/unknown, field ledger and raw drill-down. |
| Durability | restore_verified snapshot may predate new labels; job/catalog/Library not covered | Snapshot inventory/age explicit; separate operational recovery scope. |
| Performance | Thousands of observations; parent currently fetches evidence outside Analyze | Stable cache/deps, bounded DOM; lazy changes only with lifecycle regression. |
| License/engine | Benchmark/governance not settled | Registry statuses preserved; isolated same-fixture/license comparison. |
| Product | Home/Create/Clips/Projects and Campaign/Analytics overlap | OPEN names/placement, no silent removals. |
| Acquisition/security | Individual URL support not catalog support; auth/worker/cookies constraints | Reuse safe downloader, explicit supported capability; no automatic credential extraction. |

Every useful inspected capability has UI/backend/operator ownership in matrices. Unknown/unexposed fields remain parity debt, not automatically deprecated. Final dates in existing summaries/audits are historical observations; current reads control current status. Proposed global and source Learning are two scopes of one projection, not two products.

| OPEN DECISION | Options / tradeoffs |
| --- | --- |
| calendar — Calendar placement | Top level speeds scheduling; nested Publish keeps core shell focused. |
| home_create_projects_clips — Home/Create/Projects/Clips relationship | One Create destination with output/project filters versus separate output library; task validation required. |
| campaigns — Global or per-project Campaigns | Global supports cross-project work; source/project placement can reduce navigation but conceal relationships. |
| discover_name — Discover vs Research vs Sources | Discover working label; Research suits technical workflows; Sources overlaps Library. |
| learning_ui — Exact global Learning organization | Global history/coverage/readiness vs source-first views; one underlying projection. |
| global_compare — Global Compare presence | Source-only default; optional global source/pair launcher remains possible. |
| settings_admin — Backup/Settings/Admin placement | Data & Storage recommendation; access roles and operational store coverage unresolved. |
| engine — Final motion/composition engine | HyperFrames first; mandatory Remotion benchmark; no winner before controlled fidelity/license/isolation tests. |
| component_governance — Reusable graphics library governance | Review/version/licensing/signing and template-authoring permissions unresolved. |
| vlm — Final VLM/adaptive profile strategy | Cost, coverage, privacy, latency and cache behavior require fixtures. |
| policy_models — Final learned-model architecture | Selection, edit/presentation, style/format objectives distinct; shared vs separate models undecided. |
| run_history — Durable VI run capture and freshness/backfill | No fabricated historical snapshots; age/newer run alone is not staleness. |
| identity_aliases — Bridge rekey/bookmark policy | Computed groups can change; preserve native refs and decide aliases without record rewrites. |
| review_authority — Multiple reviewers/preferences conflicts | Current append-order verdict preserved; consensus/supersession not implemented. |
| publication_records — Unified publication/performance ingestion | Existing account/campaign metrics need explicit provenance import; not automatic Dataset records. |

## U. Fifteen-task migration plan

Suggested model GPT-6.1 Sol. Medium for focused implementations; High only for lineage design, duration/provenance coupling and cross-system retirement judgment. Estimates describe thin slices, not guarantees. A full Compare or many-URL intake can take longer; subdivision is explicit. Nothing below is started by this document.

### 1. Video Intelligence Review Projection v1

- **Exact goal:** Read-only current verdict/history/IDs/write eligibility and active/archive scope.
- **Expected files/modules:** `backend/video_intelligence_api.py`, `backend/dataset_api.py`, `pipeline/ideogen_pipeline/video_intelligence/`
- **Exclusions:** writes; schema migration; queue UI.
- **Validation:** Standalone/embedded append precedence, corrupt-read Unknown, all origins and three real shorts.
- **Dependencies:** Existing identity/Library/cached evidence foundation.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 10–20 min.

### 2. Source Context Routes v1

- **Exact goal:** Reloadable short/review/pair state with source membership and return/time/window/tab preservation.
- **Expected files/modules:** `app/src/components/videoIntelligenceRoute.ts`, `app/src/components/VideoIntelligenceSource.tsx`, `app/src/App.tsx`
- **Exclusions:** evidence changes; legacy retirement.
- **Validation:** Encoded IDs, invalid membership, deep-link/back, archived access, stable request counts.
- **Dependencies:** review_projection.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 10–20 min.

### 3. Integrated Short Review v1

- **Exact goal:** Explicit verdict/tags/issues/note/history in existing detail using Dataset write owner.
- **Expected files/modules:** `app/src/components/VideoIntelligenceShortDetail.tsx`, `app/src/api.ts`, `backend/dataset_api.py`
- **Exclusions:** correction execution; auto examples; new verdicts.
- **Validation:** Duplicate-submit protection, history, honest Needs Fix action, write provenance.
- **Dependencies:** review_projection, source_routes.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 10–20 min.

### 4. Video Intelligence Review Queue v1

- **Exact goal:** Global unreviewed/needs-fix attention list linked to source detail with archived scope.
- **Expected files/modules:** `app/src/components/RedesignedStudio.tsx`, `app/src/components/videoIntelligenceRoute.ts`, `app/src/components/`
- **Exclusions:** scores; editor launch; legacy removal.
- **Validation:** Every registered origin, save feedback/queue departure, return context.
- **Dependencies:** review_controls.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 10–20 min.

### 5. Source Compare Projection v1

- **Exact goal:** Pair eligibility + cached evidence/refs + preference history, separate performance context.
- **Expected files/modules:** `backend/video_intelligence_api.py`, `backend/dataset_api.py`, `pipeline/ideogen_pipeline/video_intelligence/reference_shorts.py`
- **Exclusions:** alignment reruns; writer refactor.
- **Validation:** Same-source/story/probable guards; missing not zero; all outcomes/history.
- **Dependencies:** review_projection.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 10–20 min.

### 6. Source Compare Workspace v1

- **Exact goal:** Bounded dual viewers, source context and decision/why/expanded evidence layers.
- **Expected files/modules:** `app/src/components/VideoIntelligenceSource.tsx`, `app/src/components/VideoIntelligenceShortDetail.tsx`, `app/src/api.ts`, `app/src/components/videoIntelligenceRoute.ts`
- **Exclusions:** unmapped synchronization; inferred winners; global compare page.
- **Validation:** Abstain writes nothing; tie/reject_both distinct; tab/seek requests stable; reload/back.
- **Dependencies:** compare_projection, source_routes.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 15–20 min initial usable slice; history expansion separate if needed.

### 7. Repair Lineage Contract v1

- **Exact goal:** Versioned successor/request refs reuse HumanEditLog/label_id and define source/delta validation.
- **Expected files/modules:** `pipeline/ideogen_pipeline/dataset_factory/contracts.py`, `docs/`
- **Exclusions:** old row changes; editor capture; render.
- **Validation:** Predecessor/successor identity, same source, actual/unknown deltas, no auto-approval.
- **Dependencies:** review_controls.
- **Model / difficulty / slice:** GPT-6.1 Sol High; 15–20 min contract slice.

### 8. Creator Catalog Projection v1

- **Exact goal:** Read-only existing YouTube catalog/metrics/selection/queue and Library link state.
- **Expected files/modules:** `backend/video_intelligence_api.py`, `pipeline/ideogen_pipeline/creator_sources.py`, `pipeline/ideogen_pipeline/video_intelligence/library.py`
- **Exclusions:** downloads; new platforms; ID rewriting.
- **Validation:** Videos/Shorts, missing fields, selection preserved, probable/conflict state.
- **Dependencies:** Existing identity/Library/cached evidence foundation.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 10–20 min.

### 9. Discover Creator Catalog v1

- **Exact goal:** Lookup/profile/catalog using existing endpoints, supported sorts and explicit selection/activity.
- **Expected files/modules:** `app/src/components/RedesignedStudio.tsx`, `app/src/components/videoIntelligenceRoute.ts`, `app/src/api.ts`, `app/src/components/`
- **Exclusions:** niche finder; new catalogs; auto download.
- **Validation:** Lookup/refresh errors, reload/back, keyboard selection and counts.
- **Dependencies:** creator_projection.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 15–20 min first catalog slice.

### 10. Selected Catalog Sources to Library v1

- **Exact goal:** Add selected metadata; explicit existing acquisition/Analyze handoff with conservative identity.
- **Expected files/modules:** `backend/video_intelligence_api.py`, `pipeline/ideogen_pipeline/video_intelligence/intake.py`, `app/src/components/`
- **Exclusions:** auto clips; historical hashing; sampling quotas.
- **Validation:** Verified reuse/probable separate, independent errors and zero clip side effects.
- **Dependencies:** discover.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 10–20 min.

### 11. Duration-independent DNA Persistence v1

- **Exact goal:** Separate cached DNA normalization/persistence from legacy list/detail duration eligibility.
- **Expected files/modules:** `backend/analyzer_views.py`, `backend/server.py`, `pipeline/ideogen_pipeline/video_dna.py`
- **Exclusions:** detector reruns; backdated historical runs; silent compatibility changes.
- **Validation:** Short and 49:39 research run DNA persists; old endpoint eligibility explicit.
- **Dependencies:** creator_projection.
- **Model / difficulty / slice:** GPT-6.1 Sol High; 15–20 min normalizer/persistence slice.

### 12. Source Run and Status Projection v1

- **Exact goal:** Latest attempt vs usable evidence, actual version/history/stage/retry/freshness; expose VI no-run gap.
- **Expected files/modules:** `backend/video_intelligence_api.py`, `pipeline/ideogen_pipeline/analysis_runs.py`, `pipeline/ideogen_pipeline/video_intelligence/library.py`
- **Exclusions:** guessed history; force rerun; backfill.
- **Validation:** Partial/failed/interrupted/unknown-version, VI fallback descriptor, long-form.
- **Dependencies:** longform_dna.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 10–20 min read-only slice; durable VI run capture separate gated follow-up.

### 13. Source Summary and Evidence Hierarchy v1

- **Exact goal:** Compact supported cached patterns/coverage/provenance; preserve raw drill-down/full portrait previews.
- **Expected files/modules:** `app/src/components/VideoIntelligenceAnalyze.tsx`, `app/src/components/VideoIntelligenceSource.tsx`, `app/src/components/VideoIntelligenceSourceShorts.tsx`, `backend/video_intelligence_api.py`
- **Exclusions:** LLM summaries; new detectors; global redesign.
- **Validation:** Sparse evidence unknown, long-source density, stable seeks/tabs, missing DNA field ledger.
- **Dependencies:** run_projection.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; 10–20 min initial summary slice.

### 14. URL-first Reference Intake v1

- **Exact goal:** Source-scoped many URLs via existing acquisition + batch/short contracts, secondary upload and per-short status.
- **Expected files/modules:** `backend/video_intelligence_api.py`, `backend/dataset_api.py`, `pipeline/ideogen_pipeline/dataset_factory/batches.py`, `pipeline/ideogen_pipeline/ingest/ytdlp.py`, `app/src/components/VideoIntelligenceSourceShorts.tsx`
- **Exclusions:** new downloader; automatic ASR/alignment; fixed count; silent metadata-only success.
- **Validation:** Supported platforms, mixed success, media/hash/source membership, no clips.
- **Dependencies:** catalog_library, source_routes.
- **Model / difficulty / slice:** GPT-6.1 Sol Medium; Several 5–20 min slices: contract, acquisition adapter, compact UI; not one 20-minute promise.

### 15. Convergence Parity Ledger and Retirement Decision v1

- **Exact goal:** Validate both ledgers; create missing-gate tasks before a separate approved navigation removal.
- **Expected files/modules:** `app/tests/`, `backend/tests/`, `docs/`, `app/src/components/RedesignedStudio.tsx`
- **Exclusions:** automatic API/storage deletion; model/media work; partial-parity retirement.
- **Validation:** Real short/49:39 + partial/probable/archived/foreign-job fixtures; review/compare and backup access; rollback.
- **Dependencies:** review_queue, source_compare, repair_contract, reference_intake, summary.
- **Model / difficulty / slice:** GPT-6.1 Sol High; 10–20 min ledger check; unresolved gates require subsequent narrow work.

**First exact task: Video Intelligence Review Projection v1.** Establish current-state/history/write eligibility centrally before UI writes/moves. Creator Catalog Projection follows independently. After parity ledger, missing gates become additional narrow work (durable VI runs, storage access, richer DNA relationships, collection resume), then a separately reviewed navigation retirement. This prevents estimates or fixed task counts from forcing premature removal.

## V. Do not build yet

- Large model training/fine-tuning: first actual correction/preference data, target-specific eligibility and leakage-safe evaluation.
- Large VLM/every-detector dispatch: first profile/cache/provenance/coverage/cost fixtures.
- Automatic motion recreation/arbitrary renderer HTML/React: require graph/component/asset contracts and reviewed Template Authoring.
- Full HyperFrames/Remotion integration/final engine: first controlled isolated matched prototypes and license/failure/determinism checks.
- Giant editor rewrite: preserve current editor/EditTimeline; add narrow actual correction capture/lineage later.
- Broad publishing/Campaign/Calendar redesign: core intelligence convergence and actual platform ownership inventory first.
- Automatic related-short scraping/unproven TikTok/Instagram catalogs: explicit capability/auth/source-match provenance first.
- Bulk record/ID migration, storage collapse or premature API deletion: UI convergence does not require them.
- Performance-as-preference, fixed short/style counts and weak near-duplicate padding: prohibited, not merely postponed.

Current clipping/selection/renderer remain usable; this delay list concerns new unready capabilities.

## W. Canonical decisions

| Decision | Status | Reason / boundary | Next validation |
| --- | --- | --- | --- |
| converged_product | FROZEN | VI absorbs useful Analyzer/Dataset UI; execution/catalog/learning owners stay separate. | Explicit parity gates |
| three_timeline_boundaries | FROZEN | EvidenceTimeline perception; EditTimeline editorial intent/execution; CompositionGraph visual composition. | Semantic/time-domain adapter validation |
| structured_generation | FROZEN | Structured plans/component/template/asset refs; no arbitrary per-output renderer code. | Isolated reviewed template authoring |
| create_boundary | FROZEN | VI source/reference inspection and learning; Create output/project/editor/render. | Explicit handoff with native refs |
| short_roles | FROZEN | Reference/Generated/Published roles distinct over reusable media identity. | Actual registration/post/performance provenance |
| learning_integrity | FROZEN | Append judgments/preferences/corrections; preserve uncertainty/predecessors. | Approval/views never verification or automatic example |
| dynamic_portfolio | FROZEN | Dynamic stories/shorts/variants/style families from quality/diversity/confidence. | No quotas or weak padding |
| vi_navigation | WORKING HYPOTHESIS | Global Library/Discover/Review/Learning; source Overview/Analyze/Shorts/Compare/Learning. | Known-source, discovery, review and compare task tests |
| source_dna_summary | WORKING HYPOTHESIS | DNA internal structured envelope with compact supported source summary. | Field coverage and raw drill-down parity |
| prototype_order | FROZEN | HyperFrames primary prototype; Remotion required secondary benchmark. | Final engine stays OPEN |
| primary_product_names | OPEN | Home/Create/Projects/Clips and Calendar/Campaigns/Analytics placement. | Task-based shell validation |
| convergence_implementation | DEFERRED | No implementation in this document; projections precede UI migration. | Review Projection first |
| policy_training | DEFERRED | Data contracts/correction capture/curation precede model learning. | Source-group splits and evaluation |

### Ground-truth documents

- [ideogen_architecture_freeze_v1.md](ideogen_architecture_freeze_v1.md)
- [ideogen_architecture_freeze_v1.json](ideogen_architecture_freeze_v1.json)
- [technology_registry_v1.md](technology_registry_v1.md)
- [technology_registry_v1.json](technology_registry_v1.json)
- [video_intelligence_convergence_audit_v1.md](video_intelligence_convergence_audit_v1.md)
- [video_intelligence_review_compare_convergence_v1.md](video_intelligence_review_compare_convergence_v1.md)
- [video_intelligence_analyzer_parity_audit_v1.md](video_intelligence_analyzer_parity_audit_v1.md)
- [source_identity_bridge_v1.md](source_identity_bridge_v1.md)
- [video_intelligence_library_v1.md](video_intelligence_library_v1.md)
- [dataset_factory_v1.md](dataset_factory_v1.md)
- [dataset_backup_strategy_v1.md](dataset_backup_strategy_v1.md)
- [dataset_workspace_v1.md](dataset_workspace_v1.md)
- [edit_timeline_v1.md](edit_timeline_v1.md)
- [reverse_edit_analyzer_v1.md](reverse_edit_analyzer_v1.md)
- [ideogen_visual_system_v1.md](ideogen_visual_system_v1.md)

### Validation scope

JSON referenced_paths identifies existing code/doc/data anchors. Current source inspections covered App/Studio/parser, parent Source/evidence cache, overlay/detail, backend VI readers/status, Dataset label/preference contracts, native identity/media projection, catalog/research/run persistence and existing EditTimeline/editor/FFmpeg owners.

Real 49:39 regression ledger retains three registered shorts: repaired and diagnostic recut each have cached three-span known-generation mapping; baseline mapping unavailable. This documents cached evidence, not independent Reverse Edit truth. No playback/provider/cloud health validation implied. Existing backup manifest/registry counts were read without updates.

Read-only projection validation for source_identity_186ad3ede7866fa0:

| Registered short | Cached mapping method | Retained spans | Verified removals / candidate gaps | State |
|---|---|---|---|---|
| Repaired question recut | edit_timeline | 3 | 0 / 0 recorded | known_generation |
| Diagnostic question recut | generated_source_mapping | 3 | 0 / 0 recorded | known_generation |
| Baseline | unknown | unavailable, not a zero-use assertion | no evidence recorded | unavailable |

Both recuts retain source 982.817–986.200, 989.420–991.070 and 994.240–1003.700 seconds. Recorded mapping confidence 1 describes exact generation correspondence, not independent alignment verification or editorial quality. Planned mapping ends at 14.493s while registered render duration is 14.466667s; these distinct measurements must remain labeled. Cached gaps being absent does not prove no source material was removed.

Static receipt is stored in JSON validation. No application code, behavior, records, analysis/scoring/renderer, media, graph, tests/build, staging or commit changed/run by this task.

## Implementation ledger — Learning Workspace v1 (2026-10-10)

This ledger supersedes this document's initial repository-snapshot descriptions for the implemented routes/capabilities below; the frozen ownership and retirement gates remain unchanged.

- Global `#video-intelligence/learning` and source-scoped `#video-intelligence/source/{identity}/learning` now project Dataset counts, examples, append-only feedback/preferences and separate raw performance.
- Source/Analyze/Shorts/Short Detail/Compare canonical routes from intervening slices remain; no isolated short context is introduced. Optional source Learning `?intake={batch_id}` retains a saved-draft handoff until explicit attachment.
- Source Learning now implements URL-first many-reference intake and secondary uploads through existing yt-dlp, Dataset batch builder and Reverse Edit/example infrastructure. Download/evidence build requires explicit submission; optional missing ASR/local visual extraction is opt-in. Merely opening Learning/Discover never starts them.
- Existing pending source groups are visible and can continue via the existing Library acquisition modal, followed by explicit source-checked draft attachment. Registered source relationships cannot be reassigned or merged through this flow.
- Snapshot visibility moves into compact Dataset Health. Existing creation/verification/restore tools remain operational infrastructure; their accessible Settings/Data & Storage destination must be proven before legacy navigation disappears.
- Review/Compare retain existing writers, vocabularies, provenance and append-only history. Needs Fix remains a judgment until explicit repair request; training/correction execution is deferred.

Ordinary Dataset capabilities have replacement surfaces documented in [Learning parity ledger](video_intelligence_learning_workspace_v1.md). No Analyzer/Dataset sidebar entry, legacy component or API was removed. Retirement still requires route/real-data/write/browser parity, fixture validation of saved-draft continuation (including unavailable source media), and operator backup access with rollback. Uncertain historical/probable relationships remain blocked rather than guessed.

**Next sprint task: Analyzer + Dataset Legacy UI Retirement v1 — Task 3/3.** Perform its parity validation and satisfy outstanding gates before hiding duplicate shells; do not remove storage/execution infrastructure.

## Implemented retirement ledger — 2026-10-11 (Sprint Task 3/3)

This dated addendum supersedes earlier snapshot statements that Analyzer/Dataset remain normal sidebar destinations. Both UI shells are now retired from normal navigation after their [final 44-capability parity ledger](video_intelligence_legacy_ui_retirement_v1.md) passed with zero ordinary BLOCKING capabilities. Video Intelligence: Library, Discover, Review, Compare, Learning. Source primary tabs: Overview, Analyze, Shorts, Learning; contextual Compare/Short Detail keep canonical source routes.

Jobs/runs, catalogs, research queue, SourceIdentity, Dataset Factory and object-store/Azure backup remain separate and unchanged. Existing APIs and deprecated component files remain. Native-ID compatibility links replace history into canonical VI or controlled unresolved states; saved unresolved drafts have their own VI intake route. Operator backup/verify/restore remain available through the existing Dataset CLI, fixture-tested locally. Projects/Editor remain the Create boundary. Full retirement receipt, real data safety, routes and remaining code cleanup are in the linked ledger; previous architecture gates are not replaced by appearance alone.
