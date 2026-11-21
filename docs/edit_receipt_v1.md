# Edit Receipt v1

## Ownership and scope

`ideogen_pipeline.edit_receipt.build_receipt` is a read-only, reusable projection over recorded semantic analysis, variants, Critic, execution, EditTimeline and render QA. It does not select a winner, invoke a model, retrieve references, render, or write Dataset records. Production-wide wiring is deferred. The frozen benchmark runner is `pipeline/benchmark_rendered_edits.py`.

## Contract

`schema_version: edit_receipt_v1`; stable `receipt_id` hashes the supplied evidence, including measured execution provenance. Identical inputs produce identical receipts. Unknown facts remain null; no wall-clock timestamp is synthesized.

| Section | Recorded facts |
| --- | --- |
| source | Canonical identity if known, source artifact/job IDs, media path, candidate/story IDs and source window |
| selection | Existing score, reason, evidence and prompt/model provenance; absent rationale explicitly unknown |
| semantic_analysis | Unit categories/dependencies, protected IDs, proposed cuts, held semantic proposals, proposal rejection stage and execution-rejected cuts |
| variants | Safe/Tight/Aggressive duration, eligibility, safety state |
| critic | Exact frozen winner, fallback, reasons, uncertainty and per-dimension evidence |
| execution | Exact retained source milliseconds, executed removals, frozen winner spans, cleanup evidence, internal joins and explicit fallback state |
| references | Operation `retention_reference`, eligibility evidence supplied by retrieval, `USED` or explicit `NONE` |
| presentation | Actual template/caption/headline/layout/camera/B-roll state |
| qa | Stream durations/sync, black intervals, join states, fallback, publishability and unscored human rubric |
| provenance | Input/output hashes, semantic/planner/renderer versions, model identifier and recorded runtimes |

Receipt generation rejects an unsafe/ineligible selected variant, invalid/reversed/overlapping spans, timeline/execution disagreement, or unexplained changes from the frozen winner. Mechanical removals and an explicitly recorded original fallback remain distinguishable. Failed safety cannot be relabeled as an executed winner. A receipt records approval evidence; it does not grant eligibility itself. A generated reference never acquires professional trust from appearing in a receipt.

The benchmark has no verified canonical SourceIdentity in its saved inputs. Receipts preserve the existing source signature/job ID separately and leave canonical identity null. No probable/unresolved source is merged.

## Join audit

`audit_joins` reuses cached ASR timed words and their speaker/confidence fields. Each join records the source gap, output timestamp, adjacent words, wordless padding, speaker change, audio crossfade, and supplied waveform measurements. The runner measures 80ms source windows and 240ms rendered windows at48kHz, including maximum sample step within40ms of the nominal join relative to local RMS. RMS is a measured signal, not verified silence/VAD or subjective naturalness.

- **REJECT:** ASR word straddles a cut by more than12ms, or an unpunctuated clause ends in a dangling connective/preposition. These are conservative audit vetoes; they do not change the semantic plan.
- **REVIEW:** missing timing/speaker/waveform evidence, adjacent ASR alignment confidence below0.8 or unknown, or a rendered waveform step above6× local RMS. This acoustic threshold is a review heuristic, not a learned naturalness detector.
- **CLEAN:** adequate recorded boundary evidence and both measured source windows below0.003 RMS. This means the deterministic audit found a quiet join, not human approval.
- **LIKELY_CLEAN:** supported boundaries and no detected violations, but speech rather than quiet joins still require listening.

Any REJECT or failed render QA makes publishability **FAIL**. Otherwise publishability remains **REVIEW** until playback review. Speaker changes are reported, not automatically rejected. Unknown speaker IDs stay unknown. A20ms non-overlapping fade is supplied through existing Safe Edit/EditTimeline execution; no new audio treatment is implemented.

## Playback rubric

Rate each dimension independently from1–5 and mark PASS / REVIEW / FAIL. No combined quality or virality score. Unreviewed ratings are null.

| Dimension | Playback question |
| --- | --- |
| Hook | Does it start strongly? |
| Clarity | Is the story understandable without missing context? |
| Continuity | Do cuts preserve semantic continuity? |
| Pacing | Does the story move efficiently? |
| Payoff | Does it reach a satisfying result? |
| Audio | Do joins sound natural? |
| Ending | Does it finish deliberately? |

Use1 for clearly broken,3 for usable but needs work,5 for convincing professional execution. PASS requires a satisfactory dimension, FAIL a concrete defect, REVIEW missing/ambiguous evidence. These human decisions are not populated from model scores or waveform metrics.

## Limitations

ASR timing/confidence and clause checks cannot establish phoneme integrity, emotional intent, causal completeness or natural audio. The clause heuristic is deliberately limited; passing it does not establish grammar. The receipt retains hash references to full artifacts rather than becoming a replacement trace store. Existing historical artifacts are read unchanged. Actual subjective playback scores remain pending.
