# ReferenceDNA + Professional Eligibility + Local Retrieval v1

Implemented 2026-10-13. Baseline: [Master Architecture v2](ideogen_master_architecture_v2.md), [research synthesis](ideogen_research_synthesis_audit_v1.md).

## Ownership and scope

Dataset Factory still owns sources, shorts, examples, append-only reviews and artifact references. This implementation is a read-only projection and reusable library/API. It does **not** inject references into CREATE or change candidate scoring, Retention Planner, variants, Critic, rendering or presentation.

Reuse: existing Reference Shorts mapping, hash-checked cached JSON loader, current append-order Review semantics and native SourceIdentity. No new database, durable collection, embedding/model, crawler or media processing. Existing `reference_edit_profiles` / `editorial_hints` behavior stays unchanged.

## ReferenceDNA contract

`schema_version: reference_dna_v1`. `reference_id` is the native short ID, not a new identity.

| Section | Fields / meaning |
| --- | --- |
| identity | short/source/canonical SourceIdentity/job/creator/style/profile IDs; unknown IDs remain null |
| reference_type | final_only, paired_unverified, paired_verified, generated |
| trust | tier A/C, independently recorded professional provenance, generated flag, alignment state, latest review/ref/count, verified unit and unresolved-gap counts |
| eligibility | separate presentation_reference, selection_reference, retention_reference, motion_reference, broll_reference entries: eligible, allowed_teaching, reasons |
| story | recorded topic, opening type, verified-pair source_story_id, recorded final payoff position |
| edit | verified retained source/output units, verified internal removals, source-order evidence, source/final duration, qualified compression ratio/basis |
| presentation | recorded caption family, headline presence, layout family; no inferred templates or font identities |
| motion | verified/human-reviewed observed event types and event count with explicit sparse-coverage limit |
| broll | verified/human-reviewed insert count/modes; semantic-purpose recorded/unknown |
| provenance | source media/evidence refs, review locator, verification ArtifactRef, projection method, unknown confidence, limitations and observation refs |

No verified source operations: retained/removed lists empty, reorder evidence and compression null. Existing generated source mappings remain inspectable through Reference Shorts, but are not copied into professional operation teaching. A source duration is only exposed for a matching native source record.

Compression is **1 − retained source duration / reviewed source envelope duration**, not the fraction removed from an entire long source. It is available only with complete contiguous final coverage, source order preserved, no unresolved/conflicted gaps, and every internal source gap independently classified `verified_removed_gap`. Unselected source head/tail are never removal labels. Reordered/partial coverage returns null compression.

Unknown stays unknown: absence of verified insert observations is null, not an assertion of zero B-roll. A style setting or planned zoom is not an observed event. Motion/B-roll need timed evidence with `source: human` or explicit `status: verified`; sparse derived candidates remain excluded. Confidence alone does not promote them. A cadence summary counts accepted observations and does not claim dense coverage or audience retention.

## Professional verification overlay

Optional `reference_verification_v1` is an immutable, hash-addressed JSON sidecar referenced through existing ArtifactRefs. It is **not** a new registry collection and no creation/write endpoint is added.

Minimum professional-final attestation:

```json
{
  "schema_version": "reference_verification_v1",
  "short_id": "existing-short-id",
  "final_sha256": "<recorded final media SHA-256>",
  "reviewer": "recorded review actor",
  "created_at": "<recorded timestamp>",
  "evidence_refs": ["<review/evidence reference>"],
  "professional_provenance": {
    "status": "verified",
    "evidence_refs": ["<professional provenance evidence>"]
  }
}
```

A paired attestation additionally records `source_id`, `source_sha256`, `source_identity_id`, `identity_state: verified`, and `verified_retained_units`, each with source/output seconds and evidence refs. Each reviewed range must exactly match an existing accepted KEEP/MOVE mapping, fit source/final bounds and not overlap another reviewed unit. Current canonical SourceIdentity must be supplied and agree with the attestation; missing/probable/unresolved/conflicting identity cannot qualify for Tier A. A hash-valid sidecar is not enough by itself.

The projection finds the sidecar via `provenance.artifact_refs.reference_verification` on a short/latest matching example, or via the latest review's `label.evidence_ref` when that artifact is a verification sidecar. The latter allows appending a new reviewed attestation without rewriting an existing short/source/example, including final-only references. Use the existing artifact storage/cache and append-only HumanLabelRecord path later; this task writes fixtures only.

The cached JSON loader verifies artifact SHA-256 and reads small existing metadata, not video bytes. Attestation media hashes must match the registered source/final ArtifactRefs. This is a reviewed declaration bound to those records, not an automatic claim that an actor is trustworthy. No new user identity/authentication system is introduced. Review history remains independent; revoked approval immediately removes positive eligibility on the next read.

Professional provenance is independent of pairing: a verified professional final-only can remain Tier C and teach presentation. Tier A requires a human-origin final, professional attestation, matching source/final hashes, canonical verified identity and reviewed alignment scope. Human origin alone is not professional provenance. IDEOGEN/Opus/Vizard/Submagic origin or known-generation mapping is generated evidence and cannot become Tier A. There is no creator-wide Tier B aggregation in this slice.

## Operation-specific eligibility

Every positive operation requires the latest explicit Approved judgment, using the existing standalone append-order precedence and embedded-label fallback.

| Operation | Additional required evidence | Excluded teaching |
| --- | --- | --- |
| presentation_reference | registered final media/duration; available presentation fields only | source KEEP/REMOVE/MOVE or compression |
| selection_reference | verified professional pair plus recorded source story ID/evidence refs | guessed stories or generated selection decisions as professional truth |
| retention_reference | verified professional retained units and no unresolved/conflicted gaps; REMOVE only for independently verified internal gaps; MOVE only for reviewed source/output ordering evidence | candidate gaps, inferred editor motives, generated source operations |
| motion_reference | timed verified/human-reviewed final motion observations with evidence | template/config intent, sparse uncertain zoom hypotheses, invented trajectories |
| broll_reference | timed verified/human-reviewed insert observations with evidence | mismatched frames as proof of external footage; invented assets/purpose |

