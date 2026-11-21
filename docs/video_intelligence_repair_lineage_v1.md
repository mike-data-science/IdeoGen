# Video Intelligence Repair Lineage Contract v1

Dataset Factory owns immutable repair evidence. Video Intelligence projects it. No existing short, review, preference, example or editing plan is rewritten.

## Durable contract

`repair_requests_v1.jsonl` is a DatasetRegistry collection of typed `RepairRequest` records (`schema_version: repair_request_v1`). One logical `repair_request_id` has append-only full-record revisions, each with its own `repair_record_id`, monotonic `revision`, `previous_record_id` and UTC `created_at`.

Immutable intent fields:

- `source_identity`: exact Source Identity Bridge ID; probable counterparts stay separate.
- `source_id`: native Dataset source ID for validating both shorts.
- `parent_short_id`, `triggering_review_id`.
- `requested_changes`: nonempty unique `RepairChange` dimensions, optional per-dimension note.
- `reason_tags`: existing Dataset `REASON_TAGS` only; optional overall `note`.
- `evidence_refs`: existing hash-addressed `ArtifactRef` contracts.
- `provenance`: existing convention, e.g. `source: video_intelligence_human`. No new account/user identity system.

Supported dimensions: story, hook, setup, ending, pacing, cut, join, framing, caption_text, caption_style, audio, visual, other. Other requires a meaningful note. These describe **requested** changes; they do not assert that anything changed.

Terminal successor fields: `successor_short_id`, `lineage_root_short_id`, positive `lineage_depth`, optional `edit_log_id` referencing an existing `HumanEditLog`. These fields stay null until a successor is registered. ShortRecord itself retains its existing immutable schema; its explicit parent relationship is discoverable from this durable edge, never inferred from filenames or dates.

Standalone triggers use existing `HumanLabelRecord.label_id`. Older embedded labels use a precise locator `embedded:{example_id}:human_labels:{position}`; this locates existing immutable evidence without fabricating a label record. The trigger must resolve uniquely to a Needs Fix judgment on this parent/native source. Historical Needs Fix evidence remains valid even if a later review differs. The UI offers creation only for a current Needs Fix judgment.

## Status and lineage

```mermaid
stateDiagram-v2
    [*] --> requested: explicit human action
    requested --> fulfilled: register existing immutable successor
    requested --> cancelled: explicit cancellation
```

No `in_progress` state is needed before an editing workflow exists. Terminal records cannot be rewritten or transitioned again. Changed repair intent requires a new request.

**Fulfilled means a successor was registered.** It does not mean the requested changes were verified, the successor was approved, or the Needs Fix judgment was resolved. Reviews and preferences remain independent.

One successor has one direct parent. One request registers at most one successor. A parent can branch through multiple separate requests. A successor must be registered, different from its parent, have different media bytes/hash and the same native Dataset source. The exact request SourceIdentity must also match the caller's context. Similar titles/platform IDs do not qualify.

Cycle checks follow explicit ancestry. Root/depth are derived and validated on append, with depth bounded by the available registered shorts, not an arbitrary portfolio count. A short with existing outgoing repair history cannot be retroactively attached under a new parent, because that would invalidate already recorded root/depth. Register the lineage edge before requesting the next repair.

DatasetRegistry validates transitions and edges under its existing collection-file lock, then flushes/fsyncs the appended record. It rejects silent successor replacement, multiple direct parents, changed intent and invalid revisions. Request creation is idempotent for the same request ID plus intent; conflicting reuse is rejected. Terminal registration/cancellation retries are idempotent for the same result.

## APIs and library functions

- `GET /api/video-intelligence/library/{identity}/reference-shorts/{short}/lineage`: registered native-source membership required; returns root, parent, children, depth, incoming/outgoing requests, revision histories and triggering reviews. No relationship returns `lineage: null`, not an invented version chain. Current review status/options are projected from the existing Review Projection.
- `POST /api/video-intelligence/library/{identity}/reference-shorts/{short}/repair-requests`: explicit intent only, client request ID, triggering review, dimensions, supported tags and note. Appends revision zero; does not create media, a job, project or editing plan.
- `dataset_factory.repair.register_successor(registry, request_id, successor_id, source_identity=..., edit_log_id=...)`: library-level integration for the future editor. All registration validation was exercised using fixtures; no real successor was created.
- `cancel_request`: library-level cancellation, append-only.

Generated job-only shorts without a registered Dataset ShortRecord currently have no durable repair identity and receive a controlled unavailable response. They must be registered through existing Dataset contracts before creating repair evidence. Archived native sources remain directly addressable; archiving does not remove lineage.

## Short Detail

A compact Version history section shows original/parent/root/successors, request intent, status and revision history. Technical IDs do not become titles. Current Needs Fix offers **Create repair request**, then a small dimension/tag/note form. No request is created by displaying Needs Fix. Submission uses a stable request ID and an in-flight guard; retries cannot append the same request twice. Saving a new human review explicitly refreshes this projection. Playback, seeking and inspector-tab changes do not load lineage again.

## Backup and restore

The new collection participates in the existing `COLLECTIONS` inventory, summary, snapshot schema/version/hash manifest and recursive ArtifactRef inventory. Request histories and any referenced artifacts use the existing immutable object layout and hash-verified restore.

Older registries/snapshots lacking this collection mean zero repair requests. Snapshot preparation does not create an empty file in the real registry. Restore accepts absent repair counts in older manifests as zero. New snapshots include logical request and immutable revision counts. A filesystem-store fixture roundtrip restored the full request history and lineage without modifying a short. No real snapshot or Azure upload was performed.

## Learning interpretation, deferred capture

Lineage says **what derived from what**. Review says **a human judgment on one short**. Preference says **which edit a human preferred**.

- Parent Needs Fix/rejected + successor approved is potential pairwise correction evidence, subject to actual deltas, provenance and review comparability.
- Both versions Needs Fix records an attempted correction, not a successful repair.
- A parent/successor preference is separate explicit evidence and can use existing Compare contracts.

No scores, training examples or automatic preferences are created here. Actual added/removed/retained spans, reorder, hook/ending, framing, captions, layout/visual/audio changes remain **unknown** until the editor captures them. Future capture should reference existing `HumanEditLog.operations` (before/after, ranges, reasons) and `ai_plan`/`final_plan` ArtifactRefs, retaining original generation/config provenance. `edit_log_id` is an explicit optional connection, not a claim that an operation happened. Requested changes alone are never training targets for accomplished edits.

Next master migration task: **Creator Catalog Projection v1**. Correction editor/capture and automatic successor generation remain deferred.
