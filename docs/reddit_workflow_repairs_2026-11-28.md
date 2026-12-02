# Clipping workflow repairs — 28 November 2026

## What changed

This pass addresses concrete correctness defects connected to the research themes of moment selection, missing context, review workload and repeated renders. It does not establish better audience retention or eliminate the need to review video.

| Workflow problem | Implemented repair | Practical limit |
| --- | --- | --- |
| A failed model judgment changes the source moment | `candidate_pool` works on private context copies. Validated proposals can use the supplied context; original candidate bounds, text and scores remain unchanged. | Scores describe the original source seed, not a newly measured refined cut. |
| A payoff is treated as complete after losing its setup | Candidate construction gathers the declared setup for every included payoff, across seed origins. Unknown or missing setup remains an explicit dependency and blocks automatic selection. All declared setup IDs are considered instead of taking only the last three. | This relies on recorded semantic relationships. It cannot detect every unannotated dependency. Cross-story dependencies that cannot fit safely are held rather than automatically stitched together. |
| Surrounding context forces unrelated hooks and payoffs into a clip | Mandatory protection comes from the original seed and its explicit context contract. Neighboring beats are visible to the model without becoming mandatory. Candidates with no valid boundary options do not consume the two-candidate story quota. | Creator chapters are still optional future hints; this change does not implement chapter ingestion. |
| A short refinement and its long original are both counted as separate moments | Final portfolio selection also checks durable source-candidate identity. A valid refined moment can replace its original even when overlap metrics are low. | Presentation variants remain separate downstream; they do not become independent discovered stories. |
| A generated headline changes a number, unit or negation | Additional conservative checks preserve signs, currency/time/percentage units and explicit negation in the supporting source unit. Failed titles fall back to source excerpts. | English lexical checks are partial. They are not a semantic entailment model and may abstain on legitimate paraphrases. Human review still matters. |
| Provider errors break an otherwise usable batch | Malformed response shapes fall back safely. Invalid individual plan objects are rejected without losing valid neighboring plans. Boolean confidence is rejected. | No unbounded retry loop or additional inference was introduced. |
| Fallback headline is an unrelated setup preamble | Prefer the recorded hook when it is actually inside the selected source interval; otherwise use an available source excerpt. | A quoted excerpt is grounded, not necessarily a compelling marketing headline. |
| Transcript seeking is wrong after internal cuts | Review context now includes the saved `edit_decisions`. Player time, transcript seeking and event markers use the existing source/output mapping helpers. Removed speech is visually distinguishable and hidden by default. | Old outputs without mapping explicitly show the continuous-timing assumption. |
| Reviewing requires excessive scrolling/scrubbing | Review adds text search, optional removed-word visibility and a TXT export of retained speech with edited-clip timestamps. | This is not an SRT export or an ASR spelling-correction feature. |
| Concurrent requests corrupt project render metadata | One clip render per project can run in a backend process. Duplicate starts return HTTP 409. Success/failure releases the claim; progress/results carry job and clip identifiers. The editor ignores unrelated events. | This guard is process-local. Use one backend worker for tomorrow's smoke test; it is not a distributed job queue. |
| Moving jobs to the VM loses timeline context | Review resolves saved timeline metadata from a restored job's local `clips` directory when its original absolute path is unavailable. | Missing files remain missing; no detector, model or renderer is run to manufacture replacements. |

Selection prompt/cache policy was bumped to `clip-selection-v3.6-isolated-context-grounded-quantities`, so a resumed candidates stage does not silently reuse the previous selection policy.

## Evidence used and its limits

The existing research SQLite database was opened read-only. The new Gemini supplement under `IdeoGen-research/collection_2026/incremental_20261128` remains quarantined: three staged Reddit links were invalid. It was not imported or used as product evidence.

Examples from the previously collected native messages were checked against their saved message bodies before choosing the workflow priorities:

