# IDEOGEN Technology Registry v1

The canonical machine-readable registry is [`technology_registry_v1.json`](technology_registry_v1.json). It records research and architecture decisions; it is not a dependency manifest and does not authorize production integration. Every factual or decision-relevant entry carries primary-source links and a review date.

## Contract

The top-level `technology_registry_v1` document contains:

- `registry_id`, `title`, and `last_updated_at`
- `contract`: controlled categories and decision/risk/maturity scales
- `architecture_hypothesis`: the current canonical flow and generation rules
- `technologies`: versioned decision records

Every technology record has these required fields:

| Field | Shape | Meaning |
|---|---|---|
| `id`, `name` | string | Stable machine ID and human name |
| `repository_url`, `homepage` | HTTPS URL | Primary repository and optional product/documentation home |
| `category` | string[] | Controlled architecture categories |
| `purpose`, `architecture_summary` | string | Why it matters and how it works |
| `license` | string | Code and model/asset distinctions where applicable |
| `language` | string[] | Principal implementation/document languages |
| `browser_support`, `server_support` | `{level, notes}` | Explicit execution support rather than a single boolean |
| `gpu_requirements` | `{level, notes}` | `none`, `optional`, `recommended`, `required`, or `unknown` |
| `maturity` | enum | `research`, `experimental`, `emerging`, `established`, `mature`, `unknown` |
| `integration_complexity` | enum | `low`, `medium`, `high`, `unknown` |
| `security_risk`, `license_risk` | enum | `low`, `medium`, `high`, `unknown` |
| `status` | enum | Includes `primary_prototype`, `secondary_prototype`, `adopt_guidance`, `study_low_priority`, `study_container`, and `reject_dev_vm` alongside the original broad states |
| `ideogen_modules` | string[] | Potential consumers; not proof of integration |
| `reuse`, `do_not_reuse` | string[] | Concrete positive and negative boundaries |
| `known_limitations`, `decision_notes` | string[] | Caveats and current decision rationale |
| `evidence` | object[] | Primary URL, title, and the claim it supports |
| `last_reviewed_at` | ISO date | Staleness/audit marker |

The dependency-free loader at [`technology_registry/loader.py`](../pipeline/ideogen_pipeline/technology_registry/loader.py) validates the canonical flow, required categories, strict record fields, controlled values, dates, evidence, HTTPS URLs, and unique IDs. Consumers should call `load_registry()` rather than assuming loosely shaped JSON.

## Architecture hypothesis

```text
MediaAsset → EvidenceTimeline → Learned Editing Policy
           → EditPlan / EditTimeline → CompositionGraph → Execution Adapters
```

The full responsibilities and current module mapping are frozen in [`ideogen_architecture_freeze_v1.md`](ideogen_architecture_freeze_v1.md). The named new contracts are extension points, not claims that they are implemented.

Execution engines can include the current FFmpeg renderer, Remotion, HyperFrames, Lottie, and future professional-export adapters. An engine is replaceable; the structured edit and composition state is canonical.

Normal generation models output structured plans and reviewed template/component references. They do **not** generate arbitrary React, HTML, JavaScript, or renderer code for each video. Renderer-code generation belongs to a separate template-authoring workflow with sandboxing, validation, versioning, review, and reusable components.

## Initial decisions

| Technology | Status | Main decision |
|---|---|---|
| Remotion | `secondary_prototype` | Mandatory same-fixture benchmark; custom license requires a commercial-license checkpoint. |
| HyperFrames | `primary_prototype` | Preferred first motion-graphics adapter experiment; final engine choice remains open. |
| Motion Canvas | `study` | Useful Canvas/generator and authoring reference; compare later using the same fixed CompositionGraph fixture. |
| LottieFiles Motion Design Skill | `adopt_guidance` | Motion principles only; no runtime dependency. |
| latent-spaces/brag | `study_container` | Reference workflow only, in a constrained worker. |
| SupoClip | `study_low_priority` | AGPL product reference only; do not copy code. |
| OpenTimelineIO | `prototype` | Prototype a one-way professional-export adapter while keeping EditTimeline canonical. |
| Mediabunny | `prototype` | Browser media I/O candidate; no renderer replacement. |
| Canvas Timeline | `prototype` | Browser timeline interaction candidate; not adopted. |
| Agent Reach | `reject_dev_vm` | Do not install on a credential-bearing development VM. |
| OmniVoice | `study` | Code is Apache-2.0, but pretrained weights are CC-BY-NC; commercial use and voice-cloning safety remain blockers. |

