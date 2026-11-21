# System Lab Visual v2

## Product surface

System Lab now opens directly into an evidence canvas beneath the existing IDEOGEN top bar. It retains its top-level global navigation entry. The v1 hero, horizontal section tabs, architecture/catalog pages and card walls have been replaced.

A compact secondary rail contains Explore, Runs, Experiments, Models & tools, Signals and Learn. At 1024px the rail collapses to labeled, accessible icons. Project/run selection stays available across sections. The primary targets are 1440px and 1920px desktop screens; a full mobile graph experience is outside this release.

## Architecture and scope

The existing repository registry remains the source for implementation relationships, statuses, tools, experiments and terminology:

- `app/src/generated/systemLabRegistry.json`: 23 nodes, 31 edges, 36 existing technologies, 27 experiments, 20 signals and 39 glossary entries.
- `scripts/build_system_lab_visual_v2.py`: bounded, offline read projection from existing records and immutable artifacts.
- `app/public/system-lab-v2/catalog.json`: a 14,984-byte selector catalog, five project populations and 18 recorded views.
- One lazily loaded detail JSON per view: 12 frozen reference snapshots, four matched full sources and two existing CREATE jobs. The 18 detail files total 2,777,679 bytes; they are not fetched together.
- Twelve small first-frame posters total 149,856 bytes. They are crops from existing Analyzer contact sheets, not newly analyzed video frames.
- `systemLabArtifacts.ts`: artifact types, interval selection, bounded source-time mapping, actual signal availability and dependency ordering.
- `SystemLabEvidence.tsx`: real artifact previews, evidence bands and explicitly illustrative learning graphics.
- `SystemLab.tsx` / `SystemLab.css`: the replacement workspace and interactions.

DINOv2 and FAISS are added as two **research proposals**, with documentation evidence and hash. They are not installed, tested or promoted. Together with the existing registry the Models & tools view contains 38 entries.

This is a bounded cached catalog, not a live inventory of all 179 references or every historical job. The selected references are the existing 12-example calibration set: nine Double Coverage videos and Anton, Boxer and Lacy. Their displayed prediction baseline is frozen Analyzer Multimodal v2 with canonical v1.1. Existing current-run matching results are not overwritten or substituted for those frozen artifacts.

## Read-only artifact projection

The builder opens SQLite using `mode=ro`, enables `PRAGMA query_only=ON` and reads a transaction. It does not import or execute production pipeline stages, models or review mutation APIs. It reads existing job/stage timestamps and collection item links; a stored artifact is not proof of a newly executed run.

Registered structured artifacts are read from the existing content-addressed registry and checked against their SHA-256 before export. Missing, invalid or oversized JSON is unavailable evidence. Frame identity uses registered media SHA, not arbitrary filesystem paths or external URLs. CREATE timelines are reduced to canvas dimensions, track names and bounded interval/text fields; pipeline configuration and media asset paths are not exported.

Authoritative data is unchanged:

- Dataset registry and collection records;
- ASR, visual, motion, audio, matching and reverse-edit artifacts;
- frozen prediction hashes and append-only human reviews;
- source operation semantics, matching policy and production scheduling.

Only derived public projections and cached-poster crops are written by the builder. No production process needs restarting.

Regenerate the read projection explicitly:

```bash
.venv/bin/python scripts/build_system_lab_visual_v2.py
```

There is no recurring builder, polling loop or automatic analysis. A newly recorded run will appear after this projection is regenerated.

## Explore modes

- **System:** implementation relationships from the repository registry. Method graphics are illustrative; no run execution is implied.
- **Run:** only stages with exported recorded artifacts are shown. Stage durations are displayed only where the original job recorded them. A run row's "recorded stage span" is not a new Analyzer benchmark.
- **Moment:** selecting a timeline timestamp updates stills, speech, boxes, transforms and interval evidence together. Nodes without positive evidence at that moment dim and become fully readable on focus/hover.

The canvas supports drag-to-pan, draggable stages, fit/zoom controls, keyboard panning, node selection, keyboard-selectable connections, branch collapse/expand, pipeline path focus and a context menu. Cmd/Ctrl-K opens stage/run search. Direct URLs preserve section, run, mode, timestamp and inspected node. Legacy v1 subsection URLs resolve to the replacement views.

"Play pipeline" is a short, dependency-ordered educational walkthrough. It moves a token through recorded/repository connections and opens each output, once. It never starts a pipeline. Transitions are approximately 200–460ms; reduced-motion preference disables animated tokens and transitions.

## Real evidence and uncertainty

| View | Evidence used | Boundary on interpretation |
| --- | --- | --- |
| Speech | Saved ASR segments/word timestamps and RMS envelope | RMS is an energy envelope, not a raw waveform. Missing word/speaker data stays unavailable. |
| OCR | Recorded normalized text boxes over the corresponding still | No new OCR. No box is invented where a moment has none. |
| Layout | Canonical layout intervals and recorded partition geometry | A recorded split is a saved prediction, not fresh human verification. |
| Motion | Before/after stills, saved affine scale/translation/inliers and confidence | Static stays static; absent metrics are null. Diagram points are an affine-derived illustration, not saved optical-flow keypoints. |
| Source match | Reference still, source still at mapped KEEP/MOVE time and recorded verdict | Alignment coverage is not visual similarity. UNKNOWN alignment gaps have no fabricated source frame. |
| Cuts | Sparse stills around a recorded scene boundary | No new shot detector or dense scan. |
| Fusion / DNA | Saved canonical layout, text, audio, visual and source bands | Independent dimensions remain separate; uncertain provenance remains UNKNOWN. |
| CREATE | Existing stage checkpoints and saved EditTimeline intervals | Clip-local timeline time is explicitly separate from the full-source cursor. No clip selection or rendering occurs. |

