# Video Intelligence Review + Compare convergence v1

**2026-10-09 · Audit and proposed architecture only.** No behavior, records, jobs, media, or routes changed. Dataset Factory remains durable learning infrastructure; Video Intelligence becomes its user-facing Review and Compare surface. Existing Dataset and Analyzer remain available until parity is proven.

## 1. Current implementation and contracts

### Review inventory

| Capability / location | Actual behavior | Disposition |
|---|---|---|
| [DatasetExplorer](../app/src/components/DatasetExplorer.tsx) | Local sections `overview`, `collections`, `review`, `comparisons`, `backups`; `App` selects the Dataset view. These are component state, not independently reloadable section routes. | REPLACE navigation; retain compatibility entry. |
| [ReviewQueue](../app/src/components/dataset/ReviewQueue.tsx) | Fetches all registered shorts through `GET /api/dataset/review-queue`. Default Pending means `unreviewed`; other filters are Needs fix, High-confidence unreviewed, All. High confidence is alignment confidence ≥ .75, not editing quality. | MERGE into unified queue; KEEP confidence as optional evidence filter, never a quality priority. |
| [review_queue / _short_view](../backend/dataset_api.py) | Queue includes every registry ShortRecord, regardless of origin, example, mapping, or media availability. Server orders Needs fix, Unreviewed, Approved, Rejected, then decreasing duration. URL-only batch drafts not registered as ShortRecords are absent. | KEEP coverage; REPLACE product ordering with actionability/recency and deterministic fallback. |
| Quick Approve | Immediately appends `approved`; unless that row is already selected for expanded review, sends no reason/note. | KEEP explicit approve action; REPLACE weak feedback/default choice, prevent duplicate submissions. |
| Needs fix / Reject | Opens inline verdict, one reason selector and optional note. Only Append review saves. After save, reloads queue and clears the form. Needs fix remains in its filter; approved/rejected leave Pending. No editor handoff, revision request, or deletion. | KEEP verdicts; MERGE into integrated controls; REPLACE dead-end workflow. |
| [EvidenceWorkspace](../app/src/components/dataset/EvidenceWorkspace.tsx) Review | Same append endpoint, one reason and note; updates its displayed current status. Review form initially defaults to approved. Does not expose full history. | MERGE into Reference Short Detail; DEPRECATE duplicate evidence shell after parity. |
| `POST /api/dataset/reviews` | `ReviewInput`: short_id, status, reason_tags[], issues[], note. Creates `HumanLabelRecord` with UUID label_id; label has timestamp, null evidence_ref. No automatic example, preference, performance, repair, publish, or render. | KEEP storage/write ownership. |
| [HumanLabel / HumanLabelRecord](../pipeline/ideogen_pipeline/dataset_factory/contracts.py) | Verdicts exactly `approved`, `needs_fix`, `rejected`; note optional; multiple tags supported even though Review UI selects only one. Issues support category, severity and nonnegative short timestamp. No reviewer ID or consensus rule. | KEEP contract; UNKNOWN multi-reviewer authority. |
| [DatasetRegistry.append](../pipeline/ideogen_pipeline/dataset_factory/registry.py) | Locked, flushed, append-only JSONL; validates type, unique record ID and referenced short. A second verdict with another ID is allowed. No update/delete-review endpoint. No request-idempotency contract. | KEEP immutability; future write adapter needs duplicate-submit protection. |
| Current verdict projection | `_short_view`: last standalone label **in registry append order**, else last embedded label in latest example, else `unreviewed`. Examples are selected by current read order. Not sorted by label timestamp. `/home` uses the same standalone-label precedence. Latest verdict replaces the displayed state, not historical evidence. | KEEP precedence initially; MERGE centrally to stop drift. |

Files: `human_labels_v1.jsonl`, `training_examples_v1.jsonl` (optional embedded labels), `shorts_v1.jsonl`. A review packet's `pending_review` is not a HumanLabel verdict. Cached packet status must not override a later stored judgment.

