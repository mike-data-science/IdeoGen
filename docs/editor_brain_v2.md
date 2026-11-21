# Editor Brain v2

## Production change and ownership

Old: one selection batch selected stories **and** internal edit proposals; per-story retention made source/context alternatives and used Variant Decision Planner before later semantic-model cuts. That earlier comparison did not judge the final edited plans.

New: source-story selection + grounded textual headline → **one** SemanticEditAnalysisV2 per selected story → existing source-only Context Minimality/removal validation → deterministic Safe/Tight/Aggressive → existing packaged safety guards → **one final deterministic Critic** → unchanged MicroSpeechCleanup → unchanged SafeEditExecution → canonical EditTimeline/render path.

Best Clip scores, discovery heuristics, quality gates, diversity and automatic cap12 are unchanged. The candidate stage checkpoint becomes v8 and retention checkpoint v2, invalidating stale stage caches for new execution. Model/provider remains the installed Qwen3:8b/Ollama configuration (or the existing configured provider), with one call/story, 2048 output-token budget and 8192 context. There are zero model calls for variants/Critic and zero reference-selection calls.

The existing proposal engine is reused rather than rewritten. It collects the maximal source-vetted optional removal proposal; its old early Variant Decision winner is no longer used in production. The final Critic judges **after** all proposed model removals have been validated. Tentative proposals under `proposals/` are inspection artifacts, not render instructions. Only the final winning plan reaches existing cleanup/execution.

## SemanticEditAnalysisV2

Version: `semantic_edit_analysis_v2`.

- `candidate_id`, `opening_unit_id`, `payoff_unit_id` bind to the selected story.
- `source_units`: existing ASR sentence/turn units (`u0…`, scoped to this immutable candidate transcript), exact source wording, timestamp ranges, speaker, sentence closure. Where cached story units cover speech, `source_semantic_unit_ids` and role/evidence links are retained. These local ASR IDs come from the existing `source_units()` helper; the model does not issue IDs or timestamps.
- The wire response is bounded to eight salient unit decisions and 120 characters per reason; omitted units normalize to uncertain/KEEP. The persisted canonical analysis includes every source unit.
- `units`: `unit_id`, `semantic_role`, `information_gain` (low/medium/high/unknown), `dependency`, `depends_on` IDs, `editorial_value`, `opening_value`, `removal_confidence`, short `reason`.
- Roles: hook, setup, required_context, proof, escalation, payoff, reaction, transition, redundancy, filler_like, uncertain.
- Values: required, useful, optional, removable, uncertain.
- Dependencies: required_before, required_after, antecedent, causal, none, uncertain. A claimed dependency without an identified unit becomes uncertain/KEEP.
- `provenance`: source, prompt/version, existing model/backend, compatibility, model-call count and eligible reference IDs.

Unknown/duplicate IDs, foreign dependency IDs and invalid confidence/enum values are rejected. Omitted units normalize to uncertain/KEEP. Source timing and wording are checked against cached ASR before a supplied analysis can build plans. Payoff is protected even if another label calls it optional. No output can fabricate speech/timestamps.

## Deterministic variants and guards

| Variant | Rule |
|---|---|
| Safe | Keep original story, all required/useful/uncertain speech. Always exists as original fallback; its actual guard status remains visible. |
| Tight | Remove only source-validated, sentence-closed, low-information redundancy/reaction/transition with removal confidence≥0.9, no dependencies and no protected-unit overlap. |
| Aggressive | Additionally permits source-validated low-information optional setup/filler-like content. It has the same hard gates; it cannot cut required/useful/uncertain content, dependencies, proof or payoff. |

Existing Semantic Continuity, Causal Setup Preservation, Opening Self-Containment, Context Minimality, source-order rules and source removal validation remain authoritative. All plans stay in source order; this task does not add MOVE execution. A later opening is possible only when all removed lead-in speech is explicitly removable, the opening is viable and the guards pass. Partial/uncertain sentence boundaries stay. Existing final SafeEditExecution still validates word joins, duration contracts and fallback after speech cleanup.

Variants may be identical when evidence does not authorize compression. Named variants are retained for inspection; equivalent plans are not rendered three times. Exactly one winner remains per selected story, preserving the selected portfolio/count.

## Critic v1

`edit_critic_v1` compares only the same selected story. Hard eligibility requires safe guard status, valid ordered in-source spans, duration contract, dependency/context coverage and payoff preservation. Failed/uncertain edited variants cannot win.

Dimensions record observed opening self-containment, model opening value, required-unit loss, context/payoff coverage, retained redundancy, uncertain-unit removals, retained unknown units, retained core units per duration, seconds saved, semantic/word-boundary join risk and safety reports. Density/duration are descriptive evidence, not virality or performance scores. Acoustic cleanup comes afterward; low semantic join risk is not a listening test.

Tight wins only by strict supported duration improvement without lost context/payoff, new uncertainty, increased redundancy or weaker opening. Aggressive wins only when it further removes explicitly low-information optional speech under the same rules. Ties prefer Safe, then Tight, then Aggressive; ordering is independent of input list order. A baseline that itself has an uncertain opening remains explicitly marked as baseline uncertainty, not fabricated safety. Safe is always the fallback.

## Reference guidance

Retention now uses `ReferenceDNA` projection + deterministic local `retention_reference` retrieval, not the old generic Approved Editor profile loader. Only operation-eligible professional Tier-A pairs can produce structural hints. Job/source exclusions apply where IDs are available; unknown job provenance fails closed when a job exclusion is requested. Examples contain retained/removal counts, supported compression/duration, order preservation and opening type, plus review/evidence provenance—not unrelated source wording or timestamps.

