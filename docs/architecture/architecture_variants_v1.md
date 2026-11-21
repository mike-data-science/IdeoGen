# Architecture variants v1

**Decision status: proposed. No implementation changes.** Read the [current audit](current_architecture_audit_v1.md) for repository facts. Costs below are planning estimates, not measured project schedules.

## Shared non-negotiable boundaries

1. Media identity ≠ source identity ≠ source timestamp alignment ≠ regional pixel provenance.
2. Evidence ≠ interpretation ≠ human judgment ≠ execution command.
3. Best Clip selects stories. Retention constructs edits inside selected stories. Neither silently changes the other's objective.
4. `CanonicalEditingTimeline` describes an observed reference. `EditTimeline` commands a new render. No direct conversion of uncertain observations into renderer actions.
5. Reviews append to immutable predictions. Gold/holdout labels never enter candidate generation or planning.
6. A temporal gap may be UNKNOWN; missing sampling does not establish absence.
7. A failure remains addressable by manifest/hash; promotion creates a new pointer, not overwritten history.

## A. Conservative evolution

### Shape

Keep the current Stage runner, collection engine, backend/CLI, pipeline modules, SQLite jobs, DatasetRegistry and renderer. Add a read-only evidence/run manifest builder, explicit coverage metadata, field-level learning eligibility and regression gates. Gradually give existing stage checkpoints stronger input/config/model identities.

```mermaid
flowchart LR
  J[Existing jobs and collection engines] --> S[Existing stages]
  S --> A[Existing checkpoints and CAS artifacts]
  A --> M[Read-only evidence/run manifest]
  M --> V[Canonical projections and System Lab]
  V --> H[Append-only review]
  H --> Q[Eligibility gate]
  Q -. future .-> L[Scoped learning]
```

| Concern | Variant A |
|---|---|
| Core modules | Existing ingest, evidence stages, reverse analysis, canonical projection, review, selection, retention, camera, render |
| Canonical contracts | Preserve all current domain contracts; add common reference/identity envelope only |
| Data/evidence flow | Existing functions; manifest records typed links and unknown gaps after execution |
| State/storage | Job DB remains orchestration; DatasetRegistry/CAS holds durable evidence and labels; static Lab snapshots become derived views |
| Model boundary | Existing wrappers remain; pin exact model/config/input identity when a stage is touched |
| Experiment boundary | Bounded scripts emit a common manifest and explicit promotion result; no service required |
| Human/learning boundary | Separate field-approved projection with source/population exclusion; no broad Editing DNA yet |
| Rendering boundary | Existing `EditTimeline` → FFmpeg/libass untouched |
| Advantages | Lowest behavioral risk; usable from cached data; solves misleading Lab traces quickly |
| Disadvantages | Multiple runners, custom caches and conditional code paths persist; replacement still needs bespoke adapters |
| Migration cost | Low–medium: first manifest/report slice roughly 2–4 engineering days; broader cache adapters incremental |
| Survives | Nearly all working implementation and every saved artifact/review |
| Retire | Claims that file existence means LIVE execution; manually inferred run times; duplicate UI stage order lists as authority |
| New abstractions | RunEvidenceManifest, evidence coverage, field approval scope, promotion record |

Choose A if reliable introspection and safe learning gates are the immediate goal and only a few experiments are run each month.

## B. Modular research architecture

### Shape

A **modular monolith**, not a network of services. Keep existing algorithm implementations and adapt selected boundaries to typed artifacts. A small runner executes one candidate stage or a declared subgraph in an isolated experiment workspace. Models are implementations of a domain stage, not new top-level pipeline concepts.

```mermaid
flowchart TD
  AS[Asset and timebase registry] --> EV[Evidence producers]
  EV --> AR[Immutable typed artifacts]
  AR --> PR[Analysis projections]
  PR --> HR[Review ledger / eligible facts]
  AR --> EX[Isolated experiment runner]
  EX --> BM[Dataset-bound metrics]
  BM --> PG[Explicit promotion decision]
  HR -. future .-> LR[Scoped policy learning]
  AR --> SE[Story selection]
  SE --> RE[Retention construction]
  LR -. optional guidance .-> RE
  RE --> ET[EditTimeline]
  ET --> RR[Existing renderer]
```

