# Semantic editing follow-up: source checks, automatic theses and selection replay

This pass addresses the numeric and antecedent failures identified in the review. It also tests automatic thesis generation and complete endings, runs selection across four full transcripts, and prepares source media for human review. The alignments and edit preferences remain unreviewed. These results do not establish generalization or improved retention.

## Production changes

`edit_integrity.py` now checks compound quantities across word boundaries, including short interjections and hyphenated number words. It holds new joins beginning with referential pronouns after removed context, and adds “so”, “which” and “then” to connective checks. Candidates without explicit protection IDs fall back to the first and last contained semantic units. The checks run on proposed deletions, completed variants and final executed spans.

The real TOKEN2049 input exposed a limit of word-only checks: the project transcript represents the value as one `500,000` token at 946.353–946.713 seconds. The review identifies spoken quantity material surviving the deletion. A normalized token's timestamps cannot certify that its spoken words all disappear. Deletions containing digit-normalized numbers therefore require alignment review unless the complete removed speech has an exact surviving copy. This deliberately conservative rule can reduce cutting; hold counts are included in the replay artifacts. Source-token confidence is not treated as proof of a clean numeric join.

The historical Teofimo removal at 367.109–369.812 seconds is held for antecedent review. The conditional removal at 402.990–406.271 seconds remains held. The real TOKEN2049 removal at 945.792–946.873 seconds is held by the normalized-number check. `historical-join-regressions.json` records these checks against the saved project transcripts. They are source checks, not listening approvals.

Retention plans include a `guard_summary`: proposed cuts, held cuts, hold rate and rejection stages. Auditing it exposed a compatibility-adapter error: optional KEEP labels with zero removal confidence were being counted as removal proposals and then rejected. They now stay KEEP. Replaying all twelve conditions confirms identical executed spans before and after this audit-only correction. Final execution and planning have new schema versions, and the guard/proposal policies participate in the retention evidence signature so older decisions do not bypass the new checks.

## Source boundaries and automatic theses

`candidates/moment_refinement.py` makes two separate decisions. First it classifies each following unit as an outcome, closing qualification, new reason/backstory, new topic or uncertain. Code extends only through a contiguous run of outcomes and qualifications; it never skips an intervening unit. The continuation budget is 20 seconds, subject to the source-duration contract and next-topic boundary. This is a model judgment over bounded context, not a completeness certificate.

The optional second call chooses a central claim quoted from a source unit, with spine and digression IDs. Code validates the exact quotation, IDs and a basic substantive-content check. The full basis is stored, preserving the context that the short quotation alone might omit. Mapping to retention requires explicit durable IDs and full coverage. Ungrounded answers abstain. Source grounding alone does not establish that the model chose the best thesis.

The thesis experiment remains controlled by `IDEOGEN_THESIS_EDITING=1`; its default is off. Complete-ending review runs after model-assisted selection. No curated thesis text is supplied in the new automatic runs.

The first combined-call attempt selected a side-story quote for Teofimo and kept the short ending. It is preserved in `automatic-results-v1.json`. The later split-call version reaches 416.676 seconds, the ASR end of the closing qualification, instead of 408.572 seconds. The reference edit ends at 416.9 seconds. Automatic thesis validation succeeds on four of six windows and abstains on two Lacy windows. These are development runs with human review pending. Exact prompts, schemas and responses are retained, including failed attempts. Final validation replays the saved responses through the final validator; it is not fresh model inference.

## What the full-source benchmark found

The initial request allowed free boundary IDs. All Teofimo source plans failed validation. The replacement supplies code-validated boundary options containing required units and satisfying the duration contract. The model chooses an option ID and a grounded headline. Existing validation still rejects bad source references, unsupported numbers, invalid durations and invalid headlines. Thesis annotation follows selection, so a bad thesis cannot invalidate an otherwise valid source-boundary choice.

The compact request drops two unused model judgments and asks for shorter reasons. Its source plans accepted in the measured run were Teofimo 8, Lacy 11, TOKEN2049 6 and Tyson 11. Some headline and grounding failures remain; structured output is not treated as semantic validation.

The benchmark also exposed a portfolio priority bug: every accepted model plan was placed before the rule portfolio, allowing weaker source moments to displace stronger ones. The repair sorts both by their inherited source score, with stable ties preferring the accepted refinement. It does not invent new quality scores. A regression test verifies that approving a lower-scored source cannot displace a higher-scored source when one slot is available.

`full-source-benchmark.json` contains the measured runs before that priority repair. `full-source-portfolio-replay.json` isolates the repair using exactly the saved selection requests and responses. Request identity is checked; source selection does not run fresh model inference in this replay. Continuation decisions are cached or generated as recorded separately. Both outcomes are retained, including regressions in the earlier portfolio.

The benchmark uses cached word transcripts and source evidence from four complete episodes. It excludes ingestion, ASR, event extraction and rendering. Selection calls use Qwen3 8B, temperature 0.1, 4,096 output tokens and a 16,384-token context, on a Tesla T4 with 15,360 MiB of GPU memory. The model is warm. Automatic annotation uses 2,048 output tokens/16,384 context; retention uses 2,048 output tokens/8,192 context. Some continuation calls reuse earlier cache entries; `benchmark-cache-audit.json` reports the exact cache state per request. Source-preview encoding also ran concurrently for part of the measurement. These are single-run observations, not isolated latency guarantees.

