# IDEOGEN architecture freeze v1

**Date:** 2026-10-08 · **Scope:** architecture and integration boundaries only. [Machine-readable freeze](ideogen_architecture_freeze_v1.json) · [Technology Registry](technology_registry_v1.md)

This freeze maps existing capabilities into a longer-term architecture. It does not replace the current application, select a final renderer, or authorize new detector or engine execution. The Gemini/Perplexity research and tested HyperFrames guide were not present as local artifacts; the explicit research decisions in the task are recorded below, with primary project links for technology facts.

## 1. North Star

```mermaid
flowchart LR
  A[MediaAsset] --> E[EvidenceTimeline<br/>perception only]
  E --> P[Learned Editing Policy<br/>intent + style]
  P --> T[EditPlan / EditTimeline<br/>editorial intent]
  T --> C[CompositionGraph<br/>renderer neutral]
  M[MotionComponentRegistry] --> C
  R[AssetRegistry] --> C
  C --> X[Execution adapters]
  X --> O[Rendered output]
  O --> H[Human review + corrections]
  H --> D[Dataset Factory + performance]
  D -. future learning .-> P
```

The current product still runs its existing ScoreStage, EditTimeline, and FFmpeg render path. The new boxes are boundaries for incremental adapters, not a replacement pipeline.

## 2. Canonical contracts and responsibilities

| Contract | Owns | Must not own | State |
|---|---|---|---|
| **MediaAsset** | Identity by logical ID/hash; source video, short, image, audio, URL, creator, download, local cache and durable object references | Editorial decisions | Extension contract; Dataset Factory already has hash-addressed source/short records |
| **EvidenceTimeline** | Timed observations, confidence, detector version and source-match evidence | KEEP/REMOVE, hook, style or render decisions | Extension contract over existing analysis artifacts |
| **Learned Editing Policy** | Future policy reading evidence plus user intent/style and proposing decisions | Source perception or renderer code | Planned; do not rename current Best Clip scoring into a learned policy |
| **EditPlan / EditTimeline** | Retained spans, cuts, reorder, hook, ending, layout events, B-roll, captions, audio and presentation intent | Engine-specific implementation code | EditTimeline v1 exists; EditPlan expansion is future work |
| **CompositionGraph** | Timed, layered, renderer-neutral visual description | HyperFrames HTML, Remotion React or arbitrary generated code | Planned; no runtime schema yet |

EvidenceTimeline event families are speech, speaker, story/semantic, shot/scene, face, object, OCR/text, graphic, caption, audio event, music, visual motion, layout and source-match evidence. Each family can be absent or uncertain. Reverse Edit source-match evidence belongs here; its inferred cut interpretation belongs in an edit analysis or policy output.

**CompositionGraph boundary.** Nodes may later represent text, shape, image, video, SVG, Lottie, Rive, group/nested composition, chart, diagram, browser/UI card, shader, particle and camera. Common properties are transforms, timing, keyframes, easing, masks, opacity, effects, z-order, reusable component references, asset references and audio-reactive events. Normal AI generation emits structured plans, template IDs, component IDs, asset IDs and validated parameters. A separate reviewed Template Authoring workflow may use coding models to create *reusable versioned components*; it is not part of normal per-short generation.

**MotionComponentRegistry contract.** Address an approved component as `component_id@version` plus typed parameters and asset IDs. Layout IDs: `speaker_full`, `speaker_top_broll_bottom`, `broll_top_speaker_bottom`, `split_50_50`, `picture_in_picture`, `article_overlay`, `screenshot_overlay`, `dynamic_reframe`. Motion component IDs: `kinetic_text`, `statistic_counter`, `quote_card`, `comparison_cards`, `process_flow`, `timeline`, `browser_window`, `chat`, `notification_stack`, `graph`, `diagram`, `code_window`. Primitive IDs: `rise`, `pop`, `count_up`, `checklist_tick`, `typewriter`, `slide_in`, `scale`, `spring`, `stagger`, `mask_reveal`, `camera_push`, `path_draw`. These are an addressable catalog proposal; none is implemented by this freeze.

