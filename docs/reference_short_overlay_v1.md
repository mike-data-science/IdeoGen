# Reference Short Overlay v1

`GET /api/video-intelligence/library/{identity_id}/reference-shorts` is a compact, read-only projection. Source Workspace loads it once per identity and shares it with Analyze and Shorts. Playback, selection and window changes do not fetch mappings.

## Contract and evidence

Each short exposes display title, origin, optional platform/media/thumbnail, duration, alignment state (`verified`, `known_generation`, `partial`, `uncertain`, `unavailable`), mapping method, confidence, retained spans, verified removals, candidate gaps, explicit reordered spans, learning-record availability and provenance. Legacy mapping fields remain for compatibility.

Relationships require explicit Dataset source IDs or linked job render outputs. Probable source counterparts are not traversed. Mapping priority is cached EditTimeline, Dataset example alignment, referenced Reverse Edit evidence, then an existing generated mapping tied to the exact rendered SHA-256. Only small cached JSON is hash-checked; source media is not bulk-hashed. No analysis is run and no records are rewritten.

Known generation describes executed presentation/source mapping, not independent alignment verification or semantic approval. Only explicitly verified gaps are removals. Gaps between retained spans are never synthesized into removal labels. Timeline and reference rows share the same source axis, window and thinning helper. Six rows are initially visible; additional rows expand on request without imposing a portfolio size.

## Real 49:39 source

Identity: `source_identity_186ad3ede7866fa0`.

| Short | Evidence used | Retained | Verified removals | Candidate gaps | State / confidence |
|---|---|---|---|---|---|
| Presentation-repaired question recut (`…question_recut_416800ccfbd2`) | Hash-verified cached EditTimeline `2b31edc…738cd2`, referenced by its Dataset example | 3 spans / 14.493s | 0 recorded | 0 recorded | Known generation / 1.0 |
| Diagnostic question recut (`…question_recut_diagnostic_v1`) | Cached generated render mapping `5de250ac…fad711`; its `render_sha256` exactly matches this short's media record, and retained duration matches recorded planned duration | 3 spans / 14.493s | 0 recorded | 0 recorded | Known generation / 1.0 |
| Baseline (`…safe_full_baseline_v1`) | No available short-specific EditTimeline or alignment; its original job directory is unavailable | Unavailable | 0 recorded | 0 recorded | Unavailable / unknown |

Both mapped recuts retain source `982.817–986.200`, `989.420–991.070`, `994.240–1003.700`, mapped to short `0–3.383`, `3.383–5.033`, `5.033–14.493`. This does not imply zero executed cuts: no independent verified-removal labels exist. The baseline range mentioned by an old comparison is not linked to its exact rendered bytes and is not imported as alignment.

## Interaction and limits

Selecting a row seeks to its first retained span when known. Selecting a mark seeks its source start and opens a compact reference inspector. Known short timestamps permit opening the existing media URL with a time fragment. Moment context labels retained evidence, verified removals and unresolved gaps separately. Shorts uses the same projection and facts/actions components.

Open uses existing media destinations. Compare and Review stay disabled because no direct per-short navigation contract currently exists; generic Dataset screens are not substituted for those actions. Learning indicators record example/review/preference/performance presence, without ranking or quality inference. No dual playback, Reverse Edit reruns, new renders, or baseline mapping reconstruction.
