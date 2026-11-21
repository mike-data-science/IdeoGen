# Review repairs and controlled editing replay

The earlier review clips exposed a loss of claim support and an ineffective thesis comparison. This pass adds source-support checks to the production editor, retries degenerate class maps, batches candidate selection, measures the final encoded audio, and produces a current source archive with per-file hashes.

## Findings checked against saved artifacts

- Pair 02 is byte-identical. Pair 01 has identical decoded audio and zero internal cuts in both files. Those pairs cannot establish an editing preference.
- The old executed Teofimo edit overlaps 5.123 seconds of the 24.920 scored removal seconds and removes 3.281 seconds from 30.910 scored kept seconds. The calculation excludes a 0.3-second band around reference boundaries. The source was exposed during development and the alignment review remains pending.
- The conditional line at 402.990–406.271 seconds was removed before speech beginning with “Because if…”. The new source-support check rejects those saved retained spans.
- The saved set has 48 retention responses. Two are literally all “reaction”. Two others contain eight “reaction” and two “required_core” labels. Reaction accounts for 33.24% of all raw labels.
- The base job setting was 512 output tokens. Selection requested `max(4096, job_limit)` with a 16,384-token context. Retention requested 2,048 output tokens with an 8,192-token context. The request values applied. Stage provenance now records those effective options.

`review-findings-verified.json` and `old-response-audit.json` contain the underlying measurements and request locators.

## Production changes

### Source support and executed joins

`edit_integrity.py` checks headline-basis IDs, required context, payoff IDs and thesis spine IDs against retained speech. It also supports older plans that store the headline basis as a source quotation. Deleting a condition or qualification requires an exact surviving copy. A new join beginning with a causal connective is held for review.

The editor checks each model deletion before adding it to the proposal, each completed variant before the Critic chooses, and the executed spans after micro cleanup. The final execution stage records `source_support_check`. These checks cover explicit source support and qualification joins. They do not establish complete semantic equivalence of every possible edit.

The Teofimo replay retains the conditional line. Its fixed candidate still ends at 408.572 seconds, while the reference edit continues to 416.9 seconds. That selection-boundary issue remains open.

### Model responses and provenance

A substantial story classified entirely as reaction, transition or filler receives one corrective retry. A second collapse abstains. Invalid dependency contracts also abstain and now appear in the decision trace. Each call records the attempt details and effective generation options. Omitted and failed decisions preserve source speech.

Durable IDs are ordered before serializing thesis maps, making repeated prompt construction stable.

`replay-code-manifest.json` identifies the code used to produce the editing replay. Two modules changed afterward: the selection prompt's protected-role flags and the final-audio gain correction. The fixed-candidate editing replay does not execute selection or rendering. Selection regression tests and real final-audio checks cover those subsequent changes; the source archive identifies their final hashes.

### Candidate selection and portfolio tracing

Candidate requests are batched across the eligible pool instead of stopping after the first request-size cap. Each request contains at most six candidates and targets a 16,000-character payload budget. A single larger candidate stays intact in its own request. The existing two-candidates-per-story limit still applies.

The model sees the same protected hook/payoff/reveal units that boundary validation enforces. Each saved candidate has a `portfolio_trace` entry with its source range, model inclusion, validation error and actual portfolio attempts. Batch errors appear in the request diagnostics. Selection generation metadata is carried into scoring provenance.

The regression tests exercise 20 candidates across multiple calls. A full-source selection recall and latency benchmark remains pending.

### Final audio

The production render stage meters the completed audio mix after presentation effects. When correction is needed, it applies measured two-pass normalization while copying the encoded video, then measures the AAC result again. It checks loudness within 0.5 LU of the target and encoded true peak against the configured ceiling with a small tolerance. The implementation reserves headroom for AAC intersample peaks. A bounded second encoding attempt adjusts gain within measured peak headroom and reuses the normalized PCM audio.

