# System Lab Shell & Visual Language v3

## Scope

System Lab is now a standalone product surface inside IDEOGEN. Its existing graph, run catalog, artifact readers, timeline, source-time mapping, experiment records and pipeline relationships remain in place. This release changes the shell and presentation; it does not change Analyzer outputs or execution.

`RedesignedStudio` returns the System Lab workspace before rendering normal product chrome. Consequently the global IDEOGEN sidebar and top bar are absent from the DOM inside System Lab. Other product pages continue using their existing shell. **Back to IDEOGEN** returns to Home through the existing hash navigation.

## Shell and space recovery

There is one sidebar and one 56px context toolbar. The toolbar contains project/asset selection, System/Run/Moment, pipeline-path selection, Play and command search. The old version/status/path row is removed. Snapshot provenance is available in the canvas legend and Artifact disclosure instead.

The unified sidebar contains IDEOGEN / System Lab, Explore, Runs, Experiments, Models & tools, Signals, Learn and Back to IDEOGEN. It is 208px expanded and 62px collapsed. An explicit toggle stores `ideogen.systemLab.sidebarCollapsed` in local storage. Storage failures leave navigation usable. No Dataset record is written by this preference.

Measured using browser bounding boxes at **1440 × 1000**:

| Measurement | v2 | v3 expanded | v3 collapsed |
| --- | ---: | ---: | ---: |
| Global sidebar | 244px | absent | absent |
| System Lab sidebar | 146px | 208px | 62px |
| Usable workspace width | 1050px | 1232px | 1378px |
| Horizontal gain | — | **182px / 17.3%** | **328px / 31.2%** |
| Canvas top | 165px | 56px | 56px |
| Canvas height | 637px | 746px | 746px |

These are geometric measurements, not pipeline performance claims. The graph retains its positions, camera transform, fit calculation, dragging, panning, zoom, branch collapse, path focus, connection inspector and educational playback.

## Scoped design tokens

The dark theme is scoped to `.system-lab-v3`; native controls inherit `color-scheme: dark` only in that workspace. It is not a color inversion and does not filter real media.

| Token | Value | Role |
| --- | --- | --- |
| `--sl-bg` | `#0B0E13` | workspace base |
| `--sl-sidebar` | `#0D1118` | sidebar and context toolbar |
| `--sl-canvas` | `#10151D` | graph canvas |
| `--sl-panel` | `#151B24` | tool modules and inspector |
| `--sl-raised` | `#1A2230` | selected controls and raised blocks |
| `--sl-ink` | `#F4F6F8` | primary text |
| `--sl-secondary` | `#A8B2C0` | secondary text |
| `--sl-muted` | `#929EB0` | readable utility labels |
| `--sl-accent` | `#B4A5F6` | focus, selection and playhead |
| `--sl-green` | `#88C2A8` | recorded execution / positive status |
| `--sl-amber` | `#D6B47A` | experiment / skipped status |
| `--sl-red` | `#E39D99` | failure status |

Borders use subtle white alpha; major boundaries use a stronger token. Status is also expressed in words, not color alone. Main semantic text/status colors measured at least **5.73:1** against the tested base/panel/raised/accent surfaces. This is a measured token check, not a claim of complete WCAG certification.

The existing local Public Sans and Martian Mono roles are reused. Navigation is 12–13px; node titles are compact; inspector titles are 13px uppercase; utility labels are restrained. Metrics, timestamps and hashes use mono. `preciseTime` preserves existing millisecond timestamps, e.g. `00:18.420`; it does not create more precise evidence.

## Artifact-first inspector

The floating inspector remains about 370px wide (390px on wide screens). Its hierarchy is:

1. stage and selected timestamp;
2. real image, pair, curve, boxes or saved timeline;
3. measured metrics and compact method/status chips;
4. downstream relationships;
5. collapsed Implementation and Artifact disclosures.

The Media preview is deliberately large. Motion retains before/after samples and measured transform values. Source match retains the reference/source pair and the distinction between alignment coverage and unknown visual provenance. No similarity is invented. Original implementation and artifact identities remain accessible behind disclosures.

Reusable primitives remain small: `Metrics`, `StageBadge`, evidence chips, the existing `Frame`, `Wave`, timeline bands and relationship links. No component library or external font was added.

## Run, System and Moment

### Run

The graph uses existing artifact availability plus saved stage records. Presentation distinguishes:

- **Executed:** an explicit successful historical stage record;
- **Cached:** an artifact exists without a successful execution record in this projection;
- **Failed / Skipped / Not applicable:** only when explicitly recorded;
- **Unknown:** missing evidence, never inferred skipped or failed.

These are historical snapshot states. Nothing is executed by changing modes or clicking Play. `recordedStage` reuses the existing ingest/events/diarization aliases.

### System

System mode shows repository relationships and explicitly labeled abstract method visuals. It has no evidence timeline. A missing/loading Run artifact does not fall back to a System illustration. Unavailable selected-run signals stay UNKNOWN.

### Moment

