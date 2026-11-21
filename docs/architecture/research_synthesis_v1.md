# Research synthesis v1

## Evidence and scope

This synthesis combines all seven discovered root research reports, the architecture/technology registries, the previous 121-idea research audit and the three saved detector technology audits. Full source hashes, headings and method occurrence lines are in `architecture_inventory.json`; current and historical claims are separate in `research_matrix.json`. Full-text indexing is not external verification of every claim.

**FACT** refers to inspected implementation/artifact. **SAVED RESEARCH** describes a proposed method. **INFERENCE** is this audit's interpretation. **PROPOSAL** is an untested experiment. Estimates below are not benchmarks.

## Source-by-source synthesis

| Source | Main contribution | Current assessment |
|---|---|---|
| `claude.txt` | Reverse/Create/Learn separation, motion/B-roll technology matrix, learning stages | Useful boundaries; audio-match + visual-mismatch is insufficient provenance; count-based training readiness not established |
| `gemini.txt` | EditTimeline IR, multimodal objectives, FFmpeg/composition options, DSP, local stack | IR and DSP decomposition useful. Its example contains simulated retrieval/cuts and is not working IDEOGEN production code. Weighted signal energy is not retention truth |
| `gemini_deep.txt` | Moment retrieval families, long-form feature models, learning tiers, T4 stack | Treat VTG as proposal generation, not story/edit authority. Summed model VRAM and 50/500/5000 training thresholds are unverified |
| `claudev2.md` | Partial-copy regional retrieval, SSCD, local verification, temporal paths, cheap vs strong variants | Most directly relevant source-provenance design. Exact matrix search may suffice for one known source; avoid vector service before need. “Exhaustive miss” is still bounded search evidence, not proof of external origin |
| `geminiv2.md` | Embedding-first visual identity, panel decomposition, time warps, runtime optimization | Strong hypotheses but sweeping ORB failure claims not supported by current 41-inlier example. Generic YOLO does not establish panel classes. Universal cosine thresholds and TensorRT-first advice are premature |
| `perplexity.md` | Extensive editing/agent/render/dataset/product landscape | Mine contract patterns, source-grounded receipts, independent critique and rights provenance. Named repositories, benchmark rows and marketing claims do not demonstrate local integration or independent training pairs |
| `perplexity2.md` | Evolving DINO→SSCD/regional retrieval, VCSL matrix alignment, false-match calibration, hard negatives | Later sections correctly emphasize fixed operating points and source-level evaluation. Do not adopt all layers at once. Its 2026 numerical claims remain saved research unless primary-verified; no transfer of published accuracy to IDEOGEN |
| Existing synthesis / architecture freeze / master architecture / technology registry | Prior decisions, constraints, 121 ideas, alternate renderer direction | Historical recommendations remain valuable but stale as deployment status. “Adopt” is not “executed”; v1 ReferenceDNA CREATE comment now stale |
| Analyzer, fingerprint, motion/sound technology audits | Concrete reuse/defer decisions and local availability | Stronger implementation evidence than research prose. PDQ name in audit does not mean PDQ implementation; actual baseline is local DCT pHash |
| Regional `research_needed.md` | Exact failed cases, sample/gate/support errors and stop rule | Highest priority for next experiment design; failed utility is first-class evidence |

## Current technology matrix

Repository paths in the JSON matrix establish implementation presence only. Absent entries are “not found/adopted in audited paths”, not a claim about every installed environment package.

