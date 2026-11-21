# Audio-first gaming highlights

This is an opt-in command-line workflow. Existing web jobs, default selection prompts, captions, camera, audio and b-roll behavior are unchanged. This does not add a new web control or claim automatic editing quality.

## Workflow

1. Batch preflight confirms `was_live` in full metadata. Search results alone are discovery evidence.
2. Download `bestaudio` only. There is deliberately no full-video fallback. Bind the working directory to one source URL.
3. Decode mono 16 kHz analysis audio and transcribe with multilingual Whisper; language can be automatic or explicitly Romanian. Reuse cached local turbo weights when present.
4. Obtain YouTube live-chat replay where available, or accept exported YouTube/Twitch chat with offsets. Strip commenter identities. Count messages and reaction expressions in ten-second buckets against a trailing five-minute baseline. Missing chat is reported as missing.
5. Propose bounded moments from local audio-level changes and chat spikes, using an explicit twenty-second reaction pre-roll. Snap to word-derived speech units; omit obvious ASR repetition loops. Scores are discovery features, not audience probabilities. Mixed audio includes game effects/music and is not a voice-isolation or laughter classifier.
6. Optionally ask local Qwen to choose supplied moment IDs with reasons. Reject invented IDs, duplicate IDs and malformed responses. Keep the request and raw response. This judgment still needs review; the initial run included weak suggestions such as technical setup.
7. Acquire **only selected video sections** with `--download-sections`, accurate cuts, and a post-download duration/audio check. No whole-VOD video download is allowed by this workflow. Cached local source media can be reused.
8. Render through the existing IDEOGEN timeline, Dylan captions, gaming split and final loudness tools. Explicit facecam coordinates produce 40% facecam / 60% centered gameplay, no persistent headline. Without reviewed facecam coordinates, use a full-frame fit rather than guessing the face location.
9. Render landscape excerpts for compilations, preserving the entire source image and source audio. Cross-creator compilations select at most two funny/reaction excerpts per creator and at most ten minutes total. Save chapter/source attribution. No music is added automatically.

## Run

From the repository with its virtual environment:

```bash
.venv/bin/python -m ideogen_pipeline.gaming_highlights \
  'FINISHED_VOD_URL' --output media/gaming/source-id \
  --language ro --top 3 --editorial --render --compilation \
  --facecam 0,0.43,0.237,0.267

.venv/bin/python -m ideogen_pipeline.gaming_highlights.batch \
  docs/gaming/completed-streams-2026-11-19.json \
  --output media/gaming/batch --direct
```

Facecam coordinates above belong to the supplied Romanian source; do not apply them to other creators. Batch manifest sources can provide `facecam` and a local `chat_path`. The single-source command also accepts a saved job directory and `--chat replay.json`. Add `--direct` only when bypassing an unavailable configured proxy. GPU Whisper needs the NVIDIA CUDA libraries installed by the environment on its library search path; CPU use is available through the transcription function but is slower.

`--preflight-only` checks a batch without running analysis/rendering. Batch failures are retained per source and do not become fabricated successful outputs. Reruns reuse valid local analysis/media; use a fresh output folder for a new editorial experiment.

## Research and adaptation

- [Bodila51/gtavi-claudecode](https://github.com/Bodila51/gtavi-claudecode): reviewed moment-finder, clip-cutter and Twitch-reaction instructions and script. Its inspected moment finder downloads video first, despite audio-first descriptions elsewhere.
- [vossashtonai/gta6-clipper](https://github.com/vossashtonai/gta6-clipper): audio-first discovery, then selected video-section acquisition.
- [0x-zeze/gta6-clipper](https://github.com/0x-zeze/gta6-clipper): relative chat-density spikes and pre-roll.

External install scripts were not executed. Project code is independently implemented around existing IDEOGEN tools; external orange frames, caption defaults and clip scores were not imported.

## Evidence and limits

Local evidence is in `artifacts/gaming-upgrade/`; deliverables are in `media/gaming-deliveries/`. The source list is in [completed-streams-2026-11-19.md](gaming/completed-streams-2026-11-19.md). On this run all fourteen remote streams were blocked with the existing authentication: thirteen bot checks, one age check. No remote compilation is claimed.

The cached Romanian source matches video ID `tr-WtHTFjow`. Its earlier saved English ASR was not reused; Romanian turbo transcription was run anew. Its online chat replay was blocked, so its outputs use audio/transcript evidence and manual development selections. They are review drafts, not a validated preference improvement. No rights to publish these creators’ footage are asserted; all showcase/output records are `internal_only`.

The “How Balkans play GTA 6” draft combines actual phone and pickup footage in source order with native audio. The exact remembered truck/music/phone scene has not been confirmed, and no replacement song was invented. Listening, caption spelling and editorial review remain necessary.

## Validation

The focused suite passed **84 tests**. Seven delivered videos passed stream/duration/A/V verification (five shorts, a 204.7 s compilation and a 46.1 s themed draft). Their measured loudness is −14.00 to −14.47 LUFS; true peaks are below −1 dBTP. The ZIP contains the videos, posters, receipts, stream list and test evidence.

Focused tests cover replay offsets, reaction pre-roll, missing evidence, ASR repetition loops, bounded video acquisition without a full-video fallback, source-cache identity, and invalid model IDs. Existing gaming geometry, captions, generation config and loudness tests also run. Real output verification measures streams, duration, A/V sync, resolution and final loudness; it does not certify semantic completeness or humor.

Rollback: remove `gaming_highlights/`, its focused test, this documentation and the `gaming-highlights` script/dependency additions in `pipeline/pyproject.toml`. No default pipeline flag or web route was changed.
