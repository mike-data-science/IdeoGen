# EditTimeline v1

`edit_timeline_v1.json` is the resolved edit state for one clip. The run's
`GenerationConfig` is saved in `generation_config_snapshot`; the renderer reads
the track items, not current UI defaults or a mutable style profile. Each clip
stores its document beside its MP4 in `jobs/<job>/clips/`.

The JSON has `schema_version: "1.0"`, `renderer_version`, `created_at`,
`source_job_id`, `generation_run_id`, `generation_config_id`, `duration_ms`,
`canvas`, `edit_decisions`, and `tracks`. Times on tracks use milliseconds
relative to the rendered clip. Source in/out and retained ranges use source
time in milliseconds. Position, crop and viewport dimensions use fractions of
the final canvas or source image, never browser pixels. Scale is a multiplier;
rotation is in degrees; opacity is 0–1. `fit_mode` changes how the source fills
the viewport without changing the viewport dimensions.

Tracks are `video`, `captions`, `headline`, `logo`, `overlay`, `audio`, plus empty
`broll`, `music`, and `sfx` tracks reserved for later work. Each visual item
has an ID, output start/end, an asset or text, transform and style, and
provenance (`user`, `analyzer`, `ai_edit`, `template`, or `default`). Existing
manual still-image overlays use `placement_mode: "leftover"` to preserve their
historical FFmpeg positioning; new items should use canvas-normalized center
coordinates. The timeline is intended to be the source for later UI edits and
exporters such as FCPXML or OTIO, though no such exporter exists yet.

Render order is source ranges and Safe Edit cuts → automatic camera crop and
reframe → configured source crop and fit/fill in the inner media viewport →
canvas composition and rounded mask → logo and image overlays → ASS text and
captions → final MP4. Camera trajectories remain in source pixel coordinates
because they describe the analyzed source, while user transforms are normalized.
When a viewport has a different aspect ratio from the camera's 9:16 crop,
`fill` can crop that camera output further; `fit` adds space inside the
viewport. This is a v1 limitation, not a camera reanalysis.

Download a generated document with
`GET /api/jobs/{job_id}/clips/{clip_index}/edit-data`. Older MP4s without a
timeline return 404 until rerendered. The separate Analyzer/AI Edit Plan is
still planning data; later stages may resolve its decisions into these tracks.