The two previously supplied previews measured −12.15 and −15.15 LUFS. Corrected copies measured −14.20 and −14.10 LUFS, with true peaks of −1.33 and −1.52 dBTP. Encoded-video stream hashes matched before and after correction. `final-mix-verification.json` records both passes. A real TOKEN2049 render initially failed at −14.94 LUFS; the PCM gain correction produced −14.39 LUFS and −1.16 dBTP with the encoded video unchanged (`token2049-audio-regression.json`). The measured fields follow the [FFmpeg loudnorm documentation](https://www.ffmpeg.org/ffmpeg-filters.html#loudnorm).

## Fixed-candidate replay

Both conditions receive the same candidate, transcript, source identity and generation settings. The thesis-on condition receives a curated source quotation and explicit support IDs only in retention. The quotations and their full basis pass source-grounding validation. These annotations are development fixtures curated by the coding agent, with human review pending.

An earlier automatic annotation attempt selected a filler quotation. Its results are preserved as `model-thesis-replay-results.json`. Automatic thesis quality remains open.

The replay uses six cases across four episodes. Teofimo and three Lacy windows use the saved source evidence. Two additional full episodes were found in the local cache, a TOKEN2049 discussion and Mike Tyson. Their cached transcript producer revisions are unknown and recorded as such. Their media hashes were computed from the available files.

| Case | Baseline duration | Thesis duration | Review gate |
| --- | ---: | ---: | --- |
| Teofimo | 50.391 s | 45.107 s | Changed edit |
| Lacy food-ranking window | 28.974 s | 28.974 s | Unchanged edit |
| Lacy photo-story window | 47.729 s | 47.729 s | Invalid model dependency contract and unchanged edit |
| Lacy college window | 51.961 s | 51.961 s | Unchanged edit |
| TOKEN2049 | 50.898 s | 51.979 s | Changed edit |
| Mike Tyson | 32.660 s | 32.660 s | Unchanged edit |

The Teofimo thesis version executes two cuts totaling 5.284 seconds and preserves the conditional claim. The TOKEN2049 thesis version keeps a sentence the baseline removed. Different duration alone does not establish preference or faithfulness.

For Teofimo, those internal cuts still overlap only 5.123 of the 24.920 scored reference-removal seconds (20.6%). They remove zero scored reference-KEEP seconds internally. The fixed candidate itself omits 8.028 scored KEEP seconds at its boundaries, including the later resolution. The FaceTime side story remains. `controlled-human-overlap-diagnostic.json` separates internal cuts from boundary omissions; all figures remain exposed, unreviewed diagnostics.

The reviewer ZIP writer requires matching source, candidate and transcript hashes, an accepted mapped thesis, different executed spans and different media bytes. It withholds the other four cases. Only the changed Teofimo and TOKEN2049 pairs are rendered for comparison, at 720×1280. The pairs retain the same headline and presentation settings within each comparison. Their condition keys and full timelines are in the evidence package.

The final Teofimo A/B files measure −14.18/−14.20 LUFS and −1.79/−1.69 dBTP. TOKEN2049 A/B measure −14.39/−14.33 LUFS and −1.16/−1.04 dBTP. These are measurements of the delivered encoded files.

## Checks and remaining work

The targeted suite passed 178 tests and skipped one. Three previously recorded failures remain in the omitted-reaction, optional-reaction and stronger-opening cases. A final selection-focused run passed 33 tests, including the protected-role payload correction and rejection of identical reviewer media. After the PCM gain correction, all 16 audio and render-entrypoint tests passed. These runs overlap and should not be added together. `tests-final.txt`, `tests.xml`, `selection-tests-final.txt` and `audio-tests-final.txt` record the exact results. The full repository suite was not rerun in this pass.

`git diff --check` passed. `graphify update .` could not run because the executable was unavailable.

The reference alignments, listening review, clip preference and automatic thesis quality still require evaluation. The Lacy photo candidate covers only part of the reference story, and the fixed Teofimo candidate omits the later resolution. These replays isolate editor behavior within supplied boundaries. They do not measure end-to-end source-moment recall or establish generalization.

## Deliverables

The artifacts are under `/home/mike/ideogen-review-fixes-2026-11-11/`.

- `ideogen-current-source-2026-11-11.zip` contains current application source, including tracked changes and new modules. Its manifests identify every included file and compare common files with the November 7 packet. Large optional binary assets are listed separately in its state manifest.
- `ideogen-review-fixes-evidence-2026-11-11.zip` contains the validation data, exact requests, frozen source evidence, rollback copies, test logs, controlled replay outputs and audio-calibration files.
- `teofimo-fixed-edit-review.zip` and `memecoins-fixed-edit-review.zip` contain the changed A/B clips. A is thesis off and B is thesis on. Open the condition details after recording an initial review.
