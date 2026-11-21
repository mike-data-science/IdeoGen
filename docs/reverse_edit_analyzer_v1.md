# Reverse Edit Analyzer v1

Reverse Edit Analyzer reconstructs *evidence-backed hypotheses* about an edited short. It does not change Best Clip selection or the forward `EditTimeline`. Its JSON contract is `reverse_edit_analysis_v1` (`analyzer_version: 1.0.0`). The forward edit timeline remains the canonical render state; a future human-reviewed importer may translate reverse findings into that timeline.

## Inputs and modes

- `exact_source`: caller supplies a known source asset/signature. Source identity has confidence 1 because it was supplied; individual temporal matches have separate, lower confidence.
- `probable_source`: rank JSON-serializable signatures before aligning at most the top two candidates. Audio-only sources are allowed. The result is `probable_source`, `audio_only`, or `unavailable`; weak/ambiguous matches abstain.
- `source_unavailable`: final-short observations only. `alignment_status` is `unavailable`; `alignment` and `removed_ranges` are empty. No source KEEP/CUT decisions are invented.

`AssetSignature` holds stable asset ID, duration, media kind, 250 ms normalized spectral-band vectors and coarse top-band hashes, ASR words, optional 250 ms video difference hashes, and optional speaker embedding. Its `to_dict` / `from_dict` round-trip makes a lightweight source-library index possible. Existing ASR checkpoint `segments` are accepted directly. Speaker embeddings are used only when a comparable reference is *explicitly* supplied; the current multi-speaker diarization cache is not automatically collapsed into a misleading identity.

For real-pair preparation, signatures are stored in an exclusive, versioned `source_signature_v1` JSON envelope under `<artifact-dir>/reverse_edit/signatures/`. The cache key includes asset ID, role, source file size/mtime/bounded head-and-tail digest, ASR artifact identity, and whether visual hashes were requested. The envelope stores the compact signature, availability flags, file references, and detector provenance—not decoded PCM, video frames, the full ASR checkpoint, or speaker-embedding arrays. A matching artifact reloads without media decoding. Job ASR/source-analysis is reused only when its ingest media matches the supplied file; otherwise it is ignored with a warning. Sampled digests are cache invalidation aids, **not** a cryptographic full-file identity proof.

The direct API accepts precomputed signatures and existing short-analysis artifacts:

```python
from ideogen_pipeline.reverse_edit import AssetSignature, analyze, save_analysis

short = AssetSignature.from_asset(asset_id="short-1", duration_ms=2000,
                                  audio_path="short.wav", transcript_segments=short_asr_segments)
source = AssetSignature.from_asset(asset_id="source-1", duration_ms=4000,
                                   audio_path="source.wav", transcript_segments=source_asr_segments)
result = analyze(short=short, mode="exact_source", source=source,
                 short_analysis=short_source_analysis,
                 short_transcript_segments=short_asr_segments,
                 creator_id="creator-1")
save_analysis(result, job_dir)  # job_dir/reverse_edit_analysis_v1.json; refuses overwrite
```

For tiny local media, `analyze_media(short_path=..., short_id=..., mode=..., source_path=...)` probes the file, extracts audio signature features and frame hashes, and reuses the existing PySceneDetect and source-editing rules for scene boundaries. It does **not** invoke ASR, OCR, visual ML, PANNs, or downloads. Richer headline/caption/story/audio results require the existing `source_analysis.json` and `asr.json` stage data; `load_job_artifacts(job_dir)` reads their checkpoint envelopes. With ASR but no story artifact, the existing deterministic story rules run with `llm_client=None`. With neither, those fields stay unknown/unavailable.

The compare runner can optionally prepare ASR for either media file with `--generate-asr`. It first verifies a supplied/job ASR artifact against the exact media, then checks the content-keyed `reverse_edit/asr/asr_<key>.reverse_asr_v1.json` cache, and only then calls IDEOGEN's existing `AsrStage` (WhisperX/VAD/word alignment). It retains language, model, word timestamps, speaker IDs when present, and provenance. The signature links to the ASR artifact instead of embedding the full transcript checkpoint. If a no-ASR signature already exists, adding ASR reuses its spectral/visual vectors. Without `--generate-asr`, absent ASR stays explicitly unavailable; no model is started. Model execution requires the existing ASR dependencies and weights in the local environment.

The controlled `reverse-edit-compare` runner prepares both assets, reuses cached signatures and short observations, runs exact-source analysis, saves the requested JSON path, and prints a compact JSON summary. Short-only scene boundaries are cached as `short_observations_v1.json` unless an existing verified `source_analysis.json` is available. Source visual hashes are off by default for long media; `--source-visual` enables frame sampling.