**Real registry inspection:** 3 shorts, 5 standalone labels, 1 preference, 0 performance records, 0 human-edit logs; the example has no embedded labels. Baseline has needs_fix then rejected; repaired recut has two approved labels; diagnostic recut has rejected. Current states are therefore rejected / approved / rejected, with no pending or current needs-fix short. Earlier needs-fix evidence must remain accessible.

### Compare inventory

| Capability / location | Actual behavior | Disposition |
|---|---|---|
| [Comparison](../app/src/components/dataset/Comparison.tsx) | Collection/source-scoped A/B selectors, two independent video players, evidence table, preference controls. Fetches short, alignment and DNA for both selected IDs. Unknown story IDs permit comparison; different known story IDs do not. | MERGE data, REPLACE shell with source-aware layered layout. |
| `POST /api/dataset/preferences` | Rejects different Dataset source IDs; rejects differing story IDs when both known from examples. Same-short comparison rejected by Preference contract. Appends UUID record with `source=dataset_explorer_human`, no evidence refs supplied by UI. | KEEP safeguards; future adapter must retain truthful provenance. |
| [Preference](../pipeline/ideogen_pipeline/dataset_factory/contracts.py) | `preference_id`, short_a_id, short_b_id, outcome, reason_tags[], evidence_refs[], created_at, provenance. Outcomes exactly `A>B`, `B>A`, `tie`, `reject_both`. No preference note field, reviewer identity, edit, or supersession API. | KEEP immutable observations; UNKNOWN adjudication of contradictory pairs. |
| Registry enforcement | Generic append checks preference short references, but same-source/story checks live in the Dataset API, not generic registry validation. Repeated same-pair decisions with new IDs are allowed. | KEEP API guards in every future write path; do not bypass them. |
| Comparison reasons | Multi-select subset shared with Review UI. No dimension-specific winner or strength is stored. A better + `better_framing` is a global preference with a reason, not a separately scored framing vote. | KEEP meaning; REPLACE tag organization. |
| Performance | Raw views and current review appear alongside evidence rows; neither determines the saved preference or a computed quality score. Known DNA empty arrays are rendered as zero counts; absent alignment can appear as 0 retained spans. | KEEP raw observations; REPLACE mixed table/false-zero presentation. |
| History | Saving appends and announces preservation of previous preferences. Current Compare does not list/edit prior preferences. Evidence fetch is all-or-nothing per pair through Promise.all. | MERGE history; REPLACE failure coupling with independent resource states. |

### Vocabulary to retain

Backend reason tags (complete current vocabulary):

- Hook/context: `stronger_hook`, `weaker_hook`, `clearer_opening`, `misleading_hook`, `less_setup`, `too_much_setup`, `missing_context`, `better_context`.
- Story/ending: `better_payoff`, `weak_payoff`, `better_ending`, `abrupt_ending`, `semantic_jump`.
- Pacing/cuts: `better_pacing`, `too_slow`, `over_cut`, `under_cut`, `natural_join`, `bad_join`.
- Visual: `better_framing`, `subject_out_of_frame`, `better_visual_rhythm`, `unnecessary_zoom`, `bad_visual_join`.
- Captions: `accurate_captions`, `caption_error`, `better_caption_style`, `distracting_captions`.
- Audio: `natural_audio`, `bad_audio_join`.

Current [frontend reasonTags](../app/src/components/dataset/types.ts) exposes only 14 of these: stronger_hook, weaker_hook, less_setup, better_context, better_payoff, better_ending, better_pacing, natural_join, better_framing, better_visual_rhythm, accurate_captions, better_caption_style, natural_audio, bad_audio_join.