| Concern | Variant B |
|---|---|
| Core modules | Asset/timebase, observation producers, source correspondence, temporal projection, validation, selection, construction, execution, experiment registry |
| Canonical contracts | Domain payloads + common envelope: producer identity, inputs, time domain, spatial scope, coverage, uncertainty, blob refs |
| Data/evidence flow | Explicit artifact refs between stages; measured signals and derived assertions remain distinguishable |
| State/storage | Immutable artifact/run manifests in existing object store; append ledger; DB indexes/status are rebuildable views |
| Model boundary | Implementation ID + pinned weights/preprocess/config + declared compatible contracts; stage owns adapters |
| Experiment boundary | Clone input manifest, swap one implementation, freeze rules, run isolated holdout, compare baseline/candidate |
| Human boundary | Reviews target exact prediction and fields; corrected projections retain origin; new IDs require new judgment when meaning changes |
| Learning boundary | ValidatedFact materialization by population/source family; explicit eligibility per operation; never train directly from generic evidence table |
| Rendering boundary | Deterministic edit compilation and existing renderer; experimental outputs cannot enter production without explicit promotion |
| Advantages | Reproducible experiments; tools replaceable; audit-friendly; compatible with sports/long-form packs |
| Disadvantages | Adapter/manifest work; need compatibility tests and disciplined dataset ownership; “universal interface” can become bureaucracy if too broad |
| Migration cost | Medium: one vertical slice 1–2 weeks; staged adoption of high-value boundaries roughly 4–8 weeks, dependent on team and test debt |
| Survives | Current models, source thresholds, ASR cache, render, canonical dimensions, review ledger, UI cursor, Gold evaluation |
| Retire | Artifact-path-dependent identity, mutable stage row as run truth, script-specific experiment semantics, implicit promotion |
| New abstractions | Small stage adapter interface, immutable attempt result, benchmark manifest, typed relationship registry, explicit model registry identity |

Choose B when changing models and explaining failures is recurring work. It provides most platform benefits without distributed operational overhead.

## C. Long-term multimodal platform

### Shape

Asset/event catalog plus domain capability packs and a resource-aware worker plane. Short-form, long-form and sports share media identity, timelines, source correspondence, evidence, evaluation and edit execution. They do not share one enormous universal detector.

- **Control plane:** project/run/dataset/model/promotion manifests, permissions, scheduling.
- **Artifact plane:** immutable media/features/evidence/policies, searchable indexes and retention rules.
- **Compute plane:** CPU, GPU, local laptop and cloud workers with declared capabilities.
- **Domain packs:** dialogue editing; long-form narrative; sports perception/events; creator presentation.
- **Product projections:** FIND, ANALYZE, LEARN, CREATE, PUBLISH, MEASURE, System Lab.

| Concern | Variant C |
|---|---|
| Canonical contracts | B contracts plus asset collections, multiple synchronized timebases, entity tracks, domain event schemas, output delivery receipts |
| Data/evidence flow | Manifest-triggered jobs; event notifications are transport, artifacts remain truth |
| State/storage | Object store for bytes; DB for records/access/status; optional vector/temporal indexes; rebuildable indexes |
| Model boundary | Hardware capability/weight registry; preemption, batching and quotas; sports models separate from speech stack |
| Experiments | Tenant/run isolated workers, benchmark quotas, resource accounting, explicit promotion/rollback |
| Human/learning | Dataset stewardship, adjudication, consent/rights and split manifests; policy registry per population/domain |
| Rendering | Same executable IR with optional validated adapters; preview/final/export separate receipts |
| Advantages | Multi-domain scale, larger media catalogs, compute placement, enterprise traceability |
| Disadvantages | Distributed failures, cost, synchronization, operational/security burden; premature if built now |
| Migration cost | High: multi-month program after B demonstrates bottlenecks; no honest fixed estimate from this audit |
| Survives | B artifacts/contracts; existing implementations behind adapters; renderer/Gold/reviews |
| Retire | Local path as asset identity; implicit shared-GPU ownership; single-process assumptions where measured load requires change |
| New abstractions | Capability packs, asset synchronization graphs, worker leases/resource budgets, access scopes, outcome experiments |