Final-only references cannot qualify for selection/retention or expose source operations. Presentation, motion and B-roll are independently eligible when their own evidence supports them. Generated approved references can teach supported presentation/verified observations, not professional source editing. Unknown selection/edit-specific verdicts are not filled from overall approval.

## Library and API

Library: `dataset_factory.reference_dna`:

- `build_reference_dna(...)`: pure single-record projector; inputs remain unchanged.
- `project_reference_dna(registry, identities=...)`: scans current native records and cached artifacts; canonical identities accept SourceIdentity objects, index dictionaries or Library items. Pass canonical identities to qualify paired scope. Conflicting ownership cannot be guessed.
- `retrieve_references(references, candidate, operation, ...)`: deterministic local retrieval; never called by the current production Retention Planner.

Read-only API:

```text
GET /api/video-intelligence/learning/reference-dna
GET /api/video-intelligence/learning/reference-dna?operation=presentation_reference&topic=vibe%20coding&duration_s=15
```

Response: `reference_dna_projection_v1`, total registered references, five eligibility counts, operation and items. No operation returns compact DNA pages (`offset`, `limit`); an operation returns top eligible retrieval results. Limit 1–20, default 3. Counts describe all inspected references, before retrieval exclusions. The existing canonical source index is required by the API; unreadable evidence fails explicitly with 503. Invalid operation/bounds are rejected by request validation. No UI, polling, external fetch, analysis or write path is attached.

Retrieval uses recorded topic-token Jaccard, exact creator/style/profile matches, recorded opening type and comparable final duration. It returns only positive relevance, with stable ordering by descending score then native reference ID. The relevance score is feature evidence, **not** quality/retention probability. An empty query with no structural/style/duration evidence returns empty, not the first three Approved rows. No new embeddings or vector service.

Each result includes reference ID, operation-specific eligibility/teaching scope, relevance reasons, similarity evidence, trust and warnings. Missing metadata remains unknown. No source speech or timestamp is injected into an unrelated edit.

Holdouts accept explicit lists: `source_ids`, `source_identity_ids`, `job_ids`, `short_ids`, `creator_ids`. API counterparts are repeated `exclude_*` query parameters. These exclude exact IDs only, never title/platform/probable-match normalization. When a requested exclusion dimension is nonempty and that reference's identity metadata is unknown, retrieval excludes it conservatively. Same-source/job/short exclusions are explicit caller policy, not automatically inferred. Evaluation callers must supply their holdouts.

The cached JSON scan is shared with Reference Shorts to avoid repeated artifact hashing within this projection. Existing callers keep their prior behavior.

## Real read-only audit

Current registry: `data/dataset_registry/ideogen_dataset`.

| Inspected references | Presentation | Selection | Retention | Motion | B-roll |
| --- | --- | --- | --- | --- | --- |
| 3 | 1 | 0 | 0 | 0 | 0 |

Approved generated reference: `candidate_fe88cfa188d0_question_recut_416800ccfbd2`.

- Latest review: Approved; 2 recorded judgments remain.
- Origin: IDEOGEN. Known-generation mapping, Tier C, not independently verified professional editing evidence.
- **May teach:** recorded presentation and final duration, with unavailable fields remaining unknown. Caption family is recorded as `minimal`; no headline track recorded.
- **Must not teach:** professional source selection, KEEP/REMOVE/MOVE, source compression, unverified motion or B-roll.
- Its native Dataset SourceIdentity remains distinct from the probable Analyzer counterpart. No identity is merged or promoted.
- Other two references are currently Rejected and excluded from every positive operation.

Example retrieval: candidate topic “Did you create the phrase vibe coding”, duration 15s, operation `presentation_reference` returns the approved generated reference above. Recorded topic Jaccard: 0.75; final-duration similarity: 0.964444; relevance score: 3.482222. Reasons: topic overlap and comparable duration. Warnings explicitly disclose generated mapping, no verified professional paired scope and unverified canonical relationship. Retention retrieval returns no eligible references. Retrieval over the projected three references measured about 0.2ms on this VM; not a large-corpus benchmark.

All 9 current registry JSONL files were SHA-256 checked before/after read-only validation and remained identical. No real attestation, review, example or reference was created. No ASR, source analysis, model, media download or rendering ran.

## Focused validation and limitations

44 focused tests passed: new ReferenceDNA/eligibility/retrieval/API checks, existing Reference Shorts compatibility and two existing approved-profile tests. Coverage includes final-only/professional independence, generated rejection as Tier A, exact paired scope, verified versus unresolved/conflicted gaps, malformed provenance, hash tampering, latest-review revocation, append-only attestation attachment, canonical identity conflict/probable separation, deterministic relevance, source/job/short/creator holdouts, unknown holdout metadata, cache reuse and read-only registry hashes.

No full suite or frontend build: no frontend files changed. The frontend/layout/renderer/selection/planner files remain untouched. Graphify updated through its AST-only command, with no model/API calls; its pre-existing unrelated TSX extraction warning is not addressed here.

Limitations: no verified professional paired reference currently qualifies in the real registry; sparse derived motion/B-roll remain unknown. Verification still needs a human evidence workflow later—no automatic professional attestation. Retrieval is a small lexical/structural baseline, not trained relevance. Eligibility is a reusable foundation; production CREATE still uses its existing approved structural hints until a separate authorized integration task.