For the Antonv1 dataset, `python -m ideogen_pipeline.reverse_edit.batch --root /data/IDEOGEN/gold/Antonv1` discovers one source and all `manual/`, `opus/`, `submagic/`, and `vizard/` MP4s. It prepares source ASR, raw signature, and optional vocal evidence once, then runs the existing compare path sequentially for each short with ASR, vocals, and local visual matching. Manual shorts are marked `human_manual` and gold; provider shorts are benchmark outputs with gold false. Results are written under `results/<folder>/<short>.reverse_edit_v1.json` and summarized in `results/batch_summary.json` and `.csv`. Valid matching results are skipped; `--force` replaces them after a successful new analysis.

```bash
cd /data/IDEOGEN
.venv/bin/python -m ideogen_pipeline.reverse_edit.compare \
  --source /home/azureuser/media/gold_a_source.mp4 \
  --short /home/azureuser/media/gold_a_manual_short.mp4 \
  --source-id gold-a-source --short-id gold-a-manual-1 \
  --output /home/azureuser/gold_a_reverse/reverse_edit_analysis_v1.json
```

Add `--generate-asr` to this command to populate missing ASR through `AsrStage`. Subsequent runs against the same unchanged files reuse cached ASR, signatures and short observations; use a fresh output filename because analysis outputs refuse overwrite.

Optional vocal evidence uses Demucs `htdemucs` (install with `pip install -e 'pipeline[reverse-vocal]'`) and is enabled only with `--vocal-isolation`. It extracts a vocal-only FLAC for source and short into `<artifact-dir>/reverse_edit/vocals/`, keyed by media fingerprint, model and Demucs version. A neighboring `reverse_vocal_signature_v1` JSON caches the 250 ms spectral vectors so reruns do not re-separate or re-decode stems. The original files and raw signatures stay unchanged. Demucs segments inference on the available GPU (or CPU), but its CLI loads each input media into memory; on long media, plan for RAM proportional to source duration. An unavailable/failing separator produces a warning and the ordinary raw-audio+ASR fallback.

Raw and vocal spectral matches retain separate evidence kinds. Vocal/ASR or vocal/raw matches fuse only with compatible source offsets; disagreements are diagnostic, not automatic source decisions. Vocal-only matches under one second stay `UNKNOWN`; vocal-only spans cannot establish `MOVE` or serve as cut-gap endpoints. Diagnostics report raw/vocal/transcript/fused coverage, vocal-supported spans, disagreements, cache state and runtime. A vocal result is an additional hypothesis, not ground truth about voice identity or editorial intent.

On the controlled Gold A pair, the optional path raised aligned coverage from 55.14% to 58.97%, kept transcript coverage at 43.00%, and added vocal support to 10.22% of the short. The gain was limited to extensions of existing speech matches (7.75–8.25s and 14.25–15.25s); no new MOVE was accepted. One vocal/ASR conflict was recorded, and the additional coverage remains subject to human review. The first separated comparison allowed weak vocal coincidences to block an ASR span; its JSON was preserved separately. The final result abstains on subsecond vocal-only candidates and preserves the ASR span.

`--local-visual` adds an optional crop/scale-tolerant OpenCV ORB path. It samples the short at 2 fps and only source windows within 5 seconds of existing temporal predictions from accepted audio/ASR alignments; it does **not** decode all source frames or invoke a VLM. It verifies tentative descriptor matches with affine RANSAC, rejects poorly distributed or temporally ambiguous matches, and groups consecutive frame hits into visual spans **only when source timestamps also advance**. It can corroborate/extend compatible audio/ASR spans; a visual-only span needs at least three sampled frames for KEEP and four sustained frames for MOVE/cut-gap eligibility. Conflicts abstain and appear in diagnostics with mean descriptor matches and geometric inliers. This path cannot discover a source moment far outside its candidate windows and may abstain on low-texture talking heads, severe occlusion, rapid cuts, or very low-resolution sources. It does not classify B-roll.

The controlled Gold A visual pass searched 85 seconds of candidate source windows and sampled 170 source/78 short frames in about 23 seconds. Conservative aligned coverage moved from 58.97% to 59.61%; ASR coverage remained 43.00%. Actual visual frame support covered 5.11% of the short (12–13s and 34–35s). It extended one previously unresolved quarter-second at 12–12.25s; the rest corroborated existing audio/ASR spans. A less conservative initial pass accepted three short frames matched to one nearly static source frame and reported 70.19%; that result was archived, not treated as valid. The final pass requires source time to advance and rejects that false positive. This is modest corroborative value, not a reliable standalone long-source search.

Add `--source-job-dir <matching-job-dir>` / `--short-job-dir <matching-job-dir>` to reuse verified job ASR and short analysis, or `--source-asr <asr.json>` / `--short-asr <asr.json>` for explicit transcript artifacts. The installed `reverse-edit-compare` script is also declared in `pipeline/pyproject.toml`; the `python -m` command works without reinstalling entry points. A second run must use a *different* output filename, since analysis JSON is not overwritten.

## Contract