**AssetRegistry contract.** Future logical references cover images, transparent PNG/WebP, SVG, icons, screenshots, B-roll, video overlays, Lottie, fonts, music, SFX and character assets. Each asset needs content hash, source, creator/rightsholder, license, usage constraints, attribution and acquisition provenance before composition use. Dataset Factory artifact hashes are a partial identity foundation, not a licensed-asset catalog.

## 3. Existing module map

| Layer | Existing IDEOGEN capability | Status |
|---|---|---|
| Media identity | Ingest/source metadata; [`dataset_factory/contracts.py`](../pipeline/ideogen_pipeline/dataset_factory/contracts.py) and registry | Implemented, but no unified MediaAsset object |
| Speech and audio evidence | [`asr/stage.py`](../pipeline/ideogen_pipeline/asr/stage.py), [`diarize/stage.py`](../pipeline/ideogen_pipeline/diarize/stage.py), PANNs in [`events/stage.py`](../pipeline/ideogen_pipeline/events/stage.py), source audio intelligence | Implemented evidence paths |
| Story and visual evidence | [`source_analysis/stage.py`](../pipeline/ideogen_pipeline/source_analysis/stage.py), semantic units in `source_analysis/story.py`, scene/face/OCR/layout artifacts | Implemented paths; not one canonical EvidenceTimeline |
| Source↔short evidence | [`reverse_edit/`](../pipeline/ideogen_pipeline/reverse_edit/) | Implemented research/analysis path with uncertainty and gap validation |
| Selection | [`scoring/stage.py`](../pipeline/ideogen_pipeline/scoring/stage.py), `candidates/selection.py` | Implemented; remains distinct from edit construction |
| Edit construction | [`edit_timeline.py`](../pipeline/ideogen_pipeline/edit_timeline.py) | Canonical executable EditTimeline v1 implemented |
| Experimental planning | [`retention_planner/`](../pipeline/ideogen_pipeline/retention_planner/) safety, variants, sidecars, review | Packaged but opt-in/experimental |
| Execution | [`render/stage.py`](../pipeline/ideogen_pipeline/render/stage.py) and FFmpeg renderer | Current production path; unchanged |
| Learning data | [`dataset_factory/`](../pipeline/ideogen_pipeline/dataset_factory/) examples, preferences, human edit logs, performance records | Contracts/imports implemented; learned editing policy not implemented |
| User interface | `app/src/components/` and backend | Existing UI unchanged |

CompositionGraph, MotionComponentRegistry, AssetRegistry, adaptive profile dispatch, and alternate renderer adapters are **intentionally empty**. Existing caption tracks, camera trajectories, framing plans and render validation remain usable as they are.

## 4. Execution adapters and research disposition

The adapter consumes `EditTimeline + CompositionGraph` and approved assets/components; it never becomes canonical edit state. Current FFmpeg remains the execution path. **HyperFrames is the preferred first prototype; Remotion is a required same-fixture benchmark; the final engine decision is unresolved.** HyperFrames' repository describes an Apache-2.0 HTML composition foundation, while Remotion exposes React-based video composition under a custom license; the latter needs a license checkpoint before production use. [HyperFrames](https://github.com/heygen-com/hyperframes), [Remotion](https://github.com/remotion-dev/remotion), [Remotion license](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md).