Issue categories are exactly `story`, `opening`, `semantic_join`, `audio_join`, `captions`, `framing`, `visual_join`, `ending`, `other`; severity may be minor/major/blocking or absent. Product labels map Hook→opening, Context→story, Cuts→semantic_join, Visuals→visual_join, Audio→audio_join. A generic cut/audio concern must not be relabeled as a join defect without that evidence; use other + note when necessary. Motion graphics can be a future dimension but has no dedicated current reason tag. Do not send invented enums; optional detail belongs in a review note until a versioned contract is agreed.

## 2. Target information architecture and ownership

Top-level **Video Intelligence: Library · Analyze · Review · Compare · Learning**. Review is a cross-source work queue; Compare starts by choosing a source/pair. Source Workspace retains **Overview · Analyze · Shorts · Learning**. Source-scoped Review and Compare are contextual modes entered from Shorts or Reference Short Detail, not two more permanent primary tabs.

```text
Source Identity Bridge ── legitimate source/short membership
          │
          ├─ Video Intelligence projections (read-only)
          │    Review: current verdict + history + eligibility
          │    Compare: pair eligibility + cached evidence + raw performance
          │
          └─ Dataset Factory write adapters
               HumanLabelRecord / Preference / PerformanceRecord / HumanEditLog
               immutable ShortRecord / TrainingExample built through explicit imports
```

Existing IDs remain canonical within their subsystem. No metadata-title matching, probable-identity traversal, bulk record rewrite, or copying the registry into a second store. Evidence availability, identity confidence, workspace archive state and human review state remain independent.

Review registered generated, human and competitor shorts equally. A generated output without a Dataset ShortRecord can be inspected but is **registration_required**, not silently imported by opening Review. Metadata-only or missing-media shorts remain discoverable; final-edit judgment is unavailable without playback, while narrowly scoped recorded-evidence feedback may still be possible. A Library archive hides discovery, not review history; default queue uses active sources with a compact include-archived scope option. Direct links still resolve.

## 3. Product review state model

Proposed `ReviewProjection v1` (not implemented): short_id, identity_id if resolved, current_state, current_label_id, history, history_count, origin of current label (standalone/embedded), resolution warning, write eligibility, evidence state, learning availability, timestamps. History entries preserve original label_id and evidence_ref where present; embedded labels use example_id + array position as a locator, never a fabricated label ID. Current Reference Short Detail returns label payloads without label IDs; the new projection must expose their existing IDs.

| Product state | Projection | After judgment / next action |
|---|---|---|
| UNREVIEWED | No valid stored judgment, only when registry/history read succeeds. | Inspect → choose a verdict explicitly. No preselected approval. |
| APPROVED | Last standalone appended label is approved; embedded fallback only if none. | Leave default action queue; show accepted verdict, View history / Review next / Compare. Not automatic publication or training-example creation. |
| NEEDS_FIX | Same precedence, verdict needs_fix. | Remain in attention queue; show issues/note and Request correction handoff when supported. Keep original media immutable. |
| REJECTED | Same precedence, verdict rejected. | Leave default action queue; keep visible in All/Learning/history as an explicit negative observation. No deletion or auto-rejection of related versions. |

Transitions: UNREVIEWED → any verdict; any existing verdict → any new verdict by appending a new label. Re-review may reaffirm the same verdict. No erasure of earlier labels. Default queue contains UNREVIEWED and NEEDS_FIX, with filters to separate them; approval/rejection feedback must explain why the item left the queue.

Retain append order as the initial current-state rule, not timestamp sorting: imported earlier judgments appended later currently become current. Show created_at separately and flag ambiguous import chronology. Historical disagreement is not automatically an identity conflict or consensus failure. Failed/corrupt reads produce an independent unknown/unavailable projection warning and disable writes; they must not manufacture UNREVIEWED. Multiple reviewers are not attributable today. Future actor/authority and adjudication require a versioned contract; no majority voting or last-timestamp guess now.

**SUPERSEDED:** optional revision-lineage badge only after an explicit accepted successor exists. It must not become a fourth stored HumanLabel verdict or silently replace the original APPROVED/NEEDS_FIX/REJECTED state.

