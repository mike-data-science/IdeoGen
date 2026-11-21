# System Lab v1

## Product surface

Open **System Lab** in the top-level sidebar or `#/system-lab`.
It is independent from Video Intelligence. Architecture, Pipelines, Technologies,
Experiments, Features, Glossary and Evolution share a read-only workspace.

The intended reader is learning how IDEOGEN works, not operating a pipeline.
Human explanations come first; implementation paths, hashes and contract sketches
are progressively disclosed. The existing Public Sans / Martian Mono typography
and light product palette remain in use. Branch color identifies a signal family;
written status labels identify maturity. No status depends on color alone.

## Data source and build

```bash
cd /data/IDEOGEN
.venv/bin/python scripts/build_system_lab_v1.py
```

The standard-library builder reads current code and bounded, allowlisted experiment
summaries. It never imports pipeline stages or opens media, models or databases.
It extracts the clipping/research stage registrations from the AST of
`backend/server.py`, pins implementation files by SHA-256, and records declared
module versions where available. It also imports the existing
`docs/technology_registry_v1.json` research recommendations.

Editorial explanations and conceptual data relationships are curated alongside
verified paths in the builder. They are **not** generated from model inference.
A missing implementation or technology evidence marker fails the build.
The browser receives a deterministic generated JSON module in a lazy-loaded chunk.
There is no new backend service, database, collection or API.

Current scope:

| Registry | Entries |
| --- | ---: |
| Implemented stages, including experimental/failed paths | 23 |
| Data relationships | 31 |
| Guided pipelines | 6 |
| Technologies | 36 |
| Experiments with bounded summary/document evidence | 27 |
| Features | 20 |
| Glossary terms | 39 |

The snapshot is a **working-tree** view. Its base Git HEAD is recorded; each
implementation hash can include uncommitted work. It is not a deployment health
check, installed-model inventory or live collection monitor. Regenerate after
relevant source/benchmark changes, then rebuild the frontend. Snapshot generation
is intentionally explicit and does not run during a collection job.

### Reality/status rules

- **Production:** registered or explicitly called by the current production code
  path. Does not certify weights, hardware or a running process.
- **Implemented:** code exists, without a blanket production claim.
- **Experimental:** a bounded implementation/prototype, not automatically adopted.
- **Failed experiment:** a concrete failed gate; code remains inspectable.
- **Research candidate / rejected:** saved research recommendation or decision;
  never inferred to be installed from a document mention.
- **Planned:** future capability, shown in Evolution instead of a working pipeline.

Adoption decisions and results are normalized only where evidence is clear.
Other experiments explicitly say the adoption decision or metrics are not
normalized. Folders without a recognized bounded summary or matching document
are omitted; this is not an exhaustive historical run ledger.

Historical results shown include Source Matching v2 (9 EXACT, 139 PROBABLE,
31 NO_MATCH in its saved snapshot), failed regional provenance (0/19 agreement,
19 abstentions), failed visual-evidence repair promotion, and the canonical v1.1
human-calibration baseline. These are not current Double Coverage counters.
Editing DNA remains planned/not started. ReferenceDNA v2 is an existing
observational artifact and must not be confused with that future learning layer.

## Architecture and interaction

The initial map groups stages into Input, Speech, Audio, Vision, Evidence,
Learning, Editing and Storage. Opening a branch drills into its actual stages;
“All stages” and the expandable stage list provide alternative navigation.

The graph supports pointer pan, zoom, fit, branch collapse, keyboard-selectable
connections and nodes, a right-side node/edge inspector, and guided path focus.
Connections describe data contracts; the map does not pretend that parallel
analysis branches form one linear runtime order. Edge schema examples are
labeled explanatory sketches, not fabricated live payloads.

The node inspector includes purpose, technical method, inputs/outputs,
features, tools, version/hash, consumers, relevant experiment metrics, limitations,
implementation evidence and glossary links. Escape dismisses inspectors.
A pipeline explainer can step backward/forward, play or pause. Moving tokens and
feature/frame illustrations explain data flow. Reduced-motion mode removes
continuous animation while retaining the explanation and manual controls.

