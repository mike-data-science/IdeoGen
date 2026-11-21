# Editor Brain Rendered Benchmark v1

## Frozen protocol

Inputs are `artifacts/editor_brain_v2_1/frozen_winners.json` and `freeze_hashes.json`. All29 manifest hashes were verified before execution and after completion; copied ASR hashes and cached source/media binding were also verified. Current-task execution makes **zero semantic/model/ASR/source-analysis calls**. Existing micro cleanup and Safe Edit operate on copies in `rendered/<case>/`, followed by canonical `resolve_timeline` → `renderer.render_timeline`.

The v2.1 manifest already records a prior source-only clause-safety replacement after the initial Gold comparison. That chronology is preserved, not relabeled: this task accepts the final frozen inputs exactly and performs no tuning. The original manifest and decisions are immutable.

Run from the repository root:

```sh
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_rendered_edits.py
```

Cached media only. Minimal presentation is the complete original source frame, fitted without distortion inside a1080×1920 canvas, black matte, no headline/captions/logo/dynamic layouts/B-roll/motion. The explicit existing `free` source crop bypasses the legacy camera's portrait pre-scale. Initial test configuration without it stretched landscape content; this was corrected in benchmark configuration without changing production renderer or Editor Brain. A frame contact sheet verifies intact source framing.

## Rendered results

All frozen winners were **exactly executed**: no additional micro cuts, no original fallback, no changed selection. Compression below means fraction of original duration retained.

| Case | Original(s) | Winner/timeline(s) | Retained | Saved(s) | Video/audio(s) | A/V delta(ms) | Render(s) |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| Anton |100.070|89.806|89.74%|10.264|89.800 /89.779|21|15.050|
| Boxer |70.940|70.119|98.84%|0.821|70.080 /70.075|5|9.503|
| Lacy |61.180|59.380|97.06%|1.800|59.360 /59.348|12|7.717|
| Normal |35.007|33.966|97.03%|1.041|33.920 /33.911|9|7.217|

Stream durations are measured; they differ slightly from millisecond timeline intent due to encoded/frame timing. All existing stream/sync gates passed; no sustained black media intervals detected. Intentional black matte is not a black-source failure. These gates do not prove professional editing quality.

Outputs: `artifacts/editor_brain_v2_1/rendered/{anton,boxer,lacy,normal}.mp4`. Each corresponding subdirectory contains EditTimeline, winner retention plan, execution/safety artifacts, receipt, validation and4s `join_0.wav`. `contact_sheet.jpg`, `structural_comparison.json`, `data_safety_verification.json` and focused test results are alongside them. Machine-readable measurements: `artifacts/editor_brain_v2_1/benchmark.json`.

## Internal joins

Every winner has one internal semantic cut and zero micro cuts. No audited boundary intersects a recorded ASR word and no dangling-clause veto fires. All four remain **REVIEW**, not certified publishable.

| Case | Join at output(s) | Removed source(s) | Adjacent words | Audit | Reason |
| --- | ---: | --- | --- | --- | --- |
| Anton |83.245|400.825–411.089|companies. → And|REVIEW|Speaker IDs absent; following alignment0.677 |
| Boxer |11.591|357.411–358.232|you. → Do|REVIEW|Speaker IDs absent; following alignment0.0 |
| Lacy |46.481|1509.241–1511.041|it. → He|REVIEW|Speaker IDs absent |
| Normal |25.942|135.206–136.247|300. →300|REVIEW|Speaker1→0; following alignment0.557 |

Normal removes **“That is incredible.”** and retains the full opening question, quantitative answer, “300 million ARR” and ending. Source grammar is intact around the removed standalone reaction, whose recorded source role is reaction with confidence0.92 and no new entity/number/cause. The adjacent repeated300 is an existing speaker restatement, not generated speech.20ms non-overlapping audio fade executes; maximum measured waveform step near the join is0.439× local RMS. No large-step flag fires. **No auditory playback certification:** naturalness and possible consonant loss cannot be established from this signal or low-confidence ASR. Listen to `normal/join_0.wav` at the4s extraction or the MP4 at25.942s. The frozen normal opening remains a long interviewer setup; this task does not revise it.

## Current / historical / professional comparison

Historical source-only decisions and professional reverse artifacts were loaded for this comparison only after all current renders. No winner was changed afterward.

| Case | Current(s)/spans | Historical(s)/spans | Professional(s) | Comparability |
| --- | --- | --- | ---: | --- |
| Anton |89.806 /2|29.250 /2|39.300|Historical input includes prepared retained spans; professional opening/window and partial alignment differ |
| Boxer |70.119 /2|42.390 /4|32.740|Historical input includes prepared retained spans; professional opening/window and partial alignment differ |
| Lacy |59.380 /2|59.380 /2|39.311|Historical input includes prepared spans; professional begins later and alignment remains partial |
| Normal |33.966 /2|22.312 /2|N/A|Same candidate, different policy; older plan begins later, current keeps model-required question |

Current retained milliseconds:

- Anton: `[317580,400825]`, `[411089,417650]`.
- Boxer: `[345820,357411]`, `[358232,416760]`.
- Lacy: `[1462760,1509241]`, `[1511041,1523940]`.
- Normal: `[109264,135206]`, `[136247,144271]`.

`structural_comparison.json` records exact historical spans/opening times, current opening transcript and Critic payoff-preservation evidence, and professional approximate source runs/hook/payoff evidence. Professional spans coalesce adjacent matched alignment windows within300ms only for comparison; unmatched regions remain unknown. Professional duration/original-window ratios are descriptive, not quality targets. Historical payoff is not independently revalidated here. No professional reference matches the normal story. The14s approved generated vibe-coding short is a different story and was not substituted as Gold.

## Runtime provenance

The benchmark invokes no semantic model. `benchmark.json` explicitly distinguishes prior cold semantic measurement from current render execution. Prior model latencies: Anton20.806s, Boxer9.661s, Lacy11.593s, Normal11.732s; one call per story. Saved final replay build/safety/Critic timings are retained with their recorded basis, not presented as new measurements or a fresh semantic speedup. Current render wall times appear above; cleanup wall time is recorded in each receipt.

## Validation and safety

63 focused tests passed: receipt, Safe Edit, EditTimeline, production cleanup and the existing two-range render/sync regression. A real frozen normal-plan execution test prohibits semantic/provider calls and Gold reads, and writes into a temporary fixture output. Tests cover deterministic receipt, unsafe winners, empty/mismatched execution, missing references, proposed/executed/refined removals, open clauses, crossing/low-confidence words, speaker changes, A/V recording and frozen/Dataset integrity.

59 protected files/media were hashed before/after and unchanged, including Dataset registry, Library identity/intake, real job artifacts, source media, source ASR and manifest.29 frozen decision hashes also remain unchanged. No production plan logic, renderer, selection or presentation implementation changed. Graphify AST update completed. Full `git diff --check` retains pre-existing CRLF whitespace reports in Studio.tsx and scoring/llm.py; new task files have no trailing whitespace. No frontend changes/build. Nothing staged or committed.

## What remains unproven

No human1–5 ratings have been invented. Every receipt contains the separate Hook/Clarity/Continuity/Pacing/Payoff/Audio/Ending rubric with null ratings and REVIEW. Missing diarization and low confidence prevent definitive acoustic certification. Sparse compression alone does not demonstrate professional pacing, and a valid render is not proof of publishability. Production-wide receipt wiring is intentionally deferred.
