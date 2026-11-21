# Test repair and structured removal-group experiment — 2026-11-13

Implemented an opt-in group editor and repaired all five previously failing frontend tests. The four development comparisons produce no additional final cuts. This is a technical experiment with a negative editing result; it does not demonstrate better compression or a thesis benefit.

## Test repairs

- Caption and logo parity tests use the existing repository-root Python launcher. Caption assets resolve through the physical `ideogen_pipeline` package rather than a deprecated package directory.
- The sixth style is intentional: Automatic is a synthetic entry alongside five curated styles. The test explicitly lists all six and their expected crop x/width/height at 1920×1080, as well as existing frame/title rules. Adding another style requires a deliberate fixture entry.
- Library routes intentionally omit a source identity; source and Analyze routes retain it. Malformed/incomplete Video Intelligence URLs produce the existing controlled invalid route. Tests now distinguish those documented contracts instead of expecting a Library identity or null invalid route.
- No runtime frontend geometry or routing code changed.

Frontend suite: **166 passed, zero failed**, launched from `app/`. Production build passed, with its existing large-chunk warning.

## Group editor

Enable explicitly with `IDEOGEN_GROUP_EDITING=1`. The experiment is separate from thesis editing and removes thesis annotations from its candidate inputs. The default editor remains selected when the flag is absent. Its cache identity includes the experiment policy and implementation hash.

Structured discovery uses low hook-relevance runs, adjacent topic-shift hypotheses, repeated openings and short speaker-change interjections. The deterministic TF-IDF word/bigram signal requires no model download or extra discovery call. It measures lexical similarity, not semantic relevance; paraphrases and pronouns remain a limitation. Per-unit scores, signal availability and per-family generated counts are recorded. No claim is made that every low-similarity block is a digression.

Groups use closed speech units, explicit durable-unit containment, at most eight units and 30 seconds. Ambiguous mapping is held. Protection, quantities, qualifications and antecedent/continuity checks run before model review. Guard-eligible groups are deduplicated and selected round-robin across families, with a maximum of 12. Exclusions remain visible.

One model request reviews all submitted groups. A second request is allowed only for transport or invalid-output failure. Tied ranks are accepted and resolved by stable ID. Approved groups are tried in preference order, with overlap and cumulative support checks; the packaged source/audio execution gate then accepts or rejects each complete group. No smaller sentence subset is salvaged from a rejected group. The final production safety stage still runs.

An observed response approved removal while saying it supplied essential context and that removing it would significantly damage the story. A narrow consistency check now converts such contradictory approvals into abstentions without retry. It catches the two observed cases; it is not a general semantic correctness validator. Original requests/responses and the initial development results are preserved. Final results replay those exact requests through the corrected implementation and final execution stage. The execution adapter's fixed confidence value is compatibility metadata, not a model probability.

## Development results

Both conditions use the same automatically selected candidate, thesis off. Micro-speech cleanup is disabled equally during final execution to isolate semantic editing. Cached source analysis is reused; ingestion, ASR and rendering are excluded from timing.

| Passage | Structured groups | Guard-eligible | Sent | Cap excluded | Group requests | Group-mode wall time |
|---|---:|---:|---:|---:|---:|---:|
| Teofimo | 17 | 8 | 8 | 0% | 1 | 38.6 s |
| Lacy photo story | 29 | 18 | 12 | 33.3% | 1 | 47.1 s |
| Lacy college story | 24 | 9 | 9 | 0% | 1 | 37.7 s |
| Lacy food story | 19 | 12 | 12 | 0% | 1 | 47.3 s |

Total group-mode wall time: about 170.6 seconds across four passages in two sources: 38.6 seconds for Teofimo and 132.0 seconds for Lacy. These local development timings include planning/guard overhead and model loading/unloading on a warm host; they are not deployment latency guarantees. Raw request wall times and effective settings are included in evidence.

Final retained durations are identical between conditions: 58.495 s, 67.496 s, 64.967 s and 30.895 s respectively. Teofimo has real eligible proposals but the model abstains on all of them. Lacy 3 and Lacy 4 each have a contradictory approval held by the consistency check. No group cut survives the corrected review.