Still previews reuse the existing read-only GET endpoint:

```text
/api/dataset/media/<registered_sha256>/frame?at_s=<seconds>
```

The existing backend validates registered media integrity and decodes a single low-resolution still from cached media. It does not run a detector or rewrite analysis. No backend endpoint or security policy was changed in this release. Large source files can make the first integrity-checked preview slow; the UI keeps explicit loading/unavailable states. Repeated identical image URLs can use normal browser caching. Cursor-driven image changes are debounced by 160ms. No full video/player opens automatically.

Source time is interpolated only within saved KEEP/MOVE spans with source bounds. In Bobby Green's frozen snapshot, 00:03.0 resolves to approximately 30:10.8 in the saved candidate source; 00:08.0 is an unresolved alignment gap and correctly remains UNKNOWN. The old `source_match_v1` producer is disclosed independently of the current repository implementation.

## Evidence timeline

Seven compact lanes represent speech, source spans, visual origin, motion, audio, text and cuts. Clicking a band or moving the labeled slider changes the shared moment. Missing source/provenance and caption gaps are hatched/unknown, not filled as positive observations. Caption spans are projected from observed intervals, supported bridges and unknown gaps rather than drawing the outer style-track duration as continuous visibility.

Signals report availability for the actual exported feature, not its parent stage. A music region does not imply a recorded music-probability series; speaker attribution does not imply exported speaker embeddings; affine transforms do not imply measured optical-flow vectors. Such signals remain UNKNOWN or explicitly derived/illustrative.

## Other workspace sections

- **Runs:** compact visual rows with existing posters, stage artifact availability, duration, artifact references and recorded timing. Clicking selects that exact view on the canvas.
- **Experiments:** method flow and recorded metrics, with side-by-side saved experiment or untested research proposal. Failed/abstaining experiments remain prominent. The regional provenance experiment retains its recorded 0/19 agreement, 19 abstentions and failed decision. Different-dataset comparisons carry a comparability warning.
- **Models & tools:** category/list/context inspector with actual implemented/research status, evidence files and replacement limitations.
- **Signals:** category/list/large visualization with actual values when exported. Unavailable measurements never borrow a different curve to look complete.
- **Learn:** search-first glossary with one visual explanation and related nodes at a time. Conceptual graphics are labeled illustrative.

## Future sandbox boundary

"Try another implementation" opens a non-executing explanation of:

Clone cached run → replace one node → independent holdout benchmark → compare evidence.

Existing node implementation IDs and compatible contracts remain the future integration boundary. No swap endpoint, model install, benchmark runner or production mutation was added. System Lab UI validation folders are excluded from the existing ML experiment auto-indexer, preventing this workspace from indexing its own reports as detector experiments. Execution is visibly disabled.

## Design and HIG review

Applied frontend-design, UI/UX Pro Max, motion-design and review-hig-compliance guidance.

Findings and fixes:

- **Hierarchy:** the old hero/tabs displaced useful content. Replaced them with a compact rail/toolbar and a canvas that occupies the remaining screen.
- **Relationships:** catalogs required reading to infer data flow. Actual output thumbnails/signals now sit in connected stages and share one cursor.
- **Disclosure:** implementation hashes and technical contract sketches are behind disclosures; artifact evidence is primary.
- **Controls:** repaired pointer capture that swallowed node clicks; graph edges also support Enter/Space. Native dialogs trap focus and Escape dismisses the top layer.
- **Legibility:** increased secondary text/edge contrast, kept selected artifact text at inspector scale, and restored dim nodes on focus/hover. Zoom and the inspector are necessary for dense graph detail; no formal WCAG certification is claimed.
- **Adaptation:** long run titles truncate without wrapping the toolbar; the rail collapses below 1250px. No document/workspace horizontal overflow at 1920, 1440 or 1024px.
- **Motion:** no decorative gradients/bouncing, finite playback, reduced-motion support and no autoplay video.
- **Evidence honesty:** fixed affine/optical-flow wording, UNKNOWN caption gaps, source-time gaps, and signal-specific availability.

Mobile full-graph usability, dark mode and screen-reader testing with assistive hardware are not acceptance targets verified here.

## Validation

Focused commands:

```bash
.venv/bin/python -m pytest pipeline/tests/test_system_lab_visual_v2.py pipeline/tests/test_system_lab_v1.py -q
node --test app/tests/systemLabVisualV2.test.mjs
node app/tests/systemLabVisualV2.browser.mjs
npm --prefix app run build
```

Run the browser test against a production preview (default port 4189):

```bash
cd app
node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 4189 --strictPort
```

The browser test uses the real cached catalog/detail files and real backend frame GET responses. Shell jobs/status are isolated fixtures and writes are blocked. It verifies absence of mutation attempts, byte-identical reviews, real images/boxes, navigation, stage/edge inspection, cursor synchronization, request reuse, all sections, reduced motion and desktop responsiveness. This is not a full authenticated production end-to-end test. Production request checks require one catalog fetch and one lazy fetch per selected detail before reload. React development Strict Mode may also issue an aborted initial catalog request; the production build does not replay that effect.

Screenshots and machine-readable results are in `artifacts/system_lab_visual_v2/`. Production build succeeds; the pre-existing main application chunk remains above Vite's 500kB warning threshold. System Lab remains a separately loaded chunk. No whole-application chunk refactor or full backend suite was required.