| Method | Current implementation state | Use / expected benefit | Compute and storage | Complexity | Decision |
| ORB / affine RANSAC | IMPLEMENTED_EXPERIMENTAL | Crop verification; transform evidence | CPU local descriptors; Small descriptors; bounded matching | Low | Benchmark query coverage and spatial support before replacement |
| pHash / dHash / luminance | IMPLEMENTED_EXPERIMENTAL | Obvious copy prefilter | CPU tiny signatures; Bytes to small arrays per frame; weak crop invariance | Low | Keep prefilter; cannot prove absence |
| SIFT / AKAZE / MAGSAC | NOT_ATTEMPTED_IN_AUDITED_PROVENANCE | Stronger geometric baseline | CPU moderate; Larger descriptors than ORB; candidate only | Low-medium | First comparator after query coverage |
| SSCD | DEFERRED_NOT_BENCHMARKED | Copy-focused regional retrieval | CPU possible; T4 batch candidate; 512D example 2KiB float32/frame before crops/index | Medium | Benchmark; archived upstream/weights dependencies pinned |
| DINO / DINOv2 patches | RESEARCH_CANDIDATE | Partial regional correspondence | T4 sparse escalation; Patch arrays much larger than pooled descriptors | Medium | Ablate only hard crops after baseline |
| FAISS | RESEARCH_CANDIDATE | Nearest-neighbor index, not identity model | CPU Flat first; GPU optional; Index overhead plus descriptors | Low-medium | Only when exact matrix search is bottleneck |
| CLIP / OpenCLIP | OPTIONAL_PROTOTYPE | Semantic asset retrieval | Cached ViT-B/32 sparse CPU path; Small pooled vectors; not copy identity | Low | Keep optional semantics; never provenance proof |
| SigLIP | NOT_ATTEMPTED | Alternative semantic retrieval | GPU batch; Model and pooled embeddings | Medium | Defer until semantic asset retrieval benchmark |
| LightGlue / ALIKED / DISK | RESEARCH_CANDIDATE | Sparse geometric matching | T4 candidate verifier; Keypoints/descriptors; cap pairs | Medium | Ablate against SIFT; never unconditional extra gate |
| XFeat / LoFTR / RoMa | RESEARCH_CANDIDATE | Difficult crop/low texture verification | CPU/XFeat candidate; GPU dense options; Dense matches expensive if unbounded | Medium-high | Escalation only after failure taxonomy |
| VCSL / temporal network / Hough / DP | RESEARCH_CANDIDATE | Piecewise copied segment paths | CPU matrices/pruned candidates; Quadratic dense matrix avoided by windows | Medium | Compare to current residual ASR windows; support reorder separately |
| PDQ / vPDQ / TMK | NOT_ADOPTED | Visual copy fingerprints | CPU; Compact hashes; whole-video TMK poorly fits panels | Medium | Do not call current DCT hash PDQ; defer redundant stack |
| Chromaprint | REJECTED_FOR_CURRENT_SCOPE | Repeated underlying audio identity | CPU; Compact sequence | Low-medium | No gain shown over current spectral anchors; not music recognition |
| Existing spectral/audio fingerprint | IMPLEMENTED | Audio alignment and reuse candidates | CPU; 250ms signatures; separate exact hashes | Low | Keep independent evidence; mixed SFX shapes not asset identity |
| PANNs / AudioSet | IMPLEMENTED | Audio event proposals | T4/CPU model; cached classes; Time curves/labels | Low incremental | Keep; calibrate short SFX independently |
| librosa / NumPy spectral envelope | IMPLEMENTED | RMS, flux, onset, centroid | CPU; Compact curves; short PCM buffers | Low | Use audio-first candidates plus speech/percussion negatives |
| Demucs | OPTIONAL_IMPLEMENTED | Vocal/source alignment fallback | GPU selective; Stems large relative to signatures | Medium | Do not run continuously; mixture origin still uncertain |
| AST / CLAP / audio embeddings | RESEARCH_CANDIDATE | Audio category/asset retrieval | T4 selective; Pooled vectors plus model | Medium | Defer until isolated SFX labels/negatives exist |
| PySceneDetect | IMPLEMENTED | Physical shot boundaries | CPU; Timestamp list | Low | Keep baseline; cuts are not story boundaries |
| TransNetV2 / AutoShot | NOT_INSTALLED_IN_SAVED_AUDIT | Transition/shot candidates | GPU batch optional; Small event output; extra model | Medium | Benchmark boundary errors first; not production today |
| RapidOCR / PP-OCRv3 ONNX | IMPLEMENTED | Text boxes and strings | CPU; Sparse boxes/crops refs | Low incremental | Repair identity/ownership before adding OCR |
| docTR | NOT_ADOPTED | Alternate OCR | GPU/CPU; Extra weights/output | Medium | Only if explicit OCR recall failure remains |
| WhisperX / faster-whisper | IMPLEMENTED | ASR plus word alignment | T4; CPU fallback slower; Transcript/word times; model cache | Existing | Reuse; input/model identity must enter cache key |
| Silero VAD | IMPLEMENTED | Speech activity | CPU; Interval list | Existing | Keep independent from music/SFX labels |
| CAM++ | IMPLEMENTED | Speaker embedding/clustering | CPU/T4; Embeddings/labels | Existing | Keep speaker identity separate from face identity |
| UltraFace / LR-ASD | IMPLEMENTED | Face and active-speaker framing | ONNX CPU/GPU candidate spans; Track arrays; dense decoding bounded to clips | Existing | Reuse CREATE framing; not proof of source editorial motion |
| Optical flow / RAFT / CoTracker | DEFERRED | Motion/point trajectories | CPU sparse or GPU dense; Dense flow expensive storage | Medium-high | No fake vectors; current reverse path affine/RANSAC |
| YOLO / ByteTrack / player-ball tracking | RESEARCH_CANDIDATE | Sports objects and identities | T4 bounded stream; Track arrays, event refs | High domain validation | Separate sports pack; generic YOLO is not panel detector |
| Supported-font synthetic matching | IMPLEMENTED_PROTOTYPE | Reproducible font shortlist | CPU; Small font sample signatures | Low | Candidate only; preserve exact font UNKNOWN |
| Qwen / Gemini / Ollama semantic providers | IMPLEMENTED_CONFIGURABLE | Story judgments and semantic edit proposals | Local GPU or external API; Prompt/response snapshots | Existing | Source grounded; one batch selection and bounded story decision |
| Moment-DETR / QD-DETR / CG-DETR / UVCOM / TaskWeave / FlashVTG | RESEARCH_CANDIDATE | Query-conditioned moment proposal | T4 offline experiments; Video features and models | High | Does not replace story dependency reasoning; defer |
| VideoMamba / VideoMambaPro / ResidualViT | RESEARCH_CANDIDATE | Long video feature efficiency | GPU; Dense feature banks | High | No verified local speedup; defer |
| HIVE / EditDuet / DIRECT / Editor-Critic | RESEARCH_PATTERN | Selection then construction then critique | Reasoning calls can multiply cost; Decision/critique traces | Medium-high | Borrow boundaries and rubrics, not a multi-agent service |
| MMCSP / ESA multimodal objective | RESEARCH_PATTERN | Multi-objective editing optimization | CPU optimization after features; Compact plans | Medium | Do not equate weighted energy with retention quality |
| FFmpeg / libass | IMPLEMENTED | Deterministic timeline realization | CPU/NVENC; Rendered media dominates storage | Existing | Preserve canonical EditTimeline and render QA |
| HyperFrames / Remotion | RESEARCH_PROTOTYPE_DIRECTION | Richer composition adapters | Browser/CPU rendering; Large renders; asset refs | High | No current replacement justified |
| OTIO / DaVinci interchange | DEFERRED | Professional timeline export | CPU; Small interchange plus media refs | Medium | Adapter only; never replace canonical IR now |
| Lottie / Rive / motion recipe assets | RESEARCH_CANDIDATE | Licensed reusable graphics | Browser/render adapter; Asset binaries | Medium | Treat rights and composition as execution inputs |
| FineVideo / Contra / Timeline-Bench / VEU-Bench | RESEARCH_DATASETS | Taxonomy, evaluation, trajectories | Offline curation; Dataset-dependent; rights review | Medium | Not professional paired ground truth automatically |
| LoRA / DPO / RL / learned rankers | NOT_READY | Future learned policies | GPU training; Versioned training data/weights | High | No count-based readiness rule; defer broad training |
| Causal retention / performance learning | PARTIAL: legacy ranking auto-fit exists; causal edit learning future | Outcome-informed editing hypotheses | Offline statistics; Outcome/context records | High | Exposure/confounding and experiment design required |

