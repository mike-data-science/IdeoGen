# Follow-up on the unresolved Python failures — 2026-11-13

Resumed the test-triage work left by the group-editing experiment. Reproduction in the actual Git checkout found seven failures rather than eight: the pilot revision test passes here. Its earlier isolated-copy failure came from running outside Git, where `pilot.code_revision()` correctly returns unknown. No revision was fabricated and that assertion remains intact.

## Four resolved test/fixture defects

Three Analyze handoff tests mixed up corrupt evidence and absent evidence. The existing shared evidence reader deliberately returns HTTP 503 for an existing unreadable checkpoint. The later test `test_evidence_status_uses_detail_reads_not_artifact_hints` and the source-run-status specification already distinguish unreadable/unknown from empty/missing evidence.

The repaired tests now cover both cases explicitly:

- Corrupt diarization returns 503 without altering its bytes; once the corrupt test fixture is removed, valid cached ASR is used as fallback.
- Corrupt story evidence returns 503 unchanged; absent story evidence returns empty collections, and a subsequent valid story with unknown roles keeps those roles unknown.
- Corrupt visual analysis returns 503 even when cached scenes exist; absent visual analysis permits the scenes-only fallback, preserving its timestamps and unknown confidence.

No API implementation or error policy was relaxed. These are corrections to stale test expectations, not repairs to production projection behavior.

The Library test created a six-column mock `jobs` table. The current endpoint reads real queue jobs, whose original schema requires source type, source, error and settings fields. The fixture now uses the authoritative queue schema and explicitly fills its three job rows, including their local source paths. All prior Library response/count/filter assertions remain. A new assertion verifies that the read endpoints leave those job rows unchanged.

## Validation

- Before: seven failures, 78 passes, one skip across the five affected test files.
- After: three failures, 107 passes, one skip across those files plus source-run-status and review-projection coverage.
- Exact-ID comparison: four resolved IDs, zero new failing IDs. The added coverage accounts for the larger final passing count.
- Patch whitespace check passed.

This was a focused run, not another full repository-suite run. No model inference, source download, production database migration or video rendering was performed.

## Three editing failures remain open

1. `test_verified_stronger_opening_crosses_only_wordless_padding`: the synthetic response has no per-unit decisions, so normalization marks the units uncertain. Its final-stage helper also does not forward the semantic units supplied to the planner; the final support report contains unresolved `s0` and `s2` IDs. This fixture does not faithfully reproduce a complete saved production payload. Its expected automatic opening cut cannot be accepted solely from the failing assertion.
2. `test_omitted_reaction_can_be_resolved_by_source_guard_not_permanent_keep`: the model omits the reaction. The fixture has no independent source-story evidence certifying its removal. The current adapter keeps unsupported omissions; the expected certificate is absent.
3. `test_semantically_optional_reaction_uses_existing_source_certificate`: optional classification alone carries zero affirmative removal confidence and does not create an independent removal certificate. The fixture expects a cut that the current proposal contract does not authorize.

These diagnoses identify input/policy conflicts, not a declaration that every existing safeguard is correct. The three assertions remain unchanged and failing. Before changing editing behavior, reproduce each with complete saved candidate, word timing, semantic mapping and guard artifacts. A valid source certificate should permit a cut only through the existing safety checks; uncertain or unsupported input should preserve speech. No guard was weakened to force these tests green.

The negative group-editing result remains unchanged: all four final development clips were uncompressed by the corrected group reviewer, with zero new eligible blind pairs. This follow-up makes no new editing-quality claim. Human alignment/listening reviews and an attested holdout set remain outstanding.

Evidence, before-files, patch and JUnit comparison: `/home/mike/ideogen-known-failures-2026-11-13/`.
