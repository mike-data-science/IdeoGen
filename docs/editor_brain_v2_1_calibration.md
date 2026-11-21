# Editor Brain v2.1 — Decision Calibration + Compression Recovery

## Scope and unchanged architecture

Selection → **one semantic analysis/story** → deterministic Safe/Tight/Aggressive → existing safety → deterministic Critic → existing cleanup/EditTimeline/renderer. No candidate scoring, thresholds, recall/count policy, renderer, captions, templates, motion, B-roll, UI, model installation or Dataset writes changed. The deterministic policy tag invalidates earlier cached plans after the clause-safety repair. Existing operation-specific reference eligibility remains unchanged; all validation runs use no reference guidance.

## Diagnosis before changes

Inputs: saved v2 semantic artifacts and previous **source-only** retention outputs. Professional final-edit evidence was not opened until the final v2.1 outputs were frozen and hashed. The old experimental input is not equivalent: Anton/Boxer/Lacy carried prebuilt retained_spans. V2 validation removed that input. We inspect those historical inputs to explain behavior, but do not copy their source cut coordinates into the new planner.

| Case | ASR units | v2 required | useful | optional | removable | uncertain/omitted | Optional below0.9 | Dependency edges | Historical cuts | v2 preapproved cuts blocked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| anton | 19 | 3 | 0 | 5 | 0 | 11 | 5 | 7 | 3 | 0 |
| boxer | 20 | 2 | 0 | 6 | 0 | 12 | 6 | 7 | 3 | 1 |
| lacy | 25 | 1 | 0 | 7 | 0 | 17 | 7 | 7 | 1 | 1 |
| normal | 8 | 3 | 0 | 5 | 0 | 0 | 5 | 7 | 2 | 1 |

Confirmed causes:

- The eight-object output cap covered the first eight units, rather than sparse salient decisions. Omitted11/12/17 units became protected uncertain/KEEP.
- All returned optional units had confidence0.5–0.8 against the unchanged0.9 gate. Removal value and safety confidence were conflated.
- Noninitial returned units used mostly sequential uncertain dependency chains; optional speech was mistaken for context required by surviving speech.
- Native v2 disabled independent source-guard enrichment. Three preapproved source-only cuts (Boxer lead-in, Lacy reaction, normal lead-in) were discarded at the variant builder, before a new safety failure.
- Adjacent accepted removals were coalesced into one gap. Tight treated the whole gap as indivisible when one part was redundancy and another optional setup. A focused fixture reproduced this all-or-nothing bug.
- Historical Anton29.25s/Boxer42.39s/Lacy59.38s outcomes include prepared source-only span inputs. They cannot be attributed solely to the old semantic prompt or fairly treated as equal-input automatic outputs.

Detailed unit classifications, confidence histograms, openings, dependencies, proof/payoff protection, proposed/held cuts and post-calibration counts: `artifacts/editor_brain_v2_1/diagnostics.json`.

## Response alternatives and final contract

Changed-only verbose records leave ambiguous omissions; full verbose records repeat fields and previously exhausted the2048-token output budget. Compact categorical rows and grouped category arrays were measured structurally. A live grouped-array experiment parsed0/4 responses: the model emitted overlapping categories and mutually removed support peers. That failed closed and is retained under `grouped_response_attempt/`.

Final wire contract:

```json
{
  "opening_unit_id": "u0",
  "payoff_unit_id": "u3",
  "unit_classes": {"u0": "required_core", "u1": "redundant", "u2": "required_context", "u3": "required_core"},
  "removals": [{"unit_id": "u1", "surviving_unit_ids": ["u0"]}],
  "dependencies": [{"unit_id": "u3", "kind": "antecedent", "requires": ["u2"]}]
}
```

Every supplied ID has one primary categorical slot: required_core, required_context, useful_optional, redundant, reaction, transition, filler_like or uncertain. The schema has exact source IDs,32 removal records/32 dependency records maximum, and the unchanged provider2048-token output budget. There is no eight-unit prefix cap. Canonical `semantic_edit_analysis_v2_1` expands this into existing per-unit fields, retaining v1/v2 readers and source-bound timing/word checks. Existing artifact filenames remain; the production retention checkpoint becomesv3.

The prompt compares information/functions across the surviving story: new facts, duplicated information, actual antecedent/causal necessities, proof/payoff, strongest self-contained opening and information gain/second. It separates semantic categories from removal safety and prohibits chronological neighbor chains. Supported removal intent maps to0.95 for the existing validator **as a categorical proposal tier, not a calibrated safety probability**;0.9 safety eligibility is unchanged. Every proposal still needs existing source/continuity/causal checks and final whole-variant validation.

Unknown/foreign IDs and conflicting category assignments fail closed. A proposal to remove the opening/payoff/protected units is held. Mutually deleted supporting peers are retained and audited. Unrelated valid annotations remain usable instead of discarding all source analysis.

## Information gain and independent evidence

`semantic_information_gain.py` reuses existing tokenization/duplicate-setup checks. It records content overlap, new content terms, new numbers, negation changes, fuller/exact duplication evidence, and content terms per second. It is **advisory only**; no threshold directly deletes speech. New profitability cannot be inferred redundant merely from growth/topic overlap.

Source-certified optional annotations can resolve a truly omitted or semantically optional unit, never explicit required/uncertain/dependent units. Confidence comes from the existing guarded proposal or high-confidence cached reaction evidence. Cached-reaction proposals still require no new number/entity/cause, safe continuity and the same packaged validation. Low-confidence/unverified reactions stay.