The two-per-story model-pool limit still excludes alternatives. Reference-window overlap is a diagnostic of available source coverage, not cutting accuracy, preference or a binary bottleneck test. Teofimo and Lacy remain regression data. The photo-story window remains a selection/generation limitation if absent from the final portfolio; expanding an ending cannot rescue a moment that was never selected.

## Human review and artifacts

Continuous source excerpts are provided for Teofimo and TOKEN2049, plus three additional episodes. `source-context-manifest.json` binds each excerpt to its original media hash and source interval. Excerpts are re-encoded to 720p with no internal cuts or gain changes. The TOKEN2049 original is `/data/.ideogen/jobs/20261101-232137-c93a5f/media.mkv`.

The three additional-source annotation forms contain `human_decision: unknown`, pending reviewer fields and no holdout attestation. They are not gold labels or training targets. A person must decide what to keep or remove and verify the alignments before they can support an evaluation. No listening review, alignment approval or retention result is asserted here.

Current review files are gated on actual executed spans and media identity. Five of six cases have identical executed spans with thesis on and off. Only TOKEN2049 qualifies for a paired editing review; Teofimo is delivered as a single preview with its completed ending. The pair has identical source/candidate/transcript identities, different executed spans and different media bytes. Its baseline removes 931.140–933.742 seconds, the sentence containing the current user total; the thesis version retains it. This differs from the historical broken numeric join, which the new guard holds.

The three delivered files measure −14.16, −14.00 and −14.16 LUFS, with true peaks of −1.88, −0.88 and −1.18 dBTP. They satisfy the configured ±0.5 LU loudness tolerance and +0.2 dB encoded-peak tolerance. They were rendered before the audit-only adapter correction; all executed spans match the final replay. The earlier producer's code manifest was recovered by reversing that patch and its aggregate hash matches the recorded provenance.

Review labels are randomized. The condition key is kept in the evidence ZIP, outside the listening ZIP. Source contexts support a second review of meaning after an initial preference judgment. Five original reference-video hashes also match the user-supplied fixtures. The source-review package includes those original files and a pending checklist of 24 canonical alignment pieces. Hash equality does not approve an alignment. The three additional episodes are sampled windows for annotation, not full-episode recall truth.

The main remaining limits are automatic thesis quality, whole-anecdote pruning, source-moment coverage, ASR alignment and the latency/recall tradeoff. In the final six-case replay there are 21 explicit adapter proposals, 15 held proposals, and one hold by the new source-support rules (the normalized-number rule). Teofimo has no explicit model removal proposals in either condition. The new guards are not the main explanation for its lack of pruning. Safety fixes and a longer ending do not prove better compression.

## Verification

Test logs, source hashes, exact model requests, saved input evidence and before-change copies accompany the artifacts under `/home/mike/ideogen-semantic-followup-2026-11-11/`. The targeted test summary and replay/benchmark tables are generated below from the saved results. The full repository suite is not claimed to pass. Graphify has no saved graph in this checkout, and `graphify update .` could not run because its executable is unavailable.

The source ZIP is a current workspace snapshot and includes unrelated UI work already present in the shared checkout. `changes.patch` and `changed-files.json` isolate the ten files changed by this pass. Source, evidence, listening media and source/reference review media are packaged separately; the evidence README describes their roles. Full source videos, model weights, credentials and runtime databases are not included in the source ZIP.

### Saved measurements

| Episode | Deduped pool | Model candidates | Selection batches | Selection requests, seconds | Continuation cache hits / calls | Observed whole run, seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| teofimo_episode | 51 | 19 | 6 | 122.5 | 7/10 | 138.8 |
| lacy_episode | 64 | 21 | 8 | 145.3 | 4/9 | 181.6 |
| memecoins | 45 | 13 | 4 | 93.4 | 4/8 | 108.0 |
| tyson | 60 | 28 | 11 | 215.2 | 0/10 | 271.4 |

Every selection request in this measured run missed the API response cache. Continuation requests have the cache hits shown above. The later portfolio repair reuses the exact saved selection outputs; its parsing/replay time is recorded separately.

| Regression window | Best pool coverage | Before priority repair, selected coverage | After priority repair, selected coverage | After ending refinement |
| --- | ---: | ---: | ---: | ---: |
| teofimo | 85.7% | 0.0% | 85.7% | 99.4% |
| lacy_3 | 41.7% | 0.0% | 0.0% | 0.0% |
| lacy_4 | 47.9% | 47.3% | 47.9% | 67.0% |
| lacy_5 | 64.3% | 64.3% | 64.3% | 64.3% |

These are overlap fractions of the supplied reference windows, not recall or editing accuracy. The Lacy photo window remains unselected.

| Automatic replay | Thesis off, kept seconds | Thesis on, kept seconds | Mapped thesis reaches retention | Editing pair eligible |
| --- | ---: | ---: | --- | --- |
| teofimo | 58.495 | 58.495 | True | False |
| lacy_3 | 65.580 | 65.580 | False | False |
| lacy_4 | 64.967 | 64.967 | False | False |
| lacy_5 | 28.974 | 28.974 | True | False |
| memecoins | 51.939 | 54.541 | True | True |
| tyson | 36.522 | 36.522 | True | False |

The targeted suite finished with **148 passed, 3 previously known failures and 1 skipped** (`tests-complete.txt` and `tests-complete.xml`). The three failures remain the omitted-reaction, optional-reaction and stronger-opening tests. The existing source-ID schema test was updated to check prevalidated source-bound options; the failure expectations were not changed.
