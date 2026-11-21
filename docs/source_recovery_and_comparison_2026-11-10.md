# Source recovery and local comparison, 2026-11-10

The original full episodes were recovered from `/data/IDEOGEN/sources.rar`. Both byte hashes match the supplied evaluation fixtures. These files remove the need to approve an equivalent cached copy before running fresh processing.

## Source identity

| Source | Exact SHA-256 | Extracted file |
| --- | --- | --- |
| Lacy | `64be8de9d6a1db7ca1119dd6c13be08af842bd99f63723cfb0817aced6f474d8` | `source_media_v5/sources/Lacy on Mark Wahlberg Controversy Clix CORE His Rise to Streaming Fame.mp4` |
| Teofimo | `2fdc321a2cb8ec96cb60056ce2710ffbd36926f346cd7872149f93f5b0a9c926` | `source_media_v5/sources/Teofimo Lopez on Fighting Ryan Garcia Predicts Garcia vs. Benn Floyd Mayweather FaceTime.mp4` |

Archive paths were checked before extraction. Existing media was not overwritten. The existing Git ignore rules exclude MP4 media.

## Cached Teofimo evidence

The cached MKV SHA-256 is `61900cc7754be1ffa64fe17c34a830c68a5c1f69bb012e22a668f4fe97e88df8`. Its six sampled audio anchors have normalized correlations between 0.9926 and 0.9955, all with offset −0.03625 seconds. Measured drift is zero; decoded audio duration differs by 0.039125 seconds.

This passes the supplied numerical criteria. It is **sampled audio evidence, pending human review**. Six windows cannot establish identical content between windows or visual equivalence. No fixture or media-equivalence review was approved automatically. Fresh jobs use the exact original MP4s.

The verifier lives in `pipeline/ideogen_pipeline/evaluation/equivalent_media.py`. It uses centered normalized correlation, unrounded measurements, bounded decode time, disk-backed decoded audio, and file hashes checked before and after analysis. Replay accepts an alternate hash only when evidence passes the numerical gates, the verification binds both hashes, a named reviewer has approved it with a date, and timestamps explicitly use the reference basis. Candidate and provenance source identities must agree.

## Local inference

Ollama was installed in `/home/mike/.local/opt/ollama-v0.40.16`, linked at `/home/mike/.local/bin/ollama`, and started on `127.0.0.1:11434`. The release archive was checked against its published SHA-256 before extraction. The configured model, `qwen3:8b`, was downloaded and completed a real generation request. This is a user process, not a boot-time system service.