C is a direction, not the next implementation ticket. Do not buy a distributed control plane to fix 19 UNKNOWN provenance cases.

## Recommendation

**Adopt B as the target; implement it through A-sized changes.** Treat C as a contract compatibility check, not a build plan. No replacement of ASR, source matching thresholds, renderer or canonical production projection is warranted by this audit.

Sequence:

1. Make recorded execution versus composite evidence explicit in a read-only manifest.
2. Freeze new provenance query/label coverage with fresh source-grouped holdout.
3. Benchmark one comparator at a time, including cheaper existing methods.
4. Unify review eligibility at field/range level before any broad Editing DNA.
5. Introduce a stage adapter only when a real experiment needs it; generalize after a second implementation uses it.

## Serious what-if analysis

| Option | Benefit | Cost / migration | Principal risk | Experiment required / decision |
|---|---|---|---|---|
| Embedding-first **visual** retrieval | Handles crop/multi-view candidates better than whole-frame hash | One cached source index; local stage adapter | Semantically similar wrong footage; descriptor threshold drift | E3 at fixed false-match operating point. Do not replace ASR-first source identity |
| Fingerprint/local-feature-first | CPU, no new model; easy exact copies | Low; current baseline exists | Low texture/aggressive crop, all-abstain gates | E2 coverage + SIFT/ORB ablation before abandoning |
| Provenance as separate service | Independent scaling and API boundary | High service overhead now | Version/network/state complexity without useful accuracy | Keep a separate **module** first; service only after measured concurrency need |
| Temporal Fusion becomes sole truth | One convenient data model | Would require migrating raw/review histories | Heuristic interpretations overwrite observations | Reject sole-truth design; use pure materialized projection above raw evidence |
| ReferenceDNA becomes materialized views | Clear recomputation/versioned eligibility | Medium adapters; retain legacy contracts | Consumers depend on old field meaning | Shadow equivalence and eligibility tests; recommended |
| Universal EvidenceEvent payload | Easy generic transport/indexing | High conversion/migration | Loses domain units, arrays, uncertainty and negative-search scope | Reject universal payload; adopt common envelope + typed domain payload |
| Learn only from human-confirmed facts | Stronger authority and explainability | Label/scoping work | Sparse biased sample; aggregate approval leaks subfields | E5 explicit field scope. Preserve supported preferences separately; never auto-hard-rule |
| Fully event-driven pipeline | Async work and scale | Queue semantics/idempotency/debugging burden | Duplicate work, races, nondeterministic snapshots | Defer; existing job queue plus immutable manifests sufficient |
| Immutable content-addressed stage outputs | Reuse, rollback, honest lineage | Medium; object store already exists | Unbounded retention; hashes omit model/preprocess semantics | E1 identity conformance; recommended incremental adoption |
| Worker-based local models | Resource isolation/reuse | Moderate adapter/lease work | T4 contention and worker version mismatch | Profile simultaneous model peaks first; do not change Laptop Worker now |
| One giant multimodal/VLM analyzer | Broad apparent capability | High runtime and opaque behavior | Expensive uncertain labels with weak provenance | Reject critical-path replacement; optional unique-asset enrichment only |
| Shared short/long/sports semantics | Reuse indexing and timeline infrastructure | Domain-specific schemas/labels required | Sports time/game state cannot be reduced to podcast stories | Keep base envelopes; add domain event contracts later |

## What survives unchanged

Raw evidence and review IDs; source thresholds and EXACT protection; narrative KEEP/REMOVE/MOVE; canonical v1.1 production safety; failed experiments; ASR/audio caches; Best Clip/Retention separation; `EditTimeline`; FFmpeg/libass/caption assets; existing Graphify navigation; System Lab visual shell/shared cursor. Presentation redesign is not part of the architecture correction.
