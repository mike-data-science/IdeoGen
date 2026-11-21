# Gaming split rendering v1

The production renderer supports two persistent 9:16 layouts through generation configuration and a direct CLI. The web app's **Templates → Stream Reframe** opens the production form for the facecam and gameplay layout.

## Layouts

**`facecam_game`** uses one synchronized source for both panes. The default split is 40% facecam above and 60% gameplay below. The centered action view fills the pane around the source center. The original camera may be visible in that view. Choose the camera avoidance crop to fill the pane without that camera, or the wide view to retain more of the frame with padding and a camera mask. A separate clean game feed is needed to retain footage behind a camera already composited into a stream.

Select the entire visible camera panel, including its border, rather than only a face bounding box. Regions use normalized `[x, y, width, height]` coordinates relative to the original source. The game crop is chosen from the left, right, above or below complement. An explicit `game_crop` is also supported and rejected if it intersects the expanded facecam region. If the camera occupies the whole image, rendering fails rather than repeating the person in the game pane.

This version uses a static, explicitly selected panel. It does not automatically identify the panel or track it when its position changes. It excludes that panel geometrically; it does not remove game characters or independently recognize every person elsewhere in the video. Split clips with moving/replaced facecam layouts into regions with separately selected panels before rendering.

**`source_gameplay`** keeps the source in the upper 50% by default, fitted without removing source information, and fills the lower half with a separate local gameplay video. Minecraft parkour, Roblox or GTA footage can be selected using `gameplay_asset`. The background loops if necessary, follows continuous output time across source cuts and contributes no audio. An optional `source_crop` limits the upper source region and `gameplay_start_s` chooses the background offset. Reusing the source as the background is rejected; use `facecam_game` for two regions of one source.

`top_share` may be set between 0.2 and 0.6. The centered gameplay view uses the requested split. In the zoom view adaptive fit can increase the camera pane to preserve more horizontal gameplay. Use `adaptive_fit: false` to lock the split there. Output defaults to 1080×1920 at 30 fps, with a 720×1280 preview option in the CLI. Captions follow the seam and the hook is rendered onto a separate cover image. The gameplay background contributes no audio.

## Render a selected range

From `/data/IDEOGEN`:

```bash
PYTHONPATH=pipeline .venv/bin/python -m ideogen_pipeline.cli gaming-split \
  /absolute/path/stream.mp4 \
  --facecam 0 0 0.25 0.30 \
  --start 60 --duration 30 \
  --output /absolute/path/stream-short.mp4
```

The facecam rectangle above is an example, not measured coordinates for the linked YouTube video. The direct CLI renders the specified range, without ASR, automatic moment selection or generated captions. To use normal selection and captions, pass the layout through a regular clipping job.

```bash
PYTHONPATH=pipeline .venv/bin/python -m ideogen_pipeline.cli gaming-split \
  /absolute/path/source.mp4 \
  --mode source_gameplay \
  --gameplay /absolute/path/minecraft-parkour.mp4 \
  --start 60 --duration 30 \
  --output /absolute/path/source-with-gameplay.mp4
```

Add `--preview` for 720p. Both commands verify output duration/streams/A-V synchronization, apply the existing final loudness normalizer and save a `.timeline.json` sidecar with source bounds, selected crops and render geometry. Output cannot overwrite either input.

## Normal clipping jobs

Paste a source URL or upload a recording in Stream Reframe. Enter the camera bounds in percentages, or pause a preview and use **Draw facecam box**. For links already processed in Projects, **Preview from Projects** loads the saved recording when available. Set the height of the upper pane and choose **Create gaming project**. The web form uses a fixed camera box for the entire recording, so use an excerpt when the stream switches layouts.

The existing `POST /api/jobs` JSON body and upload job's `generation_config` form field accept the new layout configuration. There is no new API endpoint.

```json
{
  "layout": {
    "gaming_split": {
      "mode": "facecam_game",
      "facecam": [0.0, 0.0, 0.25, 0.30],
      "top_share": 0.40
    }
  }
}
```

For the other layout:

```json
{
  "layout": {
    "gaming_split": {
      "mode": "source_gameplay",
      "gameplay_asset": "/absolute/path/gameplay.mp4",
      "gameplay_start_s": 0,
      "top_share": 0.5
    }
  }
}
```

These snippets are the generation configuration, not the complete job body. With `POST /api/jobs`, include a `source` and nest the snippet under `generation_config`. Local gameplay paths must exist on the rendering machine. Existing source selection/editing remains responsible for choosing moments.

## Validation and current delivery

67 targeted tests pass, covering configuration validation, disjoint pixel crops at corners/center and 200 sampled panel positions, rejected overlap/full-frame camera cases, preserved retained ranges/audio tracks, two real FFmpeg modes, short background looping, source-only audio by frequency analysis, multi-span A/V sync, existing templates/dynamic layouts and final loudness. The frontend production build passes after adding the shared configuration types.

Two six-second 1080×1920 outputs were also rendered and inspected. Their camera pane is deliberately magenta to detect leakage into the gameplay pane; the background file is a test pattern with an identifiable audio tone. They are synthetic verification clips, not finished gaming shorts or actual footage from Minecraft, Roblox or GTA.

A pre-existing one-pass loudness filter truncated short concatenated source audio in the regression fixture, including without gaming enabled. Gaming composition defers that normalization to the existing final-mix step, preserving audio through joins. Other render modes were not changed by this workaround. Final mix targets remain −14 LUFS / −1 dBTP with the existing measurement tolerances.

The supplied YouTube URL is `https://www.youtube.com/watch?v=Kyv61l2vF6M`. The saved recording is available in project `20261117-213534-888011`. A 30-second Fortnite excerpt starting at 57:39 was rendered at 720×1280 with the facecam in the upper 35% and the gameplay crop to the right of the camera region. The web form was also submitted with the original URL as project `20261117-223534-4d7cb0` and with a 57-second excerpt as project `20261117-223654-232a5b`.

Evidence and synthetic renders: `/home/mike/ideogen-gaming-split-2026-11-13/`. Download cookies and private download metadata are excluded from the delivery archive.
