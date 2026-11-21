# System Lab: Real Run Trace & Moment Inspector v1

## Scope

The dark v3 shell, navigation, graph, run selector and seven-lane timeline remain. This is an inspection surface over **frozen saved snapshots**, not a current worker monitor or a new Analyzer. Eighteen recorded views cover Double Coverage, Anton/Boxer/Lacy and cached CREATE jobs. The run label identifies snapshot scope; frozen NO_MATCH / PROBABLE results are not represented as the latest matching pass.

## Shared cursor

`SystemLab.tsx` owns the only selected timestamp: `at`, in milliseconds. Timeline input/click, fact-event jump, URL restoration and evidence trace playback update it. Selecting a node or a fact already at the cursor does not change time. Once playback leaves a selected fact’s window, the inspector falls back to current node evidence rather than retaining stale fact values. Moment, node inspector, graph activity, words, OCR boxes, transforms, audio, layout and source lookup all consume this value. There is no debounced evidence cursor.

The URL is updated after a short idle period. A separate sampled **resource address** for still images is not an evidence cursor: its exact sample time is shown on the image. Sampling rounds to a 500ms grid, bounded by media duration, and changes at most twice per wall-clock second per mounted preview. Images load through the existing registered-media GET endpoint; an unloaded image is labelled as loading, not as a recorded frame. Trace playback at high speeds can outrun image loading. Numeric evidence remains tied to the exact cursor.

## Evidence normalization and lookup

`scripts/build_system_lab_visual_v2.py` continues to build static public run projections from existing CAS objects and SQLite in `mode=ro` / `query_only`. It now retains saved OCR style fields, raw audio class observations, input artifact hashes and local source corroboration. No new detector runs. No authoritative artifact/review is rewritten.

`systemLabTrace.ts` builds a deterministic run-local interval index once when the run changes. Sorted starts plus prefix maximum ends provide interval lookup without extrapolating nearest measurements across gaps. Point events have an explicit ±200ms inspection window; this is not continuous coverage. RMS/flux sample lookup is nearest within a bounded tolerance, without interpolating long unknown gaps. Source timing interpolates only inside existing KEEP/MOVE alignment windows; this does not promote those candidates to verified source edits.

Evidence identities include run, artifact role, event/region identity and interval. Timeline speech is exported twice in the original projection; content identity reconciles the copied JSON objects when selecting a fact. No detector deduplication or review-ID changes occur.

## Truth states

| State | Meaning |
| --- | --- |
| RECORDED | Stored signal/observation, such as ASR text, OCR box, PANNs class or affine transform. Does **not** mean human verified or ground truth. |
| DERIVED | Saved interpretation/projection such as canonical layout, motion event, music bed or source alignment. Arithmetic scale delta is explicitly labelled `scale − 1`. |
| UNKNOWN | Missing evidence or an explicit unknown artifact state; never a negative observation. |
| ILLUSTRATIVE | Educational System-mode diagrams or affine-derived vector illustrations. Not saved flow points or run telemetry. |

Execution badges remain separate: EXECUTED requires saved stage status; CACHED means an artifact exists. Node highlighting says **Evidence active at cursor**, never “running”.

## Inspecting a fact and tracing lineage

Moment shows real sampled frame/OCR geometry, speech, measured transforms, layout, text, audio, source and provenance. Select a fact for saved fields, confidence if present, uncertainty, producer, implementation and content-hash identity. Implementation/raw evidence stay collapsed. Node inspection adds INPUT → METHOD → SIGNALS → OUTPUT → DOWNSTREAM and matching facts at the same timestamp.

Fact selection highlights only existing registry edges upstream from media and downstream to canonical/source edits. These are **repository dependency relationships**, not proof that every edge ran or a persisted per-execution span trace. A source candidate's ASR, spectral/vocal audio, visual and timing evidence are kept independent and local to saved support windows. Missing visual/local-feature evidence is UNKNOWN; global alignment coverage is never called visual similarity.

## Supported evidence and limits