| Technology | Frozen disposition | Boundary |
|---|---|---|
| HyperFrames | `primary_prototype` | Isolated worker and fixed CompositionGraph fixture; no arbitrary per-short HTML |
| Remotion | `secondary_prototype` | Mandatory matched benchmark and license review; no arbitrary per-short React |
| Mediabunny | `prototype` | Browser media I/O/WebCodecs candidate, not a renderer replacement. [Project](https://github.com/Vanilagy/mediabunny) |
| OpenTimelineIO | `prototype` | Professional interchange; no claim of full CompositionGraph fidelity. [Project](https://github.com/AcademySoftwareFoundation/OpenTimelineIO) |
| Canvas Timeline | `prototype` | Browser timeline candidate, not adopted. [Project](https://github.com/TechSquidTV/Canvas-Timeline) |
| LottieFiles motion-design-skill | `adopt_guidance` | Design guidance only; no runtime dependency. [Project](https://github.com/LottieFiles/motion-design-skill) |
| SupoClip | `study_low_priority` | Clipping/reframing/editor reference only; do not copy AGPL code. [Project](https://github.com/FujiwaraChoki/supoclip) |
| Agent Reach | `reject_dev_vm` | Security research flagged browser credentials and mutable remote instructions; do not run on a credential-bearing VM. [Project](https://github.com/Panniantong/Agent-Reach), [credential issue](https://github.com/Panniantong/Agent-Reach/issues/446) |
| brag | `study_container` | Reference workflow only in a constrained container. [Project](https://github.com/latent-spaces/brag) |
| Lottie/Rive execution, browser preview, AE/DaVinci | planned | Adapter contracts only; no implementation |

## 5. Product paths

**Dynamic clipping MVP:** MediaAsset/source → existing ASR, diarization, PANNs and source analysis → existing Clip Selection/ScoreStage → existing EditTimeline → existing FFmpeg renderer → human review → Dataset Factory. The number of stories, shorts and variants remains dynamic; no fixed portfolio target is encoded. The Retention Planner can stay an explicit sidecar until coverage and human-review evidence justify broader use.

**Advanced motion graphics:** EvidenceTimeline → structured EditPlan → CompositionGraph → approved MotionComponentRegistry and AssetRegistry references → isolated execution adapter → review → learning records. This path grows by one verified component and one fixed fixture at a time. It does not require rebuilding dynamic clipping first.

## 6. Adaptive analysis and learning

Future analysis profiles may include `talking_head`, `podcast`, `dynamic_clipping`, `educational_explainer`, `motion_graphics_explainer`, `gaming`, `streamer`, `product_demo`, `tutorial` and `documentary`. A profile chooses which evidence is worth computing from media type, intent, cost and already available artifacts. It must permit abstention; this freeze adds no detector dispatch rule.

Dataset Factory should link source/reference evidence, generated plan, rendered output, human corrections, A/B preferences, raw performance and final accepted edit by logical identity and hashes. Preserve the delta `AI decision → human operation → final decision`; do not collapse it into only a final render or one score. Existing [`HumanEditLog`](../pipeline/ideogen_pipeline/dataset_factory/contracts.py) is the storage contract to extend when an editor produces such operations.

## 7. Security boundary

Third-party rendering and agent-authored template experiments run in constrained workers with pinned dependencies, explicit asset allowlists and limited network access. HyperFrames or brag workers do not receive Azure Managed Identity, production secrets, browser cookies or dataset-wide filesystem access by default. Template Authoring needs code review, version pinning, validation and isolated execution before a component enters the reusable registry. Normal generation remains structured-data-only.

## 8. Unresolved decisions

1. HyperFrames versus Remotion on the same fixture: fidelity, determinism, performance, failure handling, sandbox cost and Remotion licensing.
2. CompositionGraph v1 validation and mapping fidelity to the current EditTimeline without changing its behavior.
3. Browser preview, Mediabunny I/O and Canvas Timeline adoption after narrow prototypes.
4. OTIO export fidelity for captions, layout and motion; sidecars may be necessary.
5. Analysis-profile selection policy and compute budgets.
6. Component/asset licensing, provenance, review, signing and version pinning.

## 9. Next five narrow experiments

1. Build one **read-only** MediaAsset/EvidenceTimeline fixture from an existing normal job; verify provenance and that evidence contains no edit decisions.
2. Define one tiny CompositionGraph fixture from an existing EditTimeline, with text, video, camera and one component reference; verify the EditTimeline stays byte-identical.
3. Render that fixed fixture with HyperFrames in a credential-free worker; record deterministic frame and resource checks.
4. Render the **same** fixture with Remotion under the same checks, after a license checkpoint; compare without selecting a winner prematurely.
5. Record one consented editor correction as AI plan, human operation delta and final plan in Dataset Factory; verify hash linkage and no change to original artifacts.

No normal pipeline, renderer, model, UI or dataset behavior changes in this freeze.