SupoClip’s reference concepts are explicitly captured: AI clip selection, virality scoring, face-aware crop, caption templates, hook titles, B-roll, timeline editing, draft edit documents, and browser/server render separation. These are research inputs, not permission to reproduce its AGPL implementation or alter Best Clip behavior.

## Unresolved decisions

- Define the first versioned `CompositionGraph` contract and its relationship to `EditTimeline` tracks and items; the architecture freeze specifies the boundary but no runtime schema yet.
- Establish a sandbox and capability policy before any browser-code execution prototype.
- Run legal review for Remotion’s custom license and any future commercial use.
- Decide whether OTIO metadata/sidecars can preserve captions, camera/reframe, dynamic layout, and composition semantics with acceptable fidelity.
- Determine whether Lottie is an execution engine, an asset type inside CompositionGraph, or both.
- Define template provenance, review, signing, version pinning, asset licensing, and deterministic font/network policy.
- Keep OmniVoice blocked from commercial production unless compatible model weights and consent/provenance controls exist.

## Updating the registry

Use stable kebab-case IDs. Add primary repository, license, model-card, or official documentation links and state what each supports. Separate code, model, asset, and service licenses. Set `unknown` rather than guessing. A status change should add a decision note and update `last_reviewed_at`; old rationale should remain understandable in Git history.

Run only the focused validator tests:

```bash
cd /data/IDEOGEN
.venv/bin/python -m pytest -q pipeline/tests/test_technology_registry_v1.py
```

## Recommended next architecture task

Specify `CompositionGraph v1` without integrating a renderer. Use one tiny, renderer-neutral fixture containing text, media, a reusable motion component reference, normalized layout, and timing. Define deterministic mapping boundaries from `EditTimeline + CompositionGraph` to the current FFmpeg renderer, a future HyperFrames prototype, and a future OTIO export adapter. This makes later engine evaluations comparable while preserving the rule that normal models emit plans and references—not renderer code.

## Primary sources reviewed

- [Remotion repository](https://github.com/remotion-dev/remotion) and [license](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md)
- [HyperFrames repository](https://github.com/heygen-com/hyperframes), [core](https://github.com/heygen-com/hyperframes/blob/main/packages/core/README.md), and [engine](https://github.com/heygen-com/hyperframes/blob/main/packages/engine/README.md)
- [Motion Canvas](https://github.com/motion-canvas/motion-canvas) and [official exporters](https://github.com/motion-canvas/exporters)
- [LottieFiles Motion Design Skill](https://github.com/LottieFiles/motion-design-skill)
- [latent-spaces/brag](https://github.com/latent-spaces/brag)
- [SupoClip](https://github.com/FujiwaraChoki/supoclip) and its [App Guide](https://github.com/FujiwaraChoki/supoclip/blob/main/docs/app-guide.md)
- [OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO)
- [OmniVoice repository](https://github.com/k2-fsa/OmniVoice), [model card](https://huggingface.co/k2-fsa/OmniVoice), and [paper](https://arxiv.org/abs/2604.00688)
- [Mediabunny repository](https://github.com/Vanilagy/mediabunny), [Canvas Timeline repository](https://github.com/TechSquidTV/Canvas-Timeline), and [Agent Reach repository](https://github.com/Panniantong/Agent-Reach) with its [credential-overcollection issue](https://github.com/Panniantong/Agent-Reach/issues/446)