Moment mode can open a timestamp-first summary with the actual reference still, recognized speech and saved Motion, Layout, Source, Audio and Captions evidence. Independent dimensions remain independent. A source-alignment gap remains UNKNOWN; it does not acquire a fabricated source timestamp or similarity.

Selecting a stage still opens that stage's artifact lens. The canvas legend's **Moment overview** action returns to the joined summary. Closing the inspector or pressing Escape dismisses it without changing evidence.

## Graph and timeline refinements

Selected stages brighten their immediate upstream/downstream connections. Unrelated edge/preview imagery dims; text retains readable colors. Active moments receive a small border accent, not a colored card. Edge hover and keyboard focus increase line emphasis.

The canvas uses `overflow: clip`. Browser focus had been able to scroll a hidden-overflow canvas independently of its transform, shifting the graph and inspector. Clipping prevents that native scroll while preserving the existing pan/zoom camera.

The seven existing evidence lanes remain unchanged in meaning. They now share one continuous playhead, integrated dark tracks and a hover tooltip. Mouse clicks and slider changes update Moment mode. Arrow keys on a lane move the shared cursor by one second; keyboard activation preserves the current time rather than interpreting a zero mouse coordinate. UNKNOWN intervals remain hatched.

Hover/selection feedback uses 160–180ms transitions, with an 180ms inspector entrance. Reduced-motion preference disables animation. Existing bounded pipeline playback remains an educational walkthrough, not computation.

## Other sections and sandbox

Runs stays a compact visual list. Experiments retains baseline/candidate branches and the original saved decisions/metrics; proposals remain Not tested. Models & tools and Signals remain list-plus-inspector browsers. Learn remains search-first with one visual explanation at a time. Their typography, surfaces and metrics now use the same dark tokens.

The stage context menu exposes Inspect, Open implementation and Compare alternatives. **Try another implementation** remains disabled. The sandbox explanation is non-executing; there is no model swap, benchmark job, inference call or production mutation endpoint.

## Safety and validation

No Analyzer, matcher, captions, motion/audio detector, canonical timeline, source-edit semantics, experiment decision or stored human review was changed. No workers or backend were restarted. No analysis/model run was started. The existing cached catalog and its 18 recorded views are reused without regeneration.

The backend was not listening on port 8000 during validation. Rather than start the application and its workers, screenshots used `app/tests/serveSystemLabFrames.py`: a localhost-only, GET-only adapter calling the existing registered-media frame function. It verifies registered media through the existing resolver and decodes bounded stills from cached media. It never imports backend server startup or exposes Dataset write routes. The adapter is test tooling, not a replacement production API.

Reproduce the bounded visual check:

```bash
npm --prefix app run build
# In a separate terminal, from repository root:
npm --prefix app run preview -- --host 127.0.0.1 --port 4189 --strictPort
# From repository root, another terminal if the normal backend is offline:
.venv/bin/python app/tests/serveSystemLabFrames.py
# Run the check:
IDEOGEN_FRAME_TEST_ORIGIN=http://127.0.0.1:4191 node app/tests/systemLabVisualV3.browser.mjs
```

When the normal frame API is available, omit the adapter and environment override. Shell API results are isolated fixtures; actual registered media and cached artifacts supply visual evidence. All write requests are blocked and counted. Human review, baseline and canonical-timeline canaries are checked byte-for-byte.

Focused checks also include:

```bash
node --test app/tests/systemLabVisualV2.test.mjs
.venv/bin/python -m pytest pipeline/tests/test_system_lab_visual_v2.py pipeline/tests/test_system_lab_v1.py -q
IDEOGEN_LAB_TEST_OUTPUT=/data/IDEOGEN/artifacts/system_lab_visual_v3/regression/ \
IDEOGEN_FRAME_TEST_ORIGIN=http://127.0.0.1:4191 \
node app/tests/systemLabVisualV2.browser.mjs
```

Artifacts and the exact file manifest are in `artifacts/system_lab_visual_v3/`. The production build retains the existing main-chunk-size warning; no budget or warning was suppressed.

## Design review and limits

Applied frontend-design, UI/UX Pro Max, Apple web UI, motion-design and HIG review guidance.

Resolved findings:

- duplicate navigation/header consumed the canvas → standalone shell;
- two context rows competed → one toolbar;
- inspector prose dominated → artifact/metric-first lens and collapsed technical text;
- native focus scrolled the canvas → clipped canvas with existing transform controls;
- dimmed text risked poor contrast → dim imagery/edges while retaining text colors;
- native screenshot capture caught entrance animation mid-frame → screenshots fast-forward finite animations; real UI remains 180ms;
- keyboard Escape could reveal an unwanted summary → consistent dismissal;
- Run-mode missing evidence could resemble illustrative System output → explicit System-only placeholder boundary.

Reviewed screenshots at 1440px and responsive smoke checks at 1920px/1024px. Full mobile graph acceptance and assistive-hardware testing were not performed. Dense node metadata still benefits from zoom and the inspector. The catalog remains a frozen evidence snapshot, not live worker telemetry. Real production still previews require the existing frame endpoint; this task intentionally did not start the offline backend.