Approval is human acceptance of the reviewed version/scope, not proof of alignment correctness. Strong training eligibility separately requires valid source membership, sufficient evidence and supported target labels. Known generation remains known generation, not independent verification. Rejected remains useful negative data with scope/reasons; it is not a universal negative label for every semantic unit.

## 4. Needs Fix and immutable correction workflow

```text
Inspect short → Needs Fix + issues/timestamps/tags/note → append HumanLabelRecord
  → explicit Request correction (future; no automatic generation)
  → existing Create/Edit handoff when a real editable plan/project exists
  → save final plan + human operation deltas
  → register changed output as new immutable short
  → compare original/corrected → independently review corrected short
```

If no editable plan exists (e.g. imported competitor short), show a future Create derived edit option requiring explicit source/plan construction. Do not imply an Editor link already exists. Failed/unfinished correction leaves the original NEEDS_FIX and request visible; merely producing a successor does not approve it or resolve the request.

Contracts to reuse versus add later:

| Requested concept | Existing equivalent / future gap |
|---|---|
| review_id | Reuse `HumanLabelRecord.label_id`; do not create another review ID for the same judgment. |
| human_requested_changes | Reuse HumanLabel `issues`, `reason_tags`, `note`; preserve their original values. |
| revision_reason | Reference the label/note; no duplicate semantic rewrite. |
| edit_timeline_id | Prefer existing `ArtifactRef` to timeline (`provenance.artifact_refs.timeline`), hash/logical URI; retain native timeline ID only when recorded. |
| generation/config provenance | Existing ShortRecord/TrainingExample `provenance`; reference actual config/plan artifacts, not invented defaults. |
| AI plan → human operations → final plan | Existing `HumanEditLog.ai_plan`, `.operations`, `.final_plan`, `.edit_log_id`, `.short_id`, `.provenance`; operation before/after and reason tags already exist. |
| parent_short_id / derived_short_id | No first-class lineage contract exists. Propose separate append-only RevisionLink v1: parent, derived, label_id, edit_log_id if present, timeline/config refs, created_at and provenance. Validate same source and explicit parent; do not add positional guesses to old records. |
| request lifecycle | Separate future CorrectionRequest references label_id; pending/in_progress/resolved/cancelled are workflow states, not HumanLabel verdicts. Accepted reviewed successor closes the request explicitly. |

No output work in this audit. Changed bytes need a new hash and short record; an identical-media resave is not a new short because registry rejects duplicate media hashes. Presentation-only corrections must retain semantic equivalence provenance. Speech/edit changes must record their actual deltas. These are future validation gates, not inferred facts.

## 5. Compare: source-aware, three separate layers

**Eligibility:** distinct registered shorts with the same Dataset source_id; reject different known story IDs. Unknown story allows manual scoped comparison with a warning, not invented same-story verification. A verified bridge identity spanning different Dataset source IDs does not bypass the current write API's same-source guard; block saving until an explicit supported contract exists. Probable identity never auto-enables a source-wide pair. Unavailable mapping does not prevent visual/audio preference if both media exist, but disables mapped evidence claims. Missing media cannot support a full-edit verdict.

| Layer | Visible content | Must not imply |
|---|---|---|
| Observed evidence | Cached retained spans, explicitly verified gaps, known-generation operations, captions/framing/audio with method/confidence/unknown state. | Candidate gap = removal; known generation = verified alignment; missing = zero; two stored cuts = every perceived cut detected. |
| Human judgment | A better / B better / Tie, optional supported reason tags and prior decisions. | Objective ranking, per-dimension numeric score, preference derived from evidence counts. |
| Performance context | Views, engagement counts, platform, collected_at, age/followers/retention where recorded; collapsed by default. | More views = better edit or ground-truth winner. Different posting/creator/age context matters. |