Installation follows the [official Ollama Linux documentation](https://docs.ollama.com/linux). Release metadata, installation evidence and logs are saved outside the repository with the comparison artifacts.

## Comparison protocol

The isolated application home is `/home/mike/ideogen-equivalence-2026-11-10/runtime`. Historical jobs and the live application database are not resumed or modified. Existing model weights are shared through a symlink; job data and inference caches are isolated.

Fresh ingest, Whisper small ASR with forced alignment, speaker diarization, event detection and clipping evidence run once per original source. Their checkpoints and side artifacts are copied into separate thesis-off and thesis-on jobs. Both branches run canonical stages through safe edit execution on the full 12-candidate portfolio. One shared source candidate per source, preferring an actual thesis annotation, is then inherited into separate review jobs for new camera analysis, presentation planning and rendering. The review render uses the existing renderer at 720×1280. The default 2160×3840 software-render attempt was interrupted after its cost became clear; it remains recorded separately and is not a completed full-portfolio render. Optional post-render source analysis is excluded.

Settings, environment switch, source hash, Git revision, and a hash manifest of the dirty Python source are recorded. A compressed copy of that source is retained for replay. Each review job records the exact parent checkpoint hashes and selected candidate; inherited analysis is explicitly distinguished from newly executed camera and rendering stages.

The off/on branches compare complete selection and editing behavior. Because selection can choose different moments, this alone does not isolate an editing effect on identical candidates. Human preference and faithfulness review are still required. Historical saved candidates are classified as exposed baseline artifacts with unknown producer revision; they are not new-run or generalization evidence.

`comparison-jobs.json` and `comparison.log` record the initial jobs and render failures. `comparison-summary.json` incorporates the repair results. Exact LLM prompts, schemas, generation options and parsed responses are in `llm-requests/<job-id>/`.

## Defect found by the real run

The initial Qwen selection response put `story_id` values into `story_unit_ids`. All three plans were rejected as unknown retained units. The source-only prompt had referred ambiguously to story/unit IDs and left boundary strings unconstrained. The failed attempt, model cache and source snapshot are preserved.

The prompt now distinguishes candidate identity, story grouping and speech-unit identity. Boundary IDs, thesis-basis IDs, spine IDs and digression IDs are constrained to supplied semantic-unit IDs in the response schema. Boundary lists contain one or two IDs. Existing per-candidate validation still rejects another candidate's units and unsafe context/payoff trimming. Prompt version `clip-selection-v3.2-semantic-boundary-ids` invalidates previous selection caches. Both comparison branches use this same fix. Regression tests exercise both thesis settings.

## Completed comparison

| Source and setting | Candidates sent to Qwen | Accepted selection plans | Selected clips | Accepted retention responses | Executed semantic cuts | Executed micro cuts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lacy, thesis off | 3 | 1 | 12 | 11 | 4 | 16 |
| Lacy, thesis on | 3 | 0 | 12 | 11 | 4 | 16 |
| Teofimo, thesis off | 4 | 0 | 12 | 12 | 3 | 1 |
| Teofimo, thesis on | 4 | 0 | 12 | 12 | 3 | 1 |

Both thesis-on runs rejected every selection plan, primarily because the proposed boundaries trimmed required context or payoff. They used rule-based portfolios, and zero thesis annotations reached retention. The current evidence therefore covers selection and validation, with the effect of thesis-guided editing still unmeasured. All 48 selected candidate payloads passed replay input validation against the original source hashes, semantic units and saved provenance.

Fresh forced alignment produced 7,756 words for Lacy and 6,177 for Teofimo. Reconstructing the rule-based pools from saved inputs yielded 424 broad seeds and 64 deduplicated candidates for Lacy, and 337 and 51 for Teofimo. The model request cap reduced those pools to three and four candidates respectively. For the Lacy edit around 1,432–1,526 seconds, some reconstructed candidates overlapped the reference region and the selected portfolio contained no overlap. The packet includes reference region coverage for each stage. These are timing diagnostics from unreviewed reference intervals.

## Render repair and review clips

The initial 4K render attempt and the 720×1280 matched previews stalled after camera crop dimensions changed. At low resolution, the same command completed with a static crop and stalled again with dynamic crop and the sound effects removed. Reissuing the software scale dimensions after each crop-size change let the complete graph finish. The renderer now sends those commands on its software scale path while preserving the zoom trajectory. A regression test that timed out before the fix now verifies all 100 frames and checks output duration and audio/video synchronization.

All four matched previews completed after repair. They share the same source interval within each pair, with zero internal cuts in each preview. The Lacy pair has different headlines. The additional Teofimo preview executed three semantic cuts totaling 8.565 seconds and rendered at 41.84 seconds. Its timeline flags possible camera conflicts at the first and third joins.

| Join in preview | Removed interval in original | Camera conflict |
| --- | --- | --- |
| 8.928 s | 367.109–369.812 s | Flagged |
| 26.203 s | 387.087–389.668 s | None flagged |
| 39.525 s | 402.990–406.271 s | Flagged |

The reference fixture labels the third removed interval as kept. Its alignment review and the listening and viewing review of the joins remain pending.

## Delivery and cleanup

Delivery tests cover the extensions observed under historical jobs: ASS, CMD, JPG, JSON, MKV, MP4, NPY, PNG and WAV, plus supported M4A and WebP. Public media and caption/transcript artifacts work; internal CMD and NPY files remain blocked. An inventory is evidence for tests, not automatic permission to serve every extension.

Three zero-byte duplicate Lacy extracts were removed only after verifying their intact counterparts against the supplied edited-file hashes. Their paths and counterpart hashes are recorded in `empty-duplicates-cleaned.json`. Intact edited files are unchanged.

Focused verification totals **139 passing tests** across two runs. The equivalence, replay, delivery and correctness run passed 70 tests. The renderer and layout run passed 69 tests with three slow tests excluded. `git diff --check` passed. The graph refresh could not run because `graphify` was unavailable.

## Artifact directory

`/home/mike/ideogen-equivalence-2026-11-10` contains the isolated jobs and the comparison runner. `ideogen-review-clips.zip` contains the two pairs and the edited sample. `ideogen-comparison-evidence.zip` contains the run data, prompts, timelines, source snapshots, changed files and test logs. The evidence archive also contains the condition key for interpreting the A/B filenames after review.