## Conflicting claims resolved

1. **Do not equate 0/19 accepted with proof that ORB cannot work.** Sampling holes, missing alignments, hard acceptance gates and spatial support mismatch confound that result. Measure them separately.
2. **Do not equate lower false insertion with better utility when every case is UNKNOWN.** Report accepted accuracy, false attribution, abstention and overall correct coverage together.
3. **Visual resemblance is not copy identity.** CLIP/SigLIP can rank semantic assets; they cannot by themselves prove shared pixels. DINO patches may help correspondence, but need false-match controls too.
4. **ASR timing is a prior for visual search, not a universal restriction.** An editor can retain speech and display earlier/later source footage. Search aligned windows first, then a bounded same-source retrieval fallback when uncertain. A local miss cannot establish globally inserted footage.
5. **Temporal matching is piecewise.** A single monotonic DTW path cannot describe arbitrary reordered passages. Use multiple paths/spans and preserve ambiguity.
6. **A seam is geometry, not provenance.** Both panels may be source-native; one panel match does not validate the other.
7. **Named technology in a contract is not a working detector.** Current motion taxonomy includes classes for which saved source/viewport evidence is absent. Optical flow illustrations are not recorded vectors.
8. **Exact font requires stronger evidence than style class.** Current four-font synthetic matching is a shortlist, not universal typography recognition.
9. **Rows are not independent examples.** Prior research audit distinguishes 234 Premiere steps across four trajectories and 803 Descript steps across three sessions. These historical source checks are not a new dataset audit here.
10. **Gold descriptions are not executable policies.** Anton claim-first and Boxer question-first contradict a universal opening rule. Descriptive `editor_dna_v2.json` explicitly preserves this distinction.
11. **Fine-tuning readiness is not a pair-count ladder.** Need independent source/creator variation, trusted field labels, rights, stable contracts and held-out baseline advantage.
12. **A planned renderer is not installed production.** Preserve FFmpeg/`EditTimeline`; HyperFrames/Remotion/OTIO remain separate adapter options.

