# Clipping MVP — Better Selection + Hook Text v2

## Audit and change

The active path is cached source/story semantics → `CandidatesStage` story-aware rule seeds → deterministic compression → SafeEditExecution → `ScoreStage` portfolio pass-through → camera → renderer/EditTimeline. It previously made zero LLM calls on this path, frequently selecting isolated 2–8 second claims. The legacy no-story path still uses generic T1 scoring and per-finalist deep/vision/music calls; it remains compatible.

`candidates/clip_plan.py` now adds one versioned `clip-selection-hook-v2` batch using the configured Gemini/Ollama client. Validation used installed **Qwen3 8B**, thinking disabled; no Gemini key was configured. It supplies surrounding cached story context, including lower-ranked stories, instead of judging isolated sentences alone. Rules discover moments; the model selects stories and separately proposes edit construction.

Prompt criteria: curiosity/question/contradiction/supported claims; clear subject, minimum causal setup, escalation/proof, satisfying payoff; avoid greetings/repeated setup, preserve antecedents; short-form clarity and grounded 4–9 word headlines. Conservative editing hints are static policy guidance, not universal viral claims. Gold/Dataset records are not dynamically used or changed.

## Contract and safeguards

`clip_plan`, schema_version 2: source_candidate_id; source_start/end; retained_spans; optional_removal_candidates; variant; hook_type/text/source_basis; minimum_context_reason; payoff_reason; titleability; discussion_potential; confidence; planned_duration_s; headline_adjustments; provenance (prompt/model/backend).

Source timestamps come only from cached semantic-unit boundaries. Unknown IDs, protected context/payoff trimming, invalid confidence and unsupported numeric claims are rejected. Source-basis IDs resolve to exact transcript quotes. Numeric abbreviations resolve to recorded quantities. Overlong hook sentences can use a short generated title suggestion; unsupported timing qualifiers are removed. Vague pronoun titles can use recorded semantic summaries with their source quote. Available preceding context is retained for pronouns/mid-sentence starts.

At most two variants per story and ten plans, from up to 16 candidates capped at 16K input characters. Ollama gets a 16K context window and at least 4096 output tokens; context options enter the existing cache key. Without an explicit minimum, sub-10s model proposals are rejected. Configured duration limits win.

Conservative variants keep all internal content. Only omissions with confidence >=.85 are proposed; existing compression cut-value/join guards and SafeEditExecution remain authoritative. Proposed spans may differ from final safe retained ranges. A compression lookup bug was corrected: story records holding IDs now receive actual semantic units, restoring hook/context/payoff protection. Provider failures preserve the old portfolio with honest source-excerpt headline fallback and unknown confidence.

## Hook wiring

New generation defaults and Creative Setup use automatic generated titles rather than persisting `YOUR MOMENT`. Manual overrides and explicit off remain authoritative. The existing editable EditTimeline headline track spans the complete output and carries candidate/prompt/model/source-basis provenance. Both initial generation and manual rerender pass the plan; older deep-pass headlines are supported.

Existing normalized top-area placement (.5,.12) stays separate from default captions (.5,.75). This is safe-area placement, not proof of face avoidance; visual render review is still required. Creative Setup's existing safe-compression option now defaults on; explicit off preserves a continuous cut. Caption/B-roll implementation was not changed.

## Cached-source plans

These are editorial proposals, not measured quality improvements. Each bundle contains old/new openings, validation outcomes, compression plans, and resolved EditTimeline documents.

| Source | Old selected range | New selected range | Headline | Planned duration |
|---|---|---|---|---|
| 2979.0s | 910.046–917.930s | 910.046–943.937s | Lovable Lets You Build a Software Product | 33.89s |
| 2979.0s | 840.490–844.754s | 829.697–855.766s | Alan Built a $1M Revenue Business in 5 Months with Lovable | 26.07s |
| 28.1s | 1.581–4.083s | 0.000–10.528s | How'd you fix the hair? It was bad. | 10.53s |
| 28.1s | Not previously selected | 10.668–28.001s | How hair was fixed | 17.33s |

Bundles: `artifacts/clipping_mvp_v2/20261009-112552-7c0100.json` and `artifacts/clipping_mvp_v2/20261009-180056-e1aa2a.json`. Four conservative plans survived. Retention variants are supported but not forced without a safe omission. The normal source has cached ASR errors; these were not silently repaired.

## Latency, validation and safety

The rule-only path adds one batch, so this is not a speed saving against zero calls. Bounded uncached evaluation took approximately 64s for the long source and 26s for the normal source; cached re-evaluation <.1s each. It avoids the legacy per-candidate/deep/vision/music call fan-out. ASR/story/visual/audio and media were reused.

46 focused tests passed (selection/compression/EditTimeline/mocked LLM); three media/render tests excluded. Frontend production build passed with the existing bundle-size warning. Required AST-only Graphify update performed. Real ingest/ASR/diarization/source-analysis/settings hashes stayed unchanged; no Gold/reference changes, downloads, analysis reruns, training, media rendering, staging or commits.

## Exact next smallest render task

Render the four validated plans into a NEW test output directory using existing Camera/Render stages and cached source media/ASR. Do not rerun selection or source analysis, overwrite source jobs, or change reference records. Bundle camera trajectories are intentionally empty until the existing camera stage resolves them. Inspect opening, ending, joins and headline/face/caption overlap before claiming quality gains.