Simple decision controls start unselected: **A better · B better · Tie · Cannot compare**. `Cannot compare` means abstain: save no Preference and explain why. Existing `reject_both` remains an explicit advanced **Neither acceptable** outcome; it is not abstention and does not create two rejection labels. Outcome persistence remains A>B/B>A/tie/reject_both. A future stored abstention/note would require a new contract; do not overload tie or reject_both.

Second layer: grouped Why controls (Hook, Context/Story, Payoff/Ending, Pacing/Cuts, Framing/Visual rhythm, Captions, Audio), using supported tags only. Notes cannot currently be written on Preference. Third layer: expand one evidence-difference category, shared source timeline and mapping provenance. Motion graphics appears only if recorded evidence exists; no invented enum/label. Human preference history is append-only and may disagree; do not select a latest record as universal winner or create a quality score. Performance remains separate training context.

## 6. Learning action mapping

| Action | Actual / proposed durable output | Not automatic |
|---|---|---|
| Approve / Needs Fix / Reject | Existing HumanLabelRecord in human_labels_v1.jsonl. | TrainingExample, preference, performance, plan change, publish/render. |
| Re-review | Another HumanLabelRecord; history retained. | Editing/removal of prior review. |
| A better / B better / Tie / Neither acceptable | Existing Preference in preferences_v1.jsonl. | HumanLabels for either short; numeric ranking. |
| Cannot compare | Nothing under current contracts. Optional UI explanation only. | Fake tie, rejection, negative training example. |
| Request correction | Future request linked to label; existing label remains. | Editor launch/render merely because Needs Fix was chosen. |
| Save human edits | HumanEditLog when actual AI/final plans and operations exist; future explicit lineage record. | Mutating the old short/example. |
| Register corrected output | ShortRecord through explicit supported ingest, plus source/plan provenance. | Approval or example creation. |
| Explicit build/import evidence | TrainingExample through existing import/build path, with unknowns/abstentions. | Strong labels from unverified gaps. |
| Collect posted metrics | PerformanceRecord with raw values and collected_at. | Preference or final quality score. |
| Inspect, seek, choose tabs | Nothing. | Record writes or analysis. |

Existing [build_batch](../pipeline/ideogen_pipeline/dataset_factory/batches.py) registers local shorts/performance and builds examples, potentially running Reverse Edit when missing. Existing [importers](../pipeline/ideogen_pipeline/dataset_factory/importers.py) can import labels from packets/decisions into examples. Review/Compare must never call build to manufacture eligibility. Latest standalone labels should be joined to examples in export projections, not copied into immutable examples on every review. Backups/splits/export readiness remain infrastructure concerns.

## 7. Exact insertion points and proposed routes

Reuse [Source Workspace](../app/src/components/VideoIntelligenceSource.tsx): parent owns source state, four cached evidence resources, reference overlay and per-short detail cache. [Short Detail](../app/src/components/VideoIntelligenceShortDetail.tsx) already has Story/Edit/Visual/Captions/Audio/Review tabs, independent players and one source-centric timeline. Current Review is read-only history. [ReferenceShortActions](../app/src/components/VideoIntelligenceReferenceShort.tsx) Compare/Review destination buttons are currently disabled.

**Future route proposal, not current routes:**

- `#video-intelligence/review` — unified queue, optional source filter.
- `#video-intelligence/compare` — choose source/pair, then source-scoped route.
- `#video-intelligence/source/{identity}/short/{short}/review` — same Source Workspace, detail Review tab selected.
- `#video-intelligence/source/{identity}/compare?shortA={id}&shortB={id}` — same source, pair mode.

Keep existing source/analyze URLs; extend [route parser](../app/src/components/videoIntelligenceRoute.ts) explicitly, with encoded IDs, membership validation and deterministic reload. Current parser supports only library/source/analyze; current detail uses `history.state.viReferenceDetail`, not a shareable short URL. Preserve return origin, primary/evidence tab, selected span, playhead, timeline window and scroll/focus. Only restore player positions, never autoplay.

