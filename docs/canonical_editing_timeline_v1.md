# Canonical Editing Timeline + Review Deduplication v1

The calibrated v1.1 projection is documented in [Human Validation Calibration](human_validation_calibration_v1.md).
The current `regions` API uses v1.1; `regions_v6` preserves the original completed
v1 review set. The implementation and measurements below describe the v1 release.

## Scope and evidence

A deterministic read projection above Temporal Coherence v2, cached visual identity,
and Motion + Sound v1. No new detector, model, media decode, transcript, matching
policy, source selection or analysis run. Frozen input payloads and previous human
reviews remain immutable. This is not Editing DNA and activates no CREATE style.

The old review stream mixed layout, provenance and narrative source selection.
Caption groups were separated by OCR case/vertical-line variants; audio fragments
and compound event children could appear separately. Source KEEP was easily read
as a claim that all displayed pixels were source-native.

## Architecture

`reference_timeline(registry, frozen_result)` loads existing SHA-verified caches,
reuses v2 fusion, and compiles `CanonicalEditingTimelineV1`. It is read-only and
runs without a valid motion stage or visual cache: missing evidence stays unknown.
Only the explicit four-reference benchmark persists new content-addressed timeline
objects through the existing media-knowledge registry (`temporal_fusion` kind,
`canonical_editing_timeline_v1.0` version). There is no second database.

The timeline has ordered, contiguous, non-overlapping state segments covering the
reference duration. Layout, supported visual-origin changes, visual replacements
and narrative joins create boundaries. Caption words and OCR samples do not.
Adjacent identical states merge; a removed-source join remains an explicit boundary.
Fine motion/audio events are referenced by IDs, not expanded into frame states.

### Independent visual dimensions

- Layout: FULL_FRAME, TOP_BOTTOM_SPLIT, LEFT_RIGHT_SPLIT,
  PICTURE_IN_PICTURE, MULTI_PANEL, END_CARD, UNKNOWN_LAYOUT.
- Provenance: SOURCE_NATIVE, SOURCE_REFRAMED, SOURCE_PLUS_INSERT,
  INSERTED_VIDEO, INSERTED_IMAGE, GENERATED_GRAPHIC, UNKNOWN_PROVENANCE.
- Semantic role: TALKING_HEAD, BROLL, REACTION, GAMEPLAY, SCREEN_RECORDING,
  IMAGE_REFERENCE, GRAPHIC, END_CARD, UNKNOWN_ROLE.

`VisualRegionV1` has a normalized bbox, panel identity, independent provenance and
role, optional source identity and evidence. Split requires two panel tracks;
When cached samples exist, a split requires at least two supported samples; a lone seam remains uncertain. PIP/multiple arbitrary panels require cached geometry. Half-panel bboxes without
an exact seam are explicitly structural estimates. Full-frame means canvas
structure, not that the scene contains a speaker. Native split footage is legal
and does not become B-roll. Conflicting pane identity becomes UNKNOWN.

### Visual identity and boundaries

`VisualIdentityMatchV1` projects existing local perceptual/feature evidence.
Source attribution requires the frozen verified pair. A visual mismatch also
needs a comparable source view and independent aligned source audio before it
supports an inserted origin. Source-speaker crop mismatches are guarded. B-roll
additionally requires semantic supporting-footage evidence; otherwise the UI says
“Possible inserted visual — origin uncertain”. A single mismatch or continuing
speech does not prove insertion. Sparse origin samples must persist for a state
boundary; they do not create frame-by-frame states.

Within an existing candidate, observed native-to-inserted change moves its start;
source return ends it. Internal cuts stay child events. Adjacent candidates merge
only with cached inserted-origin evidence across the join. No boundary is extended
through an unsupported interval simply to match a target duration.

### Captions, branding and embedded text

Caption reconciliation uses compatible normalized geometry/size/style within one
reference. Changing words and uncertain OCR case are not separate caption-system
identities. Confirmed case/style differences remain separate. A capitalization
distribution preserves disagreement. Child IDs and raw detections are retained.

Observed intervals are unioned. At most 1.5s gaps with >=80% speech support can be
explicit SUPPORTED_BRIDGE intervals. Longer gaps remain UNKNOWN. Long sparse
geometry/one-hit OCR tracks use sample windows, not their entire envelope as
observed coverage. Coverage reports directly observed, supported and unknown ms
within the track, plus video duration/observed-video ratio. A spanning track ID
in a state does not claim captions are visible through its unknown gaps.

Explicit text-region ownership produces EMBEDDED_SOURCE_TEXT. Off-center corner
text without lexical support is TEXT_OWNERSHIP_UNKNOWN, excluded from editor
captions. This is a conservative hold, not a new TV-logo detector. Brand/watermark
tracks remain separate persistent objects.