The current registry has **0 retention references**; its Approved generated short is presentation-only and contributes **no retention hint**. A missing eligible reference leaves source-only planning functional. Changing eligible evidence/review provenance changes the stage evidence signature. There are no Dataset writes, migrations or positive examples drawn from generated/rejected/unreviewed records.

## Compatibility and artifacts

Historical selection `apply_plans()` remains a v2 reader. New model requests omit internal removals/variants; even a provider returning legacy edit fields is adapted to a conservative continuous story boundary, with internal removals ignored. Existing profile/config arguments remain callable but do not inject editorial examples into selection. New clip-plan schema3 preserves existing headline/source-bound fields and marks downstream construction authority; old schema2 artifacts are not rewritten.

Historical semantic-decision records are read through `normalize_analysis()`; sparse v1 decisions stay source-bound, with omitted decisions treated conservatively. Existing independently validated Context Minimality evidence can supply v1/no-model optional classifications. Native v2 required/uncertain decisions cannot be overridden by that fallback. This preserves readable old cached data without mislabeling it as a fresh model run.

Per candidate:

- `semantic_edit_analysis_v2.json`
- `edit_variants_v2.json`
- `edit_critic_v1.json`
- existing final `retention_edit_plan.json`, retaining raw_selected_candidate separately from edited_candidate
- `proposals/` with existing Context Minimality, opening and safety evidence

Timing: `semantic_analysis_ms`, `variant_build_ms`, `safety_ms` (proposal plus final variant checks), `critic_ms`. Additional `proposal_validation_ms` and `final_variant_safety_ms` identify the reused validation work. Stage artifacts save measured provider wall time; pure cached/library planning records zero new semantic inference. Historical artifacts keep their original versions/content.

## Cached validation and limitations

Validation uses cached source transcripts/role anchors from Anton, Boxer, Lacy and one normal production candidate. No ASR, source analysis, render, media download or Dataset mutation. One semantic call/case, using the installed model and existing provider disk cache. Winners are frozen before opening any Gold comparison data. Results and timings: `artifacts/editor_brain_v2/frozen_winners.json`; reproduction: `artifacts/editor_brain_v2/validate_cached.py`.

Final results follow below. This is an executable-plan check, not a blind perceptual-quality benchmark or audio audition. Confidence is model judgment, not calibrated evidence of professional edit quality. Existing lexical English guards can abstain or miss subtle discourse relationships; uncertainty defaults to KEEP. There is no reorder execution, new Critic model, renderer replacement or new reference corpus. The richer semantic response may cost more generation time than the old sparse decision contract; actual measurements must be used rather than assuming one call is fast.

## Final measured results

| Case | Raw / Safe (s) | Tight (s) | Aggressive (s) | Winner | Safety | Semantic call (s) | Safety (ms) |
|---|---:|---:|---:|---|---|---:|---:|
| anton | 100.070 | 100.070 | 100.070 | safe | safe | 28.087 | 183.138 |
| boxer | 70.940 | 70.940 | 70.940 | safe | safe | 26.655 | 143.828 |
| lacy | 61.180 | 61.180 | 61.180 | safe | safe | 28.420 | 310.182 |
| normal | 35.007 | 35.007 | 35.007 | safe | safe | 28.534 | 205.536 |

All four bounded responses were valid; each case made one provider call. Variant construction took 0.038–0.062ms and Critic 0.007–0.011ms. Proposal + final safety checks took 143.828–310.182ms. These are direct fixture-source measurements, not full-job or renderer measurements.

The first unbounded response attempt took 30.6–135.0s/case and exhausted the 2048-token budget on Lacy, producing invalid JSON. Existing deterministic fallback stayed safe. That attempt is preserved under `artifacts/editor_brain_v2/unbounded_response_attempt/`; bounded output fixes the concrete response-budget failure without changing removal thresholds or adding a retry/model call per production story.

Historical production measurements were approximately20.06s/story cold (three different normal candidates), and 0.951s combined cached planning/cleanup/final safety for those three. The current bounded v2 calls take26.655–28.534s/story. This is not a controlled equal-input cold comparison and is **not evidence of an inference speedup**. Only variant/Critic work is confirmed negligible. One-provider-call/story remains the contract.

Anton keeps the quantitative units and profitability/payoff discussion. Boxer keeps the viable direct-question opening. Lacy keeps chat/causal antecedent context. The normal candidate (`candidate_a53b042e073e-conservative`, source109.264–144.271s) keeps its original35.007s story. The model did not confidently authorize source-vetted low-information cuts, so all final winners are Safe; this does **not** demonstrate better compression or professional edit quality.

Frozen winners were hashed before opening previous Gold/reference comparisons. `manual_reference_comparison.json` records a descriptive comparison with existing manual reverse-edit reports, including their alignment uncertainty; these are not promoted to positive training examples. `post_selection_gold_comparison.json` preserves previous source-only planner results: Anton29.25s, Boxer42.39s, Lacy59.38s. Those older source-only proposals were more compressed; no winner was tuned after seeing them. Better confidence/semantic classification needs a later evaluated task rather than silently overriding required/uncertain decisions here.

Validation:121 focused tests passed (one existing third-party deprecation warning); no frontend changes/build, full suite or render. Current Dataset files are checked byte-for-byte against the pre-task hash inventory. Nothing staged or committed. Task-added lines pass whitespace checks. `candidates/stage.py` retains pre-existing blank-line whitespace at lines64/69; full `git diff --check` also has pre-existing CRLF whitespace errors in Studio.tsx and scoring/llm.py.