Projections should return compact queue/pair metadata and record IDs. Reuse overlay/detail caches keyed by identity+short, and source evidence keyed by identity. Compare loads only two selected short resources. Playback, zoom, seeking and tabs never fetch; successful label/preference writes invalidate only affected review/preference projections. No global index rebuild, ASR, detector, alignment, or render calls. Separate unavailable/error from empty evidence. Generated references lacking Dataset registration expose the write gate honestly.

## 8. Wireframe-level UX

Design guidance applied: frontend-design (task-specific workstation hierarchy), implement-apple-web-ui (native controls/focus/progressive disclosure), ui-ux-pro-max (accessible density, navigation, feedback). Existing neutral IDEOGEN tokens remain; no new palette or decorative dashboard.

```text
REVIEW                                      [All sources] [Attention] [Search]
Thumbnail  Short title · Source title
           Origin · Duration · Evidence state · Current verdict
           Example / preference availability · unresolved evidence count
           Updated / version when known                [Inspect] [Review]

Selected review: existing short/source players → existing source timeline
Review tab: [Approve] [Needs Fix] [Reject] (none preselected)
           issues + supported reasons + optional note → [Save judgment]
           Saved: Needs Fix · [Request correction when supported] [Review next]
           History ▸ (append-only, timestamps and provenance)
```

Queue rows do not require media mapping to exist; show limitations, not technical IDs or scores. No confidence-as-quality priority. Use compact paging and defer videos until inspection. Explain queue exit after approval/rejection. Missing prerequisites show why correction/review actions are disabled.

```text
COMPARE · Source title                           [A selector] [B selector]
Short A video                              Short B video
Origin · duration · evidence               Origin · duration · evidence
Shared source timeline: A retained / B retained + distinct gap states
[A better] [B better] [Tie] [Cannot compare]       [Neither acceptable ▸]
Why ▸ grouped supported tags                 [Save preference]
Evidence differences ▸ choose one category
Performance context ▸ raw metrics + collection time, never a winner badge
Prior preferences ▸
```

Desktop players share a bounded ~240–300px viewer zone; one evidence inspector below, not two stacked full workspaces. Medium widths stack viewers without duplicating controls; decision buttons wrap with readable labels. Keyboard access, visible focus, ≥44px touch targets, text + line-style semantics and status announcements. Saving disables duplicate submission and preserves failed form input. No hover-only essential actions. Current source header is reused once.

## 9. Old Dataset deprecation matrix

**No Dataset sidebar/section removal is ready in this audit.** Retirement requires both read and write parity, deep-link/back behavior, scope/availability semantics and durable recovery checks.

| Old capability | Current Video Intelligence equivalent | Missing / migration required | Ready to remove? |
|---|---|---|---|
| Overview | Library + Source Overview + Learning counts | Cross-source workflow coverage/readiness; move backup health out of primary navigation. | No |
| Collections | Source Library + source Shorts | Named grouping, drafts, origin/performance filters, import status; retain manifests as ingestion batches. | No |
| Collection detail | Source Workspace + Reference Short Detail | Complete batch status, add-shorts, performance details, writable review and pair selection. | No |
| New Collection | URL-first Add Source | Many-short URL acquisition, source association and alignment jobs. | No |
| Review | Read-only detail Review tab | Unified queue/current state/history IDs, append controls, Needs Fix next step. | No |
| Compare | Overlay/mappings + detail players | Two-short pair projection, eligibility, decision writes/history. | No |
| Human labels | Detail shows existing labels | Central verdict projection, stable label IDs, full supported tags/issues, append UI. | No |
| Preferences | Learning/overlay availability/count | Pair/history presentation and append flow. | No |
| Performance | Learning availability/count | Raw per-short metrics, collection dates/context and explicit collection/edit path. | No |
| Backups | Infrastructure/restore tooling; no primary VI tab | Move UI to Settings → Data / operator system health, retain enablement/auth boundary and restore semantics. | No; move UI only after replacement is accessible. |
| Short detail | Unified Reference Short Detail | Review writes, performance/history ergonomics, remaining legacy evidence coverage. | No |
| Source-short alignment | Source timeline overlay/detail | Preserve all abstentions/gap classifications, registration/drafts and explicit build progress; no inference. | No |