### Narrative source operations

Original KEEP_SOURCE/REMOVE_SOURCE/MOVE_SOURCE fields and verification remain
unchanged. New IDs/display fields reference original operations. KEEP has visual
override child refs: retained speech and inserted visuals can coexist.
SOURCE_REMOVAL displays the removed source span/duration and final edit join;
zero final duration never means zero source content was removed.

### Audio continuity and origin

MUSIC_BED intervals merge across overlaps/short gaps and speech. Explicit music
change, silence break or incompatible known fingerprints prevents merging.
Observed intervals and unknown internal gaps remain available. SFX/stings stay
separate. Events already reviewed as part of an editorial beat are not duplicated
as standalone child review items.

SOURCE_AUDIO_NATIVE requires verified cached comparison. Editorial addition
requires aligned speech plus verified absence of that event in source audio.
Lack of a source event detector is not proof of absence; real cases here retain
UNKNOWN_AUDIO_ORIGIN. No new audio/source analysis was run.

## API and review

`projection=regions` now returns review_projection_v6 with canonical_v1 versioned
observation IDs. Queue summaries load cached evidence only. Detail adds a thin
layout timeline in the same request. `raw`, `regions_v1`, `regions_v2`, and
`regions_v5` retain old observations/identities; previous reviews are not reassigned
to aggregate tracks. New aggregates need their own explicit human decisions.
Confirmed canonical observations use the existing append-only review contract and
existing learning safety rules. Nothing is automatically confirmed. Cached geometric split intervals remain hypotheses: visual inspection still found overlong boundaries, so this version is ready for calibration, not an accuracy certification.

Minimal Teach IDEOGEN changes: clickable layout strip; panel origin independent
of layout; one caption style item with phrase count/coverage; unknown text ownership;
source removal duration; visual overrides inside retained source story. Underlying
detections remain lazy under View evidence / Technical details. No new overview
fetch or polling loop. Subsecond regions retain distinct timestamp labels.

## Bounded real validation

Four frozen cached examples only. Current v5 review baseline → canonical:

| Reference | Raw predictions | Before | After | Caption identities |
|---|---:|---:|---:|---:|
| Cris Carter | 68 | 8 | 4 | 4 → 1 |
| Baltimore Ravens | 174 | 34 | 23 | 1 → 1 |
| Bobby Green / Arman | 150 | 34 | 29 | 1 → 1 |
| Mark Sanchez | 68 | 11 | 10 | 1 → 0 eligible, 1 ownership-unknown |

Totals: 460 raw predictions, 87 old review items, 66 canonical review items.
Bobby has 13 layout intervals; the spurious one-sample split at 2–2.75s is now UNKNOWN_LAYOUT. Its cached 5–18s split candidate includes a true split at 11.62s, but full-frame visuals at 5s and 17.62s show unresolved boundary errors; the 32–35s candidate is retained.
frozen pair is PROBABLE, so both panels' source origins remain UNKNOWN.
Mark's cached bottom-right track overlaps branding/news areas; actual yellow
center captions are visible in the old contact sheet but were not captured by
that detector. They are missing evidence, not absent captions. Its unverified
source pair cannot establish inserted-vs-native truth.
Baltimore retains five visual candidates, including the existing 8–12s region;
this pass does not claim newly measured earlier/later boundaries or confirmed
B-roll purpose. No positive source-return sample establishes real-case refinement.
Fixture tests prove source-return refinement and source-native split coexistence.
Selected music evidence was already one bed per reference (except Cris UNKNOWN);
no real music-fragment reduction is claimed for these four examples.

Read-only browser validation used the real 12-reference queue: video load/seek,
caption aggregation, panel explanations, lazy raw evidence, no repeated queue
requests, 1920/1440/1024/390px without page overflow, no review submission. Screenshots
are under `artifacts/canonical_editing_timeline_v1/`. Artifact audit confirms source
registry records and collection documents unchanged. Only new derived CAS records
were appended. Full collection processing was not invoked.

## Operations, persistence and limitations

Reproduce the bounded benchmark:

```bash
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_canonical_editing_timeline_v1.py
```

Backup the existing dataset registry JSONLs and content-addressed objects using
the established portability workflow. `artifacts/` contains disposable reports,
not authoritative labels. All earlier objects/reviews remain available.

Current compilation is tens to hundreds of milliseconds per reference on this VM;
see runtime.json for measurements. Repeated reads recompute cheap fusion but never
rerun detectors. Source/media identity caches are reused. Arbitrary unknown font,
color, ownership, audio origin and panel provenance remain unknown.

Human Validation is ready for the bounded semantic queue, with these explicit
uncertainties. This is not a claim of detector accuracy or readiness to learn
unreviewed styles. Start manually in Video Intelligence → Review → Teach IDEOGEN.