- Speech segments and nearby word timestamps; model/version only when saved.
- Raw OCR text when available, normalized boxes, role, placement, case, line count and supported style fields. Exact font remains UNKNOWN.
- Saved affine matrix, scale, center delta, RANSAC inliers/ratio, matching count, confidence and window. Nearest transforms outside the window are not attributed to the cursor. A cut across a transform pair is labelled as such, not as an editorial zoom.
- Canonical layout/text/visual hypotheses with explicit uncertainty.
- RMS, spectral flux, PANNs/AudioSet observations, fused music and discrete sound events. No invented music probability series or exact SFX identity.
- Local source windows and saved independent corroboration. Visual provenance remains UNKNOWN without validated visual evidence; no source-match policy changes.
- Existing source operations remain separate from pixel provenance; KEEP/REMOVE/MOVE semantics are untouched.
- CREATE snapshots can lack media hashes or modality artifacts. They remain UNKNOWN; clip-local timelines are explicitly labelled and not remapped onto unrelated source time.

Projection bounds are unchanged: transforms 180, OCR 240, audio classes 300, word timestamps 2500, source speech 1800 segments, curves 900 points. Missing/capped intervals are not filled. No new optical-flow measurements, regional matching, model traces, CPU/GPU telemetry or renderer decisions are inferred.

## Playback and performance

**Trace** is evidence playback, not video playback or pipeline execution. requestAnimationFrame drives the clock at 0.5× / 1× / 2× / 4×. React evidence updates are capped at ~10Hz rather than every animation frame. Reduced-motion changes stop current playback; an explicitly restarted trace updates at ~2Hz. No particles or stage-execution animation.

Catalog is loaded once; run detail is cached by ID. Interval indexes and cursor lookups are memoized. Mini previews are memoized; frame requests use sampled addresses and the existing HTTP cache. Playback does not refetch manifests or issue job requests. The existing frame route may decode **one bounded still** with FFmpeg; no full-video analysis/extraction is launched. Large matched-source integrity checks/seek latency can still delay preview frames; failed access shows “No recorded frame available”.

Measured index/lookup timings and actual browser request counts are in `artifacts/system_lab_real_run_trace_v1/runtime.json` and `validation.json`. These are local measurements, not production performance guarantees.

## Read-only guarantee and future sandbox

No new backend endpoint, production configuration, worker operation, dataset/review/database write, model dependency/download, threshold change or analysis rerun. Only static UI projections, code, tests, documentation and validation artifacts are written. The existing sandbox affordance remains disabled. A future isolated node benchmark must have a separate execution API and explicit authorization; this inspection surface does not provide either.

## Validation

Focused helper/projection tests and Chromium exercise millisecond cursor synchronization, real cached runs, timeline segment selection, source corroboration, unknowns, fact lineage, trace speeds/request bounds, reduced motion, frame identity, keyboard controls, responsiveness and the unchanged normal product shell. The browser uses the existing GET-only frame adapter when the production backend is unavailable; no production server/worker startup is required. Reviews and frozen baseline bytes are checked before/after.

## Design / HIG review

Reviewed the actual Chromium screenshots at 1440, 1920 and 1024px using the frontend, HIG, UI/UX and motion-design guidance. The shell and its graphite tokens remain unchanged.

Fixes found through inspection:

- **Hierarchy:** fact selection retained the old inspector scroll position and could hide WHAT/STATE. Selection now resets inspector scroll. Raw matrices move below the implementation disclosure; compact measured values remain above it.
- **Evidence clarity:** source support originally read as a JSON wall. Independent ASR/audio/timing channels now show saved values independently; unavailable channels stay UNKNOWN. Transform-pair scale and broader event-span delta are explicitly distinguished.
- **Loading truth:** asynchronous stills could briefly look current after a large seek. Pending/older sample addresses are now dimmed and masked with a loading state, including miniature graph previews. `aria-busy` stays true until the selected sample loads. The displayed frame timestamp is separate from the exact evidence timestamp.
- **Accessibility:** native buttons/selects/range retain keyboard behavior and visible focus. The range exposes millisecond `aria-valuetext`; state names are text, not color alone. Loading is exposed through `aria-busy`. Reduced-motion removes decorative flow and lowers explicitly requested trace updates.
- **Responsive behavior:** the existing desktop workspace is preserved. Compact trace controls fit the 1024px toolbar without horizontal overflow. A full phone graph layout and a comprehensive assistive-technology audit are outside this task.

Residual limits: the dense inspector can scroll; actual preview latency depends on the existing media endpoint. Dependency highlights do not assert an executed call chain. Unknown provenance/font/effect identity is deliberately not filled in.