Eventually retire Dataset-specific Overview/Collections/New Collection/Review/Compare/Short-detail shells and redundant sidebar entry; keep canonical records, registry, importers, batch analysis, write endpoints (compatibility), backup tooling and URLs/adapters until callers migrate. Do not migrate Analyzer, normal Editor/Projects, scoring/rendering, or unrelated navigation in this sequence.

## 10. New Collection → URL-first source/reference intake

Current [CollectionWizard](../app/src/components/dataset/CollectionWizard.tsx) requires collection name and source title; existing Dataset source or local source upload, source URL **reference only**. Shorts are primarily uploads/drop, with manual origin/platform/performance metadata; URL-only drafts are accepted into batch manifests but await local media. Bulk API limit 200 is a request safety limit, not a portfolio target. Wizard starts build only when source and at least one local short exist; build options include generate_asr/local_visual, vocal isolation false. Do not carry these automatic analysis side effects into a simple Add action.

Future placement:

1. **Library → Add Source:** reuse current URL-first acquisition, metadata/download/probe/hash, secondary upload; optional explicit Analyze. No project/clips.
2. **Source → Shorts → Add reference shorts:** multiline many URLs, platform detection per item, metadata, origin if known, best-effort preview, independent download states. Upload secondary. No required collection title; optional research grouping.
3. Attach references to selected source as a declared association; independently verified source match is separate. No title-based match or probable-source merge. Failed/unmatched items stay pending and excluded from strong training labels.
4. Explicit **Analyze/alignment** action reuses existing batch/Reverse Edit implementation and source caches. A finished generated short can import its known EditTimeline mapping without pretending Reverse Edit verified it.
5. Store acquisition, media, raw metrics and immutable evidence via existing records/ArtifactRefs; expose metadata-only drafts as such, not fake hash-backed ShortRecords. Source Identity Bridge links Library and Dataset source records explicitly.

YouTube/TikTok/Instagram URLs are product intent, not guaranteed platform support. Reuse the current acquisition adapter's actual capability/auth/error behavior; no browser-cookie extraction or new downloader. Dynamic numbers of sources, shorts and variants; never pad to a fixed count. “Collection” becomes an optional source/reference grouping and ingestion-batch concept, not a mandatory separate product.

## 11. Narrow migration sequence and acceptance gates

1. **Video Intelligence Review Projection v1** — read-only current-state/history/eligibility API over existing labels and legitimate short membership. Test precedence, embedded fallback, unknown reads, archived scope, origins and registration gates; no writes/UI convergence yet.
2. **Unified Review Queue v1** — compact read-only queue and inspect handoff; attention/all/state filters, source context, reload/back behavior, honest media/evidence gates.
3. **Integrated Short Review v1** — reuse Dataset append semantics, all supported tags/issues, explicit saved-state next actions/history; refresh only review projections. Define correction request handoff contract; do not auto-render or build examples.
4. **Compare Projection v1** — read-only pair eligibility, shared mapping/differences, prior preferences and separate raw performance; preserve unknown states and same-source/story API restrictions.
5. **Unified Compare v1** — bounded dual viewer, shared source timeline, layered judgment, existing preference writes; abstention creates no preference. Optional correction lineage is separately gated, not fabricated to complete this UI.
6. **URL-first Reference Intake v1** — reuse acquisition, pending drafts, per-item errors and explicit alignment/build; source identity links verified conservatively, uploads secondary.
7. **Dataset parity and deprecation audit** — prove all matrix rows against fixtures/real sources, including raw metrics, batch status, history and operator backup access. Validate immutable lineage/correction support separately. Remove old UI only once reachable replacements preserve behavior; keep compatibility APIs/storage.

