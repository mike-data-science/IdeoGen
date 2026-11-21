# Reference style blueprint v1

## Why this next

The saved Claude/Gemini research and the architectural audit recommend structured reference grammar, human validation and renderer-neutral intent before copying professional edits into CREATE. IDEOGEN already has ReferenceDNA, frozen multimodal predictions, append-only observation reviews, EditingProfile and canonical rendering. This addition reuses those systems; it does not add another detector, model, registry or renderer.

A new read-only `ReferenceStyleBlueprintV1` projection makes existing reference framing and editing observations visible beside real playback. It appears in the existing **Video Intelligence reference Review mode and Learning review workspace**, under **Reference framing & edit style**.

## Contract

`video_intelligence/reference_style.py` takes a frozen baseline, verified prediction artifact and existing ValidatedReferenceDNAView. Output:

- identity: blueprint ID, reference/baseline IDs, population/title, duration;
- representative framing, caption and headline observations: normalized bbox, label/zone, timing, evidence refs, review ID and state;
- bounded chronological motion/layout/B-roll/music/SFX observations, linked to review observation IDs;
- confirmed/unreviewed/held counts and existing operation eligibility;
- original media/artifact hashes and confirmed review IDs;
- explicit unknown fields: exact font, weight/color, corner radius, source crop transform, animation curve;
- `execution_enabled:false`, single-reference scope and warnings.

Representative observations prefer human-confirmed evidence, then longest observed duration, with stable ID tie breaking. This selects a real observation; it does not invent averaged geometry. Non-finite/out-of-bounds boxes and invalid intervals are omitted rather than silently clamped.

INCORRECT, PARTIAL and UNVERIFIABLE observations do not become positive style suggestions. They remain in the existing review layer and are counted as held. Unreviewed detections may be previewed but never become validated learning preferences. Confirmation of one caption is not whole-reference approval or professional provenance.

## UI and request behavior

The existing calibration detail GET returns an additive `style_blueprint`; no extra request is needed. Expanding/collapsing the preview is local. Clicking geometry/event timing seeks the existing video player. A normalized composition map distinguishes dashed unreviewed boxes from solid confirmed ones. Where loaded, actual video metadata supplies the map's aspect ratio; otherwise aspect ratio stays explicitly unknown.

Only eight event summaries are previewed; the full existing modality review queue remains below. The preview is collapsed by default, bounded, keyboard accessible and responsive. A successful explicit human judgment refreshes the shared detail once so stale/rejected predictions cannot remain positive preview evidence. No polling or review writes happen automatically.

## Real data validation

Derived blueprints were generated for the existing **12 frozen references**: Double Coverage ×9, Anton, Boxer and Lacy. Cached evidence only; no ASR, detector or model rerun. There are **zero real human observation reviews** currently. Thus all available presentation observations are explicitly unreviewed and no new creator-wide editing rules are claimed.

Artifacts: `artifacts/reference_style_blueprint_v1/summary.json` and one blueprint per reference. Screenshots: `learning_style_desktop.png`, `learning_style_mobile.png`. Browser validation uses real cached Lacy media, confirms event seek, one shared detail request, no request loop, no horizontal overflow and zero real review writes. Separate fixture tests cover append-only review/correction and read-only projection behavior.

The Lacy sample exposes center caption geometry and visual layout intervals. These observations remain detector hypotheses; a full-visual label does not establish B-roll origin. Exact fonts, source framing transforms, assets and arbitrary animated compositions are not reconstructed.

## Toward Instagram-style creation

This is the inspectable bridge, not an automatic imitation promise. Next, review presentation observations in at least 3–5 appropriate professional references. Existing EditingProfile logic can then distinguish common/consistent preferences from contradictory or story-specific choices. Only eligible, validated preferences should guide a future opt-in presentation policy through existing templates/EditTimeline. KEEP/REMOVE/MOVE guidance still requires verified source/edit evidence; a final-only Instagram reference cannot teach source compression.

CREATE, Editor Brain, selection, rendering, templates and captions execution remain unchanged. A source match alone does not prove a reusable editing style, and the current zero-reviewed corpus cannot support 1:1 automatic style reproduction.

## Current workflow readiness

The refined source matcher now exposes 9 protected EXACT pairs and139 PROBABLE hypotheses in the real collection. PROBABLE remains distinct from verified source evidence. Automated source hypotheses do not approve multimodal observations, establish professional provenance or enable this blueprint for CREATE. Review in the existing workspace is the next required evidence step.