- [Repurposing workflow discussion, March 2026](https://www.reddit.com/r/ContentCreators/comments/1rx0ipa/how_do_you_handle_repurposing_long_videos_into/): source post `t3_1rx0ipa`, capture `883a8abf66b5cfa332bbb6ef4dbc5919c2f8f099d0c8fb421c29c37c74dc1205`. The author reports that selection still requires reviewing and culling. This motivates preserving useful source moments through provider failures instead of promising one-click perfection.
- [Reply about transcript-led review](https://www.reddit.com/r/ContentCreators/comments/1rx0ipa/how_do_you_handle_repurposing_long_videos_into/ob9apx0/): message `t1_ob9apx0`, capture `26915d16522d48f3d918a7ee4d3db9dccc72d04b2220e3ccc31932deda922809`. It describes transcript-based selection and choosing a small set of clips. Its product recommendation is a personal claim, not a measured comparison.
- [Positive clipping experience in the same discussion](https://www.reddit.com/r/ContentCreators/comments/1rx0ipa/how_do_you_handle_repurposing_long_videos_into/ob69zxu/): message `t1_ob69zxu`, capture `c9ed82162eebec6afd3e4b7821575f0cf32b509e38892b55a2dbdc6c4fdc311d`. Positive reports were retained as counter-evidence to blanket claims that automated tools never help. Its time/output claims were not independently reproduced.

These are examples from a convenience sample, not market prevalence estimates. Native and search-excerpt annotation totals overlap and must not be added as independent users. A quote matching a saved body verifies extraction, not the author's commercial independence or the truth of their claim.

Gemini performed a read-only code audit through MCP. Its first call timed out; the resumed call completed. The audit identified source/refinement duplication, over-protection of neighboring context and weak fallback-hook preference. Each relevant finding was checked against the code and received regression coverage; the report itself was not treated as proof.

## Local verification and limits

The new regression suites use synthetic timestamps, cached metadata and temporary files. They never invoke ASR, model inference, FFmpeg, media decoding or rendering. The browser test uses the bundled demo and an in-memory cut mapping; it makes no backend API requests.

Recorded local results: **88 Python tests passed, 1 Windows skip, 1 Linux-dependent test deselected**; **4 transcript/mapping unit tests passed**; **1 browser workflow test passed**, including the 390px/768px layouts, exported text and a seek after a removed interval. `npx tsc --noEmit` and `git diff --check` passed. These results apply to code/metadata behavior, not video quality.

Commands from the repository root:

```powershell
$env:PYTHONPATH = [string]::Join([IO.Path]::PathSeparator, @((Get-Location).Path, (Join-Path (Get-Location) 'pipeline')))
python -m pytest pipeline/tests/test_clip_plan_v2.py pipeline/tests/test_clip_selection_v2.py pipeline/tests/test_multiclip_portfolio_v1.py pipeline/tests/test_reddit_workflow_regressions.py pipeline/tests/test_review_context_mapping.py pipeline/tests/test_clipping_readiness.py pipeline/tests/test_story_semantics.py backend/tests/test_clip_render_jobs.py backend/tests/test_clip_render_workflow.py -q -k 'not persistent_generated_headline_manual_override_and_off'
node --test app/tests/reviewTranscript.test.mjs
node --test app/tests/reviewWorkflow.browser.mjs
```

`test_persistent_generated_headline_manual_override_and_off` reaches the existing Linux-only dataset registry (`fcntl`) and is excluded locally. `test_clip_render_workflow.py` explicitly skips Windows for the same reason. Run both on the Linux VM before accepting the backend integration. No shim was added to make Windows results appear equivalent to Linux.

TypeScript is checked with `npx tsc --noEmit` from `app`; no production build or video generation is required. `git diff --check` checks patch whitespace. The repository-requested `graphify update .` was attempted, but Graphify is not installed on this laptop.

## Tomorrow's VM smoke test

1. Transfer the complete working tree changes, including new untracked source files and tests. A Git clone of the old commit alone does not include these changes. Keep restored jobs/data separate from source code and preserve the existing migration runbook.
2. Run the metadata suites on Linux without the Windows exclusion:

   ```bash
   PYTHONPATH=.:pipeline python -m pytest \
     pipeline/tests/test_clip_plan_v2.py pipeline/tests/test_clip_selection_v2.py \
     pipeline/tests/test_multiclip_portfolio_v1.py pipeline/tests/test_reddit_workflow_regressions.py \
     pipeline/tests/test_review_context_mapping.py pipeline/tests/test_clipping_readiness.py \
     pipeline/tests/test_story_semantics.py backend/tests/test_clip_render_jobs.py \
     backend/tests/test_clip_render_workflow.py -q
   ```

3. Start one backend worker and the frontend using the project's normal VM startup configuration. Open `?demo=0` explicitly so sample projects cannot be mistaken for real results. Do not copy Windows `node_modules` or a Windows virtual environment into Linux.
4. For each restored source job, run the read-only check:

   ```bash
   python scripts/check_clipping_readiness.py --job-dir /path/to/restored/job
   ```

   Exit 2 means metadata/files need attention. `ready_for_vm_render` means the metadata is sufficient to attempt the next VM step; `ready_for_visual_review` means saved outputs and mapping exist. Neither status certifies real decodability or editorial quality.
5. Start with one short conversational source and a small clip count. Then compare a cached longer source containing several topics. Save new outputs separately from any benchmark/reference truth. Do not automatically publish.
6. Review the opening, antecedents, complete answer/payoff, ending, names/numbers, face crop, subtitle placement, audio joins and transcript seeking. Record approval/rejection and concrete reasons. Check one deliberate duplicate render request returns 409, then verify a new request is accepted after completion/failure.
7. Record wall time and the number of clips worth keeping. Use these observations to decide whether quality improved. Do not translate a rule score or passing metadata test into a claim about views or virality.

The laptop did not run video analysis, downloads or renders during this repair pass. Remaining work is the Linux integration run and actual visual/audio review on the VM.