## 12. Unresolved decisions / release blockers

- Reviewer identity, authority, import chronology and multi-reviewer adjudication; current data cannot prove consensus.
- Durable correction-request/lineage storage, request resolution and actual Editor handoff for imported shorts without editable plans.
- Registration policy for generated outputs outside Dataset, shared source identity across different Dataset source IDs, and safe write eligibility.
- Preference-note / persisted abstention / motion-graphics reason extensions; none exist now.
- Write idempotency and provenance from new VI writers: do not falsely stamp dataset_explorer_human or erase evidence_refs.
- Required judgment scope when media/alignment is missing; final-edit approval must not silently stand for evidence validation.
- Named collection/group migration and unregistered URL-only draft visibility; no destructive import or ID rewrite.
- Performance collection/manual correction surface and operator-only backup access; no scoring formula chosen.

## 13. Audit validation

Source files, callable endpoint decorators and contracts above were inspected directly. Existing graph was unnecessary for these narrow traces and was not regenerated. Validation completed: all 16 local file references resolve; all 321 inspected code/registry files match their pre-document hashes; git-status delta contains only this new document. No frontend/backend implementation, schema or record mutation, tests/build, download, analysis, model, or render execution occurred. No staging or commit.

**Exact next task: Video Intelligence Review Projection v1. Do not implement later sequence steps in that task.**

## Implemented Learning convergence ledger (2026-10-10)

Review Projection, canonical source/short routes, integrated short review, Compare Projection and Repair Lineage are implemented by intervening slices. [Learning Workspace v1](video_intelligence_learning_workspace_v1.md) now adds global/source learning projections over their existing records; the original audit inventories above describe the audit-time UI rather than the current implementation.

- Source Learning exposes latest human judgment, full projected history, issue categories/severity/timestamps, reason tags and unchanged notes. It opens canonical Short Detail Review; no second writer or review storage exists.
- Successful explicit review/preference writes invalidate source Learning counts/history. Passive playback, tab switches and seeking never write or initiate polling.
- Latest appended pair is highlighted separately from immutable prior preferences. Same-source/story validation and Cannot Compare=no write remain in the existing Compare path.
- Needs Fix exposes correction needed; explicit Repair Request and version lineage live in existing Short Detail. It never creates a successor or changes media automatically.
- Raw performance is readable in source/global Learning drill-downs and Short Detail Performance, separate from evidence and human preference. Missing metrics remain unknown.
- Reference URL intake and uploads use existing Dataset builders; registered examples, cached mappings, uncertain gaps and historical records remain canonical. Pending draft continuation validates source context instead of guessing an identity.
- Backup protection visibility is available in Dataset Health; cloud operations remain in existing tooling. Parity/retirement must prove an accessible operator destination rather than silently dropping backup controls.

The detailed REPLACED / INFRASTRUCTURE ONLY capability ledger and real-data receipt are in the Learning document. Legacy Dataset/Analyzer UI and APIs still exist. Next task is **Analyzer + Dataset Legacy UI Retirement v1** (Task 3/3), with explicit browser/data/route/backup gates; no retirement is authorized by a status label alone.

## Dataset UI retirement validation — 2026-10-11 (Sprint Task 3/3)

The prior audit and Task 2 snapshot remain historical inventories. [Final ledger](video_intelligence_legacy_ui_retirement_v1.md) validates one canonical VI Review, source-aware Compare and Short Detail, Learning histories/examples/performance/intake, unresolved saved drafts and operator durability access. Normal Dataset navigation/App mounting is retired; native short/source/batch/pair links redirect safely, with controlled unresolved/context mismatch instead of guessed identity.

Human labels, preference pairs and repair lineage remain append-only in Dataset Factory. Needs Fix does not automatically edit media or create a repair request; Cannot Compare remains no write. Performance stays context, never a quality score. No records were migrated or real judgments written. Dataset APIs/storage/backup remain; normal retirement does not authorize their deletion.