At narrower desktop sizes the grouped graph changes arrangement to keep labels
legible. Below 600 px, a readable branch/stage list replaces the tiny graph;
mobile pipeline illustrations show the current panel rather than shrinking all
four panels into unreadable labels. The graph remains the desktop primary view.

## Registry contracts and future sandbox

The JSON contains SystemNode, SystemEdge, TechnologyEntry, ExperimentEntry,
FeatureEntry and GlossaryEntry shaped records. Nodes include stable IDs,
`implementation_id`, version/file hashes, `compatible_input_contract` and
`compatible_output_contract`. Those compatibility fields currently describe the
inputs/outputs; they are **not** certified executable adapter schemas.

A future sandbox must:

1. Define actual versioned machine-validated adapter contracts for a selected node.
2. Pin implementation/model/configuration versions and input artifact hashes.
3. Execute against isolated immutable benchmark inputs, never active collections.
4. Preserve calibration versus holdout separation and report abstentions/failures.
5. Compare quality, CPU/GPU cost and storage before any separately approved change.

For example, ORB versus a researched DINOv2/FAISS retrieval path could share a
regional-match contract. This version neither installs those models nor swaps
implementations. The Evolution sandbox affordance is disabled.

## Read-only safety

- No System Lab fetch calls, write endpoints, model execution or media playback.
- No analysis-registry or human-review writes from the builder or browser.
- The existing app-wide Instagram startup/hourly acquisition sync is suppressed
  while a System Lab URL is active, including a second check after a pending
  status response. Other application paths keep their behavior.
- Existing global job-list reads can still occur in the shell. Graph, search,
  filters and explain steps do not issue requests.
- Source matching thresholds, raw detections, canonical outputs, KEEP/REMOVE/MOVE,
  worker behavior and human reviews are untouched.
- Evidence uses repository-relative paths and hashes. No raw review notes,
  credentials, cookies, connection strings or arbitrary artifact JSON are served.

## UX/HIG review and fixes

Reviewed as a web workspace using the installed frontend-design, UI/UX Pro Max,
motion-design and HIG compliance guidance. Screenshots were inspected at
1920, 1440, 1024 and 390 px. The Chrome DevTools connector was unavailable;
installed Playwright Chromium supplied the real browser checks.

| Finding | Fix |
| --- | --- |
| Graph labels shrank too far at 1024 px | Compact grouped layout with full-size labels |
| Mobile graph and four-panel illustrations became illegible | Branch list and current illustration panel; mobile pipeline chooser |
| Long research technology cards overflowed on mobile | Constrained grid children and explicit wrapping |
| Research recommendations could be mistaken for adoption | Separate labeled research/failed/planned states and snapshot scope |
| App-wide acquisition sync could violate a read-only visit | Guard startup and pending-response sync on System Lab URLs |
| Keyboard users needed an alternative to pan/drag | Stage list, focusable connections/nodes, explicit zoom controls |
| Inspector dismissal and motion accessibility needed care | Labeled close, Escape, visible focus, touch sizing, reduced-motion support |

Small metadata and technical hash text are intentionally secondary. Critical
labels, decisions and explanations are readable without opening technical details.
The existing shell's icon-only mobile sidebar and topbar are retained.
No native screen-reader session, localization pass or dark-mode redesign was done.

## Verification

```bash
.venv/bin/python -m unittest discover -s pipeline/tests -p test_system_lab_v1.py -v
cd app
npm run build
npm run dev -- --host 127.0.0.1 --port 4188
# In another terminal, from the repository root:
node app/tests/systemLabV1.browser.mjs
```

The browser test uses isolated mocked shell GETs and blocks every write. Its
Instagram fixture reports connected to exercise the read-only startup guard.
It validates actual graph/inspector/filter/search controls, explanation play/step,
Back/Forward/direct reload, disabled sandbox, keyboard focus, reduced motion,
responsive overflow and zero analysis requests/write attempts. It does not start
or relabel any real collection.

Snapshots, browser results, UX review and screenshots are under
`artifacts/system_lab_v1/`. The frontend production build lazy-loads this feature;
the existing main-bundle size warning remains separate from the System Lab chunk.