The document includes `schema_version`, `analyzer_version`, stable `analysis_id`, `created_at`, dataset/creator/source/short identities and future human-correction/performance references. Every finding (including candidate ranks, source resolution, alignment, cuts, story beats, headline, captions, visual/audio events, retention zones, and editor patterns) has `source` (`detector`, `derived`, `llm`, `human`), `confidence` in `[0,1]`, and an `evidence` list. `validate` rejects absent provenance or source decisions when resolution is unavailable. IDs are based on asset IDs, type, and time, not list position.

`diagnostics` includes aligned coverage, ASR availability and word counts, ASR-matched/audio-only/fused coverage, strong ASR anchor count, repeated-phrase warnings, confidence distribution, per-span evidence, mean accepted confidence, per-evidence similarity and metric name, repeated coarse-audio ambiguity warnings, unmatched final ranges, unmatched source gaps (including unselected head/tail), and thresholds used. None of these diagnostics is promoted into edit truth. Internal removed-range candidates require both neighboring accepted alignments at confidence ≥ 0.7; low-confidence reorders remain `UNKNOWN` rather than `MOVE`.

`human_corrections` is a separate reviewed overlay, not a mutation of detector results. `with_human_correction` validates target IDs and records reviewer, timestamp, evidence note, confidence, and proposed field/value for source identity, alignment spans, edit labels (`KEEP`/`CUT`/`MOVE`/`UNKNOWN`), or story role. Save the reviewed document to a new artifact path for later review/import.

| Section | v1 meaning |
| --- | --- |
| `source_resolution` | Exact/probable/audio-only/unavailable source identity, confidence and evidence |
| `candidate_rankings` | Cheap audio-hash, transcript-trigram, optional speaker similarity; not proof |
| `alignment` | Final/source ms spans, `KEEP`, `MOVE`, or `UNKNOWN`; audio or ASR matching evidence |
| `removed_ranges` | *Internal* gaps between matched source spans; `reason_hypothesis` is null unless later supported |
| `story` | Lists for hook, context, proof, escalation, payoff, CTA; source/final refs and semantic evidence |
| `headline`, `captions` | OCR-derived candidates/style, placement, chunking, emphasis; unavailable without OCR |
| `visual_edits` | Scene, crop/reframe, zoom, layout, B-roll/image candidates, overlays; source-vs-inserted stays unknown unless sampled frames corroborate a source match |
| `audio_edits` | Music/SFX/ducking observations; silent omitted source gaps become *silence-removal candidates* |
| `retention_zones` | 2-second high/medium/low **hypotheses**, never measured audience retention |
| `editor_patterns` | One-edit aggregates: hook, compression, speech spans, pauses, visual interrupts, captions, headline, audio |

Audio alignment requires at least two consecutive high-similarity 250 ms frames; repeated indistinguishable matches are rejected. Transcript matching uses normalized words and bounded local sequence alignment, tolerating filler omissions, minor word errors, cuts, and reordered chunks; repeated phrases without corroboration abstain. Audio and ASR evidence are fused only when their source/final offsets agree. If audio is absent, non-flat difference hashes can align an exact video source at lower confidence; they can also corroborate an audio/ASR match. A visual event is `source_frame_match` only when its sampled frames themselves correspond to source frames. Frame mismatch is *not* proof of an inserted image because crop/reframe may break hashes. `MOVE` means source order decreases in final order, not a semantic judgment; it requires sufficient confidence plus ASR/visual support or at least 1 second of continuous audio-only correspondence. A shorter audio-only reorder remains `UNKNOWN`, and cannot create a removed-range candidate. `removed_ranges` excludes unselected head/tail of a long source. Probable-source fine alignment requires at least 50% short coverage and abstains when the top two candidates are near-tied.

## Limits and next steps

This is a conservative v1. Spectral signatures and difference hashes are coarse; speed changes, pitch changes, crops, very short inserts, loud music, or repeated speech may prevent alignment. FFmpeg audio decoding now streams one 250 ms PCM window at a time, so working PCM memory is bounded; the compact output signature still grows with duration (roughly four 12-value vectors per second). Exact alignment still builds a short×source similarity matrix, so very long or bulk comparisons need a tiled/indexed aligner. Source-frame sampling decodes the video sequentially when requested. The source index is JSON artifacts, not a database/ANN service. There is no robust crop-invariant visual matcher, automatic proof of inserted visuals, reliable fade/gain-difference detector, or automatic performance/viral inference. Sparse OCR/visual analysis can miss captions, B-roll, and transitions. `source_unavailable` cannot infer source cuts or compression. No NLE exporter or automatic application of findings to the edit timeline is included.

Before Gold B real-media validation: human-review Gold A's accepted audio-only spans, unresolved regions, and ASR source offsets; calibrate thresholds on more than one annotated pair. Prepare separate short OCR/visual artifacts if caption or visual-origin judgments are needed. A long-media tiled aligner becomes necessary if the short×source matrix exceeds available memory. The example names are dataset metadata only; no creator-specific rules are hardcoded.
