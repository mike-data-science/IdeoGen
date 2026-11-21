<img src="https://r2cdn.perplexity.ai/pplx-full-logo-primary-dark%402x.png" style="height:64px;margin-right:32px"/>

# AI Video Clipping \& Editing Ecosystem: 2025–2026 Deep Research

The market has split into three layers: **clip-discovery engines** (OpusClip, Vizard, Klap, Munch), **short-form “finishing” editors** (Submagic, Captions, VEED, Wisecut), and **professional timeline/NLE AI** (Descript, Premiere, DaVinci, Riverside). The biggest technical gap is not finding a highlight—it is reconstructing a *professional, style-consistent, multi-track edit* from source footage.[^1_1][^1_2][^1_3]

**Evidence caveat:** vendor marketing often does not disclose model architecture, scoring formulas, candidate-generation counts, or whether clips may use non-contiguous source ranges. Below, I explicitly separate public facts from inference and unknowns.

______________________________________________________________________

## Competitor capability matrix

Legend: **P** = public fact; **I** = likely inference; **U** = unknown / not publicly documented.


| Product | Clip discovery | Signals used | Virality / highlight score | Multiple candidates | Non-contiguous ranges | Filler / dead air | Hook reconstruction | B-roll | Dynamic layout | Reframe | Captions | Motion graphics | Audio / SFX / music | Speed / clips | API | Pricing / constraints |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| **OpusClip** | P: uploads long video and generates platform-ready clips; ClipAnything analyzes dialogue, visuals, and sentiment. [^1_1] | P: transcript/audio/visual/sentiment claimed. [^1_1] | P: “virality score” is a documented feature; formula not disclosed. [^1_1][^1_4] | P: multiple clips per upload. [^1_1] | U | I: likely silence/filler trimming, but exact behavior undisclosed | U | P/I: B-roll is part of broader AI-editing positioning; details vary by plan | I: animated captions/templates | P: optimized framing / multi-format exports. [^1_1] | P: 97%+ claimed accuracy, 20+ languages, word-level timing. [^1_4] | P/I: caption animation and brand templates | P/I: music/SFX in broader editing stack | P: “multiple clips within five minutes” for a 60-minute video; clip count varies. [^1_1] | P: API on Business/Enterprise. [^1_1] | P: Free 60 min/mo; Starter about \$15/mo; Pro about \$29/mo; watermark/limits on free. [^1_4] |
| **Submagic** | I: primarily finishes/edits short videos rather than being the strongest long-to-short discovery engine | P/I: transcript-driven captions and editing | U: no credible public scoring formula | U | U | I: silence/filler cleanup likely | U | P/I: B-roll/stock insertion marketed in short-form workflows | P/I: animated captions, emojis, templates | P/I: vertical/social formats | P: core strength; 100+ translation and dubbing languages documented. [^1_2] | P: animated captions/effects are central. [^1_5] | P/I: music, sound effects, dubbing | P: third-party benchmark reported 8–12 min processing; 2/5/30-minute input caps by tier. [^1_2] | P: Business+API tier, metered about \$0.10–0.15/min beyond included minutes. [^1_5][^1_2] | P: Starter about \$19/mo for 15 videos; Business+API about \$69/mo with 100 included minutes. [^1_5][^1_2] |
| **Vizard** | P: “finds the best moments” and turns them into short-form content. [^1_6] | I: transcript plus likely visual scene signals; exact multimodal model undisclosed | U | P/I: produces multiple clips | U | I: likely | U | U | I: templates/layouts | P/I: social aspect ratios | P/I: captions core | I | I | U | P: API included on Creator tier per third-party comparison. [^1_5] | P: free 60 credits/mo; Creator about \$14.50/mo annual; watermarks on free. [^1_7][^1_5] |
| **Captions / Captions.ai** | I: more “AI finishing” than long-video clip discovery | P/I: speech, face, audio | U | U | U | P/I: filler-word and silence cleanup likely | U | P/I | P/I: AI-generated layouts/effects | P: eye-contact correction and avatar-oriented features documented. [^1_5] | P | P/I | P/I: voice, dubbing, audio cleanup | U | U: public API not clearly established in sources reviewed | P: from about \$24.99/mo. [^1_7][^1_5] |
| **Descript** | I: text-based editing drives selection; not primarily a virality-clip engine | P: transcript is the primary editing interface | U | I: user creates comps rather than system automatically generating many candidates | P/I: yes—text deletion naturally creates non-contiguous keeps | P: strong filler-word removal and transcript-based editing | I: possible via text editing, not automatic hook reconstruction | U | I | P/I | P | I | P/I: studio-sound and music tools | P: benchmark reported about 20 min processing; broad editor workflow. [^1_2] | U: “no public API observed” in one 2026 benchmark. [^1_2] | P: from about \$16/mo. [^1_2] |
| **Klap** | P: long-to-short clipping competitor | I: transcript + visual | U | P/I: multiple clips | U | I | U | U | I | P/I | P | I | I | P: benchmark reported about 15 min; input limits 45 min–3 hr by tier. [^1_2] | U: no API documented in reviewed benchmark. [^1_2] | P: about \$23/mo annual. [^1_2] |
| **Munch** | P/I: repurposing / clip selection positioning | I: transcript, engagement heuristics | I: marketing emphasizes “highlight” selection, but methodology undisclosed | P/I | U | I | U | U | I | P/I | P/I | I | I | U | U | U: current pricing/terms need direct verification |
| **Wisecut** | I: auto-editing of talking-head footage | P/I: speech/pause detection | U | U | P/I: silence removal implies non-contiguous timeline | P: silence/dead-air removal is a known core use case | U | U | I | P/I | P/I | I | P/I: background music ducking | P: free 60 minutes/mo; free plan cannot download. [^1_7] | U | P: paid export required. [^1_7] |
| **Riverside** | I: recording-first; Magic Clips for repurposing | P/I: transcript + speaker/audio | U | P/I | U | P/I | U | U | I | P/I | P | I | P/I | U | U | P: free plan; paid from about \$15/mo; free plan watermarked. [^1_7] |
| **VEED** | I: browser editor with AI clipping/repurposing | P/I: transcript, scenes | U | P/I | U | P/I | U | P/I | P/I | P/I | P: unlimited subtitles from Basic tier in one benchmark. [^1_2] | P/I | P/I | P: benchmark reported about 10–12 min; input caps 25 min/unlimited/2 hr by tier. [^1_2] | P: documented API on Pro+ in one benchmark. [^1_2] | P: from about \$12/mo annual; free exports watermarked. [^1_7][^1_2] |
| **Adobe Premiere Pro** | P: Media Intelligence / AI search finds footage using natural-language queries; Quick Cut reported as assembling a rough draft from footage to target duration. [^1_8][^1_9][^1_10] | P: transcript, visual/media search, audio | U: no public “virality score” | P/I: Quick Cut implies candidate assembly, but count/method undisclosed | P/I: NLE timeline naturally supports it | P/I: text-based editing and audio tools support removal | U | P: Firefly generative tools; Generative Extend can extend/fill shots. [^1_8][^1_11][^1_10] | P/I: templates, graphics, After Effects ecosystem | P: Auto Reframe. [^1_12] | P | P: deep After Effects / graphics ecosystem | P: Auto Ducking, Enhanced Speech, Firefly ambient-sound generation. [^1_12][^1_8][^1_9] | U | P: Adobe APIs/SDK ecosystem, though not a simple clipping API | P: about \$22.99/mo reported. [^1_13] |
| **DaVinci Resolve** | P: IntelliSearch / AI media search; AI transcription; multicam AI switching. [^1_14][^1_15][^1_16] | P: transcript/audio/visual metadata | U | I: editor-driven, not automatic multi-candidate clip factory | P/I: full NLE timeline | P/I: transcription/editing workflow | U | P/I: Fusion and editing tools; not turnkey B-roll automation | P: Fusion motion graphics | P: Smart Reframe. [^1_9] | P: AI Animated Subtitles; Studio-gated. [^1_14][^1_17] | P: Fusion | P: Voice Isolation, AI Audio Assistant. [^1_14][^1_9] | U | P: scripting/Python API exists; not a hosted clipping API | P: free version; Neural Engine features largely require Studio, \$295 one-time; monthly rental reported added in late 2025. [^1_9][^1_17] |

### What the matrix implies

- **Clip discovery is commoditizing.** OpusClip, Vizard, Klap, Munch, Riverside, and VEED all claim some form of “find best moments,” but almost none publish reproducible scoring methods.[^1_2][^1_6][^1_1]
- **Virality scores are mostly black-box UX devices.** Public sources confirm the feature exists for OpusClip, but not the formula, calibration, or platform-specific validation.[^1_4][^1_1]
- **The real moat is post-selection assembly:** hook construction, B-roll reasoning, motion graphics, brand style, and exportable editable timelines. Premiere/Resolve have the deepest professional toolchains; AI-native tools have the best automation UX.[^1_8][^1_9][^1_12]
- **APIs are uneven.** OpusClip, Submagic, Vizard, and VEED have documented or reported API paths; Descript and Klap appear weaker or unclear in the reviewed 2026 benchmark.[^1_5][^1_2]

______________________________________________________________________

## GitHub / open-source landscape

I found strong evidence for an emerging **agent + timeline + Remotion + OTIO** stack. The following are the most promising directions; star counts and activity should be re-verified at implementation time because GitHub metrics change daily.


| \# | Repo / project | Stars | Recent activity | License | Main technology | Reusable part | Commercial risk | Recommendation |
| :-- | :-- | --: | :-- | :-- | :-- | :-- | :-- | :-- |
| 1 | **AcademySoftwareFoundation/OpenTimelineIO** | ~2.0k | Active foundational project | Apache-2.0 | Timeline interchange format/API | Canonical edit-decision-list representation; DaVinci/Resolve interoperability | Low | **ADOPT** [^1_18] |
| 2 | **Remotion** | Large / active | Very active; official AI docs updated October 2026 | Source-available with commercial terms | React programmatic video/motion graphics | Deterministic motion-graphics rendering, templates, server-side rendering | **High for commercial SaaS**: paid license required for companies of 4+ people; field-of-use restrictions noted by third-party projects. [^1_19][^1_20][^1_21] | **PROTOTYPE / license carefully** [^1_22][^1_21][^1_23] |
| 3 | **Relo-video/SynthCut** | U | 2026 activity | GPL-3.0-or-later | AI-native editor; OTIO export; Remotion module | Architecture for AI-authored edits exported to OTIO/Resolve; metadata extension pattern | High if code is copied: GPL copyleft; Remotion module has separate commercial constraints. [^1_19][^1_20] | **STUDY** [^1_20] |
| 4 | **NSK-394/ai-video-agent** | U | 2026 activity | U | Reference-video reverse engineering; DaVinci scripting; beat sync; semantic clip ranking | Direct precedent for “reference video → edit style → timeline” | U; inspect license before use | **STUDY** [^1_24] |
| 5 | **getwinharris/AiDroidCut** | U | 2026 activity | GPL-3.0+ | AI editor; Remotion; OTIO | Similar OTIO-first architecture; useful reference implementation | High if derived code is used; GPL obligations | **STUDY** [^1_19] |
| 6 | **EverythingAI-Pro/ai-video-editor** | U | Active topic presence | U | Auto filler cut, B-roll placement, captions, Shorts generation | Pipeline blueprint: transcript → cuts → B-roll → captions → export | U | **PROTOTYPE / audit** [^1_25] |
| 7 | **andriidrok1/autobroll** | U | Active topic presence | U | Browser short-form editor; Remotion; auto B-roll; silence cutting; keyframes | B-roll planning and Remotion rendering pattern | U; Remotion dependency may carry license risk | **PROTOTYPE / audit** [^1_25] |
| 8 | **GitHub `broll` topic ecosystem** | Many repos | Active | Mixed | Whisper captions, AI zoom/B-roll planning, Remotion templates, social export | Search space for reusable caption/B-roll/render components | Mixed; audit each repo | **STUDY** [^1_26] |
| 9 | **GitHub `remotion` topic ecosystem** | Many repos | Very active | Mixed | React video, agent skills, MCP, local editors | Agent-driven rendering and template systems | Mixed; Remotion itself is source-available, not OSI open source. [^1_27][^1_21] | **STUDY** [^1_27] |
| 10 | **Timeline Studio / local-first conversational editors** | U | 2026 activity | U | Browser multi-track timeline, captions, voiceover, music, VFX, offline export | UI/UX and local-first editor architecture | U | **STUDY** [^1_28] |
| 11 | **Whisper / faster-whisper ecosystems** | Very large | Active | Mostly MIT/Apache per implementation | ASR | Word-level transcripts, filler detection, caption timing | Low, depending on model/license | **ADOPT** |
| 12 | **Pyannote / speaker-diarization ecosystems** | Large | Active | Mixed, often MIT with model terms | Diarization | Speaker-aware captions, multicam, interview editing | Medium: model licenses vary | **ADOPT with audit** |
| 13 | **FFmpeg** | Very large | Active | LGPL/GPL depending on build | Media processing | Cutting, loudness, scene extraction, proxy generation | Medium: GPL builds impose obligations | **ADOPT with build discipline** |
| 14 | **MoviePy** | Large | Active | MIT | Python video editing | Rapid prototyping of cut/overlay pipelines | Low | **PROTOTYPE** |
| 15 | **Vidgear** | Large | Active | Apache-2.0 | Python video I/O | Ingest, streaming, frame access | Low | **PROTOTYPE** |
| 16 | **OpenCV** | Very large | Active | Apache-2.0 | Computer vision | Scene detection, motion, face/track signals | Low | **ADOPT** |
| 17 | **CLIP / SigLIP ecosystems** | Large | Active | Mixed | Vision-language embeddings | Semantic B-roll matching, visual highlight retrieval | Low to medium depending on weights | **ADOPT** |
| 18 | **YOLO / detection ecosystems** | Very large | Active | AGPL/commonly commercial dual-license | Object detection | Face, product, screen, action detection for B-roll/layout | **High**: many YOLO variants are AGPL | **STUDY / choose permissive alternative** |
| 19 | **SAM / SAM 2 ecosystems** | Large | Active | Apache-2.0 for code; model terms vary | Segmentation | Subject masking, reframing, layout, rotoscoping | Medium | **PROTOTYPE** |
| 20 | **LaMa / inpainting ecosystems** | Large | Active | Apache-2.0 commonly | Inpainting | Reframe patching, object removal, safe-area fills | Low to medium | **PROTOTYPE** |
| 21 | **Demucs / audio separation ecosystems** | Large | Active | MIT commonly | Source separation | Voice/music separation for ducking and cleanup | Low | **ADOPT** |
| 22 | **Essentia** | Large | Active | AGPL-3.0 | Audio analysis | Beat, energy, mood, music-feature extraction | **High**: AGPL | **STUDY** |
| 23 | **librosa** | Large | Active | ISC | Audio analysis | Beat/onset/energy features for beat-synced edits | Low | **ADOPT** |
| 24 | **MovieCuts-related tooling** | U | Research-linked | Varies | Dataset / cut detection | Learning cut points and professional transitions | Dataset license must be checked | **STUDY** [^1_29] |
| 25 | **DramaAD-associated code/data** | U | 2025 research | Varies | Long-video-to-clip benchmark | Highlight detection, opening/ending selection, pruning | Check dataset/license terms | **STUDY** [^1_3][^1_30] |
| 26 | **InsViE / InsViE-1M** | U | 2025 research | Varies | Instruction-based video editing | Source/edit/instruction triplets; editing-model training ideas | Research/license audit required | **STUDY** [^1_31] |
| 27 | **Señorita-2M** | U | 2025 research | Varies | 2M editing pairs | Large-scale source→edited supervision | Research/license audit required | **STUDY** [^1_32] |
| 28 | **VEU-Bench** | U | CVPR 2025 | Varies | Video-editing understanding benchmark | Evaluation taxonomy for editing understanding | Research license audit | **STUDY** [^1_29] |
| 29 | **EditDuet** | U | 2025 research | Varies | Multi-agent nonlinear editing | Editor/Critic agents for B-roll-over-A-roll assembly | Research code/data license audit | **PROTOTYPE / STUDY** [^1_33] |
| 30 | **DaVinci Resolve scripting ecosystem** | Multiple repos | Active | Mixed | Python/Lua scripting | Render automation, timeline import/export, batch finishing | Low if using official API; scripts vary | **ADOPT** |

**Important qualification:** I could verify the identity, license, and technical role of the named projects above from search results, but I could not reliably verify current star counts, commit recency, and complete dependency licenses for all 30 within this research pass. Treat star/activity columns marked **U** as “verify before adoption,” not as absent facts.[^1_18][^1_19][^1_20][^1_24][^1_25][^1_26][^1_27]

______________________________________________________________________

## Research frontier: learning to edit like professionals

The most relevant recent work is no longer “generate video”; it is **learn editorial decisions from source-plus-final-edit pairs**.


| Area | Key finding / resource | Why it matters for IDEOGEN |
| :-- | :-- | :-- |
| **Long video → engaging clip** | *From Long Videos to Engaging Clips* decomposes editing into highlight detection, opening/ending selection, and pruning; introduces DramaAD with 800+ drama episodes and 500 professionally edited ads. [^1_3][^1_30] | Closest public blueprint for a structured clip pipeline: not just “score moments,” but choose hooks, endings, and remove redundancy. |
| **Multi-agent nonlinear editing** | EditDuet uses Editor and Critic agents for B-roll placed over A-roll, using in-context learning rather than fine-tuning. [^1_33] | Directly relevant to automatic B-roll selection, critique loops, and timeline revision. |
| **Professional cut understanding** | VEU-Bench builds on AVE, MovieCuts, and AutoTransi to evaluate video-editing understanding. [^1_29] | Useful evaluation taxonomy and possible training/eval data for cut detection and transitions. |
| **Instruction-based editing datasets** | InsViE-1M provides 1M source/edit/instruction triplets. [^1_31] | Could support learning “make this punchier,” “add emphasis,” or style-conditioned editing—if license permits. |
| **Large editing-pair dataset** | Señorita-2M contains about 2M video-editing pairs with filtering. [^1_32] | Potential supervision for edit transformation, though it is generative-editing-oriented rather than social-clip oriented. |
| **Video imitation** | ICLR 2025 includes work on video in-context learning and autoregressive transformers as zero-shot video imitators. [^1_34] | Supports the thesis that a model can condition on demonstration videos to imitate structure/style. |
| **Motion-graphics automation** | Remotion officially supports AI/agent workflows and programmatic rendering. [^1_22][^1_21][^1_35] | Best practical route for reproducible branded motion graphics, though commercial licensing needs care. |


______________________________________________________________________

## TOP 10 technologies/repos to investigate now

1. **OpenTimelineIO** — adopt as IDEOGEN’s canonical editable timeline format; Apache-2.0 and broadly interoperable.[^1_18]
2. **Remotion** — strongest programmable motion-graphics/render engine, but perform a commercial-license review before embedding in SaaS.[^1_21][^1_23]
3. **EditDuet** — study its Editor/Critic agent loop for B-roll and timeline revision.[^1_33]
4. **DramaAD / long-video-to-clip framework** — study its decomposition into highlights, hooks/endings, and pruning.[^1_3][^1_30]
5. **NSK-394/ai-video-agent** — study reference-video reverse engineering, beat sync, semantic ranking, and DaVinci automation.[^1_24]
6. **SynthCut** — study OTIO-first AI editing and metadata extension patterns; do not copy GPL code into proprietary product without legal review.[^1_20]
7. **Whisper-family ASR** — adopt for word-level transcripts, filler detection, caption timing, and search.
8. **SAM 2 / segmentation ecosystems** — prototype subject-aware reframing, masking, and layout automation.
9. **Demucs / audio separation** — adopt for voice/music separation, ducking, and clean social exports.
10. **VEU-Bench + MovieCuts lineage** — use for evaluation and cut/transition understanding rather than blindly training on unclear data.[^1_29]

______________________________________________________________________

## TOP 10 ideas that could radically improve IDEOGEN

1. **Edit DNA, not virality score.** Represent each reference video as a structured vector: cut cadence, hook length, caption density, zoom frequency, B-roll ratio, music-beat alignment, text persistence, pacing curve, and CTA placement.
2. **Source-to-final-edit learning.** Train or retrieve from pairs of raw creator footage and published final edit, rather than relying only on heuristic “engagement” scores.
3. **Candidate edit trees.** Generate 10–30 structurally different edits per source: different hooks, orders, pacing, caption styles, and B-roll densities—then rank and A/B test.
4. **Hook reconstruction as a first-class task.** Select a hook from anywhere in the video, optionally reorder a question/answer or claim/proof, and generate a bridging title/caption—while preserving factual continuity.
5. **Non-contiguous “story assembly.”** Let the system combine a claim from minute 4, proof from minute 17, and CTA from minute 31, with automatic continuity checks.
6. **Editor/Critic loop.** Use an agent that proposes a timeline, critiques pacing/redundancy/continuity/brand compliance, then revises—similar in spirit to EditDuet.[^1_33]
7. **Style-conditioned templates.** Learn a creator’s or brand’s editing grammar: caption position, font rhythm, zoom style, transition vocabulary, color, SFX density, and B-roll cadence.
8. **Semantic B-roll retrieval with provenance.** Match B-roll to semantic entities and claims, with licensing, source, relevance, and visual-consistency metadata.
9. **Editable OTIO handoff.** Never treat AI output as a black-box MP4; export an OTIO timeline that opens in Resolve/Premiere-compatible workflows.[^1_18]
10. **Platform-specific objective functions.** Optimize separately for TikTok retention, Reels shares, YouTube Shorts click-through, and LinkedIn watch time—not one opaque “virality” number.

______________________________________________________________________

## TOP 5 things competitors appear to do better

1. **OpusClip: end-to-end long-to-short automation.** It publicly claims multimodal ClipAnything analysis, multiple clips, captions, reframing, virality scoring, and fast processing.[^1_1][^1_4]
2. **Submagic: short-form finishing and caption motion.** It is strongly positioned around animated captions, translation, dubbing, and an API-backed business tier.[^1_2][^1_5]
3. **Descript: transcript-native professional editing.** Text-based editing makes removal, restructuring, and dialogue cleanup intuitive; this remains a major UX advantage.[^1_9][^1_2]
4. **Adobe: professional generative and NLE depth.** Premiere offers Auto Reframe, media search, Generative Extend, object masking, Enhanced Speech, and Firefly integration.[^1_10][^1_12][^1_8][^1_9]
5. **DaVinci Resolve: integrated high-end finishing.** Resolve combines Neural Engine transcription, subtitles, masking, voice isolation, audio assistance, Fusion graphics, and color in one professional environment.[^1_14][^1_15][^1_9]

______________________________________________________________________

## TOP 5 opportunities competitors do not appear to solve well

1. **Transparent, reproducible highlight scoring.** Public sources confirm scores exist but do not expose formulas, calibration, or platform-level validation.[^1_4][^1_1]
2. **True professional-edit imitation.** Most tools select moments; few learn a creator’s full editorial grammar from reference videos or source/final-edit pairs. Emerging research such as EditDuet and DramaAD points here.[^1_3][^1_33]
3. **Reliable non-contiguous narrative assembly.** Public competitor documentation rarely states whether clips can combine distant source ranges while maintaining coherence.
4. **Brand-consistent motion graphics at scale.** Remotion makes this technically feasible, but competitor products largely treat graphics as preset caption animations rather than learned brand systems.[^1_23][^1_21]
5. **Editable AI output.** Many AI clippers deliver finished MP4s; a first-class OTIO/timeline handoff into Resolve or Premiere remains a differentiated workflow opportunity.[^1_20][^1_18]

<span style="display:none">[^1_36][^1_37][^1_38][^1_39][^1_40][^1_41][^1_42][^1_43][^1_44]</span>

<div align="center">⁂</div>

[^1_1]: https://www.opus.pro/blog/best-video-clipping-tools

[^1_2]: https://reap.video/reports/state-of-top-ai-video-clipping-tools-2026

[^1_3]: https://arxiv.org/html/2507.02790v1

[^1_4]: https://artificial-intelligence-wiki.com/best-ai-tools/ai-image-and-video-generators/opusclip-complete-guide/

[^1_5]: https://www.blotato.com/blog/submagic-alternatives

[^1_6]: https://www.submagic.co/apps/vizard

[^1_7]: https://zoneclip.ai/blog/ai-video-editing-tools-pricing

[^1_8]: https://www.adobe.com/products/premiere.html

[^1_9]: https://www.joinleland.com/library/a/ai-video-editing-software

[^1_10]: https://weandthecolor.com/adobe-premiere-pro-vs-davinci-resolve-differences-similarities-pros-cons/204302

[^1_11]: https://pixflow.net/blog/davinci-resolve-vs-premiere-pro/

[^1_12]: https://www.adobe.com/products/premiere/premiere-vs-blackmagic-design.html

[^1_13]: https://mstudio.ai/blog/video-production/best-video-editing-software-2026-the-complete-guide-for-filmmakers

[^1_14]: https://filmora.wondershare.com/video-editor-review/davinci-resolve-vs-premiere-pro.html

[^1_15]: https://davinciresolve21.com/blog/davinci-resolve-vs-premiere-pro-2026

[^1_16]: https://spotlightfx.com/blog/davinci-resolve-vs-premiere-pro

[^1_17]: https://www.creativebloq.com/design/wallpaper/adobe-premiere-pro-vs-davinci-resolve-the-800-pound-gorilla-vs-the-underdog

[^1_18]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^1_19]: https://github.com/getwinharris/AiDroidCut

[^1_20]: https://github.com/Relo-video/SynthCut

[^1_21]: https://www.remotion.dev/

[^1_22]: https://www.remotion.dev/docs/ai/skills

[^1_23]: https://github.com/remotion-dev

[^1_24]: https://github.com/NSK-394/ai-video-agent

[^1_25]: https://github.com/topics/b-roll

[^1_26]: https://github.com/topics/broll

[^1_27]: https://github.com/topics/remotion

[^1_28]: https://dev.to/martindelophy/i-connected-codex-for-chrome-to-an-open-source-video-editing-skill-heres-what-changed-38ac

[^1_29]: https://openaccess.thecvf.com/content/CVPR2025/papers/Li_VEU-Bench_Towards_Comprehensive_Understanding_of_Video_Editing_CVPR_2025_paper.pdf

[^1_30]: https://aclanthology.org/2025.emnlp-industry.185.pdf

[^1_31]: https://www.arxiv.org/abs/2503.20287

[^1_32]: https://www.arxiv.org/abs/2502.06734

[^1_33]: https://ar5iv.labs.arxiv.org/html/2509.10761

[^1_34]: https://proceedings.iclr.cc/paper_files/paper/2025

[^1_35]: https://www.remotion.dev/docs/ai

[^1_36]: https://note.com/gentle_mole5600/n/n09c7bd1e515e?hl=en

[^1_37]: https://davinciresolveclub.com/davinci-resolve-vs-premiere-pro/

[^1_38]: https://reap.video/blog/top-ai-clipping-tools-in-2026

[^1_39]: https://github.com/zhihengli-casia/AI-Paper-Trends/blob/main/docs/topic-atlas/2025/ICRA/topic-013.md

[^1_40]: https://skillsllm.com/skill/ai-video-editor

[^1_41]: https://github.com/vfxegteam/OpenTimelineIO

[^1_42]: https://github.com/topics/ai-video

[^1_43]: https://github.com/topics/video-generation

[^1_44]: https://github.com/topics/remotion?o=asc\&s=stars


---

# Deeper 2025–2026 Ecosystem Findings

The deeper pass materially changes three conclusions: **Vizard, Klap, Submagic, Descript, VEED, and Riverside all now have real developer APIs**; **Klap has unusually explicit usage-based API pricing**; and **Riverside exposes more clip-selection controls than most competitors**. The remaining black box is still the actual highlight/virality model.[^2_1][^2_2][^2_3][^2_4][^2_5][^2_6]

## Verified competitor facts

### OpusClip

**PUBLIC FACT**

- Ingests long-form video/audio from local files, YouTube, Drive, Vimeo, and Zoom; ClipAnything combines transcript, computer vision, and sentiment signals.[^2_7]
- Produces a 0–100 Virality Score, auto-reframing, animated captions, filler removal, B-roll on higher tiers, scheduling, and Premiere/DaVinci XML export.[^2_8][^2_7]
- Credit model: 1 credit = 1 minute of source video, rounded down, with a 1-minute minimum; output clip count does not change credit consumption.[^2_7]
- Pricing: Free 60 credits/month with watermark; Starter \$15/month for 150 credits; Pro \$29/month for 300 credits; Business is custom and includes full API/SSO/CMS access.[^2_8][^2_7]

**LIKELY INFERENCE**

- The Virality Score likely combines hook strength, narrative structure, speech density, visual change, sentiment, and patterns learned from high-performing short-form content—but OpusClip does not publish the formula or validation methodology.[^2_8]
- Premiere/DaVinci XML export implies an internal editable timeline representation, making non-contiguous assembly technically plausible.

**UNKNOWN**

- Exact number of candidate edits generated before ranking.
- Whether the system can deliberately combine distant, non-contiguous source ranges into one narrative.
- Whether “virality” is calibrated against real platform retention/share outcomes or is a heuristic ranking score.


### Submagic

**PUBLIC FACT**

- Its API explicitly supports captions in 100+ languages, contextual automatic B-roll, scene splitting, music, styling, zoom effects, transitions, hook clips, and silence removal.[^2_3][^2_9][^2_10][^2_11]
- API rate limits: 1,000 requests/hour for lightweight operations, 500/hour for uploads/project retrieval, and 50/hour for exports.[^2_3]
- Pricing: Starter \$19/month annual for 15 videos with a 2-minute cap; Pro \$39/month annual for 40 videos with a 5-minute cap; Business+API \$69/month annual for 100 videos with a 30-minute cap, 4K/60fps, custom templates, and 100 API minutes/month.[^2_12]
- API is a pay-as-you-go credit add-on to Business+ plans, reported at roughly \$0.10–\$0.15 per minute beyond included usage.[^2_13]

**LIKELY INFERENCE**

- Submagic is strongest as a **short-form finishing engine**: it takes an existing clip or modest-length source and adds captions, B-roll, zooms, SFX, music, and cleanup.
- Its “Magic Clips” add-on performs long-to-short repurposing, but it is not positioned as the deepest long-form narrative-editing engine.[^2_14][^2_12]

**UNKNOWN**

- Whether B-roll selection uses licensed stock search, generated media, or both.
- Whether hook titles are generated from transcript semantics, visual context, or template rules.
- Whether multiple alternative edits are generated internally.


### Vizard

**PUBLIC FACT**

- Vizard has a public REST API included with all paid plans; API submissions consume the same video-upload-minute quota as the web app.[^2_15][^2_1]
- It launched `clip_v2`, a second-generation clipping model, in July 2026; users can select the clipping model through the API `clipModel` parameter. `clip_v2` is billed at 1.25× the `clip_v1` rate.[^2_2]
- API rate limits reported: 1 request/minute on Free, 3/minute on Creator, and 10/minute on Business.[^2_16]
- Pricing: free 60 credits/month; Creator about \$14.50/month; Business about \$19.50/month in one comparison; other sources report Pro \$20/month and Team \$50/month with API access.[^2_17][^2_18][^2_19]

**LIKELY INFERENCE**

- The existence of a versioned `clipModel` parameter indicates that Vizard treats clip discovery as a replaceable model endpoint—not merely a fixed rule engine.
- “Fewer, more complete highlights” in the v2 announcement suggests the company optimized for coherence and completeness, not merely maximum clip count.[^2_2]

**UNKNOWN**

- Whether v2 uses visual scene understanding, speaker energy, or platform-performance training data.
- Whether clips can be assembled from non-contiguous ranges.


### Klap

**PUBLIC FACT**

- Klap has a public REST API open to every plan, with no application or approval queue.[^2_20]
- API pricing is explicitly metered: \$0.44 per video-input operation, \$0.32 per generated short, and \$0.48 per export.[^2_4][^2_21][^2_22]
- Product pricing: Basic \$14/month annual for 100 clips/month; Pro \$39/month annual for 300 clips/month; Pro+ \$94/month annual for 1,000 clips/month. Monthly billing is roughly double: \$29, \$79, and \$189 respectively.[^2_23][^2_24][^2_25]
- Features include AI topic detection, captions, reframing, multiple aspect ratios, 4K on higher tiers, dubbing in 29 languages, AI Reframe 2 layouts including split-screen/screencast/gaming, virality scoring, and social publishing.[^2_25][^2_26][^2_27]

**LIKELY INFERENCE**

- Klap’s separate “generate short” and “export” meters imply an internal pipeline of: source analysis → candidate short generation → rendering/export.
- AI Reframe 2’s named layout modes suggest a rule-plus-vision layout classifier rather than fully free-form dynamic layout generation.[^2_27]

**UNKNOWN**

- How many candidate shorts are generated before the user sees the final set.
- Whether the virality score is trained on actual engagement data.
- Whether the API exposes intermediate transcript, scene, or timeline data.


### Munch

**PUBLIC FACT**

- Munch identifies key moments in long-form videos and generates clips with captions and descriptions.[^2_28]
- Pricing is annual and usage-banded: \$99/year for 25 “Munches”/month; \$209/year for 55; \$539/year for 130; \$1,089/year for 330; Enterprise/Agency \$3,289/year for unlimited.[^2_28]

**LIKELY INFERENCE**

- “Munches” appear to be source-processing units rather than output clips, but the exact definition is not fully exposed in the sources reviewed.
- Munch is likely more of a repurposing/discovery product than a deep timeline editor.

**UNKNOWN**

- Public API availability.
- Exact signals behind moment selection.
- Whether it supports B-roll, motion graphics, or non-contiguous editing.


### Wisecut

**PUBLIC FACT**

- Wisecut performs automatic silence removal, captions, reframing, highlights, punch-in/out, and music ducking when speech is detected.[^2_29]
- API access is tied to an Enterprise plan with custom processing hours and dedicated support.[^2_30]
- Free plan provides 60 minutes/month but does not allow downloads.[^2_17]

**LIKELY INFERENCE**

- Wisecut’s core competence is **automatic cleanup of talking-head footage**, especially silence removal and pacing—not viral narrative reconstruction.
- Punch-in/out plus music ducking implies audio-energy and speech-boundary detection.

**UNKNOWN**

- API endpoint documentation and pricing.
- Whether silence removal preserves intentional pauses for comedic or rhetorical timing.


### Riverside

**PUBLIC FACT**

- Magic Clips scans a finished recording’s transcript and identifies highlights using keywords, sentiment analysis, and speaker energy; users can adjust start/end points and select clips.[^2_31][^2_32]
- Magic Clips assigns a virality score to each generated clip.[^2_32]
- Pro/Business controls include custom duration, speaker focus, and keyword guidance.[^2_31][^2_32]
- Core AI features—Magic Clips, Magic Audio, and AI Co-Creator—do not require credits.[^2_33]
- Pricing: Free plan with watermark and 2 one-off recording hours; Pro \$24/month annual; Grow \$34/month annual; Webinar \$79/month annual; Business custom with API, SSO, and compliance.[^2_31]

**LIKELY INFERENCE**

- Riverside has one of the more transparent clip-selection interfaces: transcript scan, user-adjustable boundaries, speaker focus, and keyword controls.
- Its advantage is source capture: multitrack recording, speaker separation, and high-quality local recording give it better raw material than upload-only clippers.[^2_31]

**UNKNOWN**

- Whether Magic Clips can merge separate highlights into one narrative.
- Exact model architecture behind sentiment/energy scoring.


### VEED

**PUBLIC FACT**

- VEED AI Clips accepts 1 minute to 3 hours of spoken audio, identifies highlights, adds subtitles, recenters the speaker, removes filler words, and formats candidates for portrait or landscape social output.[^2_34]
- VEED’s API is usage-based with no subscription or minimum commitment; billing varies by model and can be per second, minute, or frame.[^2_5][^2_35][^2_36][^2_37]
- VEED also exposes Fabric 1.0 and Lip Sync 2.0 APIs; Fabric pricing starts at \$0.08/second for 480p output.[^2_37][^2_38]
- VEED has OpenEdit and MCP support according to an independent 2026 review.[^2_34]

**LIKELY INFERENCE**

- VEED’s differentiator is breadth: clipping, captions, speaker centering, cleanup, social formatting, generative video APIs, and developer automation in one platform.
- MCP support suggests VEED is explicitly building for agentic workflows rather than only human browser users.[^2_34]

**UNKNOWN**

- Whether AI Clips exposes editable timelines via API.
- Whether highlight selection uses visual signals beyond speaker recentering.


### Descript

**PUBLIC FACT**

- Descript launched a public API in open beta in 2026, providing access to projects, Underlord AI actions, media imports, publishing, and transcript export.[^2_6][^2_39][^2_40][^2_41]
- API access is available to all paying users at no additional cost; usage draws from plan media minutes and AI credits.[^2_6]
- Pricing: Hobbyist \$16/month annual with 10 media hours and 400 AI credits; Creator \$24/month annual with 30 media hours and 800 AI credits; Business \$50/month annual with 40 media hours plus 10 bonus hours and 1,500 AI credits plus 1,000 bonus credits.[^2_39]
- The API supports HTTP, CLI, MCP, and Zapier workflows.[^2_40]

**LIKELY INFERENCE**

- Descript’s advantage is **controllable, transcript-native editing**: users can delete words, reorder content, and create non-contiguous edits naturally.
- Underlord actions plus API access make Descript one of the strongest bases for semi-automated professional editing workflows.

**UNKNOWN**

- Whether API-exposed “create clips” can automatically generate many competing narrative edits.
- Whether Underlord can learn a specific creator’s editing style.


### Adobe Premiere Pro

**PUBLIC FACT**

- Premiere includes text-based editing, Generative Extend, media search, Auto Reframe, Enhanced Speech, and Firefly integrations.[^2_42][^2_43][^2_44][^2_45]
- Adobe’s positioning emphasizes AI search across footage and rough-cut assembly via Quick Cut.[^2_43][^2_44][^2_45]

**LIKELY INFERENCE**

- Adobe is strongest where a human editor remains in the loop: it automates search, cleanup, reframing, and asset generation but does not appear to sell an autonomous “viral clip factory.”
- Its Firefly ecosystem gives it an advantage in licensed/generative asset workflows.

**UNKNOWN**

- Exact Quick Cut candidate count and ranking logic.
- Whether Adobe exposes a simple public API for automated social clipping.


### DaVinci Resolve

**PUBLIC FACT**

- Resolve includes Neural Engine transcription, AI Animated Subtitles, IntelliSearch/media search, Smart Reframe, voice isolation, AI audio assistance, multicam AI switching, and Fusion motion graphics.[^2_44][^2_46][^2_47][^2_48]
- Many Neural Engine features require Studio; Studio is \$295 one-time, while a monthly rental option was reported as added in late 2025.[^2_49][^2_44]
- Resolve supports scripting/Python automation and imports/exports editorial timelines.

**LIKELY INFERENCE**

- Resolve is the best **execution and finishing environment**, but not the best autonomous discovery product.
- Its scripting API makes it a strong backend for an AI system that generates an OTIO/EDL and then renders or refines in Resolve.

**UNKNOWN**

- Public cloud API availability for automated clipping.
- Whether Resolve’s AI tools can be orchestrated into a fully headless clip factory.

______________________________________________________________________

## Updated API and business-model comparison

| Product | API status | Pricing model | Key commercial constraint |
| :-- | :-- | :-- | :-- |
| **OpusClip** | Business/Enterprise API | Source-minute credits; 1 credit = 1 source minute | API gated to higher tiers; clip count does not affect credits. [^2_7][^2_8] |
| **Submagic** | Public API; Business+ required | Subscription + metered API credits | 50 export requests/hour; Business+ required. [^2_12][^2_3][^2_13] |
| **Vizard** | Public REST API on paid plans | Video-upload minutes; `clip_v2` costs 1.25× v1 | API consumes the same upload-minute quota as web use. [^2_1][^2_2] |
| **Klap** | Public REST API on all plans | Per-operation: \$0.44 input, \$0.32 short, \$0.48 export | Three separate meters can make high-volume rendering expensive. [^2_4][^2_20] |
| **Munch** | Unknown | Annual source-processing bands | API not confirmed in reviewed sources. [^2_28] |
| **Wisecut** | Enterprise API | Custom enterprise terms | Not self-serve for developers. [^2_30] |
| **Riverside** | Business API | Subscription; core AI features do not use credits | API appears gated to Business. [^2_33][^2_31] |
| **VEED** | Public usage-based API | Per second / minute / frame depending on endpoint | No subscription, but costs scale directly with processing. [^2_5][^2_35][^2_37] |
| **Descript** | Public API in open beta | Subscription media minutes + AI credits | API usage consumes the same plan allowances. [^2_39][^2_6] |
| **Adobe** | Developer ecosystem, not a simple clipping API | Creative Cloud subscription | More professional workflow than turnkey clipping API. [^2_42][^2_43] |
| **DaVinci Resolve** | Local scripting/API | Free / Studio perpetual or rental | Cloud/headless clipping API not clearly offered. [^2_44][^2_49] |


______________________________________________________________________

## Refined GitHub shortlist

### ADOPT

| Project / technology | Why | License / risk |
| :-- | :-- | :-- |
| **OpenTimelineIO** | Best neutral representation for clips, tracks, transitions, markers, and metadata; essential for an editable AI-output contract. [^2_50] | Apache-2.0; low risk. |
| **Whisper-family ASR** | Word-level timing, filler detection, captions, semantic retrieval. | Usually permissive; verify chosen implementation/model. |
| **FFmpeg** | Deterministic cutting, loudness normalization, proxying, scene extraction. | LGPL/GPL build-dependent; control the build. |
| **OpenCV** | Scene boundaries, motion, face/subject signals, visual change detection. | Apache-2.0; low risk. |
| **Demucs / audio separation** | Separate voice, music, and effects for cleanup, ducking, and remixing. | Usually permissive; verify model weights. |
| **DaVinci Resolve scripting** | Render, import timelines, automate finishing, batch delivery. | Official API; low risk if using supported interfaces. |

### PROTOTYPE

| Project / technology | Why | Risk |
| :-- | :-- | :-- |
| **Remotion** | Best practical system for deterministic, branded motion graphics and server-side rendering. [^2_51][^2_52][^2_53] | **High commercial-license risk** for SaaS; review company size, field-of-use, and rendering terms. |
| **SAM 2 / segmentation** | Subject-aware reframing, masking, layout, and object-aware B-roll placement. | Code often permissive; model terms vary. |
| **EditDuet-style agent architecture** | Editor proposes; critic evaluates pacing, continuity, redundancy, and B-roll fit. [^2_54] | Research code/data license audit needed. |
| **DramaAD-style pipeline** | Explicit decomposition: highlights, opening/hook, ending, pruning. [^2_55][^2_56] | Dataset and code licensing must be checked. |
| **VEED-style MCP integration** | Expose IDEOGEN editing operations to coding agents and workflow tools. [^2_34] | Low technical risk; design API scopes carefully. |
| **Descript-style transcript timeline** | Let users edit the story by editing text, while preserving mapped video/audio ranges. [^2_6][^2_40] | Do not copy UI/UX wholesale; build original implementation. |

### STUDY

| Project / technology | Why | Risk |
| :-- | :-- | :-- |
| **SynthCut** | Demonstrates AI-authored edits exported through OTIO to external editors. [^2_57] | GPL-3.0+; do not incorporate code into proprietary product without legal review. |
| **AiDroidCut** | Similar AI-editor/Remotion/OTIO architecture. [^2_58] | GPL-3.0+; high copyleft risk. |
| **NSK-394/ai-video-agent** | Reference-video style reconstruction, beat sync, semantic ranking, DaVinci automation. [^2_59] | License unknown; audit before use. |
| **InsViE-1M** | 1M source/edit/instruction triplets for instruction-based editing research. [^2_60] | Research dataset license audit. |
| **Señorita-2M** | About 2M video-editing pairs for training/edit transformation research. [^2_61] | Research dataset license audit. |
| **VEU-Bench** | Evaluation benchmark built from AVE, MovieCuts, and AutoTransi. [^2_62] | Research license audit. |
| **Essentia** | Strong audio/music feature extraction for beat, energy, mood, and pacing. | AGPL-3.0; avoid embedding in proprietary SaaS without compliance strategy. |
| **YOLO variants** | Useful detection capability. | Many are AGPL or dual-licensed; prefer permissive alternatives where possible. |

### IGNORE for core product

- Generic “AI video generator” repos that produce text-to-video rather than edit source footage.
- Repos that only wrap a single proprietary API without adding scheduling, review, brand control, or timeline export.
- GPL-licensed editor forks if IDEOGEN intends to build a closed-source SaaS.
- Scraping-based “viral trend” tools with unclear terms of service.

______________________________________________________________________

## More precise technical gaps

### 1. Clip discovery is becoming versioned infrastructure

Vizard’s `clip_v1` versus `clip_v2` API parameter is important: it shows that clipping is becoming a **model-selected service**, not a static feature. A competitor can now ship a better discovery model without changing the customer-facing product.[^2_2]

**IDEOGEN implication:** expose an internal `edit_model` version, evaluation set, and rollback path from day one.

### 2. Virality scores remain unvalidated publicly

OpusClip, Klap, and Riverside all expose a virality or reach-potential score, but none of the reviewed public documentation publishes the formula, training labels, confidence intervals, or platform-specific backtests.[^2_27][^2_32][^2_8]

**IDEOGEN implication:** a transparent score—“predicted 3-second retention, watch-through, share propensity, with confidence”—could be more trustworthy than a single 0–100 number.

### 3. B-roll is now API-level, but not yet editorially intelligent

Submagic explicitly offers contextual B-roll through its API, and Submagic/VEED-style products bundle it with captions, music, transitions, and zooms. However, public documentation does not show evidence of claim-level reasoning: “this B-roll supports this specific sentence, matches the speaker’s visual world, and does not contradict the claim.”[^2_9][^2_10][^2_11]

**IDEOGEN implication:** build **claim-aware B-roll selection**, with relevance, factual consistency, visual continuity, license, and brand-safety metadata.

### 4. Dynamic layout is emerging but still template-led

Klap’s AI Reframe 2 explicitly names split-screen, screencast, and gaming layouts. That suggests layout selection is still closer to classified templates than generative, content-aware composition.[^2_27]

**IDEOGEN implication:** create a layout planner that chooses among composable primitives—speaker crop, screen crop, split screen, lower-third, caption zone, reaction box—based on scene semantics.

### 5. Editable handoff is still underexploited

OpusClip offers Premiere/DaVinci XML export on higher tiers, while SynthCut demonstrates OTIO export as an architectural pattern. But most AI clipping products still optimize for “finished MP4,” not “reviewable, correctable editorial timeline.”[^2_57][^2_7]

**IDEOGEN implication:** make OTIO the product’s source of truth, with MP4 as merely one render target.

______________________________________________________________________

## Updated TOP 10 technologies to investigate now

1. **OpenTimelineIO** — canonical timeline and interchange layer.[^2_50]
2. **Vizard `clip_v2` API pattern** — study how a vendor versions and bills clipping models.[^2_2]
3. **Klap metered API design** — study explicit input/generate/export pricing and developer ergonomics.[^2_4]
4. **Submagic B-roll/caption API** — benchmark its contextual B-roll, hook titles, captions, and cleanup quality.[^2_10][^2_9]
5. **Riverside Magic Clips controls** — study transcript scan, speaker focus, keyword guidance, and user-adjustable boundaries.[^2_32][^2_31]
6. **Descript Underlord API** — study agent-style editing actions exposed through HTTP/CLI/MCP.[^2_40][^2_6]
7. **VEED MCP + usage-based API** — study agentic integration and per-unit pricing.[^2_5][^2_37][^2_34]
8. **Remotion** — prototype branded motion graphics, but resolve commercial licensing first.[^2_51][^2_52]
9. **EditDuet** — study Editor/Critic loops for B-roll and nonlinear assembly.[^2_54]
10. **DramaAD / long-video-to-clip framework** — study structured highlight, hook, ending, and pruning decisions.[^2_55][^2_56]

______________________________________________________________________

## Updated TOP 10 IDEOGEN product ideas

1. **Publish an “Edit Model v1” with explicit inputs/outputs:** transcript, scenes, speakers, shots, claims, hooks, pacing, B-roll candidates, and final OTIO.
2. **Replace one virality score with a multi-objective forecast:** hook strength, retention curve, shareability, clarity, brand safety, and platform fit.
3. **Generate an edit tree, not a clip list:** multiple hooks, orders, lengths, caption densities, and B-roll strategies per source.
4. **Make non-contiguous assembly explicit:** allow claim → evidence → objection → resolution → CTA constructions from distant source ranges.
5. **Build claim-aware B-roll:** retrieve or generate B-roll tied to a specific sentence, entity, and visual context, with license/provenance attached.
6. **Use an Editor–Critic loop:** first pass creates the timeline; second pass critiques redundancy, pacing, continuity, caption overload, and audio balance.
7. **Learn creator Edit DNA:** infer cut cadence, caption rhythm, zoom frequency, music behavior, transition vocabulary, and layout preferences from approved edits.
8. **Offer transcript-first revision:** users edit the story as text; IDEOGEN maintains the mapped, non-contiguous video timeline underneath.
9. **Ship OTIO + XML + MP4 outputs:** make professional handoff a first-class feature rather than an enterprise afterthought.[^2_50][^2_57][^2_7]
10. **Expose an MCP/API surface:** let agencies and coding agents submit source footage, retrieve structured edit plans, revise them, and render final assets.[^2_6][^2_34]

______________________________________________________________________

## Updated TOP 5 competitor strengths

1. **OpusClip:** broadest polished long-to-short product surface—multimodal discovery, score, captions, reframing, B-roll, scheduling, and NLE export.[^2_7][^2_8]
2. **Submagic:** strongest short-form finishing API: captions, contextual B-roll, music, transitions, zooms, hooks, and silence removal in one automated workflow.[^2_11][^2_9][^2_10]
3. **Klap:** clearest developer-facing clipping economics and broad layout/reframe capabilities.[^2_4][^2_27]
4. **Vizard:** strong signal that clipping is becoming model-versioned infrastructure, with API access bundled into paid plans.[^2_1][^2_2]
5. **Descript / Riverside / VEED:** strongest workflow control—Descript for transcript-native editing, Riverside for capture-plus-clip controls, VEED for API/MCP automation breadth.[^2_6][^2_34][^2_31]

______________________________________________________________________

## Updated TOP 5 unsolved opportunities

1. **Explainable highlight selection.** No reviewed competitor publishes a reproducible, platform-validated scoring methodology.[^2_32][^2_8][^2_27]
2. **Professional edit imitation from reference videos.** Research such as EditDuet and video-imitation work points toward this, but consumer products largely do not expose it.[^2_63][^2_54]
3. **Claim-level B-roll reasoning.** Current B-roll appears contextual, but not demonstrably claim-checked, brand-safe, and provenance-tracked.[^2_9][^2_10]
4. **Coherent non-contiguous storytelling.** Most tools cut contiguous highlights; few publicly demonstrate multi-range narrative reconstruction with continuity safeguards.
5. **Editable AI timelines as the default deliverable.** OTIO/XML handoff exists in pockets, but “AI edit you can professionally revise” remains underdeveloped across the category.[^2_57][^2_50][^2_7]

<span style="display:none">[^2_64][^2_65][^2_66][^2_67][^2_68][^2_69]</span>

<div align="center">⁂</div>

[^2_1]: https://docs.vizard.ai/docs/pricing

[^2_2]: https://vizard.ai/blog/api-update-vizard-now-supports-the-v2-ai-clipping-model

[^2_3]: https://docs.submagic.co/introduction

[^2_4]: https://docs.klap.app/pricing

[^2_5]: https://support.veed.io/en/articles/17229001-veed-api-frequently-asked-questions

[^2_6]: https://www.descript.com/api

[^2_7]: https://aibestnav.com/ai-tools/opusclip/

[^2_8]: https://opuscliep.com/

[^2_9]: https://www.submagic.co/api

[^2_10]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^2_11]: https://docs.submagic.co/api-reference/upload-project

[^2_12]: https://prizmad.com/review/submagic

[^2_13]: https://www.veed.io/learn/best-subtitles-apis

[^2_14]: https://techpilot.ai/tools/submagic/

[^2_15]: https://docs.vizard.ai/docs/quickstart

[^2_16]: https://www.aitoolcurator.com/ai-tools/content-creation/vizard-ai/

[^2_17]: https://zoneclip.ai/blog/ai-video-editing-tools-pricing

[^2_18]: https://www.submagic.co/apps/vizard

[^2_19]: https://www.stork.ai/en/vizard

[^2_20]: https://klap.app/alternatives/opus-clip

[^2_21]: https://costbench.com/software/ai-video-editing-saas/klap/

[^2_22]: https://valmera.io/blog/klap-review

[^2_23]: https://klap.app/pricing

[^2_24]: https://quso.ai/blog/quso-ai-vs-klap

[^2_25]: https://ai-best-search.com/en/products/klap

[^2_26]: https://www.nemovideo.com/alternative/klap

[^2_27]: https://aitrendtool.com/tools/klap

[^2_28]: https://comparebestai.com/tools/munch

[^2_29]: https://androidexperto.com/apps/wisecut-ai-video-repurposing-tool/

[^2_30]: https://www.nemovideo.com/alternative/wisecut

[^2_31]: https://www.castmagic.io/software-reviews/riverside-fm

[^2_32]: https://podwires.com/podtoolbox/resource/riverside-magic-clips/

[^2_33]: https://riverside.com/pricing

[^2_34]: https://valmera.io/blog/veed-review

[^2_35]: https://api.veed.io/pricing

[^2_36]: https://www.veed.io/learn/best-video-generation-api-for-developers

[^2_37]: https://www.veed.io/api

[^2_38]: https://www.veed.io/learn/fabric-1-0-api

[^2_39]: https://sonix.ai/resources/descript-review-pricing/

[^2_40]: https://www.realaitest.com/reviews/descript-review.html

[^2_41]: https://apis.io/providers/descript/

[^2_42]: https://www.adobe.com/products/premiere/premiere-vs-blackmagic-design.html

[^2_43]: https://www.adobe.com/products/premiere.html

[^2_44]: https://www.joinleland.com/library/a/ai-video-editing-software

[^2_45]: https://weandthecolor.com/adobe-premiere-pro-vs-davinci-resolve-differences-similarities-pros-cons/204302

[^2_46]: https://filmora.wondershare.com/video-editor-review/davinci-resolve-vs-premiere-pro.html

[^2_47]: https://davinciresolve21.com/blog/davinci-resolve-vs-premiere-pro-2026

[^2_48]: https://spotlightfx.com/blog/davinci-resolve-vs-premiere-pro

[^2_49]: https://www.creativebloq.com/design/wallpaper/adobe-premiere-pro-vs-davinci-resolve-the-800-pound-gorilla-vs-the-underdog

[^2_50]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^2_51]: https://www.remotion.dev/docs/ai/skills

[^2_52]: https://www.remotion.dev/

[^2_53]: https://github.com/remotion-dev

[^2_54]: https://ar5iv.labs.arxiv.org/html/2509.10761

[^2_55]: https://arxiv.org/html/2507.02790v1

[^2_56]: https://aclanthology.org/2025.emnlp-industry.185.pdf

[^2_57]: https://github.com/Relo-video/SynthCut

[^2_58]: https://github.com/getwinharris/AiDroidCut

[^2_59]: https://github.com/NSK-394/ai-video-agent

[^2_60]: https://www.arxiv.org/abs/2503.20287

[^2_61]: https://www.arxiv.org/abs/2502.06734

[^2_62]: https://openaccess.thecvf.com/content/CVPR2025/papers/Li_VEU-Bench_Towards_Comprehensive_Understanding_of_Video_Editing_CVPR_2025_paper.pdf

[^2_63]: https://proceedings.iclr.cc/paper_files/paper/2025

[^2_64]: https://www.submagic.co/pricing

[^2_65]: https://techpilot.ai/tools/klap-ai/

[^2_66]: https://exemplary.ai/klap-alternative

[^2_67]: https://www.veed.io/learn/best-video-api

[^2_68]: https://www.aitoolgraph.com/tools/descript

[^2_69]: https://reap.video/reports/state-of-top-ai-video-clipping-tools-2026


---

# Additional Deep-Dive Findings

This pass uncovered the strongest open-source candidate yet: **FireRed-OpenStoryline**—an Apache-2.0, actively maintained, ~3.5k-star AI video-editing agent with natural-language planning, reusable Style Skills, MCP support, and tool orchestration. It is now a higher-priority investigation target than most smaller GitHub projects.[^3_1][^3_2][^3_3]

## OpusClip: deeper mechanics

**PUBLIC FACT**

- ClipAnything is explicitly multimodal: it analyzes each frame using visual, audio, and sentiment cues, identifying objects, scenes, actions, sounds, emotions, and on-screen text.[^3_4]
- It supports natural-language prompts such as “find all the touchdowns” or “find the moments most likely to go viral on social media,” plus genre selection and caption-preset selection.[^3_5][^3_6][^3_7]
- Users can constrain processing to a selected source timeframe so unused minutes do not consume credits.[^3_8]
- ClipAnything returns a candidate queue, and clips may be ranked by a 0–99 Virality Score.[^3_8]
- OpusClip describes the score as evaluating hook, flow, value, trend alignment, and prompt relevance when ClipAnything is used.[^3_8]

**LIKELY INFERENCE**

- ClipAnything is not merely transcript-based: its ability to work on low-dialogue sports, gaming, and visual content implies frame-level visual embeddings, audio-event/sentiment signals, and possibly face/expression analysis.[^3_9][^3_4]
- The Virality Score appears designed as a **triage/ranking signal**, not a guaranteed performance prediction.[^3_8]
- Prompt-conditioned retrieval implies an internal semantic index over visual/audio events, not only a linear transcript scan.

**UNKNOWN**

- Whether visual, audio, and sentiment channels are fused in one multimodal model or combined through separate scorers.
- Whether the score is trained on actual engagement outcomes.
- Whether candidate clips are generated independently or through a global timeline-optimization step.


## Descript: deeper mechanics

**PUBLIC FACT**

- Underlord can remove filler words, improve audio, add captions, pick best takes, add scenes, generate clips, and turn a long recording into short clips; every change is reviewable and reversible.[^3_10][^3_11]
- Create Clips mines a long video or podcast for strongest moments and reformats them for social platforms.[^3_11]
- The Descript API can import media, instruct Underlord in plain language, remove fillers, improve audio, add captions, turn long recordings into clips, review results, and publish.[^3_12][^3_11]
- Descript projects can contain multiple compositions, including a rough cut and final version.[^3_13]
- Descript supports MCP, allowing agents such as Claude or ChatGPT to perform the same workflows conversationally.[^3_14][^3_15][^3_11]

**LIKELY INFERENCE**

- Descript’s architecture is one of the closest public analogues to a **human-in-the-loop editing agent**: natural-language instruction → automated edit operations → reviewable composition → publish/export.
- “Best takes” and “add scenes” imply transcript, audio-quality, and possibly visual take-selection signals, though the underlying models are undocumented.[^3_11]
- Multiple compositions suggest a native separation between draft, candidate, and final edit states—useful for IDEOGEN’s candidate-edit-tree concept.

**UNKNOWN**

- Whether Create Clips can generate multiple structurally different edits from the same source.
- Whether API-triggered Underlord actions return structured edit plans or only rendered/project outputs.
- Whether Descript learns an individual creator’s editing preferences over time.


## FireRed-OpenStoryline: new top open-source target

**PUBLIC FACT**

- FireRed-OpenStoryline is an AI video-editing agent that converts natural-language direction into editing operations through LLM planning and tool orchestration.[^3_16][^3_1]
- It is Python-based, uses LangChain, supports Agent Skills and MCP, and includes a Web UI and Docker/self-hosting paths.[^3_17][^3_18]
- It supports reusable **Style Skills** for consistent professional storytelling.[^3_3]
- The repository is Apache-2.0, with reported activity through July 31, 2026; GitHub reports approximately 3.48k stars, 405–406 forks, 22 issues, and 10 pull requests.[^3_2][^3_3]
- Third-party trackers report star counts ranging from roughly 2.97k to 3.5k, consistent with rapid recent growth.[^3_19][^3_20][^3_21][^3_17]

**LIKELY INFERENCE**

- Its “Style Skills” concept is directly relevant to IDEOGEN’s **Edit DNA** idea: reusable, composable editing-style instructions rather than one-off prompts.
- Its MCP support makes it a strong reference for exposing IDEOGEN operations to external agents.
- Its LangChain/tool-orchestration design suggests a planner–tool execution architecture: intent → plan → media operations → rendered/editable output.

**UNKNOWN**

- Exact quality of its automatic clip discovery versus OpusClip/Vizard.
- Whether it supports source-to-final-edit learning or only prompt-driven editing.
- Production reliability, rendering throughput, and cost profile under real workloads.

**RECOMMENDATION: ADOPT / PROTOTYPE.** Apache-2.0 makes commercial use permissible; audit third-party model APIs, fonts, music, and asset libraries separately.[^3_3][^3_17]

## Other newly verified repos

| Repo | Stars | License | Main technology | Reusable part | Commercial risk | Recommendation |
| :-- | --: | :-- | :-- | :-- | :-- | :-- |
| **FireRedTeam/FireRed-OpenStoryline** | ~3.5k | Apache-2.0 | Python, LangChain, MCP, Agent Skills, Web UI, Docker | Agent planner, Style Skills, tool orchestration, self-hosted editor architecture | Low for code; audit external model/asset dependencies | **ADOPT / PROTOTYPE** [^3_1][^3_2][^3_3] |
| **poseljacob/agentic-video-editor** | 498 | MIT | Gemini + FFmpeg agent ensemble | Raw footage + creative brief → polished ad pipeline; FFmpeg orchestration | Low | **PROTOTYPE** [^3_22] |
| **mazsola2k/ai-video-editor** | U | U | Vision LLMs + computer vision + LLM | Long-form analysis/classification → compressed timeline for Resolve | Audit license and dependencies | **STUDY** [^3_23] |
| **dimdentistsleeve/DaVinci-Resolve-Video-Editing-Templates** | U | U | Resolve Scripting API | Batch rendering, media organization, color grading, project management scripts | Low if used as reference; inspect individual scripts | **STUDY** [^3_24] |
| **Greenysmac/awesome-davinci-resolve** | U | U | Curated Resolve tooling list | Points to scripting libraries, API references, and developer tooling | Reference only | **STUDY** [^3_25] |
| **wentianli/awesome-video-editing** | U | U | Research paper index | Curated list for editing-style transfer and cinematographic editing research | Reference only | **STUDY** [^3_26] |

## New research findings

### Reference-based editing is becoming a real research area

**PUBLIC FACT**

- **RefVideo-6M** is a reference-based dataset for instructional video editing, with global editing pairs and style-transfer construction using more than 200 editing styles converted into detailed editing prompts.[^3_27]
- **RefVIE / RefVIE-Bench** targets instruction-and-reference-following video editing and provides a large-scale dataset plus evaluation benchmark.[^3_28]
- **RefVFX** transfers complex temporal effects from a reference video to a target video/image; it uses more than 120K reference–input–output triplets covering 1,700+ temporal effects.[^3_29]
- **VISTA-1000** provides 1,000 styles and motion-aligned triplets of style reference, clean video, and stylized video, plus a diffusion-transformer in-context style-transfer framework.[^3_30]

**LIKELY INFERENCE**

- The field is moving from “apply a named filter” toward **reference-conditioned editing**: give the model a reference video and ask it to transfer structure, pacing, effects, or style.
- For IDEOGEN, the practical version is not necessarily diffusion-based visual restyling; it is **structural style transfer**: cut cadence, hook shape, caption rhythm, B-roll density, and layout grammar.

**UNKNOWN**

- Whether these datasets contain social-short-form edits rather than instructional, cinematic, or VFX-oriented content.
- Licensing and commercial-use terms for the datasets and pretrained models.


### B-roll generation now has a direct research precedent

**PUBLIC FACT**

- *Memory-Guided B-Roll Generation from User Video Collections* uses EditDuet’s evaluation set: five documentary projects with raw EditStock footage and manually annotated high-level user requests describing B-roll sequences in final cuts.[^3_31]
- Its prompt structure includes editing-style rules, narrative beats, and shot-type assignment ranging from extreme close-up to POV.[^3_31]

**LIKELY INFERENCE**

- This is one of the clearest public templates for **B-roll planning as structured shot selection**, not generic stock-footage insertion.
- It suggests a useful intermediate representation: narrative beat → required information → shot type → candidate media → placement constraint.

**UNKNOWN**

- Whether the method generalizes beyond documentary footage.
- Whether it can operate at social-short speed and cost.


### Reference videos are used as creative catalysts, not templates

**PUBLIC FACT**

- *Rewriting Video: Text-Driven Reauthoring of Video Footage* reports that participants used reference videos not to copy them, but as expressive catalysts for developing their own creative voice.[^3_32]

**LIKELY INFERENCE**

- A “clone this creator’s edit” feature may be less valuable than **style-conditioned variation**: preserve the structural grammar of a reference while avoiding direct imitation.
- This also reduces legal/ethical risk around copying a specific creator’s recognizable style.

______________________________________________________________________

## Revised TOP 10 technologies/repos

1. **FireRed-OpenStoryline** — Apache-2.0, active, MCP-native, Style Skills, LLM planner/tool orchestration; strongest open-source foundation to study or build on.[^3_1][^3_2][^3_3]
2. **OpenTimelineIO** — canonical editable timeline format.[^3_33]
3. **Remotion** — best programmatic motion-graphics/render layer, pending commercial-license review.[^3_34][^3_35]
4. **EditDuet + Memory-Guided B-Roll research** — best public blueprint for structured B-roll selection and editor/critic loops.[^3_36][^3_31]
5. **OpusClip ClipAnything** — benchmark for multimodal, prompt-conditioned clip discovery and virality ranking.[^3_4][^3_5][^3_8]
6. **Descript Underlord API/MCP** — benchmark for reviewable, reversible, agent-driven editing workflows.[^3_10][^3_12][^3_11]
7. **Vizard `clip_v2`** — benchmark for versioned clip-model APIs and coherent-highlight optimization.[^3_37]
8. **Klap API** — benchmark for transparent per-operation pricing and developer integration.[^3_38][^3_39]
9. **RefVIE / RefVideo-6M / RefVFX** — research direction for reference-conditioned editing and style transfer.[^3_27][^3_28][^3_29]
10. **poseljacob/agentic-video-editor** — useful MIT-licensed reference for brief-to-ad agent orchestration with FFmpeg.[^3_22]

## Revised TOP 10 IDEOGEN ideas

1. **Build “Style Skills” as first-class objects:** reusable editing grammars for hooking, pacing, captions, B-roll, layout, sound, and CTA.
2. **Use an Edit DNA vector per creator/brand:** cut cadence, caption density, zoom frequency, B-roll ratio, music behavior, text persistence, color, and CTA placement.
3. **Generate an edit tree:** multiple hook/order/pacing/layout variants per source, ranked by multi-objective forecasts.
4. **Make ClipAnything-style multimodal retrieval a baseline:** support “find the objection,” “find the product demo,” “find the emotional peak,” and “find the proof” queries.[^3_5][^3_4]
5. **Treat virality as triage, not truth:** expose component scores and confidence rather than one opaque 0–99 number.[^3_8]
6. **Use structured B-roll planning:** narrative beat → information need → shot type → candidate asset → placement constraint.[^3_31]
7. **Adopt human-in-the-loop reversibility:** every AI action should be inspectable, undoable, and exportable, following Descript’s model.[^3_10][^3_11]
8. **Expose MCP and a versioned API:** support both human workflows and external agents; follow Vizard’s model-versioning pattern.[^3_37][^3_11]
9. **Make OTIO the source of truth:** MP4, XML, and platform uploads become render/publish targets.
10. **Train on approved corrections:** every user change to an AI edit becomes supervision for that creator’s Edit DNA.

## Revised TOP 5 competitor strengths

1. **OpusClip:** deepest public evidence of multimodal, prompt-driven clip discovery across dialogue-light content.[^3_4][^3_5][^3_8]
2. **Descript:** strongest reviewable agent-editing workflow, with API/MCP, reversible edits, and multiple compositions.[^3_13][^3_11][^3_10]
3. **Submagic:** strongest packaged short-form finishing API: captions, B-roll, music, transitions, zooms, hooks, and cleanup.[^3_40][^3_41][^3_42]
4. **Vizard:** strongest evidence of clip discovery as a versioned, API-selectable model.[^3_37]
5. **FireRed-OpenStoryline:** strongest open-source agentic editing architecture, with Apache-2.0 licensing and active development.[^3_2][^3_1][^3_3]

## Revised TOP 5 unsolved opportunities

1. **Transparent, calibrated performance forecasting.** OpusClip exposes score components but still does not publish validation against real platform outcomes.[^3_8]
2. **Structural Edit DNA learning.** FireRed has Style Skills; research has reference-conditioned editing; no reviewed product clearly learns and applies an individual creator’s full editorial grammar.[^3_28][^3_3][^3_27]
3. **Claim-aware, provenance-tracked B-roll.** Current products automate B-roll insertion; the research frontier points to narrative-beat and shot-type planning.[^3_41][^3_31]
4. **Non-contiguous narrative assembly with continuity guarantees.** This remains mostly undocumented across commercial clipping products.
5. **AI output as a professional editable timeline.** Descript and OTIO-oriented projects show the path, but the mainstream clipper experience still centers on finished vertical MP4s.[^3_43][^3_33][^3_11]

<span style="display:none">[^3_44][^3_45][^3_46][^3_47][^3_48][^3_49][^3_50][^3_51][^3_52][^3_53][^3_54][^3_55]</span>

<div align="center">⁂</div>

[^3_1]: https://github.com/FireRedTeam/FireRed-OpenStoryline

[^3_2]: https://github.com/orgs/FireRedTeam/repositories

[^3_3]: https://github.com/FireRedTeam

[^3_4]: https://help.opus.pro/docs/article/9947095-clip-anything

[^3_5]: https://help.opus.pro/docs/article/how-to-use-clipanything

[^3_6]: https://help.opus.pro/docs/article/clipanything-qa-1

[^3_7]: https://help.opus.pro/docs/article/select-keywords

[^3_8]: https://www.media.io/comparison/opusclip-review.html

[^3_9]: https://www.datastudios.org/post/opus-clip-clipanything-video-repurposing-virality-scoring-and-pricing

[^3_10]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^3_11]: https://www.descript.com/features

[^3_12]: https://help.descript.com/developers

[^3_13]: https://help.descript.com/api-and-mcp/api

[^3_14]: https://www.itechguides.com/descript-review-2026-the-ai-video-podcast-editor-transforming-content-creation/

[^3_15]: https://createwith.com/tool/descript/updates/descript-underlord-brings-natural-language-video-editing-to-automated-workflows

[^3_16]: https://github.com/FireRedTeam/FireRed-OpenStoryline/blob/main/README.md

[^3_17]: https://dev.co/ai/mcp/firered-openstoryline

[^3_18]: https://yangmao.ai/en/providers/firered-openstoryline/

[^3_19]: https://followagents.com/en/agents/firered-openstoryline

[^3_20]: https://agentskillshub.top/skill/FireRedTeam/FireRed-OpenStoryline/

[^3_21]: https://toolscout.ai/repo/fireredteam-firered-openstoryline

[^3_22]: https://github.com/poseljacob/agentic-video-editor

[^3_23]: https://github.com/mazsola2k/ai-video-editor

[^3_24]: https://github.com/dimdentistsleeve/DaVinci-Resolve-Video-Editing-Templates

[^3_25]: https://github.com/Greenysmac/awesome-davinci-resolve

[^3_26]: https://github.com/wentianli/awesome-video-editing

[^3_27]: https://arxiv.org/html/2608.26101v1

[^3_28]: https://arxiv.org/html/2603.02175v1

[^3_29]: https://arxiv.org/html/2601.07833v2

[^3_30]: https://papers.cool/arxiv/2605.17312

[^3_31]: https://arxiv.org/html/2610.01884

[^3_32]: https://arxiv.org/html/2601.08565v2

[^3_33]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^3_34]: https://www.remotion.dev/docs/ai/skills

[^3_35]: https://www.remotion.dev/

[^3_36]: https://ar5iv.labs.arxiv.org/html/2509.10761

[^3_37]: https://vizard.ai/blog/api-update-vizard-now-supports-the-v2-ai-clipping-model

[^3_38]: https://docs.klap.app/pricing

[^3_39]: https://klap.app/alternatives/opus-clip

[^3_40]: https://www.submagic.co/api

[^3_41]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^3_42]: https://docs.submagic.co/api-reference/upload-project

[^3_43]: https://github.com/Relo-video/SynthCut

[^3_44]: https://descript.canny.io/changelog

[^3_45]: https://help.opus.pro/docs/article/introduction-to-opusclip

[^3_46]: https://arxiv.org/html/2605.14894v1

[^3_47]: https://arxiv.org/html/2606.23327v2

[^3_48]: https://valmera.io/open-source-agentic-video-editors

[^3_49]: https://gittrend.io/tags/video-editing

[^3_50]: https://github.com/vzxxbacq/OpenStoryline

[^3_51]: https://nerq.ai/profile/firered-openstoryline

[^3_52]: https://github.com/Kotoko1009/OpenStoryline

[^3_53]: https://github.com/42opc/firered-openstoryline

[^3_54]: https://www.descript.com/api

[^3_55]: https://github.com/NSK-394/ai-video-agent


---

# Final Deep-Dive: Architecture-Level Findings

The deepest useful distinction is now clear: **Vizard exposes clipping as tunable model parameters; FireRed exposes editing as an agent architecture; EditDuet defines the B-roll-over-A-roll research problem; and Memory-Guided B-Roll shows how to turn a user’s own media library into a retrieval-based B-roll engine.** These four together form the most credible technical blueprint for IDEOGEN.[^4_1][^4_2][^4_3][^4_4]

## FireRed-OpenStoryline: architecture details

**PUBLIC FACT**

- OpenStoryline is explicitly modular: an Agent Client receives prompts/media/config, an LLM/VLM performs intent routing, and it emits either text or structured tool calls.[^4_1]
- A **Storyline Middleware** maintains context, handles dependencies, summarizes tool outputs, and persists intermediate state in **Agent Memory** for iterative refinement.[^4_1]
- Execution is delegated to an **MCP server** exposing modular atomic tool nodes; a resource layer supplies reusable assets and editable Skills encoding creator preferences.[^4_1]
- Its repository structure includes `mcp/`, `nodes/` for video-processing nodes, `skills/` for the Agent Skill library, and `storage/` for the Agent Memory system.[^4_5]
- Users can ask the agent to summarize an edited video’s **editing logic**—rhythm, color tone, transition habits, and similar patterns—and save it as a personal **Editing Skill**.[^4_6]
- It supports conversational deletion, replacement, resequencing, subtitle edits, and visual adjustments such as font, color, stroke, and position.[^4_7]
- A completed workflow can be saved as a custom Skill and applied to new media to replicate the style at batch scale.[^4_7]

**LIKELY INFERENCE**

- OpenStoryline already implements much of the **Edit DNA** concept, but as a prompt-encapsulated Skill rather than a learned statistical model.
- Its Agent Memory plus middleware design is well suited to iterative candidate-edit generation: propose → critique → revise → persist preference.
- Its “summarize editing logic” feature is effectively a lightweight style-extraction pipeline: it converts an approved edit into reusable editing instructions.

**UNKNOWN**

- How robustly it extracts editing logic from a single reference video versus requiring several approved examples.
- Whether its Skills can represent quantitative distributions—e.g., “cut every 1.8–2.4 seconds,” “caption appears 120 ms after speech onset”—or only natural-language rules.
- Whether its media search can handle long-form source footage at production scale.

**RECOMMENDATION: ADOPT architecture; PROTOTYPE implementation.** Apache-2.0 permits commercial use, but IDEOGEN should build its own production-grade timeline, model, and asset layers rather than depending directly on the project’s full stack.[^4_5][^4_1]

## Vizard: exact API control surface

**PUBLIC FACT**

- Vizard’s submit endpoint exposes:
    - `highlightSwitch`: enables/disables automatic highlight keywords in subtitles.[^4_3]
    - `autoBrollSwitch`: enables/disables automatic B-roll; default is 0, meaning no B-roll is added.[^4_8][^4_3]
    - `clipModel`: selects `clip_v1` or `clip_v2`; `clip_v2` costs 1.25× `clip_v1` and is optimized for higher-quality, more complete clips, typically producing fewer clips.[^4_3][^4_8]
    - `preferLength`: controls desired output clip length.[^4_9]
- Callers can submit source video, spoken language, desired durations and aspect ratio, and optional template, silence removal, keywords, subtitles, headline, emoji, highlights, or automatic B-roll; processing can be polled or received through a webhook.[^4_10]

**LIKELY INFERENCE**

- Vizard’s API confirms that B-roll is an **optional post-clipping enrichment**, not necessarily part of the core highlight-selection model.
- The fact that v2 produces “fewer total clips” but higher-quality/more complete clips suggests a shift from recall-oriented segmentation toward precision-oriented narrative selection.[^4_8]
- The parameter surface implies internal separation between: source analysis, clip segmentation, caption generation, keyword highlighting, B-roll insertion, and rendering.

**UNKNOWN**

- Whether `clip_v2` changes the underlying segmentation algorithm or mainly changes ranking/filtering.
- Whether B-roll selection can be constrained by brand, topic, license, or visual style.
- Whether the API returns a structured timeline or only rendered clip assets.

**IDEOGEN implication:** expose comparable controls, but go further: allow users to set **minimum narrative completeness**, **maximum clip count**, **hook style**, **B-roll density**, and **brand-safety constraints**.

## EditDuet: the B-roll research problem

**PUBLIC FACT**

- EditDuet specifically addresses the case where a B-roll sequence is produced and played over an A-roll sequence.[^4_2]
- A-roll is defined as voice-over or talking-head interview footage assembled first; B-roll is complementary storytelling footage.[^4_2]
- Evaluation uses EditStock data.[^4_2]
- A later B-roll-generation paper uses EditDuet’s evaluation set: five documentary projects, raw EditStock footage, and manually annotated high-level user requests describing B-roll sequences in the final cuts.[^4_4]

**LIKELY INFERENCE**

- EditDuet treats B-roll selection as a **storytelling task conditioned on A-roll**, not a visual-similarity search task.
- The annotated user requests likely encode intent such as “show the subject working,” “illustrate the process,” or “establish location,” rather than merely “find relevant footage.”
- Its Editor/Critic design implies a revision loop: propose B-roll placement, evaluate narrative fit, then revise.

**UNKNOWN**

- Whether code and the full dataset are publicly released.
- Whether the approach works for fast-paced social shorts, where B-roll cadence is much higher than documentary pacing.
- Commercial-use terms for EditStock-derived data.

**IDEOGEN implication:** build a B-roll planner with explicit fields: narrative beat, claim/entity, desired shot type, duration, placement window, visual continuity constraints, license/provenance, and rejection reasons.

## Memory-Guided B-Roll: closest B-roll blueprint

**PUBLIC FACT**

- The paper describes an agentic framework that retrieves and assembles **real clips from a user’s video collection** based on a text request.[^4_4]
- It uses EditDuet’s evaluation set, including raw footage and annotated high-level B-roll requests from final cuts.[^4_4]
- Its prompt structure includes editing-style rules, narrative beats, and shot-type assignments from extreme close-up through POV.[^4_4]

**LIKELY INFERENCE**

- This approach is more defensible than generic stock search because it uses the creator’s own footage: better authenticity, rights posture, and brand consistency.
- The system likely needs three layers: media understanding/indexing, narrative planning, and constraint-aware assembly.
- Shot-type control suggests a taxonomy that can be reused directly: extreme close-up, close-up, medium, wide, establishing, POV, screen capture, product, hands, environment, and reaction.

**UNKNOWN**

- Retrieval quality on noisy, unorganized creator libraries.
- Whether it can select B-roll that matches speech timing and visual motion rather than only semantic relevance.
- Whether it handles rights, duplicates, near-duplicates, and low-quality footage.

**IDEOGEN implication:** prioritize **user-library B-roll first**, then licensed stock/generative B-roll as fallback. This is both a quality and legal advantage.

## Updated competitor intelligence

### Vizard is more configurable than previously understood

Vizard is not just “submit video, receive clips.” Its API exposes model choice, preferred length, highlight keywords, automatic B-roll, silence removal, subtitles, headlines, emoji, templates, aspect ratio, polling, and webhooks.[^4_9][^4_10][^4_3][^4_8]

**Key insight:** Vizard’s `clip_v2` tradeoff—fewer clips, more complete clips—is a product philosophy: it optimizes for usable narrative units rather than maximizing clip count.[^4_8]

### OpusClip remains the multimodal-discovery benchmark

OpusClip’s ClipAnything explicitly claims frame-level visual, audio, and sentiment understanding, including objects, scenes, actions, sounds, emotions, and on-screen text. Its prompt interface can target actions, characters, events, emotional moments, and “viral” topics.[^4_11][^4_12][^4_13]

**Key insight:** OpusClip’s likely advantage is **queryable moment retrieval**, while its less-proven area is still global edit optimization and transparent score calibration.[^4_14]

### Descript is the strongest human-in-the-loop reference

Descript’s Underlord supports reversible edits, multiple compositions, API/MCP invocation, clip generation, captions, audio cleanup, and natural-language refinement.[^4_15][^4_16][^4_17][^4_18]

**Key insight:** IDEOGEN should not aim to remove the editor; it should make every automated decision inspectable and reversible.

### FireRed is the strongest open-source architectural reference

FireRed’s combination of MCP atomic tools, Agent Memory, middleware, Skills, and conversational refinement is unusually close to a production-grade agentic editor design.[^4_5][^4_1]

**Key insight:** Its “Editing Skill” is the closest public implementation of reusable creator style, even if it is prompt-based rather than learned.[^4_6][^4_7]

## Updated TOP 10 technologies/repos

| Rank | Technology / repo | Why it matters | License / risk | Recommendation |
| --: | :-- | :-- | :-- | :-- |
| 1 | **FireRed-OpenStoryline** | Agent Client + middleware + Agent Memory + MCP atomic tools + reusable Style Skills; closest open-source blueprint for IDEOGEN | Apache-2.0; low code risk, audit dependencies | **ADOPT architecture / PROTOTYPE** [^4_1][^4_5] |
| 2 | **OpenTimelineIO** | Canonical, editable timeline representation and interoperability | Apache-2.0 | **ADOPT** [^4_19] |
| 3 | **Memory-Guided B-Roll framework** | User-library retrieval plus narrative beats and shot-type planning | Research/paper; audit implementation and data | **PROTOTYPE** [^4_4] |
| 4 | **EditDuet** | Defines B-roll-over-A-roll nonlinear editing and Editor/Critic multi-agent evaluation | Research; code/data availability uncertain | **STUDY / PROTOTYPE concepts** [^4_2] |
| 5 | **Vizard `clip_v2` API** | Model-versioned clipping, completeness-oriented selection, explicit B-roll/highlight controls | Commercial API; do not depend on it as core infrastructure | **BENCHMARK** [^4_3][^4_8] |
| 6 | **OpusClip ClipAnything** | Multimodal prompt-conditioned moment retrieval and virality triage | Commercial API; black-box scoring | **BENCHMARK** [^4_11][^4_12][^4_14] |
| 7 | **Descript Underlord API/MCP** | Reversible, reviewable, agent-driven editing operations | Commercial API; usage consumes plan credits | **BENCHMARK / integrate pattern** [^4_15][^4_17][^4_18] |
| 8 | **Remotion** | Programmatic branded motion graphics and deterministic rendering | Source-available/commercial terms; potentially high SaaS risk | **PROTOTYPE with legal review** [^4_20][^4_21] |
| 9 | **RefVIE / RefVideo-6M / RefVFX** | Research foundation for reference-conditioned editing and style transfer | Research licenses vary | **STUDY** [^4_22][^4_23][^4_24] |
| 10 | **poseljacob/agentic-video-editor** | MIT-licensed brief-to-ad agent pipeline using Gemini + FFmpeg | MIT; low code risk | **PROTOTYPE** [^4_25] |

## Updated TOP 10 IDEOGEN ideas

1. **Implement an Agent Memory + middleware architecture.** Persist every source-analysis result, candidate edit, critique, user correction, and final render so edits improve across sessions.[^4_5][^4_1]
2. **Make editing primitives atomic and MCP-exposed.** Separate “find hook,” “cut silence,” “insert B-roll,” “generate caption,” “apply layout,” and “render” into independently testable tools.[^4_1][^4_5]
3. **Build Edit Skills as structured objects, not prompts.** Store quantitative rules and learned distributions: pacing, caption density, zoom frequency, B-roll ratio, transition vocabulary, color, and CTA timing.[^4_6][^4_7]
4. **Generate an edit tree before rendering.** Produce multiple structurally distinct candidates, score them, and let users promote or merge them.
5. **Use completeness-aware clipping.** Follow Vizard v2’s direction: fewer but more complete narrative units, with user-selectable quality/recall tradeoffs.[^4_8]
6. **Build user-library B-roll first.** Retrieve from the creator’s own footage using narrative beat, shot type, visual continuity, and timing constraints.[^4_4]
7. **Use A-roll-first planning.** Assemble the spoken narrative first, then plan B-roll to support it—matching EditDuet’s problem formulation.[^4_2]
8. **Expose explainable ranking.** Show hook strength, completeness, pacing, clarity, brand fit, platform fit, and confidence—not a single opaque score.[^4_14]
9. **Make every AI action reversible.** Adopt Descript’s reviewable composition model and preserve full provenance for each automated change.[^4_18][^4_15]
10. **Make OTIO the canonical artifact.** Store the edit as OTIO; render MP4, export XML, and publish to social platforms as downstream operations.[^4_19][^4_26]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery capability.[^4_12][^4_11][^4_14]
2. **Vizard:** strongest exposed control surface for model versioning, clip length, B-roll, highlights, and webhook-based automation.[^4_10][^4_3][^4_8]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow.[^4_16][^4_15][^4_18]
4. **Submagic:** strongest packaged API for short-form finishing: captions, B-roll, music, transitions, zooms, hooks, and cleanup.[^4_27][^4_28][^4_29]
5. **FireRed-OpenStoryline:** strongest open-source agentic editor architecture, with Apache-2.0 licensing and explicit style replication.[^4_6][^4_5][^4_1]

## Updated TOP 5 unsolved opportunities

1. **Learned Edit DNA.** FireRed can summarize and reuse editing logic, but public evidence does not show a learned, quantitative creator-style model that improves from approved corrections.[^4_7][^4_6]
2. **Calibrated performance prediction.** No reviewed product publishes a transparent, platform-validated mapping from edit features to retention, shares, or conversions.[^4_14]
3. **Constraint-aware B-roll assembly.** Memory-Guided B-Roll provides the research direction, but commercial products do not clearly expose narrative-beat, shot-type, continuity, license, and brand-safety constraints.[^4_28][^4_4]
4. **Global edit optimization.** Most systems appear to select clips and then enrich them; few publicly optimize the entire timeline—hook, pacing, information order, B-roll density, and CTA—together.
5. **Professional editable handoff.** OTIO/XML export exists in pockets, but “AI-generated edit as a fully reviewable professional timeline” remains the biggest product gap.[^4_26][^4_18][^4_19]

<span style="display:none">[^4_30][^4_31][^4_32][^4_33][^4_34][^4_35][^4_36][^4_37][^4_38][^4_39][^4_40][^4_41][^4_42][^4_43][^4_44][^4_45][^4_46][^4_47][^4_48]</span>

<div align="center">⁂</div>

[^4_1]: https://fireredteam.github.io/demos/firered_openstoryline/

[^4_2]: https://arxiv.org/html/2509.10761

[^4_3]: https://docs.vizard.ai/reference/submit

[^4_4]: https://arxiv.org/html/2610.01884v1

[^4_5]: https://github.com/BoscoCJ/OpenStoryline/blob/main/README_zh.md

[^4_6]: https://github.com/FireRedTeam/FireRed-OpenStoryline/blob/main/docs/source/en/guide.md

[^4_7]: https://hysenlabs.com/projects/fireredteam-firered-openstoryline

[^4_8]: https://docs.vizard.ai/docs/advanced

[^4_9]: https://docs.vizard.ai/docs/basic

[^4_10]: https://valmera.io/blog/vizard-review

[^4_11]: https://help.opus.pro/docs/article/9947095-clip-anything

[^4_12]: https://help.opus.pro/docs/article/clipanything-qa-1

[^4_13]: https://help.opus.pro/docs/article/select-keywords

[^4_14]: https://www.media.io/comparison/opusclip-review.html

[^4_15]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^4_16]: https://help.descript.com/api-and-mcp/api

[^4_17]: https://help.descript.com/developers

[^4_18]: https://www.descript.com/features

[^4_19]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^4_20]: https://www.remotion.dev/docs/ai/skills

[^4_21]: https://www.remotion.dev/

[^4_22]: https://arxiv.org/html/2608.26101v1

[^4_23]: https://arxiv.org/html/2601.07833v2

[^4_24]: https://arxiv.org/html/2603.02175v1

[^4_25]: https://github.com/poseljacob/agentic-video-editor

[^4_26]: https://github.com/Relo-video/SynthCut

[^4_27]: https://www.submagic.co/api

[^4_28]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^4_29]: https://docs.submagic.co/api-reference/upload-project

[^4_30]: https://github.com/FireRedTeam/FireRed-OpenStoryline/blob/main/README_zh.md

[^4_31]: http://www.mcpmarket.cn/server/69a0820b2d20cd6fa25fa161

[^4_32]: https://whataidoineed.com/tool/vizard

[^4_33]: https://www.vmeg.ai/blog/vizard-ai-alternative/

[^4_34]: https://aivideosignal.com/vizard-review/

[^4_35]: https://github.com/FireRedTeam/FireRed-OpenStoryline/blob/main/cli.py

[^4_36]: https://github.com/wentaoL86/Audio-Visual-agent-Survey

[^4_37]: https://woaixuexisr.github.io/notes/paper/editduet-a-multi-agent-system-for-video-non-linear-editing/

[^4_38]: https://ar5iv.labs.arxiv.org/html/2509.10761

[^4_39]: https://github.com/FireRedTeam/FireRed-OpenStoryline

[^4_40]: https://github.com/FireRedTeam/FireRed-OpenStoryline/blob/main/README.md

[^4_41]: https://github.com/42opc/firered-openstoryline

[^4_42]: https://dev.co/ai/mcp/firered-openstoryline

[^4_43]: https://github.com/vzxxbacq/OpenStoryline

[^4_44]: https://followagents.com/en/agents/firered-openstoryline

[^4_45]: https://valmera.io/open-source-agentic-video-editors

[^4_46]: https://github.com/FireRedTeam

[^4_47]: https://vizard.ai/blog/api-update-vizard-now-supports-the-v2-ai-clipping-model

[^4_48]: https://github.com/Kotoko1009/OpenStoryline


---

# Continued Deep Research: The New Frontier Is Traceable Editing Agents

The biggest new finding is **Crayotter**: an open-source, traceable multi-agent long-form video-editing system with public code, traces, and examples. It treats retrieval reports, analyses, editing blueprints, tool calls, intermediate renders, and exports as first-class artifacts—exactly the observability layer most commercial AI clippers lack.[^5_1][^5_2]

A second major finding is **Memories.ai’s Prompt-Driven Agentic Video Editing System**, which open-sourced both paper and code for long-context narrative comprehension and automated cinematic editing.[^5_3][^5_4][^5_5]

## Crayotter: strongest traceability blueprint

**PUBLIC FACT**

- Crayotter coordinates source selection, multimodal analysis, timeline construction, narration/subtitle alignment, rendering, and revision.[^5_1]
- It organizes production into three stages: coverage-aware material preparation, artifact-grounded editing research, and tool-grounded timeline execution.[^5_1]
- Retrieval reports, video analyses, editing blueprints, scheduler events, tool calls, intermediate renders, and final exports are treated as first-class artifacts rather than hidden transient state.[^5_1]
- Its workbench supports local assets, agent-assisted retrieval, progress monitoring, artifact preview, failure diagnosis, interrupted-job resumption, and resource-aware asynchronous execution.[^5_1]
- In a 23-theme evaluation, it achieved the highest human overall score, 3.40/5, with its largest margins in theme alignment, narrative coherence, and editing smoothness.[^5_1]
- The GitHub repo is Python-based, combines planning, deep editing research, and tool-based execution, and includes full logs and visual trace analysis.[^5_2]
- A third-party tracker reports 197 stars and a last update of August 19, 2026; the project’s own paper links to public code, traces, and examples.[^5_6][^5_1]

**LIKELY INFERENCE**

- Crayotter’s “editing blueprint” is likely the closest public analogue to a structured **Edit Plan**: a machine-readable intermediate between user intent and final timeline.
- Its artifact-first design solves a major production problem: when an AI edit is wrong, the user can inspect *why*—which retrieval failed, which analysis was wrong, or which tool call produced the bad cut.
- Its interrupted-job resumption and asynchronous execution indicate it was designed for real long-form workloads, not only demos.

**UNKNOWN**

- Exact license terms in the repository; third-party coverage says “check its license for redistribution terms,” so direct verification is required before commercial adoption.[^5_6]
- Whether its editing quality generalizes to short-form social content rather than long-form documentary/news-style material.
- Compute cost and latency for a 60-minute source video.

**RECOMMENDATION: ADOPT architecture; PROTOTYPE implementation.** Its trace/artifact model should be copied conceptually even if its code is not directly reused.[^5_2][^5_1]

## Crayotter GRPB: learning from edit preferences

**PUBLIC FACT**

- A follow-up paper introduces **Group-Relative Preference Backpropagation (GRPB)**, which converts same-task rankings into zero-sum advantages and redistributes bounded credit across semantic editing segments.[^5_7]
- It uses a lagged allocator and guarded transmission to prevent current judgments or unreliable estimates from directly shaping the same rollout group.[^5_7]
- The authors manually collected source material for 23 realistic post-production projects; each project includes a user brief, target duration, multimodal analyses, and executable workspace.[^5_7]
- Revision tasks include an earlier render and natural-language feedback.[^5_7]
- The resulting suite has 70 tasks: 12 normal, 12 medium-horizon, and 46 long-horizon cases, progressing from single-pass production to multi-constraint composition and iterative revision.[^5_7]
- Code and supporting materials are publicly available at `github.com/idwts/Crayotter`.[^5_7]

**LIKELY INFERENCE**

- GRPB is a concrete mechanism for learning from **relative preferences among candidate edits**, rather than requiring absolute “this clip is viral” labels.
- Its segment-level credit assignment is especially relevant: it can teach the model *which part of an edit* caused a preference—hook, pacing, B-roll, captioning, or ending.
- The inclusion of prior renders plus natural-language feedback mirrors a real creator-review loop.

**UNKNOWN**

- Whether GRPB has been validated on short-form social-video objectives.
- Whether it requires expensive rollout groups per training example.
- Whether the public training/evaluation assets can be used commercially.

**IDEOGEN implication:** build a preference-learning loop around user-approved edits, rejected candidates, and textual revision feedback. Do not optimize only for a single opaque score.

## Memories.ai: long-context narrative editing

**PUBLIC FACT**

- The system targets multi-hour narrative-rich videos, where the hard problem is searching, storyboarding, and sequencing footage—not merely using an editing UI.[^5_3]
- It uses temporal segmentation, guided memory compression, and cross-granularity fusion to build a global narrative representation.[^5_3]
- It produces interpretable traces of plot, dialogue, emotion, and context.[^5_3]
- Users receive cinematic edits and can refine transparent intermediate outputs.[^5_3]
- It was evaluated on 400+ videos using expert ratings, QA, and preference studies.[^5_3]
- Memories.ai says the system can interpret prompts, identify story arcs, trim and crop footage, align music to tone, and generate context-aware voiceovers.[^5_4]
- The paper and code were open-sourced according to the company’s announcement.[^5_5][^5_4]

**LIKELY INFERENCE**

- This is the closest public research architecture to a **story-aware IDEOGEN**: it does not merely locate highlights; it maintains narrative state across the full source.
- “Guided memory compression” likely addresses the practical need to reason over hours of footage without retaining every frame in context.
- Traceable plot/dialogue/emotion/context representations could power better hook selection, continuity checks, and non-contiguous assembly.

**UNKNOWN**

- License terms and completeness of the open-source release.
- Whether it supports creator-specific style learning.
- Whether its cinematic editing transfers to TikTok/Reels pacing.

**RECOMMENDATION: STUDY deeply; PROTOTYPE if license permits.**[^5_4][^5_3]

## FilmGPT: learned film grammar without generating frames

**PUBLIC FACT**

- FilmGPT is an autoregressive transformer trained on a large movie corpus to learn film grammar as next-token prediction over discrete video tokens and explicit cut operations.[^5_8][^5_9]
- It does **not** generate new video frames.[^5_10][^5_8]
- At inference, it uses footage-constrained decoding to select the best next shot from the supplied raw footage according to statistical patterns learned from films.[^5_8][^5_10]
- Applications include automatic segment trimming and human-in-the-loop film editing.[^5_8]
- Its montage experiments use documentary footage, with models assembling B-roll sequences from a fixed A-roll sequence.[^5_11]

**LIKELY INFERENCE**

- FilmGPT provides a compelling alternative to LLM-only planning: learn **shot sequencing grammar** directly from edit data, then constrain generation to available footage.
- Its footage-constrained decoding is directly relevant to IDEOGEN: the model should choose among real source segments, not hallucinate a timeline.
- Its A-roll → B-roll montage setup aligns closely with EditDuet and Memory-Guided B-Roll.

**UNKNOWN**

- Whether the model/code/dataset are publicly released.
- Whether movie-learned grammar transfers to vertical social-video pacing.
- Compute requirements and inference latency.

**RECOMMENDATION: STUDY.** Its core idea—**footage-constrained autoregressive timeline decoding**—may be more important than its movie-domain training data.[^5_9][^5_8]

## Updated research map

| Research system | Core contribution | Best IDEOGEN use |
| :-- | :-- | :-- |
| **EditDuet** | Editor + Critic LLM agents iteratively assemble B-roll over A-roll using feedback and an NLE timeline. [^5_12] | Agent revision loop and B-roll-over-narrative planning |
| **Memory-Guided B-Roll** | Retrieves and assembles real clips from a user’s collection based on text requests; uses narrative beats and shot types. [^5_13] | User-library B-roll retrieval and structured shot planning |
| **Crayotter** | Traceable multi-agent workflow with first-class artifacts, resumable jobs, and tool-grounded execution. [^5_1][^5_2] | Production observability, debugging, and audit trail |
| **Crayotter GRPB** | Learns from ranked edit candidates and redistributes credit across semantic editing segments. [^5_7] | Preference learning from approved/rejected edits |
| **Memories.ai system** | Long-context narrative memory, plot/dialogue/emotion/context traces, and prompt-driven cinematic editing. [^5_3][^5_4] | Multi-hour narrative understanding and non-contiguous assembly |
| **FilmGPT** | Autoregressive film-grammar model using footage-constrained decoding; no frame generation. [^5_8][^5_9] | Learned shot sequencing constrained to real source footage |
| **RefVIE / RefVideo-6M / RefVFX** | Reference-and-instruction-conditioned editing datasets/benchmarks. [^5_14][^5_15][^5_16] | Reference-video style transfer and Edit DNA research |
| **DramaAD / long-video-to-clip** | Highlight detection, opening/ending selection, and pruning for long videos. [^5_17][^5_18] | Short-form clip discovery and narrative compression |

## Revised TOP 10 technologies/repos

1. **Crayotter** — best open-source blueprint for traceable, resumable, artifact-grounded editing agents.[^5_2][^5_1]
2. **FireRed-OpenStoryline** — best open-source agent architecture for MCP tools, Agent Memory, and reusable Style Skills.[^5_19][^5_20]
3. **OpenTimelineIO** — canonical editable timeline representation.[^5_21]
4. **Memories.ai Prompt-Driven Agentic Video Editing System** — best public research direction for long-context narrative memory and story-aware editing.[^5_4][^5_3]
5. **EditDuet** — best research blueprint for Editor/Critic B-roll assembly.[^5_12]
6. **Memory-Guided B-Roll framework** — best blueprint for user-library B-roll retrieval and structured shot planning.[^5_13]
7. **Crayotter GRPB** — best public mechanism for learning from ranked candidate edits and revision feedback.[^5_7]
8. **FilmGPT** — best conceptual model for footage-constrained autoregressive timeline generation.[^5_9][^5_8]
9. **Remotion** — best practical motion-graphics/rendering layer, pending commercial-license review.[^5_22][^5_23]
10. **OpusClip ClipAnything + Vizard clip_v2** — best commercial benchmarks for multimodal discovery and versioned, controllable clipping APIs.[^5_24][^5_25][^5_26]

## Revised TOP 10 IDEOGEN ideas

1. **Make every intermediate artifact inspectable:** retrieval report, transcript, scene graph, narrative memory, candidate blueprints, tool calls, renders, and final export.[^5_1]
2. **Build an Edit Blueprint format:** intent, target duration, platform, narrative beats, selected ranges, B-roll plan, caption plan, audio plan, and constraints.
3. **Use an Editor–Critic loop:** generate candidate timelines, critique coherence/pacing/coverage/brand fit, then revise.[^5_12]
4. **Learn from relative preferences:** compare two or more candidate edits and assign credit to the semantic segments that caused the preference.[^5_7]
5. **Use footage-constrained decoding:** the timeline generator may only choose from real indexed source ranges; it cannot invent continuity.[^5_9][^5_8]
6. **Build long-context narrative memory:** retain plot, speaker intent, emotion, claims, and evidence across hours of source footage.[^5_3]
7. **Plan B-roll from the user’s own library first:** retrieve by narrative beat, shot type, timing, and visual continuity before falling back to stock/generated assets.[^5_13]
8. **Separate clip discovery from edit assembly.** Discovery finds candidate moments; assembly decides order, hooks, B-roll, captions, audio, and pacing.
9. **Version the edit model and expose controls:** model version, target duration, completeness/recall tradeoff, B-roll on/off, caption style, and hook strategy.[^5_25][^5_26]
10. **Turn every correction into training signal:** approved edit, rejected candidate, and natural-language feedback become preference data.[^5_7]

## Revised TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned moment discovery.[^5_27][^5_28][^5_24]
2. **Vizard:** strongest exposed clipping-control API, including model version, preferred length, highlights, B-roll, and webhooks.[^5_26][^5_29][^5_25]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow.[^5_30][^5_31][^5_32]
4. **Submagic:** strongest packaged short-form finishing API for captions, B-roll, music, transitions, zooms, hooks, and cleanup.[^5_33][^5_34][^5_35]
5. **FireRed-OpenStoryline:** strongest open-source agentic editing architecture with reusable creator-style Skills.[^5_20][^5_36][^5_19]

## Revised TOP 5 unsolved opportunities

1. **Traceable editing decisions.** Crayotter demonstrates the pattern, but commercial clippers generally do not expose retrieval, analysis, blueprint, tool-call, and render provenance to users.[^5_1]
2. **Preference-learned Edit DNA.** GRPB provides a learning mechanism, but no reviewed commercial product clearly learns creator-specific preferences from approved/rejected edits.[^5_7]
3. **Footage-constrained narrative assembly.** FilmGPT’s constrained decoding is conceptually ideal, but consumer products do not clearly expose non-hallucinated, source-constrained timeline generation.[^5_8][^5_9]
4. **Long-context story memory for social clips.** Memories.ai targets multi-hour narrative understanding; most clip tools still appear to operate as local highlight detectors.[^5_4][^5_3]
5. **User-library B-roll with provenance.** Memory-Guided B-Roll shows how to use a creator’s own footage, but commercial B-roll features mostly appear to rely on generic contextual stock/generated assets.[^5_34][^5_13]

<span style="display:none">[^5_37][^5_38][^5_39][^5_40][^5_41][^5_42][^5_43][^5_44][^5_45][^5_46][^5_47][^5_48][^5_49][^5_50][^5_51][^5_52][^5_53][^5_54][^5_55][^5_56][^5_57][^5_58][^5_59][^5_60][^5_61][^5_62][^5_63][^5_64]</span>

<div align="center">⁂</div>

[^5_1]: https://arxiv.org/abs/2606.07636?from=bd_signal

[^5_2]: https://github.com/idwts/Crayotter

[^5_3]: https://arxiv.org/abs/2509.16811

[^5_4]: https://www.linkedin.com/posts/fusion-fund_agenticai-videoai-generativeai-activity-7427747817307435008-tZy5

[^5_5]: https://www.linkedin.com/posts/shawn-shen-jx_an-agentic-pipeline-for-long-form-video-understanding-activity-7427398211197124609-D0XM

[^5_6]: https://whipscribe.com/video/crayotter

[^5_7]: https://arxiv.org/html/2608.02694

[^5_8]: https://www.alphaxiv.org/@shiry-ginosar

[^5_9]: https://www.alphaxiv.org/abs/2607.14645

[^5_10]: https://www.alphaxiv.org/@fabian-caba-heilbron

[^5_11]: https://arxiv.org/html/2607.14645v2

[^5_12]: https://arxiv.org/pdf/2509.10761.pdf

[^5_13]: https://arxiv.org/html/2610.01884v1

[^5_14]: https://arxiv.org/html/2608.26101v1

[^5_15]: https://arxiv.org/html/2601.07833v2

[^5_16]: https://arxiv.org/html/2603.02175v1

[^5_17]: https://arxiv.org/html/2507.02790v1

[^5_18]: https://aclanthology.org/2025.emnlp-industry.185.pdf

[^5_19]: https://fireredteam.github.io/demos/firered_openstoryline/

[^5_20]: https://github.com/BoscoCJ/OpenStoryline/blob/main/README_zh.md

[^5_21]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^5_22]: https://www.remotion.dev/docs/ai/skills

[^5_23]: https://www.remotion.dev/

[^5_24]: https://help.opus.pro/docs/article/9947095-clip-anything

[^5_25]: https://docs.vizard.ai/reference/submit

[^5_26]: https://docs.vizard.ai/docs/advanced

[^5_27]: https://help.opus.pro/docs/article/clipanything-qa-1

[^5_28]: https://www.media.io/comparison/opusclip-review.html

[^5_29]: https://valmera.io/blog/vizard-review

[^5_30]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^5_31]: https://help.descript.com/api-and-mcp/api

[^5_32]: https://www.descript.com/features

[^5_33]: https://www.submagic.co/api

[^5_34]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^5_35]: https://docs.submagic.co/api-reference/upload-project

[^5_36]: https://github.com/FireRedTeam/FireRed-OpenStoryline/blob/main/docs/source/en/guide.md

[^5_37]: https://arxiv.org/html/2606.07636v1

[^5_38]: https://arxiv.org/html/2608.12290

[^5_39]: https://arxiv.org/html/2609.12769v1

[^5_40]: https://arxiv.org/html/2411.04925

[^5_41]: https://arxiv.org/html/2504.18805v1

[^5_42]: https://github.com/topics/video-editing?l=python

[^5_43]: https://arxiv.org/html/2607.14645v1

[^5_44]: https://pith.science/paper/2509.10761

[^5_45]: https://github.com/Picrew/awesome-llm-story-generation

[^5_46]: https://lyuchenyang.github.io/

[^5_47]: https://github.com/Yu-xm/Awesome-Agentic-Gen

[^5_48]: https://arxivsignals.io/papers/2509.16811

[^5_49]: https://github.com/RUC-NLPIR/Awesome-Long-Horizon-Agents/blob/main/README.md

[^5_50]: https://thelatestinai.com/topics/agentic-video-generation

[^5_51]: https://www.ruizhe.space/publications/

[^5_52]: https://arxiv.deeppaper.ai/domain_tags/Generative%20Media

[^5_53]: https://web3.arxiv.org/list/cs.AI/recent?skip=584\&show=50

[^5_54]: https://web3.arxiv.org/list/cs.AI/recent?skip=600\&show=100

[^5_55]: https://ar5iv.labs.arxiv.org/html/2603.28366

[^5_56]: https://shawnshenjx.github.io/publication/2025-09-20-agentic-video-editing

[^5_57]: https://scholar.google.com/citations?user=Z-yFuY4AAAAJ\&hl=en

[^5_58]: https://arxiv.org/html/2610.01884

[^5_59]: https://github.com/FireRedTeam/FireRed-OpenStoryline

[^5_60]: https://github.com/42opc/firered-openstoryline

[^5_61]: https://github.com/FireRedTeam/FireRed-OpenStoryline/blob/main/README.md

[^5_62]: https://github.com/FireRedTeam/FireRed-OpenStoryline/blob/main/README_zh.md

[^5_63]: https://woaixuexisr.github.io/notes/paper/editduet-a-multi-agent-system-for-video-non-linear-editing/

[^5_64]: https://valmera.io/open-source-agentic-video-editors


---

# Continued Research: Memories VEA Is Now a Top Adoption Candidate

The strongest new implementation finding is **Memories.ai’s open-source Video Editing Agent (VEA)**: an MIT-0 licensed, conversational, tool-using editing agent for long-form media, with hosted and self-hosted paths. It is likely the most directly reusable open-source foundation found so far for IDEOGEN’s core “source footage → structured edit → social clips” workflow.[^6_1][^6_2][^6_3]

## Memories VEA: implementation details

**PUBLIC FACT**

- VEA turns raw footage into polished short-form content through natural-language conversation with a tool-using editing agent.[^6_2]
- VEA 2.1 explicitly replaces a fixed pipeline with an agent that selects and chains tools; video understanding is provided through the hosted Memories.ai Video Datalake.[^6_2]
- The agent can chain operations such as `upload_video → wait_for_operation → search_moments`, and `search_moments → get_moment`.[^6_4]
- Memories.ai exposes managed endpoints for edit, clip, and split operations, plus an open-source VEA repository.[^6_5][^6_6]
- Its search APIs support audio, video, and clip-level retrieval; clip search returns ranked clips with exact `fragmentStartTime` and `fragmentEndTime` values.[^6_7][^6_8]
- The editing-agent documentation describes natural-language clip extraction, automatic social clips from long-form content, and script extraction/repurposing.[^6_9]
- VEA is listed as **MIT-0**: free to use, modify, and redistribute, with no attribution required.[^6_3]
- The broader Memories examples repository is MIT licensed.[^6_10]

**LIKELY INFERENCE**

- VEA’s architecture separates **video understanding/indexing** from **agent orchestration/editing**, which is the right separation for IDEOGEN.
- Its `search_moments → get_moment` pattern implies a retrieval layer that returns semantic moments, followed by a media-access layer that returns exact temporal ranges.
- Because VEA depends on the hosted Memories Video Datalake for understanding, self-hosting the agent does not necessarily make the whole system self-contained.

**UNKNOWN**

- Current star count, commit frequency, and production maturity of `vea-open-source`.
- Whether the open-source agent can use a non-Memories video-understanding backend.
- Exact cost, latency, retention, and data-processing terms for the hosted Video Datalake.

**RECOMMENDATION: ADOPT architecture; PROTOTYPE integration.** MIT-0 makes the agent code unusually low-risk, but IDEOGEN should replace or abstract the hosted understanding dependency if it wants full data control.[^6_3][^6_2]

## Crayotter: confirmed architecture and license

**PUBLIC FACT**

- Crayotter is an open-source multimodal multi-agent demo system for prompt-driven long-form video editing.[^6_11]
- It has three stages: coverage-aware material preparation, artifact-grounded editing research, and tool-grounded timeline execution.[^6_11]
- It treats retrieval reports, video analyses, editing blueprints, scheduler events, tool calls, intermediate renders, and final exports as first-class artifacts.[^6_11]
- Its implementation separates **planner**, **researcher**, and **executor** responsibilities:
    - Planner derives phase goals and coverage requirements.
    - Researcher synthesizes multimodal evidence into a blueprint.
    - Executor converts blueprint entries into validated tool calls.[^6_11]
- The paper and supporting materials are CC BY 4.0; code and materials are public at `github.com/idwts/Crayotter`.[^6_12][^6_11]
- The project site describes it as a research/demo-oriented agent, with a three-stage workflow: plan, analyze, then execute.[^6_13]

**LIKELY INFERENCE**

- Crayotter’s **editing blueprint** is the key reusable concept: a structured, reviewable bridge between user intent and executable timeline operations.
- Its separation of planner/researcher/executor maps cleanly onto IDEOGEN:
    - Planner: campaign/objective/platform constraints.
    - Researcher: source understanding and candidate selection.
    - Executor: validated timeline construction and rendering.
- Its artifact-first design is more production-oriented than a simple LangChain agent loop.

**UNKNOWN**

- Repository license for the code itself; the paper is CC BY 4.0, but paper license does not automatically define code license.
- Whether its blueprint format is stable enough to adopt directly.
- Whether its retrieval/analysis stack can be swapped for IDEOGEN’s own models.

**RECOMMENDATION: ADOPT architecture; verify code license before reuse.**[^6_12][^6_13][^6_11]

## Memories search API: a concrete retrieval contract

**PUBLIC FACT**

- Memories.ai’s search API supports three retrieval modes:
    - `BY_AUDIO`: search by audio.
    - `BY_VIDEO`: search by video and return video numbers.
    - `BY_CLIP`: search by video and return exact clips.[^6_7]
- A separate key-clip API identifies and ranks highlights/hotspots within one or multiple videos, returning sorted clips with start/end times.[^6_8]
- The platform positions itself around large-scale search, summarization, multimodal understanding, contextual memory, and timeline insights.[^6_14]
- Managed endpoints power the open-source search and editing agents, including queries, clipping/editing, and screenplay extraction.[^6_15]

**LIKELY INFERENCE**

- Memories’ API contract is a useful model for IDEOGEN’s internal retrieval interface: query → ranked moments → exact temporal ranges → downstream edit planning.
- Separating audio, visual, and clip-level retrieval enables different downstream uses: transcript search, visual B-roll search, and highlight extraction.
- Millisecond-ranked retrieval across an indexed library is a prerequisite for real-time “find proof,” “find objection,” or “find product demo” workflows.

**UNKNOWN**

- Whether retrieval scores are calibrated for engagement rather than semantic relevance.
- Whether visual/audio retrieval can be combined in one hybrid query.
- Whether the API exposes confidence, entity links, or narrative-role labels.

**IDEOGEN implication:** define a first-class `MomentCandidate` object with `start`, `end`, modality scores, transcript excerpt, entities, visual tags, speaker, narrative role, and provenance.

## FilmGPT: confirmed no public code found

**PUBLIC FACT**

- FilmGPT is an autoregressive transformer for video montage that models film grammar as next-token prediction over discrete video tokens and explicit cut operations.[^6_16][^6_17]
- It does not generate new frames; it selects the next shot from supplied raw footage using footage-constrained decoding.[^6_18][^6_16]
- Its montage experiments assemble B-roll sequences from a fixed A-roll sequence using documentary footage.[^6_19]
- The arXiv record uses a nonexclusive-distribution license; the search results did not surface an official public code or dataset release.[^6_17]

**LIKELY INFERENCE**

- FilmGPT is most valuable as a **modeling idea**, not an immediately adoptable codebase.
- Its “choose next shot from available footage” formulation is exactly what IDEOGEN should implement: a constrained sequence model over real source segments.
- Movie-learned grammar may transfer imperfectly to vertical social edits, where pacing, captions, and hook density differ substantially.

**UNKNOWN**

- Official code release.
- Training-data licensing and whether the movie corpus can be used commercially.
- Whether the approach works with short-form pacing and multi-speaker UGC.

**RECOMMENDATION: STUDY.** Copy the constrained-decoding concept; do not assume code/data availability.[^6_20][^6_16][^6_17]

## Updated repo intelligence

| Repo | License | Stars / activity | Main technology | Reusable part | Commercial risk | Recommendation |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| **Memories-ai-labs/vea-open-source** | MIT-0 | U; active project with VEA 2.1 | Conversational tool-using editing agent; hosted Video Datalake dependency | Agent loop, tool chaining, clip/edit/split interface, retrieval-to-edit pattern | Very low for agent code; hosted understanding dependency needs review | **ADOPT architecture / PROTOTYPE** [^6_5][^6_2][^6_3] |
| **Memories-ai-labs/examples** | MIT | U; examples/notebooks | Jupyter notebooks for video-AI applications | Integration patterns and API usage examples | Low | **STUDY** [^6_10] |
| **idwts/Crayotter** | Code license needs verification; paper CC BY 4.0 | 197 stars; updated August 19, 2026 per third-party tracker | Planner/researcher/executor agents; artifacts; tool calls; traces | Traceable workflow, editing blueprint, resumable jobs, artifact observability | Medium until code license is verified | **ADOPT architecture / verify license** [^6_21][^6_22][^6_11] |
| **FireRed-OpenStoryline** | Apache-2.0 | ~3.5k stars; active | LangChain, MCP, Agent Memory, Style Skills | Agent middleware, tool nodes, style extraction/reuse | Low for code; audit external dependencies | **ADOPT / PROTOTYPE** [^6_23][^6_24] |
| **poseljacob/agentic-video-editor** | MIT | 498 stars | Gemini + FFmpeg agent ensemble | Brief-to-ad orchestration and FFmpeg pipeline | Low | **PROTOTYPE** [^6_25] |
| **OpenTimelineIO** | Apache-2.0 | ~2.0k stars; foundational | Timeline interchange | Canonical edit representation | Low | **ADOPT** [^6_26] |
| **Remotion** | Source-available/commercial | Very active | React programmatic video | Motion graphics/rendering | Potentially high for SaaS | **PROTOTYPE with legal review** [^6_27][^6_28] |

## Updated TOP 10 technologies/repos

1. **Memories VEA (`vea-open-source`)** — MIT-0 conversational editing agent with tool chaining and exact clip retrieval; strongest directly reusable open-source base.[^6_5][^6_2][^6_3]
2. **Crayotter** — best traceable planner/researcher/executor architecture and artifact observability.[^6_21][^6_11]
3. **FireRed-OpenStoryline** — best open-source Style Skills, Agent Memory, and MCP tool architecture.[^6_23][^6_24]
4. **OpenTimelineIO** — canonical editable timeline format.[^6_26]
5. **Crayotter GRPB** — best public method for learning from ranked candidate edits and revision feedback.[^6_29]
6. **EditDuet** — best research blueprint for Editor/Critic B-roll-over-A-roll assembly.[^6_30]
7. **Memory-Guided B-Roll framework** — best blueprint for user-library B-roll retrieval and structured shot planning.[^6_31]
8. **FilmGPT** — best conceptual model for footage-constrained autoregressive timeline decoding.[^6_16][^6_20]
9. **Remotion** — best practical motion-graphics/rendering layer, pending commercial-license review.[^6_27][^6_28]
10. **OpusClip ClipAnything + Vizard clip_v2** — best commercial benchmarks for multimodal discovery and controllable, versioned clipping APIs.[^6_32][^6_33][^6_34]

## Updated TOP 10 IDEOGEN ideas

1. **Adopt a Planner → Researcher → Executor architecture.** Planner sets goals/constraints; Researcher builds evidence and candidate moments; Executor validates and executes timeline operations.[^6_11]
2. **Make the Edit Blueprint the central product object.** It should contain objective, platform, duration, narrative beats, selected ranges, B-roll plan, captions, audio, layout, and constraints.[^6_11]
3. **Use a `MomentCandidate` retrieval contract.** Return exact start/end times plus modality scores, transcript, entities, speakers, visual tags, narrative role, and provenance.[^6_8][^6_7]
4. **Build tool chaining, not a fixed pipeline.** Allow `index → search_moments → get_moment → plan_edit → render → revise`, with each step independently testable.[^6_4][^6_2]
5. **Use MIT-0-style permissive agent code as a starting point.** VEA’s license makes it unusually safe to study and adapt, subject to dependency review.[^6_3]
6. **Persist Agent Memory across revisions.** Store user corrections, rejected candidates, approved edits, style preferences, and project-specific constraints.[^6_24][^6_23]
7. **Learn from relative edit preferences.** Compare candidate edits and assign credit to the semantic segments responsible for the preference.[^6_29]
8. **Constrain timeline generation to indexed source ranges.** Follow FilmGPT’s principle: select real footage; never fabricate continuity.[^6_20][^6_16]
9. **Make B-roll retrieval user-library-first.** Retrieve from the creator’s own indexed footage using narrative beat, shot type, timing, and visual continuity before stock/generated assets.[^6_31]
10. **Use OTIO as the canonical editable artifact.** Render MP4, export XML, and publish socially as downstream operations—not as the source of truth.[^6_35][^6_26]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^6_36][^6_37][^6_32]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^6_33][^6_34][^6_38]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow.[^6_39][^6_40][^6_41]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^6_42][^6_43][^6_44]
5. **Memories.ai:** strongest public combination of indexed multimodal retrieval, long-context narrative understanding, and an open-source editing agent.[^6_2][^6_5][^6_7][^6_8]

## Updated TOP 5 unsolved opportunities

1. **Traceable, user-inspectable edit provenance.** Crayotter proves the architecture is feasible; commercial products still generally hide retrieval, analysis, and tool-call reasoning.[^6_21][^6_11]
2. **Preference-learned creator Edit DNA.** GRPB supplies a learning mechanism, but no reviewed commercial product clearly learns from approved/rejected edits and textual feedback.[^6_29]
3. **Footage-constrained narrative assembly.** FilmGPT provides the right formulation, but consumer products do not clearly expose non-hallucinated, source-constrained timeline generation.[^6_16][^6_20]
4. **User-library B-roll with rights and provenance.** Memory-Guided B-Roll points to the right approach; commercial B-roll features mostly appear to use generic contextual stock/generated assets.[^6_43][^6_31]
5. **A single editable source of truth.** VEA, Crayotter, FireRed, and OTIO-oriented projects show the path, but most commercial clippers still deliver finished MP4s rather than fully editable professional timelines.[^6_26][^6_35][^6_2][^6_11]

<span style="display:none">[^6_45][^6_46][^6_47][^6_48][^6_49][^6_50][^6_51][^6_52][^6_53][^6_54][^6_55][^6_56][^6_57]</span>

<div align="center">⁂</div>

[^6_1]: https://docs.memories.ai/visual-agents/video-editing-agent

[^6_2]: https://github.com/Memories-ai-labs/vea-open-source

[^6_3]: https://clawhub.ai/shawnshenopeninterx/vea

[^6_4]: https://docs.memories.ai/video-agent

[^6_5]: https://docs.memories.ai/visual-agents/overview

[^6_6]: https://docs.memories.ai/home/overview

[^6_7]: https://memories.ai/docs/API/Search/Search-video/

[^6_8]: https://memories.ai/docs/v1.0/MAVI-API/Search-key-clip/

[^6_9]: https://memories.ai/llms-full.txt

[^6_10]: https://github.com/Memories-ai-labs/examples

[^6_11]: https://arxiv.org/html/2606.07636v2

[^6_12]: https://arxiv.science/abs/2608.02694

[^6_13]: https://idwts.github.io/Crayotter/

[^6_14]: https://memories.ai/

[^6_15]: https://docs.memories.ai/visual-agents/video-searching-api

[^6_16]: https://www.alphaxiv.org/abs/2607.14645

[^6_17]: https://fugumt.com/fugumt/paper_check/2607.14645v2

[^6_18]: https://www.alphaxiv.org/@fabian-caba-heilbron

[^6_19]: https://arxiv.org/html/2607.14645v2

[^6_20]: https://www.alphaxiv.org/@shiry-ginosar

[^6_21]: https://arxiv.org/abs/2606.07636?from=bd_signal

[^6_22]: https://whipscribe.com/video/crayotter

[^6_23]: https://fireredteam.github.io/demos/firered_openstoryline/

[^6_24]: https://github.com/BoscoCJ/OpenStoryline/blob/main/README_zh.md

[^6_25]: https://github.com/poseljacob/agentic-video-editor

[^6_26]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^6_27]: https://www.remotion.dev/docs/ai/skills

[^6_28]: https://www.remotion.dev/

[^6_29]: https://arxiv.org/html/2608.02694

[^6_30]: https://arxiv.org/pdf/2509.10761.pdf

[^6_31]: https://arxiv.org/html/2610.01884v1

[^6_32]: https://help.opus.pro/docs/article/9947095-clip-anything

[^6_33]: https://docs.vizard.ai/reference/submit

[^6_34]: https://docs.vizard.ai/docs/advanced

[^6_35]: https://github.com/Relo-video/SynthCut

[^6_36]: https://help.opus.pro/docs/article/clipanything-qa-1

[^6_37]: https://www.media.io/comparison/opusclip-review.html

[^6_38]: https://valmera.io/blog/vizard-review

[^6_39]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^6_40]: https://help.descript.com/api-and-mcp/api

[^6_41]: https://www.descript.com/features

[^6_42]: https://www.submagic.co/api

[^6_43]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^6_44]: https://docs.submagic.co/api-reference/upload-project

[^6_45]: https://arxiv.org/html/2509.16811v1

[^6_46]: https://memories.ai/research/agentic-video-editing

[^6_47]: https://memorilabs.ai/docs/open-source/architecture/

[^6_48]: https://docs.memories.ai/visual-intelligence/getting-started/introduction

[^6_49]: https://docs.memories.ai/visual-agents/video-searching-agent.md

[^6_50]: https://docs.memories.ai/visual-search/api-overview

[^6_51]: https://arxiv.org/html/2606.07636v1

[^6_52]: https://www.linkedin.com/posts/fusion-fund_agenticai-videoai-generativeai-activity-7427747817307435008-tZy5

[^6_53]: https://www.linkedin.com/posts/shawn-shen-jx_an-agentic-pipeline-for-long-form-video-understanding-activity-7427398211197124609-D0XM

[^6_54]: https://github.com/idwts/Crayotter

[^6_55]: https://valmera.io/open-source-agentic-video-editors

[^6_56]: https://arxiv.org/html/2607.14645v1

[^6_57]: https://arxiv.deeppaper.ai/domain_tags/Generative%20Media


---

# Continued Research: Implementation-Grade Architecture Confirmed

The deepest actionable finding is that the leading open-source systems now converge on the same architecture: **indexed multimodal retrieval → structured edit blueprint → constrained tool execution → traceable artifacts → human revision**. Memories VEA, Crayotter, and FireRed-OpenStoryline implement different parts of this stack, and together they provide a credible blueprint for IDEOGEN.[^7_1][^7_2][^7_3]

## Verified repo intelligence

| Repo | License | Stars / activity | Stack | What to reuse | Commercial risk | Recommendation |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| **Memories-ai-labs/vea-open-source** | MIT-0 | U; VEA 2.1 active | FastAPI local service; agent delegates to Memories.ai, Gemini, ElevenLabs | Agent service boundary, indexing → clip selection → assembly workflow, narration/subtitles/music orchestration | Very low for agent code; external AI-service dependencies need cost/data review | **ADOPT architecture / PROTOTYPE** [^7_4][^7_3] |
| **idwts/Crayotter** | MIT per third-party tracker; verify repo directly | ~245 stars; active 2026 | Multimodal LLM agents; three-stage workflow; artifacts/traces | Planner/Researcher/Executor split, Edit Blueprint, coverage verification, traceable tool calls | Low if MIT confirmed; audit dependencies | **ADOPT architecture / PROTOTYPE** [^7_1][^7_5] |
| **FireRed-OpenStoryline** | Apache-2.0 | ~3.4k stars, ~400 forks; last push July 31, 2026; 51 commits | MoviePy, FFmpeg, LangChain, MCP, Agent Skills, Agent Memory | Style Skills, MCP tool nodes, agent memory, conversational revision | Low for code; audit external model/API dependencies | **ADOPT / PROTOTYPE** [^7_2][^7_6][^7_7] |
| **OpenTimelineIO** | Apache-2.0 | ~2.0k stars; foundational | Timeline interchange | Canonical timeline/edit representation | Low | **ADOPT** [^7_8] |
| **poseljacob/agentic-video-editor** | MIT | 498 stars | Gemini + FFmpeg agents | Brief-to-ad agent orchestration | Low | **PROTOTYPE** [^7_9] |
| **Remotion** | Source-available/commercial | Very active | React programmatic video | Motion graphics/rendering | Potentially high for SaaS | **PROTOTYPE with legal review** [^7_10][^7_11] |

## VEA: most directly reusable agent design

**PUBLIC FACT**

- VEA is a locally run FastAPI service that indexes video content, selects clips using AI comprehension, and assembles edited videos with narration, subtitles, and background music.[^7_3]
- It delegates AI tasks to Memories.ai, Google Gemini, and ElevenLabs.[^7_3]
- Memories exposes managed `POST /video/edit`, `POST /video/clip`, and `POST /video/split` endpoints alongside the open-source agent.[^7_12]
- VEA 2.1 uses an agent that selects and chains tools rather than following a fixed pipeline.[^7_4]
- Memories’ search APIs return ranked clips with exact `fragmentStartTime` and `fragmentEndTime` values.[^7_13]

**LIKELY INFERENCE**

- VEA’s practical architecture is: local orchestration service → external understanding/search models → local/remote editing tools → assembled output.
- Its use of narration, subtitles, and background music indicates that it treats “edit” as more than cutting: it includes voice, text, and audio layers.
- The FastAPI boundary makes it straightforward to replace its external model providers with IDEOGEN’s own services.

**UNKNOWN**

- Exact repository star count and current commit cadence.
- Whether VEA can run fully offline with alternative understanding providers.
- Whether its clip-selection quality is competitive with OpusClip/Vizard on social-short benchmarks.

**IDEOGEN implication:** use VEA as a reference for the **service boundary**, but build IDEOGEN’s own retrieval, ranking, and blueprint layers rather than depending on Memories’ hosted Video Datalake.

## Crayotter: best blueprint format

**PUBLIC FACT**

- Crayotter’s planner derives phase goals and coverage requirements; its researcher synthesizes multimodal evidence into a blueprint; its executor converts blueprint entries into validated tool calls.[^7_1]
- It maintains retrieval reports, video analyses, editing blueprints, scheduler events, tool calls, intermediate renders, and final exports as first-class artifacts.[^7_1]
- It constructs a coverage-verified material pool and derives a time-grounded blueprint before execution.[^7_1]
- A third-party tracker reports about 245 stars and MIT licensing.[^7_5]

**LIKELY INFERENCE**

- “Coverage-verified material pool” likely means the system checks that required narrative elements—topics, speakers, evidence, scenes, or story beats—are represented before editing begins.
- A time-grounded blueprint means every planned edit is tied to real source timestamps, reducing hallucinated timelines.
- Artifact persistence enables post-hoc debugging: a bad clip can be traced to a retrieval miss, faulty analysis, bad blueprint decision, or failed tool execution.

**UNKNOWN**

- Exact blueprint schema.
- Whether coverage verification supports brand, legal, factual, or platform-policy constraints.
- Whether the system supports multiple simultaneous candidate blueprints.

**IDEOGEN implication:** make the Edit Blueprint a durable, versioned database object—not a prompt response.

## FireRed: best style-transfer UX

**PUBLIC FACT**

- FireRed-OpenStoryline is Apache-2.0 and provides reusable Style Skills for consistent professional storytelling.[^7_2]
- Its architecture uses an MCP server, video-processing nodes, an Agent Skills library, and Agent Memory storage.[^7_7]
- It builds on MoviePy, FFmpeg, and LangChain.[^7_7]
- It supports transparent, human-in-the-loop creation.[^7_2]
- Its roadmap includes voiceover editing, voice cloning, more effects, generative capabilities, and GPU acceleration.[^7_7]
- It had about 3.4k stars, 400 forks, 51 commits, and a last push on July 31, 2026.[^7_6][^7_7]

**LIKELY INFERENCE**

- FireRed’s Style Skills are likely natural-language editing playbooks rather than learned statistical models.
- Its MoviePy/FFmpeg base makes it easier to inspect than fully hosted systems, but may limit high-throughput rendering compared with a GPU-native pipeline.
- Its Agent Memory is positioned for iterative refinement, but its ability to learn quantitative creator preferences is unproven.

**UNKNOWN**

- Whether Style Skills can be automatically induced from an approved edit.
- Whether its editing logic extraction is reliable across creators and content types.
- Whether it supports non-contiguous narrative assembly robustly.

**IDEOGEN implication:** adopt the **Skill + Memory + MCP** model, but replace prompt-only Skills with structured, learnable Edit DNA.

## The emerging reference architecture

```text
Source ingest
  → normalize / proxy / transcribe / diarize / scene-split
  → multimodal index
      ├── transcript + speakers
      ├── visual scenes / objects / actions
      ├── audio events / music / emotion
      └── narrative beats / claims / evidence

Retrieval
  → MomentCandidates with exact start/end + modality scores + provenance

Planning
  → coverage check
  → Edit Blueprint v1..vN
      ├── hook
      ├── narrative order
      ├── pacing
      ├── B-roll plan
      ├── caption plan
      ├── audio plan
      └── layout plan

Execution
  → validated timeline tools
  → OTIO timeline
  → render targets: MP4 / XML / social publish

Feedback
  → user approval / rejection / textual revision
  → preference learning / Edit DNA update
```

This mirrors the strongest parts of Crayotter, FireRed, VEA, EditDuet, Memory-Guided B-Roll, and FilmGPT.[^7_14][^7_15][^7_16][^7_4][^7_2][^7_1]

## Updated TOP 10 technologies/repos

1. **Memories VEA** — MIT-0 agent/service boundary; best starting reference for a local editing-agent API.[^7_4][^7_3]
2. **Crayotter** — best traceable Planner/Researcher/Executor and Edit Blueprint architecture.[^7_1]
3. **FireRed-OpenStoryline** — best open-source Style Skills, Agent Memory, and MCP implementation.[^7_2][^7_7]
4. **OpenTimelineIO** — canonical editable timeline representation.[^7_8]
5. **Crayotter GRPB** — best public method for learning from ranked candidate edits and revision feedback.[^7_17]
6. **EditDuet** — best research blueprint for Editor/Critic B-roll-over-A-roll assembly.[^7_15]
7. **Memory-Guided B-Roll** — best blueprint for user-library B-roll retrieval and structured shot planning.[^7_14]
8. **FilmGPT** — best conceptual model for footage-constrained autoregressive timeline decoding.[^7_16][^7_18]
9. **Remotion** — best practical motion-graphics/rendering layer, pending commercial-license review.[^7_10][^7_11]
10. **OpusClip ClipAnything + Vizard clip_v2** — best commercial benchmarks for multimodal discovery and controllable, versioned clipping APIs.[^7_19][^7_20][^7_21]

## Updated TOP 10 IDEOGEN ideas

1. **Build a versioned `EditBlueprint` object.** Store intent, platform, duration, coverage requirements, narrative beats, selected ranges, B-roll, captions, audio, layout, constraints, and confidence.
2. **Implement coverage verification before rendering.** Require that the blueprint contains the necessary hook, evidence, story progression, and CTA before spending render compute.[^7_1]
3. **Use a Planner/Researcher/Executor separation.** Keep intent planning, evidence synthesis, and timeline execution independently testable.[^7_1]
4. **Return exact, provenance-tagged moment candidates.** Every candidate needs timestamps, modality scores, transcript, entities, speakers, and source lineage.[^7_22][^7_13]
5. **Persist all artifacts.** Retrieval reports, analyses, blueprints, tool calls, intermediate renders, and exports should be queryable for debugging and learning.[^7_1]
6. **Make every agent action a validated tool call.** Do not let an LLM directly mutate a timeline; require schema-validated operations.[^7_2][^7_1]
7. **Use user-library B-roll first.** Retrieve from the creator’s indexed footage using narrative beat, shot type, timing, and visual continuity before stock/generated assets.[^7_14]
8. **Learn from relative preferences.** Compare candidate edits and assign credit to the semantic segments responsible for approval or rejection.[^7_17]
9. **Constrain generation to real source ranges.** Follow FilmGPT’s footage-constrained decoding principle to prevent fabricated continuity.[^7_18][^7_16]
10. **Make OTIO the canonical editable artifact.** MP4, XML, and social publishing are downstream render/publish targets.[^7_23][^7_8]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^7_24][^7_25][^7_19]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^7_20][^7_21][^7_26]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow.[^7_27][^7_28][^7_29]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^7_30][^7_31][^7_32]
5. **Memories.ai:** strongest public combination of indexed multimodal retrieval, long-context narrative understanding, and an open-source editing agent.[^7_33][^7_13][^7_22][^7_4]

## Updated TOP 5 unsolved opportunities

1. **Traceable edit provenance in commercial products.** Crayotter proves artifact-level traceability is feasible; commercial clippers generally hide retrieval, analysis, and tool-call reasoning.[^7_34][^7_1]
2. **Learned creator Edit DNA.** FireRed has prompt-based Style Skills; GRPB provides a learning mechanism; no reviewed commercial product clearly combines both into a creator-specific learned editing model.[^7_17][^7_2]
3. **Coverage-verified non-contiguous assembly.** Crayotter’s coverage verification and FilmGPT’s constrained decoding point to the solution, but consumer products do not clearly expose it.[^7_16][^7_18][^7_1]
4. **User-library B-roll with rights and provenance.** Memory-Guided B-Roll shows the right approach; commercial B-roll features mostly appear to use generic contextual stock/generated assets.[^7_31][^7_14]
5. **Editable AI timelines as the default deliverable.** VEA, Crayotter, FireRed, and OTIO-oriented projects show the path, but most commercial clippers still deliver finished MP4s rather than fully editable professional timelines.[^7_35][^7_8][^7_23][^7_4]

<span style="display:none">[^7_36][^7_37][^7_38][^7_39][^7_40][^7_41][^7_42][^7_43][^7_44][^7_45][^7_46][^7_47][^7_48][^7_49][^7_50][^7_51][^7_52][^7_53][^7_54][^7_55][^7_56]</span>

<div align="center">⁂</div>

[^7_1]: https://arxiv.org/html/2606.07636

[^7_2]: https://github.com/fireredteam/firered-openstoryline

[^7_3]: https://clawskills.sh/skills/shawnshenopeninterx-vea

[^7_4]: https://github.com/Memories-ai-labs/vea-open-source

[^7_5]: https://github.com/tentenco/awesome-video-agent-skills

[^7_6]: https://gittrend.io/repo/FireRedTeam/FireRed-OpenStoryline

[^7_7]: https://opendeer.net/en/repo/fireredteam/firered-openstoryline

[^7_8]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^7_9]: https://github.com/poseljacob/agentic-video-editor

[^7_10]: https://www.remotion.dev/docs/ai/skills

[^7_11]: https://www.remotion.dev/

[^7_12]: https://docs.memories.ai/visual-agents/overview.md

[^7_13]: https://memories.ai/docs/v1.0/MAVI-API/Search-key-clip/

[^7_14]: https://arxiv.org/html/2610.01884v1

[^7_15]: https://arxiv.org/pdf/2509.10761.pdf

[^7_16]: https://www.alphaxiv.org/@shiry-ginosar

[^7_17]: https://arxiv.org/html/2608.02694

[^7_18]: https://www.alphaxiv.org/abs/2607.14645

[^7_19]: https://help.opus.pro/docs/article/9947095-clip-anything

[^7_20]: https://docs.vizard.ai/reference/submit

[^7_21]: https://docs.vizard.ai/docs/advanced

[^7_22]: https://memories.ai/docs/API/Search/Search-video/

[^7_23]: https://github.com/Relo-video/SynthCut

[^7_24]: https://help.opus.pro/docs/article/clipanything-qa-1

[^7_25]: https://www.media.io/comparison/opusclip-review.html

[^7_26]: https://valmera.io/blog/vizard-review

[^7_27]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^7_28]: https://help.descript.com/api-and-mcp/api

[^7_29]: https://www.descript.com/features

[^7_30]: https://www.submagic.co/api

[^7_31]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^7_32]: https://docs.submagic.co/api-reference/upload-project

[^7_33]: https://docs.memories.ai/visual-agents/overview

[^7_34]: https://arxiv.org/abs/2606.07636?from=bd_signal

[^7_35]: https://arxiv.org/html/2606.07636v2

[^7_36]: https://browseawesome.com/repos/?page=2\&topic=skills

[^7_37]: https://github.com/FireRedTeam/FireRed-OpenStoryline/activity

[^7_38]: https://docs.memories.ai/visual-agents/video-editing-agent

[^7_39]: https://clawhub.ai/shawnshenopeninterx/vea

[^7_40]: https://github.com/vzxxbacq/OpenStoryline

[^7_41]: https://followagents.com/en/agents/firered-openstoryline

[^7_42]: https://github.com/42opc/firered-openstoryline

[^7_43]: https://github.com/Kotoko1009/OpenStoryline

[^7_44]: https://dev.co/ai/mcp/firered-openstoryline

[^7_45]: https://github.com/FireRedTeam/FireRed-OpenStoryline/blob/main/docs/source/en/guide.md

[^7_46]: https://docs.memories.ai/home/overview

[^7_47]: https://github.com/orgs/FireRedTeam/repositories

[^7_48]: https://github.com/idwts/Crayotter

[^7_49]: https://github.com/Memories-ai-labs/examples

[^7_50]: https://github.com/FireRedTeam

[^7_51]: https://arxiv.org/html/2606.07636v1

[^7_52]: https://memories.ai/

[^7_53]: https://idwts.github.io/Crayotter/

[^7_54]: https://docs.memories.ai/video-agent

[^7_55]: https://arxiv.science/abs/2608.02694

[^7_56]: https://docs.memories.ai/visual-agents/video-searching-api


---

# Expanded Directory, Benchmark, and Publication Scan

This pass found three major additions: **OpenMontage** (very large but AGPL-3.0), **VideoDB Director** (MIT, production-oriented agent framework), and **Timeline-Bench** (the first clearly relevant benchmark for “raw production material → finished video” agent evaluation). These should reshape IDEOGEN’s build/buy/study decisions.[^8_1][^8_2][^8_3]

## Major new repos

### OpenMontage

**PUBLIC FACT**

- OpenMontage is an agentic video-production system with 12 production pipelines, 100+ tools, and 700+ agent-skill/production-knowledge files in the canonical repository.[^8_4]
- It targets coding agents such as Claude Code, Cursor, Copilot, Windsurf, and Codex; the agent handles research, scripting, asset generation, editing, and final composition.[^8_5][^8_6]
- Pipelines include explainers, talking heads, screen demos, cinematic trailers, animations, podcasts, localization, and documentary montages.[^8_6]
- Tools span video generation, image creation, TTS, music, audio mixing, subtitles, enhancement, and analysis.[^8_7][^8_5]
- The canonical repository is **GNU AGPLv3**.[^8_4]
- A third-party review reports approximately 67,140 stars, 2,895 stars gained in seven days, last commit October 3, 2026, and 113 open issues; treat this as a rapidly changing snapshot.[^8_8]

**LIKELY INFERENCE**

- OpenMontage is primarily a **generation/production orchestration system**, not a source-footage-to-social-clip editing engine.
- Its value is its taxonomy: pipelines, tools, skills, and production knowledge files provide a broad checklist of capabilities IDEOGEN may need.
- Its AGPL license makes direct code reuse in a closed SaaS legally unattractive.

**UNKNOWN**

- Whether its 500–700+ “skills” are independently useful or heavily overlapping prompt packs.
- Whether it supports source-to-final-edit learning or creator-style extraction.
- Real quality, reliability, and cost at production scale.

**RECOMMENDATION: STUDY; do not adopt code into proprietary SaaS.**[^8_1][^8_8][^8_4]

### VideoDB Director

**PUBLIC FACT**

- Director is an MIT-licensed, open-source framework for building video agents that reason across search, editing, compilation, and generation.[^8_2][^8_9][^8_10]
- It has 20+ prebuilt agents, including upload, summary, search, web search, dubbing, branding, dynamic editing, clipping, chapters, and publishing.[^8_11][^8_2]
- Its engine orchestrates upload, scene-detection, clipping, and sharing agents.[^8_9][^8_12]
- It is built on VideoDB’s server-side “video-as-data” infrastructure; the backend and frontend are open source and customizable under MIT.[^8_2]
- VideoDB reports 1.4k+ stars for Director and describes server-side workflows for ingest, understanding, search, edit, and stream.[^8_13][^8_14]
- Director provides a Python agent framework, REST backend, Node/React frontend, and typed content outputs.[^8_10]

**LIKELY INFERENCE**

- Director is the best **infrastructure-first** open-source candidate: it is less about a single editing model and more about composing reliable video workflows.
- Its agent taxonomy maps closely to IDEOGEN’s required services: ingest, index, search, clip, edit, brand, publish.
- Because it is server-side and VideoDB-backed, it may reduce local-media operational burden but creates platform/data-residency dependency.

**UNKNOWN**

- Whether Director can be fully self-hosted without VideoDB cloud services.
- Whether its clipping agent supports non-contiguous narrative assembly.
- Whether it exposes editable OTIO/XML timelines or only VideoDB-native assets.

**RECOMMENDATION: ADOPT architecture / PROTOTYPE.** MIT permits commercial use; audit the VideoDB backend dependency and data-processing terms.[^8_10][^8_2]

## Major new benchmarks and datasets

### Timeline-Bench

**PUBLIC FACT**

- Timeline-Bench contains 56 realistic video-editing tasks in which an agent must turn raw production material into a finished video.[^8_3][^8_15]
- It releases task briefs, tests, oracle solutions, a verifier, frozen constants, reference-edit panel scores, per-run outcomes, and a reproducible evaluation script.[^8_3]
- Code, task definitions, rubrics, frozen constants, and Timeline-Bench 1.0 results are Apache-2.0.[^8_3]
- Source media are restricted to approved research teams; users may not redistribute inputs/outputs/frames/clips, train generative models on them, train or tune on the benchmark, or identify/profile/imitate people shown.[^8_3]

**LIKELY INFERENCE**

- This is currently the most relevant public evaluation target for IDEOGEN’s core claim: **raw footage → finished edit**.
- Its separation of briefs, tests, verifier, and reference-edit scores is a strong template for IDEOGEN’s internal regression suite.
- Its restrictions mean it is useful for evaluation methodology, not for training a commercial model.

**UNKNOWN**

- Whether its 56 tasks include short-form social clipping.
- Whether its rubrics measure retention-oriented qualities such as hook strength or platform fit.
- Whether approved research access is available to a commercial team.

**RECOMMENDATION: ADOPT evaluation methodology; use only under its access terms.**[^8_3]

### Agent-based Video Trimming

**PUBLIC FACT**

- The paper defines Video Trimming as detecting wasted footage, selecting valuable segments, and composing them into a final video with a coherent story.[^8_16]
- It explicitly treats trimming as more than selecting highlights: it requires coherent final-video composition.[^8_16]

**LIKELY INFERENCE**

- This is a direct academic formulation of IDEOGEN’s problem: not “find clips,” but **remove waste and compose a coherent result**.
- Its task definition supports a two-stage model: negative-space detection (dead air, repetition, bad takes) plus positive-space narrative assembly.

**UNKNOWN**

- Dataset/code availability and license.
- Whether it handles multi-speaker, multi-camera, or branded social content.

**RECOMMENDATION: STUDY.**[^8_16]

### VideoEdit / VideoAgent

**PUBLIC FACT**

- The All-in-One Video Understanding and Editing framework evaluates retrieval on Shot2Story and introduces a VideoEdit benchmark with 2,000 creation instructions spanning visual and audio editing requirements.[^8_17]
- It uses human-aligned judge evaluation across diverse video scenarios.[^8_17]

**LIKELY INFERENCE**

- This provides a useful instruction-following evaluation layer: “make a recap,” “add emphasis,” “change pacing,” or similar natural-language production requests.
- Its 2,000-instruction benchmark could inform IDEOGEN’s internal agent-evaluation suite.

**UNKNOWN**

- License and availability of the VideoEdit dataset.
- Whether instructions cover social-short-specific constraints.

**RECOMMENDATION: STUDY.**[^8_17]

### VEFX-Bench

**PUBLIC FACT**

- VEFX-Bench provides 5,049 human-annotated video-editing/VFX examples across 9 major categories and 32 subcategories.[^8_18]
- Each example is labeled on instruction following, rendering quality, and edit exclusivity.[^8_18]

**LIKELY INFERENCE**

- Its three-axis evaluation is useful beyond VFX: IDEOGEN should separately measure instruction compliance, output quality, and whether the edit actually changed the intended element.
- “Edit exclusivity” is particularly relevant: an edit should affect the requested element without damaging unrelated content.

**UNKNOWN**

- Whether it includes timeline-level edits rather than visual-effect edits.
- Commercial-use terms.

**RECOMMENDATION: STUDY.**[^8_18]

### VideoArgus

**PUBLIC FACT**

- VideoArgus generates output-blind, sample-specific rubrics, then reuses them to evaluate candidate videos.[^8_19]
- Its rubrics define criteria, scoring rules, failure modes, and evidence plans; VLM QA and visual tools produce evidence-grounded scores, rationales, and diagnostic reports.[^8_19]
- VideoArgus-Bench contains 1,026 curated instances built from 653 images and 416 videos; code and data are released.[^8_19]
- On a 1,260-video human-alignment set, it reports stronger correlation with human judgments than benchmark-specific evaluators.[^8_19]

**LIKELY INFERENCE**

- This is a strong template for IDEOGEN’s **Critic agent**: generate task-specific rubrics, collect evidence, explain failures, and score candidates consistently.
- Its output-blind rubric design reduces the risk of the evaluator simply favoring its own generation.

**UNKNOWN**

- Whether it evaluates timeline edits or primarily generated/visual edits.
- Compute cost of rubric generation and VLM QA.

**RECOMMENDATION: STUDY / PROTOTYPE evaluation layer.**[^8_19]

## Updated repo directory

| Repo | License | Scale / activity | Role | Reusable part | Commercial risk | Recommendation |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| **OpenMontage** | AGPL-3.0 | ~67k stars reported; very active | Broad agentic production system | Pipeline taxonomy, tool/skill taxonomy, production checklists | **High**: strong copyleft | **STUDY** [^8_1][^8_8][^8_4] |
| **VideoDB Director** | MIT | 1.4k+ stars; active | Video-agent infrastructure | Agent orchestration, search/clip/edit/brand/publish agents, typed outputs | Low framework license; VideoDB backend dependency | **ADOPT architecture / PROTOTYPE** [^8_2][^8_13][^8_10] |
| **Memories VEA** | MIT-0 | Active; VEA 2.1 | Conversational editing agent | Tool chaining, clip/edit/split interface, local FastAPI service | Low agent-code risk; hosted understanding dependency | **ADOPT architecture / PROTOTYPE** [^8_20][^8_21][^8_22] |
| **FireRed-OpenStoryline** | Apache-2.0 | ~3.4k stars; active | Style-driven editing agent | Style Skills, Agent Memory, MCP tools | Low code risk; audit dependencies | **ADOPT / PROTOTYPE** [^8_23][^8_24][^8_25] |
| **Crayotter** | MIT per tracker; verify repo | ~245 stars; active | Traceable long-form editing agents | Planner/Researcher/Executor, Edit Blueprint, artifacts | Low if MIT confirmed | **ADOPT architecture / PROTOTYPE** [^8_26][^8_27] |
| **KyaniteLabs/kinocut** | U | 118 stars | Guardrailed editing MCP | FFmpeg trim, captions, repurposing, quality gates | Audit license | **STUDY** [^8_28] |
| **Monet-AI-Editor/Monet** | U | 112 stars | Coding-agent-native editor | Timeline + MCP + Remotion integration | Audit license and Remotion terms | **STUDY** [^8_28] |
| **video-db/skills** | U | 128 stars | Server-side agent workflows | Ingest, understand, search, edit, stream workflows | Audit license | **STUDY** [^8_29] |
| **mikechambers/adb-mcp** | U | U | Adobe MCP reference | Premiere/Photoshop MCP interface pattern | Audit Adobe terms | **STUDY** [^8_30] |
| **ayushozha/AdobePremiereProMCP** | U | U | Premiere MCP | 1,000+ Premiere tools across timeline/color/audio/effects/export | Audit Adobe terms | **STUDY** [^8_30] |
| **lordhoell/davinci-resolve-mcp** | U | U | Resolve MCP | 440+ Resolve tools for editing/color/rendering | Audit Resolve API and repo license | **STUDY** [^8_30] |
| **wizenheimer/vibestudio** | U | U | Headless FFmpeg MCP | Agent-driven FFmpeg editing pipeline | Audit license | **STUDY** [^8_30] |

## Updated publication map

| Publication / benchmark | Core contribution | IDEOGEN application | License / access |
| :-- | :-- | :-- | :-- |
| **Timeline-Bench** | 56 raw-footage-to-final-cut agent tasks, verifier, rubrics, and reproducible results. [^8_3] | Best external regression/evaluation blueprint | Apache-2.0 code/tasks; restricted media access. [^8_3] |
| **Agent-based Video Trimming** | Defines trimming as wasted-footage detection + valuable-segment selection + coherent composition. [^8_16] | Core problem formulation for IDEOGEN | Unknown |
| **EditDuet** | Editor/Critic agents assemble B-roll over A-roll. [^8_31] | B-roll planning and revision loop | Research; audit code/data |
| **Memory-Guided B-Roll** | Retrieves/assembles real user-library clips using narrative beats and shot types. [^8_32] | User-library B-roll engine | Research; audit code/data |
| **Crayotter / GRPB** | Traceable multi-agent workflow; preference learning from ranked edits. [^8_33][^8_34] | Traceability and preference learning | Paper CC BY 4.0; code license verify. [^8_35][^8_36] |
| **Memories agentic editing** | Long-context narrative memory and prompt-driven cinematic editing. [^8_37][^8_38] | Multi-hour story understanding | Paper CC BY 4.0; VEA MIT-0. [^8_38][^8_22] |
| **FilmGPT** | Footage-constrained autoregressive shot sequencing; no frame generation. [^8_39][^8_40] | Constrained timeline generation | Nonexclusive arXiv distribution; no public code found. [^8_41] |
| **VEFX-Bench** | 5,049 annotated editing/VFX examples across 9 categories and 32 subcategories. [^8_18] | Instruction-following and edit-exclusivity evaluation | Unknown |
| **VideoArgus** | Rubric-grounded, evidence-based video evaluation. [^8_19] | Critic-agent rubrics and diagnostics | Code/data released; audit terms. [^8_19] |
| **RefVIE / RefVideo-6M / RefVFX** | Reference-and-instruction-conditioned editing datasets/benchmarks. [^8_42][^8_43][^8_44] | Reference-video Edit DNA research | Research licenses vary |

## Revised TOP 10 technologies/repos

1. **VideoDB Director** — MIT, production-oriented agent framework with search/edit/brand/publish agents; strongest infrastructure candidate.[^8_13][^8_2][^8_10]
2. **Memories VEA** — MIT-0 conversational editing agent with tool chaining and exact clip retrieval.[^8_20][^8_21][^8_22]
3. **Crayotter** — best traceable Planner/Researcher/Executor and Edit Blueprint architecture.[^8_26]
4. **FireRed-OpenStoryline** — best Style Skills, Agent Memory, and MCP implementation.[^8_23][^8_25]
5. **OpenTimelineIO** — canonical editable timeline representation.[^8_45]
6. **Timeline-Bench** — best external evaluation methodology for raw-footage-to-final-cut agents.[^8_3]
7. **Crayotter GRPB** — best public method for learning from ranked candidate edits and revision feedback.[^8_34]
8. **EditDuet** — best research blueprint for Editor/Critic B-roll assembly.[^8_31]
9. **Memory-Guided B-Roll** — best blueprint for user-library B-roll retrieval and structured shot planning.[^8_32]
10. **FilmGPT** — best conceptual model for footage-constrained autoregressive timeline decoding.[^8_39][^8_40]

## Revised TOP 10 IDEOGEN ideas

1. **Use a Director-style agent graph.** Compose ingest, index, search, clip, edit, brand, and publish agents rather than building one monolithic model.[^8_11][^8_2]
2. **Make the Edit Blueprint a durable database artifact.** Include coverage requirements, narrative beats, selected ranges, B-roll, captions, audio, layout, and constraints.[^8_26]
3. **Implement coverage verification before render.** Do not render until the blueprint proves it contains the required hook, evidence, progression, and CTA.[^8_26]
4. **Use exact-time retrieval candidates.** Every candidate needs start/end, modality scores, transcript, entities, speakers, visual tags, narrative role, and provenance.[^8_46][^8_47]
5. **Persist full agent traces.** Store retrieval reports, analyses, blueprints, tool calls, intermediate renders, and exports for debugging and training.[^8_26]
6. **Use rubric-grounded critique.** Generate task-specific rubrics, collect evidence, identify failure modes, and explain scores—following VideoArgus.[^8_19]
7. **Evaluate against Timeline-Bench-style tasks.** Build an internal benchmark of raw-footage-to-final-cut tasks with frozen briefs, verifiers, and human-scored references.[^8_3]
8. **Learn from relative preferences.** Compare candidate edits and assign credit to semantic segments responsible for approval or rejection.[^8_34]
9. **Constrain timeline generation to indexed source ranges.** Adopt FilmGPT’s footage-constrained decoding principle.[^8_40][^8_39]
10. **Use user-library B-roll first.** Retrieve from the creator’s own indexed footage before stock/generated assets.[^8_32]

## Revised TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^8_48][^8_49][^8_50]
2. **Vizard:** strongest exposed clipping-control API, including model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^8_51][^8_52][^8_53]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow.[^8_54][^8_55][^8_56]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^8_57][^8_58][^8_59]
5. **Memories.ai:** strongest public combination of indexed multimodal retrieval, long-context narrative understanding, and an open-source editing agent.[^8_21][^8_47][^8_20][^8_46]

## Revised TOP 5 unsolved opportunities

1. **Traceable edit provenance.** Crayotter proves artifact-level traceability is feasible; commercial clippers generally do not expose retrieval, analysis, blueprint, tool-call, and render provenance.[^8_33][^8_26]
2. **Preference-learned Edit DNA.** GRPB provides a learning mechanism, but no reviewed commercial product clearly learns creator-specific preferences from approved/rejected edits and textual feedback.[^8_34]
3. **Coverage-verified non-contiguous assembly.** Crayotter’s coverage verification and FilmGPT’s constrained decoding point to the solution, but consumer products do not clearly expose it.[^8_39][^8_40][^8_26]
4. **User-library B-roll with rights and provenance.** Memory-Guided B-Roll shows the right approach; commercial B-roll features mostly appear to use generic contextual stock/generated assets.[^8_58][^8_32]
5. **Editable AI timelines as the default deliverable.** VEA, Director, Crayotter, FireRed, and OTIO-oriented projects show the path, but most commercial clippers still deliver finished MP4s rather than fully editable professional timelines.[^8_60][^8_21][^8_45][^8_2]

<span style="display:none">[^8_61][^8_62][^8_63][^8_64][^8_65][^8_66][^8_67][^8_68][^8_69][^8_70][^8_71][^8_72][^8_73][^8_74][^8_75][^8_76][^8_77][^8_78][^8_79]</span>

<div align="center">⁂</div>

[^8_1]: https://github.com/Supersynergy/awesome-ai-video-editing

[^8_2]: https://docs.videodb.io/pages/build-with-agents/director

[^8_3]: https://arxiv.org/html/2609.35143v1

[^8_4]: https://github.com/calesthio/OpenMontage

[^8_5]: https://github.com/gskfilmmaker/openmontage

[^8_6]: https://github.com/UmeshOnAI/OpenMontage-Agentic-Video-Production-System

[^8_7]: https://github.com/Ardynai/openmontage

[^8_8]: https://andrew.ooo/posts/openmontage-agentic-video-production-system-review/

[^8_9]: https://github.com/video-db/director

[^8_10]: https://dev.co/ai/rag/director

[^8_11]: https://docs.director.videodb.io/

[^8_12]: https://docs.director.videodb.io/concepts/overview.html

[^8_13]: https://github.com/video-db/

[^8_14]: https://www.linkedin.com/posts/videodb_we-open-sourced-director-about-an-year-ago-activity-7451932449569157120-FNrF

[^8_15]: https://arxiv.org/pdf/2609.35143v1.pdf

[^8_16]: https://arxiv.org/html/2412.09513

[^8_17]: https://arxiv.org/html/2606.23327v1

[^8_18]: https://www.alphaxiv.org/abs/2604.16272v1

[^8_19]: https://arxiv.deeppaper.ai/papers/2608.05485v1

[^8_20]: https://docs.memories.ai/visual-agents/overview

[^8_21]: https://github.com/Memories-ai-labs/vea-open-source

[^8_22]: https://clawhub.ai/shawnshenopeninterx/vea

[^8_23]: https://github.com/fireredteam/firered-openstoryline

[^8_24]: https://gittrend.io/repo/FireRedTeam/FireRed-OpenStoryline

[^8_25]: https://opendeer.net/en/repo/fireredteam/firered-openstoryline

[^8_26]: https://arxiv.org/html/2606.07636

[^8_27]: https://github.com/tentenco/awesome-video-agent-skills

[^8_28]: https://university.tenten.co/t/seedance-2-5-github-2026-ai/2563

[^8_29]: https://github.com/zhuyansen/awesome-claude-video-skills

[^8_30]: https://github.com/PhiloLabs/awesome-video-agents

[^8_31]: https://arxiv.org/pdf/2509.10761.pdf

[^8_32]: https://arxiv.org/html/2610.01884v1

[^8_33]: https://arxiv.org/abs/2606.07636?from=bd_signal

[^8_34]: https://arxiv.org/html/2608.02694

[^8_35]: https://arxiv.org/html/2606.07636v2

[^8_36]: https://arxiv.science/abs/2608.02694

[^8_37]: https://arxiv.org/abs/2509.16811

[^8_38]: https://arxiv.org/html/2509.16811v1

[^8_39]: https://www.alphaxiv.org/@shiry-ginosar

[^8_40]: https://www.alphaxiv.org/abs/2607.14645

[^8_41]: https://fugumt.com/fugumt/paper_check/2607.14645v2

[^8_42]: https://arxiv.org/html/2608.26101v1

[^8_43]: https://arxiv.org/html/2601.07833v2

[^8_44]: https://arxiv.org/html/2603.02175v1

[^8_45]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^8_46]: https://memories.ai/docs/API/Search/Search-video/

[^8_47]: https://memories.ai/docs/v1.0/MAVI-API/Search-key-clip/

[^8_48]: https://help.opus.pro/docs/article/9947095-clip-anything

[^8_49]: https://help.opus.pro/docs/article/clipanything-qa-1

[^8_50]: https://www.media.io/comparison/opusclip-review.html

[^8_51]: https://docs.vizard.ai/reference/submit

[^8_52]: https://docs.vizard.ai/docs/advanced

[^8_53]: https://valmera.io/blog/vizard-review

[^8_54]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^8_55]: https://help.descript.com/api-and-mcp/api

[^8_56]: https://www.descript.com/features

[^8_57]: https://www.submagic.co/api

[^8_58]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^8_59]: https://docs.submagic.co/api-reference/upload-project

[^8_60]: https://github.com/Relo-video/SynthCut

[^8_61]: https://arxiv.org/html/2610.11037

[^8_62]: https://arxiv.org/html/2610.11770

[^8_63]: https://arxiv.org/html/2608.17559

[^8_64]: https://github.com/ABO3SKRALMASAOODI/awesome-ai-video-editing

[^8_65]: https://university.tenten.co/t/seedance-2-5-director-video-editing-skills-2026-8-github/2561

[^8_66]: https://github.com/gavinerasmus/openmontage

[^8_67]: https://github.com/devexsolutions/openmontage

[^8_68]: https://github.com/zzragida/openmontage

[^8_69]: https://github.com/lintsinghua/openmontage

[^8_70]: https://github.com/onlinedigitalproject/openmontage

[^8_71]: https://github.com/kaeltrn/openmontage

[^8_72]: https://x.com/open_montage

[^8_73]: https://newgoosefactory.github.io/GooseDesigns/days/2026-06-22/01-OpenMontage.html

[^8_74]: https://docs.videodb.io/pages/build-with-agents/director/setup-director

[^8_75]: https://docs.videodb.io/pages/build-with-agents/director/create-custom-agent

[^8_76]: https://docs.videodb.io/welcome-to-videodb-docs-1

[^8_77]: https://github.com/video-db

[^8_78]: https://github.com/video-db/Director/releases

[^8_79]: https://docs.director.videodb.io/server/api.html


---

# Final Expansion: Production Architecture, Evaluation, and Cost Control

The strongest new conclusion is that **OpenMontage is not a clipper—it is an agent-orchestration operating system for video production.** Its YAML pipeline manifests, Markdown director skills, Python tools, checkpoints, review gates, and budget governance are highly relevant design patterns for IDEOGEN, even though its AGPL-3.0 license blocks direct reuse in a closed SaaS.[^9_1][^9_2][^9_3]

## OpenMontage: deepest workflow blueprint

**PUBLIC FACT**

- OpenMontage’s canonical repository contains 12 production pipelines, 100+ tools, and 700+ agent-skill/production-knowledge files.[^9_4][^9_1]
- Python provides only tools and persistence; orchestration, creative decisions, review, and stage transitions live in YAML manifests and Markdown skills followed by the coding agent.[^9_1]
- Its production flow is: research → proposal → script → scene plan → assets → edit → compose.[^9_5]
- Each pipeline stage has a YAML manifest and a Markdown “director skill”; the agent reads the manifest, follows the skill, calls Python tools, self-reviews, checkpoints state, and asks a human for approval.[^9_2][^9_1]
- Its tool registry tracks what tools exist, their runtime status, cost, fallbacks, and related skills.[^9_6][^9_1]
- Its reviewer protocol requires reviews to be accurate, complete, and constructive; critical findings must include a proposed fix or are downgraded to investigations.[^9_7]
- It includes budget governance: cost estimation before execution, a default \$10 cap, a \$0.50 approval threshold per action, and a decision log for provider choices.[^9_3]
- Third-party coverage reports roughly 34.5k–67k stars depending on date; the canonical repo is AGPL-3.0.[^9_8][^9_9][^9_10]

**LIKELY INFERENCE**

- OpenMontage’s most transferable idea is **declarative production pipelines**: a machine-readable workflow contract separate from the agent that executes it.
- Its “director skill” pattern is more maintainable than a giant system prompt: each stage has scoped instructions, tools, review criteria, and approval rules.
- Its budget/decision logs solve a real SaaS problem: unpredictable model/API spend and unexplainable provider choices.

**UNKNOWN**

- Whether its pipelines reliably produce high-quality social clips from real source footage.
- Whether its review gates are robust enough for non-technical users.
- Whether its skills encode measurable editing quality or mostly production conventions.

**RECOMMENDATION: STUDY deeply; do not adopt code into proprietary SaaS due to AGPL-3.0.**[^9_9][^9_3][^9_1]

## VideoDB Director: best MIT production framework

**PUBLIC FACT**

- Director is MIT-licensed and has approximately 1.5k GitHub stars; it has appeared on GitTrend daily trending lists 25 times since July 4, 2026.[^9_11][^9_12]
- It has 20+ prebuilt agents for search, summaries, clips, subtitles, translation, dubbing, voice cloning/replacement, profanity censoring, audio/image/video generation, text-to-movie, web search, Slack, and Composio integrations.[^9_12]
- Its architecture has a backend reasoning engine, chat UI, video player, and dynamic agent orchestration.[^9_13]
- Core concepts include `ReasoningEngine`, `BaseAgent`, `Tool`, `Session`, and `VideoDB`; agents implement a `run()` method, use tools, and return an `AgentResponse`.[^9_14]
- The engine orchestrates upload, scene detection, clipping, and sharing agents.[^9_13][^9_14]
- Its indexing supports shot-based scene detection based on visual differences between frames.[^9_15]
- Its MCP interface exposes a `call_director` tool that can upload/index/summarize/dub/transcribe, edit or combine multiple videos/audio files, and generate prompt-targeted clips.[^9_16][^9_17]
- VideoDB’s platform model separates ingestion, understanding, and an agent runtime with loops, tool calls, webhooks, harness, and observability.[^9_18][^9_19]

**LIKELY INFERENCE**

- Director is the best **MIT-licensed scaffold** for a multi-agent IDEOGEN backend: it already separates reasoning, specialized agents, reusable tools, sessions, and media infrastructure.
- Its `PromptClipAgent` suggests prompt-to-clip generation is a first-class workflow, while dynamic editing and branding agents suggest post-clip finishing is also supported.
- Its dependence on VideoDB cloud infrastructure is the main strategic constraint: the agent framework is open, but the media-understanding backend may not be fully self-hostable.

**UNKNOWN**

- Whether Director can run entirely against a self-hosted media/index backend.
- Whether its clipping agent supports non-contiguous source ranges.
- Whether it exports OTIO/XML or only VideoDB-native editable assets.

**RECOMMENDATION: ADOPT architecture / PROTOTYPE.**[^9_11][^9_14][^9_13]

## Timeline-Bench: best evaluation blueprint

**PUBLIC FACT**

- Timeline-Bench 1.0 contains 56 real editing jobs across four collections: EditStock11, Cinestudy15, UGC15, and Commercial15.[^9_20][^9_21]
- The full benchmark contains 5,003 files and 672.7 GB of media, with 1:22:26:22 total sequence duration at 24 fps.[^9_20]
- Each task is a Harbor 0.23 task with one `solve` step; the repository includes 56 task directories, a Harbor dataset manifest, and a dataset card.[^9_22]
- It releases task briefs, tests, oracle solutions, a verifier, frozen constants, reference-edit panel scores, per-run outcomes, and a reproducible evaluation script.[^9_23]
- Code, task definitions, rubrics, frozen constants, and Timeline-Bench 1.0 results are Apache-2.0.[^9_24][^9_23]
- Source media access is restricted: users may not redistribute inputs/outputs/frames/clips, train generative models on them, train or tune on the benchmark, or identify/profile/imitate people shown.[^9_23][^9_20]
- The best agent setup reaches the professional bar on about one quarter of tasks.[^9_24]

**LIKELY INFERENCE**

- Timeline-Bench demonstrates that current agents remain far from reliably matching professional editorial quality on realistic raw-footage tasks.
- Its structure—brief, test, verifier, oracle, reference-panel score, and run artifacts—is directly reusable as IDEOGEN’s internal regression/evaluation harness.
- Its restriction against tuning on the benchmark means IDEOGEN should use it for evaluation, not training.

**UNKNOWN**

- Whether the benchmark includes vertical/social-native success criteria.
- Whether its rubrics weight hook strength, retention, or platform-specific performance.
- Whether commercial teams can obtain source-media access.

**RECOMMENDATION: ADOPT evaluation methodology; comply strictly with media-access terms.**[^9_20][^9_23][^9_24]

## Agent-based Video Trimming: clearest problem definition

**PUBLIC FACT**

- The paper defines Video Trimming as detecting wasted footage, selecting valuable segments, and composing them into a final video with a coherent story.[^9_25]
- It explicitly frames trimming as more than highlight selection: the output must be a coherent final video.[^9_25]

**LIKELY INFERENCE**

- This supports a two-sided objective for IDEOGEN:
    - Remove negative space: silence, repetition, bad takes, filler, off-topic material.
    - Preserve/compose positive narrative value: hook, evidence, emotional beat, resolution, CTA.
- A trimming agent should output both **exclusion reasons** and **inclusion reasons**, not merely selected ranges.

**UNKNOWN**

- Public code/dataset availability and license.
- Whether it evaluates multi-speaker, multicam, or branded social content.
- Whether it measures retention-oriented outcomes.

**RECOMMENDATION: STUDY.**[^9_25]

## Updated TOP 10 technologies/repos

| Rank | Technology / repo | Why it matters | License / risk | Recommendation |
| --: | :-- | :-- | :-- | :-- |
| 1 | **VideoDB Director** | MIT, 1.5k stars, production agent framework with search/edit/brand/publish agents | MIT; VideoDB backend dependency | **ADOPT architecture / PROTOTYPE** [^9_11][^9_14][^9_13] |
| 2 | **Memories VEA** | MIT-0 conversational editing agent with tool chaining and exact clip retrieval | MIT-0; hosted understanding dependency | **ADOPT architecture / PROTOTYPE** [^9_26][^9_27][^9_28] |
| 3 | **Crayotter** | Best traceable Planner/Researcher/Executor and Edit Blueprint architecture | MIT per tracker; verify repo | **ADOPT architecture / PROTOTYPE** [^9_29][^9_30] |
| 4 | **FireRed-OpenStoryline** | Best Style Skills, Agent Memory, and MCP implementation | Apache-2.0 | **ADOPT / PROTOTYPE** [^9_31][^9_32] |
| 5 | **OpenMontage** | Best declarative pipeline/skill/review/budget-governance blueprint | AGPL-3.0; high copyleft risk | **STUDY** [^9_1][^9_9][^9_3] |
| 6 | **OpenTimelineIO** | Canonical editable timeline representation | Apache-2.0 | **ADOPT** [^9_33] |
| 7 | **Timeline-Bench** | Best raw-footage-to-final-cut evaluation methodology | Apache-2.0 code/tasks; restricted media | **ADOPT evaluation methodology** [^9_23][^9_20] |
| 8 | **Crayotter GRPB** | Preference learning from ranked candidate edits and revision feedback | Paper CC BY 4.0; code license verify | **STUDY / PROTOTYPE** [^9_34][^9_35] |
| 9 | **EditDuet + Memory-Guided B-Roll** | Best research blueprint for B-roll-over-A-roll planning and user-library retrieval | Research; audit code/data | **STUDY / PROTOTYPE concepts** [^9_36][^9_37] |
| 10 | **FilmGPT** | Best conceptual model for footage-constrained autoregressive timeline decoding | No public code found | **STUDY** [^9_38][^9_39] |

## Revised TOP 10 IDEOGEN ideas

1. **Use declarative pipeline manifests.** Define stages, available tools, review criteria, approval gates, and fallbacks in versioned YAML/JSON—not hardcoded agent prompts.[^9_2][^9_1]
2. **Create scoped Director Skills.** Give each stage—research, hooking, scripting, scene planning, assets, editing, composition—its own instructions and review protocol.[^9_5][^9_1]
3. **Persist checkpoints between stages.** Allow resumable jobs, human approval, and deterministic replay of an edit pipeline.[^9_1][^9_2]
4. **Build a tool registry with cost and fallback metadata.** Track model/provider status, cost, latency, fallback path, and related skills before execution.[^9_6][^9_1]
5. **Enforce budget governance.** Estimate cost before execution, cap spend, require approval above a threshold, and log every provider decision.[^9_3]
6. **Require executable critiques.** Every critical review finding must include a proposed fix; otherwise classify it as an investigation.[^9_7]
7. **Use coverage verification before render.** Confirm the blueprint contains the required hook, evidence, narrative progression, and CTA before spending compute.[^9_29]
8. **Make retrieval candidates exact and provenance-tagged.** Return timestamps, modality scores, transcript, entities, speakers, visual tags, narrative role, and source lineage.[^9_40][^9_41]
9. **Evaluate with Timeline-Bench-style tasks.** Build an internal benchmark of raw-footage-to-final-cut jobs with frozen briefs, verifiers, human reference scores, and reproducible runs.[^9_23][^9_20]
10. **Learn from relative preferences.** Compare candidate edits and assign credit to the semantic segments responsible for approval or rejection.[^9_34]

## Revised TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^9_42][^9_43][^9_44]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^9_45][^9_46][^9_47]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow.[^9_48][^9_49][^9_50]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^9_51][^9_52][^9_53]
5. **Memories.ai:** strongest public combination of indexed multimodal retrieval, long-context narrative understanding, and an open-source editing agent.[^9_26][^9_27][^9_41][^9_40]

## Revised TOP 5 unsolved opportunities

1. **Production-grade traceability.** Crayotter and OpenMontage prove artifact/checkpoint/decision-log patterns are feasible; commercial clippers generally do not expose them to users.[^9_29][^9_3][^9_1]
2. **Cost-aware autonomous editing.** OpenMontage’s budget caps, approval thresholds, and provider decision logs are rare in consumer clipping products.[^9_3]
3. **Coverage-verified non-contiguous assembly.** Crayotter’s coverage verification and FilmGPT’s constrained decoding point to the solution, but consumer products do not clearly expose it.[^9_38][^9_39][^9_29]
4. **Preference-learned Edit DNA.** GRPB provides a learning mechanism, but no reviewed commercial product clearly learns creator-specific preferences from approved/rejected edits and textual feedback.[^9_34]
5. **Professional evaluation beyond “looks good.”** Timeline-Bench shows that even strong agents reach a professional bar on only about a quarter of realistic tasks; most consumer products do not publish comparable evaluations.[^9_24]

<span style="display:none">[^9_54][^9_55][^9_56][^9_57][^9_58][^9_59][^9_60][^9_61][^9_62][^9_63][^9_64][^9_65][^9_66]</span>

<div align="center">⁂</div>

[^9_1]: https://github.com/calesthio/OpenMontage/blob/main/PROJECT_CONTEXT.md

[^9_2]: https://github.com/calesthio/OpenMontage/blob/main/docs/ARCHITECTURE.md

[^9_3]: https://explainx.ai/blog/openmontage-agentic-video-production-claude-code-2026

[^9_4]: https://github.com/calesthio/openmontage

[^9_5]: https://dev.to/creeta/openmontage-has-45k-stars-and-no-proprietary-orchestrator-437i

[^9_6]: https://github.com/calesthio/OpenMontage/blob/main/AGENT_GUIDE.md

[^9_7]: https://github.com/BANG644/project-collection/blob/main/full-analysis/calesthio-OpenMontage-深度调研.md

[^9_8]: https://newgoosefactory.github.io/GooseDesigns/days/2026-06-22/01-OpenMontage.html

[^9_9]: https://www.snackonai.com/p/openmontage-the-ai-video-production-system-that-proves-agent-as-orchestrator-is-not-a-research-conce

[^9_10]: https://www.visionstory.ai/open-source/openmontage

[^9_11]: https://gittrend.io/repo/video-db/Director

[^9_12]: https://ai-tldr.dev/tools/videodb-director/

[^9_13]: https://github.com/video-db/Director

[^9_14]: https://deepwiki.com/video-db/Director/1.2-key-concepts

[^9_15]: https://deepwiki.com/video-db/Director/2.5-search-and-indexing-agents

[^9_16]: https://glama.ai/mcp/servers/video-db/agent-toolkit/schema

[^9_17]: https://glama.ai/mcp/servers/video-db/agent-toolkit/tools/call_director

[^9_18]: https://docs.videodb.io/

[^9_19]: https://www.videodb.io/platform.md

[^9_20]: https://timelinebench.tensortest.com/access

[^9_21]: https://timelinebench.tensortest.com/

[^9_22]: https://timelinebench.tensortest.com/docs/tasks

[^9_23]: https://arxiv.org/html/2609.35143v1

[^9_24]: https://timelinebench.tensortest.com/news

[^9_25]: https://arxiv.org/html/2412.09513

[^9_26]: https://docs.memories.ai/visual-agents/overview

[^9_27]: https://github.com/Memories-ai-labs/vea-open-source

[^9_28]: https://clawhub.ai/shawnshenopeninterx/vea

[^9_29]: https://arxiv.org/html/2606.07636

[^9_30]: https://github.com/tentenco/awesome-video-agent-skills

[^9_31]: https://github.com/fireredteam/firered-openstoryline

[^9_32]: https://opendeer.net/en/repo/fireredteam/firered-openstoryline

[^9_33]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^9_34]: https://arxiv.org/html/2608.02694

[^9_35]: https://arxiv.science/abs/2608.02694

[^9_36]: https://arxiv.org/html/2610.01884v1

[^9_37]: https://arxiv.org/pdf/2509.10761.pdf

[^9_38]: https://www.alphaxiv.org/@shiry-ginosar

[^9_39]: https://www.alphaxiv.org/abs/2607.14645

[^9_40]: https://memories.ai/docs/API/Search/Search-video/

[^9_41]: https://memories.ai/docs/v1.0/MAVI-API/Search-key-clip/

[^9_42]: https://help.opus.pro/docs/article/9947095-clip-anything

[^9_43]: https://help.opus.pro/docs/article/clipanything-qa-1

[^9_44]: https://www.media.io/comparison/opusclip-review.html

[^9_45]: https://docs.vizard.ai/reference/submit

[^9_46]: https://docs.vizard.ai/docs/advanced

[^9_47]: https://valmera.io/blog/vizard-review

[^9_48]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^9_49]: https://help.descript.com/api-and-mcp/api

[^9_50]: https://www.descript.com/features

[^9_51]: https://www.submagic.co/api

[^9_52]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^9_53]: https://docs.submagic.co/api-reference/upload-project

[^9_54]: https://www.videodb.io/blog/infrastructure-that-sees-and-edits

[^9_55]: https://github.com/video-db/Director/blob/main/README.md

[^9_56]: https://docs.director.videodb.io/agents/interface.html

[^9_57]: https://github.com/ansh-Bytes217/Director--AI-Video-Gen.

[^9_58]: https://www.openagentskill.com/skills/calesthio-openmontage

[^9_59]: https://github.com/calesthio/OpenMontage/blob/main/README.md

[^9_60]: https://docs.videodb.io/pages/build-with-agents/director

[^9_61]: https://github.com/video-db

[^9_62]: https://dev.co/ai/rag/director

[^9_63]: https://github.com/video-db/Director/releases

[^9_64]: https://github.com/PhiloLabs/awesome-video-agents

[^9_65]: https://docs.director.videodb.io/concepts/overview.html

[^9_66]: https://docs.director.videodb.io/


---

# More Findings: PromptClip, OpenMontage Internals, and Timeline-Bench Mechanics

The strongest new implementation insight is that **VideoDB PromptClip already demonstrates a simple, open-source version of IDEOGEN’s core retrieval loop**: transcribe/index spoken and visual content, run natural-language prompts over scenes and speech, rank matching moments, and generate a compilation stream. It is far simpler than OpusClip or Vizard, but it is a useful MIT-licensed architectural reference.[^10_1][^10_2][^10_3]

## VideoDB PromptClip: minimal viable clip-discovery pattern

**PUBLIC FACT**

- PromptClip uses natural-language prompts to find moments in videos using spoken and visual content analysis.[^10_1]
- It provides separate text, visual, and multimodal notebooks for experimenting with prompts and ranking results.[^10_2]
- It supports OpenAI, Anthropic, and Gemini models through user-supplied API keys.[^10_3][^10_1]
- It returns a VideoDB compilation stream from the selected search results.[^10_1]
- It is part of VideoDB’s open-source ecosystem and is linked from the Director documentation.[^10_4]

**LIKELY INFERENCE**

- PromptClip’s likely flow is: index transcript/visual scenes → prompt an LLM over indexed segments → rank/select matching ranges → compile into a stream.
- Its separation of text, visual, and multimodal retrieval is useful for IDEOGEN: dialogue hooks, visual B-roll, and combined narrative moments require different retrieval strategies.
- Its “compilation stream” concept suggests VideoDB can assemble selected ranges without necessarily producing a traditional rendered file.

**UNKNOWN**

- Whether it supports multi-candidate edit generation.
- Whether it can combine non-contiguous ranges with narrative constraints.
- Whether it supports B-roll, captions, motion graphics, or export to OTIO/XML.

**RECOMMENDATION: STUDY / PROTOTYPE.** Use it as a lightweight reference for retrieval-to-compilation, not as a production editing engine.[^10_2][^10_3][^10_1]

## OpenMontage: exact production architecture

**PUBLIC FACT**

- OpenMontage’s state machine is: `idea → script → scene_plan → assets → edit → compose → publish`.[^10_5][^10_6]
- Python provides only tools and persistence; orchestration, creative decisions, review, and stage transitions live in YAML manifests and Markdown skills followed by the coding agent.[^10_5]
- The agent flow is: read pipeline manifest → resume checkpoint → read stage director skill → use tools → self-review → checkpoint → request human approval when required.[^10_6]
- Pipeline manifests declaratively define stages, skills, tools, review focus, and approval gates.[^10_6][^10_5]
- Its three-layer knowledge model is:

1. `tools/tool_registry.py`: what tools exist, runtime status, and cost.
2. `skills/`: how OpenMontage uses them.
3. `.agents/skills/`: generic API/technology knowledge.[^10_5]
- Its cost tracker follows an estimate → reserve → reconcile lifecycle.[^10_6][^10_5]
- Human approval gates occur at proposal, script, scene plan, asset, and publish stages; pre-compose validation and post-render self-review inspect output with `ffprobe` and frame extraction.[^10_7]
- It includes a batch short-form clipping pipeline, alongside documentary montage, hybrid footage, localization/dubbing, podcast repurposing, screen demos, talking heads, and animated explainers.[^10_7]
- Source-media inspection probes every user-supplied file for resolution, codec, audio channels, and duration, then derives planning implications before creative decisions.[^10_8]

**LIKELY INFERENCE**

- OpenMontage’s “batch short-form clipping” pipeline is likely the closest open-source workflow analogue to IDEOGEN’s core job, though its quality and social-platform optimization are unproven.
- Its separation of **tool capability**, **project convention**, and **provider knowledge** is a strong maintainability pattern.
- Its checkpoint protocol enables resumable, auditable production runs—critical for expensive long-form processing.

**UNKNOWN**

- Whether its clipping pipeline learns from user corrections.
- Whether it supports multiple competing edit blueprints per source.
- Whether it produces OTIO/XML or only rendered outputs.

**RECOMMENDATION: STUDY architecture; avoid direct code reuse in proprietary SaaS due to AGPL-3.0.**[^10_7][^10_5][^10_6]

## Timeline-Bench: exact evaluation mechanics

**PUBLIC FACT**

- Timeline-Bench 1.0 evaluates agents on 56 real editing jobs across EditStock11, Cinestudy15, UGC15, and Commercial15.[^10_9][^10_10]
- Its quality bars are frozen collection tie margins expressed as standard deviations of the reference-panel score: EditStock 0.21, Cinestudy 0.30, UGC 1.54, and Commercial 0.52.[^10_11]
- Each task includes a Harbor 0.23 task layout, frozen bytes, delivery tests, and an oracle.[^10_12]
- It releases task briefs, tests, oracle solutions, a verifier, frozen constants, reference-edit panel scores, per-run outcomes, and a reproducible evaluation script.[^10_13]
- Code, task definitions, rubrics, frozen constants, and Timeline-Bench 1.0 results are Apache-2.0.[^10_14][^10_13]
- Source media access is restricted: users may not redistribute inputs/outputs/frames/clips, train generative models on them, train or tune on the benchmark, or identify/profile/imitate people shown.[^10_9][^10_13]
- The best agent setup reaches the professional bar on about one quarter of tasks.[^10_14]

**LIKELY INFERENCE**

- Timeline-Bench’s “tie margin” design implies that human panel scores are converted into collection-specific acceptance thresholds, rather than using one universal pass/fail score.
- Its UGC tie margin of 1.54 SD suggests UGC quality judgments are noisier or more variable than EditStock/Commercial judgments.
- Its oracle-plus-verifier structure means an agent can be evaluated for both editorial quality and technical delivery compliance.

**UNKNOWN**

- Exact rubric dimensions and panel composition.
- Whether the UGC collection includes vertical social-native briefs.
- Whether commercial teams can access source media under the stated restrictions.

**RECOMMENDATION: ADOPT evaluation methodology; use only under access restrictions.**[^10_11][^10_12][^10_13][^10_9]

## Updated architecture blueprint

```text
Ingest
  → probe resolution / codec / audio / duration
  → derive planning constraints
  → normalize / proxy / transcribe / diarize / scene-split

Index
  → transcript + speakers
  → visual scenes / objects / actions
  → audio events / music / emotion
  → narrative beats / claims / evidence

Retrieve
  → MomentCandidates
      exact start/end
      modality scores
      transcript excerpt
      entities / speakers / visual tags
      narrative role
      provenance

Plan
  → coverage check
  → Edit Blueprint v1..vN
      hook / narrative order / pacing
      B-roll / captions / audio / layout

Review
  → rubric-grounded critic
  → executable fixes
  → human approval gates

Execute
  → validated timeline tools
  → OTIO timeline
  → render / XML / social publish

Learn
  → approved edits
  → rejected candidates
  → textual revision feedback
  → Edit DNA / preference model
```

This combines the strongest verified patterns from OpenMontage, Crayotter, VideoDB, Memories VEA, FireRed, EditDuet, Memory-Guided B-Roll, and FilmGPT.[^10_15][^10_16][^10_17][^10_18][^10_19][^10_5][^10_6]

## Updated TOP 10 technologies/repos

1. **VideoDB Director** — MIT, ~1.5k stars, production agent framework with search/edit/brand/publish agents.[^10_20][^10_21][^10_22]
2. **Memories VEA** — MIT-0 conversational editing agent with tool chaining and exact clip retrieval.[^10_18][^10_23][^10_24]
3. **Crayotter** — best traceable Planner/Researcher/Executor and Edit Blueprint architecture.[^10_19][^10_25]
4. **FireRed-OpenStoryline** — best Style Skills, Agent Memory, and MCP implementation.[^10_26][^10_27]
5. **OpenMontage** — best declarative pipeline, checkpoint, review-gate, and budget-governance blueprint; AGPL-3.0.[^10_28][^10_5][^10_6]
6. **OpenTimelineIO** — canonical editable timeline representation.[^10_29]
7. **Timeline-Bench** — best raw-footage-to-final-cut evaluation methodology.[^10_13][^10_9][^10_11]
8. **Crayotter GRPB** — best public method for learning from ranked candidate edits and revision feedback.[^10_30][^10_31]
9. **EditDuet + Memory-Guided B-Roll** — best research blueprint for B-roll-over-A-roll planning and user-library retrieval.[^10_16][^10_15]
10. **FilmGPT** — best conceptual model for footage-constrained autoregressive timeline decoding.[^10_17][^10_32]

## Updated TOP 10 IDEOGEN ideas

1. **Use declarative pipeline manifests.** Define stages, tools, review focus, approval gates, and fallbacks in versioned YAML/JSON.[^10_5][^10_6]
2. **Create scoped Director Skills.** Give each stage its own instructions, tools, review criteria, and approval rules.[^10_28][^10_6]
3. **Persist checkpoints between stages.** Enable resumable jobs, human approval, and deterministic replay.[^10_28][^10_6]
4. **Build a tool registry with cost and fallback metadata.** Track provider status, cost, latency, fallback path, and related skills before execution.[^10_33][^10_5]
5. **Enforce budget governance.** Estimate, reserve, reconcile; cap spend and require approval above a threshold.[^10_6][^10_5]
6. **Probe source media before planning.** Extract resolution, codec, audio channels, duration, and planning constraints before creative decisions.[^10_8]
7. **Require executable critiques.** Every critical finding must include a proposed fix; otherwise classify it as an investigation.[^10_34]
8. **Use coverage verification before render.** Confirm the blueprint contains the required hook, evidence, progression, and CTA before spending compute.[^10_19]
9. **Evaluate with Timeline-Bench-style tasks.** Build an internal benchmark of raw-footage-to-final-cut jobs with frozen briefs, verifiers, human reference scores, and reproducible runs.[^10_9][^10_11][^10_13]
10. **Learn from relative preferences.** Compare candidate edits and assign credit to the semantic segments responsible for approval or rejection.[^10_30]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^10_35][^10_36][^10_37]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^10_38][^10_39][^10_40]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow.[^10_41][^10_42][^10_43]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^10_44][^10_45][^10_46]
5. **Memories.ai:** strongest public combination of indexed multimodal retrieval, long-context narrative understanding, and an open-source editing agent.[^10_23][^10_47][^10_48][^10_18]

## Updated TOP 5 unsolved opportunities

1. **Production-grade traceability.** Crayotter and OpenMontage prove artifact/checkpoint/decision-log patterns are feasible; commercial clippers generally do not expose them to users.[^10_49][^10_19][^10_28]
2. **Cost-aware autonomous editing.** OpenMontage’s estimate/reserve/reconcile budget model, spend caps, and provider decision logs are rare in consumer clipping products.[^10_5][^10_6]
3. **Coverage-verified non-contiguous assembly.** Crayotter’s coverage verification and FilmGPT’s constrained decoding point to the solution, but consumer products do not clearly expose it.[^10_32][^10_17][^10_19]
4. **Preference-learned Edit DNA.** GRPB provides a learning mechanism, but no reviewed commercial product clearly learns creator-specific preferences from approved/rejected edits and textual feedback.[^10_30]
5. **Professional evaluation beyond “looks good.”** Timeline-Bench shows that even strong agents reach a professional bar on only about a quarter of realistic tasks; most consumer products do not publish comparable evaluations.[^10_14]

<span style="display:none">[^10_50][^10_51][^10_52][^10_53][^10_54][^10_55][^10_56][^10_57][^10_58][^10_59][^10_60][^10_61][^10_62][^10_63][^10_64][^10_65][^10_66]</span>

<div align="center">⁂</div>

[^10_1]: https://docs.videodb.io/pages/community/open-source/promptclip

[^10_2]: https://github.com/video-db/PromptClip/blob/main/README.md

[^10_3]: https://github.com/video-db/PromptClip

[^10_4]: https://docs.videodb.io/llms.txt

[^10_5]: https://github.com/davem5321/OpenMontage/blob/main/PROJECT_CONTEXT.md

[^10_6]: https://raw.githubusercontent.com/calesthio/OpenMontage/main/AGENT_GUIDE.md

[^10_7]: https://ai-tldr.dev/tools/openmontage/

[^10_8]: https://github.com/leedommax/OpenMontage/blob/main/README.md

[^10_9]: https://timelinebench.tensortest.com/access

[^10_10]: https://timelinebench.tensortest.com/

[^10_11]: https://timelinebench.tensortest.com/leaderboard

[^10_12]: https://timelinebench.tensortest.com/docs/tasks

[^10_13]: https://arxiv.org/html/2609.35143v1

[^10_14]: https://timelinebench.tensortest.com/news

[^10_15]: https://arxiv.org/html/2610.01884v1

[^10_16]: https://arxiv.org/pdf/2509.10761.pdf

[^10_17]: https://www.alphaxiv.org/@shiry-ginosar

[^10_18]: https://github.com/Memories-ai-labs/vea-open-source

[^10_19]: https://arxiv.org/html/2606.07636

[^10_20]: https://gittrend.io/repo/video-db/Director

[^10_21]: https://deepwiki.com/video-db/Director/1.2-key-concepts

[^10_22]: https://github.com/video-db/Director

[^10_23]: https://docs.memories.ai/visual-agents/overview

[^10_24]: https://clawhub.ai/shawnshenopeninterx/vea

[^10_25]: https://github.com/tentenco/awesome-video-agent-skills

[^10_26]: https://github.com/fireredteam/firered-openstoryline

[^10_27]: https://opendeer.net/en/repo/fireredteam/firered-openstoryline

[^10_28]: https://github.com/calesthio/OpenMontage/blob/main/PROJECT_CONTEXT.md

[^10_29]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^10_30]: https://arxiv.org/html/2608.02694

[^10_31]: https://arxiv.science/abs/2608.02694

[^10_32]: https://www.alphaxiv.org/abs/2607.14645

[^10_33]: https://github.com/calesthio/OpenMontage/blob/main/AGENT_GUIDE.md

[^10_34]: https://github.com/BANG644/project-collection/blob/main/full-analysis/calesthio-OpenMontage-深度调研.md

[^10_35]: https://help.opus.pro/docs/article/9947095-clip-anything

[^10_36]: https://help.opus.pro/docs/article/clipanything-qa-1

[^10_37]: https://www.media.io/comparison/opusclip-review.html

[^10_38]: https://docs.vizard.ai/reference/submit

[^10_39]: https://docs.vizard.ai/docs/advanced

[^10_40]: https://valmera.io/blog/vizard-review

[^10_41]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^10_42]: https://help.descript.com/api-and-mcp/api

[^10_43]: https://www.descript.com/features

[^10_44]: https://www.submagic.co/api

[^10_45]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^10_46]: https://docs.submagic.co/api-reference/upload-project

[^10_47]: https://memories.ai/docs/API/Search/Search-video/

[^10_48]: https://memories.ai/docs/v1.0/MAVI-API/Search-key-clip/

[^10_49]: https://explainx.ai/blog/openmontage-agentic-video-production-claude-code-2026

[^10_50]: https://docs.videodb.io/pages/build-with-agents/director/create-custom-agent.md

[^10_51]: https://deepwiki.com/video-db/Director

[^10_52]: https://skywork.ai/skypage/en/official-videodb-mcp-server-ai-engineer-deep-dive/1981248462923202560

[^10_53]: https://docs.videodb.io/examples-and-tutorials/content-factory/text-prompts

[^10_54]: https://arxiv.org/pdf/2609.35143v1.pdf

[^10_55]: https://docs.videodb.io/pages/build-with-agents/director

[^10_56]: https://docs.videodb.io/welcome-to-videodb-docs-1

[^10_57]: https://docs.director.videodb.io/

[^10_58]: https://github.com/video-db

[^10_59]: https://www.videodb.io/blog/infrastructure-that-sees-and-edits

[^10_60]: https://github.com/video-db/Director/blob/main/README.md

[^10_61]: https://github.com/onlinedigitalproject/openmontage

[^10_62]: https://github.com/calesthio/OpenMontage/blob/main/README.md

[^10_63]: https://docs.director.videodb.io/concepts/overview.html

[^10_64]: https://github.com/gskfilmmaker/openmontage

[^10_65]: https://github.com/devexsolutions/openmontage

[^10_66]: https://github.com/Ardynai/openmontage


---

# Final Expansion: MCP Editing Servers, Shot Libraries, and Evaluation Depth

The clearest new finding is that the open-source ecosystem now has a **guardrailed MCP editing layer**: `mcp-video` / `kinocut` expose FFmpeg, media analysis, subtitles, audio, effects, repurposing, preflight validation, and “Video Receipt” provenance to agents. This is a stronger direct fit for IDEOGEN’s execution layer than most agent frameworks.[^11_1][^11_2][^11_3]

## New high-value repos

### KyaniteLabs/mcp-video / kinocut

**PUBLIC FACT**

- `mcp-video` is a free, open-source MCP server, Python library, and CLI that gives AI agents a real video-editing surface.[^11_1]
- It wraps FFmpeg, media analysis, quality checks, subtitles, audio generation, effects, Hyperframes 0.5 rendering, local repurposing packages, and guardrails for risky edit parameters behind structured tool schemas.[^11_1]
- It is Apache-2.0.[^11_4][^11_1]
- A third-party tracker reports 105 stars and an August 2026 update; another reports 72 stars and a July 2026 security/quality audit, so counts vary by snapshot.[^11_2][^11_5]
- `kinocut` is the related guardrailed editing MCP server, also Apache-2.0.[^11_3][^11_6]
- It includes typed tools, preflight validation, **Video Receipt** provenance, and quality/release checkpoints so agent-produced media can be inspected before publication.[^11_3]

**LIKELY INFERENCE**

- Its most valuable concept is the **Video Receipt**: a machine-readable provenance and validation record attached to an agent-produced edit.
- Preflight validation likely prevents common silent failures: missing audio, invalid codec, unsafe trim ranges, unreadable media, or failed subtitle timing.
- “Guardrails for risky edit parameters” suggests a policy layer between LLM intent and destructive FFmpeg operations.

**UNKNOWN**

- Exact Video Receipt schema.
- Whether it supports OTIO export or only FFmpeg/Hyperframes rendering.
- Whether its repurposing packages include social-platform-specific pacing or caption rules.

**RECOMMENDATION: ADOPT / PROTOTYPE.** Apache-2.0 makes this one of the safest execution-layer references found.[^11_2][^11_3][^11_1]

### MakeMyClip/editor

**PUBLIC FACT**

- MakeMyClip Editor is an AI-native video editor that lets an agent trim, zoom, caption, and assemble clips through an MCP server plus agent skill.[^11_7]
- It supports Claude, Cursor, and Copilot.[^11_7]
- It is MIT-licensed and free for local editing.[^11_7]

**LIKELY INFERENCE**

- Its scope is narrower than VEA or Director, but its MCP + skill pairing is a clean model for exposing safe editing primitives to coding agents.
- “Assemble clips” implies timeline composition, but it does not appear to include deep narrative planning or B-roll reasoning.

**UNKNOWN**

- Star count, activity, supported codecs, and exact tool schema.
- Whether it supports source-to-final-edit learning or non-contiguous assembly.

**RECOMMENDATION: PROTOTYPE / STUDY.**[^11_8][^11_7]

### video-shotcraft

**PUBLIC FACT**

- `video-shotcraft` is an Apache-2.0 agent skill for Claude Code/Codex that produces cinematic product videos with Remotion.[^11_9][^11_10]
- It provides 157 shot recipe cards, 214 motion previews/styles, a production-ready template, and Remotion implementations containing actual easing/timing parameters.[^11_11][^11_9]
- Each card specifies purpose, energy, suggested duration, parameters, implementation notes, and known pitfalls.[^11_9][^11_11]
- Its workflow captures real pages, selects shots, storyboards, animates with Remotion, cuts to beat, adds sound design, checks frames, and delivers an editable MP4.[^11_10][^11_9]
- Code/docs are Apache-2.0; bundled audio has separate licenses; Remotion has its own commercial licensing terms.[^11_10][^11_9]
- A third-party directory reports about 5.1k–7.4k stars; treat the number as a changing snapshot.[^11_12][^11_13][^11_14]

**LIKELY INFERENCE**

- Its **shot recipe card** is an excellent model for IDEOGEN’s motion-graphics vocabulary: each card can encode intent, duration, energy, parameters, failure modes, and implementation.
- Its beat-synced cutting and sound-design workflow suggests a close connection between visual pacing and audio events.
- It is oriented to product/demo videos, not source-footage social clipping, so it is more relevant to IDEOGEN’s B-roll/motion-graphics layer than its clip-discovery layer.

**UNKNOWN**

- Whether its cards generalize beyond product promos.
- Whether its Remotion implementations can be rendered server-side at SaaS scale under Remotion’s commercial license.
- Whether its frame checks are automated quality gates or manual review prompts.

**RECOMMENDATION: ADOPT the shot-card pattern; license Remotion separately.**[^11_13][^11_11][^11_9]

## New directories worth monitoring

| Directory | Contents | Why it matters | Recommendation |
| :-- | :-- | :-- | :-- |
| **tentenco/awesome-video-agent-skills** | Curated AI video agents, Director Skills, MCP tools, autonomous pipelines. [^11_15][^11_16] | Best ongoing discovery list for agent-native editing projects | **MONITOR** |
| **zhuyansen/awesome-claude-video-skills** | 180 security-graded repos for Claude Code/Codex video creation: HyperFrames, Remotion, motion graphics, editing, explainers, avatars. [^11_17] | Useful for finding safe, actively maintained agent skills | **MONITOR** |
| **Supersynergy/awesome-ai-video-editing** | Agent-native editing tools, Claude Code skills, MCP servers, CLI pipelines. [^11_18] | Good for tracking MCP/CLI editing infrastructure | **MONITOR** |
| **PhiloLabs/awesome-video-agents** | Curated agents/frameworks for editing, production, and production-oriented video understanding. [^11_19] | Useful research/production radar | **MONITOR** |
| **parkerluxu/Awesome-agent-cases** | Bilingual directory of agent cases, projects, papers, and reusable resources. [^11_20] | Broad agent-case discovery beyond video-only repos | **MONITOR** |
| **Video Editing MCP Servers comparison** | Compares 21 video MCP servers, including hosted editors, clippers, Resolve/Premiere/AE bridges, and FFmpeg. [^11_21] | Best map of the emerging MCP editing-tool ecosystem | **MONITOR** |

## Updated TOP 10 technologies/repos

1. **KyaniteLabs/mcp-video / kinocut** — Apache-2.0 guardrailed MCP editing surface with FFmpeg, validation, repurposing, and Video Receipt provenance.[^11_2][^11_3][^11_1]
2. **VideoDB Director** — MIT production agent framework with search/edit/brand/publish agents.[^11_22][^11_23][^11_24]
3. **Memories VEA** — MIT-0 conversational editing agent with tool chaining and exact clip retrieval.[^11_25][^11_26][^11_27]
4. **Crayotter** — best traceable Planner/Researcher/Executor and Edit Blueprint architecture.[^11_28][^11_29]
5. **FireRed-OpenStoryline** — best Style Skills, Agent Memory, and MCP implementation.[^11_30][^11_31]
6. **video-shotcraft** — best shot-recipe/motion-graphics vocabulary for Remotion; Apache-2.0 code, separate Remotion license.[^11_11][^11_13][^11_9]
7. **OpenTimelineIO** — canonical editable timeline representation.[^11_32]
8. **Timeline-Bench** — best raw-footage-to-final-cut evaluation methodology.[^11_33][^11_34][^11_35]
9. **Crayotter GRPB** — best public method for learning from ranked candidate edits and revision feedback.[^11_36][^11_37]
10. **EditDuet + Memory-Guided B-Roll** — best research blueprint for B-roll-over-A-roll planning and user-library retrieval.[^11_38][^11_39]

## Updated TOP 10 IDEOGEN ideas

1. **Build a “Video Receipt” for every render.** Record source hashes, model versions, prompts, retrieval evidence, tool calls, edit operations, validation results, licenses, and output checksums.[^11_3]
2. **Use guardrailed MCP tools, not raw LLM shell access.** Validate every trim, zoom, caption, audio, and export operation before execution.[^11_1][^11_2]
3. **Create a Shot Recipe Card library.** Encode each motion-graphics pattern with purpose, energy, duration, parameters, failure modes, and implementation.[^11_9][^11_11]
4. **Separate retrieval, planning, execution, and proof.** Retrieval returns evidence; planning returns a blueprint; execution returns a validated timeline; proof returns a Video Receipt.[^11_28][^11_3][^11_1]
5. **Use declarative pipeline manifests.** Define stages, tools, review criteria, approval gates, and fallbacks in versioned YAML/JSON.[^11_40][^11_41][^11_42]
6. **Persist checkpoints between stages.** Enable resumable jobs, human approval, and deterministic replay.[^11_42][^11_40]
7. **Enforce budget governance.** Estimate, reserve, reconcile; cap spend and require approval above a threshold.[^11_41][^11_42]
8. **Evaluate with Timeline-Bench-style tasks.** Build an internal benchmark of raw-footage-to-final-cut jobs with frozen briefs, verifiers, human reference scores, and reproducible runs.[^11_34][^11_35][^11_33]
9. **Learn from relative preferences.** Compare candidate edits and assign credit to the semantic segments responsible for approval or rejection.[^11_36]
10. **Use user-library B-roll first.** Retrieve from the creator’s indexed footage using narrative beat, shot type, timing, and visual continuity before stock/generated assets.[^11_38]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^11_43][^11_44][^11_45]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^11_46][^11_47][^11_48]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow.[^11_49][^11_50][^11_51]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^11_52][^11_53][^11_54]
5. **Memories.ai:** strongest public combination of indexed multimodal retrieval, long-context narrative understanding, and an open-source editing agent.[^11_26][^11_55][^11_56][^11_25]

## Updated TOP 5 unsolved opportunities

1. **Provenance-complete AI edits.** `kinocut`’s Video Receipt concept shows the path, but commercial clippers generally do not expose full source/model/tool/operation provenance.[^11_3]
2. **Guardrailed agent execution.** Most products either expose narrow APIs or black-box UIs; a validated MCP tool layer with preflight checks remains rare.[^11_2][^11_1]
3. **Coverage-verified non-contiguous assembly.** Crayotter’s coverage verification and FilmGPT’s constrained decoding point to the solution, but consumer products do not clearly expose it.[^11_57][^11_58][^11_28]
4. **Preference-learned Edit DNA.** GRPB provides a learning mechanism, but no reviewed commercial product clearly learns creator-specific preferences from approved/rejected edits and textual feedback.[^11_36]
5. **Professional evaluation beyond “looks good.”** Timeline-Bench shows that even strong agents reach a professional bar on only about a quarter of realistic tasks; most consumer products do not publish comparable evaluations.[^11_59]

<span style="display:none">[^11_60][^11_61][^11_62][^11_63][^11_64][^11_65][^11_66][^11_67][^11_68][^11_69][^11_70][^11_71][^11_72][^11_73][^11_74][^11_75][^11_76]</span>

<div align="center">⁂</div>

[^11_1]: https://pypi.org/project/mcp-video/1.5.1/

[^11_2]: https://agentskillshub.top/skill/KyaniteLabs/mcp-video/

[^11_3]: https://skillsllm.com/skill/kinocut

[^11_4]: https://pypi.org/project/mcp-video/1.5.0/

[^11_5]: https://skillselion.com/mcp/tool/io.github.KyaniteLabs/mcp-video

[^11_6]: https://github.com/KyaniteLabs/kinocut

[^11_7]: https://github.com/MakeMyClip/editor

[^11_8]: https://github.com/MakeMyClip

[^11_9]: https://github.com/Vincentwei1021/video-shotcraft/blob/main/README.md

[^11_10]: https://github.com/Vincentwei1021/video-shotcraft

[^11_11]: https://github.com/changshixia/video-shotcraft/blob/main/README.md

[^11_12]: https://pixo.video/blog/open-source-ai-video-pipelines

[^11_13]: https://highlightsx.github.io/video-shotcraft

[^11_14]: https://www.agentmatter.net/resource/vincentwei1021/video-shotcraft

[^11_15]: https://github.com/tentenco

[^11_16]: https://github.com/orgs/tentenco/repositories

[^11_17]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/README.md

[^11_18]: https://github.com/Supersynergy/awesome-ai-video-editing

[^11_19]: https://github.com/PhiloLabs/awesome-video-agents

[^11_20]: https://github.com/parkerluxu/Awesome-agent-cases/blob/main/collections/creative/ai-agent-video-audio-visual-generation-cases.en.md

[^11_21]: https://valmera.io/mcp/video-editing-mcp-servers

[^11_22]: https://gittrend.io/repo/video-db/Director

[^11_23]: https://deepwiki.com/video-db/Director/1.2-key-concepts

[^11_24]: https://github.com/video-db/Director

[^11_25]: https://docs.memories.ai/visual-agents/overview

[^11_26]: https://github.com/Memories-ai-labs/vea-open-source

[^11_27]: https://clawhub.ai/shawnshenopeninterx/vea

[^11_28]: https://arxiv.org/html/2606.07636

[^11_29]: https://github.com/tentenco/awesome-video-agent-skills

[^11_30]: https://github.com/fireredteam/firered-openstoryline

[^11_31]: https://opendeer.net/en/repo/fireredteam/firered-openstoryline

[^11_32]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^11_33]: https://arxiv.org/html/2609.35143v1

[^11_34]: https://timelinebench.tensortest.com/access

[^11_35]: https://timelinebench.tensortest.com/leaderboard

[^11_36]: https://arxiv.org/html/2608.02694

[^11_37]: https://arxiv.science/abs/2608.02694

[^11_38]: https://arxiv.org/html/2610.01884v1

[^11_39]: https://arxiv.org/pdf/2509.10761.pdf

[^11_40]: https://github.com/calesthio/OpenMontage/blob/main/PROJECT_CONTEXT.md

[^11_41]: https://github.com/davem5321/OpenMontage/blob/main/PROJECT_CONTEXT.md

[^11_42]: https://raw.githubusercontent.com/calesthio/OpenMontage/main/AGENT_GUIDE.md

[^11_43]: https://help.opus.pro/docs/article/9947095-clip-anything

[^11_44]: https://help.opus.pro/docs/article/clipanything-qa-1

[^11_45]: https://www.media.io/comparison/opusclip-review.html

[^11_46]: https://docs.vizard.ai/reference/submit

[^11_47]: https://docs.vizard.ai/docs/advanced

[^11_48]: https://valmera.io/blog/vizard-review

[^11_49]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^11_50]: https://help.descript.com/api-and-mcp/api

[^11_51]: https://www.descript.com/features

[^11_52]: https://www.submagic.co/api

[^11_53]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^11_54]: https://docs.submagic.co/api-reference/upload-project

[^11_55]: https://memories.ai/docs/API/Search/Search-video/

[^11_56]: https://memories.ai/docs/v1.0/MAVI-API/Search-key-clip/

[^11_57]: https://www.alphaxiv.org/@shiry-ginosar

[^11_58]: https://www.alphaxiv.org/abs/2607.14645

[^11_59]: https://timelinebench.tensortest.com/news

[^11_60]: https://skillsllm.com/skill/director-skills

[^11_61]: https://www.nemovideo.com/blog/ai-video-workflows/video-shotcraft-product-video-workflow

[^11_62]: https://github.com/KyaniteLabs

[^11_63]: https://github.com/aegntic/video-shotcraft

[^11_64]: https://github.com/JohnChow90/video-shotcraft

[^11_65]: https://github.com/changshixia/video-shotcraft

[^11_66]: https://vincentwei1021.github.io/video-shotcraft/

[^11_67]: https://raw.githubusercontent.com/Vincentwei1021/video-shotcraft/main/SKILL.md

[^11_68]: https://hysenlabs.com/en/projects/vincentwei1021-video-shotcraft

[^11_69]: https://github.com/ioekou/video-shotcraft-

[^11_70]: https://arxiv.org/pdf/2609.35143v1.pdf

[^11_71]: https://arxiv.org/html/2606.07636v2

[^11_72]: https://arxiv.org/html/2412.09513

[^11_73]: https://arxiv.org/html/2610.11770

[^11_74]: https://arxiv.deeppaper.ai/papers/2608.05485v1

[^11_75]: https://github.com/zhuyansen/awesome-claude-video-skills

[^11_76]: https://timelinebench.tensortest.com/docs/tasks


---

# Final Deep Pass: Kinocut’s Receipt System Is the Strongest New Pattern

The most important new finding is **Kinocut’s Video Receipt system**. It is not just an MCP wrapper around FFmpeg; it defines a versioned, inspectable trust artifact for agentic media production: user request, inspected media, executed tools, changes, guardrails fired, hashes, resume cursor, cleanup state, and outstanding human-review items. This is the strongest public blueprint for making IDEOGEN’s AI edits auditable and safe.[^12_1][^12_2]

## Kinocut: exact receipt architecture

**PUBLIC FACT**

- Kinocut was renamed from `mcp-video` on July 10, 2026; release 1.16.1 provides 203 MCP tools and 177 CLI commands.[^12_3][^12_4]
- A Video Receipt records what the user asked for, what media was inspected, which tools ran, what changed, which guardrails fired, and what still needs human review.[^12_1]
- Receipts use a `receipt_kind` discriminator with at least four types:
    - `workflow`: multi-step render with per-step status, hashes, resume cursor, and cleanup manifest.
    - `workflow_plan`: dry-run operation graph plus source probes/hashes, with no rendered media.
    - `workflow_batch`: summary wrapping one workflow receipt per variant.
    - `layer_plan`: single-render compositor plan/receipt.[^12_1]
- `schema_version` is additive and backward-readable; consumers do not branch on it, so new fields can be added without breaking older readers.[^12_1]
- Workflow render receipts record per-step input/output hashes, a resume cursor, and a cleanup manifest using workspace-relative paths.[^12_2]
- `video_workflow_inspect` performs a read-only integrity check: it reports schema version, tool/version, status, failed step/error, hash presence/integrity, outputs, warnings, cleanup state, human-review pointers, and known limitations.[^12_5]
- Kinocut includes a receipt-privacy scan test that fails if a home path, username-bearing path, or secret-shaped token appears in committed docs/examples or newly produced dry-run/render artifacts.[^12_6]
- Its guardrails cover filter bounds, merge compatibility, audio mix volume/timing, overlay/watermark/chroma opacity and similarity, animated-text timing/overflow, and grid/split-screen mismatch warnings.[^12_7]
- Its workflow example generates a source clip, creates a checked vertical video, runs quality/release checkpoints, and writes `video_receipt.json`.[^12_7]

**LIKELY INFERENCE**

- Kinocut’s model solves the central reliability problem in AI editing: an agent can now prove *what it did, why, with which inputs, under which guardrails, and what remains uncertain*.
- The dry-run `workflow_plan` receipt enables safe previewing and cost estimation before expensive rendering.
- Hash-based per-step provenance enables deterministic replay, failure isolation, and tamper-evident audit trails.
- The privacy scan indicates the project treats receipts as potentially sensitive operational artifacts, not merely logs.

**UNKNOWN**

- Whether Kinocut’s guardrails cover narrative quality, brand safety, factual consistency, or platform-policy compliance.
- Whether its repurposing packages include social-platform pacing models.
- Whether it can export OTIO/XML or integrate with Resolve/Premiere timelines.

**RECOMMENDATION: ADOPT the receipt architecture; PROTOTYPE with Kinocut or an original equivalent.** Apache-2.0 makes the code unusually safe to build on.[^12_2][^12_7][^12_1]

## video-shotcraft: exact shot-card schema

**PUBLIC FACT**

- `video-shotcraft` is an Apache-2.0 agent skill for Remotion-based cinematic product videos.[^12_8][^12_9]
- Its canonical README reports 157 shot recipe cards, 209 motion previews, a production-ready template, and Remotion implementations containing actual easing/timing parameters.[^12_10][^12_8]
- Each card documents purpose, energy, suggested duration, parameters, implementation notes, and known pitfalls.[^12_11][^12_8][^12_10]
- A third-party technical review measured a 1.33 MB knowledge bundle exposed through a 15 KB entry point, with 153 TSX demo files carrying real easing/timing parameters.[^12_12]
- One coverage source reports approximately 3,832 stars; another reports 9.5k stars; these are rapidly changing snapshots and should be re-verified.[^12_13][^12_14]
- The project’s own guidance says Remotion’s separate license must be checked for commercial use.[^12_15]

**LIKELY INFERENCE**

- The shot card is a practical middle ground between free-form prompting and rigid templates: it gives an agent a reusable, inspectable motion-design decision unit.
- Its progressive-disclosure structure—small entry point, large searchable knowledge base—may be more scalable than loading all style knowledge into context.
- Its pairing of card + TSX implementation + preview makes it unusually easy to evaluate and adapt.

**UNKNOWN**

- Whether cards generalize beyond product promos to UGC, interviews, podcasts, or documentary footage.
- Whether the card set includes social-native hooks, captions, or retention patterns.
- Whether Remotion rendering can be economically embedded in a high-volume SaaS.

**RECOMMENDATION: ADOPT the shot-card pattern; license Remotion separately.**[^12_8][^12_10][^12_12]

## Timeline-Bench: exact evaluation mechanics

**PUBLIC FACT**

- Timeline-Bench 1.0 evaluates agents on 56 real editing jobs across EditStock11, Cinestudy15, UGC15, and Commercial15.[^12_16][^12_17]
- The benchmark contains 5,003 files and 672.7 GB of media, with 1:22:26:22 total sequence duration at 24 fps.[^12_16]
- Each task is a Harbor 0.23 task with one `solve` step; the repository includes 56 task directories, a Harbor dataset manifest, and a dataset card.[^12_18]
- It releases task briefs, tests, oracle solutions, a verifier, frozen constants, reference-edit panel scores, per-run outcomes, and a reproducible evaluation script.[^12_19][^12_20]
- Code, task definitions, rubrics, frozen constants, and Timeline-Bench 1.0 results are Apache-2.0.[^12_20]
- Source media access is restricted: users may not redistribute inputs/outputs/frames/clips, train generative models on them, train or tune on the benchmark, or identify/profile/imitate people shown.[^12_19][^12_16]
- Quality bars are frozen collection tie margins expressed as standard deviations of the reference-panel score: EditStock 0.21, Cinestudy 0.30, UGC 1.54, and Commercial 0.52.[^12_21]
- The best agent setup reaches the professional bar on about one quarter of tasks.[^12_22]

**LIKELY INFERENCE**

- The large UGC tie margin (1.54 SD) implies UGC editorial quality is substantially harder to judge consistently than commercial or EditStock material.
- The benchmark’s combination of delivery tests, verifier, and human-panel reference scores separates “technically delivered” from “professionally acceptable.”
- Its restriction against training/tuning means it is best used as an external evaluation harness, not a training corpus.

**UNKNOWN**

- Exact rubric dimensions and panel composition.
- Whether UGC tasks include vertical/social-native success criteria.
- Whether commercial teams can obtain source-media access.

**RECOMMENDATION: ADOPT evaluation methodology; comply strictly with media-access restrictions.**[^12_18][^12_20][^12_21][^12_16][^12_19]

## Agent-based Video Trimming: benchmark confirmation

**PUBLIC FACT**

- The paper introduces Video Trimming as filtering wasted footage, selecting valuable segments, and composing them into a coherent video narrative.[^12_23][^12_24]
- Its Agent-based Video Trimming framework uses multimodal LLMs and reports stronger human and agent evaluation results than existing methods.[^12_24]
- It includes a new benchmark dataset for the task.[^12_24]

**LIKELY INFERENCE**

- This is the clearest academic formulation of IDEOGEN’s core job: not merely selecting highlights, but removing waste and composing a coherent result.
- Its framing supports a dual-output model: exclusion reasons for discarded footage and inclusion reasons for retained segments.

**UNKNOWN**

- Public code/dataset release and license.
- Whether it supports multi-speaker, multicam, branded, or vertical social content.
- Whether it measures retention-oriented outcomes.

**RECOMMENDATION: STUDY.**[^12_23][^12_24]

## Updated TOP 10 technologies/repos

1. **Kinocut / mcp-video** — Apache-2.0 guardrailed MCP editing surface with 203 tools, preflight validation, provenance receipts, and privacy scanning.[^12_4][^12_7][^12_1]
2. **VideoDB Director** — MIT production agent framework with search/edit/brand/publish agents.[^12_25][^12_26][^12_27]
3. **Memories VEA** — MIT-0 conversational editing agent with tool chaining and exact clip retrieval.[^12_28][^12_29][^12_30]
4. **Crayotter** — best traceable Planner/Researcher/Executor and Edit Blueprint architecture.[^12_31][^12_32]
5. **FireRed-OpenStoryline** — best Style Skills, Agent Memory, and MCP implementation.[^12_33][^12_34]
6. **video-shotcraft** — best shot-recipe/motion-graphics vocabulary for Remotion; Apache-2.0 code, separate Remotion license.[^12_10][^12_12][^12_8]
7. **OpenTimelineIO** — canonical editable timeline representation.[^12_35]
8. **Timeline-Bench** — best raw-footage-to-final-cut evaluation methodology.[^12_20][^12_21][^12_16][^12_19]
9. **Crayotter GRPB** — best public method for learning from ranked candidate edits and revision feedback.[^12_36][^12_37]
10. **EditDuet + Memory-Guided B-Roll** — best research blueprint for B-roll-over-A-roll planning and user-library retrieval.[^12_38][^12_39]

## Updated TOP 10 IDEOGEN ideas

1. **Make the Video Receipt a first-class product artifact.** Record request, inspected media, tool calls, changes, guardrails, hashes, resume state, cleanup, and human-review items.[^12_2][^12_1]
2. **Use dry-run receipts before rendering.** Produce a `workflow_plan` with operation graph and source hashes so users can approve/cost an edit before compute is spent.[^12_2][^12_1]
3. **Use schema-versioned, additive receipts.** Let new editing capabilities be added without breaking older clients or historical audit records.[^12_6][^12_1]
4. **Run read-only receipt integrity checks.** Verify whether recorded source/output hashes still match bytes on disk and surface warnings or failed steps.[^12_5]
5. **Build guardrails for risky edit parameters.** Validate filter bounds, merge compatibility, audio timing/volume, overlay opacity, text overflow, and split-screen mismatches before FFmpeg execution.[^12_7]
6. **Create Shot Recipe Cards.** Encode motion patterns with purpose, energy, duration, parameters, implementation notes, and known pitfalls.[^12_12][^12_8][^12_10]
7. **Use progressive disclosure for style knowledge.** Keep a small agent entry point but expose a searchable library of cards, previews, and implementations.[^12_12]
8. **Use declarative pipeline manifests.** Define stages, tools, review criteria, approval gates, and fallbacks in versioned YAML/JSON.[^12_40][^12_41][^12_42]
9. **Evaluate with Timeline-Bench-style tasks.** Build an internal benchmark of raw-footage-to-final-cut jobs with frozen briefs, verifiers, human reference scores, and reproducible runs.[^12_21][^12_16][^12_19][^12_20]
10. **Learn from relative preferences.** Compare candidate edits and assign credit to the semantic segments responsible for approval or rejection.[^12_36]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^12_43][^12_44][^12_45]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^12_46][^12_47][^12_48]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow.[^12_49][^12_50][^12_51]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^12_52][^12_53][^12_54]
5. **Memories.ai:** strongest public combination of indexed multimodal retrieval, long-context narrative understanding, and an open-source editing agent.[^12_29][^12_55][^12_56][^12_28]

## Updated TOP 5 unsolved opportunities

1. **Provenance-complete AI edits.** Kinocut proves that receipts, hashes, guardrails, and review state can be productized; commercial clippers generally do not expose this.[^12_1][^12_2]
2. **Safe agent execution.** Preflight validation and typed guardrails remain rare in consumer clipping products, which often expose either narrow APIs or opaque UIs.[^12_57][^12_58][^12_7]
3. **Coverage-verified non-contiguous assembly.** Crayotter’s coverage verification and FilmGPT’s constrained decoding point to the solution, but consumer products do not clearly expose it.[^12_59][^12_60][^12_31]
4. **Preference-learned Edit DNA.** GRPB provides a learning mechanism, but no reviewed commercial product clearly learns creator-specific preferences from approved/rejected edits and textual feedback.[^12_36]
5. **Professional evaluation beyond “looks good.”** Timeline-Bench shows that even strong agents reach a professional bar on only about a quarter of realistic tasks; most consumer products do not publish comparable evaluations.[^12_22]

<span style="display:none">[^12_61][^12_62][^12_63][^12_64][^12_65][^12_66][^12_67][^12_68][^12_69][^12_70][^12_71][^12_72][^12_73][^12_74][^12_75][^12_76][^12_77][^12_78][^12_79]</span>

<div align="center">⁂</div>

[^12_1]: https://kinocut.dev/receipt

[^12_2]: https://mcprepository.com/kyanitelabs/kinocut

[^12_3]: https://github.com/KyaniteLabs/kinocut/blob/master/docs/README.md

[^12_4]: https://github.com/KyaniteLabs/kinocut/blob/master/docs/AI_AGENT_DISCOVERY.md

[^12_5]: https://glama.ai/mcp/servers/KyaniteLabs/kinocut/schema

[^12_6]: https://github.com/KyaniteLabs/kinocut/blob/master/CHANGELOG.md

[^12_7]: https://github.com/inematds/mcp-video

[^12_8]: https://github.com/Vincentwei1021/video-shotcraft/blob/main/README.md

[^12_9]: https://vincentwei1021.github.io/video-shotcraft/

[^12_10]: https://github.com/vincentwei1021/video-shotcraft/blob/main/README.md

[^12_11]: https://github.com/syklayou-glitch/video-shotcraft/blob/main/README.md

[^12_12]: https://thakicloud.com/tech-blog/en/agentops/video-shotcraft-agent-video-skill/

[^12_13]: https://skillsllm.com/skill/video-shotcraft

[^12_14]: https://blog.mushroom.cv/blog/video-shotcraft-claude-code-remotion-cinematic-product-videos/

[^12_15]: https://raw.githubusercontent.com/Vincentwei1021/video-shotcraft/main/SKILL.md

[^12_16]: https://timelinebench.tensortest.com/access

[^12_17]: https://timelinebench.tensortest.com/

[^12_18]: https://timelinebench.tensortest.com/docs/tasks

[^12_19]: https://arxiv.org/html/2609.35143v1

[^12_20]: https://arxiv.org/pdf/2609.35143.pdf

[^12_21]: https://timelinebench.tensortest.com/leaderboard

[^12_22]: https://timelinebench.tensortest.com/news

[^12_23]: https://arxiv.org/html/2412.09513

[^12_24]: https://www.alphaxiv.org/?organizations=Insta360\&sort=GitHub

[^12_25]: https://gittrend.io/repo/video-db/Director

[^12_26]: https://deepwiki.com/video-db/Director/1.2-key-concepts

[^12_27]: https://github.com/video-db/Director

[^12_28]: https://docs.memories.ai/visual-agents/overview

[^12_29]: https://github.com/Memories-ai-labs/vea-open-source

[^12_30]: https://clawhub.ai/shawnshenopeninterx/vea

[^12_31]: https://arxiv.org/html/2606.07636

[^12_32]: https://github.com/tentenco/awesome-video-agent-skills

[^12_33]: https://github.com/fireredteam/firered-openstoryline

[^12_34]: https://opendeer.net/en/repo/fireredteam/firered-openstoryline

[^12_35]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^12_36]: https://arxiv.org/html/2608.02694

[^12_37]: https://arxiv.science/abs/2608.02694

[^12_38]: https://arxiv.org/html/2610.01884v1

[^12_39]: https://arxiv.org/pdf/2509.10761.pdf

[^12_40]: https://github.com/calesthio/OpenMontage/blob/main/PROJECT_CONTEXT.md

[^12_41]: https://github.com/davem5321/OpenMontage/blob/main/PROJECT_CONTEXT.md

[^12_42]: https://raw.githubusercontent.com/calesthio/OpenMontage/main/AGENT_GUIDE.md

[^12_43]: https://help.opus.pro/docs/article/9947095-clip-anything

[^12_44]: https://help.opus.pro/docs/article/clipanything-qa-1

[^12_45]: https://www.media.io/comparison/opusclip-review.html

[^12_46]: https://docs.vizard.ai/reference/submit

[^12_47]: https://docs.vizard.ai/docs/advanced

[^12_48]: https://valmera.io/blog/vizard-review

[^12_49]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^12_50]: https://help.descript.com/api-and-mcp/api

[^12_51]: https://www.descript.com/features

[^12_52]: https://www.submagic.co/api

[^12_53]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^12_54]: https://docs.submagic.co/api-reference/upload-project

[^12_55]: https://memories.ai/docs/API/Search/Search-video/

[^12_56]: https://memories.ai/docs/v1.0/MAVI-API/Search-key-clip/

[^12_57]: https://pypi.org/project/mcp-video/1.5.1/

[^12_58]: https://agentskillshub.top/skill/KyaniteLabs/mcp-video/

[^12_59]: https://www.alphaxiv.org/@shiry-ginosar

[^12_60]: https://www.alphaxiv.org/abs/2607.14645

[^12_61]: https://docs.readme.com/main/docs/readme-mcp

[^12_62]: https://pypi.org/project/mcp-video/1.3.3/

[^12_63]: https://github.com/KyaniteLabs/kinocut/blob/master/README.md

[^12_64]: https://github.com/kyanitelabs/kinocut?ref=mcprepository.com

[^12_65]: https://glama.ai/mcp/servers/KyaniteLabs/kinocut/tools/hyperframes_info

[^12_66]: https://makemyclip.ai/tools/ai-music-video-editor

[^12_67]: https://makemyclip.ai/video

[^12_68]: https://github.com/simpletibr/simplicio-remotion

[^12_69]: https://github.com/KyaniteLabs/kinocut/blob/master/llms.txt

[^12_70]: https://kinocut.dev/hall

[^12_71]: https://github.com/MakeMyClip/editor

[^12_72]: https://skillselion.com/mcp/tool/io.github.KyaniteLabs/mcp-video

[^12_73]: https://github.com/KyaniteLabs

[^12_74]: https://github.com/MakeMyClip

[^12_75]: https://github.com/KyaniteLabs/kinocut

[^12_76]: https://github.com/changshixia/video-shotcraft

[^12_77]: https://github.com/ioekou/video-shotcraft-

[^12_78]: https://github.com/changshixia/video-shotcraft/blob/main/README.md

[^12_79]: https://github.com/Vincentwei1021/video-shotcraft


---

# More Tools \& Libraries: The MCP Editing Stack Is Now Real

The biggest new finding is that **DaVinci Resolve now has a mature, MIT-licensed MCP bridge with 2,592 stars and very frequent releases**, exposing 36 compound tools / 353 granular operations across editing, media pool, grading, Fusion, Fairlight, rendering, and source-safe media analysis. This makes “AI plan → Resolve execute” a practical architecture rather than a research idea.[^13_1][^13_2]

## Highest-value new tools

### DaVinci Resolve MCP

**PUBLIC FACT**

- `samuelgursky/davinci-resolve-mcp` lets AI assistants control DaVinci Resolve Studio through the official Scripting API.[^13_1]
- It provides full API coverage plus guarded workflow helpers for editing, media-pool organization, render setup, review markers, grading, Fusion, Fairlight, project lifecycle, extension authoring, and source-safe media analysis.[^13_3][^13_1]
- It has two modes: **compound** (34 tools grouping related operations) and **full/granular** (341 tools, one per Resolve API method).[^13_4][^13_5]
- The mcp.film directory reports 2,592 stars, MIT license, v2.223.0 released September 9, 2026, and many releases per day; it also reports 93.6% live-tested coverage against Resolve 19.1.3, 20.3.2, and 21.0.3, attributing that coverage claim to the maintainer.[^13_2]
- It is MIT licensed.[^13_5][^13_3]

**LIKELY INFERENCE**

- This is currently the strongest open-source bridge between an AI edit planner and a professional NLE.
- Its “source-safe media analysis” wording suggests it may provide safer inspection operations than raw scripting access, but the exact safety model needs code review.
- Compound mode is likely preferable for agent context efficiency; granular mode is better for precise automation.

**UNKNOWN**

- Whether it can run fully headless or requires an open Resolve Studio instance.
- Whether it supports OTIO import/export directly.
- Whether its guarded helpers prevent destructive timeline operations reliably.

**RECOMMENDATION: ADOPT / PROTOTYPE.** Use it as the primary professional-NLE execution bridge, with an abstraction layer so IDEOGEN is not locked to Resolve.[^13_3][^13_5][^13_1]

### Adobe MCP (`adb-mcp`)

**PUBLIC FACT**

- `adb-mcp` is an MIT-licensed proof-of-concept for AI control of Adobe Photoshop, Premiere Pro, and InDesign through MCP.[^13_6][^13_7]
- Architecture: Python MCP servers expose Adobe functionality; a Node command proxy bridges MCP to UXP plugins; UXP plugins inside Adobe apps listen for and execute commands.[^13_8][^13_9]
- Premiere MCP is implemented at `mcp/pr-mcp.py`.[^13_9]
- The project is explicitly labeled a proof of concept.[^13_10][^13_6]

**LIKELY INFERENCE**

- This is useful for understanding how to drive Premiere through UXP, but it is not yet a production-grade hosted editing API.
- Its proxy/plugin architecture may be reusable for IDEOGEN’s optional “finish in Premiere” workflow.

**UNKNOWN**

- Supported Premiere operations and stability.
- Whether it can automate timeline assembly, captions, and export reliably.
- Adobe marketplace/plugin distribution and enterprise deployment constraints.

**RECOMMENDATION: STUDY / PROTOTYPE.**[^13_6][^13_8][^13_9]

### FFmpeg MCP servers

**PUBLIC FACT**

- `video-creator/ffmpeg-mcp` is MIT-licensed and exposes local video search, clipping, concatenation, playback, overlay, scaling, and frame extraction through MCP.[^13_11][^13_12]
- Its `clip_video` tool accepts a file path plus start time/end time or duration; `concat_videos` can use fast synthesis when width, height, and frame rate match.[^13_11]
- Its `overlay_video` tool supports a background video, overlay video, output path, relative position, and x/y offset.[^13_11]
- `yubraaj11/ffmpeg-mcp` is a Python/FastMCP package exposing `clip_video`, overlays, and related media operations.[^13_13]
- A third-party directory reports `video-creator/ffmpeg-mcp` at 142 stars, MIT, with eight tools.[^13_14]

**LIKELY INFERENCE**

- These are useful for a low-level execution layer but lack the guardrails, receipts, planning, and validation found in Kinocut.
- Fast concatenation only works when media parameters match, so IDEOGEN needs normalization/proxying before assembly.

**UNKNOWN**

- Whether these servers validate media compatibility before concatenation.
- Whether they expose structured error diagnostics.
- Whether they can handle long-form, high-resolution source footage reliably.

**RECOMMENDATION: STUDY; prefer Kinocut for production guardrails.**[^13_12][^13_13][^13_11]

### HyperFrames

**PUBLIC FACT**

- HyperFrames is an open-source, agent-native HTML-to-video rendering system that turns HTML, CSS, media, and seekable animations into deterministic MP4s.[^13_15][^13_16][^13_17]
- Its CLI is non-interactive by default: inputs are flags, output is plain text, and it fails fast on errors so agents can drive it without interactive prompts.[^13_18]
- Its agent skills teach a production loop: plan the video, write valid HTML, wire seekable animations, add media, lint, preview, and render.[^13_16][^13_19]
- A composition is HTML with `data-*` timing attributes, a GSAP timeline, and CSS; the framework handles clip visibility, media playback, and timeline sync.[^13_20]
- It supports captions/subtitles, TTS narration, audio-reactive animation, scene transitions, and variable-driven parameterized renders.[^13_20]
- It renders through a browser and FFmpeg.[^13_21]

**LIKELY INFERENCE**

- HyperFrames is a strong alternative to Remotion for **agent-authored motion graphics**, especially where HTML/CSS/GSAP skills are more available than React skills.
- Its deterministic, non-interactive CLI makes it better suited to automated pipelines than browser-based creative tools.
- Its HTML-as-source-of-truth model could pair well with an Edit Blueprint: blueprint → HTML composition → deterministic render.

**UNKNOWN**

- License terms for the canonical repository and any hosted rendering service.
- Scalability, rendering cost, and font/media licensing.
- Whether it supports frame-accurate integration with external OTIO timelines.

**RECOMMENDATION: PROTOTYPE as a Remotion alternative; verify license and rendering economics.**[^13_15][^13_16][^13_18][^13_20]

## MCP ecosystem map

| Layer | Tool / server | License | What it provides | IDEOGEN use | Recommendation |
| :-- | :-- | :-- | :-- | :-- | :-- |
| **Guarded local editing** | **KyaniteLabs/kinocut** | Apache-2.0 | 203 MCP tools, 177 CLI commands, FFmpeg, Hyperframes, repurposing, preflight validation, Video Receipts | Safest low-level execution and provenance layer | **ADOPT / PROTOTYPE** [^13_22][^13_23][^13_24] |
| **Professional NLE** | **samuelgursky/davinci-resolve-mcp** | MIT | 34 compound / 341–353 granular Resolve operations; editing, grading, Fusion, Fairlight, render | Primary professional finishing bridge | **ADOPT / PROTOTYPE** [^13_1][^13_3][^13_5] |
| **Adobe bridge** | **mikechambers/adb-mcp** | MIT | Photoshop/Premiere/InDesign MCP via Node proxy + UXP plugins | Optional Premiere handoff/finishing | **STUDY / PROTOTYPE** [^13_6][^13_8][^13_9] |
| **Simple FFmpeg** | **video-creator/ffmpeg-mcp** | MIT | Search, clip, concat, overlay, scale, frame extraction | Rapid prototyping; not enough guardrails for production | **STUDY** [^13_11][^13_12] |
| **Python FFmpeg** | **yubraaj11/ffmpeg-mcp** | U | FastMCP media-processing tools | Prototype utility layer | **STUDY** [^13_13] |
| **Hosted editing** | **Descript MCP** | Commercial API | Import, Underlord edits, captions, filler removal, Studio Sound, B-roll, publish | Benchmark for hosted agent editing | **BENCHMARK** [^13_25][^13_14][^13_26] |
| **HTML rendering** | **HyperFrames** | Open source; verify hosted terms | HTML/CSS/GSAP → deterministic MP4; captions, TTS, transitions | Remotion alternative for motion graphics | **PROTOTYPE** [^13_15][^13_18][^13_20] |
| **React rendering** | **Remotion** | Source-available/commercial | React programmatic video and agent skills | Branded motion graphics at scale | **PROTOTYPE with legal review** [^13_27][^13_28] |
| **Agent framework** | **VideoDB Director** | MIT | Reasoning engine, agents, tools, sessions, VideoDB backend | Multi-agent orchestration scaffold | **ADOPT architecture / PROTOTYPE** [^13_29][^13_30][^13_31] |
| **Filmmaking directory** | **mcp.film** | Directory | 136 verified/annotated MCP servers across 15 categories | Ongoing ecosystem radar | **MONITOR** [^13_32][^13_33] |

## Updated architecture recommendation

```text
IDEOGEN Control Plane
  ├── Edit Blueprint
  ├── Edit DNA / Style Skills
  ├── Budget + provider policy
  └── Video Receipt store

Agent Runtime
  ├── Planner
  ├── Researcher / Retriever
  ├── Critic
  └── Executor

Execution Adapters
  ├── Kinocut / mcp-video       → guarded FFmpeg + Hyperframes + receipts
  ├── DaVinci Resolve MCP       → professional timeline, grade, Fusion, Fairlight
  ├── Adobe MCP                  → optional Premiere/After Effects handoff
  ├── HyperFrames / Remotion     → motion graphics + branded overlays
  └── OTIO                       → canonical editable timeline

Delivery
  ├── MP4 / WebM
  ├── Premiere XML / Resolve timeline
  ├── OTIO
  └── social publishing
```

This stack separates **intent, evidence, plan, execution, proof, and delivery**—the pattern most commercial clippers still do not expose.[^13_23][^13_29][^13_34][^13_1]

## Updated TOP 10 tools/libraries to investigate

1. **Kinocut / mcp-video** — guarded FFmpeg editing, Video Receipts, preflight validation, repurposing packages.[^13_24][^13_35][^13_23]
2. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; 34 compound / 341–353 granular tools.[^13_5][^13_1][^13_3]
3. **HyperFrames** — agent-native HTML-to-video rendering with deterministic CLI and GSAP timelines.[^13_18][^13_15][^13_20]
4. **Remotion** — strongest React motion-graphics/rendering ecosystem; commercial-license review required.[^13_27][^13_28]
5. **VideoDB Director** — MIT agent framework with modular agents, tools, sessions, and VideoDB backend.[^13_29][^13_30][^13_31]
6. **OpenTimelineIO** — canonical editable timeline format and interoperability layer.[^13_36]
7. **Adobe `adb-mcp`** — reference for Premiere/After Effects UXP-driven agent control.[^13_8][^13_9][^13_6]
8. **Whisper / faster-whisper** — transcription, word timing, filler detection, captions.
9. **Demucs / audio separation** — voice/music separation, ducking, cleanup.
10. **SAM 2 / segmentation** — subject-aware reframing, masking, layout, and object-aware B-roll.

## Updated TOP 10 IDEOGEN ideas

1. **Make Video Receipts customer-visible.** Show “what the AI changed, why, with which evidence, and what remains uncertain.”
2. **Use dry-run render plans.** Let users approve a costed, validated operation graph before rendering.[^13_23][^13_24]
3. **Use compound MCP tools by default.** Keep agent context small; expose granular tools only for expert/automation modes.[^13_4][^13_5]
4. **Abstract NLE adapters.** Support Resolve first, but keep Premiere/FFmpeg/OTIO adapters behind one internal timeline interface.[^13_1][^13_3]
5. **Use HyperFrames or Remotion behind a common MotionSpec.** Avoid coupling IDEOGEN’s brand system to one rendering engine.[^13_15][^13_20]
6. **Build guardrails as policy, not prompts.** Validate filter bounds, audio timing, overlay opacity, text overflow, and media compatibility before execution.[^13_35]
7. **Hash every input and output.** Enable replay, debugging, audit, and tamper detection.[^13_24][^13_23]
8. **Use OTIO as the canonical editable artifact.** MP4, XML, and social publishing become downstream render/publish targets.[^13_36]
9. **Make budget governance part of the agent loop.** Estimate, reserve, reconcile, and log provider decisions.[^13_37][^13_38]
10. **Turn every correction into preference data.** Store approved/rejected candidates and textual feedback for Edit DNA learning.[^13_39]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^13_40][^13_41][^13_42]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^13_43][^13_44][^13_45]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow, now with official hosted MCP.[^13_25][^13_26][^13_46]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^13_47][^13_48][^13_49]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through MCP bridges.[^13_50][^13_51][^13_1]

## Updated TOP 5 unsolved opportunities

1. **Provenance-complete AI edits.** Kinocut’s Video Receipts show the path; commercial clippers generally do not expose full source/model/tool/operation provenance.[^13_23][^13_24]
2. **Safe agent execution.** Preflight validation and typed guardrails remain rare in consumer clipping products.[^13_52][^13_53][^13_35]
3. **Coverage-verified non-contiguous assembly.** Crayotter’s coverage verification and FilmGPT’s constrained decoding point to the solution, but consumer products do not clearly expose it.[^13_34][^13_54][^13_55]
4. **Preference-learned Edit DNA.** GRPB provides a learning mechanism, but no reviewed commercial product clearly learns creator-specific preferences from approved/rejected edits and textual feedback.[^13_39]
5. **Professional evaluation beyond “looks good.”** Timeline-Bench shows that even strong agents reach a professional bar on only about a quarter of realistic tasks; most consumer products do not publish comparable evaluations.[^13_56]

<span style="display:none">[^13_57][^13_58][^13_59][^13_60][^13_61][^13_62][^13_63][^13_64][^13_65][^13_66][^13_67][^13_68][^13_69][^13_70][^13_71]</span>

<div align="center">⁂</div>

[^13_1]: https://github.com/samuelgursky/davinci-resolve-mcp

[^13_2]: https://mcp.film/api/mcps/davinci-resolve.json

[^13_3]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^13_4]: https://github.com/mrsuber/davinci-resolve-mcp

[^13_5]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^13_6]: https://github.com/mikechambers/adb-mcp

[^13_7]: https://github.com/mikechambers/adb-mcp/blob/main/README.md

[^13_8]: https://www.mikechambers.com/blog/post/2025-06-06-exploring-ai-integration-with-adobe-photoshop-indesign-and-premiere-pro/

[^13_9]: https://gitdiagram.com/mikechambers/adb-mcp

[^13_10]: https://www.mikechambers.com/blog/post/2025-08-22-mcp-ai-and-adobe-creative-tool-experiments/

[^13_11]: https://github.com/video-creator/ffmpeg-mcp

[^13_12]: https://enterprisedna.co/directories/mcp/video-creator-ffmpeg-mcp/

[^13_13]: https://github.com/yubraaj11/ffmpeg-mcp/blob/main/README.md

[^13_14]: https://chatforest.com/reviews/audio-video-processing-mcp-servers/

[^13_15]: https://github.com/hyperframes

[^13_16]: https://github.com/heygen-com/hyperframes

[^13_17]: https://github.com/hyperframes/hyperframes/blob/main/README.md

[^13_18]: https://hyperframes.app/docs/1-startup/1-introduction

[^13_19]: https://github.com/heygen-com/hyperframes/blob/main/README.md

[^13_20]: https://tool.lu/en_US/skill/s/2QH

[^13_21]: https://silenceper.com/en/article/2026-05-02-hyperframes-html-video-rendering/

[^13_22]: https://github.com/KyaniteLabs/kinocut/blob/master/docs/README.md

[^13_23]: https://kinocut.dev/receipt

[^13_24]: https://mcprepository.com/kyanitelabs/kinocut

[^13_25]: https://mcp.film/stack/

[^13_26]: https://www.descript.com/blog/article/claude-mcp-servers

[^13_27]: https://www.remotion.dev/docs/ai/skills

[^13_28]: https://www.remotion.dev/

[^13_29]: https://deepwiki.com/video-db/Director/1.2-key-concepts

[^13_30]: https://github.com/video-db/Director

[^13_31]: https://www.videodb.io/platform.md

[^13_32]: https://mcp.film/llms.txt

[^13_33]: https://mcp.film/

[^13_34]: https://arxiv.org/html/2606.07636

[^13_35]: https://github.com/inematds/mcp-video

[^13_36]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^13_37]: https://github.com/davem5321/OpenMontage/blob/main/PROJECT_CONTEXT.md

[^13_38]: https://raw.githubusercontent.com/calesthio/OpenMontage/main/AGENT_GUIDE.md

[^13_39]: https://arxiv.org/html/2608.02694

[^13_40]: https://help.opus.pro/docs/article/9947095-clip-anything

[^13_41]: https://help.opus.pro/docs/article/clipanything-qa-1

[^13_42]: https://www.media.io/comparison/opusclip-review.html

[^13_43]: https://docs.vizard.ai/reference/submit

[^13_44]: https://docs.vizard.ai/docs/advanced

[^13_45]: https://valmera.io/blog/vizard-review

[^13_46]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^13_47]: https://www.submagic.co/api

[^13_48]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^13_49]: https://docs.submagic.co/api-reference/upload-project

[^13_50]: https://mcp.film/categories/editing-post/

[^13_51]: https://aivideobootcamp.com/blog/best-ai-video-editing-tools-2026/

[^13_52]: https://pypi.org/project/mcp-video/1.5.1/

[^13_53]: https://agentskillshub.top/skill/KyaniteLabs/mcp-video/

[^13_54]: https://www.alphaxiv.org/@shiry-ginosar

[^13_55]: https://www.alphaxiv.org/abs/2607.14645

[^13_56]: https://timelinebench.tensortest.com/news

[^13_57]: https://github.com/KentwareDemo/hyperframes

[^13_58]: https://github.com/dsanju3/hyperframes_video

[^13_59]: https://github.com/stevelnn/hyperframes-HTML-to-video

[^13_60]: https://github.com/manat0912/HyperFrames-Studio

[^13_61]: https://github.com/a1adams/mcp-servers-for-video-editing

[^13_62]: https://github.com/heygen-com/hyperframes/blob/main/AGENTS.md

[^13_63]: https://mcp.film/recommendations/

[^13_64]: https://motionbox.io/blog/best-mcp-server-for-video-editing-tools-in-2026

[^13_65]: https://sourceforge.net/directory/video-editing/

[^13_66]: https://mcp.film/categories/studio/

[^13_67]: https://mcpservers.org/servers/c47-inc/mcp-film

[^13_68]: https://www.opus.pro/blog/what-is-mcp-for-video-editing

[^13_69]: https://claudemarketplaces.com/mcp/mikechambers/adb-mcp

[^13_70]: https://github.com/PhiloLabs/awesome-video-agents

[^13_71]: https://valmera.io/mcp/video-editing-mcp-servers


---

# Deepest Pass Yet: Evaluation Reality, Local-Post Stack, and MCP Catalog

The most important new result is Timeline-Bench’s measured failure mode: the best agent completed only **15/56 realistic raw-footage-to-final-cut tasks (26.8%)**, while 562 of 771 unresolved runs failed **only the craft/quality test**. Agents can often meet delivery and explicit brief requirements, but still do not reliably produce professional editorial craft.[^14_1]

## Timeline-Bench: the hard evidence

**PUBLIC FACT**

- Timeline-Bench evaluates 16 agents pairing frontier models with coding-agent harnesses such as Codex, Claude Code, and OpenCode.[^14_1]
- The best configuration, **GPT-6 Astra in Codex with curated editorial guidance**, resolved 15/56 tasks (26.8%).[^14_1]
- The average agent resolved 14.0% of tasks.[^14_1]
- Human editors preferred the reference edit in 83.5% of judgments.[^14_1]
- Of 771 unresolved runs, 562 failed only the quality test.[^14_1]
- The paper’s diagnosis: agents perceive footage through stills and transcripts and check renders for defects, but do not reliably evaluate craft.[^14_1]
- Each task provides a brief, source assets, a container, and tests; resolution requires passing every test.[^14_1]
- Tests cover delivery format, content, explicit brief requirements, and a quality test calibrated on 2,582 blind judgments from 43 video editors.[^14_1]
- The benchmark releases tasks, verifier, and per-run results.[^14_2][^14_1]

**LIKELY INFERENCE**

- This is direct evidence that “find highlights” is much easier than “produce a professional final cut.”
- The quality-test failure pattern suggests IDEOGEN needs a **craft critic**, not just a defect checker: pacing, rhythm, continuity, emphasis, visual grammar, and emotional progression.
- Curated editorial guidance improved the best agent, implying that structured editing knowledge—not merely a stronger base model—matters.

**UNKNOWN**

- Whether results transfer to vertical social clips, where retention dynamics differ from commercial/documentary editing.
- Whether the “curated editorial guidance” is public and reusable.
- Whether the benchmark’s 43-editor panel represents social-native creator standards.

**RECOMMENDATION: ADOPT the evaluation methodology; treat “professional quality” as a separate, measurable objective.**[^14_1]

## Timeline-Bench leaderboard detail

**PUBLIC FACT**

- Even without curated guidance, GPT-6 Astra in Codex resolved 12/56 tasks (21.4%), with a 95% CI of 11.6–34.4%.[^14_3]
- In that configuration it passed 48/56 delivery/guard/must-have tests and 51/56 must-have tests (91.1%).[^14_3]
- Human editors chose the agent output over-or-tied with the professional reference in only 23.8% of 168 votes.[^14_3]
- The leaderboard uses frozen collection tie margins: EditStock 0.21 SD, Cinestudy 0.30 SD, UGC 1.54 SD, and Commercial 0.52 SD.[^14_4]

**LIKELY INFERENCE**

- The gap between 91.1% must-have completion and 21.4% resolution shows that most failures are not mechanical: the agent can deliver a file and satisfy explicit constraints, but not reach professional craft.
- The high UGC tie margin implies UGC quality is especially subjective and noisy, making a single universal “virality” threshold even less credible.
- Human preference data should be collected per collection/genre, not pooled blindly.

**UNKNOWN**

- Exact rubric dimensions and editor-panel composition.
- Whether “win-or-tie” includes ties as full successes.
- Whether social-platform performance was measured.

**IDEOGEN implication:** track at least four separate metrics: delivery success, brief compliance, human preference, and platform-performance forecast.

## mcp.film: the best ecosystem directory

**PUBLIC FACT**

- mcp.film is a curated, agent-readable directory of MCP servers for AI filmmaking, covering generation, voice, music, editing, upscaling, distribution, and production.[^14_5][^14_6]
- Its registry exposes structured fields per server: slug, vendor, official status, category, description, capabilities, sample tools, install paths, auth, pricing, links, added date, verification status, and notes.[^14_7]
- Its current operations snapshot reports 32 Editing \& Post servers, 17 official, 9 verified; 29 cut-stage servers, 16 official; and 3 transcription/caption servers.[^14_8][^14_9]
- Its local-post shortlist includes:
    - **claude-real-video**: local scene-cut keyframes plus transcript, without upload.
    - **Kinocut**: guarded local editing with FFmpeg, receipts, quality gates, and repurposing.
    - **LeClap**: deterministic video from one JSON template.
    - **Open Edit**: local GUI-less editor driven by an append-only edit graph over MCP.[^14_10]
- Its Editing \& Post category includes DaVinci Resolve, Premiere Pro, After Effects, FFmpeg, and Open Edit MCPs.[^14_11][^14_12][^14_13][^14_14]
- It reports that DaVinci Resolve Studio 21.1 includes a first-party MCP server, eliminating the need for a third-party bridge.[^14_15]

**LIKELY INFERENCE**

- The ecosystem is converging on **local-first, agent-native post-production**: local media understanding, guarded editing tools, deterministic rendering, and append-only edit graphs.
- An append-only edit graph is particularly relevant to IDEOGEN: every AI action can be an immutable operation, enabling undo, replay, audit, and branchable candidate edits.
- mcp.film’s registry schema is a useful template for IDEOGEN’s own public integration directory.

**UNKNOWN**

- Verification depth for each listed server.
- Whether “official” means vendor-maintained or merely vendor-endorsed.
- Long-term availability and pricing of hosted MCP services.

**RECOMMENDATION: MONITOR weekly; ADOPT the append-only edit-graph and registry patterns.**[^14_9][^14_7][^14_10]

## New tools worth investigating

| Tool / project | What it does | Why it matters | License / risk | Recommendation |
| :-- | :-- | :-- | :-- | :-- |
| **Kinocut / mcp-video** | Guarded local FFmpeg/Hyperframes editing; 203 MCP tools; receipts; quality gates | Best execution + provenance layer | Apache-2.0 | **ADOPT / PROTOTYPE** [^14_16][^14_17][^14_18] |
| **Open Edit** | Local GUI-less editor driven by an append-only edit graph over MCP | Strong model for immutable, replayable editing operations | U | **STUDY / PROTOTYPE** [^14_10] |
| **LeClap** | Deterministic video from one JSON template | Useful for reproducible branded templates | U | **STUDY** [^14_10] |
| **claude-real-video** | Local scene-cut keyframes plus transcript; no upload | Local privacy-preserving footage understanding | U | **STUDY** [^14_10] |
| **DaVinci Resolve MCP** | 34 compound / 341–353 granular Resolve operations; edit, grade, Fusion, Fairlight, render | Strongest professional-NLE bridge | MIT | **ADOPT / PROTOTYPE** [^14_19][^14_20][^14_21] |
| **Resolve 21.1 first-party MCP** | Native MCP server inside Resolve Studio | Reduces third-party bridge fragility | Commercial Resolve terms | **STUDY / ADOPT if available** [^14_15] |
| **Adobe Premiere MCP** | CEP bridge for Premiere timelines, effects, exports | Optional professional handoff | U / Adobe terms | **STUDY** [^14_11][^14_14] |
| **After Effects MCP** | MCP + ExtendScript automation of comps, layers, keyframes | Motion-graphics automation | U / Adobe terms | **STUDY** [^14_15] |
| **HyperFrames** | HTML/CSS/GSAP → deterministic MP4; captions, TTS, transitions | Remotion alternative for agent-native motion graphics | Open source; verify hosted terms | **PROTOTYPE** [^14_22][^14_23][^14_24] |
| **Remotion** | React programmatic video and agent skills | Strongest mature programmatic motion-graphics ecosystem | Source-available/commercial | **PROTOTYPE with legal review** [^14_25][^14_26] |
| **PromptClip** | Prompt-driven text/visual/multimodal clip retrieval and compilation | Minimal open-source discovery-to-compilation reference | U | **STUDY / PROTOTYPE** [^14_27][^14_28][^14_29] |
| **Memories VEA** | Conversational tool-chaining editing agent; clip/edit/split endpoints | Best open conversational editing-agent reference | MIT-0 | **ADOPT architecture / PROTOTYPE** [^14_30][^14_31][^14_32] |

## Updated publication map

| Publication | Core result | IDEOGEN implication |
| :-- | :-- | :-- |
| **Timeline-Bench** | Best agent solves 26.8% of 56 realistic tasks; most unresolved runs fail only craft quality. [^14_1] | Build a craft critic and human-preference evaluation loop. |
| **Agent-based Video Trimming** | Defines trimming as waste detection + valuable-segment selection + coherent composition. [^14_33][^14_34] | Model both exclusions and inclusions, with reasons. |
| **EditDuet** | Editor/Critic agents assemble B-roll over A-roll. [^14_35] | Use a revision loop for B-roll and timeline quality. |
| **Memory-Guided B-Roll** | Retrieves/assembles real clips from user collections using narrative beats and shot types. [^14_36] | Build user-library-first B-roll retrieval. |
| **Crayotter / GRPB** | Traceable artifacts and preference learning from ranked edit candidates. [^14_37][^14_38] | Build traceable candidate trees and preference-based Edit DNA. |
| **Memories agentic editing** | Long-context narrative memory and prompt-driven cinematic editing. [^14_39][^14_40] | Build multi-hour story memory for non-contiguous assembly. |
| **FilmGPT** | Footage-constrained autoregressive shot sequencing; no frame generation. [^14_41][^14_42] | Constrain timeline generation to real indexed source ranges. |
| **RefVIE / RefVideo-6M / RefVFX** | Reference-and-instruction-conditioned editing datasets/benchmarks. [^14_43][^14_44][^14_45] | Research reference-video Edit DNA and style transfer. |
| **VEFX-Bench** | 5,049 annotated editing/VFX examples; instruction following, rendering quality, edit exclusivity. [^14_46] | Evaluate whether an edit changed only the requested element. |
| **VideoArgus** | Rubric-grounded, evidence-based video evaluation. [^14_47] | Build a Critic agent with task-specific rubrics and diagnostics. |

## Updated TOP 10 technologies/repos

1. **Kinocut / mcp-video** — guarded FFmpeg editing, Video Receipts, preflight validation, repurposing packages.[^14_16][^14_18][^14_48]
2. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; 34 compound / 341–353 granular tools.[^14_19][^14_20][^14_21]
3. **VideoDB Director** — MIT agent framework with modular agents, tools, sessions, and VideoDB backend.[^14_49][^14_50][^14_51]
4. **Memories VEA** — MIT-0 conversational editing agent with tool chaining and exact clip retrieval.[^14_30][^14_31][^14_32]
5. **Crayotter** — best traceable Planner/Researcher/Executor and Edit Blueprint architecture.[^14_52][^14_53]
6. **FireRed-OpenStoryline** — best Style Skills, Agent Memory, and MCP implementation.[^14_54][^14_55]
7. **Open Edit** — append-only, GUI-less edit graph driven over MCP.[^14_10]
8. **HyperFrames** — agent-native HTML-to-video rendering with deterministic CLI and GSAP timelines.[^14_22][^14_23][^14_24]
9. **Timeline-Bench** — best raw-footage-to-final-cut evaluation methodology.[^14_56][^14_57][^14_4][^14_1]
10. **FilmGPT** — best conceptual model for footage-constrained autoregressive timeline decoding.[^14_41][^14_42]

## Updated TOP 10 IDEOGEN ideas

1. **Build a Craft Critic, not just a defect checker.** Timeline-Bench shows most agent failures are craft failures, not delivery failures.[^14_1]
2. **Use an append-only edit graph.** Every AI operation becomes an immutable, replayable, branchable event.[^14_10]
3. **Make Video Receipts customer-visible.** Record request, inspected media, tool calls, changes, guardrails, hashes, resume state, cleanup, and review items.[^14_18][^14_48]
4. **Use dry-run render plans.** Let users approve a costed, validated operation graph before rendering.[^14_48][^14_18]
5. **Build collection-specific quality bars.** Do not use one universal threshold; calibrate separately for UGC, interviews, ads, and social shorts.[^14_4]
6. **Use curated editorial guidance as a first-class asset.** Structured editing knowledge improved the best Timeline-Bench agent.[^14_1]
7. **Separate retrieval, planning, execution, and proof.** Retrieval returns evidence; planning returns a blueprint; execution returns a validated timeline; proof returns a receipt.[^14_58][^14_59][^14_52]
8. **Use local-first media understanding where possible.** Scene-cut keyframes plus transcript can reduce upload cost and privacy exposure.[^14_10]
9. **Constrain generation to indexed source ranges.** Follow FilmGPT’s footage-constrained decoding principle.[^14_42][^14_41]
10. **Turn every correction into preference data.** Store approved/rejected candidates and textual feedback for Edit DNA learning.[^14_38]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^14_60][^14_61][^14_62]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^14_63][^14_64][^14_65]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow, now with official hosted MCP.[^14_66][^14_67][^14_68]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^14_69][^14_70][^14_71]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^14_12][^14_11][^14_15]

## Updated TOP 5 unsolved opportunities

1. **Craft-aware evaluation.** Timeline-Bench proves that delivery compliance is not professional quality; a craft critic remains unsolved in commercial products.[^14_1]
2. **Provenance-complete AI edits.** Kinocut’s Video Receipts show the path; commercial clippers generally do not expose full source/model/tool/operation provenance.[^14_18][^14_48]
3. **Append-only, branchable edit histories.** Open Edit’s model enables undo, replay, candidate branching, and auditability, but is not clearly present in mainstream clippers.[^14_10]
4. **Coverage-verified non-contiguous assembly.** Crayotter’s coverage verification and FilmGPT’s constrained decoding point to the solution, but consumer products do not clearly expose it.[^14_41][^14_42][^14_52]
5. **Preference-learned Edit DNA.** GRPB provides a learning mechanism, but no reviewed commercial product clearly learns creator-specific preferences from approved/rejected edits and textual feedback.[^14_38]

<span style="display:none">[^14_72][^14_73][^14_74][^14_75][^14_76][^14_77][^14_78][^14_79][^14_80][^14_81][^14_82][^14_83][^14_84][^14_85][^14_86]</span>

<div align="center">⁂</div>

[^14_1]: https://papers.cool/arxiv/2609.35143

[^14_2]: https://arxiv.org/pdf/2609.35143.pdf

[^14_3]: https://timelinebench.tensortest.com/leaderboard/codex\_\_gpt-6-astra\_\_skills-off

[^14_4]: https://timelinebench.tensortest.com/leaderboard

[^14_5]: https://mcp.film/llms.txt

[^14_6]: https://mcp.film/

[^14_7]: https://mcp.film/for-agents/

[^14_8]: https://mcp.film/api/pulse.json

[^14_9]: https://mcp.film/pulse/

[^14_10]: https://mcp.film/capabilities/local-post.md

[^14_11]: https://mcp.film/categories/editing-post/

[^14_12]: https://mcp.film/mcps/davinci-resolve/

[^14_13]: https://mcp.film/mcps/ffmpeg/

[^14_14]: https://mcp.film/mcps/premiere-pro/

[^14_15]: https://mcp.film/mcps/after-effects/

[^14_16]: https://github.com/inematds/mcp-video

[^14_17]: https://github.com/KyaniteLabs/kinocut/blob/master/docs/README.md

[^14_18]: https://kinocut.dev/receipt

[^14_19]: https://github.com/samuelgursky/davinci-resolve-mcp

[^14_20]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^14_21]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^14_22]: https://github.com/hyperframes

[^14_23]: https://hyperframes.app/docs/1-startup/1-introduction

[^14_24]: https://tool.lu/en_US/skill/s/2QH

[^14_25]: https://www.remotion.dev/docs/ai/skills

[^14_26]: https://www.remotion.dev/

[^14_27]: https://docs.videodb.io/pages/community/open-source/promptclip

[^14_28]: https://github.com/video-db/PromptClip/blob/main/README.md

[^14_29]: https://github.com/video-db/PromptClip

[^14_30]: https://docs.memories.ai/visual-agents/overview

[^14_31]: https://github.com/Memories-ai-labs/vea-open-source

[^14_32]: https://clawhub.ai/shawnshenopeninterx/vea

[^14_33]: https://arxiv.org/html/2412.09513

[^14_34]: https://www.alphaxiv.org/?organizations=Insta360\&sort=GitHub

[^14_35]: https://arxiv.org/pdf/2509.10761.pdf

[^14_36]: https://arxiv.org/html/2610.01884v1

[^14_37]: https://arxiv.org/abs/2606.07636?from=bd_signal

[^14_38]: https://arxiv.org/html/2608.02694

[^14_39]: https://arxiv.org/abs/2509.16811

[^14_40]: https://arxiv.org/html/2509.16811v1

[^14_41]: https://www.alphaxiv.org/@shiry-ginosar

[^14_42]: https://www.alphaxiv.org/abs/2607.14645

[^14_43]: https://arxiv.org/html/2608.26101v1

[^14_44]: https://arxiv.org/html/2601.07833v2

[^14_45]: https://arxiv.org/html/2603.02175v1

[^14_46]: https://www.alphaxiv.org/abs/2604.16272v1

[^14_47]: https://arxiv.deeppaper.ai/papers/2608.05485v1

[^14_48]: https://mcprepository.com/kyanitelabs/kinocut

[^14_49]: https://deepwiki.com/video-db/Director/1.2-key-concepts

[^14_50]: https://github.com/video-db/Director

[^14_51]: https://www.videodb.io/platform.md

[^14_52]: https://arxiv.org/html/2606.07636

[^14_53]: https://github.com/tentenco/awesome-video-agent-skills

[^14_54]: https://github.com/fireredteam/firered-openstoryline

[^14_55]: https://opendeer.net/en/repo/fireredteam/firered-openstoryline

[^14_56]: https://arxiv.org/html/2609.35143v1

[^14_57]: https://timelinebench.tensortest.com/access

[^14_58]: https://pypi.org/project/mcp-video/1.5.1/

[^14_59]: https://skillsllm.com/skill/kinocut

[^14_60]: https://help.opus.pro/docs/article/9947095-clip-anything

[^14_61]: https://help.opus.pro/docs/article/clipanything-qa-1

[^14_62]: https://www.media.io/comparison/opusclip-review.html

[^14_63]: https://docs.vizard.ai/reference/submit

[^14_64]: https://docs.vizard.ai/docs/advanced

[^14_65]: https://valmera.io/blog/vizard-review

[^14_66]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^14_67]: https://mcp.film/stack/

[^14_68]: https://www.descript.com/blog/article/claude-mcp-servers

[^14_69]: https://www.submagic.co/api

[^14_70]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^14_71]: https://docs.submagic.co/api-reference/upload-project

[^14_72]: https://mcp.film/categories/video-generation/

[^14_73]: https://www.xiao3sun.com/analysis/en/openmontage.html

[^14_74]: https://mcp.film/categories/image-generation/

[^14_75]: https://mcp.film/categories/distribution/

[^14_76]: https://mcp.film/api/registry.json

[^14_77]: https://github.com/ismael-joffroy-chandoutis/open-source-cinema/blob/master/Agent-Driven-Editing-2026.md

[^14_78]: https://github.com/c47-inc/mcp-film

[^14_79]: https://mcp.film/submit/

[^14_80]: https://valmera.io/open-source-agentic-video-editors

[^14_81]: https://pixo.video/blog/open-source-ai-video-pipelines

[^14_82]: https://github.com/Supersynergy/awesome-ai-video-editing

[^14_83]: https://mcp.film/categories/studio/

[^14_84]: https://arxiv.science/abs/2608.02694

[^14_85]: https://github.com/a1adams/mcp-servers-for-video-editing

[^14_86]: https://arxiv.org/pdf/2609.35143v1.pdf


---

# DaVinci Resolve MCP Bridge: Inspection Report

**Verdict: this is the strongest open-source professional-NLE bridge found in the research.** It is mature, unusually well-engineered, MIT-licensed, actively maintained, and directly relevant to IDEOGEN’s “AI edit plan → professional timeline → render/delivery” execution layer. It is not, however, an autonomous clipper: it explicitly refuses to judge whether an edit is good or replace an editor.[^15_1]

## Project snapshot

| Attribute | Finding |
| :-- | :-- |
| Repository | `samuelgursky/davinci-resolve-mcp` [^15_1] |
| License | MIT [^15_1] |
| Stars / forks | 3.5k stars, 406 forks [^15_1] |
| Commits | 1,062 [^15_1] |
| Latest release noted by mcp.film | v4.10.4, October 10, 2026 [^15_2] |
| Resolve requirement | Resolve 18.5+; Studio supports external scripting directly; free edition needs an in-app bridge [^15_1] |
| Python requirement | Python 3.10+; 3.10–3.12 is lowest-risk [^15_1] |
| Install | `npx davinci-resolve-mcp setup` [^15_1] |
| Primary transport | Local stdio MCP process; optional loopback HTTP surfaces with bearer-token auth [^15_1] |
| Server modes | 37 compound tools or 389 granular tools [^15_1] |
| API coverage | 361/361 Resolve scripting methods; 338/361 live-tested; 338/338 live tests passed [^15_1] |
| Tested Resolve versions | Studio 19.1.3, 20.3.2, 21.0.2; free 21.0.3 via in-app bridge [^15_1] |

## Architecture

### Two execution surfaces

**PUBLIC FACT**

- The core Python server drives a live Resolve instance through Resolve’s official Scripting API.
- A second optional Node server, `davinci-resolve-advanced-mcp`, reads and edits Resolve project files (`.drp`, `.drt`, `.drx`) and database/XML-level state **without Resolve running**.[^15_1]

| Surface | Runtime | Tools | Best use |
| :-- | :-- | --: | :-- |
| **Live Python MCP** | Requires running Resolve | 37 compound / 389 granular | Interactive agent editing, timeline operations, render queue |
| **Advanced offline MCP** | No Resolve required | 18 | Offline `.drp`/`.drt`/`.drx` inspection, conform/QC, grade transfer, pipeline authoring |

**LIKELY INFERENCE**

- This is a two-tier architecture: the live server is the **execution engine**, while the advanced server is a **planning, conform, audit, and offline-authoring engine**.
- For IDEOGEN, the advanced server could generate/validate a timeline offline, then the live server could open, conform, refine, and render it in Resolve.

**UNKNOWN**

- Whether the advanced server’s offline `.drt` authoring is robust enough for arbitrary real-world timelines.
- Whether its database/XML writes are safe across future Resolve versions.


### Compound versus granular tools

**PUBLIC FACT**

- Compound mode exposes 37 tools, grouping related Resolve operations behind action parameters to reduce agent context usage.[^15_1]
- Full/granular mode exposes 389 tools, one per Resolve API method.[^15_1]
- The project recommends compound mode unless a user specifically needs one-tool-per-method access.[^15_1]

**LIKELY INFERENCE**

- Compound mode is better for LLM agents because it reduces tool-selection burden and context bloat.
- Granular mode is better for deterministic automation, tests, and precise API parity.

**IDEOGEN implication:** expose a small compound API to agents and users; retain a granular internal API for testing, auditing, and power workflows.

## Capability coverage

**PUBLIC FACT**

- Core areas include:
    - Project/database/cloud-project control
    - Media-pool ingest, bins, metadata, multicam prep, relink/proxy guards
    - Source-safe media analysis
    - Timeline editing, ripple insert, range operations, gaps/overlaps, source ranges, interchange import/export
    - Review markers, flags, colors, custom data, review reports
    - Color grading, CDL validation, DRX/LUT helpers, versions, Gallery stills
    - Fusion comps, safe tool creation, validated connections
    - Fairlight audio, source mapping, voice isolation, auto-sync planning
    - Render setup, codec matrix probing, render validation, queued jobs, guarded Quick Export
    - Fuse/DCTL/script extension lifecycle
    - Searchable editorial, color, audio, and workflow craft guidance[^15_1]

**LIKELY INFERENCE**

- This covers nearly all of IDEOGEN’s professional delivery needs after clip selection: timeline assembly, conform, captions/metadata, audio, color, graphics, review, and render.
- Its `source ranges`, `gaps/overlaps`, and `checked interchange exports/imports` capabilities are especially important for non-contiguous assembly and editable handoff.

**UNKNOWN**

- Whether its timeline-editing helpers can robustly build a complete multi-track social edit from a structured Edit Blueprint.
- Whether it supports template-driven dynamic layouts at the same level as Remotion/HyperFrames.


## The most important engineering patterns

### 1. Operation envelope

**PUBLIC FACT**

- Every compound tool result includes an `_operation` block with:
    - `status`: success, partial, blocked, or failed
    - `verification`, including a distinct `contradiction` state when Resolve reports success but readback disagrees
    - `changes`: semantic delta
    - `warnings`
    - `execution_id`[^15_1]
- `verification.status: "unverified"` explicitly means “no evidence was reported,” not “checked and clean.”[^15_1]
- A missing `changes` field means the action did not declare a delta—not that nothing changed.[^15_1]

**WHY IT MATTERS**
This is exactly the epistemic discipline IDEOGEN needs. Most AI editing systems would report a successful API call as success; this bridge distinguishes **claimed success**, **verified success**, **partial success**, **blocked action**, and **contradiction**.

**IDEOGEN adoption:** every AI edit operation should return:

```json
{
  "status": "verified",
  "changes": {...},
  "verification": {...},
  "warnings": [...],
  "execution_id": "..."
}
```


### 2. Execution traces

**PUBLIC FACT**

- Multi-step AI operations are correlated into execution traces with tool durations, call counts, cumulative semantic deltas, and readback verifications.[^15_1]
- Agents can inspect traces through `get_execution_trace`, `list_recent_executions`, `begin_execution`, and `end_execution`.[^15_1]
- `export_execution_report` writes Markdown or JSON audit artifacts, by default under `logs/execution-reports/`.[^15_1]
- Traces are kept in a 100-entry in-memory ring and appended to `logs/execution-traces.jsonl`.[^15_1]
- Trace records include tool name, action, timing, status, semantic deltas, and verification—but not parameters or file paths.[^15_1]

**WHY IT MATTERS**
This solves the “why did the AI do this?” problem. IDEOGEN can expose the same trace to creators, agencies, and internal debugging.

**IDEOGEN adoption:** make every generated edit inspectable as:

```text
Brief → retrieval evidence → blueprint → tool calls → timeline delta → verification → render
```


### 3. Pre-flight risk inspection

**PUBLIC FACT**

- `inspect_operation` evaluates an operation’s risk level (`low`, `medium`, `high`, `critical`), destructive potential, and blast radius (`item`, `track`, `timeline`, `project`, `system`) before execution.[^15_1]
- This is explicitly a heuristic over action names, not a simulation; it does not validate parameters or touch the project.[^15_1]
- Lifecycle hooks observe execution but do not replace tool results.[^15_1]

**WHY IT MATTERS**
This is a practical safety boundary: an agent can classify an operation before running it, while the system still requires real validation and confirmation for destructive actions.

**IDEOGEN adoption:** classify every edit operation by blast radius:

- `clip`: trim/caption one clip
- `track`: reorder or mute a track
- `timeline`: restructure the edit
- `project`: change project settings/templates
- `system`: install plugins, access external services


### 4. Verified-Trap Guard

**PUBLIC FACT**

- The project maintains `api_truth.py`, a ledger of Resolve API behaviors measured against live builds: calls that return true without doing anything, silently rejected settings, and missing methods.[^15_1]
- Known limitations are attached directly to relevant tool results as compact `known_limitation` entries.[^15_1]
- `TimelineItem.CopyGrades` is refused unless the caller passes `acknowledge_trap: true`, because it wholesale replaces the target grade, returns true, and creates no recoverable version.[^15_1]
- The guard’s facts are re-probed; if Resolve stops agreeing, the fact is marked `drifted`.[^15_1]

**WHY IT MATTERS**
This is exceptional engineering: it treats vendor-API lies and destructive side effects as first-class product risks.

**IDEOGEN adoption:** maintain a **Model/API Truth Ledger** for every external model, editor API, stock provider, and renderer. Record:

- claimed behavior
- measured behavior
- destructive potential
- rollback availability
- drift status
- required acknowledgment


### 5. Source-media immutability

**PUBLIC FACT**

- The project treats camera originals and source media as immutable.[^15_1]
- Analysis writes reports to sidecar, scratch, or analysis directories; confirmed metadata writes go only to Resolve’s project database.[^15_1]
- It will not modify, transcode, proxy, or create derivatives of source media unless explicitly requested.[^15_1]

**WHY IT MATTERS**
This is the correct default for creator footage: AI analysis must never mutate originals.

**IDEOGEN adoption:** make source immutability a hard product invariant. All AI operations should write to derived assets, sidecars, project metadata, or rendered outputs.

## Media analysis capabilities

**PUBLIC FACT**

- `analyze_media` supports source-safe file/clip/bin/project analysis, persisted reports, existing-report reuse, optional transcription, and optional host-chat visual analysis.[^15_1]
- It detects 2-pops/slate claps and suggests record offsets for sync prep.[^15_1]
- It can publish analysis summaries, keywords, people, and slate hints into Resolve clip metadata and Media Pool markers.[^15_1]
- Visual analysis uses a `host_chat_paths` protocol: the server returns frame paths plus a JSON schema, and the MCP host reads frames and calls `commit_vision` to finalize.[^15_1]
- Optional dependencies unlock:
    - FFmpeg: silence detection, dead-space markers, level measurement, audio analysis
    - NumPy: color pre-balance, reference-still matching, sound-density audit
    - librosa: beat/bar/phrase detection for music-driven cutting
    - Whisper: transcription and word-level features
    - OpenCLIP: visual similarity and `find_similar`
    - Transformers/CLAP: audio embeddings
    - OpenCV: additional frame analysis[^15_1]

**LIKELY INFERENCE**

- This is not just an NLE remote control; it includes a meaningful local media-intelligence layer.
- The `host_chat_paths` pattern is clever: it avoids bundling a vision model while still enabling multimodal analysis through the MCP client.
- Its `find_similar` capability could support B-roll retrieval, though it is visual-similarity-based rather than narrative/claim-aware.

**UNKNOWN**

- Quality and latency of its transcription, visual analysis, and similarity retrieval.
- Whether its media analysis can scale to large creator libraries.
- Whether visual analysis results are persisted with confidence scores and provenance.


## What it deliberately does not do

**PUBLIC FACT**

- It does **not** choose the best take; `rank_takes` ranks fluency—fillers, restarts, script coverage—not performance.[^15_1]
- It does **not** automatically edit music; librosa provides beat/bar/phrase cut-point plans, not a finished assembly.[^15_1]
- It does **not** judge whether a cut is good; destructive actions follow plan → review → confirm.[^15_1]
- It does **not** replace an editor; its output is explicitly a first-pass assistant-editor assembly.[^15_1]
- Defaults are intentionally generous: first assemblies run long because trimming is fast and visible, while recovering discarded material is slow and invisible.[^15_1]

**WHY IT MATTERS**
This is a mature product boundary. It avoids overclaiming “AI editor” and positions itself as an **assistant-editor execution layer**.

**IDEOGEN implication:** IDEOGEN should separate:

1. **Candidate generation** — many possible edits
2. **Craft critique** — pacing, continuity, hook strength, brand fit
3. **Human preference learning** — approved/rejected edits
4. **Professional execution** — Resolve/OTIO/Render

## Security posture

**PUBLIC FACT**

- The default server is a local stdio process with no network listener or built-in multi-user auth.[^15_1]
- Optional local HTTP surfaces bind loopback only and require a per-launch bearer token, with Host/Origin checks against DNS rebinding and CSRF.[^15_1]
- Tool metadata includes client-safety hints for read-only, destructive, idempotent, and external-resource operations.[^15_1]
- Destructive writes honor `destructive.safe_mode` and security audit logs.[^15_1]
- Only the compound server archives a timeline before mutating it; granular writes are refused or recorded, never recovered.[^15_1]

**LIKELY INFERENCE**

- Compound mode is safer for agent-driven editing because it can archive before mutation.
- Granular mode is powerful but should be treated as an expert/internal surface.

**IDEOGEN adoption:** default to compound, guarded operations; require explicit opt-in for granular/destructive access.

## Free-edition bridge

**PUBLIC FACT**

- Blackmagic gates external scripting to Studio; the free edition refuses `scriptapp("Resolve")` from a foreign process.[^15_1]
- Through Resolve 21.0.x, the project can use an in-app bridge launched from `Workspace ▸ Scripts`; it re-exports the live Resolve object over an authenticated loopback listener.[^15_1]
- The bridge uses loopback-only communication, HMAC-signed requests, and one-use nonces.[^15_1]
- Resolve 21.1 moved Python scripting to Studio; on free 21.1, the Scripts menu no longer lists `.py` files, so the bridge should be treated as a 21.0.x path until re-measured.[^15_1]
- The project explicitly calls this “supported-until-it-is-not,” because Blackmagic could close it.[^15_1]

**LIKELY INFERENCE**

- IDEOGEN should not make the free-edition bridge a production dependency.
- Studio is the safe target for a commercial Resolve integration.

**UNKNOWN**

- Whether Blackmagic’s first-party Resolve 21.1 MCP changes the free/Studio boundary.
- Whether the in-app bridge remains viable in future free-edition releases.


## Resolve 21 integration

**PUBLIC FACT**

- Resolve 21 scripting additions exposed by the bridge include audio classification, speaker-detection transcription, IntelliSearch, slate analysis, motion deblur, speech generation, and session background-task control.[^15_1]
- These are runtime-capability-gated, so they remain inert on older builds and activate automatically on Resolve 21+.[^15_1]
- `AnalyzeForIntellisearch`, `AnalyzeForSlate`, and `GenerateSpeech` require a separately downloaded AI Extras pack; missing packs are reported inconsistently by Resolve, so the bridge surfaces the Resolve-supplied reason rather than guessing.[^15_1]

**LIKELY INFERENCE**

- Resolve 21 could reduce IDEOGEN’s need to build its own transcription, speaker detection, IntelliSearch-style retrieval, and speech generation—but those features are Studio/AI-Extras dependent.
- The bridge’s capability detection is a good pattern: IDEOGEN should detect and degrade gracefully rather than assume features exist.


## IDEOGEN integration recommendation

### Recommended role

**ADOPT as the professional execution and finishing adapter.**

Use the Resolve MCP bridge for:

- Ingest and media-pool organization
- Multicam prep and sync
- Timeline assembly from an Edit Blueprint
- Gap/overlap/source-range validation
- Review markers and approval workflow
- Captions/metadata writeback
- Audio cleanup and Fairlight operations
- Fusion overlays and motion-graphics handoff
- Render validation and queued delivery

Do **not** use it as:

- The highlight-discovery engine
- The virality scorer
- The B-roll reasoning engine
- The creator-style learner
- The sole source of truth for edit state


### Recommended split

| Layer | Owner | Technology |
| :-- | :-- | :-- |
| Source understanding | IDEOGEN | Whisper, scene detection, multimodal embeddings, narrative memory |
| Clip discovery | IDEOGEN | Multimodal retrieval + candidate generation |
| Edit planning | IDEOGEN | Edit Blueprint + Editor/Critic loop |
| Professional execution | Resolve MCP | Timeline, conform, Fairlight, Fusion, render |
| Editable interchange | OTIO | Canonical timeline representation |
| Motion graphics | HyperFrames or Remotion | Branded overlays, captions, dynamic layouts |
| Audit/provenance | IDEOGEN + Kinocut-style receipts | Tool calls, hashes, guardrails, approvals |

### Integration cautions

1. **Require Resolve Studio for production.** The free-edition bridge is clever but explicitly fragile and version-dependent.[^15_1]
2. **Pin Resolve versions.** The project tests against specific Studio/free builds; API behavior can drift.[^15_1]
3. **Use compound mode for agents.** It reduces context usage and includes safer guarded workflow helpers.[^15_1]
4. **Treat granular mode as internal/expert.** It has 389 tools and lacks compound-mode timeline archiving.[^15_1]
5. **Never rely on `success: true` alone.** Use the operation envelope’s verification, changes, warnings, and execution ID.[^15_1]
6. **Keep source media immutable.** Analysis and AI edits should write only to derived assets or project metadata.[^15_1]
7. **Do not use `rank_takes` as performance judgment.** It measures fluency, not acting quality.[^15_1]
8. **Do not treat beat detection as automatic music editing.** It provides cut-point plans, not finished musical assembly.[^15_1]

## Final assessment

| Dimension | Rating | Why |
| :-- | --: | :-- |
| Maturity | **Very high** | 3.5k stars, 1,062 commits, extensive docs/tests, broad Resolve-version testing. [^15_1] |
| API coverage | **Very high** | Claims 100% scripting-API coverage and 93.6% live-tested coverage. [^15_1] |
| Agent ergonomics | **High** | Compound mode, operation envelope, traces, risk inspection, and controlled confirmation. [^15_1] |
| Safety | **Very high** | Source immutability, destructive-operation guards, safe mode, audit logs, loopback auth. [^15_1] |
| Clip discovery | **Low** | It can analyze/search media, but it does not replace an autonomous highlight/virality engine. [^15_1] |
| Creative judgment | **Low by design** | It explicitly does not judge whether a cut is good. [^15_1] |
| IDEOGEN fit | **Excellent as execution layer** | Best candidate for turning an Edit Blueprint into a professional, reviewable Resolve timeline and render. [^15_1] |

**Bottom line:** IDEOGEN should build its intelligence layer—multimodal retrieval, Edit DNA, candidate edit trees, craft critic, and preference learning—and use this Resolve MCP bridge as the professional execution and delivery adapter. Its operation envelope, execution traces, API-truth ledger, and source-immutability rules are especially worth adopting as IDEOGEN product invariants.[^15_1]

<div align="center">⁂</div>

[^15_1]: https://github.com/samuelgursky/davinci-resolve-mcp

[^15_2]: https://mcp.film/mcps/davinci-resolve/


---

# New Deep Findings: Proofcut, CutClaw, and the OTIO-Native Editing Wave

The strongest new discovery is **Proofcut**: a local-first, source-available AI editor whose central innovation is not clip selection but **render verification**—it renders the edit, transcribes the render, counts frames, and reports where the output disagrees with the intended timeline. This directly addresses the “AI said it edited the video, but did it actually?” reliability problem.[^16_1][^16_2][^16_3]

## Proofcut: OTIO-native, verifiable editing

**PUBLIC FACT**

- Proofcut is described as “an AI video editor that proves its cuts.” It takes recordings, produces a finished/mastered film, cuts by transcript, adds B-roll/cards/music/captions, and checks every render against the edit.[^16_2][^16_1]
- Its verification loop renders locally, transcribes the render, counts frames, and identifies where the file and edit disagree.[^16_1][^16_2]
- Its commands include `verify`, `frames`, and `hold check`; export supports loudness-targeted mastering, such as `-16` LUFS.[^16_2]
- It uses OpenTimelineIO as the timeline source of truth, JSON as the manifest format, and FFmpeg/MLT for rendering.[^16_4][^16_2]
- It exports `.kdenlive` or OTIO for finishing elsewhere.[^16_2]
- Runtime dependencies are listed as `mcp` and OpenTimelineIO; OTIO 0.18.1 provides wheels for macOS arm64/x86_64 and Windows.[^16_5]
- Every tool is also a CLI command, and it includes a browser workspace with an agent pane.[^16_6]
- Its prior-art document states that the specific niche—**OTIO as native source of truth behind MCP**—was unoccupied; it also says no prior path combined transcribe-the-render verification with frame-count verification.[^16_3]
- One directory labels it “source-available,” not necessarily OSI open source; license must be verified directly in the repository.[^16_6]

**LIKELY INFERENCE**

- Proofcut’s verification loop is a major missing piece in most AI clippers: it validates **output reality**, not merely tool-call success.
- Transcript-diff verification catches missing/incorrect narration, while frame counting catches timing/duration drift.
- OTIO-first architecture makes Proofcut especially relevant to IDEOGEN’s “AI output must be professionally editable” requirement.

**UNKNOWN**

- Exact license and commercial-use terms.
- Whether its render verification catches visual-only errors, such as wrong B-roll, bad reframing, or missing graphics.
- Whether it supports multi-candidate edit generation and preference learning.

**RECOMMENDATION: ADOPT the verification concept; PROTOTYPE with Proofcut or an original equivalent.**[^16_3][^16_1][^16_2]

## CutClaw: music-driven long-to-short agent

**PUBLIC FACT**

- CutClaw is an autonomous multi-agent framework that edits hours-long raw footage into meaningful short videos using multiple multimodal LLMs.[^16_7]
- Its agents are **Playwriter**, **Editor**, and **Reviewer**; they orchestrate storytelling and synchronize cuts with music beats.[^16_8]
- The paper is CC BY-NC-SA 4.0, and code is available at `GVCLab/CutClaw`.[^16_7]
- It targets cinematic montages and long-form-to-short transformation driven by music rhythm and user instructions.[^16_8][^16_7]

**LIKELY INFERENCE**

- CutClaw is the closest public research system to a full IDEOGEN-like pipeline: long source → narrative plan → edit → music sync → review.
- Its Playwriter/Editor/Reviewer split is a useful alternative to Crayotter’s Planner/Researcher/Executor model.
- Music-beat synchronization may be a major quality lever for short-form edits, especially Reels/TikTok.

**UNKNOWN**

- License terms for the code versus paper; CC BY-NC-SA is noncommercial for the paper, but code license must be checked separately.
- Whether its music synchronization generalizes beyond cinematic montage.
- Whether it supports branded captions, platform-specific exports, or editable OTIO output.

**RECOMMENDATION: STUDY deeply; PROTOTYPE only if code license permits.**[^16_7][^16_8]

## Other newly surfaced projects

| Project | What it does | Why it matters | License / risk | Recommendation |
| :-- | :-- | :-- | :-- | :-- |
| **storytold/filmcraft** | Rust-based nonlinear editor; UI, CLI, JSON control channel, and MCP server dispatch the same commands; OTIO round-trip with `metadata.filmcraft` | Strong architecture: one command layer for human UI, CLI, API, and agents | U | **STUDY** [^16_9] |
| **Kemerd/premiere-agent** | On-device preprocessing; LLM produces `edl.json`; exports to Premiere via OpenTimelineIO | Direct precedent for local preprocessing → structured EDL → Premiere handoff | U | **STUDY** [^16_10][^16_11] |
| **himuvai47/ghostcut-ai** | Local faceless-video automation: indexes footage, matches B-roll to narration, generates timelines, renders rough cuts with Ollama/Qwen/Whisper/FFmpeg | Direct precedent for narration-to-B-roll matching and rough-cut assembly | U | **STUDY** [^16_12] |
| **reason-machines/video-use-editor** | Lets coding agents edit by reading transcripts and timelines as structured text rather than raw frames | Useful agent-context strategy: text-first editing representation | U | **STUDY** [^16_13] |
| **AlexandreRL/claude-video-studio** | Claude Code automation for DaVinci Resolve Free using MCP + OTIO + command bridge + visual fallback | Alternative Resolve integration path, especially for free edition | U | **STUDY** [^16_14] |
| **burningion/video-editing-mcp** | Video Jungle MCP; creates an OTIO project and downloads it for opening in Resolve Studio | Early OTIO-to-Resolve agent workflow | U | **STUDY** [^16_15] |
| **diffusionstudio/editor** | “VS Code of video editing, built for agents”; app registers its own MCP server; CLI is an MCP client | Strong model for app-native MCP + CLI parity | U | **STUDY** [^16_16] |
| **MartinDelophy/ai-video-editor** | Local-first editor where creators and AI agents edit the same real timeline; includes agent skill and `edit-timeline-studio` | Direct precedent for shared human/agent timeline | U | **STUDY** [^16_17] |
| **OpenTimelineIO ecosystem** | Official wiki lists tools/projects using OTIO, including Proofcut | Best place to track OTIO-native editing tools | OTIO Apache-2.0; individual projects vary | **MONITOR** [^16_18] |

## Updated architecture insight: verify the render

Most systems validate the **plan** or the **tool call**. Proofcut validates the **rendered artifact**:

```text
Edit Blueprint
  → OTIO timeline
  → FFmpeg/MLT render
  → transcribe rendered audio
  → count rendered frames
  → compare against intended edit
  → report discrepancies
```

This creates three verification layers IDEOGEN should adopt:

1. **Plan verification** — Does the Edit Blueprint satisfy brief, coverage, pacing, and brand constraints?
2. **Execution verification** — Did each tool call produce the intended timeline delta?
3. **Render verification** — Does the exported file actually contain the intended speech, duration, frame count, captions, and audio?

Proofcut implements layer 3 unusually well.[^16_1][^16_3][^16_2]

## Updated TOP 10 technologies/repos

1. **Proofcut** — OTIO-native local editor with transcript/frame render verification; strongest new reliability blueprint.[^16_3][^16_1][^16_2]
2. **Kinocut / mcp-video** — guarded FFmpeg MCP, preflight validation, Video Receipts, repurposing packages.[^16_19][^16_20][^16_21]
3. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; 34 compound / 341–353 granular tools.[^16_22][^16_23][^16_24]
4. **CutClaw** — Playwriter/Editor/Reviewer multi-agent long-to-short editing with music synchronization.[^16_8][^16_7]
5. **VideoDB Director** — MIT agent framework with modular agents, tools, sessions, and VideoDB backend.[^16_25][^16_26][^16_27]
6. **Memories VEA** — MIT-0 conversational editing agent with tool chaining and exact clip retrieval.[^16_28][^16_29][^16_30]
7. **Crayotter** — traceable Planner/Researcher/Executor and Edit Blueprint architecture.[^16_31][^16_32]
8. **FireRed-OpenStoryline** — Style Skills, Agent Memory, and MCP implementation.[^16_33][^16_34]
9. **FilmCraft** — Rust NLE with unified UI/CLI/JSON/MCP command layer and OTIO round-trip.[^16_9]
10. **OpenTimelineIO** — canonical editable timeline representation.[^16_35]

## Updated TOP 10 IDEOGEN ideas

1. **Verify the render, not just the plan.** After export, transcribe audio, count frames, and compare against the intended edit.[^16_1][^16_2]
2. **Make OTIO the source of truth.** Every AI edit should be represented as an OTIO timeline, with MP4/XML/social exports as downstream artifacts.[^16_2][^16_3]
3. **Use a Playwriter → Editor → Reviewer loop.** Separate story planning, timeline assembly, and quality critique.[^16_7][^16_8]
4. **Attach B-roll to transcript phrases.** GhostCut and Proofcut both point toward phrase-level B-roll attachment rather than vague “contextual B-roll.”[^16_12][^16_2]
5. **Use music-beat synchronization as an explicit constraint.** CutClaw shows that beat alignment can drive long-to-short montage structure.[^16_8][^16_7]
6. **Build a unified command layer.** Let human UI, CLI, API, and MCP execute the same editing commands, following FilmCraft.[^16_9]
7. **Use an append-only edit graph.** Every AI action should be immutable, replayable, branchable, and auditable.[^16_36]
8. **Use Video Receipts for provenance.** Record request, inspected media, tool calls, guardrails, hashes, cleanup, and review state.[^16_20][^16_21]
9. **Use a text-first agent representation.** Let agents reason over transcript-plus-timeline structures rather than raw frames.[^16_13]
10. **Turn corrections into preference data.** Store approved/rejected candidates and textual feedback for Edit DNA learning.[^16_37]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^16_38][^16_39][^16_40]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^16_41][^16_42][^16_43]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow, now with official hosted MCP.[^16_44][^16_45][^16_46]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^16_47][^16_48][^16_49]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^16_50][^16_51][^16_52]

## Updated TOP 5 unsolved opportunities

1. **Render-level verification.** Proofcut is the clearest public example; commercial clippers generally do not prove that the exported file matches the intended edit.[^16_3][^16_1][^16_2]
2. **Craft-aware evaluation.** Timeline-Bench shows most agent failures are craft failures, not delivery failures.[^16_53]
3. **Phrase-level B-roll reasoning.** GhostCut and Proofcut point toward transcript-anchored B-roll, but commercial products mostly market generic contextual B-roll.[^16_12][^16_2]
4. **Music-aware narrative assembly.** CutClaw demonstrates beat-driven editing, but most clipping products treat music as an additive layer rather than a structural constraint.[^16_7][^16_8]
5. **Unified human/agent timeline.** FilmCraft and MartinDelophy’s editor show the direction; most commercial AI clippers still separate “AI output” from “human editing surface.”[^16_17][^16_9]

<span style="display:none">[^16_54][^16_55][^16_56][^16_57][^16_58][^16_59][^16_60][^16_61][^16_62][^16_63][^16_64][^16_65][^16_66][^16_67][^16_68][^16_69][^16_70][^16_71][^16_72][^16_73][^16_74][^16_75][^16_76]</span>

<div align="center">⁂</div>

[^16_1]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^16_2]: https://github.com/tydude001/proofcut/blob/main/README.md

[^16_3]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^16_4]: https://github.com/tydude001/proofcut

[^16_5]: https://github.com/tydude001/proofcut/blob/main/docs/plans/PORTABILITY.md

[^16_6]: https://awesome-mcp.tools/server/tydude001-proofcut

[^16_7]: https://arxiv.org/html/2603.29664v1

[^16_8]: https://x.com/HuggingPapers/status/2040224897188700299

[^16_9]: https://github.com/storytold/filmcraft

[^16_10]: https://github.com/Kemerd/premiere-agent

[^16_11]: https://github.com/Kemerd/premiere-agent/blob/main/install.sh

[^16_12]: https://github.com/himuvai47/ghostcut-ai

[^16_13]: https://github.com/reason-machines/trending-skills/blob/main/skills/video-use-editor/SKILL.md

[^16_14]: https://github.com/AlexandreRL/claude-video-studio

[^16_15]: https://github.com/burningion/video-editing-mcp

[^16_16]: https://github.com/diffusionstudio/editor

[^16_17]: https://github.com/MartinDelophy/ai-video-editor

[^16_18]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO/wiki/Tools-and-Projects-Using-OpenTimelineIO

[^16_19]: https://github.com/inematds/mcp-video

[^16_20]: https://kinocut.dev/receipt

[^16_21]: https://mcprepository.com/kyanitelabs/kinocut

[^16_22]: https://github.com/samuelgursky/davinci-resolve-mcp

[^16_23]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^16_24]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^16_25]: https://deepwiki.com/video-db/Director/1.2-key-concepts

[^16_26]: https://github.com/video-db/Director

[^16_27]: https://www.videodb.io/platform.md

[^16_28]: https://docs.memories.ai/visual-agents/overview

[^16_29]: https://github.com/Memories-ai-labs/vea-open-source

[^16_30]: https://clawhub.ai/shawnshenopeninterx/vea

[^16_31]: https://arxiv.org/html/2606.07636

[^16_32]: https://github.com/tentenco/awesome-video-agent-skills

[^16_33]: https://github.com/fireredteam/firered-openstoryline

[^16_34]: https://opendeer.net/en/repo/fireredteam/firered-openstoryline

[^16_35]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^16_36]: https://mcp.film/capabilities/local-post.md

[^16_37]: https://arxiv.org/html/2608.02694

[^16_38]: https://help.opus.pro/docs/article/9947095-clip-anything

[^16_39]: https://help.opus.pro/docs/article/clipanything-qa-1

[^16_40]: https://www.media.io/comparison/opusclip-review.html

[^16_41]: https://docs.vizard.ai/reference/submit

[^16_42]: https://docs.vizard.ai/docs/advanced

[^16_43]: https://valmera.io/blog/vizard-review

[^16_44]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^16_45]: https://mcp.film/stack/

[^16_46]: https://www.descript.com/blog/article/claude-mcp-servers

[^16_47]: https://www.submagic.co/api

[^16_48]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^16_49]: https://docs.submagic.co/api-reference/upload-project

[^16_50]: https://mcp.film/categories/editing-post/

[^16_51]: https://mcp.film/mcps/davinci-resolve/

[^16_52]: https://mcp.film/mcps/after-effects/

[^16_53]: https://papers.cool/arxiv/2609.35143

[^16_54]: https://github.com/danielrosehill/AI-Video-Tools

[^16_55]: https://pexo.ai/blog/openclaw-video-generation-skills-for-ai-agents-complete-setup-and-comparison-guide-9064

[^16_56]: https://github.com/noeltock/video-editor/blob/main/references/agentic-video-landscape.md

[^16_57]: https://github.com/Quriosity-agent/articles/blob/main/2026-03-03/vattention-video-editing-agent-en.md

[^16_58]: https://github.com/GVCLab/CutClaw

[^16_59]: https://www.allthingspm.app/resources/mcp-servers/io-github-tydude001-proofcut

[^16_60]: https://enterprisedna.co/directories/mcp/tydude001-proofcut/

[^16_61]: https://mcp-marketplace.io/server/io-github-tydude001-proofcut

[^16_62]: https://arxiv.org/pdf/2609.35143v1.pdf

[^16_63]: https://arxiv.org/html/2412.09513

[^16_64]: https://arxiv.org/html/2610.11037

[^16_65]: https://www.remotion.dev/docs/ai/skills

[^16_66]: https://github.com/Supersynergy/awesome-ai-video-editing

[^16_67]: https://github.com/c47-inc/mcp-film

[^16_68]: https://github.com/PhiloLabs/awesome-video-agents

[^16_69]: https://github.com/ABO3SKRALMASAOODI/awesome-ai-video-editing

[^16_70]: https://github.com/parkerluxu/Awesome-agent-cases/blob/main/collections/creative/ai-agent-video-audio-visual-generation-cases.en.md

[^16_71]: https://github.com/topics/video-generation

[^16_72]: https://github.com/ismael-joffroy-chandoutis/open-source-cinema/blob/master/Agent-Driven-Editing-2026.md

[^16_73]: https://github.com/KyaniteLabs/kinocut/blob/master/docs/AI_AGENT_DISCOVERY.md

[^16_74]: https://github.com/a1adams/mcp-servers-for-video-editing

[^16_75]: https://github.com/zhuyansen/awesome-claude-video-skills

[^16_76]: https://github.com/wentianli/awesome-video-editing


---

# New Territories: Human Editor Trajectories, Professional Evaluation Data, and Intent-to-Timeline Datasets

This pass found the most directly commercially usable training/evaluation data yet: **Contra Labs’ Premiere Video Editing Trajectories**—234 annotated steps from professional editors building vertical social reels in Premiere, released CC BY 4.0. It contains screenshots, first-person reasoning, structured actions, and executable grounding such as Premiere MCP calls, shortcuts, menu paths, or clicks.[^17_1][^17_2]

## Highest-value new datasets

### Contra Labs: Premiere Video Editing Trajectories

**PUBLIC FACT**

- The dataset contains 234 annotated steps across four computer-use trajectories, recorded in July 2026 on macOS.[^17_1]
- Professional editors built **vertical 9:16 social reels** in Adobe Premiere Pro.[^17_2][^17_1]
- Every step pairs:
    - a screenshot
    - first-person reasoning
    - a structured action
    - executable grounding: Premiere MCP tool call, keyboard shortcut, menu path, or coordinate click
    - a preferred execution path marking the most deterministic option.[^17_1]
- It is released under **CC BY 4.0** on Hugging Face.[^17_1]

**LIKELY INFERENCE**

- This is likely the best available public dataset for learning **professional human editing policy in an NLE**, rather than merely learning visual transformations.
- The “preferred execution path” field is especially valuable: it distinguishes deterministic tool calls from less reliable UI clicks.
- Because the tasks are vertical social reels, it is closer to IDEOGEN’s target domain than most academic video-editing datasets.

**UNKNOWN**

- Whether the four trajectories cover enough creator/style diversity for generalization.
- Whether the underlying Premiere projects/source footage are included or only screenshots/actions.
- Whether it can support training a vision-language action model or only retrieval/fine-tuning of editing policies.

**RECOMMENDATION: ADOPT for evaluation and policy-learning research; verify whether source media/projects are included before commercial training.**[^17_2][^17_1]

### Contra Labs: Video Detail Annotation

**PUBLIC FACT**

- This dataset contains 544 timestamped annotations from professional video editors on 15 AI-generated product videos from Veo 3.1, Adobe Firefly Video, and Grok Imagine.[^17_3]
- Annotations use five quality dimensions and severity ratings.[^17_3]
- It is CC BY 4.0 on Hugging Face.[^17_3]

**LIKELY INFERENCE**

- This is a strong source for building a **professional Critic rubric**: it captures how human editors describe and grade defects in AI video.
- Severity ratings can train a triage model: which defects block publication versus which are cosmetic.

**UNKNOWN**

- Exact five quality dimensions.
- Whether annotations are transferable from AI-generated video to edited source-footage output.
- Whether it includes timeline/editing defects as well as visual-generation defects.

**RECOMMENDATION: ADOPT for Critic rubric design and evaluation.**[^17_3]

### Audio-Video Engineering Agentic Tasks 1M

**PUBLIC FACT**

- The dataset contains 1,029,459 audio/video task operations, 156M prompt-only task tokens, and 459.8M generation tokens.[^17_4]
- It targets DAW/NLE environments and includes mid-session troubleshooting, dense conversational instructions, timeline reasoning, routing changes, sonic repair, color matching, and edit execution.[^17_4]
- It includes 25 professional archetypes and averages 127.75 words per instruction.[^17_4]
- Example tasks include precise vocal trimming, waveform inspection, and avoiding a plosive while cutting.[^17_5]
- The related broader Creative Professionals dataset has 1,070,917 operations across 36 creative/technical environments and is MIT licensed.[^17_5]

**LIKELY INFERENCE**

- This is useful for training or evaluating **instruction-to-tool-call** behavior in editing software, especially precise, multi-step operations.
- Its synthetic origin means it may be strong for tool-use reasoning but weak for real-world aesthetic judgment.
- The MIT license makes commercial experimentation unusually straightforward.

**UNKNOWN**

- Whether tasks include real footage, real NLE screenshots, or synthetic interface states.
- Whether “Video Editor” tasks include B-roll, hooks, captions, or social-specific constraints.
- Whether the 1M dataset is independently licensed from the broader Creative Professionals dataset.

**RECOMMENDATION: PROTOTYPE for tool-use and instruction-following evaluation; do not treat as evidence of aesthetic quality.**[^17_5][^17_4]

### reolyy-edit-intent-to-timeline

**PUBLIC FACT**

- Hugging Face lists `zarnite/reolyy-edit-intent-to-timeline` in its video-editing dataset filter, with about 1.2k rows/downloads and an April 18 update.[^17_6][^17_7][^17_8]
- Its name indicates an **edit intent → timeline** task formulation.[^17_6]

**LIKELY INFERENCE**

- This may be one of the few public datasets explicitly shaped around the IDEOGEN core problem: turning a creative intent into a structured timeline.
- If it contains source footage, intent, and timeline ground truth, it could be valuable for training or evaluating an Edit Blueprint generator.

**UNKNOWN**

- Exact schema, source-footage rights, timeline format, and license.
- Whether “timeline” means OTIO, Premiere XML, JSON, or another format.
- Whether it is real human data or synthetic.

**RECOMMENDATION: INSPECT immediately; potentially high value.**[^17_7][^17_6]

## Other newly surfaced datasets

| Dataset | Contents | IDEOGEN relevance | License | Recommendation |
| :-- | :-- | :-- | :-- | :-- |
| **VEFX-Bench v1.0** | 300 source videos, editing instructions, 9 task categories; instruction-following and render-quality dimensions. [^17_9] | Useful for edit-instruction evaluation, not timeline assembly | Frozen release; check dataset license | **STUDY** [^17_9] |
| **AVECompass** | 85 source videos, 190 English editing instructions spanning visual, audio, and joint audio-visual transformations. [^17_10] | Useful for multimodal edit-instruction evaluation | Check dataset card | **STUDY** [^17_10] |
| **RefVideo-6M** | Reference-based instructional video editing dataset. [^17_11] | Reference-conditioned Edit DNA research | Check dataset card | **STUDY** [^17_11] |
| **OpenVE-3M** | Large instruction-based editing dataset with global style transfer, background change, local add/remove/change, subtitle edits, multi-shot camera edit, and creative edit. [^17_12] | Broad edit-transform supervision; not social-clip specific | Check dataset card | **STUDY** [^17_12] |
| **Sora100K** | Text-to-video, single-turn editing, and multi-turn editing under unified metadata/analysis. [^17_13] | Useful for multi-turn revision research | Check dataset card | **STUDY** [^17_13] |
| **VIVID-10M** | 9.7M hybrid image/video local-editing samples with source/crop paths. [^17_14] | Local edit and crop/reframe research | Check dataset card | **STUDY** [^17_14] |
| **Ditto-1M** | 1M `(source video, instruction, edited video)` triplets synthesized via image-editor-guided in-context generation and VLM curation. [^17_15] | Large-scale edit-instruction supervision | Check dataset card | **STUDY** [^17_15] |
| **VPMEBench / MotionCoach** | 314 professional motion-editing tasks across 3 top-level, 10 second-level, and 25 leaf categories; includes ReAct trajectories with search/inspect/clip tool calls and self-checks. [^17_16] | Strong model for motion-edit agent trajectories and self-checking | Check dataset card | **STUDY** [^17_16] |
| **VEBench** | Real-world video-editing benchmark; annotators locate correct source video/timestamps and create semantic distractors. [^17_17] | Useful for source-moment retrieval and distractor evaluation | Check dataset card | **STUDY** [^17_17] |
| **philm_video_evals_1** | 10 external benchmark tasks for real-world video/film production workflows with machine-checkable rubrics; includes timeline assembly, trimming, overlays via FFmpeg. [^17_18] | Useful for agent evaluation harness design | Check dataset card | **STUDY** [^17_18] |

## New project/directory finds

| Project / directory | What it provides | IDEOGEN relevance | Recommendation |
| :-- | :-- | :-- | :-- |
| **ella-wang-opus/awesome-video-skills** | Video-first index of installable agent skills for research, scripting, storyboards, assets, motion design, editing, captions, audio, rendering, and QA. [^17_19] | Best new broad directory for agent skills | **MONITOR** |
| **AlonzoLeeeooo/awesome-video-generation** | Paper/resource collection for video generation. [^17_20] | Useful for generation-adjacent research, less for source-footage editing | **MONITOR** |
| **showlab/Kiwi-Edit** | Unified open-source framework for instruction-guided and reference-guided video editing; CSV training metadata; links OpenVE-Bench and RefVIE-Bench. [^17_21] | Reference for instruction/reference-conditioned editing architecture | **STUDY** [^17_21] |
| **VideoAgent** | Integrated agentic framework for long-form video planning, understanding, and versatile editing. [^17_22] | Research reference for long-form planning/multi-agent editing | **STUDY** [^17_22] |
| **mcp.film** | Agent-readable directory with 32 Editing \& Post servers, 17 official, 9 verified; structured registry and category pages. [^17_23][^17_24] | Best ongoing MCP ecosystem radar | **MONITOR** [^17_23][^17_24] |
| **Open Trusted Data Initiative** | Dataset catalog emphasizing license metadata; reports many datasets lack licenses. [^17_25] | Useful for dataset-license diligence | **MONITOR** [^17_25] |

## New key insight: human trajectories beat synthetic edit pairs

Most public video-editing datasets optimize for **visual transformation**: source video → instruction → edited video. That is useful for generative editing, but IDEOGEN needs **editorial policy**: which parts to keep, discard, reorder, emphasize, caption, score, and illustrate.

The newly found datasets split cleanly:


| Data type | Examples | Best use |
| :-- | :-- | :-- |
| **Visual edit pairs** | OpenVE-3M, Ditto-1M, VIVID-10M, RefVideo-6M | Generative editing, object/background/style changes |
| **Instruction benchmarks** | VEFX-Bench, AVECompass, VEBench | Evaluate instruction following and edit quality |
| **Professional editor trajectories** | Contra Labs Premiere trajectories | Learn/evaluate real NLE editing policy |
| **Professional critique data** | Contra Labs Video Detail Annotation | Build severity-aware Critic rubrics |
| **Synthetic tool-use tasks** | Audio-Video Engineering Agentic Tasks 1M | Train/evaluate instruction-to-tool-call behavior |
| **Raw-to-final benchmarks** | Timeline-Bench, Agent-based Video Trimming | Evaluate end-to-end editorial assembly |

## Updated TOP 10 datasets/resources

1. **Contra Labs Premiere Video Editing Trajectories** — 234 professional editor steps for vertical reels; CC BY 4.0; strongest human-policy dataset.[^17_2][^17_1]
2. **Contra Labs Video Detail Annotation** — 544 professional timestamped critiques with severity ratings; CC BY 4.0.[^17_3]
3. **Timeline-Bench** — 56 raw-footage-to-final-cut tasks, verifier, rubrics, and human reference scores.[^17_26][^17_27][^17_28]
4. **Audio-Video Engineering Agentic Tasks 1M** — 1.03M synthetic DAW/NLE agent operations; MIT for related broader dataset.[^17_4][^17_5]
5. **reolyy-edit-intent-to-timeline** — likely intent-to-timeline dataset; inspect schema/license immediately.[^17_7][^17_6]
6. **RefVideo-6M** — reference-based instructional editing dataset.[^17_11]
7. **OpenVE-3M** — large instruction-based editing dataset.[^17_12]
8. **Sora100K** — multi-turn video creation/editing metadata and analysis resource.[^17_13]
9. **VPMEBench / MotionCoach** — professional motion-editing tasks and ReAct tool trajectories.[^17_16]
10. **VEFX-Bench** — 300-video instruction-following and render-quality benchmark.[^17_9]

## Updated TOP 10 IDEOGEN ideas

1. **Build an Editor Trajectory format.** Store screenshot, intent, reasoning, structured action, executable grounding, preferred path, and outcome for every human correction.
2. **Train a Critic on professional severity language.** Use Contra Labs’ annotations to distinguish publication-blocking defects from cosmetic issues.[^17_3]
3. **Build a vertical-reel evaluation suite.** Prioritize 9:16 social-reel tasks over generic cinematic benchmarks.[^17_2][^17_1]
4. **Use preferred execution paths.** Prefer deterministic MCP/API actions over coordinate clicks when available.[^17_1]
5. **Create an intent-to-timeline benchmark.** Use `reolyy-edit-intent-to-timeline` as a starting point, then build a proprietary, rights-cleared version.[^17_6][^17_7]
6. **Train a dual-head editor:** one head predicts keeps/removals; another predicts narrative order, emphasis, captions, B-roll, and audio.
7. **Use professional editor reasoning as supervision.** First-person editor thoughts can teach the model *why* an edit decision was made, not only what action occurred.[^17_1]
8. **Evaluate edit exclusivity.** Borrow VEFX-Bench’s idea: an edit should affect the requested element without damaging unrelated content.[^17_29][^17_9]
9. **Build multi-turn revision evaluation.** Use Sora100K’s multi-turn editing framing to test whether IDEOGEN improves after feedback rather than regenerating blindly.[^17_13]
10. **Use synthetic tool-use data only for mechanics.** Use human editor trajectories and human preference data for taste, pacing, and craft.[^17_4][^17_1][^17_3]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^17_30][^17_31][^17_32]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^17_33][^17_34][^17_35]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow, now with official hosted MCP.[^17_36][^17_37][^17_38]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^17_39][^17_40][^17_41]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^17_42][^17_43][^17_44]

## Updated TOP 5 unsolved opportunities

1. **Professional editor-policy learning.** Contra Labs’ Premiere trajectories are a rare public starting point; no reviewed commercial clipper appears to expose or learn from this type of data.[^17_2][^17_1]
2. **Severity-aware craft criticism.** Contra Labs’ annotation dataset provides a concrete path to human-calibrated defect triage.[^17_3]
3. **Intent-to-timeline generation.** `reolyy-edit-intent-to-timeline` suggests the task is emerging, but no reviewed commercial product clearly exposes a structured intent→blueprint→timeline contract.[^17_7][^17_6]
4. **Render-level verification.** Proofcut’s transcript/frame verification remains rare in commercial clippers.[^17_45][^17_46][^17_47]
5. **Rights-cleared, vertical-social training data.** Most public datasets are generative/cinematic; few combine source footage, professional edits, vertical social context, and clear commercial licensing.[^17_9][^17_12][^17_1]

<span style="display:none">[^17_48][^17_49][^17_50][^17_51][^17_52][^17_53][^17_54][^17_55][^17_56][^17_57][^17_58][^17_59][^17_60][^17_61][^17_62][^17_63][^17_64][^17_65][^17_66]</span>

<div align="center">⁂</div>

[^17_1]: https://contralabs.com/research/video-editing-trajectories

[^17_2]: https://contralabs.com/research

[^17_3]: https://contralabs.com/research/video-detail-annotation

[^17_4]: https://www.imsuperintelligence.ai/ai-training-datasets/

[^17_5]: https://huggingface.co/datasets/yatin-superintelligence/Creative-Professionals-Agentic-Tasks-1M

[^17_6]: https://huggingface.co/datasets?other=video-editing

[^17_7]: https://huggingface.co/datasets?other=video-editing\&p=0\&sort=trending

[^17_8]: https://huggingface.co/datasets?other=video-editing,

[^17_9]: https://huggingface.co/datasets/xiangbog/VEFX-Bench

[^17_10]: https://huggingface.co/datasets/avecompass/avecompass

[^17_11]: https://huggingface.co/datasets/RefVideo6M/RefVideo6M

[^17_12]: https://huggingface.co/datasets/Lewandofski/OpenVE-3M

[^17_13]: https://huggingface.co/datasets/ysicong/Sora100K

[^17_14]: https://huggingface.co/datasets/KlingTeam/VIVID-10M

[^17_15]: https://arxiv.org/html/2608.14790v3

[^17_16]: https://arxiv.org/html/2610.12963

[^17_17]: https://arxiv.org/html/2605.03276v1

[^17_18]: https://huggingface.co/datasets/ameddserM/philm_video_evals_1

[^17_19]: https://github.com/ella-wang-opus/awesome-video-skills

[^17_20]: https://github.com/AlonzoLeeeooo/awesome-video-generation

[^17_21]: https://github.com/showlab/Kiwi-Edit

[^17_22]: https://www.alphaxiv.org/abs/2606.23327

[^17_23]: https://mcp.film/for-agents/

[^17_24]: https://mcp.film/pulse/

[^17_25]: https://the-ai-alliance.github.io/open-trusted-data-initiative/catalog/

[^17_26]: https://arxiv.org/html/2609.35143v1

[^17_27]: https://timelinebench.tensortest.com/access

[^17_28]: https://papers.cool/arxiv/2609.35143

[^17_29]: https://www.alphaxiv.org/abs/2604.16272v1

[^17_30]: https://help.opus.pro/docs/article/9947095-clip-anything

[^17_31]: https://help.opus.pro/docs/article/clipanything-qa-1

[^17_32]: https://www.media.io/comparison/opusclip-review.html

[^17_33]: https://docs.vizard.ai/reference/submit

[^17_34]: https://docs.vizard.ai/docs/advanced

[^17_35]: https://valmera.io/blog/vizard-review

[^17_36]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^17_37]: https://mcp.film/stack/

[^17_38]: https://www.descript.com/blog/article/claude-mcp-servers

[^17_39]: https://www.submagic.co/api

[^17_40]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^17_41]: https://docs.submagic.co/api-reference/upload-project

[^17_42]: https://mcp.film/categories/editing-post/

[^17_43]: https://mcp.film/mcps/davinci-resolve/

[^17_44]: https://mcp.film/mcps/after-effects/

[^17_45]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^17_46]: https://github.com/tydude001/proofcut/blob/main/README.md

[^17_47]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^17_48]: https://arxiv.org/html/2603.17989v1

[^17_49]: https://arxiv.org/html/2608.20910v1

[^17_50]: https://arxiv.org/html/2604.10456v1

[^17_51]: https://arxiv.org/html/2605.06535v1

[^17_52]: https://huggingface.co/datasets/yatin-superintelligence/Audio-Video-Engineering-Agentic-Tasks-1M

[^17_53]: https://arxiv.org/html/2608.27123

[^17_54]: https://huggingface.co/papers/2508.09123

[^17_55]: https://github.com/huggingface/datasets/blob/main/LICENSE

[^17_56]: https://contralabs.com/research/creative-photoshop-design-trajectories

[^17_57]: https://huggingface.co/docs/hub/datasets-overview

[^17_58]: https://huggingface.co/docs/hub/en/repositories-licenses

[^17_59]: https://huggingface.co/datasets?license=license:cc0-1.0

[^17_60]: https://huggingface.co/docs/hub/repositories-licenses

[^17_61]: https://arxiv.org/html/2603.29664v1

[^17_62]: https://arxiv.org/html/2610.11770

[^17_63]: https://arxiv.org/html/2608.26101v1

[^17_64]: https://arxiv.org/html/2610.01884v1

[^17_65]: https://github.com/ABO3SKRALMASAOODI/awesome-ai-video-editing

[^17_66]: https://github.com/wentianli/awesome-video-editing


---

# More New Finds: Descript Editor Trajectories, FineVideo, and the Human-Data Layer

The biggest new discovery is **Contra Labs’ Descript Video-Editing Trajectories**: 803 rows of long-horizon editing sessions with narration-grounded reasoning, released CC BY 4.0. Together with its 234-step Premiere dataset, this gives IDEOGEN two complementary sources of professional editor behavior: **transcript-native editing** and **NLE timeline editing**.[^18_1][^18_2]

## Contra Labs: Descript editor trajectories

**PUBLIC FACT**

- Contra Labs’ Creative Ad Design dataset page references a **Descript video-editing computer-use trajectories** dataset containing long-horizon editing sessions with narration-grounded reasoning.[^18_1]
- Contra’s founder index lists the dataset with **803 rows** and 286 downloads.[^18_2]
- The related Premiere Video-Editing Trajectories dataset has 234 rows and 686 downloads.[^18_2]
- Both are positioned as professional-editor computer-use data, complementing Contra’s broader creative-AI evaluation work.[^18_1][^18_2]

**LIKELY INFERENCE**

- The Descript dataset likely captures transcript-driven editing decisions: selecting/removing spoken content, restructuring narrative, adding captions/effects, and reviewing output.
- Combined with the Premiere dataset, it can support two distinct policy models:
    - **Story editor:** transcript/intent → keep/remove/reorder → rough cut
    - **Timeline finisher:** rough cut → B-roll, captions, pacing, audio, graphics, export
- “Narration-grounded reasoning” suggests the data may include the editor’s rationale, not merely UI actions.

**UNKNOWN**

- Exact schema, screenshots, action format, and whether full project files/source media are included.
- Whether the Descript trajectories use the browser app, desktop app, or API/MCP.
- Whether the 803 rows are steps, events, or complete sessions.

**RECOMMENDATION: INSPECT immediately; potentially ADOPT for evaluation and policy-learning research.**[^18_2][^18_1]

## FineVideo: best large-scale narrative understanding dataset

**PUBLIC FACT**

- FineVideo contains 43,751 Creative Commons YouTube videos, averaging 4.7 minutes each, totaling about 3,425 hours.[^18_3][^18_4]
- It covers 122 categories and includes transcriptions sourced through YouTube-Commons.[^18_4][^18_3]
- Its annotations include:
    - scenes with start/end timestamps
    - characters
    - activities and timestamps
    - props and timestamps
    - **video editing details and their start/end timestamps**
    - storylines, plot structure, Q\&A, and trimming suggestions.[^18_5]
- It focuses on mood analysis, storytelling, and media edition in multimodal settings.[^18_6][^18_3]
- The underlying videos are CC-BY, but usage must follow each original video’s license, including attribution.[^18_3][^18_4]
- One third-party trust analysis reports the Hugging Face license field as unspecified and recommends verification before commercial use.[^18_7]

**LIKELY INFERENCE**

- FineVideo is probably the best large-scale public resource for learning **narrative structure and editing semantics**: scene boundaries, character/activity/prop timing, and editing-event timing.
- Its trimming suggestions may provide weak supervision for “what to remove,” though they are not necessarily professional final-edit ground truth.
- Its CC-BY-derived media means IDEOGEN must preserve attribution and check per-video license terms.

**UNKNOWN**

- Exact schema and quality of “video editing details.”
- Whether trimming suggestions are human-authored, model-generated, or hybrid.
- Whether commercial redistribution of derived datasets is permitted for every source video.

**RECOMMENDATION: ADOPT for narrative-understanding pretraining/evaluation; use cautiously for commercial training due to per-video license diligence.**[^18_5][^18_7][^18_3]

## OmniVideo-100K: entity-anchored scripting

**PUBLIC FACT**

- OmniVideo-100K transforms raw videos into structured scripts containing:
    - a video summary
    - a main entity list
    - segment-wise audio-visual descriptions with timestamps.[^18_8]

**LIKELY INFERENCE**

- This is a useful blueprint for IDEOGEN’s **source-memory schema**: entity list + timestamped audio-visual segments + summary.
- Entity anchoring could improve B-roll retrieval: retrieve footage connected to the same person, product, place, or concept as the current narrative beat.

**UNKNOWN**

- License, annotation quality, and whether it includes editorial decisions rather than only descriptions.
- Whether it supports long-form source videos and social-short outputs.

**RECOMMENDATION: STUDY.**[^18_8]

## Agentic editing collaboration pattern

**PUBLIC FACT**

- `roysahar11/agentic-video-editing-collab` provides agent skills for collaborating with human editors in Premiere Pro and DaVinci Resolve through FFmpeg previews and FCP XML round-trips.[^18_9]
- It has been tested with Claude Code and Premiere Pro.[^18_9]
- Its FCP 7 XML format is also imported by DaVinci Resolve, Final Cut Pro 7, Avid Media Composer with caveats, and other xmeml v5-compatible apps.[^18_9]
- Its skill documentation describes FFmpeg previews of an OTIO timeline for quick chat-based iteration without opening the NLE.[^18_10]

**LIKELY INFERENCE**

- This project demonstrates a practical **human-in-the-loop loop**: agent proposes OTIO/FCPXML → FFmpeg renders a quick preview → human editor reviews → NLE receives the timeline.
- FCPXML is a pragmatic interoperability bridge across Premiere, Resolve, Final Cut, and Avid.

**UNKNOWN**

- License, maturity, and reliability of FCPXML round-tripping.
- Whether it preserves effects, captions, color, audio automation, and multicam structures.

**RECOMMENDATION: STUDY / PROTOTYPE for human-editor handoff.**[^18_10][^18_9]

## Updated dataset landscape

| Dataset | What it uniquely provides | Best IDEOGEN use | License | Recommendation |
| :-- | :-- | :-- | :-- | :-- |
| **Contra Labs Descript trajectories** | 803 rows of long-horizon, narration-grounded editor sessions | Transcript-native editing policy and critique | CC BY 4.0 | **INSPECT / ADOPT for research** [^18_1][^18_2] |
| **Contra Labs Premiere trajectories** | 234 professional editor steps for vertical reels; screenshots, reasoning, actions, executable grounding | NLE editing policy and vertical-social evaluation | CC BY 4.0 | **ADOPT for research** [^18_11][^18_12] |
| **Contra Labs Video Detail Annotation** | 544 timestamped professional critiques with severity ratings | Critic rubric and defect triage | CC BY 4.0 | **ADOPT for evaluation** [^18_13] |
| **FineVideo** | 43,751 videos / 3,425 hours; scenes, characters, activities, props, editing details, storylines, trimming suggestions | Narrative understanding and weak edit supervision | CC-BY-derived; per-video diligence | **ADOPT for pretraining/eval with care** [^18_3][^18_5] |
| **OmniVideo-100K** | Entity-anchored scripts: summary, entities, timestamped audio-visual segments | Source-memory schema and B-roll retrieval | Check card | **STUDY** [^18_8] |
| **Audio-Video Engineering Agentic Tasks 1M** | 1.03M synthetic DAW/NLE agent operations; precise tool-use tasks | Tool-use and instruction-following evaluation | MIT for related broader dataset | **PROTOTYPE** [^18_14][^18_15] |
| **reolyy-edit-intent-to-timeline** | Likely intent-to-timeline pairs | Direct IDEOGEN core-task supervision | Check card | **INSPECT** [^18_16][^18_17] |
| **Timeline-Bench** | 56 raw-footage-to-final-cut tasks; verifier, rubrics, human reference scores | End-to-end editorial evaluation | Apache-2.0 code/tasks; restricted media | **ADOPT methodology** [^18_18][^18_19][^18_20] |
| **VEFX-Bench** | 300 videos; instruction-following and render-quality dimensions | Edit-instruction evaluation | Check card | **STUDY** [^18_21] |
| **AVECompass** | 85 videos; 190 visual/audio/joint editing instructions | Multimodal edit-instruction evaluation | Check card | **STUDY** [^18_22] |
| **RefVideo-6M** | Reference-based instructional editing | Reference-conditioned Edit DNA research | Check card | **STUDY** [^18_23] |
| **OpenVE-3M** | Large instruction-based editing dataset | Broad edit-transform supervision | Check card | **STUDY** [^18_24] |
| **Sora100K** | Text-to-video, single-turn, and multi-turn editing metadata | Multi-turn revision research | Check card | **STUDY** [^18_25] |
| **VIVID-10M** | 9.7M hybrid image/video local-editing samples with source/crop paths | Reframing/local-edit research | Check card | **STUDY** [^18_26] |
| **VPMEBench / MotionCoach** | 314 professional motion-editing tasks; ReAct trajectories with search/inspect/clip/self-check | Motion-edit agent trajectories | Check card | **STUDY** [^18_27] |

## Updated TOP 10 datasets/resources

1. **Contra Labs Descript Video-Editing Trajectories** — 803 rows; long-horizon, narration-grounded editor sessions.[^18_1][^18_2]
2. **Contra Labs Premiere Video-Editing Trajectories** — 234 professional steps for vertical reels; executable grounding.[^18_11][^18_12]
3. **Contra Labs Video Detail Annotation** — 544 professional timestamped critiques with severity.[^18_13]
4. **FineVideo** — 43,751 videos / 3,425 hours; scenes, characters, activities, props, editing details, storylines, trimming suggestions.[^18_3][^18_5]
5. **Timeline-Bench** — 56 realistic raw-footage-to-final-cut tasks; verifier and human reference scores.[^18_18][^18_19][^18_20]
6. **reolyy-edit-intent-to-timeline** — likely intent-to-timeline supervision; inspect immediately.[^18_16][^18_17]
7. **Audio-Video Engineering Agentic Tasks 1M** — 1.03M synthetic DAW/NLE agent operations.[^18_14][^18_15]
8. **RefVideo-6M** — reference-based instructional editing.[^18_23]
9. **Sora100K** — multi-turn video creation/editing metadata and analysis.[^18_25]
10. **VPMEBench / MotionCoach** — professional motion-editing tasks and ReAct trajectories.[^18_27]

## Updated TOP 10 IDEOGEN ideas

1. **Build an Editor Trajectory format.** Capture screenshot, intent, reasoning, structured action, executable grounding, preferred path, and outcome.
2. **Use Contra’s Descript + Premiere data as complementary supervision.** One teaches transcript-native story editing; the other teaches NLE timeline finishing.[^18_11][^18_1]
3. **Build a severity-aware Critic.** Use professional annotations to distinguish publication-blocking defects from cosmetic issues.[^18_13]
4. **Train a narrative-memory model.** Use FineVideo-style scenes, characters, activities, props, and editing-event timestamps to understand source footage.[^18_5]
5. **Use entity-anchored retrieval.** Link B-roll to the same person, product, place, or concept as the current narrative beat.[^18_8]
6. **Build a vertical-reel evaluation suite.** Prioritize 9:16 social-reel tasks over generic cinematic benchmarks.[^18_12][^18_11]
7. **Use preferred execution paths.** Prefer deterministic MCP/API actions over coordinate clicks when available.[^18_11]
8. **Build an intent-to-timeline benchmark.** Use `reolyy-edit-intent-to-timeline` as a starting point, then create a rights-cleared proprietary version.[^18_17][^18_16]
9. **Use FFmpeg previews for fast human review.** Render an OTIO/FCPXML preview before committing to a full NLE round-trip.[^18_10][^18_9]
10. **Use multi-turn revision evaluation.** Test whether IDEOGEN improves after feedback rather than regenerating blindly.[^18_25]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^18_28][^18_29][^18_30]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^18_31][^18_32][^18_33]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow, now with official hosted MCP.[^18_34][^18_35][^18_36]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^18_37][^18_38][^18_39]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^18_40][^18_41][^18_42]

## Updated TOP 5 unsolved opportunities

1. **Professional editor-policy learning.** Contra Labs’ Descript and Premiere trajectories are rare public starting points; no reviewed commercial clipper appears to expose or learn from this type of data.[^18_2][^18_11][^18_1]
2. **Severity-aware craft criticism.** Contra Labs’ annotation dataset provides a concrete path to human-calibrated defect triage.[^18_13]
3. **Narrative-memory-driven B-roll.** FineVideo and OmniVideo-100K point toward entity/time-aware source understanding; commercial B-roll remains mostly generic/contextual.[^18_5][^18_8]
4. **Render-level verification.** Proofcut’s transcript/frame verification remains rare in commercial clippers.[^18_43][^18_44][^18_45]
5. **Rights-cleared vertical-social training data.** Most public datasets are generative/cinematic; few combine source footage, professional edits, vertical social context, and clear commercial licensing.[^18_21][^18_24][^18_11]

<span style="display:none">[^18_46][^18_47][^18_48][^18_49][^18_50][^18_51][^18_52][^18_53][^18_54][^18_55][^18_56][^18_57][^18_58][^18_59][^18_60][^18_61][^18_62][^18_63][^18_64][^18_65][^18_66]</span>

<div align="center">⁂</div>

[^18_1]: https://huggingface.co/datasets/contralabs/creative-ad-design-dataset

[^18_2]: https://www.get-ben.com/

[^18_3]: https://huggingface.co/datasets/HuggingFaceFV/finevideo/blob/main/README.md

[^18_4]: https://huggingface.co/datasets/HuggingFaceFV/finevideo/resolve/main/README.md?download=true

[^18_5]: https://huggingface.co/blog/fine-video

[^18_6]: https://huggingface.co/datasets/HuggingFaceFV/finevideo

[^18_7]: https://nerq.ai/dataset/finevideo

[^18_8]: https://huggingface.co/datasets/MiG-NJU/OmniVideo-100K

[^18_9]: https://github.com/roysahar11/agentic-video-editing-collab

[^18_10]: https://github.com/roysahar11/agentic-video-editing-collab/blob/main/fcp-xml/SKILL.md

[^18_11]: https://contralabs.com/research/video-editing-trajectories

[^18_12]: https://contralabs.com/research

[^18_13]: https://contralabs.com/research/video-detail-annotation

[^18_14]: https://www.imsuperintelligence.ai/ai-training-datasets/

[^18_15]: https://huggingface.co/datasets/yatin-superintelligence/Creative-Professionals-Agentic-Tasks-1M

[^18_16]: https://huggingface.co/datasets?other=video-editing

[^18_17]: https://huggingface.co/datasets?other=video-editing\&p=0\&sort=trending

[^18_18]: https://arxiv.org/html/2609.35143v1

[^18_19]: https://timelinebench.tensortest.com/access

[^18_20]: https://papers.cool/arxiv/2609.35143

[^18_21]: https://huggingface.co/datasets/xiangbog/VEFX-Bench

[^18_22]: https://huggingface.co/datasets/avecompass/avecompass

[^18_23]: https://huggingface.co/datasets/RefVideo6M/RefVideo6M

[^18_24]: https://huggingface.co/datasets/Lewandofski/OpenVE-3M

[^18_25]: https://huggingface.co/datasets/ysicong/Sora100K

[^18_26]: https://huggingface.co/datasets/KlingTeam/VIVID-10M

[^18_27]: https://arxiv.org/html/2610.12963

[^18_28]: https://help.opus.pro/docs/article/9947095-clip-anything

[^18_29]: https://help.opus.pro/docs/article/clipanything-qa-1

[^18_30]: https://www.media.io/comparison/opusclip-review.html

[^18_31]: https://docs.vizard.ai/reference/submit

[^18_32]: https://docs.vizard.ai/docs/advanced

[^18_33]: https://valmera.io/blog/vizard-review

[^18_34]: https://help.descript.com/getting-started/underlord-beta-your-ai-co-editor-in-descript

[^18_35]: https://mcp.film/stack/

[^18_36]: https://www.descript.com/blog/article/claude-mcp-servers

[^18_37]: https://www.submagic.co/api

[^18_38]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^18_39]: https://docs.submagic.co/api-reference/upload-project

[^18_40]: https://mcp.film/categories/editing-post/

[^18_41]: https://mcp.film/mcps/davinci-resolve/

[^18_42]: https://mcp.film/mcps/after-effects/

[^18_43]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^18_44]: https://github.com/tydude001/proofcut/blob/main/README.md

[^18_45]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^18_46]: https://github.com/ismael-joffroy-chandoutis/open-source-cinema/blob/master/Generative-Pipeline-March-2026.md

[^18_47]: https://github.com/msitarzewski/agency-agents/blob/main/marketing/marketing-short-video-editing-coach.md

[^18_48]: https://huggingface.co/datasets/cy0307/awesome-egocentric-atlas

[^18_49]: https://huggingface.co/datasets/HuggingFaceFV/finevideo/tree/main

[^18_50]: https://huggingface.co/datasets/MBZUAI/Omni-Sets

[^18_51]: https://www.linkedin.com/posts/vaibhavs10_finevideo-is-here-66m-words-across-43k-activity-7240017852483665923-6kxw

[^18_52]: https://github.com/huggingface/fineVideo

[^18_53]: https://huggingface.co/HuggingFaceFV/datasets

[^18_54]: https://huggingface.co/datasets

[^18_55]: https://contralabs.com/research/ad-creative-design-dataset

[^18_56]: https://huggingface.co/api/resolve-cache/spaces/HuggingFaceFV/FineVideo-Explorer/88962c630c0b8a7808666068b39bf7a20e915b19/app.py?download=true\&etag="63ad9b18d0e750219fa723de2ff43f7ce7baedf9"

[^18_57]: https://huggingface.co/datasets?other=advertising

[^18_58]: https://contralabs.com/research/human-creativity-benchmark

[^18_59]: https://huggingface.co/datasets?other=agent-trajectories

[^18_60]: https://github.com/tentenco/awesome-video-agent-skills

[^18_61]: https://github.com/ABO3SKRALMASAOODI/awesome-ai-video-editing

[^18_62]: https://github.com/ismael-joffroy-chandoutis/open-source-cinema/blob/master/Agent-Driven-Editing-2026.md

[^18_63]: https://github.com/Kemerd/premiere-agent

[^18_64]: https://github.com/noeltock/video-editor/blob/main/references/agentic-video-landscape.md

[^18_65]: https://github.com/storytold/filmcraft

[^18_66]: https://github.com/danielrosehill/AI-Video-Tools


---

# More Findings: Descript MCP Internals and the Human-Data Layer

The strongest new conclusion is that **Descript’s official MCP is now a first-class agent editing surface**, not merely an API wrapper. It supports OAuth, media import, project creation, Underlord natural-language edits, Drive/project/media search, composition targeting, job tracking/cancellation, and web publishing. This makes Descript both a competitor and a highly useful integration target for IDEOGEN’s human-in-the-loop workflow.[^19_1][^19_2][^19_3]

## Descript MCP: exact capability surface

**PUBLIC FACT**

- The official `descriptinc/descript-mcp` plugin supports Cursor, Claude Code, and Antigravity; it lets an agent import media, create projects, and edit video/audio by editing text.[^19_1]
- Included skills are:
    - `create-video`: create a project from media files or URLs
    - `edit-project`: edit an existing project using AI-powered natural language.[^19_1]
- Authentication uses OAuth; the user signs in and selects which Drive the agent can access.[^19_1]
- The repository is Apache-2.0, but use of the hosted Descript MCP server/API remains subject to Descript’s Terms of Service; external contributions are not currently accepted.[^19_1]
- Official documentation says agents can:
    - import media
    - edit with Underlord
    - search Drive for projects, folders, layout packs, and media files
    - organize projects into folders
    - target compositions
    - publish to a Descript web link
    - track or cancel jobs.[^19_2]
- Descript’s marketing page says agents can make clips, add captions, clean audio, and pull transcripts without opening the app.[^19_3]

**LIKELY INFERENCE**

- Descript’s MCP is likely the best hosted reference for **transcript-native agent editing**: the agent operates on text and project state rather than raw frame pixels.
- Its `edit-project` skill likely delegates to Underlord actions, meaning the agent does not need to construct low-level timeline operations for common cleanup/editing tasks.
- Drive-level search over projects, folders, layout packs, and media suggests Descript is moving toward a searchable creative asset graph.

**UNKNOWN**

- Exact MCP tool list and whether it exposes structured timeline/composition state.
- Whether `edit-project` returns a structured edit plan or only a completed project/job.
- Whether agents can create multiple candidate compositions from one source project.
- Rate limits, credit consumption, and enterprise controls.

**RECOMMENDATION: BENCHMARK and integrate as an optional human-in-the-loop destination; do not make it IDEOGEN’s core execution engine.**[^19_2][^19_3][^19_1]

## Contra Labs datasets: confirmed names and scale

**PUBLIC FACT**

- Hugging Face confirms three related Contra Labs datasets:
    - `contralabs/premiere-video-editing-trajectories` — 234 rows
    - `contralabs/descript-video-editing-trajectories` — 803 rows
    - `contralabs/photoshop-creative-design-trajectories`.[^19_4][^19_5][^19_6]
- The Descript dataset was updated within the last 17 days in one Hugging Face view and within six days in another, indicating active maintenance or metadata updates.[^19_7][^19_8]
- The Premiere dataset has 234 rows, 906 downloads, and 11 likes in one snapshot.[^19_5]
- The Descript dataset has 803 rows, 108 downloads, and 1 like in one snapshot.[^19_7]
- Both datasets are associated with Hugging Face dataset topic filters including `video-editing`, `agent-trajectories`, and `vlm`.[^19_6][^19_8][^19_5][^19_7]

**LIKELY INFERENCE**

- The datasets are likely structured as agent/computer-use trajectories rather than simple video-edit pairs.
- Their presence under both `video-editing` and `agent-trajectories` suggests they are intended for training or evaluating tool-using creative agents.
- The Premiere dataset’s larger download count may reflect stronger interest in NLE automation; the Descript dataset’s larger row count may reflect finer-grained transcript-native actions.

**UNKNOWN**

- Exact columns, trajectory boundaries, screenshot coverage, and license field on each dataset card.
- Whether the datasets include executable grounding for every step.
- Whether they can be used to train commercial models without additional restrictions.

**RECOMMENDATION: INSPECT both dataset cards and license fields immediately; ADOPT for evaluation and policy-learning research if terms permit.**[^19_8][^19_4][^19_5][^19_7]

## New agent-skill pattern: human final polish

**PUBLIC FACT**

- Community Claude Code video-editing skills describe a six-layer workflow:

1. Capture
2. Transcribe
3. Rough cut
4. B-roll/visual augmentation
5. Audio/music
6. Final polish in Descript or CapCut.[^19_9][^19_10]
- Those skills explicitly assign final pacing, caption cleanup, color grading, audio mixing, and platform export to a human/traditional-editor layer.[^19_10][^19_9]
- They characterize Descript/CapCut as strong for final pacing and polish but manual and not fully automatable.[^19_10]

**LIKELY INFERENCE**

- The community has already converged on a layered workflow similar to IDEOGEN’s likely architecture: automation handles mechanical work; humans handle taste and final approval.
- The explicit separation of “rough cut” from “final polish” supports IDEOGEN’s proposed Edit Blueprint → Candidate Edit → Human Review → Final Render flow.

**UNKNOWN**

- Whether these community skills are production-quality.
- Whether they encode measurable quality gates or only prompt guidance.

**RECOMMENDATION: STUDY as UX/workflow evidence; do not adopt prompts uncritically.**[^19_9][^19_10]

## Updated dataset hierarchy

| Tier | Resource | What it teaches | Commercial usability |
| :-- | :-- | :-- | :-- |
| **Tier 1: Professional editor policy** | Contra Descript trajectories, Contra Premiere trajectories | Human editing decisions, reasoning, tool use, vertical-reel workflow | CC BY 4.0; verify source-media/project inclusion. [^19_11][^19_12][^19_13] |
| **Tier 1: Professional critique** | Contra Video Detail Annotation | Human defect taxonomy, severity, timestamped critique | CC BY 4.0. [^19_14] |
| **Tier 1: End-to-end benchmark** | Timeline-Bench | Raw footage → final cut; delivery, brief compliance, craft quality | Apache-2.0 code/tasks; restricted media. [^19_15][^19_16][^19_17] |
| **Tier 2: Narrative understanding** | FineVideo, OmniVideo-100K | Scenes, entities, activities, props, editing events, storylines, summaries | Mixed / per-video diligence. [^19_18][^19_19][^19_20] |
| **Tier 2: Reference/style editing** | RefVideo-6M, RefVIE, RefVFX | Reference-conditioned editing and style transfer | Research licenses vary. [^19_21][^19_22][^19_23] |
| **Tier 3: Generative edit pairs** | OpenVE-3M, Ditto-1M, VIVID-10M, Sora100K | Instruction-to-visual-edit transformations | Research licenses vary. [^19_24][^19_25][^19_26][^19_27] |
| **Tier 3: Synthetic tool use** | Audio-Video Engineering Agentic Tasks 1M | Instruction-to-tool-call behavior in DAW/NLE environments | MIT for related broader dataset. [^19_28][^19_29] |
| **Tier 3: Motion-edit trajectories** | VPMEBench / MotionCoach | Professional motion-edit tasks and ReAct tool trajectories | Check card. [^19_30] |

## Updated TOP 10 datasets/resources

1. **Contra Labs Descript Video-Editing Trajectories** — 803 rows; long-horizon, narration-grounded editor sessions.[^19_11][^19_13][^19_7]
2. **Contra Labs Premiere Video-Editing Trajectories** — 234 professional steps for vertical reels; screenshots, reasoning, actions, executable grounding.[^19_12][^19_31][^19_5]
3. **Contra Labs Video Detail Annotation** — 544 timestamped professional critiques with severity ratings.[^19_14]
4. **Timeline-Bench** — 56 realistic raw-footage-to-final-cut tasks; verifier, rubrics, human reference scores.[^19_15][^19_16][^19_17]
5. **FineVideo** — 43,751 videos / 3,425 hours; scenes, characters, activities, props, editing details, storylines, trimming suggestions.[^19_18][^19_20]
6. **reolyy-edit-intent-to-timeline** — likely intent-to-timeline supervision; inspect schema/license immediately.[^19_32][^19_33]
7. **Audio-Video Engineering Agentic Tasks 1M** — 1.03M synthetic DAW/NLE agent operations.[^19_28][^19_29]
8. **RefVideo-6M** — reference-based instructional editing.[^19_21]
9. **Sora100K** — multi-turn video creation/editing metadata and analysis.[^19_27]
10. **VPMEBench / MotionCoach** — professional motion-editing tasks and ReAct trajectories.[^19_30]

## Updated TOP 10 IDEOGEN ideas

1. **Build a dual-policy editor:** a transcript-native Story Editor plus a timeline-native Finisher, mirroring the Descript/Premiere data split.[^19_11][^19_12]
2. **Use Contra’s Descript trajectories to learn cleanup/restructuring policy.** They may capture filler removal, narrative reordering, captioning, and review behavior.[^19_13][^19_11]
3. **Use Contra’s Premiere trajectories to learn professional finishing policy.** They capture vertical-reel assembly, tool use, and preferred deterministic execution paths.[^19_31][^19_12]
4. **Build a severity-aware Critic.** Use professional annotations to distinguish publication-blocking defects from cosmetic issues.[^19_14]
5. **Use FineVideo-style narrative memory.** Store scenes, entities, activities, props, editing events, and storylines with timestamps.[^19_20]
6. **Use entity-anchored B-roll retrieval.** Link B-roll to the same person, product, place, or concept as the current narrative beat.[^19_19]
7. **Build a vertical-reel evaluation suite.** Prioritize 9:16 social-reel tasks over generic cinematic benchmarks.[^19_12][^19_31]
8. **Use preferred execution paths.** Prefer deterministic MCP/API actions over coordinate clicks when available.[^19_12]
9. **Integrate Descript as an optional human-review destination.** Use its MCP for transcript-native revision, then return to IDEOGEN’s canonical OTIO timeline.[^19_2][^19_1]
10. **Use multi-turn revision evaluation.** Test whether IDEOGEN improves after feedback rather than regenerating blindly.[^19_27]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^19_34][^19_35][^19_36]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^19_37][^19_38][^19_39]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^19_3][^19_2][^19_1]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^19_40][^19_41][^19_42]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^19_43][^19_44][^19_45]

## Updated TOP 5 unsolved opportunities

1. **Professional editor-policy learning.** Contra Labs’ Descript and Premiere trajectories are rare public starting points; no reviewed commercial clipper appears to expose or learn from this type of data.[^19_13][^19_11][^19_12]
2. **Severity-aware craft criticism.** Contra Labs’ annotation dataset provides a concrete path to human-calibrated defect triage.[^19_14]
3. **Narrative-memory-driven B-roll.** FineVideo and OmniVideo-100K point toward entity/time-aware source understanding; commercial B-roll remains mostly generic/contextual.[^19_19][^19_20]
4. **Render-level verification.** Proofcut’s transcript/frame verification remains rare in commercial clippers.[^19_46][^19_47][^19_48]
5. **Rights-cleared vertical-social training data.** Most public datasets are generative/cinematic; few combine source footage, professional edits, vertical social context, and clear commercial licensing.[^19_24][^19_49][^19_12]

<span style="display:none">[^19_50][^19_51][^19_52][^19_53][^19_54][^19_55][^19_56][^19_57][^19_58][^19_59][^19_60][^19_61][^19_62][^19_63][^19_64][^19_65][^19_66]</span>

<div align="center">⁂</div>

[^19_1]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^19_2]: https://help.descript.com/api-and-mcp/mcp

[^19_3]: https://www.descript.com/mcp

[^19_4]: https://huggingface.co/datasets?other=arxiv:2605.12481

[^19_5]: https://huggingface.co/datasets?other=arxiv:2412.09605

[^19_6]: https://huggingface.co/datasets?other=agent-trajectories\&p=4\&sort=trending

[^19_7]: https://huggingface.co/datasets?other=video-editing\&p=1\&sort=trending

[^19_8]: https://huggingface.co/datasets?other=vlm\&p=9\&sort=trending

[^19_9]: https://github.com/KirttiVushan/claude-code/blob/main/skills/video-editing/SKILL.md

[^19_10]: https://github.com/affaan-m/ECC/blob/main/skills/video-editing/SKILL.md

[^19_11]: https://huggingface.co/datasets/contralabs/creative-ad-design-dataset

[^19_12]: https://contralabs.com/research/video-editing-trajectories

[^19_13]: https://www.get-ben.com/

[^19_14]: https://contralabs.com/research/video-detail-annotation

[^19_15]: https://arxiv.org/html/2609.35143v1

[^19_16]: https://timelinebench.tensortest.com/access

[^19_17]: https://papers.cool/arxiv/2609.35143

[^19_18]: https://huggingface.co/datasets/HuggingFaceFV/finevideo/blob/main/README.md

[^19_19]: https://huggingface.co/datasets/MiG-NJU/OmniVideo-100K

[^19_20]: https://huggingface.co/blog/fine-video

[^19_21]: https://huggingface.co/datasets/RefVideo6M/RefVideo6M

[^19_22]: https://arxiv.org/html/2603.02175v1

[^19_23]: https://arxiv.org/html/2601.07833v2

[^19_24]: https://huggingface.co/datasets/Lewandofski/OpenVE-3M

[^19_25]: https://arxiv.org/html/2608.14790v3

[^19_26]: https://huggingface.co/datasets/KlingTeam/VIVID-10M

[^19_27]: https://huggingface.co/datasets/ysicong/Sora100K

[^19_28]: https://www.imsuperintelligence.ai/ai-training-datasets/

[^19_29]: https://huggingface.co/datasets/yatin-superintelligence/Creative-Professionals-Agentic-Tasks-1M

[^19_30]: https://arxiv.org/html/2610.12963

[^19_31]: https://contralabs.com/research

[^19_32]: https://huggingface.co/datasets?other=video-editing

[^19_33]: https://huggingface.co/datasets?other=video-editing\&p=0\&sort=trending

[^19_34]: https://help.opus.pro/docs/article/9947095-clip-anything

[^19_35]: https://help.opus.pro/docs/article/clipanything-qa-1

[^19_36]: https://www.media.io/comparison/opusclip-review.html

[^19_37]: https://docs.vizard.ai/reference/submit

[^19_38]: https://docs.vizard.ai/docs/advanced

[^19_39]: https://valmera.io/blog/vizard-review

[^19_40]: https://www.submagic.co/api

[^19_41]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^19_42]: https://docs.submagic.co/api-reference/upload-project

[^19_43]: https://mcp.film/categories/editing-post/

[^19_44]: https://mcp.film/mcps/davinci-resolve/

[^19_45]: https://mcp.film/mcps/after-effects/

[^19_46]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^19_47]: https://github.com/tydude001/proofcut/blob/main/README.md

[^19_48]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^19_49]: https://huggingface.co/datasets/xiangbog/VEFX-Bench

[^19_50]: https://huggingface.co/datasets?other=agentnet

[^19_51]: https://github.com/IrtezaAsadRizvi/ai-megalist

[^19_52]: https://github.com/affaan-m/ECC/blob/main/.agents/skills/video-editing/SKILL.md

[^19_53]: https://huggingface.co/datasets?other=creative-design

[^19_54]: https://github.com/Youngcooper626/Descript-Edit-AI-Transcriptor

[^19_55]: https://github.com/descriptinc/descript-mcp

[^19_56]: https://help.descript.com/api-and-mcp/mcp-custom

[^19_57]: https://github.com/Matty-1337/descript-mcp

[^19_58]: https://github.com/T-Campbell18/descript-mcp

[^19_59]: https://theclick.ai/library/descript

[^19_60]: https://github.com/descriptinc/skills

[^19_61]: https://github.com/github/github-mcp-server

[^19_62]: https://github.com/a1adams/mcp-servers-for-video-editing

[^19_63]: https://help.descript.com/api-and-mcp/api

[^19_64]: https://help.descript.com/developers

[^19_65]: https://www.descript.com/blog/article/claude-mcp-servers

[^19_66]: https://www.descript.com/api


---

# More Findings: Aurora’s Plan-Condition Architecture and CutClaw’s Music-Driven Agents

The strongest new research insight is **Aurora**: a tool-using VLM agent that turns vague edit requests into a structured four-field plan, retrieves missing references, creates masks, and then executes a unified video-editing model. Its **plan-level preference alignment** is directly transferable to IDEOGEN’s Edit DNA and candidate-ranking problem.[^20_1][^20_2]

## Aurora: structured plan + preference alignment

**PUBLIC FACT**

- Aurora pairs a tool-augmented VLM agent with a unified video diffusion transformer.[^20_1]
- Its VLM agent takes a source video, raw user instruction, and optional references, then predicts a structured four-field plan:

1. rewritten/model-ready instruction
2. edit-task label
3. optional image-search query
4. optional mask phrase.[^20_2][^20_1]
- If needed, it calls external tools:
    - image search to retrieve references
    - GroundingDINO + Segment Anything to localize and mask regions.[^20_2]
- It trains the VLM agent with supervised data for complete edit planning and reference-image selection, plus 1.8K chosen/rejected preference pairs targeting five plan-level boundary cases.[^20_1][^20_2]
- It uses DPO on plan-level preference pairs to reduce false tool triggers and ambiguous mask phrases.[^20_2]
- It introduces **AgentEdit-Bench** to evaluate agent-enhanced editing under textual and visual underspecification.[^20_1]
- On AgentEdit-Bench, Aurora reports 87.9 overall versus 74.7 for its own DiT without the agent, 67.0 for UniVideo, and 69.7 for Kiwi-Edit.[^20_2]
- Code and self-curated training-data subsets are available at `yeates/Aurora`.[^20_3]

**LIKELY INFERENCE**

- Aurora’s four-field plan is a strong template for IDEOGEN’s **Edit Blueprint**: intent normalization, task classification, retrieval query, and spatial/localization constraint.
- Its plan-level DPO is directly applicable to IDEOGEN: compare two Edit Blueprints, mark one preferred, and train the planner to prefer better retrieval, pacing, B-roll, and hook decisions.
- Its “underspecification” framing is crucial: creators often say “make this punchier,” not “cut 3.2 seconds and add B-roll at 00:41.”

**UNKNOWN**

- Whether Aurora’s training data and AgentEdit-Bench permit commercial use.
- Whether its plan format can extend to timeline-level operations, not just visual edit conditioning.
- Whether its preference pairs were human-authored, model-generated, or hybrid.

**RECOMMENDATION: ADOPT the plan + preference-alignment pattern; STUDY code/data licenses.**[^20_3][^20_1][^20_2]

## CutClaw: exact agent workflow

**PUBLIC FACT**

- CutClaw is a GVCLab research project that turns hours of raw video/audio into music-synced short videos.[^20_4][^20_5]
- It uses three agents:
    - **Playwriter:** global narrative planner; reads music beats, energy shifts, and sections; maps instructions to abstracted video scenes to produce a story plan.
    - **Editor:** executes the plan at shot level; localizes precise clip timestamps constrained by musical rhythm.
    - **Reviewer:** quality gate; evaluates each selected clip on plot relevance, visual aesthetics, and instruction adherence; rejects weak frames before render.[^20_4]
- It deconstructs raw video/audio into structured, searchable assets.[^20_6]
- It plans shots, selects timestamps using extracted musical beats/energy signals, and validates quality before rendering.[^20_6]
- The paper is CC BY-NC-SA 4.0; the repository README does not explicitly state a code license, so commercial use is unclear.[^20_7][^20_6]

**LIKELY INFERENCE**

- CutClaw’s music-first planning is a major contrast to transcript-first clippers: music becomes a **temporal constraint**, not merely background audio.
- Its Reviewer’s three criteria—plot relevance, visual aesthetics, instruction adherence—are a good minimal Critic rubric.
- Its coarse-to-fine hierarchy mirrors a professional workflow: story plan → shot localization → clip validation → render.

**UNKNOWN**

- Code license and whether the repo can be used commercially.
- Whether it supports branded captions, platform-specific exports, or editable OTIO output.
- Whether music synchronization generalizes to talking-head social clips without music.

**RECOMMENDATION: STUDY deeply; do not adopt code until license is clarified.**[^20_7][^20_4][^20_6]

## Sima 1.0: documentary multi-agent editing

**PUBLIC FACT**

- Sima 1.0 is a collaborative multi-agent framework for documentary editing.[^20_8]
- It defines B-roll as supplementary visual footage intercut with primary narrative A-roll footage.[^20_8]

**LIKELY INFERENCE**

- Sima is another confirmation that B-roll selection is best modeled as **A-roll-conditioned narrative supplementation**, not generic visual similarity search.
- Documentary workflows may provide better supervision for factual continuity and narrative pacing than synthetic social-media data.

**UNKNOWN**

- Code/data availability, license, and evaluation results.
- Whether it supports short-form social pacing.

**RECOMMENDATION: STUDY.**[^20_8]

## New dataset/benchmark finds

| Resource | What it provides | IDEOGEN relevance | License / risk | Recommendation |
| :-- | :-- | :-- | :-- | :-- |
| **Aurora / AgentEdit-Bench** | VLM agent plans; reference retrieval; masks; plan-level DPO; underspecified-edit benchmark | Best blueprint for intent normalization and preference-aligned Edit DNA | Code/data public; license audit needed | **ADOPT pattern / STUDY license** [^20_1][^20_3][^20_2] |
| **CutClaw** | Playwriter/Editor/Reviewer agents; music-synced long-to-short editing | Best public music-aware long-to-short pipeline | Paper CC BY-NC-SA; code license unclear | **STUDY** [^20_7][^20_4][^20_6] |
| **Sima 1.0** | Collaborative documentary multi-agent editing; A-roll/B-roll framing | Narrative B-roll planning reference | U | **STUDY** [^20_8] |
| **JAVEdit / JAVEditBench** | Joint audio-visual instruction editing; 150 curated source videos spanning voice, music, ambient sound | Multimodal edit-instruction evaluation | Check paper/dataset | **STUDY** [^20_9] |
| **EgoEdit** | 100k manually curated egocentric editing pairs; object substitution/removal; benchmark | Reframing/object-aware editing research | CVPR 2026; check license | **STUDY** [^20_10] |
| **ReCo / ReCo-Data** | 500K+ instruction-video pairs for add/remove/replace/style | Large-scale visual edit supervision | Check repo/dataset | **STUDY** [^20_11] |
| **VideoCoF / VideoCoF-Bench** | 240 editing samples; temporal reasoner; 16× length extrapolation with 50k training pairs | Long-video temporal reasoning reference | Check repo/dataset | **STUDY** [^20_12] |
| **awesome-video-agent** | Curated directory separating editing/recomposition/editable assets, footage decomposition, timelines, engine assets | Best new broad research/project radar | Directory | **MONITOR** [^20_13] |
| **HKUDS/VideoAgent** | All-in-one agentic framework for understanding, editing, remaking, summary/QA/commentary | Research reference for multi-task video agents | Check repo | **STUDY** [^20_14] |
| **McGill-NLP/AURORA** | Earlier action/reasoning-centric image-editing dataset; MIT | Useful for action/reasoning-centric data design | MIT | **STUDY** [^20_15][^20_16] |

## Updated TOP 10 research systems

1. **Aurora** — tool-using VLM agent; structured four-field plan; reference retrieval; masks; plan-level DPO; AgentEdit-Bench.[^20_1][^20_2]
2. **CutClaw** — Playwriter/Editor/Reviewer agents; music-beat-constrained long-to-short editing.[^20_4][^20_6][^20_7]
3. **EditDuet** — Editor/Critic agents for B-roll-over-A-roll nonlinear editing.[^20_17]
4. **Memory-Guided B-Roll** — user-library retrieval, narrative beats, and shot-type planning.[^20_18]
5. **Crayotter / GRPB** — traceable multi-agent workflow and preference learning from ranked edits.[^20_19][^20_20]
6. **Memories agentic editing** — long-context narrative memory and prompt-driven cinematic editing.[^20_21][^20_22]
7. **FilmGPT** — footage-constrained autoregressive shot sequencing.[^20_23][^20_24]
8. **Timeline-Bench** — realistic raw-footage-to-final-cut benchmark with human-calibrated quality bars.[^20_25][^20_26][^20_27]
9. **Sima 1.0** — collaborative documentary multi-agent editing.[^20_8]
10. **VideoAgent** — all-in-one understanding, editing, remaking, summary/QA/commentary framework.[^20_14]

## Updated TOP 10 IDEOGEN ideas

1. **Use a four-field Edit Plan.** Normalize the request, classify the task, generate retrieval queries, and specify localization/masking constraints—then extend it with timeline fields.[^20_2][^20_1]
2. **Train a plan-level preference model.** Compare two Edit Blueprints and use DPO/GRPB-style preference learning on the better one.[^20_20][^20_1][^20_2]
3. **Use music as a temporal constraint.** Let beat, energy, section changes, and phrase boundaries constrain cut timing—not merely accompany the final render.[^20_6][^20_4]
4. **Use a Playwriter → Editor → Reviewer hierarchy.** Separate story planning, shot-level execution, and clip-level quality rejection.[^20_4]
5. **Build a three-axis clip Critic.** Score plot relevance, visual aesthetics, and instruction adherence before render.[^20_4]
6. **Use reference retrieval for B-roll.** When the needed visual subject is absent, retrieve a licensed/reference asset instead of forcing an irrelevant source clip.[^20_1][^20_2]
7. **Use masks for localized edits.** Apply captions, zooms, cleanup, or B-roll only to the relevant subject/region.[^20_2][^20_1]
8. **Build an AgentEdit-Bench-style internal benchmark.** Include underspecified briefs, missing references, ambiguous subjects, and conflicting constraints.[^20_1][^20_2]
9. **Separate “good enough clip” from “professional final cut.”** Timeline-Bench shows delivery success does not imply craft quality.[^20_27]
10. **Make every plan inspectable and revisable.** Store the normalized intent, task label, retrieval query, mask phrase, selected references, and resulting timeline.[^20_2][^20_1]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^20_28][^20_29][^20_30]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^20_31][^20_32][^20_33]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^20_34][^20_35][^20_36]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^20_37][^20_38][^20_39]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^20_40][^20_41][^20_42]

## Updated TOP 5 unsolved opportunities

1. **Plan-level preference learning for editorial taste.** Aurora proves plan-level DPO works for visual editing; no reviewed commercial clipper clearly applies it to hooks, pacing, B-roll, and timeline structure.[^20_1][^20_2]
2. **Music-constrained narrative assembly.** CutClaw demonstrates beat-aware editing, but most clipping products treat music as an additive layer rather than a structural constraint.[^20_7][^20_6][^20_4]
3. **Underspecification handling.** Aurora explicitly resolves vague requests into structured plans; most clippers still require users to accept opaque preset outputs.[^20_2][^20_1]
4. **Reference-aware B-roll selection.** Aurora’s reference retrieval/masking pattern could improve B-roll when the creator’s own footage lacks the needed visual subject.[^20_1][^20_2]
5. **Craft-aware evaluation.** Timeline-Bench shows that delivery success does not imply professional quality; most consumer products do not publish human-calibrated craft evaluations.[^20_43][^20_27]

<span style="display:none">[^20_44][^20_45][^20_46][^20_47][^20_48][^20_49][^20_50][^20_51][^20_52][^20_53][^20_54][^20_55][^20_56][^20_57][^20_58][^20_59][^20_60][^20_61][^20_62][^20_63]</span>

<div align="center">⁂</div>

[^20_1]: https://arxiv.deeppaper.ai/papers/2605.18748v1

[^20_2]: https://www.themoonlight.io/en/review/aurora-unified-video-editing-with-a-tool-using-agent

[^20_3]: https://github.com/yeates/Aurora

[^20_4]: https://www.nemovideo.com/blog/cutclaw-ai-agentic-video-editing

[^20_5]: https://github.com/GVCLab

[^20_6]: https://www.sourcepulse.org/projects/27634200

[^20_7]: https://arxiv.org/html/2603.29664v1

[^20_8]: https://arxiv.org/html/2604.07721v1

[^20_9]: https://arxiv.org/html/2606.03168

[^20_10]: https://github.com/snap-research/EgoEdit

[^20_11]: https://github.com/HiDream-ai/ReCo

[^20_12]: https://github.com/knightyxp/VideoCoF

[^20_13]: https://github.com/red-fly/awesome-video-agent/blob/main/README.en.md

[^20_14]: https://github.com/HKUDS/VideoAgent

[^20_15]: https://github.com/McGill-NLP/AURORA

[^20_16]: https://github.com/McGill-NLP/AURORA/blob/main/datasheet.md

[^20_17]: https://arxiv.org/pdf/2509.10761.pdf

[^20_18]: https://arxiv.org/html/2610.01884v1

[^20_19]: https://arxiv.org/abs/2606.07636?from=bd_signal

[^20_20]: https://arxiv.org/html/2608.02694

[^20_21]: https://arxiv.org/abs/2509.16811

[^20_22]: https://arxiv.org/html/2509.16811v1

[^20_23]: https://www.alphaxiv.org/@shiry-ginosar

[^20_24]: https://www.alphaxiv.org/abs/2607.14645

[^20_25]: https://arxiv.org/html/2609.35143v1

[^20_26]: https://timelinebench.tensortest.com/access

[^20_27]: https://papers.cool/arxiv/2609.35143

[^20_28]: https://help.opus.pro/docs/article/9947095-clip-anything

[^20_29]: https://help.opus.pro/docs/article/clipanything-qa-1

[^20_30]: https://www.media.io/comparison/opusclip-review.html

[^20_31]: https://docs.vizard.ai/reference/submit

[^20_32]: https://docs.vizard.ai/docs/advanced

[^20_33]: https://valmera.io/blog/vizard-review

[^20_34]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^20_35]: https://help.descript.com/api-and-mcp/mcp

[^20_36]: https://www.descript.com/mcp

[^20_37]: https://www.submagic.co/api

[^20_38]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^20_39]: https://docs.submagic.co/api-reference/upload-project

[^20_40]: https://mcp.film/categories/editing-post/

[^20_41]: https://mcp.film/mcps/davinci-resolve/

[^20_42]: https://mcp.film/mcps/after-effects/

[^20_43]: https://timelinebench.tensortest.com/news

[^20_44]: https://arxiv.org/html/2607.04311v2

[^20_45]: https://arxiv.org/html/2610.08779v1

[^20_46]: https://arxiv.org/html/2407.03471

[^20_47]: https://studio.aifilms.ai/blog/aurora-video-editing-vlm-agent-2026

[^20_48]: https://github.com/xxlbigbrother/Awesome-Agentic-Generative-Systems

[^20_49]: https://www.catalyzex.com/s/Video Style Transfer

[^20_50]: https://www.catalyzex.com/author/Wei Xiong

[^20_51]: https://github.com/orgs/GVCLab/repositories

[^20_52]: https://arxiv.org/html/2604.10456v1

[^20_53]: https://arxiv.org/html/2608.14790v3

[^20_54]: https://arxiv.org/html/2610.11037

[^20_55]: https://arxiv.org/html/2610.11770

[^20_56]: https://arxiv.org/html/2610.01884

[^20_57]: https://arxiv.science/abs/2608.02694

[^20_58]: https://www.alphaxiv.org/abs/2606.23327

[^20_59]: https://github.com/idwts/Crayotter

[^20_60]: https://github.com/GVCLab/CutClaw

[^20_61]: https://x.com/HuggingPapers/status/2040224897188700299

[^20_62]: https://valmera.io/open-source-agentic-video-editors

[^20_63]: https://github.com/danielrosehill/AI-Video-Tools


---

# More Findings: Transcript-Beat B-Roll Is the Strongest New Product Pattern

The clearest new product pattern is **B-Roll Finder**: it reads the whole transcript, writes a one-sentence interpretation per beat, routes each beat to the right source type, scores candidates, shows a contact sheet, places cuts on exact words, and then visually verifies the render. This is much closer to a professional assistant-editor workflow than generic “contextual B-roll.”[^21_1][^21_2]

## B-Roll Finder: best B-roll reasoning blueprint

**PUBLIC FACT**

- `louisedesadeleer/b-roll-finder` is an MIT-licensed Claude Code agent skill for sourcing accurate, on-brand B-roll for talking-head videos, podcasts, and tutorial intros.[^21_3][^21_1]
- It reads the transcript first, states the video’s thesis, then writes one sentence per beat describing what each line is actually about.[^21_1]
- It routes beats by type:
    - receipts/current events → tweets, headlines, reviews, sorted by recency
    - named entities → official/authoritative channels
    - abstract concepts → custom Remotion motion graphics
    - cultural/meme beats → the user’s own curated library, never auto-picked.[^21_1]
- Candidates are scored on recency, source authority, relevance, and format fit.[^21_1]
- It uses Whisper word-level timestamps to place B-roll on the exact spoken word, landing slightly after the word rather than before it.[^21_1]
- After placement, it extracts midpoint frames from every beat/cut, tiles them into a contact sheet, and checks its own render for wrong shots or stray captions.[^21_1]
- It was created in June 2026 and is MIT licensed; both source and “taste profile” are inspectable/forkable.[^21_1]

**LIKELY INFERENCE**

- Its central innovation is **beat typing before retrieval**: a claim needs evidence, an entity needs authority, an abstraction needs motion graphics, and a meme needs curated human-approved material.
- Its “slightly after the word” placement rule is a concrete editorial-timing heuristic that could improve perceived intentionality.
- Its contact-sheet self-check is a lightweight but effective visual QA loop.

**UNKNOWN**

- Whether its source routing respects platform terms, copyright, and commercial redistribution rights for YouTube/TikTok/web content.
- Whether its scoring is calibrated or heuristic.
- Whether it supports multi-candidate timelines or only one B-roll plan per transcript.

**RECOMMENDATION: ADOPT the beat-routing + candidate-review + visual-verification pattern.** MIT makes the code/skill unusually safe to study and adapt.[^21_3][^21_1]

## cut-as-code: transcript-timed B-roll with provenance

**PUBLIC FACT**

- `WhiteTowerAI/cut-as-code` is an MIT-licensed collection of agentic video-editing skills positioned as an AI-powered alternative to Opus Clip and CapCut.[^21_4][^21_5]
- It includes nine skills: `video-cut`, `video-to-shorts`, `video-understand`, and six others.[^21_6][^21_7]
- Its `/video-add-b-roll` skill adds selective, transcript-timed visual cutaways from the user’s own footage or Pexels, with **reviewed candidates and recorded provenance**.[^21_4]
- A third-party security/quality audit rates it SAFE with quality 69/100 and confirms MIT licensing.[^21_5]
- The awesome-claude-video-skills directory grades it SAFE and describes it as an Opus Clip/CapCut alternative.[^21_8]

**LIKELY INFERENCE**

- Its “reviewed candidates + recorded provenance” model is a strong, simpler version of the B-roll workflow IDEOGEN should implement.
- Using the user’s own footage first, then Pexels, is a sensible rights and authenticity hierarchy.

**UNKNOWN**

- Exact provenance schema.
- Whether candidate review is mandatory or optional.
- Whether it supports claim-level relevance, brand safety, or visual continuity checks.

**RECOMMENDATION: ADOPT / PROTOTYPE.**[^21_5][^21_6][^21_4]

## Vex: B-Roll Director v2

**PUBLIC FACT**

- `AKMessi/vex` is a source-available, non-commercial terminal AI video-editing agent built around Claude Code.[^21_9][^21_10]
- It includes `add_auto_broll`, powered by “B-Roll Director v2.”[^21_9]
- It fetches and splices subtitle-aligned, transcript-aware stock B-roll from configured providers including Pexels, Pixabay, and Coverr.[^21_9]
- Its Visual Director v2 documentation references HyperFrames and Remotion visuals and gives the reasoning model broad control.[^21_11]

**LIKELY INFERENCE**

- Vex confirms that transcript-aligned stock B-roll is becoming a standard agent capability.
- Its use of multiple stock providers suggests a provider-abstraction layer: query normalization, candidate scoring, licensing metadata, and download/render integration.

**UNKNOWN**

- Exact license and whether “source-available, non-commercial” blocks SaaS use.
- How B-Roll Director v2 selects, times, and validates clips.
- Whether it supports user-library B-roll or only external stock.

**RECOMMENDATION: STUDY.** Its non-commercial constraint likely makes direct reuse inappropriate for IDEOGEN.[^21_10][^21_11][^21_9]

## ScreenKite: parallel B-roll sub-agents

**PUBLIC FACT**

- ScreenKite’s awesome-ai-video-editing directory describes an end-to-end pipeline for short animated B-roll overlays:
    - transcribe microphone audio with ElevenLabs Scribe
    - proofread product names via web search
    - plan brief corner-PiP visual moments
    - generate each visual with Hyperframes/HTML + GSAP through parallel sub-agents
    - render to MP4
    - composite via `setSceneLayout` with `magicMove` transitions.[^21_12]

**LIKELY INFERENCE**

- This demonstrates a scalable pattern: **one B-roll beat → one isolated sub-agent → one small render → composite into master timeline**.
- Parallel per-beat generation could reduce latency and isolate failures.
- Corner-PiP is a practical layout for keeping the speaker visible while adding explanatory visuals.

**UNKNOWN**

- Whether the pipeline is public, its license, and its quality/reliability.
- Whether parallel generation causes visual/style inconsistency across beats.

**RECOMMENDATION: STUDY / PROTOTYPE.**[^21_12]

## Updated B-roll architecture

```text
Transcript
  → word-level timestamps
  → segment into beats
  → classify each beat
      ├── receipt / current event
      ├── named entity
      ├── abstract concept
      ├── product / feature
      ├── cultural / meme
      └── personal footage

Route
  ├── user library first
  ├── licensed stock second
  ├── authoritative web/reference third
  └── generated motion graphics last

Retrieve
  → candidate pool
  → score relevance / authority / recency / format / brand fit / license

Review
  → contact sheet
  → human approve / reject / replace

Place
  → exact word timestamp
  → slight post-word offset
  → duration / layout / transition constraints

Verify
  → frame extraction at beat midpoints and cut points
  → contact-sheet check
  → wrong-shot / stray-caption / continuity detection
```

This combines B-Roll Finder’s beat reasoning, cut-as-code’s provenance, Aurora’s retrieval/masking, and ScreenKite’s parallel generation.[^21_13][^21_4][^21_12][^21_1]

## Updated TOP 10 tools/repos

1. **louisedesadeleer/b-roll-finder** — MIT; transcript-beat interpretation, source routing, scoring, exact-word placement, contact-sheet verification.[^21_3][^21_1]
2. **WhiteTowerAI/cut-as-code** — MIT; transcript-timed B-roll from user footage/Pexels with reviewed candidates and provenance.[^21_6][^21_4][^21_5]
3. **KyaniteLabs/kinocut** — Apache-2.0; guarded FFmpeg MCP, Video Receipts, preflight validation, repurposing.[^21_14][^21_15][^21_16]
4. **DaVinci Resolve MCP** — MIT; strongest professional-NLE bridge with compound/granular tool modes.[^21_17][^21_18][^21_19]
5. **Aurora** — tool-using VLM agent; structured plan, reference retrieval, masks, plan-level DPO.[^21_20][^21_13]
6. **CutClaw** — Playwriter/Editor/Reviewer agents; music-synced long-to-short editing.[^21_21][^21_22][^21_23]
7. **VideoDB Director** — MIT agent framework with modular search/edit/brand/publish agents.[^21_24][^21_25][^21_26]
8. **Memories VEA** — MIT-0 conversational editing agent with tool chaining and exact clip retrieval.[^21_27][^21_28][^21_29]
9. **Crayotter** — traceable Planner/Researcher/Executor and Edit Blueprint architecture.[^21_30][^21_31]
10. **ScreenKite B-roll pipeline** — parallel per-beat Hyperframes generation and compositing pattern.[^21_12]

## Updated TOP 10 IDEOGEN ideas

1. **Classify every transcript beat before retrieving B-roll.** Use beat types: receipt, entity, concept, product, meme, personal footage, CTA.[^21_1]
2. **Use a source-routing hierarchy.** User library → licensed stock → authoritative web/reference → generated motion graphics; never auto-select risky meme/cultural material.[^21_1]
3. **Return candidate contact sheets.** Let users approve, reject, or replace B-roll before final render.[^21_4][^21_1]
4. **Place B-roll on exact words.** Use word-level timestamps and a small post-word offset to make placement feel intentional.[^21_1]
5. **Record B-roll provenance.** Store source URL/license, retrieval query, score, approval state, and final placement.[^21_4][^21_1]
6. **Use parallel per-beat sub-agents.** Generate isolated B-roll assets in parallel, then composite into the master timeline.[^21_12]
7. **Use masks/localization for B-roll and effects.** Avoid covering the speaker or obscuring critical UI/product details.[^21_13][^21_20]
8. **Verify the render visually.** Extract frames at beat midpoints and cut points; detect wrong shots, stray captions, and continuity breaks.[^21_1]
9. **Separate “B-roll plan” from “B-roll asset.”** A plan can be revised without re-downloading or regenerating assets.
10. **Make B-roll rejection a training signal.** Store rejected candidates and reasons to improve future beat routing and scoring.[^21_32][^21_1]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^21_33][^21_34][^21_35]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^21_36][^21_37][^21_38]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^21_39][^21_40][^21_41]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^21_42][^21_43][^21_44]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^21_45][^21_46][^21_47]

## Updated TOP 5 unsolved opportunities

1. **Beat-typed B-roll reasoning.** B-Roll Finder demonstrates transcript-beat routing; commercial products mostly advertise generic “contextual B-roll.”[^21_43][^21_1]
2. **Human-approved candidate B-roll with provenance.** cut-as-code and B-Roll Finder show the pattern; commercial products generally do not expose candidate review and full source/license provenance.[^21_4][^21_1]
3. **Visual render verification for B-roll.** B-Roll Finder’s contact-sheet check is a strong lightweight QA pattern that mainstream clippers do not clearly expose.[^21_1]
4. **Music-constrained narrative assembly.** CutClaw demonstrates beat-aware editing; most clipping products treat music as an additive layer.[^21_22][^21_23][^21_21]
5. **Rights-safe external-reference workflows.** B-Roll Finder and Vex retrieve web/stock material, but commercial products need much stronger licensing, attribution, platform-terms, and brand-safety controls.[^21_9][^21_1]

<span style="display:none">[^21_48][^21_49][^21_50][^21_51][^21_52][^21_53][^21_54][^21_55][^21_56][^21_57][^21_58][^21_59][^21_60][^21_61][^21_62][^21_63][^21_64][^21_65][^21_66]</span>

<div align="center">⁂</div>

[^21_1]: https://www.aiosguide.com/articles/b-roll-finder

[^21_2]: https://www.linkedin.com/posts/louise-de-sadeleer_i-built-an-agent-that-finds-b-roll-for-your-activity-7475117655977308161--lb1

[^21_3]: https://github.com/louisedesadeleer/b-roll-finder

[^21_4]: https://github.com/WhiteTowerAI/cut-as-code

[^21_5]: https://agentskillshub.top/skill/WhiteTowerAI/cut-as-code/

[^21_6]: https://www.skills.sh/whitetowerai/cut-as-code

[^21_7]: https://www.skills.sh/whitetowerai

[^21_8]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/README.zh-CN.md

[^21_9]: https://github.com/AKMessi/vex

[^21_10]: https://github.com/AKMessi

[^21_11]: https://github.com/AKMessi/vex/blob/main/docs/visual-director-v2.md

[^21_12]: https://github.com/ScreenKite/awesome-ai-video-editing

[^21_13]: https://arxiv.deeppaper.ai/papers/2605.18748v1

[^21_14]: https://github.com/inematds/mcp-video

[^21_15]: https://kinocut.dev/receipt

[^21_16]: https://mcprepository.com/kyanitelabs/kinocut

[^21_17]: https://github.com/samuelgursky/davinci-resolve-mcp

[^21_18]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^21_19]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^21_20]: https://www.themoonlight.io/en/review/aurora-unified-video-editing-with-a-tool-using-agent

[^21_21]: https://arxiv.org/html/2603.29664v1

[^21_22]: https://www.nemovideo.com/blog/cutclaw-ai-agentic-video-editing

[^21_23]: https://www.sourcepulse.org/projects/27634200

[^21_24]: https://deepwiki.com/video-db/Director/1.2-key-concepts

[^21_25]: https://github.com/video-db/Director

[^21_26]: https://www.videodb.io/platform.md

[^21_27]: https://docs.memories.ai/visual-agents/overview

[^21_28]: https://github.com/Memories-ai-labs/vea-open-source

[^21_29]: https://clawhub.ai/shawnshenopeninterx/vea

[^21_30]: https://arxiv.org/html/2606.07636

[^21_31]: https://github.com/tentenco/awesome-video-agent-skills

[^21_32]: https://arxiv.org/html/2608.02694

[^21_33]: https://help.opus.pro/docs/article/9947095-clip-anything

[^21_34]: https://help.opus.pro/docs/article/clipanything-qa-1

[^21_35]: https://www.media.io/comparison/opusclip-review.html

[^21_36]: https://docs.vizard.ai/reference/submit

[^21_37]: https://docs.vizard.ai/docs/advanced

[^21_38]: https://valmera.io/blog/vizard-review

[^21_39]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^21_40]: https://help.descript.com/api-and-mcp/mcp

[^21_41]: https://www.descript.com/mcp

[^21_42]: https://www.submagic.co/api

[^21_43]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^21_44]: https://docs.submagic.co/api-reference/upload-project

[^21_45]: https://mcp.film/categories/editing-post/

[^21_46]: https://mcp.film/mcps/davinci-resolve/

[^21_47]: https://mcp.film/mcps/after-effects/

[^21_48]: https://arxiv.org/pdf/2604.07721.pdf

[^21_49]: https://arxiv.org/html/2607.24821v1

[^21_50]: https://arxiv.org/html/2509.10761v1

[^21_51]: https://github.com/brajendrak00068/agentic-ai-video-production/blob/main/skills/media/levea-ai-video-editor/SKILL.md

[^21_52]: https://www.tella.com/help/integrations/agent-skills

[^21_53]: https://www.tella.com/blog/best-claude-code-skills

[^21_54]: https://github.com/louisedesadeleer

[^21_55]: https://agentstack.voostack.com/s/whitetowerai

[^21_56]: https://www.linkedin.com/posts/louise-de-sadeleer_im-telling-you-just-use-my-b-roll-finder-activity-7488185432900509696-4gKK

[^21_57]: https://github.com/louisedesadeleer/louisedesadeleer

[^21_58]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/data/skills.json

[^21_59]: https://arxiv.org/html/2610.01884v1

[^21_60]: https://arxiv.org/html/2606.07636v2

[^21_61]: https://arxiv.org/html/2606.23327v2

[^21_62]: https://github.com/PhiloLabs/awesome-video-agents

[^21_63]: https://github.com/zhuyansen/awesome-claude-video-skills

[^21_64]: https://github.com/topics/b-roll

[^21_65]: https://github.com/MartinDelophy/ai-video-editor

[^21_66]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/README.md


---

# More Findings: Autobroll Is the Closest Open-Source Social-Clip Product Pattern

The strongest new discovery is **andriidrok1/autobroll**: a browser-based Remotion editor that auto-arranges takes, cuts silence, writes phrase-aware captions, chooses accent words, places captions below the speaker’s chin, finds B-roll preferring the user’s own footage, and allows CapCut-style manual polish. It is small (16 stars) but conceptually one of the closest open-source analogues to IDEOGEN’s core workflow.[^22_1][^22_2][^22_3]

## Autobroll: exact workflow

**PUBLIC FACT**

- Autobroll takes raw takes and automatically:
    - listens to them
    - arranges them in narrative order
    - cuts silence
    - writes “human-looking” captions
    - finds B-roll
    - allows polish on a CapCut-style timeline.[^22_1]
- Captions use WhisperX word-level transcription, phrase-aware caption pages, Gemini-selected accent words, and a frame-based placement rule that puts the caption block under the speaker’s chin rather than over the mouth.[^22_1]
- Auto B-roll uses Gemini to find moments where a visual helps, prefers the user’s uploaded footage, and falls back to Pexels with swappable alternatives.[^22_1]
- It uses WhisperX per-clip word timestamps, cached per clip.[^22_1]
- It is built with TypeScript and Remotion.[^22_2][^22_1]
- The project has 16 stars in one GitHub topic snapshot.[^22_3]

**LIKELY INFERENCE**

- Its most valuable idea is **caption-aware visual layout**: it uses a frame to decide where captions should not obstruct the speaker.
- “Prefers your uploaded footage” is the right B-roll hierarchy: personal footage improves authenticity, continuity, and rights posture.
- “Swappable alternatives” implies a candidate-B-roll model rather than a single forced choice.

**UNKNOWN**

- License, activity, and production reliability.
- Whether B-roll selection uses semantic relevance, visual continuity, or both.
- Whether it supports non-contiguous narrative assembly beyond arranging takes.
- Whether it exports OTIO/XML or only Remotion-rendered MP4.

**RECOMMENDATION: STUDY deeply; PROTOTYPE concepts.** Its workflow is highly relevant, but its small scale means IDEOGEN should treat it as a design reference rather than production infrastructure.[^22_2][^22_1]

## short-form-vibe-edit: beat-to-motion-graphics mapping

**PUBLIC FACT**

- `slimmsyd/short-form-vibe-edit` turns one phone-recorded talking-head video into a captioned vertical Reel/TikTok/Short with motion-graphic B-roll punctuating each beat.[^22_4]
- Pipeline: FFmpeg transcode → Whisper word-level transcription → scene segmentation → motion-graphic matching → Remotion render.[^22_4]
- The agent reads each B-roll scene’s spoken words and either selects a library template or writes a bespoke motion component for that scene.[^22_4]
- It is explicitly programmatic, uses no AI image generation, and uses open-source components.[^22_4]

**LIKELY INFERENCE**

- This is a strong minimal blueprint for **speech-beat → visual-treatment** mapping.
- Its choice between a library template and bespoke component mirrors a practical two-tier motion system: fast deterministic presets plus generative fallback.
- Its no-AI-image constraint may improve determinism, licensing safety, and cost control.

**UNKNOWN**

- License, maturity, and quality of its scene matching.
- Whether it supports brand style, B-roll candidate review, or multi-candidate edits.

**RECOMMENDATION: STUDY / PROTOTYPE.**[^22_4]

## autonomous-shortform-facecam-editing: brand-aware ad pipeline

**PUBLIC FACT**

- `gquthier/autonomous-shortform-facecam-editing` turns one raw talking-head take plus one brand URL into a finished 1080×1920 motion-graphics ad.[^22_5]
- It uses HyperFrames: one paused GSAP timeline, seek-safe HTML → MP4.[^22_5]
- Its layers include:
    - transcript: whisper.cpp word-level, strict monotonic timestamps
    - brand capture: Playwright full-page screenshot, section crops, palette, and synthesized scroll B-roll
    - renderer: HyperFrames.[^22_5]
- It creates one designed card per sentence, word-synced captions, sound design, and brand B-roll.[^22_5]
- It uses a “Claude Edit” playbook: mirror/tight recrop from native source, pencil-border windows, cutout variant, and silence pre-cut.[^22_5]
- It is MIT licensed, with users bringing their own footage, brand, and API keys.[^22_5]
- It has 11 stars in one topic snapshot.[^22_3]

**LIKELY INFERENCE**

- Its strongest idea is **brand-context ingestion**: scrape brand palette, sections, screenshots, and scroll footage, then use them as B-roll/design constraints.
- “One designed card per sentence” is a strong deterministic caption/motion pattern for short-form ads.
- Strict monotonic word timestamps are important for reliable caption/audio alignment.

**UNKNOWN**

- Whether brand scraping respects site terms, robots.txt, and trademark/use restrictions.
- Whether its layout system generalizes beyond paid-social ads.
- Whether it supports human B-roll approval or only automatic generation.

**RECOMMENDATION: STUDY / PROTOTYPE with legal review for brand scraping.**[^22_5]

## yt-hyperframes-agent: tutorial/news edit direction

**PUBLIC FACT**

- `sanky369/yt-hyperframes-agent` is a HyperFrames-based agentic toolkit for tutorial/news-style YouTube videos.[^22_6]
- It handles optional transcript-based filler/retake cuts, AI edit direction using Kimi K2.6 vision or OpenAI text, text overlays, motion graphics, and B-roll planning.[^22_6]
- It loads optional SRT or Whisper verbose JSON; when word timestamps exist, it detects filler words and retake phrases.[^22_6]
- If no transcript is supplied, it relies more on gap removal and visual timing and generates fewer text overlays.[^22_6]
- It has GitHub Actions automation.[^22_7]

**LIKELY INFERENCE**

- This is a useful reference for **transcript-quality-aware degradation**: when word timing is absent, the system should reduce caption precision and rely more on visual/gap timing.
- Its filler/retake detection suggests phrase-level cleanup beyond simple silence removal.

**UNKNOWN**

- License, maturity, and quality.
- Whether retake detection is reliable enough for production.
- Whether it supports multi-candidate edits and B-roll provenance.

**RECOMMENDATION: STUDY.**[^22_7][^22_6]

## Updated B-roll/caption architecture

```text
Ingest
  → normalize / proxy
  → transcribe with strict monotonic word timestamps
  → detect speakers, faces, scene boundaries, silence, filler/retakes

Segment
  → transcript beats
  → phrase-aware caption pages
  → accent-word selection
  → visual-help detection

Plan
  → beat type
      ├── personal footage
      ├── licensed stock
      ├── brand capture / product UI
      ├── motion graphic
      └── no visual / speaker-only

Retrieve
  → user library first
  → licensed stock fallback
  → swappable candidates
  → provenance + license + relevance score

Layout
  → face/chin-aware caption placement
  → speaker visibility constraints
  → safe-area / platform-specific layout
  → motion-graphic placement

Render
  → Remotion or HyperFrames
  → deterministic timeline
  → captions + B-roll + SFX/music

Verify
  → frame checks
  → caption obstruction check
  → B-roll relevance/continuity check
  → transcript/frame-count verification
```

This combines Autobroll’s caption placement and B-roll hierarchy, B-Roll Finder’s beat routing, short-form-vibe-edit’s motion mapping, and Proofcut’s render verification.[^22_8][^22_9][^22_1][^22_4]

## Updated TOP 10 tools/repos

1. **andriidrok1/autobroll** — closest open-source social-clip workflow: takes → narrative order → silence cuts → captions → B-roll → Remotion timeline.[^22_2][^22_1]
2. **louisedesadeleer/b-roll-finder** — MIT; transcript-beat routing, scoring, exact-word placement, contact-sheet verification.[^22_9][^22_10]
3. **WhiteTowerAI/cut-as-code** — MIT; transcript-timed B-roll with reviewed candidates and provenance.[^22_11][^22_12][^22_13]
4. **gquthier/autonomous-shortform-facecam-editing** — MIT; brand capture, word-synced captions, HyperFrames ad pipeline.[^22_5]
5. **slimmsyd/short-form-vibe-edit** — transcript beats → motion-graphic matching → Remotion render.[^22_4]
6. **KyaniteLabs/kinocut** — Apache-2.0; guarded FFmpeg MCP, Video Receipts, preflight validation, repurposing.[^22_14][^22_15][^22_16]
7. **DaVinci Resolve MCP** — MIT; strongest professional-NLE bridge with compound/granular modes.[^22_17][^22_18][^22_19]
8. **Aurora** — tool-using VLM agent; structured plan, reference retrieval, masks, plan-level DPO.[^22_20][^22_21]
9. **CutClaw** — Playwriter/Editor/Reviewer agents; music-synced long-to-short editing.[^22_22][^22_23][^22_24]
10. **VideoDB Director** — MIT agent framework with modular search/edit/brand/publish agents.[^22_25][^22_26][^22_27]

## Updated TOP 10 IDEOGEN ideas

1. **Use face-aware caption placement.** Detect the speaker’s face/chin and place captions below the mouth, respecting platform safe areas.[^22_1]
2. **Use phrase-aware caption pages.** Group words into readable caption blocks rather than exposing every word simultaneously.[^22_1]
3. **Select accent words automatically.** Emphasize only the few words that carry meaning, rather than styling every word.[^22_1]
4. **Prefer user-library B-roll.** Search the creator’s own indexed footage before licensed stock or generated visuals.[^22_1]
5. **Offer swappable B-roll candidates.** Let users approve, reject, or replace B-roll without regenerating the entire edit.[^22_1]
6. **Map transcript beats to visual treatments.** Classify each beat, then choose a template or generate a bespoke motion component.[^22_4]
7. **Ingest brand context safely.** Capture palette, product sections, screenshots, and scroll footage as B-roll/design constraints, subject to rights review.[^22_5]
8. **Degrade gracefully without word timestamps.** If ASR timing is weak, reduce caption precision and rely more on visual/gap timing.[^22_6]
9. **Use strict monotonic timestamps.** Enforce monotonic word timing to prevent caption/audio drift.[^22_5]
10. **Verify captions and B-roll visually.** Check caption obstruction, wrong-shot B-roll, continuity breaks, and timing drift after render.[^22_8][^22_9][^22_1]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^22_28][^22_29][^22_30]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^22_31][^22_32][^22_33]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^22_34][^22_35][^22_36]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^22_37][^22_38][^22_39]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^22_40][^22_41][^22_42]

## Updated TOP 5 unsolved opportunities

1. **Face-aware caption/B-roll layout.** Autobroll demonstrates chin-aware caption placement; commercial clippers generally do not document speaker-aware layout constraints.[^22_1]
2. **User-library-first B-roll with swappable candidates.** Autobroll and B-Roll Finder show the pattern; commercial products mostly use generic contextual stock.[^22_9][^22_1]
3. **Beat-typed motion graphics.** short-form-vibe-edit maps transcript beats to templates or bespoke components; commercial products mostly use preset caption/B-roll effects.[^22_4]
4. **Brand-context-aware editing.** autonomous-shortform-facecam-editing shows brand capture can drive B-roll/design, but rights-safe brand ingestion remains unsolved.[^22_5]
5. **Render-level caption/B-roll verification.** B-Roll Finder and Proofcut point toward visual/transcript verification; commercial clippers generally do not expose it.[^22_8][^22_9]

<span style="display:none">[^22_43][^22_44][^22_45][^22_46][^22_47][^22_48][^22_49][^22_50][^22_51][^22_52][^22_53][^22_54][^22_55][^22_56][^22_57][^22_58][^22_59][^22_60][^22_61][^22_62][^22_63][^22_64][^22_65]</span>

<div align="center">⁂</div>

[^22_1]: https://github.com/andriidrok1/autobroll

[^22_2]: https://github.com/andriidrok1

[^22_3]: https://github.com/topics/short-form

[^22_4]: https://github.com/slimmsyd/short-form-vibe-edit/blob/main/CLAUDE.md

[^22_5]: https://github.com/gquthier/autonomous-shortform-facecam-editing

[^22_6]: https://github.com/sanky369/yt-hyperframes-agent

[^22_7]: https://github.com/sanky369/yt-hyperframes-agent/actions

[^22_8]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^22_9]: https://www.aiosguide.com/articles/b-roll-finder

[^22_10]: https://github.com/louisedesadeleer/b-roll-finder

[^22_11]: https://github.com/WhiteTowerAI/cut-as-code

[^22_12]: https://www.skills.sh/whitetowerai/cut-as-code

[^22_13]: https://agentskillshub.top/skill/WhiteTowerAI/cut-as-code/

[^22_14]: https://github.com/inematds/mcp-video

[^22_15]: https://kinocut.dev/receipt

[^22_16]: https://mcprepository.com/kyanitelabs/kinocut

[^22_17]: https://github.com/samuelgursky/davinci-resolve-mcp

[^22_18]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^22_19]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^22_20]: https://arxiv.deeppaper.ai/papers/2605.18748v1

[^22_21]: https://www.themoonlight.io/en/review/aurora-unified-video-editing-with-a-tool-using-agent

[^22_22]: https://arxiv.org/html/2603.29664v1

[^22_23]: https://www.nemovideo.com/blog/cutclaw-ai-agentic-video-editing

[^22_24]: https://www.sourcepulse.org/projects/27634200

[^22_25]: https://deepwiki.com/video-db/Director/1.2-key-concepts

[^22_26]: https://github.com/video-db/Director

[^22_27]: https://www.videodb.io/platform.md

[^22_28]: https://help.opus.pro/docs/article/9947095-clip-anything

[^22_29]: https://help.opus.pro/docs/article/clipanything-qa-1

[^22_30]: https://www.media.io/comparison/opusclip-review.html

[^22_31]: https://docs.vizard.ai/reference/submit

[^22_32]: https://docs.vizard.ai/docs/advanced

[^22_33]: https://valmera.io/blog/vizard-review

[^22_34]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^22_35]: https://help.descript.com/api-and-mcp/mcp

[^22_36]: https://www.descript.com/mcp

[^22_37]: https://www.submagic.co/api

[^22_38]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^22_39]: https://docs.submagic.co/api-reference/upload-project

[^22_40]: https://mcp.film/categories/editing-post/

[^22_41]: https://mcp.film/mcps/davinci-resolve/

[^22_42]: https://mcp.film/mcps/after-effects/

[^22_43]: https://github.com/Bomx/super-video-maker-skill

[^22_44]: https://github.com/uhub/awesome-agent-skills

[^22_45]: https://github.com/uhub/awesome-agent-skills/blob/master/README.md

[^22_46]: https://github.com/gquthier/autonomous-shortform-facecam-editing/blob/main/README.md

[^22_47]: https://www.remotion.dev/docs/resources

[^22_48]: https://www.remotion.dev/docs/terms

[^22_49]: https://github.com/topics/paid-social

[^22_50]: https://github.com/remotion-dev/remotion/blob/main/README.md

[^22_51]: https://github.com/remotion-dev/remotion/blob/main/LICENSE.md

[^22_52]: https://github.com/gquthier

[^22_53]: https://www.remotion.dev/docs/recorder/editing/b-roll

[^22_54]: https://www.remotion.dev/docs/license

[^22_55]: https://github.com/andriidrok1/open-receptionist

[^22_56]: https://autobroll.io/

[^22_57]: https://arxiv.org/pdf/2604.07721.pdf

[^22_58]: https://arxiv.org/html/2610.01884v1

[^22_59]: https://github.com/topics/b-roll

[^22_60]: https://github.com/noeltock/video-editor/blob/main/references/agentic-video-landscape.md

[^22_61]: https://github.com/AKMessi/vex

[^22_62]: https://github.com/ScreenKite/awesome-ai-video-editing

[^22_63]: https://github.com/remotion-dev

[^22_64]: https://github.com/heygen-com/hyperframes/blob/main/README.md

[^22_65]: https://github.com/hyperframes/hyperframes/blob/main/README.md


---

# More Findings: The Core Local Stack Is Now Clear

The strongest new conclusion is that IDEOGEN’s most practical open-source foundation is not one giant agent repo, but a **four-layer local stack**: WhisperX for word-level speech structure, FFmpeg/Kinocut for guarded execution, HyperFrames or Remotion for motion graphics, and OTIO for the canonical editable timeline. This combination is permissively licensed enough to prototype quickly, while preserving a path to professional Resolve/Premiere delivery.[^23_1][^23_2][^23_3]

## WhisperX: the best caption/timing foundation

**PUBLIC FACT**

- WhisperX provides fast Whisper-based ASR with improved timestamp accuracy through forced alignment, VAD preprocessing, word-level timestamps, and speaker diarization.[^23_4][^23_1]
- A fork/description reports up to 70× realtime speed with `large-v2` on GPU.[^23_5][^23_6]
- WhisperX is BSD-2-Clause; OpenAI Whisper is MIT; pyannote.audio code is MIT; the default `community-1` diarization weights are CC-BY-4.0 with attribution.[^23_3]
- Autobroll uses WhisperX for per-clip word timestamps; autonomous-shortform-facecam-editing uses whisper.cpp for word-level, strictly monotonic timestamps.[^23_7][^23_8]

**LIKELY INFERENCE**

- WhisperX is the strongest default for IDEOGEN’s caption, B-roll placement, filler detection, and speaker-aware editing layers.
- Forced alignment matters because caption/B-roll placement needs stable word boundaries, not merely sentence-level transcription.
- Diarization enables speaker-aware captions, multicam selection, and interview editing.

**UNKNOWN**

- Accuracy on noisy vertical/social audio, overlapping speakers, music-heavy footage, and multilingual content.
- GPU cost and throughput at SaaS scale.
- Whether its diarization weights require attribution in product UI/documentation.

**RECOMMENDATION: ADOPT.** Use WhisperX (or an equivalent forced-alignment ASR stack) as the canonical word-level timing source.[^23_1][^23_3]

## HyperFrames: strongest permissive motion-render alternative

**PUBLIC FACT**

- HyperFrames is an open-source, agent-native HTML-to-video rendering system that turns HTML, CSS, media, and seekable animations into deterministic MP4s.[^23_9][^23_10][^23_11]
- It supports Claude Code, Codex, Cursor, Gemini CLI, IBM Bob, and other skill-capable coding agents.[^23_2]
- It is Apache-2.0, with no per-render fees or commercial-use thresholds.[^23_2]
- It uses data attributes, a GSAP timeline, CSS, browser rendering, and FFmpeg export.[^23_12][^23_13]
- It supports captions/subtitles, TTS narration, audio-reactive animation, scene transitions, and variable-driven parameterized renders.[^23_12]

**LIKELY INFERENCE**

- HyperFrames is likely the best default motion-graphics engine for IDEOGEN because its Apache-2.0 license avoids Remotion’s commercial-license complexity.
- Its HTML/CSS/GSAP model is highly compatible with LLM-generated layouts, brand systems, and deterministic templates.
- Its non-interactive CLI makes it suitable for server-side, headless rendering.

**UNKNOWN**

- Rendering throughput, GPU/browser-pool cost, and font/media licensing.
- Frame-accurate integration with external OTIO timelines.
- Long-term maintenance and compatibility with browser/Chromium versions.

**RECOMMENDATION: ADOPT / PROTOTYPE.** Prefer HyperFrames for IDEOGEN’s first motion-graphics engine; keep Remotion as an optional adapter.[^23_14][^23_9][^23_2]

## Remotion: powerful but commercially constrained

**PUBLIC FACT**

- Remotion is a React framework for creating videos programmatically; its official resources list includes templates, libraries, building blocks, and examples.[^23_15]
- Remotion uses a special proprietary license and requires obtaining a company license for eligible companies; individuals and small companies have separate allowances.[^23_16][^23_17]
- Its official license/pricing page covers commercial use, payments, terms, telemetry, and FAQ.[^23_18]
- Remotion’s recorder includes a B-roll feature that overlays recorded scenes with additional video/photo footage placed in `public`.[^23_19]

**LIKELY INFERENCE**

- Remotion remains the richest React motion ecosystem, but it is not the safest default for a closed-source SaaS without a commercial-license review.
- Its B-roll feature confirms that “overlay recorded scenes with additional footage” is a recognized first-class editing primitive.

**UNKNOWN**

- Exact current pricing tiers and field-of-use restrictions.
- Whether server-side rendering at SaaS scale requires a company/enterprise license.
- Whether IDEOGEN’s customer base would trigger company-license thresholds.

**RECOMMENDATION: PROTOTYPE only after legal review; use HyperFrames as the default first engine.**[^23_20][^23_16][^23_18]

## Autobroll: closest open product blueprint

**PUBLIC FACT**

- Autobroll is a browser-based Remotion editor that auto-arranges takes, cuts silence, writes phrase-aware captions, selects accent words with Gemini, places captions under the speaker’s chin using frame analysis, finds B-roll preferring user footage, and allows CapCut-style manual polish.[^23_7]
- It uses WhisperX per-clip word timestamps and caches them per clip.[^23_7]
- Auto B-roll uses Gemini to identify moments where a visual helps, prefers uploaded footage, and falls back to Pexels with swappable alternatives.[^23_7]
- It has 17 stars in the `whisperx` GitHub topic snapshot.[^23_21]

**LIKELY INFERENCE**

- Autobroll’s “prefer uploaded footage” rule is the correct default B-roll hierarchy for authenticity and rights posture.
- Its chin-aware caption placement is a concrete solution to a major short-form layout failure: captions covering the speaker’s mouth.
- Its “swappable alternatives” implies candidate B-roll, which is essential for human approval.

**UNKNOWN**

- License and long-term maintenance.
- Whether B-roll relevance uses semantic retrieval, visual continuity, or both.
- Whether it supports non-contiguous narrative assembly beyond arranging takes.

**RECOMMENDATION: STUDY deeply; PROTOTYPE concepts.**[^23_22][^23_7]

## Updated recommended local stack

| Layer | First choice | Why | License / risk | Alternative |
| :-- | :-- | :-- | :-- | :-- |
| **ASR / word timing** | **WhisperX** | Word timestamps, forced alignment, VAD, diarization | BSD-2-Clause; CC-BY-4.0 diarization weights | whisper.cpp, Deepgram, AssemblyAI [^23_1][^23_3] |
| **Media execution** | **Kinocut / mcp-video** | Guarded FFmpeg, preflight validation, Video Receipts, repurposing | Apache-2.0 | Raw FFmpeg, VideoDB Director [^23_23][^23_24][^23_25] |
| **Motion graphics** | **HyperFrames** | Agent-native HTML/CSS/GSAP → deterministic MP4; Apache-2.0 | Apache-2.0 | Remotion, After Effects [^23_9][^23_14][^23_2] |
| **Canonical timeline** | **OpenTimelineIO** | Interoperable, editable editorial representation | Apache-2.0 | FCPXML, Premiere XML, custom JSON [^23_26] |
| **Professional delivery** | **DaVinci Resolve MCP** | Editing, grading, Fusion, Fairlight, render automation | MIT bridge; Resolve Studio terms | Premiere MCP, Adobe APIs [^23_27][^23_28][^23_29] |
| **Agent orchestration** | **VideoDB Director** | Modular agents, tools, sessions, reasoning engine | MIT framework; VideoDB backend dependency | FireRed, LangGraph, custom orchestrator [^23_30][^23_31][^23_32] |
| **B-roll reasoning** | **B-Roll Finder pattern** | Beat typing, source routing, candidate review, exact-word placement | MIT skill | Autobroll, cut-as-code, custom planner [^23_33][^23_34][^23_35] |
| **Render verification** | **Proofcut pattern** | Transcribe render, count frames, compare against intended edit | Source-available; verify license | Kinocut receipts, custom verifier [^23_36][^23_37][^23_38] |

## Updated TOP 10 tools/libraries

1. **WhisperX** — word-level timestamps, forced alignment, VAD, diarization; best caption/B-roll timing foundation.[^23_3][^23_1]
2. **HyperFrames** — Apache-2.0 agent-native HTML-to-video rendering; best default motion-graphics engine.[^23_9][^23_14][^23_2]
3. **Kinocut / mcp-video** — guarded FFmpeg MCP, Video Receipts, preflight validation, repurposing.[^23_23][^23_24][^23_25]
4. **OpenTimelineIO** — canonical editable timeline representation.[^23_26]
5. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; compound/granular modes.[^23_27][^23_28][^23_29]
6. **VideoDB Director** — MIT agent framework with modular agents, tools, sessions, and VideoDB backend.[^23_30][^23_31][^23_32]
7. **Autobroll** — closest open-source social-clip workflow: takes, captions, B-roll, Remotion timeline.[^23_22][^23_7]
8. **B-Roll Finder** — MIT; transcript-beat routing, scoring, exact-word placement, contact-sheet verification.[^23_34][^23_35]
9. **Aurora** — tool-using VLM agent; structured plan, reference retrieval, masks, plan-level DPO.[^23_39][^23_40]
10. **Proofcut** — OTIO-native render verification via transcript diff and frame counting.[^23_36][^23_37][^23_38]

## Updated TOP 10 IDEOGEN ideas

1. **Make WhisperX word timing the canonical alignment source.** All captions, B-roll, SFX, zooms, and emphasis should reference the same word-level timeline.[^23_1][^23_3]
2. **Use HyperFrames as the default motion engine.** Keep Remotion behind an adapter if its commercial license is later approved.[^23_14][^23_2][^23_9]
3. **Use face-aware caption placement.** Place captions below the speaker’s chin, not over the mouth.[^23_7]
4. **Use phrase-aware caption pages.** Group words into readable blocks and emphasize only selected accent words.[^23_7]
5. **Use user-library-first B-roll.** Search the creator’s own indexed footage before licensed stock or generated visuals.[^23_7]
6. **Offer swappable B-roll candidates.** Let users approve, reject, or replace B-roll without regenerating the entire edit.[^23_7]
7. **Use beat-typed motion graphics.** Classify each transcript beat, then choose a template or generate a bespoke component.[^23_41]
8. **Use strict monotonic timestamps.** Enforce monotonic word timing to prevent caption/audio drift.[^23_8]
9. **Verify the render.** Transcribe the output, count frames, inspect caption/B-roll frames, and compare against the intended edit.[^23_35][^23_37][^23_36]
10. **Use OTIO as the source of truth.** MP4, XML, and social publishing are downstream render/publish targets.[^23_37][^23_26]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^23_42][^23_43][^23_44]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^23_45][^23_46][^23_47]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^23_48][^23_49][^23_50]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^23_51][^23_52][^23_53]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^23_54][^23_55][^23_56]

## Updated TOP 5 unsolved opportunities

1. **Face-aware caption/B-roll layout.** Autobroll demonstrates chin-aware caption placement; commercial clippers generally do not document speaker-aware layout constraints.[^23_7]
2. **User-library-first B-roll with swappable candidates.** Autobroll and B-Roll Finder show the pattern; commercial products mostly use generic contextual stock.[^23_35][^23_7]
3. **Beat-typed motion graphics.** short-form-vibe-edit maps transcript beats to templates or bespoke components; commercial products mostly use preset caption/B-roll effects.[^23_41]
4. **Render-level caption/B-roll verification.** B-Roll Finder and Proofcut point toward visual/transcript verification; commercial clippers generally do not expose it.[^23_36][^23_35]
5. **License-safe motion rendering.** HyperFrames’ Apache-2.0 model is a clearer default than Remotion’s special commercial license for a closed SaaS.[^23_16][^23_18][^23_2]

<span style="display:none">[^23_57][^23_58][^23_59][^23_60][^23_61][^23_62][^23_63][^23_64][^23_65][^23_66][^23_67][^23_68][^23_69][^23_70][^23_71][^23_72]</span>

<div align="center">⁂</div>

[^23_1]: https://github.com/m-bain/whisperX/blob/main/README.md

[^23_2]: https://github.com/heygen-com/hyperframes/blob/097250e1/README.md?plain=1

[^23_3]: https://www.forasoft.com/learn/ai-for-video-engineering/articles-ai/whisperx-diarization-word-level-timestamps

[^23_4]: https://github.com/VR-13/WhisperX/blob/main/README.md

[^23_5]: https://github.com/SubstrateLabs/whisperx/blob/main/README.md

[^23_6]: https://github.com/sorgfresser/whisperX-cpp

[^23_7]: https://github.com/andriidrok1/autobroll

[^23_8]: https://github.com/gquthier/autonomous-shortform-facecam-editing

[^23_9]: https://github.com/hyperframes

[^23_10]: https://github.com/heygen-com/hyperframes

[^23_11]: https://github.com/hyperframes/hyperframes/blob/main/README.md

[^23_12]: https://tool.lu/en_US/skill/s/2QH

[^23_13]: https://silenceper.com/en/article/2026-05-02-hyperframes-html-video-rendering/

[^23_14]: https://hyperframes.app/docs/1-startup/1-introduction

[^23_15]: https://www.remotion.dev/docs/resources

[^23_16]: https://github.com/remotion-dev/remotion/blob/main/README.md

[^23_17]: https://github.com/remotion-dev/remotion/blob/main/LICENSE.md

[^23_18]: https://www.remotion.dev/docs/license

[^23_19]: https://www.remotion.dev/docs/recorder/editing/b-roll

[^23_20]: https://www.remotion.dev/docs/ai/skills

[^23_21]: https://github.com/topics/whisperx

[^23_22]: https://github.com/andriidrok1

[^23_23]: https://github.com/inematds/mcp-video

[^23_24]: https://kinocut.dev/receipt

[^23_25]: https://mcprepository.com/kyanitelabs/kinocut

[^23_26]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^23_27]: https://github.com/samuelgursky/davinci-resolve-mcp

[^23_28]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^23_29]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^23_30]: https://deepwiki.com/video-db/Director/1.2-key-concepts

[^23_31]: https://github.com/video-db/Director

[^23_32]: https://www.videodb.io/platform.md

[^23_33]: https://github.com/WhiteTowerAI/cut-as-code

[^23_34]: https://github.com/louisedesadeleer/b-roll-finder

[^23_35]: https://www.aiosguide.com/articles/b-roll-finder

[^23_36]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^23_37]: https://github.com/tydude001/proofcut/blob/main/README.md

[^23_38]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^23_39]: https://arxiv.deeppaper.ai/papers/2605.18748v1

[^23_40]: https://www.themoonlight.io/en/review/aurora-unified-video-editing-with-a-tool-using-agent

[^23_41]: https://github.com/slimmsyd/short-form-vibe-edit/blob/main/CLAUDE.md

[^23_42]: https://help.opus.pro/docs/article/9947095-clip-anything

[^23_43]: https://help.opus.pro/docs/article/clipanything-qa-1

[^23_44]: https://www.media.io/comparison/opusclip-review.html

[^23_45]: https://docs.vizard.ai/reference/submit

[^23_46]: https://docs.vizard.ai/docs/advanced

[^23_47]: https://valmera.io/blog/vizard-review

[^23_48]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^23_49]: https://help.descript.com/api-and-mcp/mcp

[^23_50]: https://www.descript.com/mcp

[^23_51]: https://www.submagic.co/api

[^23_52]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^23_53]: https://docs.submagic.co/api-reference/upload-project

[^23_54]: https://mcp.film/categories/editing-post/

[^23_55]: https://mcp.film/mcps/davinci-resolve/

[^23_56]: https://mcp.film/mcps/after-effects/

[^23_57]: https://github.com/VR-13/WhisperX

[^23_58]: https://github.com/mjibly2/whisperx

[^23_59]: https://github.com/m-bain/whisperX/blob/2cfd7b7c/README.md?plain=1

[^23_60]: https://github.com/caviri/BetterWhisperX

[^23_61]: https://github.com/ThePlasmak/whisperx

[^23_62]: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository

[^23_63]: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes

[^23_64]: https://github.com/openai/whisper/blob/main/LICENSE

[^23_65]: https://raw.githubusercontent.com/m-bain/whisperX/main/README.md

[^23_66]: https://github.com/gquthier/autonomous-shortform-facecam-editing/blob/main/README.md

[^23_67]: https://github.com/topics/short-form

[^23_68]: https://github.com/heygen-com/hyperframes/blob/main/README.md

[^23_69]: https://www.remotion.dev/docs/terms

[^23_70]: https://github.com/topics/b-roll

[^23_71]: https://github.com/remotion-dev

[^23_72]: https://github.com/andriidrok1/open-receptionist


---

# Deepest New Find: HyperFrames Student Kit and VibeFrame Complete the Production Stack

The strongest new discovery is **`nateherkai/hyperframes-student-kit`**: a 14-skill, transcript-driven editing kit with silence cutting, mistake detection, reviewed cut rendering, transcript retiming, EDL review, beat-sync validation, preflight tools, and 406 motion-graphics cards. It is likely the closest open-source **end-to-end talking-head-to-short** workflow found so far.[^24_1][^24_2][^24_3]

## HyperFrames Student Kit: closest end-to-end blueprint

**PUBLIC FACT**

- The kit targets Codex/Claude Code workflows for editing videos, reels, and YouTube Shorts using user-supplied footage.[^24_2][^24_1]
- Its capabilities include:
    - transcription
    - silence cutting
    - mistake detection
    - reviewed cut rendering
    - transcript retiming
    - EDL review
    - beat-sync validation
    - preflight tools.[^24_1][^24_2]
- It includes 406 draft motion-graphics cards across two styles, with manifests, CSS tokens, and editable slots.[^24_2]
- Its storytelling skill frames the visual layer as “one persistent world the camera moves through,” rather than a sequence of separate graphics.[^24_4]
- It uses local HyperFrames rendering, transcript-driven cuts, and reusable motion graphics.[^24_3]
- Its workflow includes dead-air removal, mistake review, story planning, and HyperFrames/GSAP motion graphics.[^24_3][^24_2]

**LIKELY INFERENCE**

- This kit combines several previously separate best patterns:
    - Whisper-style transcript timing
    - silence/mistake removal
    - human-reviewed cuts
    - EDL review
    - beat-sync validation
    - reusable motion-card library
    - HyperFrames rendering.
- “Reviewed cut rendering” suggests a render-review loop, while “transcript retiming” suggests it can correct timing drift after a cut.
- “EDL review” implies a human-readable/editable intermediate representation before final render.

**UNKNOWN**

- License, star count, maintenance cadence, and actual edit quality.
- Whether its mistake detection is reliable enough for production.
- Whether its motion cards are brand-adaptable and commercially reusable.
- Whether it supports non-contiguous narrative assembly and B-roll provenance.

**RECOMMENDATION: ADOPT architecture / PROTOTYPE.** This is now one of the highest-priority open-source references for IDEOGEN.[^24_1][^24_2][^24_3]

## VibeFrame: best cost-governed generation layer

**PUBLIC FACT**

- VibeFrame is a CLI and MCP server for coding agents that uses user-supplied keys for Seedance, Runway, Veo, Kling, and Gemini Omni.[^24_5][^24_6]
- Every paid step sits behind a dry run and a hard `--max-cost` ceiling.[^24_6][^24_5]
- `--dry-run` prices the whole build without calling a provider or requiring an API key.[^24_6]
- If the estimate exceeds the ceiling, the build refuses to start.[^24_6]
- Failures return machine-readable recovery actions rather than stack traces.[^24_5][^24_6]
- Tools include `inspect_media`, `inspect_video`, `generate_motion`, and `edit_silence_cut`; the latter can use FFmpeg or Gemini.[^24_5]
- VibeFrame owns frontier-model generation, dry runs/cost ceilings, storyboard/design files, build reports, render inspection, edit/remix commands, and host-agent guidance.[^24_6]
- Its prompting guidance explicitly recommends `vibe build --dry-run` and `--max-cost`.[^24_7]

**LIKELY INFERENCE**

- VibeFrame’s cost model is more mature than most open-source video agents: estimate → cap → execute → report → recover.
- Its separation of **generation**, **composition**, **render inspection**, and **edit/remix** is a good production boundary.
- Its machine-readable recovery actions could reduce failed-agent loops dramatically.

**UNKNOWN**

- License and whether it can be embedded in a commercial SaaS.
- Whether cost estimates are accurate across providers and retries.
- Whether it supports source-footage-only editing without generative video.

**RECOMMENDATION: ADOPT the cost-governance pattern; PROTOTYPE integration.**[^24_7][^24_5][^24_6]

## Other new tools

| Tool / repo | What it does | Why it matters | License / risk | Recommendation |
| :-- | :-- | :-- | :-- | :-- |
| **hyperframes-student-kit** | 14 skills; transcript cuts, silence removal, mistake detection, reviewed rendering, retiming, EDL review, beat-sync validation, preflight; 406 motion cards | Closest end-to-end open-source talking-head-to-short workflow | U | **ADOPT architecture / PROTOTYPE** [^24_1][^24_2][^24_3] |
| **VibeFrame** | CLI + MCP for frontier generation with dry runs, hard cost cap, build reports, render inspection, edit/remix | Best cost-governed generation layer | U | **ADOPT pattern / PROTOTYPE** [^24_5][^24_6] |
| **media-pipeline-mcp** | MCP surfaces for image/video/audio/OCR/TTS/STT; chainable workflows with per-step prompts and quality gates | Includes dry-run-then-execute example that estimates cost and aborts on budget exceedance | U | **STUDY / PROTOTYPE** [^24_8] |
| **Pexels AI Video Downloader** | Gemini extracts visual scenes from text/scripts, then downloads matching Pexels videos | Simple reference for text/script → stock-scene retrieval | MIT; Pexels/Gemini terms apply | **STUDY** [^24_9] |
| **Remotion AI Hub** | Central hub for Remotion agent creation: guides, prompts, skills, templates, QA tools | Useful Remotion ecosystem radar | MIT hub; Remotion separately licensed | **MONITOR** [^24_10] |
| **HyperFrames** | Apache-2.0 HTML/CSS/GSAP → deterministic MP4; agent skills; no per-render fees | Best permissive motion-render engine | Apache-2.0 | **ADOPT / PROTOTYPE** [^24_11][^24_12] |
| **WhisperX** | Word-level timestamps, forced alignment, VAD, diarization | Best caption/B-roll timing foundation | BSD-2-Clause; CC-BY-4.0 diarization weights | **ADOPT** [^24_13][^24_14] |

## Updated production architecture

```text
Ingest
  → probe media / normalize / proxy
  → WhisperX word timestamps + diarization
  → scene / face / object / audio-event indexing

Plan
  → transcript beats
  → story beats
  → silence / filler / mistake removal
  → candidate Edit Blueprints
  → dry-run cost estimate

Review
  → EDL / blueprint review
  → B-roll candidate contact sheet
  → beat-sync validation
  → human approval gates

Execute
  → guarded FFmpeg / Kinocut tools
  → HyperFrames motion cards
  → OTIO timeline
  → Resolve / Premiere delivery adapter

Verify
  → transcript-diff verification
  → frame-count verification
  → caption-obstruction check
  → B-roll relevance / continuity check
  → loudness / delivery checks

Learn
  → approved edits
  → rejected candidates
  → revision feedback
  → Edit DNA / preference model
```

This combines the strongest verified patterns from HyperFrames Student Kit, VibeFrame, Kinocut, Proofcut, B-Roll Finder, Autobroll, Aurora, and Timeline-Bench.[^24_15][^24_16][^24_17][^24_1][^24_6]

## Updated TOP 10 tools/libraries

1. **HyperFrames Student Kit** — closest end-to-end open-source talking-head-to-short workflow; transcript cuts, review, retiming, EDL, beat sync, preflight, 406 motion cards.[^24_2][^24_3][^24_1]
2. **WhisperX** — word-level timestamps, forced alignment, VAD, diarization; best caption/B-roll timing foundation.[^24_13][^24_14]
3. **HyperFrames** — Apache-2.0 agent-native HTML-to-video rendering; best default motion engine.[^24_11][^24_18][^24_19]
4. **Kinocut / mcp-video** — guarded FFmpeg MCP, Video Receipts, preflight validation, repurposing.[^24_20][^24_21][^24_22]
5. **VibeFrame** — best cost-governed generation/MCP layer: dry runs, hard cost cap, build reports, recovery actions.[^24_5][^24_6]
6. **OpenTimelineIO** — canonical editable timeline representation.[^24_23]
7. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; compound/granular modes.[^24_24][^24_25][^24_26]
8. **Autobroll** — closest open-source social-clip product pattern: takes, captions, B-roll, Remotion timeline.[^24_17][^24_27]
9. **B-Roll Finder** — MIT; transcript-beat routing, scoring, exact-word placement, contact-sheet verification.[^24_16][^24_28]
10. **Proofcut** — OTIO-native render verification via transcript diff and frame counting.[^24_29][^24_30][^24_15]

## Updated TOP 10 IDEOGEN ideas

1. **Build a 14-skill-style editing graph.** Separate transcription, silence cutting, mistake detection, reviewed rendering, retiming, EDL review, beat-sync validation, preflight, and motion graphics.[^24_1][^24_2]
2. **Use a motion-card library, not free-form prompts.** Store 100s of reusable motion cards with manifests, CSS tokens, editable slots, and preview assets.[^24_2]
3. **Treat the visual layer as one persistent world.** Maintain consistent brand/world state across beats instead of generating disconnected graphics.[^24_4]
4. **Make dry-run pricing mandatory before paid generation.** Price the full build, apply a hard budget ceiling, and refuse execution if the estimate exceeds it.[^24_5][^24_6]
5. **Return machine-readable recovery actions on failure.** Do not expose stack traces to users or agents; provide retry, fallback, and repair paths.[^24_6][^24_5]
6. **Use EDL review as a human checkpoint.** Let creators inspect and revise the edit plan before final render.[^24_1][^24_2]
7. **Validate beat sync before render.** Check that cuts, captions, B-roll, and music align to the intended rhythm.[^24_2][^24_1]
8. **Use transcript retiming after cuts.** When silence/filler removal changes timing, retime captions and visual cues rather than leaving drift.[^24_1][^24_2]
9. **Use preflight checks before every render.** Validate media compatibility, timeline integrity, caption timing, B-roll placement, audio levels, and export settings.[^24_2][^24_1]
10. **Verify the final render.** Transcribe the output, count frames, inspect caption/B-roll frames, and compare against the intended edit.[^24_15][^24_16][^24_29]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^24_31][^24_32][^24_33]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^24_34][^24_35][^24_36]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^24_37][^24_38][^24_39]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^24_40][^24_41][^24_42]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^24_43][^24_44][^24_45]

## Updated TOP 5 unsolved opportunities

1. **End-to-end craft quality.** HyperFrames Student Kit has the right workflow pieces, but Timeline-Bench shows agents still fail professional quality on roughly three-quarters of realistic tasks.[^24_46][^24_1]
2. **Cost-governed autonomous editing.** VibeFrame’s dry-run + hard cap + recovery-action pattern is rare in consumer clipping products.[^24_5][^24_6]
3. **Reviewed EDL as a first-class product artifact.** Most clippers show clips; few expose a reviewable, retimable EDL/blueprint before render.[^24_1][^24_2]
4. **Beat-sync validation.** HyperFrames Student Kit explicitly includes it; most commercial clippers treat music as an additive layer rather than a structural constraint.[^24_47][^24_2][^24_1]
5. **Motion-card systems with brand tokens.** A 406-card library with manifests, CSS tokens, and editable slots is a strong pattern for consistent branded motion graphics.[^24_2]

<span style="display:none">[^24_48][^24_49][^24_50][^24_51][^24_52][^24_53][^24_54][^24_55][^24_56][^24_57][^24_58][^24_59][^24_60][^24_61][^24_62]</span>

<div align="center">⁂</div>

[^24_1]: https://github.com/nateherkai/hyperframes-student-kit

[^24_2]: https://github.com/RyotaKun/nate-hyperframes-student-kit

[^24_3]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/CLAUDE.md

[^24_4]: https://github.com/nateherkai/hyperframes-student-kit/blob/HEAD/.claude/skills/video-storytelling/SKILL.md

[^24_5]: https://github.com/vericontext/vibeframe/blob/main/packages/mcp-server/README.md

[^24_6]: https://github.com/vericontext/vibeframe

[^24_7]: https://github.com/vericontext/vibeframe/blob/main/docs/ai-video-prompting.md

[^24_8]: https://github.com/reaatech/media-pipeline-mcp

[^24_9]: https://github.com/addyosmani/pexels-ai-video-downloader

[^24_10]: https://github.com/romangalaxys10-spec/remotion-ai-hub/blob/main/README.md

[^24_11]: https://github.com/heygen-com/hyperframes/blob/097250e1/README.md?plain=1

[^24_12]: https://github.com/zaeem571/hyperframes/blob/main/README.md

[^24_13]: https://github.com/m-bain/whisperX/blob/main/README.md

[^24_14]: https://www.forasoft.com/learn/ai-for-video-engineering/articles-ai/whisperx-diarization-word-level-timestamps

[^24_15]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^24_16]: https://www.aiosguide.com/articles/b-roll-finder

[^24_17]: https://github.com/andriidrok1/autobroll

[^24_18]: https://github.com/hyperframes

[^24_19]: https://hyperframes.app/docs/1-startup/1-introduction

[^24_20]: https://github.com/inematds/mcp-video

[^24_21]: https://kinocut.dev/receipt

[^24_22]: https://mcprepository.com/kyanitelabs/kinocut

[^24_23]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^24_24]: https://github.com/samuelgursky/davinci-resolve-mcp

[^24_25]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^24_26]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^24_27]: https://github.com/andriidrok1

[^24_28]: https://github.com/louisedesadeleer/b-roll-finder

[^24_29]: https://github.com/tydude001/proofcut/blob/main/README.md

[^24_30]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^24_31]: https://help.opus.pro/docs/article/9947095-clip-anything

[^24_32]: https://help.opus.pro/docs/article/clipanything-qa-1

[^24_33]: https://www.media.io/comparison/opusclip-review.html

[^24_34]: https://docs.vizard.ai/reference/submit

[^24_35]: https://docs.vizard.ai/docs/advanced

[^24_36]: https://valmera.io/blog/vizard-review

[^24_37]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^24_38]: https://help.descript.com/api-and-mcp/mcp

[^24_39]: https://www.descript.com/mcp

[^24_40]: https://www.submagic.co/api

[^24_41]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^24_42]: https://docs.submagic.co/api-reference/upload-project

[^24_43]: https://mcp.film/categories/editing-post/

[^24_44]: https://mcp.film/mcps/davinci-resolve/

[^24_45]: https://mcp.film/mcps/after-effects/

[^24_46]: https://papers.cool/arxiv/2609.35143

[^24_47]: https://arxiv.org/html/2603.29664v1

[^24_48]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/README.md

[^24_49]: https://github.com/topics/hyperframes

[^24_50]: https://github.com/nateherkai/

[^24_51]: https://github.com/RohaanA/google-flow-mcp

[^24_52]: https://github.com/topics/motion-graphics

[^24_53]: https://github.com/topics/claude-code?l=html

[^24_54]: https://github.com/topics/reels

[^24_55]: https://github.com/gquthier/autonomous-shortform-facecam-editing/blob/main/README.md

[^24_56]: https://github.com/gquthier/autonomous-shortform-facecam-editing

[^24_57]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/README.md

[^24_58]: https://github.com/slimmsyd/short-form-vibe-edit/blob/main/CLAUDE.md

[^24_59]: https://github.com/topics/short-form

[^24_60]: https://github.com/hyperframes/hyperframes/blob/main/README.md

[^24_61]: https://github.com/remotion-dev/remotion/blob/main/README.md

[^24_62]: https://github.com/heygen-com/hyperframes/blob/main/README.md


---

# Deepest New Find: UploadCheck Is the Missing Quality-Gate Layer

The strongest new discovery is **UploadCheck**: an MCP-based pre-publish QC system that runs 40+ quality gates on a finished video/audio export and returns a **PASS/BLOCK verdict with timestamped findings and agent-ready repair prompts**. This is the missing complement to Proofcut’s render verification and Kinocut’s provenance receipts.[^25_1][^25_2][^25_3]

## UploadCheck: exact QC model

**PUBLIC FACT**

- `ajantoniou/uploadcheck-mcp` is an MCP server for pre-publish media QC for AI agents; it runs 40+ quality gates on video/audio exports from Claude Code, Cursor, or Codex and gates publishing on a pass.[^25_1]
- It returns timestamped fixes and gates publish on a pass.[^25_1]
- The product’s free plan includes 40+ quality gates and 200 checked minutes/month; paid plans from \$99/month lift throughput and add AI gates for garbled speech, continuity, and narration match.[^25_3]
- Base gates include frozen frames, dead air, loudness, caption safe-area, and format checks.[^25_3]
- It produces timestamped frame, audio, caption, and format evidence before upload.[^25_2]
- It returns a real PASS/BLOCK verdict with timestamped findings.[^25_3]
- Its MCP server is listed in the official MCP Registry and provides agent-ready repair prompts.[^25_4][^25_5][^25_6]
- Specialized pages describe checks for morphing, temporal flicker, warped motion, audio/lip desync, garbled speech, clipping, dropouts, loudness, and format issues.[^25_7][^25_8][^25_9]

**LIKELY INFERENCE**

- UploadCheck operationalizes the distinction Timeline-Bench exposes: an agent can produce a technically valid file while still failing professional quality.
- Its “agent-ready repair prompts” pattern is important: QC should not merely say “failed”; it should return a localized, actionable repair instruction.
- A PASS/BLOCK gate is more useful than a score for automated publishing workflows.

**UNKNOWN**

- License for the MCP repo and whether hosted QC usage can be embedded in a commercial SaaS.
- Exact list of all 40+ gates and their thresholds.
- Whether its continuity/narration-match gates can evaluate B-roll relevance, caption accuracy, or narrative coherence.

**RECOMMENDATION: ADOPT the QC-gate pattern; PROTOTYPE integration.**[^25_2][^25_1][^25_3]

## reel-kit: seven-gate human approval workflow

**PUBLIC FACT**

- `antoineblc99/reel-kit` edits a talking-head reel with Claude Code or Codex and publishes from the same chat.[^25_10]
- The agent does the work; the user says “ok” at **seven gates**.[^25_10]
- It uses HyperFrames for HTML→video rendering, Nate Herk’s `short-form-edit` playbook, and PlugKit for publication.[^25_10]
- It is MIT licensed and built on the MIT HyperFrames Student Kit plus Apache-2.0 HyperFrames.[^25_11][^25_10]
- Its motion QA protocol requires:
    - `npm run check` with zero findings
    - `npm run preflight` for root structure, clips, and nested videos
    - `npm run beats` when scenes have a `data-anchor`; entrance must occur between 1.8 seconds before and 0.2 seconds after the word
    - duration diagnostics to prevent black flashes
    - `npm run frames`: inspect one image on each side of every cut at ±0.1 seconds
    - look for cropped face, overflowing text, black frame, double title, or caption over the mouth
    - inspect every hero frame at phone width (375 px)
    - listen to audio junctions
    - write verified checks into `VERIFY.md`
    - render only after the user approves.[^25_12]

**LIKELY INFERENCE**

- This is the most concrete public example of a **human-gated short-form editing workflow**.
- Its ±0.1-second cut-frame inspection is a practical way to catch caption overlap, black flashes, cropped faces, and transition defects.
- Its “phone-width hero-frame” rule directly addresses mobile readability.

**UNKNOWN**

- Whether the seven gates are consistently enforced in code or mainly prompt-driven.
- Whether it supports candidate edit trees or only one linear revision path.
- Whether its PlugKit publication layer supports multi-platform scheduling.

**RECOMMENDATION: ADOPT the seven-gate review model; PROTOTYPE.**[^25_11][^25_12][^25_10]

## claude-video-editing-kit: production-hardened HyperFrames workflow

**PUBLIC FACT**

- `fkimmel25/claude-video-editing-kit` is a lightly extended release of Nate Herk’s MIT-licensed HyperFrames Student Kit.[^25_13]
- It adds a `RENDERING.md` master guide covering timeout traps, source preparation, and a verification protocol, plus a `hyperframes-graphics` skill for per-beat graphic-build discipline.[^25_13]
- It includes 12 example projects, a render pipeline, and Claude skills.[^25_13]
- Code and compositions are MIT; brand assets have a separate note.[^25_13]
- The upstream Student Kit is MIT; HyperFrames is Apache-2.0; GSAP has its own license; font licenses remain with their owners.[^25_14]

**LIKELY INFERENCE**

- This fork’s value is operational: it documents real failure modes—timeouts, source preparation, verification, and per-beat graphic discipline.
- Its separation of code/compositions (MIT) from brand assets is a useful licensing pattern for IDEOGEN template libraries.

**UNKNOWN**

- Exact verification protocol and whether it is automated.
- Whether its client-video lessons generalize to high-volume SaaS.
- Whether its per-beat graphic discipline includes automated visual checks.

**RECOMMENDATION: STUDY / PROTOTYPE.**[^25_14][^25_13]

## Updated quality architecture

```text
Edit Blueprint
  → dry-run cost estimate
  → human approval gates
  → guarded execution
  → OTIO timeline
  → render

Render Verification
  ├── transcript diff
  ├── frame count
  ├── caption safe-area
  ├── caption-over-mouth detection
  ├── cropped-face detection
  ├── black-frame detection
  ├── double-title detection
  ├── frozen-frame detection
  ├── dead-air detection
  ├── loudness / clipping / dropout
  ├── beat-anchor timing
  ├── cut-boundary frame inspection
  ├── phone-width readability
  └── continuity / narration match

Verdict
  ├── PASS
  ├── BLOCK
  └── timestamped repair instructions

Human Review
  → seven-gate approval model
  → publish only after explicit approval
```

This combines Proofcut’s render verification, UploadCheck’s QC gates, reel-kit’s human gates, and Kinocut’s provenance receipts.[^25_15][^25_16][^25_3][^25_10]

## Updated TOP 10 tools/libraries

1. **UploadCheck MCP** — 40+ pre-publish QC gates; PASS/BLOCK verdict; timestamped agent-ready repairs.[^25_2][^25_1][^25_3]
2. **HyperFrames Student Kit** — closest end-to-end open-source talking-head-to-short workflow; transcript cuts, review, retiming, EDL, beat sync, preflight, 406 motion cards.[^25_17][^25_18][^25_19]
3. **reel-kit** — seven-gate human approval workflow; concrete mobile-first motion QA protocol.[^25_12][^25_11][^25_10]
4. **Kinocut / mcp-video** — guarded FFmpeg MCP, Video Receipts, preflight validation, repurposing.[^25_20][^25_21][^25_15]
5. **Proofcut** — OTIO-native render verification via transcript diff and frame counting.[^25_16][^25_22][^25_23]
6. **WhisperX** — word-level timestamps, forced alignment, VAD, diarization.[^25_24][^25_25]
7. **HyperFrames** — Apache-2.0 agent-native HTML-to-video rendering.[^25_26][^25_27][^25_28]
8. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; compound/granular modes.[^25_29][^25_30][^25_31]
9. **VibeFrame** — best cost-governed generation/MCP layer: dry runs, hard cost cap, build reports, recovery actions.[^25_32][^25_33]
10. **OpenTimelineIO** — canonical editable timeline representation.[^25_34]

## Updated TOP 10 IDEOGEN ideas

1. **Make QC a publish gate, not a report.** A failed export should block publishing until repaired or explicitly overridden.[^25_1][^25_3]
2. **Return timestamped repair instructions.** Every QC failure should include exact time, evidence, severity, and a machine-actionable fix.[^25_4][^25_2]
3. **Use a seven-gate human approval model.** Separate research, cut plan, B-roll, captions, audio, visual QA, and final publish approvals.[^25_10]
4. **Inspect frames on both sides of every cut.** Check ±0.1 seconds around each cut for black frames, cropped faces, caption overlap, double titles, and transition defects.[^25_12]
5. **Check hero frames at phone width.** Render/inspect at 375 px width; unreadable mobile text should fail QC.[^25_12]
6. **Validate beat anchors.** Require visual entrances to fall within a defined window around the anchor word/beat.[^25_12]
7. **Use transcript-diff and frame-count verification.** Prove the exported file matches the intended edit, not merely that tool calls succeeded.[^25_22][^25_16]
8. **Use dry-run cost estimates before paid generation.** Price the full build, apply a hard budget ceiling, and refuse execution if exceeded.[^25_33][^25_32]
9. **Use a motion-card library with brand tokens.** Store reusable cards with manifests, CSS tokens, editable slots, and preview assets.[^25_18]
10. **Write a VERIFY.md for every render.** Persist what was checked, what passed, what failed, and what human approval was received.[^25_12]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^25_35][^25_36][^25_37]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^25_38][^25_39][^25_40]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^25_41][^25_42][^25_43]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^25_44][^25_45][^25_46]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^25_47][^25_48][^25_49]

## Updated TOP 5 unsolved opportunities

1. **Publish-gate QC.** UploadCheck proves PASS/BLOCK QC is feasible; commercial clippers generally do not expose pre-publish gates with timestamped repair instructions.[^25_3][^25_1]
2. **Human-gated editing workflows.** reel-kit’s seven-gate model is a strong pattern; most AI clippers optimize for one-click output rather than controlled approval.[^25_10]
3. **Cut-boundary visual verification.** Checking frames on both sides of every cut is a concrete way to catch caption/face/black-frame defects; this is not clearly exposed by mainstream clippers.[^25_12]
4. **Mobile-first readability QC.** Phone-width hero-frame inspection is a practical missing quality gate for vertical social video.[^25_12]
5. **Cost-governed autonomous editing.** VibeFrame’s dry-run + hard cap + recovery-action pattern is rare in consumer clipping products.[^25_32][^25_33]

<span style="display:none">[^25_50][^25_51][^25_52][^25_53][^25_54][^25_55][^25_56][^25_57]</span>

<div align="center">⁂</div>

[^25_1]: https://github.com/ajantoniou/uploadcheck-mcp

[^25_2]: https://uploadcheck.app/

[^25_3]: https://uploadcheck.app/pricing/

[^25_4]: https://theworldofai.org/mcp/app-uploadcheck-uploadcheck/

[^25_5]: https://skillsplayground.com/mcps/appuploadcheck-uploadcheck/

[^25_6]: https://www.pulsemcp.com/servers/uploadcheck

[^25_7]: https://uploadcheck.app/kling-ai-video-qc/

[^25_8]: https://uploadcheck.app/elevenlabs-audio-qc/

[^25_9]: https://uploadcheck.app/veo-video-qc/

[^25_10]: https://github.com/antoineblc99/reel-kit

[^25_11]: https://github.com/antoineblc99/reel-kit/blob/main/README.md

[^25_12]: https://github.com/antoineblc99/reel-kit/blob/main/MOTION.md

[^25_13]: https://github.com/fkimmel25/claude-video-editing-kit

[^25_14]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/THIRD_PARTY_NOTICES.md

[^25_15]: https://kinocut.dev/receipt

[^25_16]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^25_17]: https://github.com/nateherkai/hyperframes-student-kit

[^25_18]: https://github.com/RyotaKun/nate-hyperframes-student-kit

[^25_19]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/CLAUDE.md

[^25_20]: https://github.com/inematds/mcp-video

[^25_21]: https://mcprepository.com/kyanitelabs/kinocut

[^25_22]: https://github.com/tydude001/proofcut/blob/main/README.md

[^25_23]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^25_24]: https://github.com/m-bain/whisperX/blob/main/README.md

[^25_25]: https://www.forasoft.com/learn/ai-for-video-engineering/articles-ai/whisperx-diarization-word-level-timestamps

[^25_26]: https://github.com/hyperframes

[^25_27]: https://hyperframes.app/docs/1-startup/1-introduction

[^25_28]: https://github.com/heygen-com/hyperframes/blob/097250e1/README.md?plain=1

[^25_29]: https://github.com/samuelgursky/davinci-resolve-mcp

[^25_30]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^25_31]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^25_32]: https://github.com/vericontext/vibeframe/blob/main/packages/mcp-server/README.md

[^25_33]: https://github.com/vericontext/vibeframe

[^25_34]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO

[^25_35]: https://help.opus.pro/docs/article/9947095-clip-anything

[^25_36]: https://help.opus.pro/docs/article/clipanything-qa-1

[^25_37]: https://www.media.io/comparison/opusclip-review.html

[^25_38]: https://docs.vizard.ai/reference/submit

[^25_39]: https://docs.vizard.ai/docs/advanced

[^25_40]: https://valmera.io/blog/vizard-review

[^25_41]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^25_42]: https://help.descript.com/api-and-mcp/mcp

[^25_43]: https://www.descript.com/mcp

[^25_44]: https://www.submagic.co/api

[^25_45]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^25_46]: https://docs.submagic.co/api-reference/upload-project

[^25_47]: https://mcp.film/categories/editing-post/

[^25_48]: https://mcp.film/mcps/davinci-resolve/

[^25_49]: https://mcp.film/mcps/after-effects/

[^25_50]: https://github.com/KyaniteLabs/kinocut/blob/master/docs/RECOMMEND.md

[^25_51]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/examples/showcase/README.md

[^25_52]: https://github.com/nateherkai/hyperframes-student-kit/actions

[^25_53]: https://github.com/antoineblc99

[^25_54]: https://uploadcheck.app/higgsfield-video-qc/

[^25_55]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/README.md

[^25_56]: https://github.com/KyaniteLabs/kinocut/blob/master/llms.txt

[^25_57]: https://github.com/vericontext/vibeframe/blob/main/docs/ai-video-prompting.md


---

# Strongest New Find: `claude-video-kit` Has the Best Release-Gate Design

The most directly reusable new project is **`runesleo/claude-video-kit`**: an MIT-licensed, 120-star Agent Skill + Remotion pipeline that binds a review receipt to the exact script, blocks rendering without a valid receipt, verifies the final master with hash-bound QA, and enforces four objective Shorts gates. This is the best public blueprint for IDEOGEN’s **approval → render → verify → distribute** control plane.[^26_1][^26_2][^26_3]

## claude-video-kit: exact release-gate architecture

**PUBLIC FACT**

- It turns a research brief or JSON script into a narrated 9:16 vertical explainer using TTS, caption alignment, and Remotion, without opening a timeline editor.[^26_2]
- Its review receipt must bind to the exact `script.json` before rendering.[^26_2]
- The demo creates a script-bound pass receipt, renders 1080×1920, and runs a Shorts verifier with no API key or upload.[^26_2]
- It has eleven product-defined review checks; pass/fail is judged by the reviewer, while the tool enforces process rather than claiming truth.[^26_2]
- Its release gate lives in `scripts/video_release_gate.py` and `config/video_quality_profile.json`.[^26_2]
- It retains a pre-render receipt, `review-render`, and `verify-shorts`; then evaluates the final master after all edits using hash-bound QA and independent review.[^26_2]
- `build-distribute-pack` requires a current release receipt and verifies it before writing any handoff.[^26_2]
- Its Shorts verifier enforces four hard gates:

1. Canvas is 1080×1920
2. Duration is at most 60 seconds
3. Average scene change is at most 3.0 seconds
4. At least one scene change occurs in the first two seconds (hook entrance).[^26_4]
- It is MIT licensed and has 120 stars.[^26_3]

**LIKELY INFERENCE**

- This is the strongest public implementation of **receipt-bound rendering**: the system cannot render unless a review artifact is bound to the exact script version.
- Hash-bound final-master QA prevents the common failure where QC is run on an earlier render but the published file differs.
- Its four Shorts gates are simplistic but objective; IDEOGEN should extend them with caption safety, face visibility, audio loudness, B-roll relevance, and platform-specific retention proxies.

**UNKNOWN**

- Whether the eleven review checks are exposed as structured JSON or only prose.
- Whether the release gate supports per-platform profiles beyond Shorts.
- Whether its TTS/caption pipeline is production-grade for multilingual or noisy source footage.

**RECOMMENDATION: ADOPT the receipt-bound release-gate pattern; PROTOTYPE with IDEOGEN’s own quality profile.**[^26_1][^26_4][^26_2]

## Social Media Skills: 106-skill marketing layer

**PUBLIC FACT**

- `social-media-skills/skills` provides 106 free, open-source skills for AI agents covering strategy, writing, video, design, platform growth, publishing, and analytics.[^26_5][^26_6][^26_7]
- It works with Claude, Cursor, OpenClaw, Hermes, and 40+ agents.[^26_7][^26_5]
- Its Video Creation Studio pack covers script → on-camera or AI video → clipped and published.[^26_7]
- It is MIT licensed.[^26_5]

**LIKELY INFERENCE**

- This is useful for IDEOGEN’s **post-edit growth layer**: hooks, platform strategy, publishing, analytics, and iteration—not for core timeline execution.
- Its skill taxonomy can inform IDEOGEN’s “why did this clip underperform?” workflow: script, hook, caption, format, publishing time, and analytics.

**UNKNOWN**

- Quality, overlap, and maintenance status of individual skills.
- Whether video skills integrate with actual editing tools or only produce prompts/plans.

**RECOMMENDATION: MONITOR / STUDY.**[^26_6][^26_5][^26_7]

## Updated release-gate architecture

```text
Brief / source footage
  → source understanding
  → Edit Blueprint v1..vN
  → human review receipt
      bound to exact blueprint + script + source hashes

Render
  → guarded execution
  → OTIO timeline
  → HyperFrames / Remotion / Resolve render

Final-master QA
  → hash-bound verification
  → transcript diff
  → frame count
  → caption safe-area / obstruction
  → face visibility
  → dead air / loudness / clipping
  → scene rhythm
  → hook entrance
  → B-roll relevance / continuity
  → platform format

Release receipt
  → PASS / BLOCK
  → timestamped findings
  → repair instructions
  → distribution permission

Distribution
  → MP4 / XML / OTIO
  → YouTube / TikTok / Reels / Shorts
```

This combines claude-video-kit’s receipt-bound release gate, UploadCheck’s QC gates, Proofcut’s render verification, reel-kit’s human gates, and Kinocut’s provenance receipts.[^26_8][^26_9][^26_10][^26_11][^26_2]

## Updated TOP 10 tools/libraries

1. **claude-video-kit** — MIT; receipt-bound rendering, hash-bound final-master QA, four objective Shorts gates.[^26_4][^26_1][^26_2]
2. **UploadCheck MCP** — 40+ pre-publish QC gates; PASS/BLOCK verdict; timestamped agent-ready repairs.[^26_11][^26_12][^26_13]
3. **HyperFrames Student Kit** — closest end-to-end open-source talking-head-to-short workflow; transcript cuts, review, retiming, EDL, beat sync, preflight, 406 motion cards.[^26_14][^26_15][^26_16]
4. **reel-kit** — seven-gate human approval workflow; concrete mobile-first motion QA protocol.[^26_10][^26_17][^26_18]
5. **Kinocut / mcp-video** — guarded FFmpeg MCP, Video Receipts, preflight validation, repurposing.[^26_19][^26_20][^26_8]
6. **Proofcut** — OTIO-native render verification via transcript diff and frame counting.[^26_9][^26_21][^26_22]
7. **WhisperX** — word-level timestamps, forced alignment, VAD, diarization.[^26_23][^26_24]
8. **HyperFrames** — Apache-2.0 agent-native HTML-to-video rendering.[^26_25][^26_26][^26_27]
9. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; compound/granular modes.[^26_28][^26_29][^26_30]
10. **VibeFrame** — best cost-governed generation/MCP layer: dry runs, hard cost cap, build reports, recovery actions.[^26_31][^26_32]

## Updated TOP 10 IDEOGEN ideas

1. **Bind the review receipt to exact source/blueprint hashes.** A stale or mismatched receipt must block rendering.[^26_2]
2. **Run final-master QA after all edits.** Do not certify an earlier render; verify the exact file intended for distribution.[^26_2]
3. **Require a current release receipt before distribution.** Distribution tooling should refuse to run without a valid, hash-bound pass.[^26_2]
4. **Use objective Shorts gates.** Start with canvas, duration, scene rhythm, and hook entrance; then add caption safety, face visibility, loudness, and B-roll relevance.[^26_4]
5. **Separate process enforcement from taste judgment.** The system should enforce that review happened; humans/models should judge whether the edit is good.[^26_2]
6. **Return PASS/BLOCK, not just a score.** Automated publishing needs a clear gate, with timestamped findings and repair instructions.[^26_12][^26_11]
7. **Use a seven-gate human approval model.** Separate research, cut plan, B-roll, captions, audio, visual QA, and final publish approvals.[^26_10]
8. **Inspect frames on both sides of every cut.** Check ±0.1 seconds around cuts for black frames, cropped faces, caption overlap, double titles, and transition defects.[^26_18]
9. **Check hero frames at phone width.** Render/inspect at 375 px width; unreadable mobile text should fail QC.[^26_18]
10. **Use dry-run cost estimates before paid generation.** Price the full build, apply a hard budget ceiling, and refuse execution if exceeded.[^26_32][^26_31]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^26_33][^26_34][^26_35]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^26_36][^26_37][^26_38]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^26_39][^26_40][^26_41]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^26_42][^26_43][^26_44]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^26_45][^26_46][^26_47]

## Updated TOP 5 unsolved opportunities

1. **Receipt-bound, hash-verified release control.** claude-video-kit proves the pattern; commercial clippers generally do not expose script/source-bound approval plus final-master verification.[^26_2]
2. **Publish-blocking QC with repair instructions.** UploadCheck demonstrates the pattern; most AI clippers optimize for one-click output rather than controlled publication.[^26_11][^26_12]
3. **Mobile-first craft QC.** Phone-width hero-frame inspection and cut-boundary checks are practical missing quality gates for vertical social video.[^26_18]
4. **Objective social-format gates.** claude-video-kit’s four Shorts gates are a starting point; commercial products rarely expose measurable platform-format acceptance criteria.[^26_4]
5. **Cost-governed autonomous editing.** VibeFrame’s dry-run + hard cap + recovery-action pattern is rare in consumer clipping products.[^26_31][^26_32]

<span style="display:none">[^26_48][^26_49][^26_50][^26_51][^26_52][^26_53][^26_54][^26_55][^26_56][^26_57][^26_58][^26_59][^26_60][^26_61][^26_62][^26_63]</span>

<div align="center">⁂</div>

[^26_1]: https://github.com/runesleo/claude-video-kit/blob/main/README.md

[^26_2]: https://github.com/runesleo/claude-video-kit

[^26_3]: https://claudevideo.org/skills/runesleo-claude-video-kit

[^26_4]: https://github.com/runesleo/claude-video-kit/blob/main/docs/SHORTS_PIPELINE.md

[^26_5]: https://github.com/social-media-skills/skills/blob/main/README.md

[^26_6]: https://github.com/social-media-skills

[^26_7]: https://github.com/social-media-skills/skills

[^26_8]: https://kinocut.dev/receipt

[^26_9]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^26_10]: https://github.com/antoineblc99/reel-kit

[^26_11]: https://uploadcheck.app/pricing/

[^26_12]: https://github.com/ajantoniou/uploadcheck-mcp

[^26_13]: https://uploadcheck.app/

[^26_14]: https://github.com/nateherkai/hyperframes-student-kit

[^26_15]: https://github.com/RyotaKun/nate-hyperframes-student-kit

[^26_16]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/CLAUDE.md

[^26_17]: https://github.com/antoineblc99/reel-kit/blob/main/README.md

[^26_18]: https://github.com/antoineblc99/reel-kit/blob/main/MOTION.md

[^26_19]: https://github.com/inematds/mcp-video

[^26_20]: https://mcprepository.com/kyanitelabs/kinocut

[^26_21]: https://github.com/tydude001/proofcut/blob/main/README.md

[^26_22]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^26_23]: https://github.com/m-bain/whisperX/blob/main/README.md

[^26_24]: https://www.forasoft.com/learn/ai-for-video-engineering/articles-ai/whisperx-diarization-word-level-timestamps

[^26_25]: https://github.com/hyperframes

[^26_26]: https://hyperframes.app/docs/1-startup/1-introduction

[^26_27]: https://github.com/heygen-com/hyperframes/blob/097250e1/README.md?plain=1

[^26_28]: https://github.com/samuelgursky/davinci-resolve-mcp

[^26_29]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^26_30]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^26_31]: https://github.com/vericontext/vibeframe/blob/main/packages/mcp-server/README.md

[^26_32]: https://github.com/vericontext/vibeframe

[^26_33]: https://help.opus.pro/docs/article/9947095-clip-anything

[^26_34]: https://help.opus.pro/docs/article/clipanything-qa-1

[^26_35]: https://www.media.io/comparison/opusclip-review.html

[^26_36]: https://docs.vizard.ai/reference/submit

[^26_37]: https://docs.vizard.ai/docs/advanced

[^26_38]: https://valmera.io/blog/vizard-review

[^26_39]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^26_40]: https://help.descript.com/api-and-mcp/mcp

[^26_41]: https://www.descript.com/mcp

[^26_42]: https://www.submagic.co/api

[^26_43]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^26_44]: https://docs.submagic.co/api-reference/upload-project

[^26_45]: https://mcp.film/categories/editing-post/

[^26_46]: https://mcp.film/mcps/davinci-resolve/

[^26_47]: https://mcp.film/mcps/after-effects/

[^26_48]: https://github.com/VerifyTests/Verify/blob/main/readme.md

[^26_49]: https://github.com/VerifyTests/Verify/blob/main/readme.source.md

[^26_50]: https://github.com/schwichtgit/spec-gates/blob/main/README.md

[^26_51]: https://github.com/waelali87/ai-quality-gates

[^26_52]: https://github.com/LuisArteaga/quality-gates-toolkit

[^26_53]: https://github.com/okfn/licenses/blob/master/README.md

[^26_54]: https://github.com/github/github-mcp-server/blob/main/README.md?plain=1

[^26_55]: https://github.com/orgs/social-media-skills/repositories

[^26_56]: https://github.com/runesleo

[^26_57]: https://gittrend.io/repo/social-media-skills/skills

[^26_58]: https://github.com/runesleo/claude-video-kit/blob/main/docs/bgm-library-and-mux-flow.md

[^26_59]: https://www.skills.sh/social-media-skills/skills

[^26_60]: https://github.com/fkimmel25/claude-video-editing-kit

[^26_61]: https://github.com/zhuyansen/awesome-claude-video-skills

[^26_62]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/README.md

[^26_63]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/README.zh-CN.md


---

# Strongest New Find: `claude-code-video-toolkit` Is the Best MIT Production Harness

The biggest new discovery is **`digitalsamba/claude-code-video-toolkit`**: an MIT-licensed, ~2.1k-star Claude Code production workspace with skills, commands, templates, Python tools, multi-session project state, and a broad external-model stack. It is not a source-footage clipper, but it is likely the strongest open-source **production harness** for IDEOGEN’s generation, branding, voice, assets, rendering, and QA layers.[^27_1][^27_2][^27_3]

## claude-code-video-toolkit: exact architecture

**PUBLIC FACT**

- It is an AI-native video production workspace for Claude Code: the user describes a video; Claude writes the script, generates voiceover/music/visuals, and renders an MP4.[^27_4][^27_1]
- It is MIT licensed, with about 2.1k stars and 364 forks.[^27_2][^27_5][^27_4]
- It provides structured knowledge, guided workflows, and Python CLI tools across multiple work sessions; the user acts as director/editor.[^27_3]
- Its capabilities include:
    - Remotion for React-based composition/rendering
    - FFmpeg for media processing
    - RunPod serverless workers for TTS, image editing, watermark removal, and talking heads
    - ElevenLabs for TTS/voice cloning
    - Playwright for browser-demo capture
    - Ideogram for image generation with in-image text
    - ACE-Step for music
    - LTX-2 for text-to-video/image-to-video
    - MoviePy for Python-side composition
    - Qwen Edit for image editing
    - frontend-design for visual refinement.[^27_6][^27_3]
- Its commands include `/setup` for cloud GPU/file transfer/voice and `/video` to create a project from a template and walk through the workflow.[^27_6]
- A third-party audit rates it SAFE, quality 73/100, and confirms MIT.[^27_2]

**LIKELY INFERENCE**

- Its strongest reusable idea is the **skills + commands + templates + Python tools** separation: domain knowledge, user verbs, reusable compositions, and executable utilities are distinct layers.
- Its multi-session project lifecycle is important for IDEOGEN: a long edit should survive interruptions, model changes, and human review.
- Its broad provider abstraction shows how to support multiple TTS/image/video/music providers without coupling the product to one vendor.

**UNKNOWN**

- Exact project-state schema and whether it supports candidate edit trees.
- Whether its QA/verification layer is strong enough for source-footage editing.
- Licensing/cost of each external model/provider invoked by its skills.

**RECOMMENDATION: ADOPT architecture / PROTOTYPE.**[^27_1][^27_3][^27_6]

## vertical-video-kit: narration-first caption correctness

**PUBLIC FACT**

- `SDuarteCorredor/vertical-video-kit` makes TikToks, Reels, and Shorts in code: AI narration, word-by-word captions, and real 1080×1920 Remotion renders.[^27_7][^27_8]
- Its `captions.py` builds word-by-word captions from **the narration that actually got rendered**, not merely the original script.[^27_9]
- It requires Node 18+ for Remotion rendering.[^27_10]

**LIKELY INFERENCE**

- This is a subtle but important correctness principle: captions should be aligned to the **rendered narration**, because TTS timing, retries, or audio replacement can diverge from the script.
- IDEOGEN should apply the same rule to B-roll, zooms, SFX, and captions: bind them to the final audio/render timeline, not the pre-render plan.

**UNKNOWN**

- License, star count, and maintenance status.
- Whether it supports source-footage editing or only generated narration videos.
- Whether captions are visually verified against the rendered frames.

**RECOMMENDATION: ADOPT the “caption from rendered narration” principle; STUDY implementation.**[^27_8][^27_7][^27_9]

## Q00/openclip: evidence-gated verification

**PUBLIC FACT**

- `Q00/openclip` emphasizes observable evidence and adversarial failure classes; only a `confirmed` verdict is treated as authoritative.[^27_11]

**LIKELY INFERENCE**

- This aligns with Proofcut, Kinocut, and UploadCheck: an AI editing system should distinguish “claimed success,” “evidence-backed success,” and “confirmed pass.”
- Adversarial failure classes are especially valuable: test deliberate edge cases such as missing B-roll, caption drift, silent audio, wrong aspect ratio, and failed cuts.

**UNKNOWN**

- Exact domain, license, maturity, and whether it is video-editing-specific.
- Its evidence schema and adversarial test set.

**RECOMMENDATION: STUDY.**[^27_11]

## Updated production architecture

```text
IDEOGEN Control Plane
  ├── Brief / source footage
  ├── Source memory
  ├── Edit Blueprint v1..vN
  ├── Review receipt
  ├── Budget / provider policy
  └── Release receipt

Agent Runtime
  ├── Planner
  ├── Researcher / Retriever
  ├── Editor
  ├── Critic
  └── Publisher

Execution Adapters
  ├── Kinocut / mcp-video       → guarded FFmpeg + receipts
  ├── HyperFrames / Remotion    → motion graphics
  ├── DaVinci Resolve MCP       → professional timeline / grade / audio / render
  ├── Adobe MCP                 → optional Premiere / After Effects handoff
  └── OTIO                      → canonical editable timeline

Verification
  ├── Plan verification
  ├── Tool-call verification
  ├── Render transcript diff
  ├── Frame-count verification
  ├── Caption safe-area / obstruction
  ├── Face visibility
  ├── B-roll relevance / continuity
  ├── Loudness / dead air / clipping
  └── Platform format gates

Distribution
  ├── MP4 / WebM
  ├── Premiere XML / Resolve timeline
  ├── OTIO
  └── social publishing
```

This combines the strongest verified patterns from claude-code-video-toolkit, vertical-video-kit, Kinocut, Proofcut, UploadCheck, reel-kit, and Timeline-Bench.[^27_12][^27_13][^27_14][^27_3][^27_9]

## Updated TOP 10 tools/libraries

1. **claude-code-video-toolkit** — MIT, ~2.1k stars; strongest open production harness for skills, commands, templates, tools, and multi-session projects.[^27_3][^27_1][^27_2]
2. **Kinocut / mcp-video** — Apache-2.0 guarded FFmpeg MCP, Video Receipts, preflight validation, repurposing.[^27_15][^27_16][^27_17]
3. **HyperFrames Student Kit** — closest end-to-end open-source talking-head-to-short workflow; transcript cuts, review, retiming, EDL, beat sync, preflight, 406 motion cards.[^27_18][^27_19][^27_20]
4. **claude-video-kit** — MIT; receipt-bound rendering, hash-bound final-master QA, four objective Shorts gates.[^27_21][^27_22][^27_23]
5. **UploadCheck MCP** — 40+ pre-publish QC gates; PASS/BLOCK verdict; timestamped agent-ready repairs.[^27_14][^27_24][^27_25]
6. **Proofcut** — OTIO-native render verification via transcript diff and frame counting.[^27_26][^27_27][^27_12]
7. **WhisperX** — word-level timestamps, forced alignment, VAD, diarization.[^27_28][^27_29]
8. **HyperFrames** — Apache-2.0 agent-native HTML-to-video rendering.[^27_30][^27_31][^27_32]
9. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; compound/granular modes.[^27_33][^27_34][^27_35]
10. **vertical-video-kit** — narration-first word-by-word captions built from the actually rendered narration.[^27_7][^27_8][^27_9]

## Updated TOP 10 IDEOGEN ideas

1. **Build a skills + commands + templates + tools architecture.** Keep domain knowledge, user verbs, reusable compositions, and executable utilities separate.[^27_1][^27_3]
2. **Make project state multi-session.** An edit must survive interruptions, model changes, human review, and provider failures.[^27_3]
3. **Build captions from the rendered narration.** Never align captions only to the original script; bind them to the final audio/render timeline.[^27_9]
4. **Bind captions, zooms, SFX, and B-roll to the final render.** Any audio replacement or timing change must invalidate downstream visual cues.
5. **Use a skills/provider abstraction.** Support multiple TTS, image, music, stock, and video-generation providers without coupling IDEOGEN to one vendor.[^27_6][^27_3]
6. **Use a project template system.** Separate brand profile, visual theme, transitions, reusable components, and platform format.[^27_36]
7. **Use evidence-gated verification.** Distinguish claimed success, evidence-backed success, and confirmed pass.[^27_11]
8. **Test adversarial failure classes.** Include missing B-roll, caption drift, silent audio, wrong aspect ratio, failed cuts, and stale receipts.[^27_11]
9. **Use a release receipt before distribution.** Distribution should refuse to run without a valid, hash-bound pass.[^27_22]
10. **Use dry-run cost estimates before paid generation.** Price the full build, apply a hard budget ceiling, and refuse execution if exceeded.[^27_37][^27_38]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^27_39][^27_40][^27_41]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^27_42][^27_43][^27_44]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^27_45][^27_46][^27_47]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^27_48][^27_49][^27_50]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^27_51][^27_52][^27_53]

## Updated TOP 5 unsolved opportunities

1. **Render-aligned caption/B-roll timing.** vertical-video-kit’s “captions from rendered narration” principle is rare; most clippers likely align visuals to pre-render plans.[^27_8][^27_9]
2. **Evidence-gated editing.** Q00/openclip’s evidence/adversarial framing is stronger than typical “success” flags; commercial clippers rarely expose confirmed verdicts.[^27_11]
3. **Multi-session project continuity.** claude-code-video-toolkit demonstrates multi-session workflows; most clippers treat each job as ephemeral.[^27_3]
4. **Provider-agnostic creative stack.** A broad TTS/image/music/video provider abstraction is valuable but rarely exposed with cost, fallback, and licensing controls.[^27_6][^27_3]
5. **Receipt-bound distribution.** claude-video-kit’s release-gate pattern remains rare in commercial clipping products.[^27_22]

<span style="display:none">[^27_54][^27_55][^27_56][^27_57][^27_58][^27_59][^27_60][^27_61][^27_62][^27_63][^27_64][^27_65]</span>

<div align="center">⁂</div>

[^27_1]: https://github.com/digitalsamba/claude-code-video-toolkit/blob/main/README.md

[^27_2]: https://agentskillshub.top/skill/digitalsamba/claude-code-video-toolkit/

[^27_3]: https://deepwiki.com/digitalsamba/claude-code-video-toolkit

[^27_4]: https://github.com/digitalsamba/claude-code-video-toolkit

[^27_5]: https://github.com/digitalsamba/claude-code-video-toolkit/blob/main/LICENSE

[^27_6]: https://hysenlabs.com/projects/digitalsamba-claude-code-video-toolkit

[^27_7]: https://github.com/SDuarteCorredor/vertical-video-kit

[^27_8]: https://github.com/SDuarteCorredor/vertical-video-kit/blob/main/AGENTS.md

[^27_9]: https://github.com/SDuarteCorredor/vertical-video-kit/blob/main/template/remotion-vertical/scripts/captions.py

[^27_10]: https://github.com/SDuarteCorredor/vertical-video-kit/blob/main/docs/SIN-AGENTE.md

[^27_11]: https://github.com/Q00/openclip

[^27_12]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^27_13]: https://github.com/antoineblc99/reel-kit

[^27_14]: https://uploadcheck.app/pricing/

[^27_15]: https://github.com/inematds/mcp-video

[^27_16]: https://kinocut.dev/receipt

[^27_17]: https://mcprepository.com/kyanitelabs/kinocut

[^27_18]: https://github.com/nateherkai/hyperframes-student-kit

[^27_19]: https://github.com/RyotaKun/nate-hyperframes-student-kit

[^27_20]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/CLAUDE.md

[^27_21]: https://github.com/runesleo/claude-video-kit/blob/main/README.md

[^27_22]: https://github.com/runesleo/claude-video-kit

[^27_23]: https://github.com/runesleo/claude-video-kit/blob/main/docs/SHORTS_PIPELINE.md

[^27_24]: https://github.com/ajantoniou/uploadcheck-mcp

[^27_25]: https://uploadcheck.app/

[^27_26]: https://github.com/tydude001/proofcut/blob/main/README.md

[^27_27]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^27_28]: https://github.com/m-bain/whisperX/blob/main/README.md

[^27_29]: https://www.forasoft.com/learn/ai-for-video-engineering/articles-ai/whisperx-diarization-word-level-timestamps

[^27_30]: https://github.com/hyperframes

[^27_31]: https://hyperframes.app/docs/1-startup/1-introduction

[^27_32]: https://github.com/heygen-com/hyperframes/blob/097250e1/README.md?plain=1

[^27_33]: https://github.com/samuelgursky/davinci-resolve-mcp

[^27_34]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^27_35]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^27_36]: https://github.com/wilwaldon/Claude-Code-Video-Toolkit

[^27_37]: https://github.com/vericontext/vibeframe/blob/main/packages/mcp-server/README.md

[^27_38]: https://github.com/vericontext/vibeframe

[^27_39]: https://help.opus.pro/docs/article/9947095-clip-anything

[^27_40]: https://help.opus.pro/docs/article/clipanything-qa-1

[^27_41]: https://www.media.io/comparison/opusclip-review.html

[^27_42]: https://docs.vizard.ai/reference/submit

[^27_43]: https://docs.vizard.ai/docs/advanced

[^27_44]: https://valmera.io/blog/vizard-review

[^27_45]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^27_46]: https://help.descript.com/api-and-mcp/mcp

[^27_47]: https://www.descript.com/mcp

[^27_48]: https://www.submagic.co/api

[^27_49]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^27_50]: https://docs.submagic.co/api-reference/upload-project

[^27_51]: https://mcp.film/categories/editing-post/

[^27_52]: https://mcp.film/mcps/davinci-resolve/

[^27_53]: https://mcp.film/mcps/after-effects/

[^27_54]: https://github.com/digitalsamba/claude-code-video-toolkit/blob/main/lib/project/README.md

[^27_55]: https://github.com/digitalsamba/claude-code-video-toolkit/releases

[^27_56]: https://github.com/ntbpy/AI_MEDIA_Youtube-automation-agent

[^27_57]: https://claudevideo.org/skills/digitalsamba-claude-code-video-toolkit

[^27_58]: https://github.com/digitalsamba/claude-code-video-toolkit/blob/main/CLAUDE.md

[^27_59]: https://agentskill.work/en/skills/digitalsamba/claude-code-video-toolkit

[^27_60]: https://github.com/runesleo/claude-video-kit/blob/main/docs/bgm-library-and-mux-flow.md

[^27_61]: https://github.com/calesthio/OpenMontage

[^27_62]: https://github.com/KyaniteLabs/kinocut

[^27_63]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/README.md

[^27_64]: https://github.com/KyaniteLabs/kinocut/blob/master/docs/AI_AGENT_DISCOVERY.md

[^27_65]: https://github.com/KyaniteLabs/kinocut/blob/master/CHANGELOG.md


---

# Strongest New Find: Orkas VideoStudio’s `plan.json` + Delivery Promise

The strongest new discovery is **Orkas-VideoStudio**: an MIT-licensed, ~497-star agent video studio built around a readable, diffable, re-renderable `plan.json`. Its key innovation is a deterministic **delivery promise check**: after rendering, it probes the produced file and blocks delivery if the final cut fails its promises—for example, if it is a silent slideshow instead of real motion.[^28_1][^28_2][^28_3]

## Orkas VideoStudio: exact architecture

**PUBLIC FACT**

- Orkas VideoStudio lets a coding agent describe a video in plain language, write a timeline, and produce a file; it works with Claude Code, Codex, Cursor, or any agent that can run shell or speak MCP.[^28_4][^28_1]
- A video is expressed as a readable, diffable, re-renderable `plan.json`; changing one line re-renders only that piece.[^28_5][^28_1]
- Its plan schema includes:
    - `delivery_promise`, including `motion_min_ratio` as an anti-slideshow guard
    - cross-modal `segments`, each typed as `source-edit`, `generate`, `compose`, or `provided`, with `primary`, `overlay`, or `bg` placement and a `role` plus `target_sec`
    - `tracks` for narration, music, and captions
    - `cost_estimate`.[^28_2]
- Pipeline:
    - `stage-plan` builds an EDL
    - `stage-assemble` walks the plan and delegates each segment to compose, generate, or edit
    - `ovs plan promise-check` deterministically verifies the finished cut before delivery.[^28_3][^28_5]
- Rendering uses HyperFrames at runtime via `npx`; editing/transcription use system FFmpeg and whisper.cpp.[^28_3][^28_5]
- `plan promise-check --probe-produced` probes each primary segment’s real `produced_path` duration and feeds actual durations—not planned `target_sec`—into delivery assessment.[^28_2]
- The project began as the built-in video agent inside Orkas, was validated end-to-end, then extracted into an agent-agnostic MIT toolkit.[^28_1][^28_3]
- It has about 497 stars.[^28_3]

**LIKELY INFERENCE**

- Orkas has the cleanest public implementation of a **plan-as-contract** model: the plan is not merely a prompt output; it is a versioned, diffable contract with measurable delivery promises.
- Its `probe-produced` check solves a subtle but critical failure: the plan may say a segment is 8 seconds, but the rendered file may actually be 2 seconds or a static image.
- Its `motion_min_ratio` is a simple but powerful anti-degenerate guard: prevent “AI video” outputs that are mostly static frames.

**UNKNOWN**

- Whether the delivery promise supports caption accuracy, B-roll relevance, face visibility, loudness, or platform-specific retention constraints.
- Whether `plan.json` maps to/from OTIO or remains Orkas-native.
- Whether its HyperFrames/FFmpeg/whisper.cpp wrappers are production-hardened for high-volume SaaS.

**RECOMMENDATION: ADOPT the plan-as-contract and delivery-promise architecture.** MIT makes direct reuse viable, subject to dependency review.[^28_1][^28_2][^28_3]

## claude-remotion-skill: motion-design QA pattern

**PUBLIC FACT**

- `haidrrrry/claude-remotion-skill` is an MIT-licensed Claude agent skill for creating/editing professional motion-graphics videos with Remotion.[^28_6][^28_7]
- It handles motion design, B-roll, captions, transitions, and sound design automatically.[^28_7][^28_6]
- Its skill includes reference files for design rules: palettes, typography rules, and scene architecture.[^28_8]
- It teaches springs, staggered choreography, color grades, film grain, Ken Burns, word-synced captions, and sound design from one prompt.[^28_9]
- The awesome-video-skills directory says it adds frame-by-frame QA to Remotion.[^28_10]

**LIKELY INFERENCE**

- Its design-rules reference file is a useful pattern for IDEOGEN’s **brand/design grammar**: palette, typography, scene architecture, motion rules, and accessibility constraints.
- Frame-by-frame QA plus word-synced captions suggests a tighter visual/audio verification loop than most prompt-only Remotion skills.

**UNKNOWN**

- Exact QA checks and whether they are automated or prompt-enforced.
- Whether it supports source-footage editing or only generated motion videos.
- Whether Remotion licensing permits SaaS embedding at IDEOGEN’s scale.

**RECOMMENDATION: ADOPT design-rules + frame-QA pattern; license Remotion separately.**[^28_6][^28_7][^28_8][^28_10]

## Premiere Agent: local preprocessing → OTIO → Premiere

**PUBLIC FACT**

- `Kemerd/premiere-agent` uses Claude Code to edit videos with triple-lane on-device preprocessing, then exports to Adobe Premiere; it requires no cloud microservices.[^28_11][^28_12]
- Its cache automatically invalidates when Python, Torch, Transformers, or OpenTimelineIO versions change.[^28_12]
- Its skill produces an `edl.json`, which is exported through OpenTimelineIO to Premiere.[^28_11][^28_12]

**LIKELY INFERENCE**

- This is a strong precedent for IDEOGEN’s **local-first planning → OTIO → NLE delivery** path.
- Cache invalidation by dependency version is a useful reproducibility pattern: a model/library upgrade should invalidate stale derived analyses.

**UNKNOWN**

- License, maturity, and quality of its preprocessing/EDL generation.
- Whether it supports B-roll, captions, multicam, or branded motion graphics.
- Whether the OTIO export preserves all intended Premiere features.

**RECOMMENDATION: STUDY / PROTOTYPE.**[^28_12][^28_11]

## Updated plan schema for IDEOGEN

```json
{
  "schema_version": "1.0",
  "brief": {
    "platform": "tiktok",
    "target_duration_sec": 34,
    "aspect_ratio": "9:16",
    "audience": "creators",
    "tone": "energetic"
  },
  "source": {
    "media_ids": ["..."],
    "hashes": ["..."],
    "transcript_id": "..."
  },
  "delivery_promise": {
    "motion_min_ratio": 0.18,
    "min_speech_ratio": 0.45,
    "max_silence_gap_sec": 0.8,
    "hook_within_sec": 1.5,
    "caption_safe_area": true,
    "face_visible": true,
    "loudness_lufs": -14
  },
  "segments": [
    {
      "id": "seg_01",
      "kind": "source-edit",
      "role": "primary",
      "source_range": {"media_id": "...", "start": 41.2, "end": 47.8},
      "narrative_role": "hook",
      "target_sec": 6.6,
      "broll": {
        "required": false,
        "candidates": []
      }
    }
  ],
  "tracks": {
    "narration": [],
    "music": [],
    "captions": []
  },
  "cost_estimate": {
    "currency": "USD",
    "max_cost": 1.25
  }
}
```

This extends Orkas’s schema with IDEOGEN-specific fields: source ranges, narrative roles, B-roll candidates, caption constraints, face visibility, and platform delivery promises.[^28_2][^28_1]

## Updated TOP 10 tools/libraries

1. **Orkas-VideoStudio** — MIT; `plan.json`, diffable/re-renderable plans, delivery promises, `probe-produced` verification.[^28_1][^28_2][^28_3]
2. **Kinocut / mcp-video** — Apache-2.0 guarded FFmpeg MCP, Video Receipts, preflight validation, repurposing.[^28_13][^28_14][^28_15]
3. **HyperFrames Student Kit** — closest end-to-end open-source talking-head-to-short workflow; transcript cuts, review, retiming, EDL, beat sync, preflight, 406 motion cards.[^28_16][^28_17][^28_18]
4. **claude-video-kit** — MIT; receipt-bound rendering, hash-bound final-master QA, four objective Shorts gates.[^28_19][^28_20][^28_21]
5. **UploadCheck MCP** — 40+ pre-publish QC gates; PASS/BLOCK verdict; timestamped agent-ready repairs.[^28_22][^28_23][^28_24]
6. **Proofcut** — OTIO-native render verification via transcript diff and frame counting.[^28_25][^28_26][^28_27]
7. **WhisperX** — word-level timestamps, forced alignment, VAD, diarization.[^28_28][^28_29]
8. **HyperFrames** — Apache-2.0 agent-native HTML-to-video rendering.[^28_30][^28_31][^28_32]
9. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; compound/granular modes.[^28_33][^28_34][^28_35]
10. **claude-remotion-skill** — MIT; Remotion motion design, B-roll, captions, sound design, frame-by-frame QA.[^28_7][^28_10][^28_6]

## Updated TOP 10 IDEOGEN ideas

1. **Make `plan.json` the user-editable contract.** Users and agents should both be able to read, diff, and revise the same plan.[^28_5][^28_1]
2. **Add delivery promises to every plan.** Enforce motion ratio, speech ratio, silence gaps, hook timing, caption safety, face visibility, loudness, and platform format.[^28_2]
3. **Probe produced segments, not planned durations.** Delivery checks must use the actual rendered file, not the plan’s intended duration.[^28_2]
4. **Block delivery on failed promises.** A plan that renders as a silent slideshow or too-short output must fail before distribution.[^28_1][^28_2]
5. **Use typed segment roles.** Classify every segment as `source-edit`, `generate`, `compose`, or `provided`, and as `primary`, `overlay`, or `background`.[^28_2]
6. **Separate narration, music, and caption tracks.** This makes revision, replacement, and platform adaptation cleaner.[^28_2]
7. **Use partial re-rendering.** Changing one plan line should re-render only the affected piece.[^28_5][^28_1]
8. **Invalidate caches on dependency/model changes.** A new Whisper, OTIO, model, or provider version should invalidate stale derived analyses.[^28_12]
9. **Use design-rule references.** Store palettes, typography, scene architecture, motion rules, and accessibility constraints as reusable brand/design grammar.[^28_8]
10. **Use frame-by-frame QA for motion graphics.** Check word-synced captions, transitions, color, grain, Ken Burns, and visual continuity.[^28_9][^28_10][^28_7]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^28_36][^28_37][^28_38]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^28_39][^28_40][^28_41]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^28_42][^28_43][^28_44]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^28_45][^28_46][^28_47]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^28_48][^28_49][^28_50]

## Updated TOP 5 unsolved opportunities

1. **Plan-as-contract with delivery promises.** Orkas proves this is feasible; commercial clippers generally expose clips/results, not editable, diffable, promise-checked plans.[^28_1][^28_2]
2. **Produced-file delivery verification.** Orkas’s `probe-produced` and Proofcut’s transcript/frame checks are stronger than typical “render succeeded” flags.[^28_25][^28_2]
3. **Partial re-rendering.** Orkas’s one-line-change re-render pattern is rare in consumer clipping products.[^28_5][^28_1]
4. **Anti-degenerate motion guarantees.** `motion_min_ratio` is a simple but important guard against static “AI video” outputs.[^28_2]
5. **Unified plan ↔ OTIO ↔ NLE contract.** Orkas, Proofcut, Premiere Agent, and Resolve MCP each cover parts; no reviewed product clearly unifies them into one interoperable contract.[^28_11][^28_25][^28_1]

<span style="display:none">[^28_51][^28_52][^28_53][^28_54][^28_55][^28_56][^28_57][^28_58][^28_59][^28_60][^28_61][^28_62][^28_63][^28_64][^28_65]</span>

<div align="center">⁂</div>

[^28_1]: https://github.com/Orkas-AI/Orkas-VideoStudio/blob/main/README.md

[^28_2]: https://github.com/Orkas-AI/Orkas-VideoStudio/blob/main/PLAN.md

[^28_3]: https://gittrend.io/repo/Orkas-AI/Orkas-VideoStudio

[^28_4]: https://github.com/Orkas-AI/Orkas-VideoStudio

[^28_5]: https://github.com/dinhthanhbien/orkas-videostudio/blob/main/README.md

[^28_6]: https://github.com/haidrrrry/claude-remotion-skill

[^28_7]: https://github.com/haidrrrry/claude-remotion-skill/blob/main/README.md

[^28_8]: https://github.com/haidrrrry/claude-remotion-skill/blob/main/remotion-motion-graphics/SKILL.md

[^28_9]: https://meshkore.com/agent/haidrrrry-claude-remotion-skill

[^28_10]: https://github.com/ella-wang-opus/awesome-video-skills/blob/main/README.md

[^28_11]: https://github.com/Kemerd/premiere-agent

[^28_12]: https://github.com/Kemerd/premiere-agent/blob/main/SKILL.md

[^28_13]: https://github.com/inematds/mcp-video

[^28_14]: https://kinocut.dev/receipt

[^28_15]: https://mcprepository.com/kyanitelabs/kinocut

[^28_16]: https://github.com/nateherkai/hyperframes-student-kit

[^28_17]: https://github.com/RyotaKun/nate-hyperframes-student-kit

[^28_18]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/CLAUDE.md

[^28_19]: https://github.com/runesleo/claude-video-kit/blob/main/README.md

[^28_20]: https://github.com/runesleo/claude-video-kit

[^28_21]: https://github.com/runesleo/claude-video-kit/blob/main/docs/SHORTS_PIPELINE.md

[^28_22]: https://github.com/ajantoniou/uploadcheck-mcp

[^28_23]: https://uploadcheck.app/

[^28_24]: https://uploadcheck.app/pricing/

[^28_25]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^28_26]: https://github.com/tydude001/proofcut/blob/main/README.md

[^28_27]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^28_28]: https://github.com/m-bain/whisperX/blob/main/README.md

[^28_29]: https://www.forasoft.com/learn/ai-for-video-engineering/articles-ai/whisperx-diarization-word-level-timestamps

[^28_30]: https://github.com/hyperframes

[^28_31]: https://hyperframes.app/docs/1-startup/1-introduction

[^28_32]: https://github.com/heygen-com/hyperframes/blob/097250e1/README.md?plain=1

[^28_33]: https://github.com/samuelgursky/davinci-resolve-mcp

[^28_34]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^28_35]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^28_36]: https://help.opus.pro/docs/article/9947095-clip-anything

[^28_37]: https://help.opus.pro/docs/article/clipanything-qa-1

[^28_38]: https://www.media.io/comparison/opusclip-review.html

[^28_39]: https://docs.vizard.ai/reference/submit

[^28_40]: https://docs.vizard.ai/docs/advanced

[^28_41]: https://valmera.io/blog/vizard-review

[^28_42]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^28_43]: https://help.descript.com/api-and-mcp/mcp

[^28_44]: https://www.descript.com/mcp

[^28_45]: https://www.submagic.co/api

[^28_46]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^28_47]: https://docs.submagic.co/api-reference/upload-project

[^28_48]: https://mcp.film/categories/editing-post/

[^28_49]: https://mcp.film/mcps/davinci-resolve/

[^28_50]: https://mcp.film/mcps/after-effects/

[^28_51]: https://arxiv.org/abs/2606.07636

[^28_52]: https://github.com/OpenTimelineIO

[^28_53]: https://github.com/topics/opentimelineio

[^28_54]: https://github.com/haidrrrry

[^28_55]: https://github.com/haidrrrry/claude-remotion-skill/blob/main/remotion-motion-graphics.skill

[^28_56]: https://skillsllm.com/skill/orkas-videostudio

[^28_57]: https://www.bleap.finance/en-us/blog/best-claude-skills-for-presentations

[^28_58]: https://github.com/MartinDelophy/ai-video-editor

[^28_59]: https://github.com/brajendrak00068/agentic-ai-video-production/blob/main/skills/media/levea-ai-video-editor/SKILL.md

[^28_60]: https://github.com/tydude001/proofcut

[^28_61]: https://github.com/KyaniteLabs/kinocut

[^28_62]: https://github.com/ismael-joffroy-chandoutis/open-source-cinema/blob/master/Agent-Driven-Editing-2026.md

[^28_63]: https://github.com/ScreenKite/awesome-ai-video-editing

[^28_64]: https://github.com/AcademySoftwareFoundation/OpenTimelineIO/wiki/Tools-and-Projects-Using-OpenTimelineIO

[^28_65]: https://github.com/KyaniteLabs/kinocut/blob/master/README.md


---

# Strongest New Find: Motion-Plan Review Packs and Rubric-Reward Training

The strongest new discovery is **MendesCorporation/ai-promo-video**: its advanced review packs consume a generated `motion-plan.json`, lint source/motion, capture declared settle moments, measure focal-motion continuity, and produce exact annotated frames for overflow, collision, and centering failures through a render-only review overlay. This is the most concrete public blueprint yet for **motion-design QA as a first-class editing stage**.[^29_1]

## ai-promo-video: motion-plan review packs

**PUBLIC FACT**

- `ai-promo-video` is a skill and MCP server that lets agents autonomously create complete promotional videos: scripts, visuals, editing, and final export.[^29_1]
- Advanced review packs consume `motion-plan.json`, run source/motion lint, capture declared settle moments, measure focal-motion continuity, and produce exact annotated frames for registered overflow, collision, and centering candidates.[^29_1]
- The review uses a render-only `review.tsx` overlay.[^29_1]

**LIKELY INFERENCE**

- This introduces a useful distinction between **creative render** and **review render**: the review overlay annotates layout/motion failures without becoming part of the customer deliverable.
- “Declared settle moments” implies motion plans should specify when animation should come to rest; QA can then verify that the visual actually settles.
- “Focal-motion continuity” suggests checking whether the viewer’s intended focal point moves coherently across shots/beats.

**UNKNOWN**

- License, maturity, and whether the review pack is reusable outside promo videos.
- Exact lint rules and motion-plan schema.
- Whether it detects caption obstruction, face cropping, or B-roll relevance.

**RECOMMENDATION: ADOPT the motion-plan review-pack pattern; PROTOTYPE.**[^29_1]

## VideoCreator / OpenMontage: delivery-promise enforcement

**PUBLIC FACT**

- `ToreNute/VideoCreator` describes itself as an open-source agentic video-production system with 12 pipelines, 52 tools, and 500+ agent skills.[^29_2]
- It claims production-grade quality gates:
    - delivery-promise enforcement blocks slideshow-looking renders
    - pre-compose validation catches broken plans before GPU spend
    - mandatory post-render self-review uses ffprobe, frame extraction, and audio analysis.[^29_2]
- OpenMontage mirrors this: before showing output, it runs multi-point self-review—ffprobe validation, frame sampling, audio-level analysis, delivery-promise verification, and subtitle checks.[^29_3][^29_4]

**LIKELY INFERENCE**

- These projects converge on the same three-stage QC model:

1. **Pre-compose validation:** catch invalid plans before compute
2. **Delivery-promise enforcement:** catch degenerate output
3. **Post-render self-review:** inspect actual frames/audio/subtitles
- This is stronger than a single “render succeeded” check.

**UNKNOWN**

- Whether these are independent implementations or forks/variants of OpenMontage.
- Exact gate thresholds and failure taxonomy.
- License and commercial-use restrictions.

**RECOMMENDATION: STUDY; adopt the three-stage QC model.**[^29_4][^29_3][^29_2]

## VideoGen-Agent: rubric-reward agent training

**PUBLIC FACT**

- VideoGen-Agent is a multimodal agent trained through multitask agentic reinforcement learning to use external tools for video generation.[^29_5]
- It coordinates augmentation, generation, and verification tools based on the prompt and intermediate observations.[^29_5]
- Training uses supervised fine-tuning on teacher-distilled trajectories, followed by multitask agentic RL.[^29_5]
- Its hybrid reward evaluates tool use and generated-video quality; task-advantage normalization balances learning signals across categories.[^29_5]
- It uses category-specific VLM rubrics and validates judge agreement with human preferences.[^29_5]
- It introduces VABench: 600 held-out text-to-video prompts across six failure-mode-targeted capability categories.[^29_6][^29_5]
- VABench categories are procedural knowledge, single-entity identity, multi-entity identity, physics simulation, compositional scene, and multi-shot.[^29_6]
- Evaluation code, agent, tool-use pipeline, and leaderboard entries are public.[^29_6]

**LIKELY INFERENCE**

- Its most transferable idea is **category-specific rubrics plus hybrid tool-use/video-quality reward**.
- For IDEOGEN, rubrics should differ by edit task: hook selection, B-roll placement, captioning, pacing, music sync, and platform delivery.
- Its “verify then generate/refine” loop supports a Critic that can request another retrieval, another candidate, or a repair rather than blindly accepting output.

**UNKNOWN**

- License for code/data and whether commercial training is permitted.
- Whether its rubrics transfer from generation to source-footage editing.
- Compute cost of RL and VLM judging.

**RECOMMENDATION: ADOPT rubric-reward architecture; STUDY license/data terms.**[^29_6][^29_5]

## commercial-creator: spend authorization + approval gates

**PUBLIC FACT**

- `commercial-creator` is an MIT-licensed MCP server that produces video commercials from product descriptions via a multi-stage pipeline with human-in-the-loop approval gates and explicit spend authorization.[^29_7]
- It provides tools for capture, media search, scene writing, rendering, editing, and incremental revision.[^29_7]

**LIKELY INFERENCE**

- This is a strong minimal blueprint for IDEOGEN’s commercial workflow: brief → capture/search → scenes → render → revise, with approval and spend control.
- “Incremental revision” suggests it avoids full regeneration after small feedback.

**UNKNOWN**

- Repository location, star count, exact approval/spend schema, and maturity.
- Whether it supports source-footage editing or only generated commercials.

**RECOMMENDATION: STUDY / PROTOTYPE.**[^29_7]

## Updated quality architecture

```text
Edit Plan
  ├── delivery promises
  ├── motion plan
  ├── settle moments
  ├── focal-motion path
  ├── caption plan
  ├── B-roll plan
  └── cost estimate

Pre-compose validation
  → schema / source availability
  → media compatibility
  → plan feasibility
  → budget ceiling

Render
  → guarded tools
  → OTIO timeline
  → HyperFrames / Remotion / Resolve

Review render
  → ffprobe validation
  → frame sampling
  → audio-level analysis
  → subtitle checks
  → delivery-promise verification
  → motion lint
  → settle-moment check
  → focal-motion continuity
  → overflow / collision / centering annotations

Verdict
  → PASS / BLOCK
  → timestamped findings
  → repair instructions
  → human approval
```

This combines Orkas’s delivery promises, ai-promo-video’s motion-plan review packs, OpenMontage/VideoCreator’s three-stage QC, UploadCheck’s publish gates, and Proofcut’s render verification.[^29_8][^29_9][^29_10][^29_2][^29_1]

## Updated TOP 10 tools/libraries

1. **Orkas-VideoStudio** — MIT; `plan.json`, diffable/re-renderable plans, delivery promises, `probe-produced` verification.[^29_10][^29_11][^29_12]
2. **ai-promo-video** — motion-plan review packs; source/motion lint; settle moments; focal-motion continuity; annotated frame QA.[^29_1]
3. **HyperFrames Student Kit** — closest end-to-end open-source talking-head-to-short workflow; transcript cuts, review, retiming, EDL, beat sync, preflight, 406 motion cards.[^29_13][^29_14][^29_15]
4. **Kinocut / mcp-video** — Apache-2.0 guarded FFmpeg MCP, Video Receipts, preflight validation, repurposing.[^29_16][^29_17][^29_18]
5. **claude-video-kit** — MIT; receipt-bound rendering, hash-bound final-master QA, four objective Shorts gates.[^29_19][^29_20][^29_21]
6. **UploadCheck MCP** — 40+ pre-publish QC gates; PASS/BLOCK verdict; timestamped agent-ready repairs.[^29_9][^29_22][^29_23]
7. **Proofcut** — OTIO-native render verification via transcript diff and frame counting.[^29_24][^29_25][^29_8]
8. **VideoGen-Agent / VABench** — rubric-reward agent training; category-specific VLM rubrics; tool-use trajectories.[^29_6][^29_5]
9. **WhisperX** — word-level timestamps, forced alignment, VAD, diarization.[^29_26][^29_27]
10. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; compound/granular modes.[^29_28][^29_29][^29_30]

## Updated TOP 10 IDEOGEN ideas

1. **Add a `motion-plan.json` to every Edit Blueprint.** Include animation timing, settle moments, focal-motion path, caption plan, B-roll plan, and layout constraints.[^29_1]
2. **Run motion lint before rendering.** Catch overflow, collision, centering, timing, and continuity failures before spending render compute.[^29_1]
3. **Capture declared settle moments.** Verify that animated elements actually settle rather than continuously moving or flickering.[^29_1]
4. **Measure focal-motion continuity.** Ensure the viewer’s attention path remains coherent across cuts and visual layers.[^29_1]
5. **Use a render-only review overlay.** Generate annotated QA frames without contaminating the customer deliverable.[^29_1]
6. **Enforce delivery promises on the produced file.** Probe actual durations, motion ratio, speech ratio, silence gaps, caption safety, and format.[^29_10][^29_2]
7. **Use category-specific rubrics.** Score hooks, B-roll, captions, pacing, music sync, and platform delivery with separate rubrics—not one opaque score.[^29_5][^29_6]
8. **Train from tool-use trajectories plus video-quality rewards.** Reward correct retrieval, correct tool sequencing, and final output quality together.[^29_5]
9. **Require explicit spend authorization.** Separate human approval from budget authorization for expensive generation/render operations.[^29_7]
10. **Support incremental revision.** Change one plan segment without regenerating the whole video.[^29_11][^29_10][^29_7]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^29_31][^29_32][^29_33]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^29_34][^29_35][^29_36]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^29_37][^29_38][^29_39]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^29_40][^29_41][^29_42]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^29_43][^29_44][^29_45]

## Updated TOP 5 unsolved opportunities

1. **Motion-plan QA.** ai-promo-video’s settle moments, focal-motion continuity, and annotated-frame review are rare in commercial clippers.[^29_1]
2. **Delivery-promise enforcement.** Orkas/OpenMontage-style anti-slideshow and produced-file probes are stronger than typical render-success checks.[^29_3][^29_2][^29_10]
3. **Rubric-rewarded editing agents.** VideoGen-Agent shows how to combine tool-use rewards with category-specific quality rubrics; commercial clippers rarely expose this.[^29_6][^29_5]
4. **Spend authorization + approval gates.** commercial-creator demonstrates explicit budget authorization; most consumer clippers hide cost/control behind subscriptions.[^29_7]
5. **Incremental plan revision.** Orkas and commercial-creator point toward partial revision; most clippers regenerate entire outputs after feedback.[^29_11][^29_10][^29_7]

<span style="display:none">[^29_46][^29_47][^29_48][^29_49][^29_50][^29_51][^29_52][^29_53][^29_54][^29_55][^29_56][^29_57][^29_58][^29_59][^29_60][^29_61][^29_62][^29_63][^29_64]</span>

<div align="center">⁂</div>

[^29_1]: https://github.com/MendesCorporation/ai-promo-video

[^29_2]: https://github.com/ToreNute/VideoCreator

[^29_3]: https://github.com/cloudtoolbox/openmontage

[^29_4]: https://github.com/9018/openmontage

[^29_5]: https://arxiv.org/html/2609.24997v1

[^29_6]: https://huggingface.co/datasets/andyli123princeton/VABench

[^29_7]: https://glama.ai/mcp/servers/cxbxmxcx/commercial-creator

[^29_8]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^29_9]: https://uploadcheck.app/pricing/

[^29_10]: https://github.com/Orkas-AI/Orkas-VideoStudio/blob/main/PLAN.md

[^29_11]: https://github.com/Orkas-AI/Orkas-VideoStudio/blob/main/README.md

[^29_12]: https://gittrend.io/repo/Orkas-AI/Orkas-VideoStudio

[^29_13]: https://github.com/nateherkai/hyperframes-student-kit

[^29_14]: https://github.com/RyotaKun/nate-hyperframes-student-kit

[^29_15]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/CLAUDE.md

[^29_16]: https://github.com/inematds/mcp-video

[^29_17]: https://kinocut.dev/receipt

[^29_18]: https://mcprepository.com/kyanitelabs/kinocut

[^29_19]: https://github.com/runesleo/claude-video-kit/blob/main/README.md

[^29_20]: https://github.com/runesleo/claude-video-kit

[^29_21]: https://github.com/runesleo/claude-video-kit/blob/main/docs/SHORTS_PIPELINE.md

[^29_22]: https://github.com/ajantoniou/uploadcheck-mcp

[^29_23]: https://uploadcheck.app/

[^29_24]: https://github.com/tydude001/proofcut/blob/main/README.md

[^29_25]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^29_26]: https://github.com/m-bain/whisperX/blob/main/README.md

[^29_27]: https://www.forasoft.com/learn/ai-for-video-engineering/articles-ai/whisperx-diarization-word-level-timestamps

[^29_28]: https://github.com/samuelgursky/davinci-resolve-mcp

[^29_29]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^29_30]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^29_31]: https://help.opus.pro/docs/article/9947095-clip-anything

[^29_32]: https://help.opus.pro/docs/article/clipanything-qa-1

[^29_33]: https://www.media.io/comparison/opusclip-review.html

[^29_34]: https://docs.vizard.ai/reference/submit

[^29_35]: https://docs.vizard.ai/docs/advanced

[^29_36]: https://valmera.io/blog/vizard-review

[^29_37]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^29_38]: https://help.descript.com/api-and-mcp/mcp

[^29_39]: https://www.descript.com/mcp

[^29_40]: https://www.submagic.co/api

[^29_41]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^29_42]: https://docs.submagic.co/api-reference/upload-project

[^29_43]: https://mcp.film/categories/editing-post/

[^29_44]: https://mcp.film/mcps/davinci-resolve/

[^29_45]: https://mcp.film/mcps/after-effects/

[^29_46]: https://arxiv.org/html/2609.24997

[^29_47]: https://ar5iv.labs.arxiv.org/html/2503.23452

[^29_48]: https://ai-data-base.com/en/paper/2609-24997

[^29_49]: https://www.opentrain.ai/papers/archive/65/

[^29_50]: https://monologg.kr/nlp-arxiv-daily/archive/2026-09/tool-use/

[^29_51]: https://github.com/MendesCorporation

[^29_52]: https://github.com/liutaocode/Video-Generation-arxiv-daily

[^29_53]: https://github.com/chrisliu298/awesome-rubric-rewards

[^29_54]: https://github.com/ziqihuangg/Awesome-From-Video-Generation-to-World-Model/

[^29_55]: https://github.com/chrisliu298/awesome-rl-for-video-generation

[^29_56]: https://github.com/Orkas-AI/Orkas-VideoStudio

[^29_57]: https://github.com/dinhthanhbien/orkas-videostudio/blob/main/README.md

[^29_58]: https://github.com/calesthio/OpenMontage

[^29_59]: https://github.com/calesthio/OpenMontage/blob/main/AGENT_GUIDE.md

[^29_60]: https://github.com/Ardynai/openmontage

[^29_61]: https://github.com/devexsolutions/openmontage

[^29_62]: https://github.com/gavinerasmus/openmontage

[^29_63]: https://github.com/calesthio/OpenMontage/blob/main/README.md

[^29_64]: https://github.com/AlonzoLeeeooo/awesome-video-generation


---

# Major New Benchmark: AgenticVBench Is the Best External Evaluation Target

This is the most important new research finding: **AgenticVBench** evaluates agents on 100 real post-production tasks across **Assembly, Repair, Sequencing, and Repurpose**. It is Apache-2.0, built with 20 industry experts averaging six years of experience, and reports that the best agent reaches only 38% versus 89% for human experts. This is a much stronger evaluation target than Timeline-Bench for IDEOGEN’s full post-production problem.[^30_1][^30_2][^30_3]

## AgenticVBench: exact benchmark structure

**PUBLIC FACT**

- AgenticVBench has 100 tasks in four families:
    - **Assembly:** 18 tasks; choose 4 candidate clips from a pool and place them in correct slot order to satisfy a prompt.
    - **Repair:** 18 tasks; find and fix defects such as frozen scene, scene swap, color drift, or audio noise.
    - **Sequencing:** 28 tasks; reorder shuffled clips into the correct narrative sequence.
    - **Repurpose:** 36 tasks; turn 4–150 minutes of source video into a brief-driven short deliverable that preserves the story.[^30_2][^30_3]
- Tasks span 30 minutes to one week of human work.[^30_3]
- The best agent tops out at 38%; human experts reach 89%; the Repurpose family has a 61-point gap.[^30_3]
- The benchmark combines programmatic verifiers and expert rubrics.[^30_1][^30_2]
- Its Repurpose evaluation uses deterministic format checks plus Gemini/Opus content judges, with a 0–1 reward shape; it requires both `GEMINI_API_KEY` and `ANTHROPIC_API_KEY` on the verifier side.[^30_2]
- Timeline-defect repair is rewarded by the fraction of reported removal/rearrangement ranges matching ground truth, gated by a check that the rendered output actually matches the reported edits; reward drops to zero if output is missing, malformed, or a verbatim copy of broken input.[^30_4]
- Sequencing is scored with normalized distance, longest increasing subsequence, and adjacent fidelity.[^30_4]
- Each task uses about 30 binary rubrics totaling roughly 36 points, across five pillars:
    - Format: hard delivery requirements via programmatic verifier
    - Visual: scene preservation, color/lighting continuity, transition legibility
    - Narrative: story arcs, key beats, turns, reveals
    - Sound: audio quality, voice consistency, synchronization, audio arcs
    - Penalty: critical violations that make the deliverable hard to follow or outside brief.[^30_4]
- Code is Apache-2.0 at `PhiloLabs/agentic-vbench`; benchmark site is `agenticvbench.com`.[^30_2][^30_3]

**LIKELY INFERENCE**

- This is the best public evaluation blueprint for IDEOGEN because it explicitly includes **Repurpose**, the task family closest to IDEOGEN’s core product.
- Its five-pillar rubric is a strong starting schema for IDEOGEN’s Critic: format, visual, narrative, sound, and penalty.
- Its repair-reward design—reward only if the rendered output actually reflects the reported edits—directly supports Proofcut-style render verification.

**UNKNOWN**

- Whether source media, task briefs, and reference outputs can be used commercially.
- Whether its rubrics include vertical/social-native criteria such as hook retention, caption readability, or platform-specific pacing.
- Whether its LLM judges are stable enough for continuous CI without human calibration.

**RECOMMENDATION: ADOPT the benchmark taxonomy and rubric structure; use as evaluation, not training data, unless license explicitly permits.**[^30_3][^30_2][^30_4]

## hyperframes-motion-library: structured motion-plan v1.1

**PUBLIC FACT**

- `nutllwhy/hyperframes-motion-library` upgrades `motion-plan.json` to V1.1.[^30_5]
- Each task now includes:
    - original spoken narration
    - expression purpose
    - visual mode
    - required information
    - forbidden information.[^30_5]
- The agent can turn a timecoded narration script into a structured motion plan.[^30_5]
- It supports a batch motion workbench: if one video needs multiple effects, the agent generates `motion-plan.json` from the narration script and imports it into the batch workbench.[^30_5]

**LIKELY INFERENCE**

- This is a strong schema for **speech-beat → motion treatment** planning.
- “Required information” and “forbidden information” are especially valuable: they can enforce factual precision and prevent misleading or off-brand visuals.
- “Expression purpose” can connect a line’s rhetorical role—claim, proof, objection, emotion, CTA—to the appropriate visual treatment.

**UNKNOWN**

- License, maturity, and whether the schema is documented in English.
- Whether it supports B-roll retrieval, candidate review, or render verification.
- Whether its batch workbench is production-grade.

**RECOMMENDATION: ADOPT schema concepts; PROTOTYPE.**[^30_5]

## content-machine: motion-plan artifact suite

**PUBLIC FACT**

- `45ck/content-machine` is a CLI-first automated short-form generator for TikTok, Reels, and Shorts.[^30_6]
- Its motion-design-coder skill defines versioned artifacts:
    - `remotion-motion-plan.v1.json`
    - `svg-motion-plan.v1.json`
    - `html-css-motion-plan.v1.json`
    - `motion-code-review.v1.json`
    - `animation-safe-zone-report.v1.json`
    - `render-performance-risk.v1.json`
    - `motion-frame-samples.v1.json`
    - `motion-smoothness-report.v1.json`.[^30_7][^30_6]

**LIKELY INFERENCE**

- This is the most complete public artifact taxonomy found for motion-design QA.
- Separating plan, code review, safe-zone report, performance risk, frame samples, and smoothness report makes QA debuggable and automatable.
- Its TikTok/Reels/Shorts focus makes it more relevant to IDEOGEN than most cinematic editing research.

**UNKNOWN**

- License, quality, and whether these artifacts are generated automatically.
- Whether its safe-zone/performance checks are calibrated for real devices.
- Whether it supports source-footage editing rather than generated short-form content.

**RECOMMENDATION: ADOPT artifact taxonomy; STUDY implementation.**[^30_6][^30_7]

## Updated evaluation architecture

```text
Task families
  ├── Assembly: select clips for storyboard slots
  ├── Repair: find/fix technical defects
  ├── Sequencing: restore narrative order
  └── Repurpose: long source → brief-driven short

Reward
  ├── Format: programmatic delivery checks
  ├── Visual: scene preservation, color/light continuity, transition legibility
  ├── Narrative: story arc, key beats, turns, reveals
  ├── Sound: quality, voice consistency, sync, audio arc
  ├── Penalty: critical violations / off-brief output
  └── Render-match gate: reported edits must appear in rendered output

Rubric
  ├── ~30 binary checks
  ├── ~36 points
  ├── output-blind, sample-specific rubric
  └── evidence plan: VLM QA + tracking / OCR / depth / perceptual quality
```

This combines AgenticVBench’s task families and rubric pillars with VideoArgus’s output-blind rubric/evidence-plan model.[^30_8][^30_2][^30_3][^30_4]

## Updated TOP 10 research systems

1. **AgenticVBench** — 100 real post-production tasks; Assembly/Repair/Sequencing/Repurpose; five-pillar rubric; render-match gate; Apache-2.0.[^30_2][^30_3][^30_4]
2. **Aurora** — tool-using VLM agent; structured plan; reference retrieval; masks; plan-level DPO.[^30_9][^30_10]
3. **CutClaw** — Playwriter/Editor/Reviewer agents; music-synced long-to-short editing.[^30_11][^30_12][^30_13]
4. **EditDuet** — Editor/Critic agents for B-roll-over-A-roll nonlinear editing.[^30_14]
5. **Memory-Guided B-Roll** — user-library retrieval, narrative beats, shot-type planning.[^30_15]
6. **Crayotter / GRPB** — traceable artifacts and preference learning from ranked edits.[^30_16][^30_17]
7. **Memories agentic editing** — long-context narrative memory and prompt-driven cinematic editing.[^30_18][^30_19]
8. **FilmGPT** — footage-constrained autoregressive shot sequencing.[^30_20][^30_21]
9. **VideoArgus** — output-blind rubrics, evidence plans, VLM QA, and specialized visual/audio tools.[^30_8]
10. **VideoGen-Agent / VABench** — rubric-reward agent training; category-specific VLM rubrics; tool-use trajectories.[^30_22][^30_23]

## Updated TOP 10 IDEOGEN ideas

1. **Adopt AgenticVBench’s four task families.** Build internal benchmarks for Assembly, Repair, Sequencing, and Repurpose—not only “find highlights.”[^30_3][^30_2]
2. **Use a five-pillar Critic rubric.** Score format, visual, narrative, sound, and critical penalties separately.[^30_4]
3. **Gate rewards on render-match.** Only reward an edit if the rendered output actually reflects the reported changes.[^30_4]
4. **Build a Repurpose benchmark.** Use 4–150 minute sources, creative briefs, and short deliverables; measure story preservation and brief compliance.[^30_3]
5. **Use sequencing metrics.** Track normalized distance, longest increasing subsequence, and adjacent fidelity for narrative-order tasks.[^30_4]
6. **Add motion-plan V1.1 fields.** For every beat, store original narration, expression purpose, visual mode, required information, and forbidden information.[^30_5]
7. **Create a motion-artifact suite.** Generate plan, code review, safe-zone report, performance-risk report, frame samples, and smoothness report.[^30_7][^30_6]
8. **Use output-blind rubrics.** Generate the rubric from the input/brief, freeze it, then evaluate all candidate edits against it.[^30_8]
9. **Use specialized evidence tools.** Combine VLM QA with tracking, visual similarity, OCR, depth analysis, and perceptual-quality assessment.[^30_8]
10. **Treat repair as a first-class task.** Detect frozen scenes, scene swaps, color drift, audio noise, caption defects, and timeline errors; verify the repaired render.[^30_3][^30_4]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^30_24][^30_25][^30_26]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^30_27][^30_28][^30_29]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^30_30][^30_31][^30_32]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^30_33][^30_34][^30_35]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^30_36][^30_37][^30_38]

## Updated TOP 5 unsolved opportunities

1. **Professional Repurpose quality.** AgenticVBench shows a 61-point human-agent gap on repurposing; this is IDEOGEN’s biggest measurable opportunity.[^30_3]
2. **Render-match-gated repair.** Rewarding only edits whose rendered output matches reported changes is rare in commercial products.[^30_4]
3. **Five-pillar craft criticism.** Format/visual/narrative/sound/penalty rubrics are a stronger evaluation model than a single virality score.[^30_4]
4. **Motion-plan governance.** Required/forbidden information, expression purpose, settle moments, focal-motion continuity, and safe-zone reports are emerging but not mainstream.[^30_39][^30_6][^30_5]
5. **Output-blind rubric evaluation.** VideoArgus’s frozen, evidence-based rubric model could make IDEOGEN’s Critic more consistent and less self-favoring.[^30_8]

<span style="display:none">[^30_40][^30_41][^30_42][^30_43][^30_44][^30_45][^30_46][^30_47][^30_48][^30_49][^30_50][^30_51][^30_52][^30_53][^30_54][^30_55][^30_56][^30_57]</span>

<div align="center">⁂</div>

[^30_1]: https://arxiv.org/abs/2605.27705

[^30_2]: https://github.com/PhiloLabs/agentic-vbench

[^30_3]: https://agenticvbench.com/

[^30_4]: https://arxiv.org/html/2605.27705v1

[^30_5]: https://github.com/nutllwhy/hyperframes-motion-library

[^30_6]: https://github.com/45ck/content-machine/blob/master/skills/motion-design-coder/SKILL.md

[^30_7]: https://github.com/45ck/content-machine/blob/master/skills/short-form-archetype-research/SKILL.md

[^30_8]: https://arxiv.org/pdf/2608.05485.pdf

[^30_9]: https://arxiv.deeppaper.ai/papers/2605.18748v1

[^30_10]: https://www.themoonlight.io/en/review/aurora-unified-video-editing-with-a-tool-using-agent

[^30_11]: https://arxiv.org/html/2603.29664v1

[^30_12]: https://www.nemovideo.com/blog/cutclaw-ai-agentic-video-editing

[^30_13]: https://www.sourcepulse.org/projects/27634200

[^30_14]: https://arxiv.org/pdf/2509.10761.pdf

[^30_15]: https://arxiv.org/html/2610.01884v1

[^30_16]: https://arxiv.org/abs/2606.07636?from=bd_signal

[^30_17]: https://arxiv.org/html/2608.02694

[^30_18]: https://arxiv.org/abs/2509.16811

[^30_19]: https://arxiv.org/html/2509.16811v1

[^30_20]: https://www.alphaxiv.org/@shiry-ginosar

[^30_21]: https://www.alphaxiv.org/abs/2607.14645

[^30_22]: https://arxiv.org/html/2609.24997v1

[^30_23]: https://huggingface.co/datasets/andyli123princeton/VABench

[^30_24]: https://help.opus.pro/docs/article/9947095-clip-anything

[^30_25]: https://help.opus.pro/docs/article/clipanything-qa-1

[^30_26]: https://www.media.io/comparison/opusclip-review.html

[^30_27]: https://docs.vizard.ai/reference/submit

[^30_28]: https://docs.vizard.ai/docs/advanced

[^30_29]: https://valmera.io/blog/vizard-review

[^30_30]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^30_31]: https://help.descript.com/api-and-mcp/mcp

[^30_32]: https://www.descript.com/mcp

[^30_33]: https://www.submagic.co/api

[^30_34]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^30_35]: https://docs.submagic.co/api-reference/upload-project

[^30_36]: https://mcp.film/categories/editing-post/

[^30_37]: https://mcp.film/mcps/davinci-resolve/

[^30_38]: https://mcp.film/mcps/after-effects/

[^30_39]: https://github.com/MendesCorporation/ai-promo-video

[^30_40]: https://ar5iv.labs.arxiv.org/html/2606.08625

[^30_41]: https://github.com/calesthio/OpenMontage/blob/main/skills/core/hyperframes.md

[^30_42]: https://github.com/zenghui-li/openmontage

[^30_43]: https://www.remotion.dev/docs/performance

[^30_44]: https://www.remotion.dev/docs/design-systems

[^30_45]: https://www.remotion.dev/docs/api

[^30_46]: https://hyperframes.heygen.com/prompting/motion

[^30_47]: https://www.remotion.dev/docs/animating-properties

[^30_48]: https://bettertoken.ai/en/blog/claude-opus-5-5-remotion-video-workflow/

[^30_49]: https://docs.agentkit.best/en/stable/kits/engineer/skills/remotion

[^30_50]: https://github.com/VIA-Research/AgentBench

[^30_51]: https://arxiv.org/html/2606.23327v2

[^30_52]: https://arxiv.org/html/2609.35143v1

[^30_53]: https://arxiv.org/html/2509.10761v1

[^30_54]: https://github.com/Orkas-AI/Orkas-VideoStudio/blob/main/PLAN.md

[^30_55]: https://github.com/calesthio/OpenMontage/blob/main/README.md

[^30_56]: https://github.com/Orkas-AI/Orkas-VideoStudio

[^30_57]: https://github.com/parkerluxu/Awesome-agent-cases/blob/main/collections/creative/ai-agent-video-audio-visual-generation-cases.en.md


---

# Strongest New Find: HyperFrames’ `shot-plan.json` Is the Best Motion-Planning Contract

The strongest new discovery is HyperFrames’ official motion-graphics skill: it turns a request into a structured `shot-plan.json` with an envelope, form/search category, asset needs, beats, style, palette, font, export type, and a one-paragraph viewer-experience brief. It then runs `lint` and `check`, where `check` performs browser, runtime, layout, motion, and WCAG contrast verification. This is the best public contract for IDEOGEN’s **motion-graphics plan → render → QA** layer.[^31_1][^31_2][^31_3]

## HyperFrames `shot-plan.json`: exact schema

**PUBLIC FACT**

- HyperFrames’ Director agent produces a draft `shot-plan.json` for a 3–30 second design-led motion graphic.[^31_3]
- It first decides whether external search is needed:
    - No search: choose a **form category** using user-supplied content.
    - Search needed: emit a search plan; the final search-driven category can be `webpage`, `news`, `tweet`, or `asset-fusion`, confirmed after search.[^31_3]
- It classifies intent into form categories.[^31_3]
- Asset strategy emits `asset_needs[]`; each item specifies:
    - `role`
    - `kind`: image, icon, logo, SVG, news, web, or tweet
    - `query` or `source`
    - `treatment`.[^31_3]
- The envelope specifies:
    - `duration_s`: 3–30 seconds
    - `fps`: 30
    - `canvas`: default 1080×1920; 16:9 or 1:1 by platform
    - `style`
    - `palette`: hex list or `derive-from-asset`
    - `font`: from HyperFrames’ embedded font list
    - `beats`
    - `export`: `mp4` or `alpha-overlay`.[^31_3]
- The shot brief is one paragraph describing what the viewer experiences and the single dominant motion idea.[^31_3]
- The skill runs in two parts around asset sourcing: **Part 1 plan** before sourcing; **Part 2 design** after.[^31_3]

**LIKELY INFERENCE**

- This is an excellent schema for IDEOGEN’s **per-beat visual treatment plan**.
- Its separation of form category, asset needs, envelope, and brief prevents agents from jumping directly to code.
- `alpha-overlay` export is especially relevant: motion graphics can be rendered transparently and composited over source footage.
- `derive-from-asset` palette selection could automatically match B-roll/brand visuals.

**UNKNOWN**

- Whether the schema supports transcript word timing, B-roll provenance, brand-safety rules, or multiple candidate variants.
- Whether HyperFrames’ embedded fonts are commercially usable in all regions/products.
- Whether `check` catches B-roll relevance or only technical/layout/motion/contrast issues.

**RECOMMENDATION: ADOPT `shot-plan.json` as IDEOGEN’s per-beat motion contract.**[^31_1][^31_3]

## HyperFrames `check`: built-in QA gates

**PUBLIC FACT**

- HyperFrames’ `lint` catches composition-structure mistakes.[^31_2]
- `check` runs lint plus browser, runtime, layout, motion, and WCAG contrast verification.[^31_4][^31_2]
- HyperFrames’ “Avoiding the slideshow” guidance provides rules for making movement meaningful.[^31_5]
- Its motion-graphics skill includes a Director agent, planner, and design workflow.[^31_1][^31_3]

**LIKELY INFERENCE**

- HyperFrames already provides a practical automated QA layer for the hardest short-form failure: motion graphics that are technically valid but visually bad.
- WCAG contrast checking is a differentiator: it can catch unreadable captions/text over busy B-roll.
- Its runtime/layout/motion checks can be part of IDEOGEN’s pre-publish gate.

**UNKNOWN**

- Exact checks and thresholds.
- Whether `check` can verify external B-roll relevance or brand compliance.
- Whether it can run headless at SaaS scale.

**RECOMMENDATION: ADOPT `check` as a mandatory pre-render gate.**[^31_2][^31_4]

## AgentV-RL: forward/backward verifier pattern

**PUBLIC FACT**

- AgentV-RL transforms reward modeling into a multi-turn, tool-augmented deliberative process.[^31_6]
- It uses complementary forward and backward agents:
    - Forward agent traces from premises to conclusion, checking whether each step is sufficient.
    - Backward agent traces from the final answer back to the problem statement, checking whether all constraints are satisfied.[^31_7][^31_6]
- It supports planning, stepwise validation, final-verdict aggregation, and tool use.[^31_8]
- It applies to Best-of-N reranking and iterative refinement.[^31_8]
- The verifier autonomously interleaves tool use with internal reasoning through exploration and reinforcement learning.[^31_9][^31_6]
- Code is available at `JiazhengZhang/AgentV-RL`.[^31_8]

**LIKELY INFERENCE**

- This is a strong architecture for IDEOGEN’s Critic:
    - Forward: brief → edit plan → expected viewer experience
    - Backward: final render → does it satisfy brief, source constraints, brand rules, platform gates?
- Its bidirectional verification could catch both “wrong edit” and “right edit for the wrong brief.”
- Best-of-N reranking maps directly to IDEOGEN’s candidate edit tree.

**UNKNOWN**

- License and whether its verifier recipe can be adapted commercially.
- Whether it works with multimodal video evidence.
- Compute cost of multi-turn verification.

**RECOMMENDATION: ADOPT forward/backward Critic pattern; STUDY implementation/license.**[^31_6][^31_7][^31_8]

## Updated motion-plan schema for IDEOGEN

```json
{
  "schema_version": "ideogen-motion-v1",
  "beat_id": "beat_07",
  "source": {
    "media_id": "abc",
    "start": 41.2,
    "end": 47.8,
    "transcript": "Here is the proof that it works."
  },
  "intent": {
    "expression_purpose": "proof",
    "required_information": ["product UI", "result metric"],
    "forbidden_information": ["competitor branding", "unverified claims"]
  },
  "shot_plan": {
    "form_category": "product-demo",
    "asset_needs": [
      {
        "role": "product-ui",
        "kind": "image",
        "source": "user-library",
        "treatment": "zoom-in"
      }
    ],
    "envelope": {
      "duration_s": 4.5,
      "fps": 30,
      "canvas": "1080x1920",
      "style": "brand",
      "palette": "derive-from-asset",
      "font": "brand-font",
      "beats": [],
      "export": "alpha-overlay"
    },
    "brief": "Show the product result while the speaker says the proof line."
  },
  "placement": {
    "anchor_word": "proof",
    "anchor_time": 42.1,
    "start_offset_sec": 0.12,
    "layout": "corner-pip",
    "safe_area": "tiktok"
  },
  "qa": {
    "face_visible": true,
    "caption_safe": true,
    "motion_min_ratio": 0.18,
    "contrast_check": true,
    "broll_relevance_min": 0.72
  }
}
```

This combines HyperFrames’ `shot-plan.json`, B-Roll Finder’s beat routing, Orkas’s delivery promises, and UploadCheck’s QC gates.[^31_10][^31_11][^31_2][^31_3]

## Updated TOP 10 tools/libraries

1. **HyperFrames motion-graphics skill** — `shot-plan.json`, form/search categories, asset needs, envelope, beats, alpha-overlay export.[^31_1][^31_3]
2. **HyperFrames `check`** — lint plus browser, runtime, layout, motion, and WCAG contrast verification.[^31_4][^31_2]
3. **AgentV-RL** — forward/backward agentic verifier; stepwise validation; Best-of-N reranking; iterative refinement.[^31_6][^31_8]
4. **Orkas-VideoStudio** — `plan.json`, delivery promises, `probe-produced` verification.[^31_11][^31_12][^31_13]
5. **Kinocut / mcp-video** — guarded FFmpeg MCP, Video Receipts, preflight validation, repurposing.[^31_14][^31_15][^31_16]
6. **HyperFrames Student Kit** — transcript cuts, review, retiming, EDL, beat sync, preflight, 406 motion cards.[^31_17][^31_18][^31_19]
7. **claude-video-kit** — receipt-bound rendering, hash-bound final-master QA, four Shorts gates.[^31_20][^31_21][^31_22]
8. **UploadCheck MCP** — 40+ pre-publish QC gates; PASS/BLOCK verdict; timestamped repairs.[^31_23][^31_24][^31_25]
9. **Proofcut** — OTIO-native render verification via transcript diff and frame counting.[^31_26][^31_27][^31_28]
10. **DaVinci Resolve MCP** — strongest professional-NLE bridge; MIT; compound/granular modes.[^31_29][^31_30][^31_31]

## Updated TOP 10 IDEOGEN ideas

1. **Use a `shot-plan.json` per B-roll/motion beat.** Store form category, asset needs, envelope, beats, style, palette, font, and export type.[^31_3]
2. **Use alpha-overlay motion graphics.** Render transparent overlays and composite them over source footage, preserving the original speaker/video.[^31_3]
3. **Derive palette from B-roll/brand assets.** Automatically match motion graphics to the visual source or brand palette.[^31_3]
4. **Run HyperFrames `check` before render.** Enforce lint, browser, runtime, layout, motion, and WCAG contrast gates.[^31_2][^31_4]
5. **Use forward/backward Critic agents.** Forward checks brief→plan→expected experience; backward checks final render→brief→constraints.[^31_7][^31_6]
6. **Use Best-of-N reranking.** Generate multiple candidate edits/blueprints, verify each, and select/rank the best.[^31_8]
7. **Make QA return repair instructions.** Every failed check should include timestamp, evidence, severity, and a machine-actionable fix.[^31_25][^31_2]
8. **Add WCAG contrast to caption QC.** Captions over busy B-roll should fail if contrast is insufficient.[^31_4][^31_2]
9. **Use alpha overlays for brand-safe motion.** Keep source footage intact while adding animated captions, charts, product callouts, and CTAs.[^31_3]
10. **Bind every motion plan to a beat and source range.** Prevent floating graphics that are not tied to speech, narrative, or visual evidence.[^31_10][^31_3]

## Updated TOP 5 competitor strengths

1. **OpusClip:** strongest public multimodal, prompt-conditioned discovery across dialogue-light content.[^31_32][^31_33][^31_34]
2. **Vizard:** strongest exposed clipping-control API: model version, preferred length, highlight keywords, B-roll, silence removal, and webhooks.[^31_35][^31_36][^31_37]
3. **Descript:** strongest reversible, transcript-native, agent-accessible editing workflow; official MCP supports import, Underlord edits, Drive search, publishing, and job control.[^31_38][^31_39][^31_40]
4. **Submagic:** strongest packaged short-form finishing API for captions, contextual B-roll, music, transitions, zooms, hooks, and cleanup.[^31_41][^31_42][^31_43]
5. **Adobe/Resolve:** strongest professional finishing ecosystem, now increasingly accessible through first-party and community MCP bridges.[^31_44][^31_45][^31_46]

## Updated TOP 5 unsolved opportunities

1. **Per-beat motion contracts.** HyperFrames’ `shot-plan.json` is a strong public pattern; commercial clippers mostly expose preset effects rather than inspectable per-beat plans.[^31_3]
2. **WCAG-aware caption QC.** HyperFrames’ contrast verification is a concrete missing quality gate for captions over B-roll.[^31_2][^31_4]
3. **Forward/backward craft verification.** AgentV-RL’s bidirectional verifier could materially improve candidate ranking and repair loops.[^31_6][^31_8]
4. **Alpha-overlay motion systems.** Transparent motion overlays preserve source footage and enable brand-safe compositing; this is underexploited in clipping products.[^31_3]
5. **Render-and-check as one contract.** HyperFrames combines plan, render, lint, runtime, layout, motion, and contrast checks; most clippers separate or omit these stages.[^31_2][^31_3]

<span style="display:none">[^31_47][^31_48][^31_49][^31_50][^31_51][^31_52][^31_53][^31_54][^31_55][^31_56][^31_57][^31_58][^31_59][^31_60][^31_61][^31_62][^31_63][^31_64][^31_65][^31_66]</span>

<div align="center">⁂</div>

[^31_1]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/SKILL.md

[^31_2]: https://hyperframes.heygen.com/guides/export-and-share

[^31_3]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/agents/director.md

[^31_4]: https://hyperframes.heygen.com/help

[^31_5]: https://hyperframes.heygen.com/prompting/motion

[^31_6]: https://arxiv.org/html/2604.16004v1

[^31_7]: https://github.com/zhaoyang97/Paper-Notes-en/blob/main/docs/ACL2026/llm_alignment/agentv-rl_scaling_reward_modeling_with_agentic_verifier.md

[^31_8]: https://github.com/JiazhengZhang/AgentV-RL

[^31_9]: https://aclanthology.org/people/wenqing-jing/

[^31_10]: https://www.aiosguide.com/articles/b-roll-finder

[^31_11]: https://github.com/Orkas-AI/Orkas-VideoStudio/blob/main/PLAN.md

[^31_12]: https://github.com/Orkas-AI/Orkas-VideoStudio/blob/main/README.md

[^31_13]: https://gittrend.io/repo/Orkas-AI/Orkas-VideoStudio

[^31_14]: https://github.com/inematds/mcp-video

[^31_15]: https://kinocut.dev/receipt

[^31_16]: https://mcprepository.com/kyanitelabs/kinocut

[^31_17]: https://github.com/nateherkai/hyperframes-student-kit

[^31_18]: https://github.com/RyotaKun/nate-hyperframes-student-kit

[^31_19]: https://github.com/nateherkai/hyperframes-student-kit/blob/main/CLAUDE.md

[^31_20]: https://github.com/runesleo/claude-video-kit/blob/main/README.md

[^31_21]: https://github.com/runesleo/claude-video-kit

[^31_22]: https://github.com/runesleo/claude-video-kit/blob/main/docs/SHORTS_PIPELINE.md

[^31_23]: https://github.com/ajantoniou/uploadcheck-mcp

[^31_24]: https://uploadcheck.app/

[^31_25]: https://uploadcheck.app/pricing/

[^31_26]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^31_27]: https://github.com/tydude001/proofcut/blob/main/README.md

[^31_28]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^31_29]: https://github.com/samuelgursky/davinci-resolve-mcp

[^31_30]: https://github.com/samuelgursky/davinci-resolve-mcp/blob/main/README.md

[^31_31]: https://dev.co/ai/mcp/davinci-resolve-mcp

[^31_32]: https://help.opus.pro/docs/article/9947095-clip-anything

[^31_33]: https://help.opus.pro/docs/article/clipanything-qa-1

[^31_34]: https://www.media.io/comparison/opusclip-review.html

[^31_35]: https://docs.vizard.ai/reference/submit

[^31_36]: https://docs.vizard.ai/docs/advanced

[^31_37]: https://valmera.io/blog/vizard-review

[^31_38]: https://github.com/descriptinc/descript-mcp/blob/main/README.md

[^31_39]: https://help.descript.com/api-and-mcp/mcp

[^31_40]: https://www.descript.com/mcp

[^31_41]: https://www.submagic.co/api

[^31_42]: https://care.submagic.co/en/article/how-to-use-submagics-api-jbyav2/

[^31_43]: https://docs.submagic.co/api-reference/upload-project

[^31_44]: https://mcp.film/categories/editing-post/

[^31_45]: https://mcp.film/mcps/davinci-resolve/

[^31_46]: https://mcp.film/mcps/after-effects/

[^31_47]: https://github.com/chrisliu298/awesome-rubric-rewards/blob/main/README.md

[^31_48]: https://github.com/heygen-com/hyperframes/blob/main/docs/packages/cli.mdx

[^31_49]: https://github.com/FreedomIntelligence/Awesome-Rubrics/blob/main/README.md

[^31_50]: https://github.com/lintsinghua/openmontage/blob/main/skills/core/hyperframes.md

[^31_51]: https://github.com/brensterbaz/hyperframes-assets-library

[^31_52]: https://github.com/ryanalberts/best-of-agent-harnesses

[^31_53]: https://github.com/ywchiu/local_agentic_llm/blob/main/README.md

[^31_54]: https://github.com/geekjourneyx/hyperframes-motion-director

[^31_55]: https://github.com/uiuc-kang-lab/agentic-benchmarks

[^31_56]: https://aclanthology.org/people/zhiheng-xi/

[^31_57]: https://www.scholarfeed.org/paper/2502.19328v1

[^31_58]: https://claudeskills.info/skills/calesthio/openmontage/motion-graphics/

[^31_59]: https://github.com/zhaoyang97/Paper-Notes-en/blob/main/docs/ACL2026/index.md

[^31_60]: https://github.com/ModalityDance/Awesome-Agent-as-a-Judge/blob/main/README.md

[^31_61]: https://github.com/ModalityDance/Awesome-Agent-as-a-Judge

[^31_62]: https://github.com/nutllwhy/hyperframes-motion-library

[^31_63]: https://github.com/PhiloLabs/agentic-vbench

[^31_64]: https://github.com/45ck/content-machine/blob/master/skills/motion-design-coder/SKILL.md

[^31_65]: https://github.com/45ck/content-machine/blob/master/skills/short-form-archetype-research/SKILL.md

[^31_66]: https://github.com/zhuyansen/awesome-claude-video-skills


---

# Motion Deep-Dive: HyperFrames Is the Best Motion-QA Contract Found

HyperFrames is the strongest public motion system for IDEOGEN because it combines four things most tools separate: a structured `shot-plan.json`, declarative `motion.json` assertions, a browser-based `check` gate, and alpha-overlay rendering. It does not merely generate animation; it verifies that the intended motion actually occurs on the same seeked timeline used for rendering.[^32_1][^32_2][^32_3]

## Motion contract: `shot-plan.json`

**PUBLIC FACT**

- HyperFrames’ motion-graphics Director turns a request into a draft `shot-plan.json` containing:
    - envelope
    - chosen form category **or** search intent
    - `asset_needs`
    - one-paragraph shot brief.[^32_4]
- The envelope specifies:
    - `duration_s`: 3–30 seconds
    - `fps`: 30
    - `canvas`: default 1080×1920; 16:9 or 1:1 by platform
    - `style`
    - `palette`: hex list or `derive-from-asset`
    - `font`
    - `beats`
    - `export`: `mp4` or `alpha-overlay`.[^32_5]
- Asset strategy emits `asset_needs[]`; each item specifies `role`, `kind` (`image`, `icon`, `logo`, `SVG`, `news`, `web`, `tweet`), `query`/`source`, and `treatment`.[^32_5]
- Pure text/code categories such as kinetic type and many charts/stats can have `asset_needs: []` and go directly from plan to design.[^32_6]
- `alpha-overlay` renders a transparent background as WebM or MOV.[^32_7]

**LIKELY INFERENCE**

- This is the best schema for IDEOGEN’s **per-beat motion treatment**.
- `derive-from-asset` can automatically match graphics to B-roll/brand palette.
- `alpha-overlay` is ideal for IDEOGEN: render branded captions, charts, callouts, and CTAs transparently over source footage without altering the original video.
- The separation of plan → asset sourcing → design prevents an agent from improvising code before deciding what the viewer should experience.

**UNKNOWN**

- Whether the schema supports transcript word timing, B-roll provenance, brand-safety constraints, or candidate variants.
- Whether embedded fonts are commercially usable in all regions/products.
- Whether `check` evaluates B-roll relevance or only technical/layout/motion/contrast issues.

**RECOMMENDATION: ADOPT `shot-plan.json` as IDEOGEN’s per-beat motion contract.**[^32_4][^32_7][^32_5]

## Motion assertions: `motion.json`

**PUBLIC FACT**

- HyperFrames lets authors state motion intent in a `*.motion.json` sidecar; `check` evaluates it automatically against the same seeked timeline used by the renderer.[^32_2][^32_1]
- Assertions include:
    - `appearsBy(selector, bySec)` — element reaches opacity ≥ 0.5 by a deadline; catches reveals the seek lands past.
    - `before(a, b)` — enforces stagger order; catches broken ordering.
    - `staysInFrame(selector)` — once visible, the box never leaves canvas; catches off-frame drift.
    - `keepsMoving(withinSelector?)` — no fully static window longer than `maxStaticSec`, default 2 seconds; catches frozen shots.[^32_2]
- The project explicitly identifies “render ≠ preview” as the hardest bug class in agent-authored compositions.[^32_3]
- `check` produces an agent-readable envelope: `{ok, lint, runtime, layout, motion, contrast, snapshots}`.[^32_8][^32_1]

**LIKELY INFERENCE**

- These four assertions are directly reusable as IDEOGEN’s motion-QC contract:
    - Did the visual appear in time?
    - Did elements enter in the intended order?
    - Did it stay inside the frame?
    - Did it remain alive rather than becoming a slideshow?
- Because assertions are evaluated on the renderer’s seeked timeline, they catch preview/render divergence—not merely browser-preview errors.

**UNKNOWN**

- Whether assertions can validate transcript alignment, B-roll relevance, brand safety, or face occlusion.
- Whether they can run over a full multi-minute edit or only individual HyperFrames compositions.
- Whether assertion thresholds are configurable per platform/brand.

**RECOMMENDATION: ADOPT all four assertions as mandatory motion gates.**[^32_1][^32_3][^32_2]

## `check`: the pre-render quality gate

**PUBLIC FACT**

- `lint` checks project structure; `check` opens the project in a browser and looks for runtime, layout, motion, media, and contrast problems.[^32_9][^32_10]
- Runtime checks include JavaScript console errors, unhandled exceptions, failed network requests, and HTTP 4xx/5xx.[^32_1]
- Layout checks include:
    - text extending outside its container/canvas
    - text clipped by its own box
    - held-text overlaps and occlusion, with approximate covered fraction
    - children escaping clipping containers.[^32_1]
- Contrast checks apply WCAG AA to visible text, sampled at five grid points.[^32_1]
- `check` is positioned as the required final gate: it reruns lint, then audits runtime, layout, motion, and contrast in one browser session.[^32_1]
- It can emit snapshots, including at transitions.[^32_11][^32_1]

**LIKELY INFERENCE**

- This is the strongest public pre-render QA gate for short-form motion graphics.
- Its layout/occlusion checks can catch caption-over-mouth, caption-over-B-roll-subject, and text-collision failures.
- WCAG contrast sampling can catch unreadable captions over busy B-roll.
- Transition snapshots can catch black flashes, double titles, and abrupt visual discontinuities.

**UNKNOWN**

- Whether contrast checks account for moving backgrounds at every frame or only sampled points.
- Whether it can check platform-specific safe areas.
- Whether it can verify semantic correctness of B-roll.

**RECOMMENDATION: ADOPT `check` before every render; add face/safe-area/B-roll-relevance checks on top.**[^32_12][^32_11][^32_1]

## Motion doctrine: reusable editorial rules

**PUBLIC FACT**

- HyperFrames’ motion doctrine includes concrete timing rules:
    - single entry should be roughly ≤800 ms
    - longer buildups should use multi-element stagger, not one slow element
    - exit should be about 75% of entry
    - cut-the-curve inverts this: entry is about 127% of exit
    - avoid crossfading between scenes; cut mid-motion in the current direction
    - do not let exit complete before the scene changes
    - entry should not start from rest after a cut; it should enter at least 50% through its notional path
    - match scale-velocity sign across cuts.[^32_13]
- Its motion-principles guidance frames easing as emotional meaning: `expo.out` is confident, `sine.inOut` is dreamy, `elastic.out` is playful.[^32_14]
- It recommends staggering by importance, not DOM order, and overlapping entries rather than waiting for completion.[^32_14]
- Its motion language says motion should be named by **role/move name**, never by raw GSAP curves, milliseconds, or stagger formulas; the worker maps the curve.[^32_15]

**LIKELY INFERENCE**

- These rules are a strong starting point for IDEOGEN’s **motion grammar**: a reusable, brand-adaptable vocabulary of entrances, exits, transitions, and pacing.
- Naming motion by role rather than raw parameters makes it easier for LLMs to select correct motion without hallucinating GSAP syntax.
- “Cut mid-motion” is a particularly valuable rule for energetic short-form edits.

**UNKNOWN**

- Whether these rules are empirically validated across audiences/platforms.
- Whether they generalize beyond product/promo motion graphics.
- Whether they should be brand- or niche-conditioned.

**RECOMMENDATION: ADOPT as a default motion grammar; allow brand/niche overrides.**[^32_13][^32_15][^32_14]

## Updated motion architecture

```text
Transcript beat
  → beat type
  → expression purpose
  → required / forbidden information
  → visual treatment

shot-plan.json
  ├── envelope: duration / fps / canvas / style / palette / font
  ├── form category or search intent
  ├── asset_needs
  ├── beats
  └── export: mp4 | alpha-overlay

Asset routing
  ├── user library
  ├── licensed stock
  ├── brand capture
  ├── authoritative web/reference
  └── generated motion graphic

Motion plan
  ├── role / move name
  ├── easing intent
  ├── stagger order
  ├── entry / exit timing
  └── cut-transition rule

Render
  ├── alpha-overlay WebM/MOV
  └── composite over source footage

Motion QA
  ├── appearsBy
  ├── before
  ├── staysInFrame
  ├── keepsMoving
  ├── runtime errors
  ├── layout overflow / clipping / occlusion
  ├── WCAG contrast
  └── transition snapshots

Delivery gate
  ├── PASS / BLOCK
  ├── timestamped findings
  └── repair instructions
```

This combines HyperFrames’ motion contract/QA, B-Roll Finder’s beat routing, Orkas’s delivery promises, UploadCheck’s publish gates, and Proofcut’s render verification.[^32_16][^32_17][^32_18][^32_5][^32_1]

## Updated TOP 10 motion tools/libraries

1. **HyperFrames motion-graphics skill** — `shot-plan.json`, form/search categories, asset needs, envelope, beats, alpha-overlay.[^32_4][^32_5]
2. **HyperFrames `motion.json` assertions** — `appearsBy`, `before`, `staysInFrame`, `keepsMoving`.[^32_3][^32_2]
3. **HyperFrames `check`** — runtime, layout, motion, media, contrast, snapshots, transition checks.[^32_9][^32_11][^32_1]
4. **HyperFrames motion doctrine** — timing, stagger, easing, cut-transition, and scale-velocity rules.[^32_15][^32_13][^32_14]
5. **GSAP** — animation engine underlying HyperFrames’ timeline model.[^32_19][^32_14]
6. **Remotion** — React programmatic motion alternative; strong ecosystem but commercial-license constraints.[^32_20][^32_21][^32_22]
7. **B-Roll Finder pattern** — transcript-beat routing, candidate scoring, exact-word placement, contact-sheet verification.[^32_17][^32_23]
8. **Orkas delivery-promise pattern** — motion ratio, produced-file probing, anti-slideshow enforcement.[^32_18][^32_24]
9. **UploadCheck** — pre-publish QC gates, PASS/BLOCK verdicts, timestamped repairs.[^32_25][^32_26][^32_27]
10. **Proofcut** — transcript-diff and frame-count render verification.[^32_28][^32_29][^32_16]

## Updated TOP 10 IDEOGEN motion ideas

1. **Use alpha-overlay motion graphics by default.** Preserve source footage while compositing transparent captions, charts, callouts, and CTAs.[^32_7][^32_5]
2. **Create a `MotionBeat` object.** Bind every visual treatment to a transcript beat, word timestamp, narrative role, and source/B-roll candidate.
3. **Use role-named motion, not raw GSAP parameters.** Let the planner choose “confident reveal,” “proof zoom,” or “playful pop”; map roles to curves centrally.[^32_15]
4. **Enforce four motion assertions.** `appearsBy`, `before`, `staysInFrame`, and `keepsMoving` should be mandatory pre-render checks.[^32_2]
5. **Use WCAG contrast as a caption gate.** Fail captions that become unreadable over B-roll or moving backgrounds.[^32_1]
6. **Check cut boundaries.** Inspect frames on both sides of every cut for black flashes, cropped faces, caption overlap, and double titles.[^32_30][^32_11]
7. **Use motion doctrine as a default grammar.** Entry ≤800 ms; exit ≈75% of entry; stagger by importance; cut mid-motion; match scale velocity.[^32_13][^32_14]
8. **Derive palette from B-roll/brand.** Automatically match overlays to the visual source or brand palette.[^32_5]
9. **Make every motion plan inspectable.** Users should see why a beat received a particular visual treatment, which asset was selected, and what QA passed/failed.[^32_5][^32_1]
10. **Treat “slideshow” as a hard failure.** Enforce a minimum motion/liveness ratio and reject static outputs.[^32_18][^32_2]

## Updated TOP 5 motion opportunities

1. **Motion assertions for source-footage edits.** HyperFrames validates generated compositions; IDEOGEN can extend assertions to B-roll placement, caption timing, speaker visibility, and narrative continuity.
2. **Brand-conditioned motion grammar.** Role-named motion plus palette/font/style rules could make edits feel like one creator/brand rather than random templates.[^32_14][^32_15][^32_5]
3. **Contrast-aware caption placement.** Combine face detection, B-roll segmentation, and WCAG checks to place captions where they remain readable.[^32_31][^32_1]
4. **Motion-plan candidate trees.** Generate several motion treatments per beat, verify each, and let users choose or merge.
5. **Render-vs-preview regression testing.** HyperFrames’ seeked-timeline assertions directly address the hardest agent-motion bug class.[^32_3][^32_2]

<span style="display:none">[^32_32][^32_33][^32_34][^32_35][^32_36][^32_37][^32_38][^32_39][^32_40][^32_41]</span>

<div align="center">⁂</div>

[^32_1]: https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes-cli/references/lint-validate-inspect.md

[^32_2]: https://hyperframes.heygen.com/packages/cli

[^32_3]: https://github.com/heygen-com/hyperframes/issues/1437

[^32_4]: https://github.com/heygen-com/hyperframes/commit/0c3e244269aae698149214379280377a9f7a2f2b

[^32_5]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/agents/director.md

[^32_6]: https://tessl.io/registry/skills/github/heygen-com/hyperframes/motion-graphics

[^32_7]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/agents/builder.md

[^32_8]: https://github.com/youyoumaixiang10/opennote/blob/main/.agents/skills/hyperframes-cli/references/lint-validate-inspect.md

[^32_9]: https://hyperframes.heygen.com/guides/rendering

[^32_10]: https://github.com/heygen-com/hyperframes/blob/main/docs/guides/rendering.mdx

[^32_11]: https://github.com/kumanday/media-tooling/blob/main/docs/HYPERFRAMES.md

[^32_12]: https://hyperframes.heygen.com/guides/export-and-share

[^32_13]: https://github.com/heygen-com/hyperframes/blob/main/.claude/skills/motion-doctrine/SKILL.md

[^32_14]: https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes-creative/references/motion-principles.md

[^32_15]: https://github.com/heygen-com/hyperframes/blob/main/skills/pr-to-video/references/motion-language.md

[^32_16]: https://github.com/tydude001/proofcut/blob/main/docs/plans/LAUNCH.md

[^32_17]: https://www.aiosguide.com/articles/b-roll-finder

[^32_18]: https://github.com/Orkas-AI/Orkas-VideoStudio/blob/main/PLAN.md

[^32_19]: https://tool.lu/en_US/skill/s/2QH

[^32_20]: https://www.remotion.dev/docs/ai/skills

[^32_21]: https://github.com/remotion-dev/remotion/blob/main/README.md

[^32_22]: https://www.remotion.dev/docs/license

[^32_23]: https://github.com/louisedesadeleer/b-roll-finder

[^32_24]: https://github.com/ToreNute/VideoCreator

[^32_25]: https://github.com/ajantoniou/uploadcheck-mcp

[^32_26]: https://uploadcheck.app/

[^32_27]: https://uploadcheck.app/pricing/

[^32_28]: https://github.com/tydude001/proofcut/blob/main/README.md

[^32_29]: https://github.com/tydude001/proofcut/blob/main/docs/PRIOR-ART.md

[^32_30]: https://github.com/antoineblc99/reel-kit/blob/main/MOTION.md

[^32_31]: https://github.com/andriidrok1/autobroll

[^32_32]: https://hyperframes.heygen.com/prompting/rules-and-anti-patterns

[^32_33]: https://hyperframes.heygen.com/prompting/iterating

[^32_34]: https://deepwiki.com/heygen-com/hyperframes/2.5-diagnostics-validation-and-check-gate

[^32_35]: https://claudeskills.info/skills/heygen-com/hyperframes/hyperframes-cli/

[^32_36]: https://aiagentskills.net/skill/heygen-com-hyperframes-hyperframes-cli

[^32_37]: https://devsvideo.com/hyperframes/hyperframes-gsap-animation-principles/

[^32_38]: https://hyperframes.heygen.com/prompting/motion

[^32_39]: https://hyperframes.heygen.com/help

[^32_40]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/SKILL.md

[^32_41]: https://github.com/heygen-com/hyperframes/blob/main/docs/packages/cli.mdx


---

# Motion Research Deep-Dive: LICA Is the Best Motion-Graphics Training/Evaluation Resource

The strongest new motion finding is **LICA**: a CC BY 4.0 dataset of 1,183 graphic-design layouts, including 27,261 animated layouts with per-component keyframes, easing curves, durations, and start-time offsets. This is the best public resource found for learning or evaluating **structured motion grammar**—not merely generating video pixels.[^33_1][^33_2][^33_3]

## LICA: structured motion supervision

**PUBLIC FACT**

- LICA provides layered image-composition annotations for graphic-design research.[^33_1]
- It contains 1,183 design layouts with component-level specs and annotations.[^33_4][^33_5]
- It includes 27,261 animated layouts annotated with per-component keyframes and motion parameters.[^33_1]
- Each animated component carries:
    - keyframe definitions
    - easing curves
    - durations
    - start-time offsets
    - rules governing entry, transition, and exit.[^33_1]
- The `animation` property encodes motion behavior with keyframe data, easing curves, and interpolation parameters.[^33_1]
- The dataset is CC BY 4.0 on Hugging Face.[^33_2][^33_3]

**LIKELY INFERENCE**

- LICA is the best public source for learning a **motion grammar**: which component enters, when, how, for how long, and with what easing.
- Its component-level annotations can train a model to generate structured `MotionBeat`/`shot-plan` objects rather than raw code.
- Its entry/transition/exit structure maps directly onto IDEOGEN’s caption, B-roll, chart, CTA, and lower-third layers.

**UNKNOWN**

- Whether its design-domain motion grammar transfers to talking-head/social clips.
- Whether its layouts include brand systems, mobile safe areas, or platform-specific caption constraints.
- Whether commercial model training is permitted beyond CC BY attribution.

**RECOMMENDATION: ADOPT for motion-grammar pretraining/evaluation; retain attribution and audit source designs.**[^33_3][^33_2][^33_1]

## GraphicDesignBench: motion understanding/generation

**PUBLIC FACT**

- GraphicDesignBench (GDB) evaluates AI across 49 professional graphic-design tasks along five axes: layout, typography, infographics, template/design semantics, and animation.[^33_6]
- It uses 989 designs from the LICA dataset.[^33_6]
- Its animation tasks include:
    - keyframe ordering
    - motion-type classification across 32 canonical types such as rise, fade, pop, and tumble
    - video-level duration prediction
    - component-level duration prediction
    - component-level start-time prediction
    - motion trajectory generation.[^33_6]
- Motion trajectory generation gives the model a static layout, a motion-type label, and component metadata—index, type, direction, speed, duration—and requires keyframes or video depicting the transition.[^33_6]
- The benchmark has 40 pipelines covering 46 of the 49 paper tasks, organized into seven code-level domains.[^33_7]
- Code is available at `lica-world/GDB` and `purvanshi/lica-bench`.[^33_8][^33_7]

**LIKELY INFERENCE**

- GDB provides a strong evaluation suite for IDEOGEN’s motion planner: can it identify, time, and generate the right motion treatment?
- Its 32 motion primitives can become a controlled motion vocabulary, reducing free-form GSAP hallucination.
- Its component-level start/duration prediction is directly relevant to caption/B-roll timing.

**UNKNOWN**

- Whether its design-layout tasks transfer to video overlays over moving source footage.
- Whether its motion primitives cover social-native effects such as pop captions, zoom punches, and beat-synced reveals.
- Whether benchmark outputs can be used commercially.

**RECOMMENDATION: ADOPT evaluation taxonomy; STUDY code/data.**[^33_7][^33_8][^33_6]

## BVB: layout + motion reconstruction evaluation

**PUBLIC FACT**

- BVB evaluates agentic video understanding through programmatic reconstruction in Blender.[^33_9][^33_10]
- It uses 288 real indoor videos from ARKitScenes, ScanNet, and ScanNet++, with 5,130 spatiotemporal questions.[^33_11][^33_12]
- Questions cover initial state, final state, key events, and contact.[^33_10]
- It scores two axes:
    - **Dual VQA:** whether the reconstructed scene preserves spatiotemporal facts
    - **Latent Similarity:** frozen V-JEPA 2.1 similarity between source clip and rendered reconstruction
    - Combined as a square-root mean.[^33_13][^33_9][^33_11]
- It separately reports **Layout** and **Motion**, then averages them into LS.[^33_9]
- BVB is MIT licensed.[^33_13]

**LIKELY INFERENCE**

- BVB’s separation of layout and motion is a useful evaluation pattern for IDEOGEN: an edit can preserve layout but fail motion, or vice versa.
- Its “reconstruct the video programmatically” idea could become “reconstruct the edit programmatically”: agent output should rebuild a valid timeline, not merely return an MP4.
- Its latent-similarity metric could compare a generated edit against an approved reference edit.

**UNKNOWN**

- Whether its indoor-scene focus transfers to talking-head/social footage.
- Whether its Blender reconstruction approach is practical for editing rather than understanding.
- Whether V-JEPA similarity is sensitive enough to distinguish good from bad editorial pacing.

**RECOMMENDATION: ADOPT layout/motion split; STUDY reconstruction approach.**[^33_11][^33_9][^33_13]

## PreCoG: preview-edit without full regeneration

**PUBLIC FACT**

- PreCoG corrects semantic failures during video generation without restarting the full generation.[^33_14]
- Its PreQA diagnoses failures from low-cost previews and constructs corrective conditions.[^33_14]
- Its PreEdit edits cached generation trajectories under those conditions, attenuating orthogonal changes to avoid disrupting already-correct content.[^33_14]
- It completes generation only for the selected candidate, reusing its cached trajectory to reduce redundant computation and preserve preview/final consistency.[^33_14]
- It reports higher VBench/T2V-CompBench scores at 0.56× the inference time of a leading comparison system.[^33_14]

**LIKELY INFERENCE**

- This is highly relevant to IDEOGEN’s revision UX: a user should be able to change one caption, B-roll, pacing, or layout decision without regenerating the entire edit.
- “Attenuating orthogonal changes” is exactly the right principle for localized edits: fix the selected problem without disturbing approved parts.
- Low-cost previews plus cached trajectories could make candidate-edit exploration economically viable.

**UNKNOWN**

- Whether the method applies to timeline/overlay edits rather than diffusion generation.
- Code/data availability and license.
- Whether preview/final consistency holds across NLE renders.

**RECOMMENDATION: ADOPT preview-edit and localized-revision principles; STUDY method/code.**[^33_14]

## Updated motion architecture

```text
Transcript beat
  → expression purpose
  → required / forbidden information
  → visual mode
  → motion primitive
  → component plan

Motion plan
  ├── component
  ├── role
  ├── start offset
  ├── duration
  ├── easing
  ├── keyframes
  ├── entry / transition / exit
  └── layout constraints

Render
  ├── alpha-overlay WebM/MOV
  └── composite over source footage

Preview
  → low-cost preview
  → diagnose failures
  → localized correction
  → preserve approved regions

QA
  ├── motion assertions
  ├── layout / occlusion
  ├── contrast
  ├── motion type / timing
  ├── layout vs motion split
  └── reference-edit similarity
```

This combines HyperFrames’ motion contract, LICA’s motion annotations, GDB’s motion tasks, BVB’s layout/motion split, and PreCoG’s localized revision.[^33_15][^33_16][^33_6][^33_1][^33_14]

## Updated TOP 10 motion tools/resources

1. **LICA dataset** — 1,183 layouts; 27,261 animated layouts; component keyframes, easing, durations, offsets; CC BY 4.0.[^33_2][^33_3][^33_1]
2. **HyperFrames motion-graphics skill** — `shot-plan.json`, asset needs, envelope, beats, alpha-overlay.[^33_17][^33_15]
3. **HyperFrames `motion.json` assertions** — `appearsBy`, `before`, `staysInFrame`, `keepsMoving`.[^33_16][^33_18]
4. **HyperFrames `check`** — runtime, layout, motion, media, contrast, snapshots, transition checks.[^33_19][^33_20][^33_21]
5. **GraphicDesignBench / lica-bench** — 49 design tasks; 32 motion primitives; motion timing/trajectory generation.[^33_8][^33_7][^33_6]
6. **BVB** — MIT; layout/motion-separated video-understanding evaluation; 5,130 spatiotemporal questions.[^33_9][^33_11][^33_13]
7. **PreCoG** — preview diagnosis, cached-trajectory editing, localized correction, reduced regeneration.[^33_14]
8. **Aurora** — tool-using VLM agent; structured plan; reference retrieval; masks; plan-level DPO.[^33_22][^33_23]
9. **ai-promo-video motion review packs** — motion lint, settle moments, focal-motion continuity, annotated frame QA.[^33_24]
10. **content-machine motion artifacts** — motion plan, code review, safe-zone report, performance risk, frame samples, smoothness report.[^33_25][^33_26]

## Updated TOP 10 IDEOGEN motion ideas

1. **Use LICA-style component motion annotations.** Store every caption, B-roll, chart, CTA, and lower-third as a component with keyframes, easing, duration, and start offset.[^33_1]
2. **Use a controlled motion-primitive vocabulary.** Restrict the planner to named primitives—rise, fade, pop, tumble, wipe, zoom, slide—rather than free-form GSAP code.[^33_6]
3. **Predict component start/duration, not whole-video timing.** Make caption/B-roll placement a component-level temporal prediction task.[^33_6]
4. **Separate layout QA from motion QA.** An edit can have correct layout but bad motion, or correct motion but bad layout.[^33_9]
5. **Use alpha overlays for source-footage preservation.** Render transparent motion layers over the original speaker/video.[^33_27][^33_15]
6. **Use low-cost previews before final render.** Diagnose failures from previews, then apply localized corrections.[^33_14]
7. **Preserve approved regions during revision.** A caption/B-roll change should not disturb already-approved parts of the edit.[^33_14]
8. **Use required/forbidden information fields.** Enforce factual precision and prevent misleading/off-brand visuals.[^33_28]
9. **Use motion assertions as hard gates.** `appearsBy`, `before`, `staysInFrame`, and `keepsMoving` should block bad motion before delivery.[^33_16]
10. **Evaluate against reference edits with layout/motion metrics.** Compare candidate edits to approved references using both structural and motion-aware similarity.[^33_13][^33_9]

## Updated TOP 5 motion opportunities

1. **Structured motion-grammar learning.** LICA provides the best public supervision for component-level keyframes, easing, duration, and timing.[^33_3][^33_1]
2. **Motion-primitive planners.** GDB’s 32 primitives can constrain LLM-generated motion to reliable, inspectable vocabulary.[^33_6]
3. **Localized revision without regeneration.** PreCoG’s preview-edit/cached-trajectory model could make iteration fast and cheap.[^33_14]
4. **Motion-aware edit similarity.** BVB’s layout/motion split can improve evaluation of whether a candidate edit preserves approved pacing and structure.[^33_13][^33_9]
5. **Accessibility-aware caption motion.** HyperFrames’ WCAG contrast checks can prevent unreadable captions over busy B-roll.[^33_20][^33_29]

<span style="display:none">[^33_30][^33_31][^33_32][^33_33][^33_34][^33_35][^33_36][^33_37][^33_38][^33_39][^33_40][^33_41][^33_42][^33_43][^33_44][^33_45][^33_46][^33_47][^33_48][^33_49]</span>

<div align="center">⁂</div>

[^33_1]: https://arxiv.org/html/2603.16098

[^33_2]: https://huggingface.co/datasets/creative-graphic-design/LICA

[^33_3]: https://huggingface.co/datasets/purvanshi/lica-data

[^33_4]: https://github.com/lica-world

[^33_5]: https://github.com/lica-world/lica-dataset

[^33_6]: https://arxiv.org/html/2604.04192

[^33_7]: https://github.com/lica-world/GDB

[^33_8]: https://github.com/purvanshi/lica-bench

[^33_9]: https://arxiv.org/html/2609.15478v1

[^33_10]: https://arxiv.org/html/2610.03715

[^33_11]: https://infernews.com/blog/bvb-agentic-video-understanding/

[^33_12]: https://mit-cdfg.github.io/Survey-AI-for-3D-modeling-Robotics/

[^33_13]: https://theresanaiforthat.com/company/yunlong10/repository/BVB/

[^33_14]: https://arxiv.org/list/cs/new?skip=300\&show=500

[^33_15]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/agents/director.md

[^33_16]: https://hyperframes.heygen.com/packages/cli

[^33_17]: https://github.com/heygen-com/hyperframes/commit/0c3e244269aae698149214379280377a9f7a2f2b

[^33_18]: https://github.com/heygen-com/hyperframes/issues/1437

[^33_19]: https://hyperframes.heygen.com/guides/rendering

[^33_20]: https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes-cli/references/lint-validate-inspect.md

[^33_21]: https://github.com/kumanday/media-tooling/blob/main/docs/HYPERFRAMES.md

[^33_22]: https://arxiv.deeppaper.ai/papers/2605.18748v1

[^33_23]: https://www.themoonlight.io/en/review/aurora-unified-video-editing-with-a-tool-using-agent

[^33_24]: https://github.com/MendesCorporation/ai-promo-video

[^33_25]: https://github.com/45ck/content-machine/blob/master/skills/motion-design-coder/SKILL.md

[^33_26]: https://github.com/45ck/content-machine/blob/master/skills/short-form-archetype-research/SKILL.md

[^33_27]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/agents/builder.md

[^33_28]: https://github.com/nutllwhy/hyperframes-motion-library

[^33_29]: https://hyperframes.heygen.com/guides/export-and-share

[^33_30]: https://arxiv.org/html/2610.13174v1

[^33_31]: https://arxiv.org/html/2609.11638

[^33_32]: https://arxiv.org/html/2604.16272v2

[^33_33]: https://arxiv.org/html/2601.18340v2

[^33_34]: https://arxiv.org/html/2604.04192v2

[^33_35]: https://arxiv.org/html/2607.22241v2

[^33_36]: https://github.com/vincenzo-afk/Developer-OS/blob/main/videos/developer-os-showcase/index.motion.json

[^33_37]: https://arxiv.org/list/cs.CV/recent?skip=68\&show=50

[^33_38]: https://arxiv.org/audio/2610.13174

[^33_39]: https://github.com/longxiang-ai/awesome-video-diffusions/blob/main/README.md

[^33_40]: https://github.com/longxiang-ai/awesome-video-diffusions

[^33_41]: https://www.linkedin.com/posts/purvanshi-mehta_graphic-design-benchmark-gdb-is-now-on-activity-7450549148715491329-aKhk

[^33_42]: https://lica.world/blog/gdb-real-world-benchmark-for-graphic-design

[^33_43]: https://huggingface.co/datasets/lica-world/lica-dataset

[^33_44]: https://arxiv.org/html/2610.04432v2

[^33_45]: https://github.com/lyricists/PRECOG

[^33_46]: https://arxiv.org/html/2610.12963

[^33_47]: https://github.com/youyoumaixiang10/opennote/blob/main/.agents/skills/hyperframes-cli/references/lint-validate-inspect.md

[^33_48]: https://github.com/heygen-com/hyperframes/blob/main/docs/packages/cli.mdx

[^33_49]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/SKILL.md


---

# Motion Deep-Dive: `content-machine` Has the Most Complete Motion Artifact Contract

The strongest new motion discovery is **`content-machine`’s `motion-design-coder`**: it requires a motion brief **before code**, then produces a full chain of inspectable artifacts—`motion-brief`, token map, Remotion/SVG/HTML-CSS motion plans, code review, frame samples, smoothness report, safe-zone report, performance-risk report, and review bundle. This is the most complete public motion-production contract found for IDEOGEN.[^34_1][^34_2]

## `content-machine`: plan-before-code motion system

**PUBLIC FACT**

- `content-machine` is a CLI-first short-form video generator for TikTok, Reels, and Shorts.[^34_2][^34_1]
- Its `motion-design-coder` skill generates or improves SVG, HTML, CSS, React, and Remotion animations with the stated goal that motion is:
    - frame-driven
    - smooth
    - readable
    - performant
    - safe for captions/platform chrome.[^34_1]
- It mandates that every moving element has:
    - a beat
    - timing window
    - purpose
    - safe-zone check
    - review frame.[^34_1]
- Its motion brief specifies:
    - duration and fps
    - beat frames
    - moving elements
    - entry, hold, and exit motion
    - caption and platform safe zones
    - blocked effects
    - review frames.[^34_1]
- Artifact targets include:
    - `motion-brief.v1.json`
    - `motion-token-map.v1.json`
    - `remotion-motion-plan.v1.json`
    - `svg-motion-plan.v1.json`
    - `html-css-motion-plan.v1.json`
    - `motion-code-review.v1.json`
    - `motion-frame-samples.v1.json`
    - `motion-smoothness-report.v1.json`
    - `animation-safe-zone-report.v1.json`
    - `render-performance-risk.v1.json`
    - `motion-review-bundle.v1.json`.[^34_2][^34_1]
- The archetype-research workflow explicitly recommends `motion-design-coder` for agent-generated SVG, HTML, CSS, and Remotion animation.[^34_2]

**LIKELY INFERENCE**

- This is the best public blueprint for IDEOGEN’s **motion artifact pipeline**.
- Its separation of brief, plan, code review, frame samples, smoothness, safe zones, and performance risk prevents “one giant render prompt.”
- “Blocked effects” is a valuable brand-safety mechanism: IDEOGEN can forbid flashy, low-legibility, or off-brand motion.
- Frame samples plus smoothness reporting can catch dead frames, stutter, and unreadable transitions before final delivery.

**UNKNOWN**

- License and whether artifacts can be reused directly.
- Exact schemas and validation rules.
- Whether it supports transcript-driven B-roll placement or speaker-aware caption constraints.

**RECOMMENDATION: ADOPT the artifact contract; STUDY schemas/license.**[^34_2][^34_1]

## `ai-promo-video`: motion review packs

**PUBLIC FACT**

- `ai-promo-video` is an open-source, headless production system for promotional videos, including scripts, visuals, editing, and final export.[^34_3]
- Its visual QA tools include `probe_video`, `extract_review_frames`, `create_visual_review_pack`, and `read_visual_files`.[^34_3]
- Advanced review packs can consume a generated `motion-plan.json`, run source/motion lint, capture declared settle moments, measure focal-motion continuity, and produce exact annotated frames for registered overflow, collision, and centering candidates through a render-only `review.tsx` overlay.[^34_3]

**LIKELY INFERENCE**

- This is a strong model for IDEOGEN’s **post-render visual QA**.
- “Declared settle moments” can verify that a visual rests long enough to be read.
- “Focal-motion continuity” can detect visual chaos, competing focal points, and abrupt attention shifts.
- Annotated overflow/collision/centering frames make failures directly actionable for repair.

**UNKNOWN**

- License and implementation maturity.
- Whether it can evaluate real source footage rather than generated promo visuals.
- Whether it can verify caption timing or B-roll relevance.

**RECOMMENDATION: ADOPT review-pack pattern; STUDY implementation/license.**[^34_3]

## Aurora: ambiguity-resolving edit plans

**PUBLIC FACT**

- Aurora is a NeurIPS 2026 agentic video-editing framework.[^34_4]
- Given a source video and natural-language request, a tool-using VLM agent:
    - rewrites the request into an editor-facing instruction
    - decides edit type
    - optionally retrieves a reference image from the web
    - optionally grounds a target object with a mask.[^34_4]
- Its structured plan has four fields:
    - rewritten instruction
    - task label
    - optional image-search query
    - optional mask phrase.[^34_5]
- It uses web image retrieval for external concepts such as IPs, celebrities, landmarks, brands, and logos.[^34_4]
- It uses GroundingDINO + SAM for object masks and localized edits.[^34_5][^34_4]
- It supports source-conditioned, video-to-video, and reference-conditioned editing.[^34_4]
- Its VLM agent is trained with SFT and plan-level DPO using 1.8K chosen/rejected preference pairs across five boundary cases.[^34_5]
- On AgentEdit-Bench, Aurora with its VLM agent scores 87.9 versus 74.7 for the same video DiT without the agent.[^34_5]
- Code is available at `yeates/Aurora`.[^34_4]

**LIKELY INFERENCE**

- Aurora’s four-field plan is a strong pattern for IDEOGEN’s user-intent resolver: vague requests such as “make this more engaging” should become a structured edit instruction, edit type, reference query, and target mask.
- Reference retrieval is especially useful for brand/product/IP visuals.
- Mask grounding can localize edits to a speaker, product, screen region, or background.
- Plan-level DPO is a strong training pattern: IDEOGEN can learn from preferred versus rejected edit plans, not only final videos.

**UNKNOWN**

- License and whether the model/checkpoint is commercially usable.
- Whether it handles timeline/caption/B-roll editing or only diffusion-style visual edits.
- Whether its reference retrieval can be made license-safe.

**RECOMMENDATION: ADOPT plan/DPO pattern; STUDY license and applicability.**[^34_5][^34_4]

## `claude-motion-design`: beat-map and still-first QA

**PUBLIC FACT**

- `claude-motion-design` creates motion-design videos using HTML, Playwright, and FFmpeg, with no After Effects or Remotion license.[^34_6]
- It builds a `BEATMAP.md` mapping BPM to beat length, placing every scene on a beat, and aligning the music drop with the key visual moment.[^34_6]
- It requires that nothing remains still for more than one second.[^34_6]
- It requires four stills—or one frame per beat—to be reviewed and fixed before full render.[^34_6]
- After full render, it scores:
    - hook in first two seconds
    - readability at 360 px
    - motion quality, including springs and no dead frames
    - variety every 2–4 seconds
    - composition
    - brand/data accuracy
    - sound sync.[^34_6]
- It hunts for specific defects:
    - text overlap during swaps
    - linear movement
    - corner labels/frame borders
    - centered title on gradient
    - blurry scaled text
    - dead beat
    - loop stutter.[^34_6]

**LIKELY INFERENCE**

- Its still-first workflow is a cheap, high-value QA pattern: inspect keyframes before spending render compute.
- Its 360 px readability check is directly relevant to mobile Shorts.
- Its defect checklist is a strong starting point for IDEOGEN’s visual Critic.

**UNKNOWN**

- License and production readiness.
- Whether it supports source-footage editing.
- Whether its music/beat alignment is automated or manual.

**RECOMMENDATION: ADOPT still-first QA and 360 px readability gate.**[^34_6]

## LottieFiles motion principles

**PUBLIC FACT**

- LottieFiles’ motion-design skill provides universal principles for AI agents covering timing, easing, choreography, and Disney animation principles adapted for UI.[^34_7]
- Its core rule is **Enter > Exit**: entrances should be 30–50% longer than exits because users care about what appears.[^34_7]

**LIKELY INFERENCE**

- This is a simple, useful default for IDEOGEN: make entrances readable and exits quick.
- It complements HyperFrames’ rule that exit should be roughly 75% of entry.[^34_8]
- A brand can override the default, but the system should have an explicit baseline.

**UNKNOWN**

- Full license and whether all rules are suitable for short-form social video.
- Whether it includes platform-specific safe zones or caption constraints.

**RECOMMENDATION: ADOPT as a default motion rule.**[^34_7]

## Updated motion architecture

```text
User intent
  → rewritten instruction
  → edit type
  → reference query
  → target mask

Beat map
  → BPM / beat length
  → scene beats
  → music drop
  → key visual moment

Motion brief
  ├── duration / fps
  ├── beat frames
  ├── moving elements
  ├── entry / hold / exit
  ├── caption + platform safe zones
  ├── blocked effects
  └── review frames

Motion plan
  ├── Remotion / SVG / HTML-CSS plan
  ├── motion token map
  └── component timing

Render
  ├── alpha-overlay
  └── composite over source footage

Review
  ├── still-first frame QA
  ├── motion lint
  ├── settle moments
  ├── focal-motion continuity
  ├── overflow / collision / centering
  ├── smoothness
  ├── safe zones
  └── performance risk

Delivery
  ├── PASS / BLOCK
  ├── annotated findings
  └── repair instructions
```

This combines `content-machine`’s artifact chain, `ai-promo-video`’s review packs, Aurora’s intent resolution, `claude-motion-design`’s beat map/still QA, and HyperFrames’ motion assertions.[^34_9][^34_1][^34_3][^34_4][^34_6]

## Updated TOP 10 motion tools/resources

1. **`content-machine` motion-design-coder** — most complete motion artifact chain: brief, plans, review, frames, smoothness, safe zones, performance.[^34_1][^34_2]
2. **HyperFrames motion-graphics skill** — `shot-plan.json`, asset needs, envelope, beats, alpha-overlay.[^34_10][^34_11]
3. **HyperFrames `motion.json` assertions** — `appearsBy`, `before`, `staysInFrame`, `keepsMoving`.[^34_12][^34_9]
4. **HyperFrames `check`** — runtime, layout, motion, media, contrast, snapshots, transition checks.[^34_13][^34_14][^34_15]
5. **`ai-promo-video` review packs** — motion lint, settle moments, focal-motion continuity, annotated overflow/collision/centering frames.[^34_3]
6. **Aurora** — tool-using VLM planner; rewritten instruction, task label, reference query, mask; plan-level DPO.[^34_4][^34_5]
7. **LICA dataset** — component keyframes, easing, durations, offsets; CC BY 4.0.[^34_16][^34_17][^34_18]
8. **GraphicDesignBench / lica-bench** — 49 design tasks; 32 motion primitives; motion timing/trajectory generation.[^34_19][^34_20][^34_21]
9. **`claude-motion-design`** — beat map, still-first QA, 360 px readability, defect checklist.[^34_6]
10. **LottieFiles motion-design skill** — timing, easing, choreography, Enter > Exit principle.[^34_7]

## Updated TOP 10 IDEOGEN motion ideas

1. **Require a motion brief before any render code.** Every moving element needs beat, timing window, purpose, safe-zone check, and review frame.[^34_1]
2. **Create a full motion artifact bundle.** Store brief, token map, renderer-specific plan, code review, frame samples, smoothness, safe zones, performance risk, and final review bundle.[^34_2][^34_1]
3. **Use “blocked effects” for brand safety.** Forbid low-legibility, flashy, or off-brand motion per brand/niche.[^34_1]
4. **Use still-first QA.** Review one frame per beat before full render.[^34_6]
5. **Enforce 360 px readability.** Captions and key text must remain readable at mobile scale.[^34_6]
6. **Check settle moments.** Important visuals must remain stable long enough to be understood.[^34_3]
7. **Measure focal-motion continuity.** Prevent competing focal points, visual chaos, and abrupt attention shifts.[^34_3]
8. **Resolve vague requests into structured edit plans.** Convert “make it engaging” into instruction, edit type, reference query, and target mask.[^34_5][^34_4]
9. **Train on preferred/rejected motion plans.** Use plan-level DPO to improve caption/B-roll/layout decisions.[^34_5]
10. **Use Enter > Exit as a default.** Make entrances 30–50% longer than exits, with brand overrides allowed.[^34_7]

## Updated TOP 5 motion opportunities

1. **Motion artifact bundles.** `content-machine` provides the strongest public blueprint for inspectable, repairable motion production.[^34_2][^34_1]
2. **Focal-motion continuity QA.** `ai-promo-video`’s settle and continuity checks address a major short-form failure: visual noise rather than clear attention.[^34_3]
3. **Plan-level preference learning.** Aurora shows that training on preferred/rejected edit plans can materially improve agent decisions.[^34_5]
4. **Mobile-first readability QA.** `claude-motion-design`’s 360 px check is a simple but high-impact gate for Shorts.[^34_6]
5. **Structured motion grammar.** LICA/GDB provide component-level motion supervision and controlled primitives for training/evaluation.[^34_16][^34_19]

<span style="display:none">[^34_22][^34_23][^34_24][^34_25][^34_26][^34_27][^34_28][^34_29][^34_30][^34_31][^34_32][^34_33][^34_34][^34_35][^34_36][^34_37][^34_38][^34_39]</span>

<div align="center">⁂</div>

[^34_1]: https://github.com/45ck/content-machine/blob/master/skills/motion-design-coder/SKILL.md

[^34_2]: https://github.com/45ck/content-machine/blob/master/skills/short-form-archetype-research/SKILL.md

[^34_3]: https://github.com/MendesCorporation/ai-promo-video

[^34_4]: https://github.com/yeates/Aurora

[^34_5]: https://www.themoonlight.io/en/review/aurora-unified-video-editing-with-a-tool-using-agent

[^34_6]: https://github.com/howseen-ai/claude-motion-design/blob/main/skill/motion-design/SKILL.md

[^34_7]: https://github.com/LottieFiles/motion-design-skill/blob/main/skills/motion-design/SKILL.md

[^34_8]: https://github.com/heygen-com/hyperframes/blob/main/.claude/skills/motion-doctrine/SKILL.md

[^34_9]: https://hyperframes.heygen.com/packages/cli

[^34_10]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/agents/director.md

[^34_11]: https://github.com/heygen-com/hyperframes/commit/0c3e244269aae698149214379280377a9f7a2f2b

[^34_12]: https://github.com/heygen-com/hyperframes/issues/1437

[^34_13]: https://hyperframes.heygen.com/guides/rendering

[^34_14]: https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes-cli/references/lint-validate-inspect.md

[^34_15]: https://github.com/kumanday/media-tooling/blob/main/docs/HYPERFRAMES.md

[^34_16]: https://arxiv.org/html/2603.16098

[^34_17]: https://huggingface.co/datasets/creative-graphic-design/LICA

[^34_18]: https://huggingface.co/datasets/purvanshi/lica-data

[^34_19]: https://arxiv.org/html/2604.04192

[^34_20]: https://github.com/lica-world/GDB

[^34_21]: https://github.com/purvanshi/lica-bench

[^34_22]: https://github.com/YinmingHuang/Awesome-agentic-visual-generation-model

[^34_23]: https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/brand-promo-video-generator/SKILL.md

[^34_24]: https://github.com/Arvo-AI/aurora

[^34_25]: https://github.com/Damrl-lab/Aurora

[^34_26]: https://github.com/hideaway007/2d-comic-video-workflow

[^34_27]: https://github.com/GuangzhiSu/ParaFrame

[^34_28]: https://github.com/wenhaochai/aurora

[^34_29]: https://github.com/b1rdmania/motion-design

[^34_30]: https://www.alphaxiv.org/abs/2605.18748

[^34_31]: https://skillmd.com/skills/gabrielmoreira/motion-frames

[^34_32]: https://github.com/mblode/agent-skills/blob/main/skills/ui-animation/SKILL.md

[^34_33]: https://github.com/OpaceDigitalAgency/ai-ui-ux-motion-engine/blob/main/skills/ai-ui-ux-motion-engine/SKILL.md

[^34_34]: https://open-design.ai/skills/design-motion-principles/

[^34_35]: https://github.com/olbboy/motion-site-builder/blob/main/skills/review-motion/SKILL.md

[^34_36]: https://github.com/red-fly/awesome-video-agent/blob/main/README.en.md

[^34_37]: https://github.com/McGill-NLP/AURORA

[^34_38]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/README.md

[^34_39]: https://arxiv.org/html/2407.03471


---

# Motion Deep-Dive: `claude-motion` Is the Best “Taste + Self-Review + Sound” System

The strongest new motion discovery is **`whaleyxbt/claude-motion`**: a MIT-licensed motion toolkit that explicitly teaches agents *taste*, forces a frame-based self-review loop, and includes a license-free procedural sound engine with a cue sheet and −14 LUFS mastering. It is the best public blueprint for IDEOGEN’s **motion craft, QA, and audio-motion alignment** layer.[^35_1]

## `claude-motion`: taste, frames, and sound

**PUBLIC FACT**

- `claude-motion` is a motion-design toolkit for coding agents; it says Remotion skills teach the API, while this toolkit teaches taste, self-checking, and sound.[^35_1]
- Its self-review loop renders a draft and produces a contact sheet with **one timestamped frame per beat**.[^35_1]
- The agent checks frames against:
    - collisions
    - clipping
    - holds
    - safe area
    - phone readability.[^35_1]
- It fixes issues before declaring completion.[^35_1]
- Its sound engine is pure Python standard library, with no samples or licenses.[^35_1]
- It generates typing, clicks, pops, whooshes, risers, chimes, impacts, textures, and pads.[^35_1]
- Its mixer places sounds on the same timeline as the picture; mastering targets −14 LUFS.[^35_1]
- The agent writes one cue sheet per video and can add generators when needed.[^35_1]
- Its `web-sims` skill enforces one focal point per frame, no blown-out bloom, and readable text.[^35_2]
- Code in the repository is MIT; Remotion itself has a separate license, free for individuals/small teams but requiring a company license above a threshold.[^35_3][^35_1]

**LIKELY INFERENCE**

- This is the strongest public pattern for IDEOGEN’s **craft critic**: not only “did it render?” but “does it look intentional?”
- One timestamped frame per beat is a cheap, explainable QA artifact users can inspect.
- A shared picture/sound timeline can make SFX reinforce captions, cuts, B-roll reveals, and proof moments.
- Procedural sound avoids music-license risk, though it may sound less premium than licensed music.

**UNKNOWN**

- Whether the toolkit supports source-footage editing or only generated motion graphics.
- Whether its contact-sheet checks are automated, LLM-judged, or manual.
- Whether its sound engine quality is sufficient for commercial social content.
- Exact Remotion company-license threshold and IDEOGEN’s applicable tier.

**RECOMMENDATION: ADOPT frame-per-beat contact sheets and shared audio/video cue sheets; STUDY implementation/license.**[^35_2][^35_3][^35_1]

## `qiaomu-cut-skill`: governed brief and reproducible render

**PUBLIC FACT**

- `qiaomu-cut-skill` is an agent-native video director for material governance, bilingual captions, brand packaging, and reproducible rendering.[^35_4][^35_5]
- Its motion command creates a six-section `motion-brief.json`:
    - `inputs`
    - `direction`
    - `structure`
    - `build`
    - `gotchas`
    - `start`.[^35_5][^35_4]
- It creates pure-time starting scenes and a motion kit.[^35_4]
- It offers seven motion styles.[^35_4]
- Its broader flow converts a one-line request into a `QiaoCut IR` specifying audience, duration, aspect ratio, platform, style, material source, and deliverables.[^35_6]
- It supports `ask` mode when users provide real material or client footage, requesting assets before proceeding; `autopilot` handles one-line requests.[^35_4]
- It emphasizes governed sourcing and verifiable rendering.[^35_5][^35_4]

**LIKELY INFERENCE**

- `gotchas` is a particularly valuable field: it can store known failure modes, brand restrictions, platform pitfalls, and user constraints.
- “Pure-time starting scenes” suggests deterministic, timeline-driven motion rather than ad hoc animation.
- Its governed-sourcing approach aligns with IDEOGEN’s need to distinguish user-owned, licensed, generated, and web-reference assets.

**UNKNOWN**

- License and exact schemas.
- Whether its bilingual caption workflow supports word-level timing.
- Whether its reproducible rendering includes content hashes or render receipts.

**RECOMMENDATION: ADOPT six-section brief and `gotchas`; STUDY schemas/license.**[^35_6][^35_5][^35_4]

## `motion-reel`: cue-level frame review

**PUBLIC FACT**

- `DeanSPN/motion-reel` is a Claude Code skill for music-synced Remotion reels.[^35_7]
- It performs song analysis, creates a unique art direction, and performs frame-level review.[^35_7]
- Its review stage uses contact sheets and frame-by-frame strips around every cue, checked against the treatment for:
    - legibility
    - collisions
    - sync.[^35_7]
- It verifies web deliverables.[^35_7]

**LIKELY INFERENCE**

- “Frame strips around every cue” is stronger than checking only one frame per beat: it can catch transition glitches, caption swaps, and motion discontinuities.
- Checking against the treatment prevents technically valid but off-brief motion.
- This is a good complement to HyperFrames’ motion assertions.

**UNKNOWN**

- License and implementation maturity.
- Whether it supports source-footage/B-roll workflows.
- Whether cue detection is automatic or manually specified.

**RECOMMENDATION: ADOPT cue-level frame strips for transitions and high-risk moments.**[^35_7]

## `hyperframes-motion-library`: narration-bound motion plans

**PUBLIC FACT**

- `nutllwhy/hyperframes-motion-library` upgrades `motion-plan.json` to V1.1.[^35_8]
- Every task adds:
    - original narration
    - expression purpose
    - visual mode
    - required information
    - forbidden information.[^35_8]
- The repository is a HyperFrames motion library.[^35_8]

**LIKELY INFERENCE**

- This is the best minimal schema for IDEOGEN’s **narration-bound motion beat**.
- “Required/forbidden information” can enforce factual precision and prevent misleading/off-brand visuals.
- “Expression purpose” connects motion to rhetoric: proof, contrast, emphasis, transition, CTA, etc.
- This schema is simpler than `content-machine`’s full artifact chain, making it a good starting point for IDEOGEN’s database model.

**UNKNOWN**

- License and exact V1.1 schema.
- Whether it includes timestamps, B-roll provenance, or QA fields.
- Whether it is actively maintained.

**RECOMMENDATION: ADOPT as the minimal per-beat motion schema.**[^35_8]

## Remotion motion graphics: rhythm rule

**PUBLIC FACT**

- A Remotion Motion Graphics skill documents a scene rhythm of:
    - HIT
    - hold for 15–20 still frames
    - build
    - HIT.[^35_9]
- It requires that something move in the first 15 frames.[^35_9]
- The skill itself is MIT licensed, but Remotion has its own license for larger companies.[^35_10][^35_9]
- Remotion is React-based programmatic video creation.[^35_11][^35_3]

**LIKELY INFERENCE**

- “Something must move in the first 15 frames” is a strong hook gate for Shorts.
- The HIT → hold → build → HIT rhythm is a useful default pacing pattern, but should be brand/niche-conditioned.
- The 15–20 frame hold gives viewers time to read a key visual before the next build.

**UNKNOWN**

- Whether these numbers generalize across vertical/horizontal formats.
- Whether they are empirically validated.
- Whether they conflict with HyperFrames’ “nothing static for more than 2 seconds” rule.[^35_12]

**RECOMMENDATION: ADOPT first-15-frames motion gate; treat rhythm as a default preset.**[^35_12][^35_9]

## Updated motion architecture

```text
User request
  → QiaoCut-style IR
  → audience / duration / aspect / platform / style / sources / deliverables

Narration beat
  → original narration
  → expression purpose
  → visual mode
  → required information
  → forbidden information

Motion brief
  ├── inputs
  ├── direction
  ├── structure
  ├── build
  ├── gotchas
  └── start

Picture plan
  ├── beat frames
  ├── entry / hold / exit
  ├── focal point
  ├── safe zones
  └── blocked effects

Sound plan
  ├── cue sheet
  ├── SFX generator
  ├── picture-aligned timestamp
  └── -14 LUFS target

Render
  ├── alpha-overlay
  └── composite over source footage

Review
  ├── one frame per beat
  ├── frame strips around cues
  ├── collisions / clipping / holds
  ├── safe area / phone readability
  ├── legibility / sync
  └── treatment compliance

Delivery
  ├── PASS / BLOCK
  ├── contact sheet
  ├── cue sheet
  └── repair instructions
```

This combines `claude-motion`’s taste/QA/sound system, `qiaomu-cut-skill`’s governed brief, `hyperframes-motion-library`’s narration-bound plan, `motion-reel`’s cue-level review, and HyperFrames’ motion assertions.[^35_12][^35_4][^35_8][^35_7][^35_1]

## Updated TOP 10 motion tools/resources

1. **`claude-motion`** — taste, frame-per-beat contact sheets, collision/clipping/safe-area/phone-readability checks, procedural sound engine, cue sheets, −14 LUFS mastering; MIT.[^35_2][^35_1]
2. **`content-machine` motion-design-coder** — full motion artifact chain: brief, token map, plans, code review, frames, smoothness, safe zones, performance.[^35_13][^35_14]
3. **HyperFrames motion-graphics skill** — `shot-plan.json`, asset needs, envelope, beats, alpha-overlay.[^35_15][^35_16]
4. **HyperFrames `motion.json` assertions** — `appearsBy`, `before`, `staysInFrame`, `keepsMoving`.[^35_17][^35_12]
5. **HyperFrames `check`** — runtime, layout, motion, media, contrast, snapshots, transition checks.[^35_18][^35_19][^35_20]
6. **`qiaomu-cut-skill`** — governed six-section motion brief, motion kit, seven styles, reproducible rendering.[^35_5][^35_6][^35_4]
7. **`motion-reel`** — song analysis, unique art direction, contact sheets, cue-level frame strips, legibility/collision/sync review.[^35_7]
8. **`ai-promo-video` review packs** — motion lint, settle moments, focal-motion continuity, annotated overflow/collision/centering frames.[^35_21]
9. **`hyperframes-motion-library`** — V1.1 narration-bound motion plans with expression purpose, visual mode, required/forbidden information.[^35_8]
10. **Remotion Motion Graphics skill** — HIT → hold → build → HIT rhythm; something must move in first 15 frames; MIT skill but Remotion has separate license.[^35_10][^35_9]

## Updated TOP 10 IDEOGEN motion ideas

1. **Create a `MotionBeat` with narration binding.** Store original narration, expression purpose, visual mode, required information, and forbidden information.[^35_8]
2. **Create a six-section motion brief.** Use `inputs`, `direction`, `structure`, `build`, `gotchas`, and `start`.[^35_5][^35_4]
3. **Use `gotchas` as a brand/platform memory.** Persist known pitfalls, prohibited effects, and user constraints.[^35_4][^35_5]
4. **Render one contact-sheet frame per beat.** Give users and Critic agents an inspectable visual receipt.[^35_1]
5. **Render frame strips around high-risk cues.** Check transitions, caption swaps, music hits, and B-roll reveals for glitches.[^35_7]
6. **Enforce one focal point per frame.** Prevent competing captions, B-roll, graphics, and speaker attention.[^35_2]
7. **Check phone readability explicitly.** Verify text legibility at mobile scale, not only desktop resolution.[^35_1]
8. **Use a shared picture/sound timeline.** Place SFX on the same timestamps as visual beats and cuts.[^35_1]
9. **Use procedural SFX to reduce licensing risk.** Generate whooshes, pops, risers, impacts, and textures from code; retain licensed music as an optional premium path.[^35_1]
10. **Enforce “something moves in the first 15 frames.”** Make early visual momentum a hard Shorts gate.[^35_9]

## Updated TOP 5 motion opportunities

1. **Craft-aware motion QA.** `claude-motion` shows how to combine taste rules, frame review, and sound alignment into an agent workflow.[^35_2][^35_1]
2. **Narration-bound motion planning.** `hyperframes-motion-library` provides a compact schema for tying motion to speech, purpose, and information constraints.[^35_8]
3. **Governed briefs with `gotchas`.** `qiaomu-cut-skill` offers a practical way to encode brand, platform, and production constraints.[^35_5][^35_4]
4. **Cue-level transition QA.** `motion-reel`’s frame strips around cues can catch failures that single-frame checks miss.[^35_7]
5. **Audio-motion co-planning.** `claude-motion`’s cue-sheet/sound-engine model can make SFX part of the edit plan rather than an afterthought.[^35_1]

<span style="display:none">[^35_22][^35_23][^35_24][^35_25][^35_26][^35_27][^35_28][^35_29][^35_30][^35_31][^35_32][^35_33][^35_34][^35_35][^35_36][^35_37][^35_38][^35_39][^35_40][^35_41]</span>

<div align="center">⁂</div>

[^35_1]: https://github.com/whaleyxbt/claude-motion/blob/main/README.md

[^35_2]: https://github.com/whaleyxbt/claude-motion/blob/main/.claude/skills/web-sims/SKILL.md

[^35_3]: https://github.com/remotion-dev/remotion

[^35_4]: https://github.com/joeseesun/qiaomu-cut-skill/blob/main/SKILL.md

[^35_5]: https://github.com/joeseesun/qiaomu-cut-skill

[^35_6]: https://skillsf.com/skills/joeseesun/qiaomu-cut-skill

[^35_7]: https://github.com/DeanSPN/motion-reel

[^35_8]: https://github.com/nutllwhy/hyperframes-motion-library

[^35_9]: https://motionsites.org/skills/remotion/remotion-motion-graphics

[^35_10]: https://registry.metahub.ai/skills/remotion

[^35_11]: https://docs.claudekit.cc/docs/engineer/skills/remotion

[^35_12]: https://hyperframes.heygen.com/packages/cli

[^35_13]: https://github.com/45ck/content-machine/blob/master/skills/motion-design-coder/SKILL.md

[^35_14]: https://github.com/45ck/content-machine/blob/master/skills/short-form-archetype-research/SKILL.md

[^35_15]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/agents/director.md

[^35_16]: https://github.com/heygen-com/hyperframes/commit/0c3e244269aae698149214379280377a9f7a2f2b

[^35_17]: https://github.com/heygen-com/hyperframes/issues/1437

[^35_18]: https://hyperframes.heygen.com/guides/rendering

[^35_19]: https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes-cli/references/lint-validate-inspect.md

[^35_20]: https://github.com/kumanday/media-tooling/blob/main/docs/HYPERFRAMES.md

[^35_21]: https://github.com/MendesCorporation/ai-promo-video

[^35_22]: https://github.com/KivalEvan/BeatSaber-JSMap/blob/main/BEATMAP.md

[^35_23]: https://github.com/SamyBoussouf/claude-motion-design

[^35_24]: https://github.com/MedusaSH/MOTION-DISIGN

[^35_25]: https://github.com/howseen-ai/claude-motion-design/blob/main/README.md

[^35_26]: https://github.com/JulianVolodia/claudestory_claude-motion-design

[^35_27]: https://github.com/whaleyxbt/claude-motion

[^35_28]: https://github.com/JulianVolodia/claudestory_claude-motion

[^35_29]: https://github.com/Barty-Bart/motion-graphics/blob/main/skills/motion-broll/SKILL.md

[^35_30]: https://github.com/remotion-dev/skills

[^35_31]: https://docs.claudekit.cc/docs/marketing/skills/remotion

[^35_32]: https://motion.dev/docs/quick-start

[^35_33]: https://github.com/nateherkai/hyperframes-student-kit/blob/HEAD/.claude/skills/motion-showreel/SKILL.md

[^35_34]: https://github.com/Boriwatopal/agent-skill-remotion-motion-graphics

[^35_35]: https://x.com/0xwhrrari/article/2105643919119696297

[^35_36]: https://github.com/howseen-ai/claude-motion-design/blob/main/skill/motion-design/SKILL.md

[^35_37]: https://github.com/zhuyansen/awesome-claude-video-skills

[^35_38]: https://github.com/haidrrrry/claude-remotion-skill/blob/main/README.md

[^35_39]: https://github.com/haidrrrry/claude-remotion-skill

[^35_40]: https://github.com/digitalsamba/claude-code-video-toolkit/blob/main/CLAUDE.md

[^35_41]: https://github.com/tentenco/awesome-video-agent-skills


---

# Motion Deep-Dive: `qiaomu-product-video` Has the Best “Direction Before Motion” Contract

The strongest new motion discovery is **`joeseesun/qiaomu-product-video`**: before writing code, it requires a `DIRECTION.md` containing three directions plus one rule-breaking direction, a “because the product has X, use Y” rationale, a forbidden list, and a second-by-second shot table. This is the best public pattern found for preventing generic, template-like motion.[^36_1]

## `qiaomu-product-video`: direction-first motion

**PUBLIC FACT**

- `qiaomu-product-video` turns a real repository into a launch-ready product film, including main film, vertical version, loop version, music/SFX, and review.[^36_1]
- Before code, it writes `DIRECTION.md` with:
    - three directions plus one rule-breaking direction
    - “because the product has X, use Y” rationale
    - forbidden list
    - second-by-second shot table.[^36_1]
- Its rendering starter is `plan.json`-driven, with every frame determined by time, Playwright frame-by-frame MP4 export, and optional sub-frame motion blur.[^36_1]
- Its `check_plan.py --final` reports missing scope or `DIRECTION` fields before shot construction.[^36_1]
- Its `sfx_landmarks.py` measures sound onset/peak and recalculates cues as `cue.at = shot.start + action.at - syncOffset`; it reports cue/action deviation in frames.[^36_1]

**LIKELY INFERENCE**

- “Because the product has X, use Y” is an excellent anti-generic rule: motion must be justified by product/source features, not chosen from a preset.
- The forbidden list can encode brand, platform, accessibility, and visual-slop constraints.
- Second-by-second shot tables make motion plans auditable and repairable.
- Frame-level cue/action deviation is a concrete SFX-sync metric.

**UNKNOWN**

- License and exact `DIRECTION.md`/`plan.json` schemas.
- Whether the approach supports talking-head/source-footage editing or only generated product films.
- Whether its SFX cue alignment works with variable speech timing.

**RECOMMENDATION: ADOPT direction-first brief, forbidden list, second-by-second shot table, and cue/action deviation checks.**[^36_1]

## `claude-motion-kit`: voice-aware sound ducking

**PUBLIC FACT**

- `claude-motion-kit` ducks effects by up to 7 dB under voice and loudness-normalizes the mix to −14 LUFS.[^36_2]
- `claude-motion`’s simulator supports a `--lufs` argument; its example uses −24 LUFS for a non-voice simulation.[^36_3]
- Other motion-video skills commonly specify:
    - music/SFX 4–6 dB under speech
    - 1920×1080 at 30 fps
    - EBU R128 around −14 LUFS.[^36_4][^36_5]
- One motion-graphics skill specifies risers, impacts, and whooshes synced to frame, ducked under voice, with −14 LUFS and −1.5 dBTP.[^36_6]
- `claude-video-kit` uses −14 LUFS and −1.5 dBTP for voice post-processing.[^36_7]

**LIKELY INFERENCE**

- IDEOGEN should treat **voice ducking** as a first-class motion-audio rule: SFX and music must never mask speech.
- −14 LUFS is a sensible default for social delivery, but platform normalization and loudness range should be verified per destination.
- Frame-synced SFX can reinforce visual beats, but must be constrained so it does not distract from the speaker.

**UNKNOWN**

- Whether −14 LUFS is optimal for every platform and content type.
- Whether 7 dB ducking is too aggressive for dense speech.
- Whether these skills’ audio implementations are production-grade.

**RECOMMENDATION: ADOPT voice-aware ducking and loudness gates; tune thresholds per platform.**[^36_2][^36_4][^36_6]

## `motion-designer`: real UI, beat timing, frame QA

**PUBLIC FACT**

- `kaventro/motion-designer` creates launch films and short videos from code: titles, kinetic type, explainers, data videos, music videos, and graphics over footage.[^36_8][^36_9]
- It rebuilds an app’s real interface in HTML, places it in an iPhone or laptop window, times every move to music, checks the film frame by frame, and renders video.[^36_9]
- The skill, templates, and example-film code are MIT licensed.[^36_9]
- Example music uses Mixkit, CC BY 4.0, original ACE-Step tracks, or code-synthesized score.[^36_9]

**LIKELY INFERENCE**

- This is a strong model for product-demo motion: rebuild the actual UI rather than using generic mockups.
- “Graphics over footage” is directly relevant to IDEOGEN’s overlay workflow.
- Frame-by-frame checking plus music timing can catch sync and pacing failures.

**UNKNOWN**

- Whether its UI-reconstruction workflow works from screenshots, screen recordings, or code repositories.
- Whether it supports brand palettes and component-level motion plans.
- Whether its frame QA is automated or agent-reviewed.

**RECOMMENDATION: ADOPT real-UI reconstruction and frame-by-frame music timing for product demos.**[^36_8][^36_9]

## `motion-video-kit`: audience-matched audio

**PUBLIC FACT**

- `echris6/motion-video-kit` specifies audio rules including:
    - matching music to the buyer’s customer
    - sparse, clean sound effects
    - mix targets.[^36_10]
- A related `motion-video-skill` specifies music/SFX 4–6 dB under speech, 1080p at 30 fps, and EBU R128 around −14 LUFS.[^36_5]

**LIKELY INFERENCE**

- “Match music to the buyer’s customer” is a useful personalization rule: audio should reflect audience/niche, not merely the creator’s preference.
- “Sparse, clean sound effects” is a strong anti-noise rule for Shorts.
- IDEOGEN should store audience/niche audio preferences separately from global defaults.

**UNKNOWN**

- License and exact mix targets.
- Whether it includes music licensing or only guidance.
- Whether it supports speech-aware ducking.

**RECOMMENDATION: ADOPT audience-conditioned music selection and sparse-SFX rule.**[^36_5][^36_10]

## Updated motion architecture

```text
Source / product / user footage
  → product/source analysis
  → “because X, use Y” rationale
  → three directions + one rule-breaking direction
  → forbidden list
  → second-by-second shot table

Narration beat
  → original narration
  → expression purpose
  → visual mode
  → required / forbidden information

Motion plan
  ├── plan.json
  ├── every frame determined by time
  ├── UI / B-roll / overlay component
  ├── entry / hold / exit
  └── safe zones

Audio plan
  ├── audience-matched music
  ├── sparse clean SFX
  ├── cue timestamps
  ├── voice ducking
  └── loudness target

Render
  ├── frame-by-frame deterministic export
  ├── optional sub-frame motion blur
  └── alpha-overlay compositing

Review
  ├── frame-by-frame check
  ├── cue/action deviation in frames
  ├── legibility / collision / sync
  └── direction compliance

Delivery
  ├── PASS / BLOCK
  ├── shot table
  ├── cue sheet
  └── repair instructions
```

This combines `qiaomu-product-video`’s direction-first planning, `claude-motion-kit`’s voice ducking, `motion-designer`’s real-UI/frame QA, and `motion-video-kit`’s audience-matched audio.[^36_10][^36_8][^36_9][^36_1]

## Updated TOP 10 motion tools/resources

1. **`qiaomu-product-video`** — direction-first `DIRECTION.md`, product-derived motion rationale, forbidden list, second-by-second shots, deterministic `plan.json`, cue/action deviation.[^36_1]
2. **`claude-motion`** — taste, contact sheets, frame-per-beat review, safe-area/phone readability, procedural sound, cue sheets.[^36_11][^36_12]
3. **`claude-motion-kit`** — effects ducked up to 7 dB under voice; −14 LUFS normalization.[^36_2]
4. **`motion-designer`** — real-UI reconstruction, music-timed motion, frame-by-frame check, graphics over footage; MIT skill/templates.[^36_8][^36_9]
5. **`content-machine` motion-design-coder** — full motion artifact chain: brief, token map, plans, code review, frames, smoothness, safe zones, performance.[^36_13][^36_14]
6. **HyperFrames motion-graphics skill** — `shot-plan.json`, asset needs, envelope, beats, alpha-overlay.[^36_15][^36_16]
7. **HyperFrames `motion.json` assertions** — `appearsBy`, `before`, `staysInFrame`, `keepsMoving`.[^36_17][^36_18]
8. **HyperFrames `check`** — runtime, layout, motion, media, contrast, snapshots, transition checks.[^36_19][^36_20][^36_21]
9. **`motion-reel`** — song analysis, unique art direction, contact sheets, cue-level frame strips, legibility/collision/sync review.[^36_22]
10. **`motion-video-kit`** — audience-matched music, sparse clean SFX, mix targets.[^36_10]

## Updated TOP 10 IDEOGEN motion ideas

1. **Require “because X, use Y” for every motion choice.** Tie visual treatment to a concrete source/product/narrative feature.[^36_1]
2. **Require three normal directions plus one rule-breaking direction.** Prevent every output from converging on the same template.[^36_1]
3. **Maintain a forbidden-effects list.** Block off-brand, low-legibility, distracting, or platform-unsafe motion.[^36_13][^36_1]
4. **Use a second-by-second shot table.** Make every motion decision auditable and repairable.[^36_1]
5. **Use deterministic time-driven rendering.** Ensure every frame is reproducible from the plan.[^36_1]
6. **Measure cue/action deviation in frames.** Quantify SFX sync instead of relying on subjective review.[^36_1]
7. **Duck SFX/music under speech.** Use a default around 4–7 dB, tuned per content type.[^36_4][^36_5][^36_2]
8. **Normalize to −14 LUFS by default.** Add platform-specific loudness/true-peak checks.[^36_6][^36_4][^36_2]
9. **Rebuild real UI for product demos.** Avoid generic mockups when source footage contains an actual app/interface.[^36_9]
10. **Match music to audience/niche.** Store audience-specific music preferences separately from global defaults.[^36_10]

## Updated TOP 5 motion opportunities

1. **Product-derived motion rationale.** `qiaomu-product-video`’s “because X, use Y” rule is the best anti-generic motion constraint found.[^36_1]
2. **Frame-level SFX sync.** Cue/action deviation gives a measurable sync metric for audio-visual alignment.[^36_1]
3. **Voice-aware motion audio.** Ducking and loudness normalization should be part of the delivery contract, not an afterthought.[^36_6][^36_2]
4. **Real-UI motion reconstruction.** `motion-designer` shows how to create credible product demos from actual interfaces.[^36_9]
5. **Direction-first anti-slop workflow.** Multiple candidate directions, forbidden lists, and shot tables can prevent template-like output.[^36_1]

<span style="display:none">[^36_23][^36_24][^36_25][^36_26][^36_27][^36_28][^36_29][^36_30][^36_31][^36_32][^36_33][^36_34][^36_35][^36_36][^36_37][^36_38][^36_39][^36_40][^36_41]</span>

<div align="center">⁂</div>

[^36_1]: https://github.com/joeseesun/qiaomu-product-video

[^36_2]: https://github.com/AarambhDevHub/claude-motion-kit

[^36_3]: https://github.com/whaleyxbt/claude-motion/blob/main/sims/README.md

[^36_4]: https://www.claudepluginhub.com/plugins/bestagentkits-motion-video

[^36_5]: https://skillsllm.com/skill/motion-video-skill

[^36_6]: https://claudeers.com/motion-graphics-skill

[^36_7]: https://github.com/runesleo/claude-video-kit/blob/main/docs/bgm-library-and-mux-flow.md

[^36_8]: https://github.com/kaventro/motion-designer/blob/main/README.md

[^36_9]: https://github.com/kaventro/motion-designer

[^36_10]: https://github.com/echris6/motion-video-kit

[^36_11]: https://github.com/whaleyxbt/claude-motion/blob/main/README.md

[^36_12]: https://github.com/whaleyxbt/claude-motion/blob/main/.claude/skills/web-sims/SKILL.md

[^36_13]: https://github.com/45ck/content-machine/blob/master/skills/motion-design-coder/SKILL.md

[^36_14]: https://github.com/45ck/content-machine/blob/master/skills/short-form-archetype-research/SKILL.md

[^36_15]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/agents/director.md

[^36_16]: https://github.com/heygen-com/hyperframes/commit/0c3e244269aae698149214379280377a9f7a2f2b

[^36_17]: https://hyperframes.heygen.com/packages/cli

[^36_18]: https://github.com/heygen-com/hyperframes/issues/1437

[^36_19]: https://hyperframes.heygen.com/guides/rendering

[^36_20]: https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes-cli/references/lint-validate-inspect.md

[^36_21]: https://github.com/kumanday/media-tooling/blob/main/docs/HYPERFRAMES.md

[^36_22]: https://github.com/DeanSPN/motion-reel

[^36_23]: https://github.com/joeseesun/qiaomu-design

[^36_24]: https://designer.ostinos.com/

[^36_25]: https://glama.ai/mcp/servers/harshil-1411/claude_plugin_video_studio

[^36_26]: https://github.com/kaventro/motion-designer/releases

[^36_27]: https://iver56.github.io/audiomentations/waveform_transforms/loudness_normalization/

[^36_28]: https://claudeskills.info/skills/gamedev-skills/awesome-gamedev-agent-skills/audio-design/

[^36_29]: https://motion.dev/docs/ai-kit-install

[^36_30]: https://github.com/joeseesun/qiaomu-cut-skill/blob/main/SKILL.md

[^36_31]: https://github.com/howseen-ai/claude-motion-design/blob/main/skill/motion-design/SKILL.md

[^36_32]: https://github.com/whaleyxbt/claude-motion

[^36_33]: https://github.com/JulianVolodia/claudestory_claude-motion

[^36_34]: https://github.com/joeseesun/qiaomu-cut-skill

[^36_35]: https://github.com/nateherkai/hyperframes-student-kit/blob/HEAD/.claude/skills/motion-showreel/SKILL.md

[^36_36]: https://github.com/tentenco/awesome-video-agent-skills

[^36_37]: https://github.com/howseen-ai/claude-motion-design/blob/main/README.md

[^36_38]: https://github.com/digitalsamba/claude-code-video-toolkit/blob/main/CLAUDE.md

[^36_39]: https://github.com/runesleo/claude-video-kit/blob/main/README.md

[^36_40]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/README.md

[^36_41]: https://github.com/runesleo/claude-video-kit


---

# Motion Deep-Dive: `motion-video-kit` Has the Best Independent Critic “Gauntlet”

The strongest new motion discovery is **`echris6/motion-video-kit`**: it uses an independent Critic “Gauntlet” loop, motion principles derived from 28 launch films, a quality bar, audience-matched audio rules, and a fresh Critic that verifies every prior fix item-by-item. This is the best public blueprint for IDEOGEN’s **adversarial motion-review loop**.[^37_1][^37_2][^37_3]

## `motion-video-kit`: independent Critic Gauntlet

**PUBLIC FACT**

- `motion-video-kit` plans, builds, and quality-checks premium short commercials for real businesses—roofing, property, ecommerce, B2B software—using AI footage, HTML/GSAP motion, selective Three.js, and an independent-Critic “Gauntlet” loop.[^37_3]
- Its review references include:
    - `gauntlet.md`
    - `critic-prompts.md`
    - `quality-bar.md`.[^37_3]
- Its motion references include:
    - `motion-grammar.md`
    - `launch-film-notes.md` for concrete moments.[^37_3]
- The workflow sends the film to a fresh Critic with a full-film prompt, fixes highest-impact items, re-renders, then sends it to a **new** Critic that verifies the previous list item-by-item.[^37_3]
- Its audio rules say music should match the buyer’s customer and stay well under effects; for home services, it suggests lo-fi or warm acoustic.[^37_2][^37_3]
- It allows one soft, rumble-free whoosh per real transition and clean UI sounds only on real actions.[^37_2][^37_3]
- It solves per-event SFX levels in each effect’s frequency band via `solve-sfx-gains.py` and screens candidates via `sfx-candidates.py`.[^37_2][^37_3]
- A third-party audit grades the repository SAFE, with quality score 64/100.[^37_4]

**LIKELY INFERENCE**

- This is the strongest public pattern for IDEOGEN’s **Critic loop**: fresh eyes, explicit quality bar, prioritized repairs, and item-by-item regression verification.
- “One whoosh per real transition” and “UI sounds only on real actions” are excellent anti-noise rules.
- Frequency-band SFX gain solving is a more sophisticated audio approach than simple volume ducking.
- The Gauntlet can be adapted to IDEOGEN’s edit Critic: fresh Critic reviews the full cut, fixes highest-impact issues, then a new Critic verifies each repair.

**UNKNOWN**

- License and exact prompt/schema contents.
- Whether the Critic is LLM-only or includes automated visual/audio metrics.
- Whether the “28 launch films” corpus is included or only principles derived from it.

**RECOMMENDATION: ADOPT independent Critic Gauntlet, fresh-verifier regression loop, and sparse-SFX rules.**[^37_1][^37_2][^37_3]

## `make-awesome-video`: references → storyboards → stills

**PUBLIC FACT**

- `NewTurn2017/make-awesome-video` directs pro-level motion-graphics launch videos through:
    - references
    - three storyboards
    - stills
    - render
    - director notes.[^37_5][^37_6]
- It uses HyperFrames or Remotion and includes a motion kit with `kit.js` and `kit.css` containing seek-safe GSAP helpers.[^37_5]
- Its storyboard template rejects a storyboard if it is merely a refined version of another.[^37_7]
- Its `shots.md` requires:
    - reference time
    - own timeline time
    - technique
    - easing
    - motif
    - implementation
    - own content.[^37_6]
- It writes shot lists in a `shot-decomposition.md` format and requires approval.[^37_6]

**LIKELY INFERENCE**

- This is a strong workflow for avoiding generic motion: force three genuinely distinct storyboards, then select rather than settle on the first idea.
- “Reference time → own time → technique → easing → motif → implementation” is an excellent shot-decomposition schema.
- Seek-safe GSAP helpers address a core renderer issue: animations must work correctly when the renderer seeks to arbitrary frames.

**UNKNOWN**

- License and exact storyboard schema.
- Whether reference analysis is automated or manual.
- Whether it supports source-footage/B-roll editing.

**RECOMMENDATION: ADOPT three-distinct-storyboards rule and shot-decomposition schema.**[^37_7][^37_5][^37_6]

## `motion-video-skill`: brief → direction → frame-exact scenes

**PUBLIC FACT**

- `farhan-syah/motion-video-skill` turns a short brief, screenshots, or repository into a directed motion-graphics MP4.[^37_8][^37_9]
- It researches only what the user did not supply, then writes a direction.[^37_9]
- It builds HTML/CSS/SVG scenes, lints each scene, and renders frame-exact output with headless Chromium and FFmpeg.[^37_9]
- It follows `direction.md`, `references/direction.md`, and `references/styles.md`.[^37_8]
- A related `bestagentkits/motion-video-skill` produces beat-synced 1920×1080 30 fps motion graphics in HyperFrames with AI voice-over, karaoke captions, SFX, and generated music; it is MIT licensed.[^37_10]

**LIKELY INFERENCE**

- “Research only what you did not supply” is a useful data-minimization and focus rule.
- Per-scene linting before render can catch structural issues early.
- Karaoke captions plus beat-synced motion is directly relevant to Shorts.

**UNKNOWN**

- License for `farhan-syah/motion-video-skill`.
- Whether karaoke captions use word-level timestamps.
- Whether its generated music is commercially usable.

**RECOMMENDATION: ADOPT per-scene linting and karaoke-caption workflow; verify licenses.**[^37_10][^37_8][^37_9]

## `cinematic-video-skill`: automated still probes

**PUBLIC FACT**

- `mylxsw/cinematic-video-skill` turns a one-line brief into a fact-checked cinematic motion-graphics film with original score, rendered from Remotion + NumPy, with automated layout QA.[^37_11]
- Its automated probe renders two stills per scene:
    - one mid-reveal
    - one at another specified point.[^37_11]
- It includes scene types such as title, act card, split, grid, hero, and outro.[^37_11]

**LIKELY INFERENCE**

- “Mid-reveal still” is a smart QA choice: it catches motion at its most visually complex moment, not just the settled end state.
- Two stills per scene is a cheap compromise between full-frame review and no review.
- Scene-type templates can speed up consistent motion production.

**UNKNOWN**

- License and exact QA rules.
- Whether it verifies captions, B-roll, or speaker visibility.
- Whether it supports multi-minute source footage.

**RECOMMENDATION: ADOPT mid-reveal still probes as a lightweight motion QA gate.**[^37_11]

## `DirectorSKILL`: complete shot schema

**PUBLIC FACT**

- `DirectorSKILL` is a Claude Code skill for AI filmmaking with shot lists, keyframe/video prompts, and 10 director-style overlays.[^37_12]
- Each shot includes:
    - number
    - duration
    - scene/location
    - story function
    - shot size
    - lens
    - angle
    - camera movement
    - blocking as start → motion → end
    - light direction and atmosphere
    - continuity anchors
    - transition
    - risk
    - AI generation note.[^37_12]
- It includes a difficulty rubric and requires a Risk column.[^37_12]

**LIKELY INFERENCE**

- This is the most complete shot schema found for cinematic/B-roll planning.
- “Story function,” “continuity anchors,” and “risk” are especially valuable for IDEOGEN.
- A risk field can force the planner to flag difficult transitions, face crops, caption collisions, or uncertain B-roll relevance.

**UNKNOWN**

- License and whether it supports automated validation.
- Whether it is designed for generated footage rather than source-footage editing.
- Whether its director-style overlays are useful for brand-safe short-form content.

**RECOMMENDATION: ADOPT story function, continuity anchors, transition, and risk fields.**[^37_12]

## Updated motion architecture

```text
User brief / source footage / product
  → research only missing facts
  → direction.md
  → three distinct storyboards
  → stills
  → approved shot decomposition

Shot decomposition
  ├── reference time
  ├── own timeline time
  ├── technique
  ├── easing
  ├── motif
  ├── implementation
  ├── story function
  ├── continuity anchors
  ├── transition
  └── risk

Motion build
  ├── HTML / CSS / SVG / GSAP / Remotion
  ├── per-scene lint
  ├── seek-safe helpers
  └── deterministic render

Audio
  ├── audience-matched music
  ├── karaoke captions
  ├── sparse SFX
  ├── one whoosh per real transition
  ├── UI sounds only on real actions
  ├── frequency-band gain solving
  └── voice-aware ducking

Review
  ├── independent Critic Gauntlet
  ├── quality bar
  ├── mid-reveal stills
  ├── frame-by-frame review
  ├── prioritized repairs
  └── fresh Critic verifies fixes item-by-item

Delivery
  ├── PASS / BLOCK
  ├── director notes
  ├── cue sheet
  └── repair instructions
```

This combines `motion-video-kit`’s Gauntlet, `make-awesome-video`’s storyboard/shot decomposition, `motion-video-skill`’s frame-exact scene pipeline, `cinematic-video-skill`’s still probes, and `DirectorSKILL`’s shot schema.[^37_5][^37_8][^37_3][^37_11][^37_12]

## Updated TOP 10 motion tools/resources

1. **`motion-video-kit`** — independent Critic Gauntlet, quality bar, motion grammar from 28 launch films, audience-matched audio, band-level SFX gain solving.[^37_1][^37_2][^37_3]
2. **`make-awesome-video`** — references → 3 storyboards → stills → render → director notes; shot decomposition with reference time, technique, easing, motif, implementation.[^37_6][^37_7][^37_5]
3. **`qiaomu-product-video`** — direction-first brief, product-derived rationale, forbidden list, second-by-second shots, deterministic plan, cue/action deviation.[^37_13]
4. **`claude-motion`** — taste, contact sheets, frame-per-beat review, safe-area/phone readability, procedural sound, cue sheets.[^37_14][^37_15]
5. **HyperFrames motion-graphics skill** — `shot-plan.json`, asset needs, envelope, beats, alpha-overlay.[^37_16][^37_17]
6. **HyperFrames `motion.json` assertions** — `appearsBy`, `before`, `staysInFrame`, `keepsMoving`.[^37_18][^37_19]
7. **HyperFrames `check`** — runtime, layout, motion, media, contrast, snapshots, transition checks.[^37_20][^37_21][^37_22]
8. **`motion-video-skill`** — brief/screenshots/repo → direction → HTML/CSS/SVG scenes → per-scene lint → frame-exact Chromium/FFmpeg render.[^37_8][^37_9]
9. **`cinematic-video-skill`** — automated mid-reveal still probes, original score, Remotion + NumPy, layout QA.[^37_11]
10. **`DirectorSKILL`** — complete shot schema with story function, blocking, continuity anchors, transition, risk, and AI generation notes.[^37_12]

## Updated TOP 10 IDEOGEN motion ideas

1. **Use an independent Critic Gauntlet.** A fresh Critic reviews the full cut; after repairs, another fresh Critic verifies every prior issue item-by-item.[^37_3]
2. **Maintain a `quality-bar.md`.** Make quality criteria explicit, versioned, and brand/niche-conditioned.[^37_3]
3. **Generate three genuinely distinct storyboards.** Reject near-duplicate variations before selecting a direction.[^37_7]
4. **Use a shot-decomposition schema.** Store reference time, own time, technique, easing, motif, implementation, and content.[^37_6]
5. **Add story function, continuity anchors, and risk to every shot.** These fields prevent disconnected visuals and unmanaged edit risk.[^37_12]
6. **Use mid-reveal still probes.** Check motion during its most complex moment, not only after it settles.[^37_11]
7. **Use sparse SFX rules.** One soft whoosh per real transition; UI sounds only for real actions.[^37_2][^37_3]
8. **Solve SFX levels by frequency band.** Prevent effects from masking voice or clashing with music.[^37_2][^37_3]
9. **Match music to audience/niche.** Store audience-specific music preferences separately from global defaults.[^37_23][^37_2]
10. **Use seek-safe motion helpers.** Ensure animations behave correctly when the renderer seeks to arbitrary frames.[^37_18][^37_5]

## Updated TOP 5 motion opportunities

1. **Adversarial Critic Gauntlet.** `motion-video-kit` provides the strongest public loop for independent review, prioritized repair, and regression verification.[^37_3]
2. **Distinct storyboard generation.** `make-awesome-video`’s three-storyboard rule directly addresses template convergence.[^37_5][^37_7]
3. **Risk-aware shot decomposition.** `DirectorSKILL`’s risk/continuity fields can improve B-roll and transition planning.[^37_12]
4. **Mid-reveal QA.** `cinematic-video-skill`’s still probes catch motion failures at visually complex moments.[^37_11]
5. **Band-aware SFX mixing.** `motion-video-kit`’s frequency-band gain solving is a more precise audio-motion integration model than simple ducking.[^37_2][^37_3]

<span style="display:none">[^37_24][^37_25][^37_26][^37_27][^37_28][^37_29][^37_30][^37_31][^37_32][^37_33][^37_34][^37_35][^37_36][^37_37][^37_38][^37_39][^37_40][^37_41]</span>

<div align="center">⁂</div>

[^37_1]: https://github.com/echris6/motion-video-kit/blob/main/README.md

[^37_2]: https://github.com/echris6/motion-video-kit/blob/main/business-motion-film/SKILL.md

[^37_3]: https://www.typingmind.com/skills/echris6-business-motion-film

[^37_4]: https://agentskillshub.top/audit/echris6/motion-video-kit/

[^37_5]: https://github.com/NewTurn2017/make-awesome-video

[^37_6]: https://github.com/NewTurn2017/make-awesome-video/blob/main/SKILL.md

[^37_7]: https://github.com/NewTurn2017/make-awesome-video/blob/main/references/storyboard-template.md

[^37_8]: https://github.com/farhan-syah/motion-video-skill/blob/main/SKILL.md

[^37_9]: https://github.com/farhan-syah/motion-video-skill

[^37_10]: https://github.com/bestagentkits/motion-video-skill

[^37_11]: https://github.com/mylxsw/cinematic-video-skill/blob/main/SKILL.md

[^37_12]: https://github.com/wuwangzhang1216/DirectorSKILL/blob/main/SKILL.md

[^37_13]: https://github.com/joeseesun/qiaomu-product-video

[^37_14]: https://github.com/whaleyxbt/claude-motion/blob/main/README.md

[^37_15]: https://github.com/whaleyxbt/claude-motion/blob/main/.claude/skills/web-sims/SKILL.md

[^37_16]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/agents/director.md

[^37_17]: https://github.com/heygen-com/hyperframes/commit/0c3e244269aae698149214379280377a9f7a2f2b

[^37_18]: https://hyperframes.heygen.com/packages/cli

[^37_19]: https://github.com/heygen-com/hyperframes/issues/1437

[^37_20]: https://hyperframes.heygen.com/guides/rendering

[^37_21]: https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes-cli/references/lint-validate-inspect.md

[^37_22]: https://github.com/kumanday/media-tooling/blob/main/docs/HYPERFRAMES.md

[^37_23]: https://github.com/echris6/motion-video-kit

[^37_24]: https://github.com/ace-step/awesome-ace-step

[^37_25]: https://github.com/ace-step/ACE-Step-1.5/blob/main/README.md

[^37_26]: https://github.com/itsjwill/vanta

[^37_27]: https://github.com/ace-step/awesome-ace-step/blob/main/README.md

[^37_28]: https://gitdiscover.org/repositories/echris6/motion-video-kit

[^37_29]: https://trendshift.io/topics/ai-skills

[^37_30]: https://github.com/sgyno09-source/reference-video-director/blob/main/SKILL.md

[^37_31]: https://github.com/smixs/visual-skills

[^37_32]: https://aiuxplayground.com/skills/hyperframes

[^37_33]: https://www.rubenmarcus.dev/blog/inside-the-gauntlet-loop

[^37_34]: https://tool.lu/en_US/skill/s/jrK

[^37_35]: https://github.com/kaventro/motion-designer

[^37_36]: https://github.com/kaventro/motion-designer/blob/main/README.md

[^37_37]: https://github.com/howseen-ai/claude-motion-design/blob/main/skill/motion-design/SKILL.md

[^37_38]: https://github.com/joeseesun/qiaomu-cut-skill

[^37_39]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/data/skills.json

[^37_40]: https://github.com/zhuyansen/awesome-claude-video-skills/blob/main/README.md

[^37_41]: https://github.com/zhuyansen/awesome-claude-video-skills


---

# Motion Deep-Dive: `DirectorSKILL` Has the Most Complete Continuity + QC Repair Model

The strongest new discovery is **`wuwangzhang1216/DirectorSKILL`**: it turns a script, prose, or keyframe into a full production plan—beats, director’s book, blocking, shot list with coverage, keyframe prompts, image-to-video motion prompts, sound plan, edit timeline, continuity bible, and a coded QC repair loop. Its continuity-anchor and risk-band schema is the best public model found for IDEOGEN’s cross-cut consistency and repair loop.[^38_1][^38_2][^38_3]

## `DirectorSKILL`: continuity bible and repair loop

**PUBLIC FACT**

- `DirectorSKILL` runs a 13-step pipeline from script to shot list, prompts, sound, and QC, with 10 output modes from beat sheet to continuity bible.[^38_3][^38_4]
- It produces:
    - beats
    - director’s book
    - blocking
    - shot list with coverage
    - keyframe prompts
    - image-to-video motion prompts
    - sound plan
    - edit timeline
    - continuity bible
    - coded QC repair loop.[^38_1]
- Its continuity bible is used when a recurring character, location, or prop spans multiple generated clips, or when a new shot must cut against existing footage.[^38_5]
- Its shot-plan template requires `Continuity anchors` to name the exact items that must match adjacent shots: identity, costume, prop state, and light state.[^38_6]
- Its `Risk` field uses Green/Amber/Red bands, six dimension scores, the driving dimension, retry budgets, and stop rules.[^38_6]
- Its QC checklist is used before finalizing and when users report issues such as discontinuity, PPT-like output, lack of motion, or face changes.[^38_7]
- It includes separate output modes for continuity bible and sound/dialogue plan.[^38_2]

**LIKELY INFERENCE**

- This is the best public schema for IDEOGEN’s **cross-cut continuity**: speaker identity, clothing, product state, background, lighting, and caption style must remain consistent across cuts.
- Its risk banding can prioritize QA: Red cuts get deeper frame review; Green cuts can use lighter checks.
- “Coded QC repair loop” is exactly the right pattern: QC findings should trigger deterministic or agent-executed repairs, not merely a report.
- The continuity bible could store brand, speaker, product, B-roll, and caption invariants across an entire project.

**UNKNOWN**

- License and whether the coded repair loop is reusable outside its workflow.
- Whether it supports transcript-driven editing or only generated cinematic footage.
- Whether its risk rubric is calibrated for short-form social video.

**RECOMMENDATION: ADOPT continuity bible, continuity anchors, risk banding, and coded repair loop.**[^38_5][^38_7][^38_1][^38_6]

## `make-awesome-video`: reference analysis without content copying

**PUBLIC FACT**

- `make-awesome-video` directs launch videos through references → three storyboards → stills → render → director notes, using HyperFrames or Remotion.[^38_8][^38_9]
- Its `reference-analysis.md` is intended to extract **craft, not content**.[^38_10]
- Its storyboard template rejects a storyboard that is merely a refined version of another.[^38_11]
- Its `shots.md` requires reference time, own timeline time, technique, easing, motif, implementation, and own content.[^38_9]
- It includes a motion kit with seek-safe GSAP helpers.[^38_8]

**LIKELY INFERENCE**

- “Extract craft, not content” is a strong IP-safety and originality rule: IDEOGEN can learn pacing, composition, and transition patterns from references without copying subject matter.
- The three-distinct-storyboard rule prevents superficial variation.
- Its shot decomposition makes every visual choice traceable to a reference technique and an original content decision.

**UNKNOWN**

- License and exact reference-analysis schema.
- Whether reference analysis is automated or agent/manual.
- Whether it handles source-footage/B-roll workflows.

**RECOMMENDATION: ADOPT “craft, not content” reference analysis and distinct-storyboard enforcement.**[^38_9][^38_10][^38_11][^38_8]

## `motion-video-kit`: Gauntlet quality bar

**PUBLIC FACT**

- `motion-video-kit` plans, builds, and quality-checks premium short commercials using AI footage, HTML/GSAP motion, selective Three.js, and an independent-Critic “Gauntlet” loop.[^38_12]
- Its review references include `gauntlet.md`, `critic-prompts.md`, and `quality-bar.md`.[^38_12]
- Its motion references include `motion-grammar.md` and `launch-film-notes.md`.[^38_12]
- It sends the film to a fresh Critic with a full-film prompt, fixes highest-impact items, re-renders, then sends it to a new Critic that verifies the previous list item-by-item.[^38_12]
- Its audio rules match music to the buyer’s customer, use sparse clean SFX, allow one soft rumble-free whoosh per real transition, and restrict UI sounds to real actions.[^38_13][^38_12]
- It solves per-event SFX levels by frequency band with `solve-sfx-gains.py` and screens candidates with `sfx-candidates.py`.[^38_13][^38_12]
- A third-party audit grades the repository SAFE, with quality score 64/100.[^38_14]

**LIKELY INFERENCE**

- The Gauntlet is the best public pattern for IDEOGEN’s **Critic regression loop**.
- “Highest-impact items first” prevents endless minor fixes.
- Fresh-Critic verification reduces self-confirmation bias.
- Frequency-band SFX gain solving is more sophisticated than simple volume ducking.

**UNKNOWN**

- License and exact prompt/schema contents.
- Whether the Critic uses automated metrics, LLM judgment, or both.
- Whether the 28-film corpus is included.

**RECOMMENDATION: ADOPT Gauntlet loop, quality bar, and band-aware SFX gain solving.**[^38_15][^38_13][^38_12]

## `director-skills`: modular cinematic operating system

**PUBLIC FACT**

- `0xhughs/director-skills` is a modular AI-filmmaking skill suite for story development, screenplay scenes, shot lists, visual bibles, cinematic image/video prompts, continuity, prompt diagnostics, and model-specific prompt export.[^38_16][^38_17]
- Its master router chooses and orchestrates the appropriate sub-workflows.[^38_17]

**LIKELY INFERENCE**

- This is a good architectural model for IDEOGEN: a router should select the right specialist workflow—cutting, captions, B-roll, motion, audio, compliance, delivery—rather than forcing one monolithic prompt.
- “Visual bible” and “continuity” are especially relevant to brand consistency.

**UNKNOWN**

- License and sub-workflow maturity.
- Whether it includes executable validation or only prompt guidance.
- Whether it supports source-footage editing.

**RECOMMENDATION: ADOPT router + specialist-workflow architecture.**[^38_16][^38_17]

## Updated motion architecture

```text
Source / brief / transcript
  → intake and scope
  → beat sheet
  → reference analysis: craft, not content
  → three distinct storyboards
  → stills
  → approved shot decomposition

Shot plan
  ├── reference time
  ├── own timeline time
  ├── technique
  ├── easing
  ├── motif
  ├── implementation
  ├── story function
  ├── continuity anchors
  ├── transition
  ├── risk band
  └── retry budget

Continuity bible
  ├── speaker identity / wardrobe
  ├── product state
  ├── background / location
  ├── lighting
  ├── caption style
  └── brand invariants

Motion build
  ├── HTML / CSS / SVG / GSAP / Remotion
  ├── seek-safe helpers
  ├── per-scene lint
  └── deterministic render

Audio
  ├── audience-matched music
  ├── sparse SFX
  ├── one whoosh per real transition
  ├── UI sounds only on real actions
  ├── band-level SFX gain solving
  └── voice-aware ducking

Critic Gauntlet
  ├── fresh Critic reviews full film
  ├── quality bar
  ├── prioritized repairs
  ├── re-render
  └── new Critic verifies fixes item-by-item

Delivery
  ├── PASS / BLOCK
  ├── director notes
  ├── cue sheet
  └── repair instructions
```

This combines `DirectorSKILL`’s continuity/QC model, `make-awesome-video`’s reference/storyboard workflow, `motion-video-kit`’s Gauntlet, and `qiaomu-product-video`’s direction-first planning.[^38_18][^38_1][^38_6][^38_8][^38_12]

## Updated TOP 10 motion tools/resources

1. **`DirectorSKILL`** — 13-step pipeline; continuity bible; continuity anchors; Green/Amber/Red risk bands; coded QC repair loop.[^38_7][^38_1][^38_5][^38_6]
2. **`motion-video-kit`** — independent Critic Gauntlet, quality bar, motion grammar, audience-matched audio, band-level SFX gain solving.[^38_15][^38_13][^38_12]
3. **`make-awesome-video`** — references → 3 storyboards → stills → render → director notes; “craft, not content”; shot decomposition.[^38_10][^38_11][^38_8][^38_9]
4. **`qiaomu-product-video`** — direction-first brief, product-derived rationale, forbidden list, second-by-second shots, deterministic plan, cue/action deviation.[^38_18]
5. **`claude-motion`** — taste, contact sheets, frame-per-beat review, safe-area/phone readability, procedural sound, cue sheets.[^38_19][^38_20]
6. **HyperFrames motion-graphics skill** — `shot-plan.json`, asset needs, envelope, beats, alpha-overlay.[^38_21][^38_22]
7. **HyperFrames `motion.json` assertions** — `appearsBy`, `before`, `staysInFrame`, `keepsMoving`.[^38_23][^38_24]
8. **HyperFrames `check`** — runtime, layout, motion, media, contrast, snapshots, transition checks.[^38_25][^38_26][^38_27]
9. **`motion-video-skill`** — brief/screenshots/repo → direction → HTML/CSS/SVG scenes → per-scene lint → frame-exact Chromium/FFmpeg render.[^38_28][^38_29]
10. **`director-skills`** — modular router for story, shot lists, visual bibles, continuity, prompt diagnostics, and model-specific exports.[^38_17][^38_16]

## Updated TOP 10 IDEOGEN motion ideas

1. **Create a project Continuity Bible.** Store speaker, wardrobe, product state, background, lighting, caption style, and brand invariants.[^38_2][^38_5]
2. **Require continuity anchors on every cut.** Specify exactly what must match across adjacent shots.[^38_6]
3. **Use Green/Amber/Red risk bands.** Allocate deeper QA to risky cuts and lighter QA to safe cuts.[^38_6]
4. **Use a coded QC repair loop.** QC findings should trigger deterministic or agent-executed repairs.[^38_1][^38_7]
5. **Extract craft, not content, from references.** Learn pacing/composition/transition patterns without copying subject matter.[^38_10]
6. **Generate three genuinely distinct storyboards.** Reject near-duplicate variations before selecting a direction.[^38_11]
7. **Use an independent Critic Gauntlet.** Fresh Critic reviews full film; new Critic verifies repairs item-by-item.[^38_12]
8. **Maintain a `quality-bar.md`.** Make quality criteria explicit and versioned.[^38_12]
9. **Use sparse, action-justified SFX.** One soft whoosh per real transition; UI sounds only on real actions.[^38_13][^38_12]
10. **Solve SFX levels by frequency band.** Prevent effects from masking voice or clashing with music.[^38_13][^38_12]

## Updated TOP 5 motion opportunities

1. **Continuity-aware short-form editing.** `DirectorSKILL` provides the strongest public model for maintaining identity, product, lighting, and caption consistency across cuts.[^38_5][^38_6]
2. **Risk-banded QA.** Risk scores and retry budgets can make QC economically scalable.[^38_6]
3. **Coded repair loops.** QC should produce executable repairs, not only findings.[^38_7][^38_1]
4. **Craft-only reference learning.** `make-awesome-video` offers a strong originality/IP-safety pattern.[^38_10]
5. **Band-aware SFX integration.** `motion-video-kit` shows how to mix SFX without masking voice.[^38_13][^38_12]

<span style="display:none">[^38_30][^38_31][^38_32][^38_33]</span>

<div align="center">⁂</div>

[^38_1]: https://github.com/wuwangzhang1216/DirectorSKILL

[^38_2]: https://github.com/wuwangzhang1216/DirectorSKILL/blob/main/README.md

[^38_3]: https://openmicrodrama.com/zh/projects/wuwangzhang1216-directorskill

[^38_4]: https://github.com/wuwangzhang1216/DirectorSKILL/blob/main/CHANGELOG.md

[^38_5]: https://github.com/wuwangzhang1216/DirectorSKILL/blob/main/references/continuity-bible.md

[^38_6]: https://github.com/wuwangzhang1216/DirectorSKILL/blob/main/assets/shot-plan-template.md

[^38_7]: https://www.skillsdirectory.com/skills/wuwangzhang1216-cinematic-director

[^38_8]: https://github.com/NewTurn2017/make-awesome-video

[^38_9]: https://github.com/NewTurn2017/make-awesome-video/blob/main/SKILL.md

[^38_10]: https://github.com/NewTurn2017/make-awesome-video/blob/main/references/reference-analysis.md

[^38_11]: https://github.com/NewTurn2017/make-awesome-video/blob/main/references/storyboard-template.md

[^38_12]: https://www.typingmind.com/skills/echris6-business-motion-film

[^38_13]: https://github.com/echris6/motion-video-kit/blob/main/business-motion-film/SKILL.md

[^38_14]: https://agentskillshub.top/audit/echris6/motion-video-kit/

[^38_15]: https://github.com/echris6/motion-video-kit/blob/main/README.md

[^38_16]: https://github.com/0xhughs/director-skills

[^38_17]: https://github.com/0xhughs/director-skills/blob/main/SKILL.md

[^38_18]: https://github.com/joeseesun/qiaomu-product-video

[^38_19]: https://github.com/whaleyxbt/claude-motion/blob/main/README.md

[^38_20]: https://github.com/whaleyxbt/claude-motion/blob/main/.claude/skills/web-sims/SKILL.md

[^38_21]: https://github.com/heygen-com/hyperframes/blob/main/skills/motion-graphics/agents/director.md

[^38_22]: https://github.com/heygen-com/hyperframes/commit/0c3e244269aae698149214379280377a9f7a2f2b

[^38_23]: https://hyperframes.heygen.com/packages/cli

[^38_24]: https://github.com/heygen-com/hyperframes/issues/1437

[^38_25]: https://hyperframes.heygen.com/guides/rendering

[^38_26]: https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes-cli/references/lint-validate-inspect.md

[^38_27]: https://github.com/kumanday/media-tooling/blob/main/docs/HYPERFRAMES.md

[^38_28]: https://github.com/farhan-syah/motion-video-skill/blob/main/SKILL.md

[^38_29]: https://github.com/farhan-syah/motion-video-skill

[^38_30]: https://github.com/wuwangzhang1216/DirectorSKILL/blob/main/CONTRIBUTING.md

[^38_31]: https://github.com/wuwangzhang1216/DirectorSKILL/blob/main/references/editing-and-assembly.md

[^38_32]: https://github.com/echris6/motion-video-kit

[^38_33]: https://github.com/wuwangzhang1216/DirectorSKILL/blob/main/SKILL.md


---

# Best Way to Get Bulk Motion \& Effects Assets

For IDEOGEN, use a **tiered asset supply chain**: Pexels + Pixabay for bulk B-roll/images/video, LottieFiles for motion overlays/effects, Openverse for openly licensed extras, and Coverr as a secondary video source. The safest production setup is to store every asset with `source`, `license`, `license_url`, `creator`, `attribution_required`, and `commercial_use` before it can enter a render.[^39_1][^39_2][^39_3][^39_4]

## Best bulk B-roll sources

| Source | What you get | API / bulk access | Commercial use | Key constraint |
| :-- | :-- | :-- | :-- | :-- |
| **Pexels** | Photos and videos | Full-library API; default 200 requests/hour and 20,000/month; higher limits available | Free under Pexels terms | Attribution requested; API attribution/link required [^39_1][^39_5] |
| **Pixabay** | Photos, illustrations, vectors, videos, music, GIFs, SFX | REST API; default 100 requests/60 seconds; separate `/api/videos/` endpoint | Commercial use without attribution under Pixabay License | Show users where assets came from when displaying API results [^39_2][^39_6] |
| **Coverr** | Royalty-free HD/4K video and music | Free Videos API for categories/collections | Assets are royalty-free and cleared for commercial use | API itself cannot be resold; API users must show Coverr attribution/logo [^39_7][^39_8][^39_9][^39_10] |
| **Openverse** | Openly licensed images and audio; over 800 million works | Search API with license, source, category, extension, and audio-length filters | CC/public-domain only | Verify each work’s specific license before use [^39_11][^39_4] |

**Recommendation:** Use **Pixabay** as the lowest-friction bulk source because its license permits commercial use without attribution and includes video, music, vectors, GIFs, and SFX. Use **Pexels** for higher-quality curated B-roll and **Coverr** as an additional video pool.[^39_2][^39_4][^39_6][^39_1]

## Best motion/effects sources

| Source | Asset types | License / commercial use | Bulk suitability |
| :-- | :-- | :-- | :-- |
| **LottieFiles Free Library** | Lottie JSON, dotLottie, animated SVG, GIF, MP4; icons, loaders, text animations, illustrations | Lottie Simple License: free commercial use, modification, distribution; no attribution required | Strong for overlays/effects, but cannot scrape/compile assets into a competing service or resell originals [^39_12][^39_13][^39_3][^39_14] |
| **LottieFiles Marketplace** | Premium UI kits, illustrations, 3D motion sets, brand collections, icon packs | Per-asset/premium licensing | Best for premium branded effects, not unrestricted bulk scraping [^39_12][^39_13] |
| **Onda** | Open-source motion-graphics components | MIT; commercial products explicitly allowed | Good for code-native reusable motion components [^39_15] |
| **EffectCraft** | Motion graphics/VFX compositor; 306 effects; Lottie import/export; versioned JSON projects | MIT or Apache-2.0 | Best for building/generating custom effects rather than downloading stock effects [^39_16] |
| **Motion / Framer Motion** | JavaScript/React/Vue animation library | MIT | Best for programmatic UI-like motion, not stock asset delivery [^39_17][^39_18] |

**Recommendation:** Use **LottieFiles** for ready-made overlays—animated icons, stickers, transitions, charts, and text effects—but do **not** bulk-scrape its library. Instead, use its API/plugin-accessible assets where permitted, retain license metadata, and prefer **Onda** or custom Lottie generation for a proprietary reusable effects library.[^39_3][^39_12][^39_13][^39_15]

## Recommended asset pipeline

```text
Beat / expression purpose
  → required visual mode
  → asset query
  → source router

Source router
  ├── user library
  ├── brand library
  ├── Pexels: premium B-roll / images
  ├── Pixabay: bulk video / images / SFX / vectors
  ├── Coverr: secondary video
  ├── LottieFiles: motion overlays / icons / effects
  ├── Openverse: openly licensed fallback
  └── generated Lottie / code motion

Asset intake
  ├── download
  ├── hash
  ├── license capture
  ├── provenance capture
  ├── safety / brand screen
  └── embedding + visual index

Selection
  ├── transcript relevance
  ├── visual relevance
  ├── face / subject match
  ├── palette match
  ├── motion compatibility
  └── license / provenance gate

Render
  ├── alpha-overlay Lottie / motion component
  └── composited B-roll / source footage

Delivery
  ├── asset manifest
  ├── license report
  └── attribution / provenance receipt
```

This prevents the biggest SaaS risk: using an asset in a customer video without knowing whether it was licensed, attributed, or permitted for commercial redistribution.[^39_9][^39_1][^39_2][^39_3]

## Asset manifest schema

```json
{
  "asset_id": "ast_01",
  "kind": "video",
  "source": "pexels",
  "source_asset_id": "123456",
  "creator": "Jane Doe",
  "license": "Pexels License",
  "license_url": "https://www.pexels.com/license/",
  "commercial_use": true,
  "attribution_required": false,
  "attribution_text": "Video by Jane Doe on Pexels",
  "downloaded_at": "2026-10-13T19:50:00Z",
  "sha256": "...",
  "duration_sec": 8.4,
  "resolution": "1920x1080",
  "fps": 30,
  "tags": ["office", "teamwork", "productivity"],
  "embedding": [],
  "allowed_use": ["customer-video", "social-export"],
  "forbidden_use": ["resale-as-stock", "standalone-redistribution"]
}
```

For Lottie assets, add:

```json
{
  "kind": "lottie",
  "format": "lottie-json",
  "license": "Lottie Simple License",
  "license_url": "https://lottiefiles.com/page/license",
  "commercial_use": true,
  "modification_allowed": true,
  "standalone_redistribution_allowed": false,
  "attribution_required": false,
  "overlay_safe": true,
  "alpha_channel": true
}
```

Lottie’s Simple License permits commercial use and modification, but prohibits compiling/scraping files to create a competing service, redistributing them as standalone files, or reselling originals.[^39_14][^39_3]

## Bulk acquisition strategy

1. **Do not scrape marketplaces.** LottieFiles explicitly prohibits compiling or scraping its files to replicate or develop a competing service.[^39_3][^39_14]
2. **Use official APIs.** Pexels, Pixabay, Coverr, and Openverse provide sanctioned search/download paths.[^39_4][^39_10][^39_1][^39_2]
3. **Cache by content hash.** Prevent duplicate downloads and make license/provenance auditable.
4. **Store license at download time.** Licenses can change; retain the license URL, source asset ID, creator, and capture timestamp.
5. **Separate “render asset” from “redistributable asset.”** A customer video may be allowed even when redistributing the raw asset is not.
6. **Prefer alpha-channel motion assets.** Lottie/dotLottie and transparent WebM/MOV overlays composite cleanly over source footage.[^39_12][^39_19][^39_3]
7. **Build a private effects library.** Use MIT components such as Onda or generate Lottie/effects with EffectCraft, rather than depending on third-party bulk downloads.[^39_15][^39_16]
8. **Use Openverse only with per-asset license verification.** Its catalog is openly licensed, but each work still needs an individual license check.[^39_11][^39_4]

## Updated TOP 10 bulk-asset sources

1. **Pixabay API** — broadest free commercial-use pool: video, images, vectors, music, GIFs, SFX; no attribution required.[^39_6][^39_2]
2. **Pexels API** — strong curated photo/video B-roll; free API with rate limits and attribution expectations.[^39_5][^39_1]
3. **LottieFiles Free Library** — best overlay/effects source: Lottie JSON, dotLottie, animated SVG, GIF, MP4; commercial use allowed under Simple License.[^39_12][^39_14][^39_3]
4. **Coverr API** — royalty-free HD/4K video and music; commercial-use cleared; API attribution required.[^39_7][^39_8][^39_10][^39_9]
5. **Openverse API** — 800M+ openly licensed images/audio; license/source/category filters; per-asset verification required.[^39_4][^39_11]
6. **Onda** — MIT motion-graphics components; explicitly suitable for commercial products.[^39_15]
7. **EffectCraft** — MIT/Apache-2.0 compositor with 306 effects and Lottie import/export; best for proprietary effect generation.[^39_16]
8. **Motion** — MIT animation library for code-native React/JS/Vue motion.[^39_17][^39_18]
9. **LottieFiles Marketplace** — premium effects/brand collections; per-asset licensing.[^39_13][^39_12]
10. **Awesome Motion Graphics directory** — curated index including LottieFiles text/kinetic typography resources.[^39_20]

## Updated TOP 10 IDEOGEN asset ideas

1. **Create an `AssetRegistry`.** Every asset needs source, license, creator, hash, embedding, allowed/forbidden uses, and capture timestamp.[^39_1][^39_2][^39_9][^39_3]
2. **Use Pixabay as the default bulk pool.** It covers video, images, vectors, music, GIFs, and SFX under a no-attribution commercial license.[^39_2][^39_6]
3. **Use Pexels for premium B-roll.** Its API provides direct access to its full photo/video library.[^39_5][^39_1]
4. **Use LottieFiles for overlay effects.** Prefer Lottie JSON/dotLottie with alpha support for captions, icons, stickers, charts, and transitions.[^39_19][^39_3][^39_12]
5. **Never bulk-scrape LottieFiles.** Respect its prohibition on compiling assets into a competing service.[^39_14][^39_3]
6. **Use Coverr as a secondary video source.** Its assets are royalty-free and commercial-use cleared, but API attribution is required.[^39_10][^39_7][^39_9]
7. **Use Openverse as a license-safe fallback.** Filter by license and verify each asset individually.[^39_11][^39_4]
8. **Build a proprietary effects library.** Use Onda components or EffectCraft-generated Lottie/effects to reduce third-party dependency.[^39_16][^39_15]
9. **Route assets by beat intent.** Proof → product/UI; contrast → split-screen; emphasis → kinetic type; CTA → animated icon/button.
10. **Attach a license/provenance receipt to every export.** Make customer videos auditable without necessarily exposing raw asset files.[^39_9][^39_1][^39_2][^39_3]

<span style="display:none">[^39_21][^39_22][^39_23][^39_24][^39_25][^39_26][^39_27][^39_28][^39_29][^39_30]</span>

<div align="center">⁂</div>

[^39_1]: https://www.pexels.com/api/documentation/

[^39_2]: https://pixabay.com/api/docs/

[^39_3]: https://lottiefiles.com/page/license

[^39_4]: https://docs.openverse.org/api/reference/made_with_ov.html

[^39_5]: https://www.pexels.com/api/

[^39_6]: https://pixabay.com/service/faq/

[^39_7]: https://coverr.co/stock-video-footage/b-roll

[^39_8]: https://coverr.co/stock-video-footage

[^39_9]: https://coverr.co/license

[^39_10]: https://api.coverr.co/docs

[^39_11]: https://docs.openverse.org/api/reference/search_algorithm.html

[^39_12]: https://docs.lottiefiles.com/en/creator/09_assets-and-importing/library

[^39_13]: https://lottiefiles.com/llms.txt

[^39_14]: https://help.lottiefiles.com/animation-licensing-basics-

[^39_15]: https://github.com/degueba/onda

[^39_16]: https://github.com/storytold/effectcraft

[^39_17]: https://motion.dev/

[^39_18]: https://github.com/motiondivision/motion

[^39_19]: https://lottiefiles.com/free-animations/gif

[^39_20]: https://github.com/beast-ofcourse/awesome-motion-graphics

[^39_21]: https://barnimages.com/blog/resources/free-stock-video-sites/

[^39_22]: https://github.com/sirdath/frontendmaxxing/blob/main/asset-libraries.md

[^39_23]: https://help.lottiefiles.com/discovering-downloading-and-uploading-animations

[^39_24]: https://lottiefiles.com/free-animations/license

[^39_25]: https://lottiefiles.com/free-animation/api-plugin-g8yucg83uN

[^39_26]: https://lottiefiles.com/free-animations/api

[^39_27]: https://www.rapidevelopers.com/lovable-integration/pixabay-api

[^39_28]: https://lottiefiles.com/free-animations/loading

[^39_29]: https://lottiefiles.com/free-animations/icon

[^39_30]: https://rapidevelopers.com/flutterflow-integrations/pixabay-api


---

# Free Asset Stack for IDEOGEN Motion \& Effects

For a **free**, commercially usable motion/effects pipeline, use **Pixabay + Pexels for B-roll/images/SFX**, **useAnimations for MIT Lottie icons**, **LottieFiles free assets for broader overlays**, and **Openverse for openly licensed fallbacks**. The cleanest no-attribution core is **Pixabay + Pexels + useAnimations**.[^40_1][^40_2][^40_3][^40_4]

## Best free sources

| Need | Best free source | License / attribution | API / bulk access |
| :-- | :-- | :-- | :-- |
| **B-roll video** | **Pexels** | Free commercial use; no attribution required; API use requires Pexels credit/link in product | Official API; photos + videos [^40_3][^40_4][^40_5] |
| **B-roll video / images / SFX / music** | **Pixabay** | Pixabay Content License; commercial use; no attribution; cannot distribute files standalone | Official REST API; separate video endpoint [^40_1][^40_6] |
| **Animated icons / micro-effects** | **useAnimations** | MIT; commercial use, modification, redistribution; no attribution/account | 300 standard Lottie JSON icons; stable CORS URLs; direct `.json` downloads [^40_2] |
| **Broader overlays/effects** | **LottieFiles Free Library** | Lottie Simple License; commercial use/modification allowed; no attribution required | Free animations downloadable as Lottie JSON, dotLottie, animated SVG, GIF, MP4 [^40_7][^40_8][^40_9] |
| **Openly licensed media** | **Openverse** | CC/public-domain only; verify each item | Search API with license, source, category, extension filters [^40_10][^40_11] |
| **Secondary video** | **Coverr** | Free commercial use; API content requires Coverr attribution/logo | Official Free Videos API [^40_12][^40_13][^40_14] |
| **Custom code effects** | **Onda** | MIT; commercial products allowed | Open-source motion-graphics components [^40_15] |
| **Custom VFX/compositing** | **EffectCraft** | MIT or Apache-2.0 | Open-source Rust compositor; Lottie import/export [^40_16] |

## Safest free core

```text
B-roll / images:      Pexels + Pixabay
Motion overlays:      useAnimations + LottieFiles Free
Icons / UI effects:   useAnimations (MIT)
SFX / music:          Pixabay
Fallback media:       Openverse
Custom components:    Onda / EffectCraft
```

- **Pexels** allows free commercial use without attribution, though API integrations must credit Pexels and contributors within the platform.[^40_3][^40_4][^40_5]
- **Pixabay** permits commercial use without attribution, but its license does not allow distributing the files by themselves.[^40_6][^40_17][^40_1]
- **useAnimations** is the strongest truly free motion-icon source: 300 MIT-licensed Lottie JSON animations, no sign-up, no attribution, CORS-enabled direct downloads.[^40_2]
- **LottieFiles Free** is useful for scale, but avoid bulk-scraping: its Simple License prohibits compiling/scraping assets to build a competing service or redistributing them standalone.[^40_8][^40_18]


## Recommended asset router

```text
Beat intent
  → required visual mode
  → free-source router

Router
  ├── User library
  ├── Brand library
  ├── Pexels: high-quality B-roll / photos / video
  ├── Pixabay: bulk B-roll / images / SFX / music
  ├── useAnimations: MIT Lottie icons / micro-effects
  ├── LottieFiles Free: broader overlays / effects
  ├── Openverse: openly licensed fallback
  └── Onda / EffectCraft: custom motion components

Intake
  ├── download
  ├── sha256
  ├── source + license capture
  ├── creator / provenance
  ├── safety + brand screen
  └── embedding / visual index

Selection
  ├── transcript relevance
  ├── visual relevance
  ├── palette match
  ├── face / subject constraints
  └── license gate

Render
  ├── transparent Lottie / WebM overlay
  └── composited B-roll / source footage
```


## Asset manifest

```json
{
  "asset_id": "ast_001",
  "kind": "lottie",
  "source": "useAnimations",
  "source_url": "https://useanimations.com/icons/<id>.json",
  "license": "MIT",
  "license_url": "https://github.com/useAnimations",
  "commercial_use": true,
  "modification_allowed": true,
  "redistribution_allowed": true,
  "attribution_required": false,
  "sha256": "...",
  "format": "lottie-json",
  "alpha_safe": true,
  "allowed_use": ["customer-video", "social-export"],
  "forbidden_use": []
}
```

For Pexels/Pixabay, set `redistribution_allowed: false` and `standalone_redistribution_allowed: false`; their licenses generally allow use inside a larger creative work but not resale or standalone redistribution of the raw file.[^40_4][^40_1][^40_3][^40_6]

## Practical build order

1. **Start with Pexels + Pixabay.** They cover most B-roll, images, SFX, and music needs for free.[^40_19][^40_1][^40_3][^40_4]
2. **Add useAnimations first for motion.** It is MIT, account-free, attribution-free, and directly downloadable as Lottie JSON.[^40_2]
3. **Add LottieFiles Free selectively.** Use it for effects not covered by useAnimations, while retaining per-asset license metadata.[^40_7][^40_9][^40_8]
4. **Use Openverse only as fallback.** Filter by license and verify every individual work.[^40_10][^40_11]
5. **Avoid Freesound for default automation.** It mixes CC0, CC BY, and CC BY-NC, so commercial usability varies per sound.[^40_20][^40_21][^40_22]
6. **Build a private overlay library.** Convert frequently used Lottie/icons/effects into a versioned, license-audited internal library.[^40_15][^40_16][^40_2]

## Updated TOP 10 free asset sources

1. **useAnimations** — 300 MIT Lottie JSON icons; no sign-up/attribution; direct CORS downloads.[^40_2]
2. **Pixabay** — video, images, vectors, music, GIFs, SFX; commercial use without attribution; no standalone redistribution.[^40_17][^40_1][^40_6]
3. **Pexels** — high-quality free commercial photos/videos; no attribution required; API platform credit required.[^40_5][^40_3][^40_4]
4. **LottieFiles Free Library** — broad Lottie/dotLottie/SVG/GIF/MP4 effects; commercial use under Simple License; no bulk scraping.[^40_9][^40_7][^40_8]
5. **Openverse** — 800M+ openly licensed images/audio; license/source/category filters.[^40_11][^40_10]
6. **Coverr** — free HD/4K video/music; commercial use; API attribution required.[^40_12][^40_13][^40_14]
7. **Onda** — MIT motion-graphics components for commercial products.[^40_15]
8. **EffectCraft** — MIT/Apache-2.0 VFX/compositing tool with Lottie import/export.[^40_16]
9. **Animated Icon MCP / open icon libraries** — MIT animated SVG icon ecosystems with agent/MCP access.[^40_23]
10. **Freesound** — large SFX library, but license varies per file; use only with strict CC0 filtering.[^40_21][^40_22][^40_20]

## Updated TOP 10 IDEOGEN ideas

1. **Use Pexels + Pixabay as the default free B-roll pool.** Both permit commercial use without attribution.[^40_1][^40_3][^40_4][^40_6]
2. **Use useAnimations as the default icon/effect library.** Its MIT Lottie JSON files can be bundled, modified, and redistributed.[^40_2]
3. **Use LottieFiles Free only through compliant access.** Do not scrape or repackage its catalog as a competing asset service.[^40_18][^40_8]
4. **Store license metadata at download time.** Capture source, creator, license URL, hash, and allowed/forbidden uses.[^40_24][^40_8][^40_1]
5. **Separate embedded use from standalone redistribution.** Most free licenses allow use in a larger video but not resale of the raw asset.[^40_6][^40_8][^40_1]
6. **Prefer Lottie over MP4 overlays.** Lottie is vector-based, scalable, smaller, and can retain transparency.[^40_25][^40_26]
7. **Use Openverse only with per-asset license checks.** Its content is openly licensed, but licenses differ by work.[^40_10][^40_11]
8. **Avoid Freesound in automated defaults.** Filter strictly to CC0 or maintain attribution workflows for CC BY.[^40_22][^40_20][^40_21]
9. **Build private reusable motion components.** Use Onda/EffectCraft to reduce dependence on external catalogs.[^40_16][^40_15]
10. **Attach a provenance receipt to every export.** This makes customer videos auditable without exposing raw stock files.[^40_8][^40_19][^40_24][^40_1]

<span style="display:none">[^40_27][^40_28][^40_29][^40_30][^40_31][^40_32][^40_33][^40_34][^40_35][^40_36][^40_37][^40_38][^40_39][^40_40][^40_41]</span>

<div align="center">⁂</div>

[^40_1]: https://pixabay.com/api/docs/

[^40_2]: https://useanimations.com/lottie-icons

[^40_3]: https://help.pexels.com/hc/en-us/articles/360042295214-Can-I-use-the-photos-and-videos-for-a-commercial-project

[^40_4]: https://help.pexels.com/hc/en-us/articles/360042295174-What-is-the-license-of-the-photos-and-videos-on-Pexels

[^40_5]: https://help.pexels.com/hc/en-us/articles/900005852323-How-do-I-get-unlimited-requests

[^40_6]: https://pixabay.com/service/faq/

[^40_7]: https://docs.lottiefiles.com/en/creator/09_assets-and-importing/library

[^40_8]: https://lottiefiles.com/page/license

[^40_9]: https://help.lottiefiles.com/discovering-downloading-and-uploading-animations

[^40_10]: https://docs.openverse.org/api/reference/search_algorithm.html

[^40_11]: https://docs.openverse.org/api/reference/made_with_ov.html

[^40_12]: https://coverr.co/developers

[^40_13]: https://coverr.co/videos

[^40_14]: https://www.plainlyvideos.com/blog/stock-video-api

[^40_15]: https://github.com/degueba/onda

[^40_16]: https://github.com/storytold/effectcraft

[^40_17]: https://sonilo.com/blog/comparisons/pixabay-music-sound-effects-alternatives-2026

[^40_18]: https://help.lottiefiles.com/animation-licensing-basics-

[^40_19]: https://www.pexels.com/api/documentation/

[^40_20]: https://gyre.pro/blog/top--websites-with-free-sound-effects

[^40_21]: https://sonilo.com/blog/comparisons/best-free-sound-effects-sites-2026

[^40_22]: https://app.cinevva.com/guides/free-sound-effects-music

[^40_23]: https://github.com/topics/animated-icons?o=desc\&s=updated

[^40_24]: https://coverr.co/license

[^40_25]: https://lottiefiles.com/llms.txt

[^40_26]: https://lottiefiles.com/free-animations/gif

[^40_27]: https://coverr.co/blog/how-to-download-hd-stock-video-free

[^40_28]: https://github.com/useAnimations

[^40_29]: https://github.com/dimitrisraptis96/design-heaven

[^40_30]: https://lottiefiles.com/free-animations/open-source-icon

[^40_31]: https://www.lottielab.com/templates/icons

[^40_32]: https://help.pexels.com/api/v2/help_center/en-us/articles/360042295174.json

[^40_33]: https://freeapihub.com/apis/pexels-api

[^40_34]: https://github.com/skyzhao1223/free-for-creators

[^40_35]: https://www.pexels.com/terms-of-service/

[^40_36]: https://github.com/Quriosity-agent/articles/blob/main/2026-07-18/2026-07-18-pexels-creative-media-api-infrastructure-en.md

[^40_37]: https://coverr.co/stock-video-footage

[^40_38]: https://barnimages.com/blog/resources/free-stock-video-sites/

[^40_39]: https://api.coverr.co/docs

[^40_40]: https://www.pexels.com/api/

[^40_41]: https://github.com/sirdath/frontendmaxxing/blob/main/asset-libraries.md