The pre-registered blind-pair rule requires at least **3.0 seconds of symmetric difference between executed retained source intervals**. All four differences are zero, so eligibility is **0/4**. No new blind video pair was manufactured or rendered from these unchanged outputs.

### Reachable coverage

The Teofimo diagnostic uses 24.92 seconds of machine-aligned, unreviewed removal time after ±0.3-second boundary exclusions. It remains exposed development material.

- Candidate-boundary coverage: 100%.
- Whole-unit representability: 84.1%.
- Offline brute-force bounded enumeration: 84.1% (111 groups, no extra model calls).
- Structured-group coverage: 83.6%.
- Guard-eligible coverage: 59.8%; after the 12-group cap: 59.8%.
- Final executed removal coverage: 0%.

These are union-coverage diagnostics over groups that do not intersect scored KEEP. They are not a proof that all covered removals can be jointly executed, and are not reviewed accuracy numbers. They replace the provisional percentages based on approximate sentence timings for this development diagnostic only.

Lacy has no certified removal locations. Its whole-unit, structured and post-cap truth coverage fields are explicitly unknown. The conditional lower bounds remain 49.8 s, 25.4 s and 8.7 s under the supplied assumptions about anchors, ordering, playback speed and duplication. None establishes which speech should be removed. With zero final semantic deletions, overlap with uncertain removal hints is zero by construction; it carries no quality evidence. No removal precision/recall is computed from these bounds or hints.

## Broad failure triage

An isolated source snapshot was tested before and after the implementation: **1,708 passed, 73 failed, 19 errors, 15 skipped**, with exactly the same 92 failing IDs and no new ones. The comparison covers the pre-existing broad test set; the new group tests ran separately. Final focused checks: **81 passed, one known opening-boundary failure**. The new group tests account for 13 passing cases within that focused run.

`failure-allowlist.json` records preliminary per-ID triage: 84 environment/missing-artifact cases and eight product/contract cases requiring investigation. Environment cases include missing benchmark/System Lab artifacts, unavailable live data, an omitted font inventory and the optional vocal separation dependency. The snapshot deliberately excludes model/font directories and live data; these counts must not be mistaken for a complete production installation audit. No failure was marked obsolete without evidence. The eight unresolved product/contract cases remain open, including the known retention failures, pilot outcome metadata, Analyze handoff projections and a Library read shape.

The new JUnit allowlist tool exits nonzero on a new failing ID; a synthetic new-failure self-test confirms this. Known failures remain printed, not hidden or skipped. No failing assertions were weakened to eliminate broad-suite failures.

## Human review and frozen evaluation

Up-front exposure inventory: Teofimo, Lacy, TOKEN2049 and Tyson were already replayed. Three additional previously inspected sources also lack holdout attestation. **Confirmed unexposed, attested sources: zero.** No inference was scaled to ten new sources, and the ten-source requirement remains unmet.

Budget **2–4 hours of reviewer effort** for 24 alignment pieces plus a future ten-source pairwise preference/meaning review, excluding source acquisition or transcription. Current new blind-pair workload is zero because no pair qualifies. Reviewer identity and date remain unset. The 24-piece checklist is copied unchanged to the evidence directory.

Stopping date: **2026-11-20 at 23:59:59 UTC**. If human reviews are incomplete, publish technical results with labels pending and make no editing-quality, retention or generalization claim. This report already follows that rule; it does not wait for or invent approvals.

The initial development registration and final frozen-method manifest are both preserved. Development corrections are listed rather than silently rewriting history. The final prompt/schema, caps, code hashes, model digest and decoding settings must be frozen before any unexposed inference. A new implementation or threshold starts a new evaluation version, and inspected sources become development data.

## Evidence and rollback

Directory: `/home/mike/ideogen-group-experiment-2026-11-13/`. The delivery archive contains only this task's patch and before/after files, raw requests, initial and corrected results, source hashes, review checklist, test logs, failure IDs, coverage diagnostics and reproducible scripts. Media remains in the existing source/review archives.

The before-copy of `retention_edit_production.py` was reconstructed by reversing this task's edits and byte-verified against the previous maintenance source archive. Frontend before-files come from the initial isolated snapshot. Production video framing, animations, audio and b-roll were not redesigned in this experiment.