## Narrow primary-source checks

- SSCD upstream describes a copy-detection descriptor and supplies 512D ResNet50 models; it is archived. This supports a bounded comparator, not a promised IDEOGEN result. Pin inference/weights and confirm their applicable terms before adoption. [SSCD repository](https://github.com/facebookresearch/sscd-copy-detection)
- LightGlue matches sparse local features and supports several extractors. Its published hardware figures are not T4 measurements; extractor and matcher licensing differ. Benchmark SIFT/ALIKED combinations explicitly rather than assuming every SuperPoint bundle has identical terms. [Official LightGlue README](https://github.com/cvg/LightGlue)
- DINOv2 provides general visual features. Patch correspondence is a plausible experiment, not verified regional source attribution. [Official DINOv2 repository](https://github.com/facebookresearch/dinov2)
- VCSL is a segment-copy localization benchmark with multiple temporal alignment approaches. Borrow the evaluation/matrix formulation, not unverified domain accuracy. [Official VCSL repository](https://github.com/alipay/VCSL)
- FAISS is a vector similarity-search library. It neither produces descriptors nor certifies source identity. Compare exact matrix search before adding an index. [FAISS documentation](https://faiss.ai/)

These sources were checked on 2026-10-18. No model was downloaded. Other external claims remain explicitly saved research.

## Alternatives for every major problem

All alternatives below are **unmeasured proposals**. “Strongest likely” means the most plausible architecture after cheaper baselines, not the most fashionable model. Expected costs are qualitative because target-resolution/T4 profiling has not been performed.

### A. Source retrieval

Current: ASR weighted lexical/rare phrases + top source windows. Weakness: Paraphrase/ASR errors and absent source episode; probable is not verified.

- Alternatives: BM25 + rare anchors; character ngrams; small text embedding reranker; visual copy retrieval fallback.
- Cheapest: Character-ngram rerank of cached top candidates.
- Strongest likely: ASR-first hybrid with copy fallback on speech-poor references.
- Compute: CPU low; optional T4 embeddings. Storage: Transcript index small; pooled vectors optional. T4: Yes; CPU baseline.
- Promotion metric: Top-3 source recall on fully labeled catalog + unchanged verified EXACT.
- Fail/stop: Any new false EXACT or loss of existing verified pairs.

### B. Source alignment

Current: Ordered ASR residual windows + vocal/raw audio corroboration. Weakness: Distant spans, reordering, repeated phrases, offsets.

- Alternatives: Word-level local alignment; temporal Hough; piecewise DP/VCSL-style paths; cross-correlation audio refinement.
- Cheapest: Compare cached anchor residuals and piecewise mappings.
- Strongest likely: Piecewise multimodal alignment with independent audio.
- Compute: CPU low-medium. Storage: Candidate paths/anchors small. T4: Yes CPU.
- Promotion metric: Span IoU/boundary error on independently paired spans.
- Fail/stop: Wrong ordering or alignment into repeated unrelated passage.

### C. Regional provenance

Current: pHash/ORB/RANSAC + appearance; failed 0/19 accepted. Weakness: Unsampled queries, narrow source windows, gate/spatial inconsistency.

- Alternatives: Coverage-complete ORB; SIFT/AKAZE; regional SSCD; DINO patch + conditional LightGlue.
- Cheapest: Guarantee query samples and log gate losses without changing decision thresholds.
- Strongest likely: Copy retrieval + calibrated regional geometry/temporal support.
- Compute: CPU medium; sparse T4 candidate. Storage: Features MB/reference, source index amortized. T4: Likely yes; benchmark memory.
- Promotion metric: Accepted source/inserted precision plus coverage at fixed false attribution budget.
- Fail/stop: All abstain or confidence rises without matched coverage/negative controls.

### D. Split-screen attribution

Current: Fixed half-frame and proposed panel comparisons. Weakness: Canvas match incorrectly propagates; no panel truth.

- Alternatives: Human panel boxes for diagnostic; stable seam geometry; per-panel local support; patch correspondence.
- Cheapest: Evaluate existing matching on frozen hand-labeled panels.
- Strongest likely: Panel-local correspondence with independent layout evidence.
- Compute: CPU medium; T4 patch fallback. Storage: Panel descriptors multiply view count. T4: Yes bounded.
- Promotion metric: Correct top/bottom source identity and panel support IoU.
- Fail/stop: Whole-canvas positive hides unmatched panel or no labeled panels.

### E. Inserted image/video

Current: Temporal identity + motion/stability heuristics. Weakness: Mismatch cannot prove insertion; stillness not image proof.

- Alternatives: Temporal copy correspondence; exact known-asset hashes; frame stability with uncertainty; selective unique-asset review.
- Cheapest: Exact-asset reuse and stable-interval comparison.
- Strongest likely: Verified non-source identity plus temporal content behavior.
- Compute: CPU low-medium. Storage: Compact signatures/asset registry. T4: Yes CPU.
- Promotion metric: False inserted rate on source crops + subtype agreement.
- Fail/stop: Source camera change mislabeled insertion or still video forced image.

### F. B-roll attribution

Current: Visual replacement candidates inside retained speech. Weakness: Provenance/semantic support conflated.

- Alternatives: Provenance-first + human role; source-only camera comparison; semantic embedding rerank after identity; contextual role classifier later.
- Cheapest: Separate inserted fact from B-roll role on reviewed cases.
- Strongest likely: Two-stage provenance then semantic relationship with abstention.
- Compute: CPU projection; optional T4 offline semantics. Storage: Small role records; optional vectors. T4: Yes.
- Promotion metric: Role precision conditioned on verified insertion; parent interval IoU.
- Fail/stop: Non-source visual automatically B-roll or source return bridged.

### G. Caption/text identity

Current: OCR + text_tracks_v2 + canonical merge + human constraints. Weakness: Lower-third ownership, sparse geometry, overlapping identities.

- Alternatives: Geometry/style tracking; region-owned text identity; lexical ASR alignment + replacement cadence; joint track reconciliation.
- Cheapest: Replay cached OCR using frozen ownership labels.
- Strongest likely: Speech/style/region-aware track model with explicit gaps.
- Compute: CPU low. Storage: Boxes/track refs KB to MB. T4: Yes CPU.
- Promotion metric: Track duplicate rate, ownership precision, placement and coverage separately.
- Fail/stop: Watermark/embedded text absorbed or long gap hallucinated.

### H. Font/style recognition

Current: Synthetic samples of four bundled fonts. Weakness: Crop/outline/size/style confound exact font.

- Alternatives: Supported-font rendered-template retrieval; glyph shape descriptors; character-normalized comparison; human shortlist confirmation.
- Cheapest: Font shortlist only on existing legible OCR crops.
- Strongest likely: Supported-font matching with confidence calibration, not universal exact font.
- Compute: CPU low-medium. Storage: Small font reference bank. T4: Yes CPU.
- Promotion metric: Top-k shortlist agreement with verified known-font renders.
- Fail/stop: Unsupported font forced into exact identity.

### I. Motion/zoom/punch/transition

Current: Robust affine trajectories + heuristic semantics. Weakness: Sparse transforms, cut/zoom ambiguity, source origin unavailable.

- Alternatives: Dense local ORB/SIFT trajectory; sparse Lucas-Kanade flow; source/reference transform difference; selected RAFT fallback.
- Cheapest: Transform trajectory review on cached event windows.
- Strongest likely: Source-corresponded transforms plus temporal classifier/abstention.
- Compute: CPU medium; T4 sparse fallback. Storage: Trajectory records small, dense flow large. T4: Yes bounded.
- Promotion metric: Semantic precision, origin correctness, boundary tolerance on hard negatives.
- Fail/stop: Subject motion called editorial reframe or source zoom called added.

### J. Layout/framing segmentation

Current: Seam evidence, hysteresis, canonical panels. Weakness: False seams/end cards, unsupported gaps, boundary overrun.

- Alternatives: Change-point segmentation; panel geometry tracks; face/subject occupancy; region-source support.
- Cheapest: Boundary-local sampling with fixed panel truth.
- Strongest likely: Multisignal structural tracking with explicit UNKNOWN transitions.
- Compute: CPU medium. Storage: Geometry tracks small. T4: Yes CPU.
- Promotion metric: Panel/state IoU and boundary MAE; false split rate.
- Fail/stop: Single seam triggers split or source-native split becomes insert.

### K. Scene boundary detection

Current: PySceneDetect plus camera frame-difference cuts. Weakness: Flashes, dissolves, sparse sampling.

- Alternatives: Adaptive threshold baseline; TransNetV2; AutoShot; source-aware transitions.
- Cheapest: Evaluate cached cut windows against human labels.
- Strongest likely: Best measured detector per transition family, not one assumed winner.
- Compute: CPU baseline; GPU learned options. Storage: Boundary list tiny; model overhead. T4: Likely T4.
- Promotion metric: Boundary F1 only with exhaustive annotated windows; per-transition precision.
- Fail/stop: No gain on fades/flash negatives or runtime overwhelms use.

### L. Music bed detection

Current: Cached PANNs + spectral/time fusion. Weakness: Fragments, speech masking; 7 reviewed positives only.

- Alternatives: Signature continuity; change-point energy/spectral model; audio embedding distance; optional separation on ambiguity.
- Cheapest: Replay cached gaps with continuity/actual-change labels.
- Strongest likely: Continuity model with speech-tolerant evidence and real change detection.
- Compute: CPU low; optional T4. Storage: Small curves/vectors; stems expensive. T4: Yes.
- Promotion metric: Bed continuity IoU and false merge rate.
- Fail/stop: Actual song/silence change merged or SFX swallowed.

### M. Sound effect detection

Current: 10ms DSP candidate pass + cached labels. Weakness: Mixture/speech/percussion ambiguity; tiny labels.

- Alternatives: AudioSet candidate pooling; isolated known-asset fingerprints; compact audio embedding rerank; separation only selected windows.
- Cheapest: Label independent audio candidates and percussion/speech negatives.
- Strongest likely: Candidate retrieval against verified licensed/known effects plus calibrated abstention.
- Compute: CPU low; T4 optional. Storage: Compact event signatures; asset bank optional. T4: Yes bounded.
- Promotion metric: Event precision at timing tolerance + abstention/coverage.
- Fail/stop: Every drum beat becomes edit SFX.

### N. Impact/riser/hit

Current: Onset/flux/band/attack-envelope heuristics. Weakness: Subtypes underdetermined in mixtures.

- Alternatives: Multiband envelope baseline; temporal spectral slope; known-effect template; compact classifier after labels.
- Cheapest: Review fixed short candidates with speech/music hard negatives.
- Strongest likely: Audio-first subtype classifier supported by temporal visual relation.
- Compute: CPU low-medium. Storage: Curves/signatures small. T4: Yes CPU.
- Promotion metric: Subtype precision and onset/buildup MAE with labeled negatives.
- Fail/stop: Visual cut alone creates impact or ambient sweep becomes riser.

### O. Audio source comparison

Current: Optional vocal/raw signatures; origin functions supported. Weakness: Source comparison often missing; mixtures inhibit subtraction.

- Alternatives: Aligned spectral residual; gain/time-stretch corrected correlation; stem comparison; event fingerprint correspondence.
- Cheapest: Compare fixed aligned source/short audio windows.
- Strongest likely: Alignment-aware residual plus event existence controls.
- Compute: CPU medium; selective Demucs T4. Storage: Small signatures; temporary PCM/stems. T4: Yes selected windows.
- Promotion metric: Source-native vs addition agreement + unknown accounting.
- Fail/stop: Source-event absence inferred from unobserved source audio.

### P. Story understanding

Current: Transcript story units + optional semantic provider. Weakness: Long dependencies and factual/context omissions.

- Alternatives: Sentence dependency graph; hierarchical chapter summaries; entity-linked retrieval; query-grounding proposals.
- Cheapest: Review source-only context/payoff units without generated clips.
- Strongest likely: Hierarchical source-grounded semantics with deterministic dependency guards.
- Compute: CPU rules; bounded reasoning calls. Storage: Text/unit graphs modest. T4: Small local model plausible; not giant context.
- Promotion metric: Independent context/payoff accuracy and necessary-context retention.
- Fail/stop: Gold answers or final edit leak into source interpretation.

### Q. Edit-decision inference

Current: Source alignment + gap verification; retention source-only plans. Weakness: Alignment holes not actual removal proof; style vs necessity confounded.

- Alternatives: Verified pair operations; source-level duration ledger; independent contrastive edit critique; constrained plan variants.
- Cheapest: Audit KEEP/REMOVE on verified spans with uncertainty.
- Strongest likely: Explicit operation evidence + independent story-safety review.
- Compute: CPU + bounded reasoning optional. Storage: Plans/receipts small. T4: Yes.
- Promotion metric: Operation precision/boundary error; no changed source semantics.
- Fail/stop: Unmatched span treated as removed or shortest edit wins by definition.

### R. ReferenceDNA

Current: v1 eligibility/retrieval and v2 multimodal summary. Weakness: Naming, stale comments, differing authoritative inputs.

- Alternatives: Materialized evidence view; separate eligibility view; field-scoped fact projection.
- Cheapest: Produce read-only cross-view identity/coverage report.
- Strongest likely: Typed views derived from immutable inputs, not another detector.
- Compute: CPU very low. Storage: Small summaries with blob refs. T4: Yes CPU.
- Promotion metric: Every field traces to input and correct eligibility scope.
- Fail/stop: View duplicates authority or silently upgrades confidence.

### S. Editing DNA

Current: Contracts/descriptive Gold reports; broad learning not ready. Weakness: Weak visual labels, approval scope, small correlated samples.

- Alternatives: Descriptive distributions; case-based structural retrieval; hierarchical population model later; learned ranker after labels.
- Cheapest: Field eligibility audit with no training/CREATE enablement.
- Strongest likely: Scoped probabilistic policy only after independent transfer benchmark.
- Compute: CPU aggregation; future GPU training optional. Storage: Facts/policies small; training history grows. T4: Descriptive yes; training unproven.
- Promotion metric: Source/creator-held-out utility with uncertainty and no rule leakage.
- Fail/stop: Unreviewed/partial fields become hard rules or one story becomes universal.

### T. Rendering

Current: Canonical EditTimeline → FFmpeg/libass, camera/layout adapters. Weakness: Multiple planning paths/configs; rich graphics limitations.

- Alternatives: Preserve FFmpeg adapters; OTIO export; isolated Remotion/HyperFrames composition adapter; render-result conformance.
- Cheapest: Plan-to-receipt invariants on cached renders.
- Strongest likely: Existing renderer until a measured unsupported composition requires adapter.
- Compute: CPU/NVENC; browser adapter cost unknown. Storage: Renders dominate bytes. T4: Yes existing.
- Promotion metric: Frame/time/audio conformance + stable existing templates.
- Fail/stop: New renderer changes meaning or silently drops tracks.

### U. Sports intelligence

Current: Generic ASR/audio/shots/faces; no validated sports stack. Weakness: Game clock/players/ball/replay semantics absent.

- Alternatives: Scoreboard OCR; YOLO + tracker; replay copy detection; audio/text event proposal; domain event fusion.
- Cheapest: One-match cached replay/scoreboard annotation pilot.
- Strongest likely: Domain-specific detection/tracking + clock/event fusion.
- Compute: T4 sparse then selected dense windows. Storage: Tracks moderate; frame banks bounded. T4: Likely bounded; small ball difficult.
- Promotion metric: Event precision, track ID switches, clock mapping on held-out match.
- Fail/stop: Generic detections presented as tactical understanding.

### V. Long-form intelligence

Current: ASR, source windows, story semantics/cached retrieval. Weakness: Uniform sample caps miss events; cross-chunk context/speakers.

- Alternatives: Hierarchical chapter graph; retrieval over transcript chunks; sparse visual event index; query-based moment grounding.
- Cheapest: One cached hour transcript, source-grounded chapter/dependency audit.
- Strongest likely: Hierarchical multimodal index with stable cross-chunk identities.
- Compute: CPU text first; T4 async feature indexing. Storage: Vectors per hour calculated; raw media already dominates. T4: Yes batched.
- Promotion metric: Query answer evidence coverage and boundary accuracy on held-out episodes.
- Fail/stop: Summaries lose necessary context or sampling omits labeled intervals.

## Synthesis decision

Most promising now: query-complete regional benchmarks; copy-focused retrieval with bounded geometry; typed evidence/run identities; field-scoped review eligibility; explicit temporal correspondence and coverage. Keep source retrieval ASR-first for speech-rich references.

Do not integrate now: full-frame VLM loops, large agent crews, RL/fine-tuning, dense optical flow everywhere, automatic sports understanding from generic detections, a distributed vector database, new renderer replacement, or a combined “virality” objective. Each adds complexity before resolving the measured uncertainty.
