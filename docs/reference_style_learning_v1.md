# Reference Style Learning → CREATE Bridge v1

## Current readiness

The bridge is implemented. **The current styles are not validated for CREATE.**
There are 12 frozen references and zero human observation reviews. Double Coverage
has nine references: two candidate presentation clusters (three and four samples)
and two insufficiently repeated outliers. Anton, Boxer and Lacy remain separate
one-reference populations. These are observational clusters, not validated editor
identities or claims that a creator always edits this way.

The user requested waiting for human reviews. No further style renders or
activation should run until those reviews arrive. Four preliminary comparison
videos completed before that reply; their generated outputs are explicitly
`UNVALIDATED_PREVIEW_ONLY`. See `artifacts/reference_style_learning_v1/review_gate.json`.
No human judgments were manufactured.

## Reused path

```mermaid
flowchart LR
  A[Frozen Analyzer v2 artifacts] --> B[Existing append-only observation reviews]
  B --> C[Population-scoped ReferenceStyleProfileV1]
  C --> D[LearnedCreativeTemplateV1]
  D --> E[Creative Setup learned style ID]
  E --> F[Server resolves canonical template]
  F --> G[New source evidence and existing edit plan]
  G --> H[Canonical EditTimeline]
  H --> I[Existing renderer]
```

ReferenceDNA, source matching, Editor Brain, source edit spans and acquisition
remain authoritative in their existing systems. This bridge neither analyzes
new media nor constructs source removals. Captions use existing ASS grouping,
font measurement and safe wrapping. B-roll uses existing semantic local-asset
selection; geometry uses the existing viewport and crop contracts.

## ReferenceStyleProfileV1

Identity: `profile_id`, `name`, `population`, `cluster`, `source_references`.
Sections:

| Section | Fields |
|---|---|
| Framing | aspect ratio, media box, face scale/position, crop behavior, corners, background |
| Headline | enabled, box/zone/width class, lines, case, persistence, font category, background box |
| Captions | box/zone, phrase length/cadence, case/lines, active word, box/stroke/shadow, size/font category |
| Motion | punch-in rate, zoom magnitude, reframe behavior, event rate |
| Layout | family, transitions |
| B-roll | rate, average duration, mode, semantic relationship |
| Audio | music presence/level relationship, SFX rate/types |
| Pacing | cuts, visual changes, static interval, opening behavior |

Every field contains `value`, `state`, `support_count`, `sample_count`,
`confidence`, `evidence_refs`. Unknown values and confidences remain null.
Source-specific text, media and timing instructions are not profile fields.

The extractor only maps properties that the frozen observations actually contain.
Several requested fields therefore remain UNKNOWN, including reliable exact font,
corners, music level and recurring motion cadence in this dataset.

### Trust and aggregation

- CORRECT human reviews confirm the exact immutable observation/hash.
- Wrong, Partial and Unverifiable observations contribute no executable property.
- CONFIRMED properties can execute; SUPPORTED consensus preferences may supply
  defaults, subject to manual choices and safety bounds.
- Unreviewed detections stay UNREVIEWED even when their detector confidence is high.
  They appear only in `preview_rules`.
- UNKNOWN properties are ignored; ordinary IDEOGEN defaults are explicitly
  fallback behavior, not an inferred reference match.
- One contribution per reference/property. Neighboring boxes have maximum
  normalized coordinate difference .08; distant boxes are contradictions, not
  blindly averaged. Tied incompatible human-reviewed evidence is UNKNOWN.
- Rates require complete cached coverage and all corresponding observations
  human-confirmed. A detected event is not evidence of complete cadence coverage.
- Verified source alignment never grants permission to copy presentation or
  change the new source's edit decisions.

Clustering is deterministic: coarse media-region family and caption vertical
band. It splits only populations with at least five references and at least two
groups supported by two references each. Other samples remain insufficient;
small populations keep one profile. No clustering model or new dependency.

## LearnedCreativeTemplateV1

Contains profile/population/reference identities, execution eligibility, normalized
canvas and media/text geometry, logo policy, bounded motion/layout/B-roll/audio
preferences, field states, face targets and warnings. `rules` contains only
confirmed/supported properties plus defaults; `preview_rules` may show unreviewed
observations. Unknown fonts map to supported IDEOGEN fonts without an exact
font-match claim. The current transfer uses Inter/default font treatment; exact
font recognition is not implemented.

No renderer code, reference text, source crop pixels, reference B-roll assets,
copyrighted music or reference motion timestamps are accepted.

### CREATE integration

`layout.learned_template_id` is optional. Backend validation resolves it from the
canonical registry and verifies its CAS artifact; arbitrary request geometry does
not become a template. An unreviewed-only template is rejected by configuration
validation and timeline application. The base `layout.template_id` and learned ID
are mutually exclusive; choosing one clears an inherited alternative on merge.

Creative Setup fetches one lightweight style catalog. Cards show real reference
videos, population/sample count and review status. Selecting a style shows the
reference and current-source composition side by side. Save is disabled for an
unreviewed style. Base templates still work. Refresh from reviews rebuilds only
the cheap projection; it never invokes Analyzer, ASR or clip selection.

