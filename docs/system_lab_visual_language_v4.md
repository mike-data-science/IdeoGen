# System Lab visual language v4

## Scope

Presentation upgrade over System Lab v3 and Real Run Trace v1. The shell, graph geometry, run selection, evidence normalization, shared millisecond cursor, playback and saved contracts are unchanged. `SystemLab.tsx` gains only a stylesheet import, scoped class and `data-mode` for presentation. No Analyzer, dataset, review, source matching or canonical code changes.

## Material and color

The workspace uses tinted ink (`#151d2b`), a graphite sidebar (`#141b2a`), satin modules (`#1c2637`) and raised controls (`#27334a`). Iris (`#b9b4ff`) marks selection and the shared cursor. Mint marks recorded evidence, iris derived evidence, steel UNKNOWN, amber experiments and muted red failure. Existing explicit state labels remain; color never replaces semantics.

Five elevations:

1. Calm dotted canvas, no blur.
2. Satin nodes and inset timeline lanes.
3. Selected modules and controls: fine iris edge, inner top highlight, darker bottom edge and restrained shadow.
4. Floating inspector/context lens: 94% opaque tinted material and soft shadow. Toolbar, inspector and context menu alone use a supported 10px backdrop blur.
5. Native dialogs: opaque raised surface and darker backdrop.

Reduced transparency removes blur and makes glass opaque. Without backdrop-filter support, the near-opaque background remains readable. Saved media is never recolored or filtered. Existing loading masks and sampled-frame timestamp truth remain intact.

## Typography and interaction

Keep local Public Sans and Martian Mono. Inspector titles, glossary titles and evidence section headings use readable sans and sentence case; measurements, timestamps and artifact identities remain mono. No font dependency was added.

Selection, hover and lens entrance use 200–220ms easing. A one-shot lineage reveal explains selection; no permanent edge particles, bouncing or decorative animation. Reduced motion removes CSS transitions and animations while retaining the existing slower trace updates.

Moment mode emphasizes the single shared timestamp and active segmented control. Recorded coverage still controls node activity; visual treatment never implies execution. UNKNOWN receives a deliberate steel badge and patterned empty surface.

## Timeline and information views

Track lanes have inset depth, brighter observed intervals, distinct hatched UNKNOWN intervals and a shared iris playhead. Current intervals have an outline as well as color. Existing seek/drag/hover/keyboard behavior is unchanged.

Experiments retain saved baseline and proposed/saved comparison semantics. Layered comparison surfaces distinguish them without changing decisions. Models, Signals and Learn share the palette and typography; actual RMS remains recorded, conceptual diagrams remain explicitly illustrative.

## Responsive behavior

The 208px / 62px persisted sidebar remains unchanged. Inspector width is 390px on wide displays, 370px at 1440px, 330px at 1280px and 300px at 1024px. At 1024px, comparisons stack and compact controls retain their existing accessible labels. Graph zoom/pan remains available when automatic fit makes node details small.

## Validation

- Focused existing frontend tests: 26 passed.
- V4 browser: 16 scenario groups; recorded Cris Carter, Bobby Green/Arman and Ric Flair/Chamberlain. Checks include shared cursor, real frames, exact-font/provenance UNKNOWN, source corroboration, lineage, playback, all six sections and normal product shell.
- Viewports: 1920×1080, 1440×900, 1280×800, 1024×768. No toolbar or workspace overflow; inspector stays above timeline and leaves graph workspace visible.
- Text-token contrast: minimum 4.84:1 across eight foreground tokens and six base surfaces. This is a token check, not a claim about contrast within source imagery.
- Keyboard focus, reduced motion and reduced transparency exercised in Chromium.
- Read-only test blocks all non-GET/HEAD API requests; review/baseline/canonical canaries remain byte-identical. No inference or analysis calls.
- Frontend production build passes; existing main-bundle size warning remains.

See `artifacts/system_lab_visual_language_v4/validation.json`, `responsive.json`, `contrast.json`, `design_decisions.json` and screenshots. Before images are copied v3 captures at 1440×1000; after primary screenshots are 1440×900. Differences in graph fit from viewport height are not architecture changes.

## Design review and limits

Applied frontend-design, Apple web UI/HIG, UI/UX Pro Max and motion-design guidance. Before: equal dark surfaces, weak selection depth, warning-colored UNKNOWN, technical uppercase headings. After: luminance separation, material hierarchy, visible focus/state labels, readable headings and compact preserved geometry. Removed a broad proposal background found during screenshot review. At 1024px inspectors scroll and fitted graph labels can be small; zoom/focus remains the intended detail interaction. No full mobile redesign or measured GPU/FPS claim.

This task intentionally leaves all evidence generation and future Sandbox execution outside scope. No Git checkpoint, staging or commit.