Adjacent cuts are evaluated at existing ASR unit boundaries so Tight can keep setup while removing its neighboring redundancy. Wordless gaps≤120ms between two already-approved deletions are coalesced; any overlapping ASR word prevents that coalescing. The combined variant is revalidated. This fixes a40ms silent video sliver found in the source-only Anton plan, without changing renderer/audio execution. A separate fail-closed boundary check prevents dropping the continuation of an unpunctuated clause ending in a connective/preposition; ASR segment boundaries are not assumed grammatical sentence boundaries.

Safe can remain original. Tight keeps required/uncertain information and removes certified low-information redundancy/reactions/transitions. Aggressive additionally permits supported optional setup and requires the same safety/core/context/payoff coverage. Critic eligibility/dominance/tie rules are unchanged; equivalent Tight/Aggressive plans prefer Tight.

## Frozen results

| Case | Original / Safe (s) | Tight (s) | Aggressive (s) | Winner | Safety |
|---|---:|---:|---:|---|---|
| anton | 100.070 | 100.070 | 89.806 | aggressive | safe |
| boxer | 70.940 | 70.119 | 70.119 | tight | safe |
| lacy | 61.180 | 59.380 | 59.380 | tight | safe |
| normal | 35.007 | 33.966 | 33.966 | tight | safe |

- Anton: Aggressive removes10.264s of optional enterprise-adoption material after the retained quantitative/profitability discussion. The preceding persona-list continuation stays to avoid leaving “a lot of” dangling. Tight keeps that optional setup; Safe keeps everything. Quantitative hook/proof/payoff remain. Unsupported reactions are held rather than forced.
- Boxer: Tight removes the0.821s redundant transition/question-check; direct-question opening and answer/context survive. Further comeback/setup is marked required or lacks support, so Aggressive ties Tight.
- Lacy: Tight removes the1.8s standalone reaction certified by existing Context Minimality. The chat introduction, offer, rent context and refund/payoff survive. Aggressive ties Tight.
- Normal: Tight removes1.041s of "That is incredible.". Cached source analysis records reaction confidence0.92. The question, numeric milestones and payoff remain. The first question is explicitly required by this model response, so the independently proposed later opening is not forced. Additional cached source evidence is hashed in the frozen result.

Artifacts: `frozen_winners.json`, `freeze_hashes.json` and per-case analysis/variants/Critic/retention plans.The initial29 artifacts were frozen before the first professional-reference read. A subsequent source-text safety audit found the dangling-clause bug; its repair used source words, not Gold. The replacement manifest explicitly records that reference access had already occurred; this was a source-only safety correction rather than a pristine blind rerun. The initial freeze/comparison is preserved under `superseded_before_clause_safety/`; the identical cached semantic responses were replayed and replacement29 hashes verified before refreshing the post-hoc comparison. No prompt/Critic tuning or Gold-derived cuts followed reference access. `gold_comparison.json` records post-hoc reverse-edit comparisons with existing alignment uncertainty; no winner/code was tuned using those comparisons. Gold duration is not a target.

## Measured latency

| Case | v2 semantic wall (s) | v2.1 model wall (s) | v2.1 input/output tokens | v2.1 prompt chars | parse (ms) | final safety (ms) |
|---|---:|---:|---|---:|---:|---:|
| anton | 28.087 | 20.806 | 2916 / 546 | 11266 | 0.682 | 261.688 |
| boxer | 26.655 | 9.661 | 3084 / 242 | 11702 | 0.553 | 158.895 |
| lacy | 28.420 | 11.593 | 3339 / 290 | 12463 | 0.699 | 328.523 |
| normal | 28.534 | 11.732 | 1546 / 352 | 6153 | 0.311 | 290.345 |

V2 uses the saved cold measurements for the same four cached transcript briefs; actual v2 wire chars were recovered read-only from the provider cache. Original v2 token counts were not captured and remain null. V2.1 actual token counts were captured from the existing Ollama HTTP responses. Input/model configuration is unchanged; prompt/schema differs. Model calls are one/story per workflow, zero/variant and zero/Critic. This is a four-case measured latency improvement, not a universal performance guarantee or a full-job benchmark.

The final deterministic calibration reused the identical primary-map responses from disk: no additional model HTTP calls. Its warm provider/parse measurements are explicitly separate from the earlier cold-model timings in `latency.json`. Final variant build2.3–7.1ms (including source-clause checks), Critic0.007–0.010ms, proposal + final safety159–329ms. Normal planning additionally uses existing cached source reaction evidence; the measured model prompt remains the same source-only brief.

## Validation and limitations

144 focused tests passed (one existing deprecation warning). They cover factual novelty, duplication, source-only reaction certification, omission resolution, explicit uncertainty/antecedent/causal/payoff protection, primary-map parsing, peer protection, atomic variant separation, tiny wordless gaps, one model call, failed-call fallback, Gold exclusion and Dataset immutability. No full suite, new ASR/source analysis, render, model installation or real job mutation.

Compression recovery is modest for Boxer/Lacy/normal. The model still marks22/25 Lacy units required, and unsupported reaction proposals remain held in Anton. English lexical/source guards are conservative heuristics; their pass is not a listening/blind-quality benchmark. More compact is not automatically better. Source-provided speech/timing uncertainty remains. No reorder execution or new Critic model was introduced. Existing cleanup/execution can still reject/fall back after the Critic.

Real Dataset files and the normal source-analysis SHA are checked unchanged; Git index stays unchanged. Existing dirty/untracked work is preserved. Task-added whitespace passes; global `git diff --check` retains pre-existing Studio.tsx/scoring-LLM whitespace errors. Graphify is updated via AST only. Nothing staged or committed.