Human review is now directly discoverable at **Video Intelligence → Review →
Editing style observations** (`#video-intelligence/review?mode=observations`).
This reuses the existing frozen reference workspace, defaults to a Double Coverage
reference and Layout, and exposes Caption/Text in the modality selector. The
separate Short approvals view retains its existing verdict semantics. The same
observation workspace remains available in Learning; no second review store exists.

Manual crop/layout, caption settings, headline and logo choices retain priority.
Existing generation configs and stored EditTimeline documents remain readable.

### Framing and execution

Normalized viewport boxes are transferred to the new canvas. Source cropping uses
new-source cached face boxes (confidence >=.8, evidence within 1.25 seconds).
Single faces can follow speaker changes and supported target scale/position.
Weak/missing evidence centers conservatively. Two visible faces without speaker
attribution preserve the full conversation rather than choosing a person.

Text uses the renderer's bottom-center anchor, not the center of an OCR box.
Headlines use existing generated/new-source text and measured wrapping; requested
headline width/line count are bounded. Captions transfer supported position,
grouping, case, size category, box and active-word behavior where present.

Validated punch-in rates can schedule bounded punches at the **new** story's
meaningful beats: <=2/10 seconds, >=4-second spacing, at most six, <=8% zoom;
faces must stay inside the crop. Unvalidated motion remains advisory.
B-roll preferences only limit/reformat already relevant local assets and return
to the speaker; no reference asset is copied. Duration preferences are bounded
to 1–5 seconds. Audio preferences are recorded but this bridge does not add an
audio mixer or automatically enable music/SFX without supported execution/assets.

A narrow renderer correction preserves learned trajectories instead of locking
their first crop. Historical explicit source crops stay locked. FFmpeg software
scaling stalls when sendcmd changes dimensions on this VM; the CPU path fixes
crop dimensions, preserves face-position changes and records a render warning.
CUDA retains the existing dynamic-dimension path. No renderer replacement.

## Persistence and endpoints

Existing DatasetRegistry/CAS stores immutable profiles/templates via
`learned_styles_v1.jsonl`; `learned_style_catalogs_v1.jsonl` is an append-only
catalog publication history. Historical IDs remain resolvable. Registry snapshots
include both records and their content hashes. Existing frozen artifacts/reviews
are not rewritten. These files and referenced CAS objects must be backed up using
the existing portability workflow, not only the experiment directory.

- GET `/api/video-intelligence/learning/calibration/styles`: read-only catalog.
- POST `/api/video-intelligence/learning/calibration/styles/rebuild`: re-project
  current frozen evidence and reviews; no detectors/model calls.
- Existing reference media/review endpoints remain the review workflow.

The running backend needs a normal reload to load the new registry contracts.
It was not restarted as part of this task. Browser verification used the real
fresh-code catalog through an intercepted read response; live media came from
the existing backend. Fresh-process API tests verify the new endpoint directly.

## Demonstration and measurements

`artifacts/reference_style_learning_v1/` includes two real reference excerpts and
two eight-second, 1080×1920 **unvalidated** style previews using the cached normal
production source `20261012-214402-57cfed`, source 109.264–117.264 seconds. It uses
the existing selected span and cached ASR, not a new selection. Both generated
outputs have 8.000-second audio and video, measured A/V delta 0.000 seconds.

| Stage | Measured |
|---|---:|
| Profile projection (12 frozen references) | 308.48 ms |
| Template generation/persistence | 305.52 ms |
| Timeline construction A / B | 0.757 / 0.194 ms |
| Framing projection A / B | 0.279 / 0.239 ms |
| Render A / B | 3.535 / 3.324 s |
| ASR / Analyzer / model calls | 0 / 0 / 0 |

Both media viewport boxes equal the compiled normalized intent (max coordinate
error 0). This is **not** a pixel likeness score. Real face evidence was missing
for these source intervals, so both used centered fallback; synthetic cached
face tests cover speaker changes. Headline, font, colors, motion and caption
semantics remain unvalidated. The demo does not prove professional style fidelity.

To regenerate only after human reviews and explicit resumed demonstration work:

```bash
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_reference_styles.py --render-reviewed
```

Default invocation only projects/persists profiles and reports review blockers.
The artifact-only `--unvalidated-previews` option is not production CREATE and
must not be rerun while the user's wait-for-reviews instruction is pending.

## Verification and next step

Focused tests cover population separation, immutability/trust, unknowns,
canonical persistence/restart, geometry/text/manual overrides, bounded B-roll,
safe audio behavior, normal EditTimeline integration, legacy templates and a
real FFmpeg camera-position/CPU-zoom fallback check. Frontend production build
passes with the existing bundle-size warning. Browser checks: one catalog read,
no writes/loops, unreviewed Save blocked, base-template switching, no page errors,
390-pixel layout without horizontal overflow.

Next: review representative Double Coverage Layout and Caption/Text observations
in Video Intelligence → Review → Editing style observations, including noisy
headline detections. Enter a reviewer name to enable the four verdict buttons.
Refresh from reviews in Creative Setup. Resume the two-style render comparison
only once the properties are confirmed. Broader motion/audio/style fidelity needs
reviewed evidence; no thresholds or matching behavior need changing for this step.
