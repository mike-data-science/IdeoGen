<img src="https://r2cdn.perplexity.ai/pplx-full-logo-primary-dark%402x.png" style="height:64px;margin-right:32px"/>

# We are building IDEOGEN, a video reverse-engineering and editing-intelligence system.

We have a specific technical failure and need a research-driven engineering solution, not generic AI-video recommendations.

CURRENT PROBLEM

We have:

- a full original source video
- a professionally edited short derived partly from that source
- approximate source-to-short ASR/audio alignment
- cached frames from both
- human-reviewed examples of source-native footage vs inserted visuals/B-roll
- CPU/GPU infrastructure
- Python/OpenCV pipeline

We need to identify, over time and optionally per screen region:

SOURCE_MATCH
INSERTED_VISUAL
UNKNOWN

The system must tolerate:

- crop
- resize
- 9:16 reframing
- overlays
- captions
- logos
- split screen
- mild color grading
- internal cuts
- source camera changes
- short inserted B-roll
- images inserted into edits

Our first implementation using:

- perceptual image fingerprints
- ORB
- RANSAC
- registered appearance correlation
- sparse sampling
- temporal consistency

FAILED independent validation.

Observed failures:

1. short reviewed intervals were sometimes never sampled;
2. crop/scale verification gates rejected true matches;
3. one true source-native case had 41 geometric inliers and 99.76% registered appearance correlation but still failed a frozen inlier-fraction gate;
4. source alignment is sometimes unavailable;
5. whole-canvas evidence and panel evidence conflict;
6. 64 cross-scale canvas/panel conflicts occurred;
7. holdout result was 0/19 correct, all UNKNOWN;
8. false insertion rate improved only because the system abstained.

Do NOT propose simply lowering thresholds.

RESEARCH GOAL

Find the best practical architecture for source-to-edit visual provenance and partial-copy detection for our use case.

Research all relevant modern and classical methods, including:

- video fingerprinting
- perceptual video hashing
- Content-ID-like systems
- partial video copy detection
- near-duplicate video detection
- temporal video alignment
- clip localization
- region-level video matching
- crop/scale tolerant matching
- frame embeddings
- video embeddings
- local features
- learned local features
- temporal consistency
- shot-level matching
- source attribution inside split-screen layouts

Investigate practical open-source projects, papers, GitHub repositories, pretrained models, libraries and production approaches.

Specifically investigate whether the following are useful:

- TMK + PDQF
- PDQ / perceptual hashing
- pHash
- VideoHash
- FFmpeg scene signatures
- OpenCV ORB/SIFT/AKAZE
- SuperPoint/SuperGlue
- LightGlue
- LoFTR
- DINOv2
- CLIP / OpenCLIP
- SigLIP
- ImageBind
- VideoMAE
- InternVideo
- FAISS
- Milvus/Qdrant only if actually useful for retrieval
- dynamic time warping
- sequence alignment
- temporal Hough voting
- frame fingerprint indexing
- hierarchical candidate retrieval
- adaptive frame sampling

Also search for systems/papers explicitly addressing:

- partial copy detection
- transformed video copies
- cropped/reframed short-form edits
- TikTok/Reels derivative-content matching
- broadcast monitoring
- copyright matching
- content identification

FOR EACH promising method report:

1. What exact failure class it solves.
2. Whether it supports crop/scale/reframe.
3. Whether it supports regional/split-screen matching.
4. Whether it supports temporal localization.
5. CPU/GPU requirements.
6. inference speed.
7. memory/storage requirements.
8. license.
9. implementation complexity.
10. whether pretrained weights exist.
11. whether it is robust to overlays/captions/logos.
12. whether it can distinguish source-native camera changes from inserted footage.
13. whether it requires dense frame extraction.
14. whether it can reuse cached embeddings/fingerprints.

Then propose 3 architectures:

A. LOW-COST / FAST
CPU-first, suitable for hundreds/thousands of videos.

B. BALANCED
Cheap retrieval + stronger local verification.

C. HIGH-ACCURACY
GPU-assisted but still practical for offline analyzer processing.

For each architecture give the complete pipeline:

source preprocessing
→ indexing
→ short preprocessing
→ candidate temporal retrieval
→ regional matching
→ geometric verification
→ temporal consistency
→ provenance track creation

Very important:

We do NOT want a single-frame classifier.

We need continuous temporal tracks such as:

00:00–00:14 SOURCE
00:14–00:21 INSERTED
00:21–00:35 SOURCE

and potentially:

TOP PANEL = SOURCE
BOTTOM PANEL = INSERTED

Explain how to avoid the sampling failure where a short 2-second region is never inspected.

Research adaptive/coarse-to-fine temporal sampling strategies.

Also determine whether our current idea is fundamentally wrong:
“match every reference frame to the expected aligned source timestamp”

versus alternatives such as:

- source fingerprint database + retrieval
- sequence-to-sequence alignment
- sliding-window embedding retrieval
- shot-level retrieval
- temporal nearest-neighbor search.

FINAL OUTPUT

Give:

1. strongest recommendation;
2. exact open-source stack;
3. architecture diagram in text;
4. expected performance;
5. estimated compute cost;
6. what we should replace from our current system;
7. what we should keep;
8. staged implementation plan taking the fewest engineering steps;
9. which approach is most likely to work on our real IDEOGEN dataset;
10. specific papers/repos/models worth testing first.

Be critical.

Do not recommend adding a large VLM merely because it is powerful.

Our priority is:
accuracy
→ temporal localization
→ crop/reframe robustness
→ cost
→ speed.

Use current sources and provide citations and direct links to relevant papers/repos/docs.

Your current design is not fundamentally wrong in wanting temporal provenance tracks—but **“match every short frame to its ASR-aligned source timestamp” is the wrong primary mechanism**. It turns an alignment error into a hard failure and cannot discover inserted B-roll. The right formulation is **frame/patch-level retrieval against the whole source, followed by sequence alignment and local geometric verification**, producing a time-indexed provenance track rather than per-frame binary gates. This is essentially the modern partial-video-copy-detection (PVCD) architecture: global/frame feature retrieval → candidate localization → temporal refinement → verification.[^1_1][^1_2]

## Why your system failed

Your failures are consistent with a retrieval/decision-layer problem, not a feature-extractor problem:

- **Sparse sampling missed reviewed intervals.** A 2-second inserted segment can fall between samples. PVCD methods explicitly target short copied segments; prior work reports detection of segments around 1–2 seconds when frame-level granularity is preserved.[^1_3][^1_4]
- **Frozen geometric gates reject true matches.** A 9:16 crop, overlay, or panel can leave plenty of correct matches but a low fraction relative to the *whole* frame. Inlier count/correlation can be high while inlier *fraction* is low; your case with 41 inliers and 99.76% registered correlation is exactly that signature.
- **Canvas vs panel conflict.** Whole-frame descriptors average across panels; a source panel plus inserted panel produces an ambiguous global signature. You need region proposals and region-level evidence.
- **ASR alignment is treated as ground truth.** It should only be a prior, not the search space.
- **Abstention became the dominant class.** Your gates are calibrated for exact duplicates, not transformed partial copies.

The literature frames this exact task as PVCD: identify and localize one or more transformed copied segments in a reference video, including cropping, scaling, captions, watermarks, FPS changes, and picture-in-picture.[^1_5][^1_1]

## Method assessment

| Method | Main failure class solved | Crop/reframe | Region/split screen | Temporal localization | Cost / practicality | Verdict for IDEOGEN |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| pHash / PDQ | Exact/near-duplicate frames | Weak | No | Only via frame indexing | Very cheap, CPU | Use only as a cheap prefilter; not primary |
| VideoHash | Whole-video near duplicates | Weak | No | Poor | Very cheap, MIT licensed [^1_6][^1_7] | Not suitable as the core |
| TMK + PDQF | Transformed whole-video copies; temporal matching | Moderate for global copies | Weak | Some, through temporal kernels | CPU-friendly; Meta reference implementation exists [^1_8][^1_9] | Useful baseline/retrieval signal, not enough for panel-level provenance |
| ORB/AKAZE + RANSAC | Geometric verification of a candidate pair | Yes, if enough texture | Yes, per crop/panel | No by itself | CPU; ORB fast, AKAZE slower | Keep as verifier, not detector |
| SIFT + RANSAC | More robust geometry under scale/viewpoint | Yes | Yes | No by itself | CPU, slower than ORB | Good fallback verifier |
| SuperPoint + LightGlue | Reliable sparse correspondence under viewpoint/illumination changes | Yes | Yes, including crops/panels | No by itself | GPU preferred; CPU possible but slower | Strong verification layer |
| LoFTR | Dense matches in low-texture / geometrically hard pairs | Yes | Yes | No by itself | GPU-heavy relative to sparse matchers | Use selectively for hard rejected cases |
| DINOv2 global + patch embeddings | Semantic/appearance retrieval; crop-tolerant candidate search | Yes, especially patch tokens | Yes, patch tokens enable regional matching | Via frame-level NN + sequence alignment | GPU for extraction; retrieval cheap; Apache-2.0 code/weights [^1_10][^1_11][^1_12] | **Best primary embedding backbone** |
| CLIP/OpenCLIP/SigLIP | Semantic similarity | Moderate | Weak without cropping | Via frame retrieval | GPU/CPU possible | Less precise for visual provenance; not first choice |
| ImageBind / VideoMAE / InternVideo | Video-level semantic representation | Weak-to-moderate | Weak | Clip-level at best | Expensive; large models | Do **not** start here; overkill and coarse |
| FAISS | Fast nearest-neighbor retrieval over millions of frame/patch vectors | N/A | N/A | Enables temporal NN search | Very fast; CPU/GPU | Yes, use it |
| Milvus/Qdrant | Managed vector retrieval | N/A | N/A | Yes | Operational overhead | Only if you need multi-tenant/service-scale retrieval; FAISS is enough initially |
| DTW / sequence alignment | Nonlinear time alignment of matched frame sequences | N/A | N/A | Yes | Cheap | Yes, essential |
| Temporal Hough voting | Recover source-time offset from many noisy frame matches | N/A | N/A | Yes | Cheap | Yes, especially when ASR alignment is absent |
| Shot-level matching | Camera-cut-aware temporal tracks | Moderate | Moderate | Yes | Cheap | Yes, use for track segmentation |
| Adaptive coarse-to-fine sampling | Missing short inserted segments | N/A | N/A | Yes | Cheap | **Mandatory fix** |

DINOv2 is particularly relevant because it provides both a global image embedding and spatially organized patch tokens; patch features support localized/correspondence-style analysis rather than only whole-frame similarity.[^1_12][^1_13][^1_14]

## Strongest recommendation

Use **Architecture B: DINOv2 patch/frame retrieval + temporal alignment + LightGlue geometric verification**, with a deterministic coarse-to-fine sampling schedule.

Core principle: **never decide provenance from one frame or one threshold**. Build a continuous evidence signal over time, then segment it into `SOURCE_MATCH`, `INSERTED_VISUAL`, and `UNKNOWN` tracks.

### Why this fits your failures

- Frame/patch retrieval searches the **entire source**, so a missing or wrong ASR timestamp no longer causes failure.
- Patch-level retrieval supports cropped panels and split screens without requiring a whole-canvas match.
- LightGlue verifies only high-recall candidates, so geometric gates no longer reject true matches before temporal context is considered.
- Temporal smoothing and shot-aware segmentation turn noisy frame decisions into the tracks you need.
- Coarse-to-fine sampling guarantees short B-roll is inspected.

The closest published template is fast PVCD: index frame features from references in a KNN database, retrieve candidates for query segments, then apply temporal localization. That paper reports strong VCDB results and major speed gains over scanning references one by one. VCDB itself contains more than 9,000 manually annotated partial-copy segment pairs and is the most relevant public benchmark for validating your rebuilt system.[^1_2][^1_15][^1_16][^1_17]

## Exact open-source stack

| Layer | Recommended tool | Why |
| :-- | :-- | :-- |
| Video decoding / sampling | **FFmpeg + PyAV/OpenCV** | Reliable frame extraction, scene-change detection, scalable preprocessing |
| Scene detection | **PySceneDetect** | Detect source/edit cuts; prevents mixing evidence across camera changes |
| Embeddings | **DINOv2 ViT-S/16 or ViT-B/14**, via `facebookresearch/dinov2` | Global + patch embeddings; Apache-2.0 code and weights [^1_10][^1_11] |
| Vector index | **FAISS** | Fast frame/patch-vector retrieval; enough for thousands to millions of vectors |
| Local verification | **LightGlue + DISK or ALIKED** | Apache-2.0 code/weights; pretrained matchers for DISK, ALIKED, SIFT, SuperPoint [^1_18] |
| Alternative local features | **OpenCV SIFT/AKAZE** | CPU fallback; no GPU dependency |
| Temporal alignment | **DTW / custom DP + temporal Hough voting** | Recovers source-time mapping and handles alignment drift |
| Track smoothing | **HMM / Viterbi or constrained dynamic programming** | Converts frame scores into contiguous provenance segments |
| Storage | **Parquet + NumPy/npz + FAISS index** | Reusable cached embeddings; avoid a vector DB initially |

Avoid starting with Milvus or Qdrant. They add deployment complexity without solving your actual failure: evidence fusion, regional matching, and temporal track construction. FAISS is sufficient for source-side retrieval at your stated scale.

## Recommended architecture diagram

```text
SOURCE VIDEO
  │
  ├─ FFmpeg decode → adaptive frames: 2 fps base + shot boundaries + dense refinement
  ├─ PySceneDetect → shot boundaries
  ├─ DINOv2 → global embedding + 16x16 patch grid per frame
  ├─ Store: frame_id, t, shot_id, global_vec, patch_vecs, keypoints/features
  └─ FAISS index:
       • global frame vectors
       • patch vectors, keyed by (frame_id, patch_x, patch_y)

SHORT / DERIVED EDIT
  │
  ├─ FFmpeg decode → same adaptive schedule
  ├─ Shot detection + overlay/text-mask heuristic
  ├─ Layout analysis:
       • full-canvas region
       • automatic grid/panel proposals
       • center crop, left/right, top/bottom, 2x2, PiP hypotheses
  ├─ DINOv2 embeddings for:
       • whole frame
       • each panel/crop hypothesis
  │
  ▼
CANDIDATE RETRIEVAL
  ├─ FAISS top-K source frames per short frame/region
  ├─ Accept multiple source-time candidates
  └─ No reliance on ASR timestamp

TEMPORAL ASSOCIATION
  ├─ Temporal Hough voting over (short_t → source_t) offsets
  ├─ DTW / DP alignment per candidate source shot
  └─ Produces aligned source-time hypotheses

GEOMETRIC / REGIONAL VERIFICATION
  ├─ For top candidates only:
       • crop/affine hypothesis estimation
       • LightGlue or SIFT/AKAZE + RANSAC
       • panel-wise verification
  ├─ Score = match support, not inlier fraction alone
  └─ Require temporal support, not single-frame support

PROVENANCE TRACKING
  ├─ Per-frame evidence:
       source_score, inserted_score, region_scores, alignment_offset
  ├─ HMM/Viterbi smoothing:
       SOURCE_MATCH / INSERTED_VISUAL / UNKNOWN
  └─ Merge adjacent states into tracks:
       00:00–00:14 SOURCE
       00:14–00:21 INSERTED
       00:21–00:35 SOURCE
```


## Fixing the sampling failure

Do **not** sample uniformly and hope to hit a 2-second B-roll clip. Use a **guaranteed-coverage, coarse-to-fine schedule**:

1. **Base grid:** sample every 0.5 seconds, not every 2–5 seconds. For a 60-second short, this is only 120 frames.
2. **Shot-boundary frames:** always sample 2–4 frames around every detected cut.
3. **Low-confidence densification:** if a 1-second window has no strong source or insertion evidence, resample it at 5–10 fps.
4. **Retrieval-triggered densification:** if any frame in a window retrieves a source location with nontrivial similarity, densely sample ±1–2 seconds around it.
5. **ASR-prior sampling:** add dense samples around ASR-aligned times, but treat them as extra candidates—not exclusions.
6. **Minimum inspection contract:** every 2-second short interval must contain at least 2 independently embedded frames, plus boundary frames if a cut occurs nearby.

This directly addresses the observed “reviewed interval was never sampled” failure. The coarse-to-fine principle—coarse localization followed by fine-grained refinement within candidate windows—is well established in temporal grounding and video-analysis systems.[^1_19]

## What to replace

Replace these parts of your current system:

- **Expected-timestamp-only matching.** Replace with full-source FAISS retrieval.
- **Single frozen inlier-fraction gate.** Replace with a composite, temporally supported score.
- **Whole-canvas-only matching.** Replace with multi-hypothesis regional matching.
- **Sparse fixed sampling.** Replace with guaranteed 0.5 s base coverage plus adaptive densification.
- **Per-frame classification.** Replace with temporal evidence tracks and HMM/Viterbi segmentation.
- **ORB as the main matcher.** Keep it for cheap verification, but move serious verification to LightGlue/DISK or SIFT/AKAZE.


## What to keep

Keep:

- Cached frames and ASR alignment as **priors**.
- ORB/RANSAC as a **fast first-pass verifier**.
- Registered-appearance correlation as **one evidence channel**, not a gate.
- Human-reviewed examples as a **calibration/evaluation set**, not training data initially.
- Your temporal-consistency idea, but make it probabilistic and cut-aware.


## Three architectures

### A. Low-cost / fast

**Best for:** hundreds to a few thousand videos, CPU-first, fast iteration.

```text
Source: 1 fps + shot boundaries
  → SIFT/AKAZE descriptors + pHash/PDQ
  → FAISS or brute-force descriptor matching

Short: 2 fps guaranteed + adaptive densification
  → regional crops/panels
  → SIFT/AKAZE + RANSAC
  → temporal Hough voting
  → HMM smoothing
```

- **Solves:** exact/near copies, simple crops, stable panels.
- **Weakness:** overlays, grading, reframing, low-texture footage.
- **Compute:** mostly CPU; roughly minutes per video depending on length.
- **Use:** as a baseline and fallback, not the final system.


### B. Balanced — recommended

**Best for:** your production case.

```text
Source: DINOv2 ViT-S/16 at 1–2 fps + shot boundaries
  → global + patch FAISS indexes

Short: 2 fps base + adaptive densification
  → canvas + panel/crop hypotheses
  → DINOv2 global + patch retrieval
  → temporal Hough / DTW
  → LightGlue or SIFT/AKAZE verification on top candidates
  → HMM/Viterbi provenance tracks
```

- **Solves:** crop, resize, 9:16 reframing, overlays, split screens, missing ASR alignment, short B-roll.
- **Compute:** GPU for embedding extraction; retrieval and alignment are cheap.
- **Expected behavior:** much higher recall than your current system, with verification reserved for plausible candidates.


### C. High-accuracy

**Best for:** offline reanalysis, difficult disputes, final adjudication.

```text
Architecture B
  + DINOv2 ViT-B/14
  + LightGlue + DISK/ALIKED
  + LoFTR only for low-texture or ambiguous candidate pairs
  + multi-scale panel proposals
  + per-shot calibration
  + optional learned temporal scorer trained on reviewed examples
```

- **Solves:** hardest reframes, heavy overlays, split screens, low-texture footage.
- **Cost:** substantially more GPU time; use only on candidates that Architecture B marks `UNKNOWN` or low-confidence.
- **Do not** add a large VLM as the primary provenance engine. It is expensive, temporally coarse, and does not naturally give the per-frame/per-region correspondence evidence you need.


## Evidence scoring: avoid the gate failure

For each short frame or region, compute:

$$
S_{\text{source}} =
w_1 R_{\text{global}} +
w_2 R_{\text{patch}} +
w_3 G_{\text{geom}} +
w_4 T_{\text{seq}} +
w_5 A_{\text{asr}}
$$

Where:

- $R_{\text{global}}$: DINOv2 global-vector retrieval similarity.
- $R_{\text{patch}}$: best regional/patch retrieval similarity.
- $G_{\text{geom}}$: geometric support from LightGlue/SIFT/RANSAC.
- $T_{\text{seq}}$: whether neighboring frames support a consistent source-time trajectory.
- $A_{\text{asr}}$: ASR alignment prior, bounded so it can help but cannot veto.

Critical rule: **do not require a minimum inlier fraction**. Require a minimum combination of:

- absolute inlier/match count,
- temporal support across at least 2–3 nearby frames,
- consistent alignment offset,
- and regional retrieval support.

A true cropped source panel can have a low whole-frame inlier fraction but high absolute correspondence support and a stable temporal trajectory.

## Provenance track creation

For every short timestamp, maintain a state vector:

```text
t = 14.0s
canvas:       SOURCE 0.82, INSERTED 0.11, UNKNOWN 0.07
top_panel:    SOURCE 0.91, INSERTED 0.04, UNKNOWN 0.05
bottom_panel: SOURCE 0.08, INSERTED 0.79, UNKNOWN 0.13
source_time_estimate: 03:12.4
alignment_confidence: 0.88
```

Then run a three-state HMM/Viterbi pass with:

- high cost for rapid state flipping,
- lower cost at detected shot boundaries,
- `UNKNOWN` allowed only when evidence is genuinely weak,
- minimum track length of roughly 0.5–1.0 seconds,
- mandatory boundary review where state changes.

Output:

```text
00:00–00:14  SOURCE_MATCH
00:14–00:21  INSERTED_VISUAL
00:21–00:35  SOURCE_MATCH
TOP PANEL:    SOURCE_MATCH
BOTTOM PANEL: INSERTED_VISUAL
```


## Expected performance

Do not expect a public benchmark number to transfer directly: your edits include editorial overlays, reframing, split screens, and inserted stills. But the architecture should materially outperform your current 0/19 holdout result because it changes the task from **timestamp-constrained frame matching** to **open temporal retrieval plus verification**.

Practical expectations after calibration:

- **Near-full-frame source usage:** high precision and recall.
- **Cropped/reframed source usage:** strong, especially with patch retrieval and LightGlue.
- **Split-screen source usage:** good if panel proposals are generated; this is the hardest ordinary case.
- **1–2 second B-roll:** detectable only with guaranteed dense sampling; this is why the 0.5 s base grid matters.
- **Inserted still images:** usually easier than B-roll because they produce many consecutive near-identical frames with no source support.
- **Camera changes within source footage:** handled by shot-aware alignment; a source camera change should not be classified as insertion if its frames retrieve the source at a consistent, contiguous time.


## Compute estimate

For a 60-second short and a 20-minute source:


| Stage | Architecture B estimate |
| :-- | --: |
| Source frames at 1–2 fps | 1,200–2,400 frames |
| DINOv2 ViT-S/16 embedding | GPU seconds to low GPU minutes |
| FAISS index size | Roughly 1,200–2,400 global vectors plus patch vectors |
| Short frames at 2 fps + densification | 150–400 frames |
| Regional hypotheses | 1 canvas + 3–8 panel/crop hypotheses |
| LightGlue verification | Only top candidates; seconds to low minutes |
| Temporal alignment / HMM | Negligible |

For thousands of videos, batch GPU embedding overnight or on a small GPU worker; retrieval and track construction remain inexpensive.

## Staged implementation plan

### Stage 1 — Rebuild evaluation first

1. Convert your 19 holdout cases into timestamp-level labels: source interval, inserted interval, and region where applicable.
2. Add at least 20–50 more reviewed examples, especially short B-roll and split-screen cases.
3. Measure **temporal IoU**, not only interval classification accuracy.
4. Report recall at 1-second and 2-second inserted-segment lengths.

Without this, you will again optimize thresholds against the wrong objective.

### Stage 2 — Replace timestamp matching with retrieval

1. Extract DINOv2 global embeddings from source frames at 1–2 fps.
2. Build a FAISS index.
3. For every short frame, retrieve top-K source frames.
4. Plot `short_time → best source_time` and `short_time → similarity`.
5. Run temporal Hough voting over the offset.

This alone should eliminate most “ASR alignment unavailable/wrong” failures.

### Stage 3 — Add guaranteed temporal coverage

1. Change sampling to 0.5 s base.
2. Always sample around cuts.
3. Densify windows with weak or conflicting evidence.
4. Enforce the minimum two-frames-per-2-seconds contract.

### Stage 4 — Add regional matching

1. Generate canvas, center-crop, vertical halves, horizontal halves, thirds, quadrants, and PiP hypotheses.
2. Embed each region separately.
3. Retrieve independently per region.
4. Fuse region evidence only after regional retrieval.

### Stage 5 — Replace hard gates with verification + tracks

1. Use LightGlue or SIFT/AKAZE only on retrieved candidates.
2. Replace inlier-fraction gates with absolute support + temporal consistency.
3. Add HMM/Viterbi smoothing.
4. Emit continuous provenance tracks.

### Stage 6 — Calibrate and selectively escalate

1. Calibrate thresholds on reviewed data.
2. Route low-confidence or conflicting cases to Architecture C.
3. Use LoFTR only for a small set of hard, low-texture, high-value candidates.

## What will most likely work on IDEOGEN

**Architecture B is most likely to work.** Your failures are not caused by lack of a bigger model; they are caused by:

- timestamp-constrained matching,
- insufficient temporal coverage,
- whole-frame-only evidence,
- brittle geometric gates,
- and per-frame rather than track-level decisions.

The first things to test, in order:

1. **DINOv2 ViT-S/16 global + patch retrieval** — [github.com/facebookresearch/dinov2](https://github.com/facebookresearch/dinov2)[^1_11]
2. **FAISS retrieval + temporal Hough voting** — no model dependency, directly fixes alignment failure.
3. **LightGlue with DISK or ALIKED** — [github.com/cvg/lightglue](https://github.com/cvg/lightglue)[^1_18]
4. **PySceneDetect** for cut-aware sampling and track boundaries.
5. **TMK+PDQF as a cheap baseline**, not the main system — [facebook/ThreatExchange hashing](https://github.com/facebook/ThreatExchange/tree/main/hashing)[^1_8][^1_9]
6. **VCDB-style evaluation** for partial-copy localization — [VCDB paper](https://link.springer.com/article/10.1007/978-3-319-10593-2_24)[^1_15]

Be especially skeptical of CLIP/SigLIP, ImageBind, VideoMAE, and InternVideo for the core matcher. They may help with semantic retrieval, but your problem is **visual provenance**: which pixels/regions came from the source, at what time, under what crop. DINOv2 patch features plus local geometric verification are much closer to that requirement than a video-level semantic embedding.

<span style="display:none">[^1_20][^1_21][^1_22][^1_23][^1_24][^1_25][^1_26][^1_27][^1_28][^1_29][^1_30][^1_31][^1_32][^1_33][^1_34][^1_35][^1_36][^1_37][^1_38][^1_39][^1_40][^1_41][^1_42][^1_43]</span>

<div align="center">⁂</div>

[^1_1]: https://openaccess.thecvf.com/content/WACV2022/papers/Tan_A_Fast_Partial_Video_Copy_Detection_Using_KNN_and_Global_WACV_2022_paper.pdf

[^1_2]: https://openaccess.thecvf.com/content/WACV2022/html/Tan_A_Fast_Partial_Video_Copy_Detection_Using_KNN_and_Global_WACV_2022_paper.html

[^1_3]: https://link.springer.com/article/10.1007/s11042-018-6345-2?error=cookies_not_supported\&code=75080441-eadb-4697-bb7d-e705163ea216

[^1_4]: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0166047

[^1_5]: https://www.computer.org/csdl/journal/bd/2016/01/07416633/13rRUzpQPNq

[^1_6]: https://pypi.org/project/videohash/2.0.2/

[^1_7]: https://github.com/akamhy/videohash

[^1_8]: https://ar5iv.labs.arxiv.org/html/1912.07745

[^1_9]: https://www.mdpi.com/2624-800X/5/4/92

[^1_10]: https://raw.githubusercontent.com/facebookresearch/dinov2/main/README.md

[^1_11]: https://github.com/facebookresearch/dinov2

[^1_12]: https://github.com/facebookresearch/dinov2/blob/main/MODEL_CARD.md?plain=1

[^1_13]: https://dinov2.com/

[^1_14]: https://github.com/RueRC/dinov2/blob/main/MODEL_CARD.md

[^1_15]: https://link.springer.com/chapter/10.1007/978-3-319-10593-2_24?error=cookies_not_supported\&code=19241aa9-e516-48c5-84b1-0537ba4fb648

[^1_16]: https://link.springer.com/content/pdf/10.1007/978-3-319-10593-2_24.pdf

[^1_17]: https://arxiv.org/pdf/1809.04094v2.pdf

[^1_18]: https://github.com/cvg/lightglue

[^1_19]: https://arxiv.org/html/2506.18883v1

[^1_20]: https://www.cs.sfu.ca/~mhefeeda/Papers/mmsys12-Cameron.pdf

[^1_21]: https://hal.science/hal-03638514/file/ICIAP2021.pdf

[^1_22]: https://arxiv.org/pdf/2108.01817v1.pdf

[^1_23]: https://github.com/cvg/glue-factory

[^1_24]: https://github.com/cvg/glue-factory/blob/main/README.md

[^1_25]: https://github.com/facebookresearch/videoalignment

[^1_26]: https://www.studocu.com/row/document/peking-university/宏观经济学-macroeconomics/lightglue-efficient-local-feature-matching-at-light-speed-iccv-2023/119517339?origin=related-document

[^1_27]: https://github.com/aerialroboticsgroup/forest-vo

[^1_28]: https://link.springer.com/chapter/10.1007/978-3-030-58517-4_30?error=cookies_not_supported\&code=ea7cc897-8c86-4902-b933-211b5587e70c

[^1_29]: https://openaccess.thecvf.com/content/CVPR2021/papers/Kahatapitiya_Coarse-Fine_Networks_for_Temporal_Activity_Detection_in_Videos_CVPR_2021_paper.pdf

[^1_30]: https://arxiv.org/html/2304.03378

[^1_31]: https://arxiv.org/html/2508.04369v4

[^1_32]: https://arxiv.org/pdf/2308.04834v2.pdf

[^1_33]: https://hysenlabs.com/projects/facebookresearch-dinov2

[^1_34]: https://github.com/mabingqi1/DINOv2/blob/main/MODEL_CARD.md

[^1_35]: https://github.com/AI-Machine-Vision-Lab/dinov2-Learning-Robust-Visual-Features-without-Supervision/blob/main/MODEL_CARD.md

[^1_36]: https://github.com/huggingface/transformers/blob/v5.19.0/src/transformers/models/dinov2/modeling_dinov2.py

[^1_37]: https://openaccess.thecvf.com/content/CVPR2023W/L3D-IVU/papers/Kordopatis-Zilos_Self-Supervised_Video_Similarity_Learning_CVPRW_2023_paper.pdf

[^1_38]: https://openaccess.thecvf.com/content_cvpr_2018/papers/Baraldi_LAMV_Learning_to_CVPR_2018_paper.pdf

[^1_39]: https://arxiv.org/html/2203.02654v2

[^1_40]: https://arxiv.org/pdf/2306.09489.pdf

[^1_41]: https://www.semanticscholar.org/paper/VCDB:-A-Large-Scale-Database-for-Partial-Copy-in-Jiang-Jiang/538101a20ea7f125c673b076409b75fa637493a0

[^1_42]: https://github.com/akamhy/videohash/wiki

[^1_43]: https://www.libhunt.com/r/videohash


---

# continue searching more

Additional research strengthens the earlier recommendation, but changes one important detail: **SSCD deserves a first-class role alongside DINOv2**. SSCD was explicitly trained for image copy detection under transformations, produces compact 512-D descriptors, and has pretrained checkpoints; it is likely a better cheap retrieval fingerprint than generic DINOv2 global embeddings, while DINOv2 patch tokens remain better for regional/split-screen evidence.[^2_1][^2_2][^2_3]

## New high-value findings

### 1. VCSL is the closest public benchmark

**VCSL (Video Copy Segment Localization)** is a CVPR 2022 benchmark with roughly 160,000 realistic copied-video pairs and more than 280,000 localized copy-segment pairs, with start/end timestamps. That is much closer to IDEOGEN’s task than whole-video near-duplicate detection.[^2_4][^2_5][^2_6]

- Repo: [github.com/alipay/VCSL](https://github.com/alipay/VCSL)[^2_4]
- It evaluates **segment-level precision/recall**, not merely “is this video a copy?”[^2_6]
- Use its evaluation logic as a template: build a similarity matrix between short and source frame features, derive a temporal alignment, then evaluate predicted copied intervals against ground truth.[^2_6]

**Implication:** your primary offline metric should be temporal IoU / segment-level precision-recall, with separate buckets for full-frame copies, cropped/reframed copies, split-screen source usage, and short inserted B-roll.

### 2. TransVCL validates the retrieve-then-align design

**TransVCL** is an AAAI 2023 video-copy-localization model that combines:

1. frame-level features,
2. a Transformer feature-enhancement stage,
3. a correlation/softmax similarity matrix,
4. and a temporal alignment module that outputs copied segment boundaries and confidence.[^2_7][^2_8]

- Repo: [github.com/transvcl/TransVCL](https://github.com/transvcl/TransVCL)[^2_8]
- License: MIT.[^2_9]
- It provides pretrained models and returns temporal boundaries plus confidence scores.[^2_8]

**Implication:** do not build a learned end-to-end alignment model first. But TransVCL is worth testing as a **temporal-alignment component** after you have frame features. Its architecture confirms that frame-level features plus similarity-matrix alignment are the correct backbone for continuous source/inserted tracks.[^2_7]

### 3. Meta’s Video Similarity Challenge confirms the descriptor format

Meta’s challenge used up to **one 512-D descriptor per second**, compared by inner product, then aligned descriptor sequences to recover copied time ranges.[^2_10][^2_11][^2_12][^2_13]

This is essentially the production-scale version of your problem:

```text
short descriptor sequence  →  source descriptor sequence
        → similarity matrix
        → temporal alignment
        → copied segment localization
```

**Implication:** your first production representation can be extremely simple: **one SSCD or DINOv2 vector per 0.5–1.0 second**, plus regional vectors. You do not need to begin with patch-level retrieval everywhere.

### 4. SSCD is a stronger cheap fingerprint than expected

SSCD is a self-supervised descriptor specifically designed for image copy detection; its models emit L2-normalized 512-D descriptors, with a 1024-D large variant also available.[^2_2][^2_3][^2_1]

- Repo: [github.com/facebookresearch/sscd-copy-detection](https://github.com/facebookresearch/sscd-copy-detection)[^2_2]
- It is designed to be robust to common copy transformations, unlike generic classification embeddings.[^2_1]
- It is image-level, so it does not solve temporal alignment or panel attribution by itself.[^2_1]

**Implication:** use SSCD as the **primary whole-frame/region retrieval fingerprint**, and DINOv2 patch tokens as the **regional disambiguation layer**.

## Revised method ranking

| Rank | Component | Role | Why |
| --: | :-- | :-- | :-- |
| 1 | SSCD | Whole-frame and region candidate retrieval | Purpose-built for transformed image-copy matching; compact 512-D descriptors and pretrained weights. [^2_1][^2_2] |
| 2 | DINOv2 patch tokens | Split-screen, PiP, crop, and regional verification | Patch tokens retain spatial structure and support localized correspondence-style analysis. [^2_14][^2_15][^2_16] |
| 3 | Temporal Hough + DTW/DP | Recover source-time mapping without trusting ASR | Recovers a consistent `short_t → source_t` mapping from noisy frame matches. |
| 4 | LightGlue + DISK/ALIKED | Final geometric verification | Strong learned matcher; Apache-2.0 code and pretrained weights. [^2_17] |
| 5 | TransVCL-style alignment | Optional learned temporal refinement | Directly outputs copied segment boundaries from frame-feature similarity matrices. [^2_8][^2_7] |
| 6 | TMK+PDQF / vPDQ | Cheap prefilter and baseline | Designed for high-scale video hashing; BSD-licensed Meta implementation. [^2_18][^2_19][^2_20] |
| 7 | SIFT/AKAZE + RANSAC | CPU fallback verifier | Useful where GPU inference is unavailable. |
| 8 | LoFTR | Selective hard-case verifier | Dense matching for low-texture or geometrically difficult pairs; too expensive as default. |

## Updated strongest architecture

The refined recommendation is now:

**SSCD retrieval → DINOv2 regional evidence → temporal alignment → LightGlue verification → HMM provenance tracks.**

### Revised pipeline

```text
SOURCE VIDEO
  │
  ├─ FFmpeg/PyAV decode
  ├─ PySceneDetect shot boundaries
  ├─ Adaptive frames:
  │    • 1 fps baseline
  │    • ±0.5 s around every shot boundary
  │    • 4–8 fps in low-confidence or high-motion windows
  │
  ├─ For each frame:
  │    • SSCD 512-D global descriptor
  │    • DINOv2 ViT-S/16 patch-token grid
  │    • optional ORB/AKAZE descriptors
  │
  └─ Indexes:
       • FAISS: SSCD frame vectors
       • FAISS: DINOv2 patch vectors
       • SQLite/Parquet: frame metadata, shot IDs, timestamps

SHORT EDIT
  │
  ├─ Same adaptive frame schedule, but 2 fps minimum
  ├─ Shot detection
  ├─ Region hypotheses:
  │    • full canvas
  │    • 9:16 center crop
  │    • top/bottom, left/right halves
  │    • thirds, quadrants
  │    • PiP / overlay-masked regions
  │
  ├─ SSCD descriptor for every region hypothesis
  ├─ DINOv2 patch descriptors for ambiguous regions
  │
  ▼
STAGE 1 — CHEAP RETRIEVAL
  ├─ FAISS top-K source frames per short frame/region
  ├─ Use SSCD cosine similarity
  └─ Keep top 20–50 candidates, not one best match

STAGE 2 — TEMPORAL ASSOCIATION
  ├─ For each short frame, retain multiple source-time candidates
  ├─ Temporal Hough vote on offset:
  │      offset = source_t - short_t
  ├─ DP/DTW refinement within each candidate source shot
  └─ Output aligned source-time hypotheses

STAGE 3 — REGIONAL EVIDENCE
  ├─ For split-screen/PiP candidates:
  │    • DINOv2 patch-to-patch similarity
  │    • regional SSCD retrieval
  │    • panel-wise temporal consistency
  └─ Do not force agreement between canvas and panel evidence

STAGE 4 — GEOMETRIC VERIFICATION
  ├─ Run only on top temporal candidates
  ├─ LightGlue + DISK/ALIKED, or SIFT/AKAZE on CPU
  ├─ Estimate crop/scale/affine transform
  ├─ Score absolute correspondence support and temporal stability
  └─ Reject single-frame geometric outliers, not whole temporal tracks

STAGE 5 — PROVENANCE TRACKS
  ├─ Per-frame/per-region evidence vector
  ├─ HMM/Viterbi smoothing
  ├─ Shot-aware state transitions
  └─ Output:
       00:00–00:14 SOURCE_MATCH
       00:14–00:21 INSERTED_VISUAL
       00:21–00:35 SOURCE_MATCH
```


## More precise component guidance

### SSCD

**Use first.** It is the best replacement for your current perceptual-fingerprint layer.

- **Failure class solved:** crop, resize, compression, mild photometric change, and transformed still/image copies.
- **Crop/reframe:** yes, by design intent; still verify regionally.
- **Region/split screen:** yes if applied to panel crops, not just full canvas.
- **Temporal localization:** indirectly, through one descriptor per sampled time.
- **Compute:** GPU preferred; ResNet-50 backbone is modest.
- **Storage:** 512 floats per frame/region; about 2 KB per descriptor in float32.
- **License:** check the repository license before commercial deployment; the paper/code repo is Meta research code.[^2_2][^2_1]
- **Pretrained weights:** yes, including 512-D and 1024-D variants.[^2_3][^2_2]
- **Overlays/captions:** better than pHash, but still mask obvious text/graphic overlays before embedding when possible.
- **Dense frames required:** no; 1–2 fps is usually enough for retrieval, with densification around ambiguous windows.
- **Cached embeddings:** yes; this is one of its biggest advantages.


### DINOv2

**Use for regional evidence, not as the only global fingerprint.**

- **Failure class solved:** split-screen ambiguity, partial visible source content, PiP, unusual crops.
- **Crop/reframe:** strong at patch level.
- **Region/split screen:** strongest option in the stack.
- **Temporal localization:** through frame-level nearest neighbors and sequence alignment.
- **Compute:** GPU for extraction; ViT-S/16 is practical.
- **Storage:** much larger than SSCD if storing all patch tokens; store patch vectors only for source frames and selected short frames, or use dimensionality reduction.
- **License:** Apache-2.0 code; model weights have a separate FAIR noncommercial research license, so **check licensing carefully for production use**.[^2_21][^2_22]
- **Overlays/captions:** patch features help isolate clean source regions from caption/overlay areas.
- **Camera changes:** handled by shot-aware temporal alignment; a source camera change should produce a new aligned source-time segment, not an insertion label.


### TMK+PDQF and vPDQ

**Use as a baseline and cheap prefilter, not the decision engine.**

Meta describes TMK+PDQF as producing 256 KB video signatures, while vPDQ determines matching based on shared similar frames. Both are BSD-licensed in the ThreatExchange repository.[^2_19][^2_20][^2_23]

- **Best use:** detect obvious full-frame copies before expensive analysis.
- **Weakness:** insufficient for regional provenance, 9:16 reframing, split screens, and fine temporal track output.
- **Do not** let it veto a candidate found by SSCD/DINOv2 + LightGlue.


### TransVCL

**Test after the retrieval baseline works.**

- **Use case:** replace hand-tuned temporal Hough/DP with a learned alignment model.
- **Input:** frame-level features; it builds a similarity matrix and localizes copied segments.[^2_7][^2_8]
- **Advantage:** returns temporal boundaries and confidence directly.[^2_8]
- **Risk:** its training distribution may not include your specific editorial transformations, split screens, or inserted stills.
- **Recommendation:** use it as an **A/B replacement for Stage 2**, not as the entire system.


## Better evaluation protocol

Your previous holdout evaluation was too coarse. Evaluate four separate capabilities:


| Capability | Metric | Minimum useful test |
| :-- | :-- | :-- |
| Temporal localization | Segment-level precision, recall, temporal IoU | VCSL-style evaluation [^2_6] |
| Short B-roll detection | Recall at 1 s and 2 s inserted segments | Guaranteed 0.5 s sampling |
| Reframed source detection | Recall on cropped/9:16 source intervals | SSCD + regional DINOv2 |
| Split-screen attribution | Panel-level accuracy | Top/bottom and left/right labels |
| Calibration quality | `UNKNOWN` rate vs error rate | `UNKNOWN` should be rare and informative |

A useful acceptance target:

- **Source-native temporal IoU:** >0.75 on full-frame and cropped source intervals.
- **Inserted B-roll recall:** >0.80 for segments ≥2 seconds.
- **False SOURCE rate on inserted B-roll:** low enough that abstention is not doing the work.
- **`UNKNOWN` rate:** ideally under 10–15% after calibration; your current 0/19 correct, all-`UNKNOWN` result indicates the decision layer, not just thresholds, is broken.


## Revised first experiments

Run these in order; each is cheap and diagnostic.

### Experiment 1 — SSCD-only temporal retrieval

1. Extract SSCD at 1 fps from source, 2 fps from short.
2. For each short frame, retrieve top-20 source frames.
3. Plot best similarity and source-time candidates over short time.
4. Apply temporal Hough voting.
5. Evaluate temporal IoU against reviewed labels.

**Question answered:** does open retrieval alone fix the ASR-alignment failure?

### Experiment 2 — Regional SSCD

1. Add center-crop, halves, thirds, quadrants, and PiP hypotheses.
2. Retrieve independently per region.
3. Compare canvas-only vs best-region evidence.

**Question answered:** does this fix the 64 canvas/panel conflicts?

### Experiment 3 — DINOv2 patch verification

1. For ambiguous regions, compute DINOv2 patch similarity between short region and retrieved source frame.
2. Use patch similarity to decide which panel is source-native.
3. Do not use it as the sole global decision.

**Question answered:** does patch-level evidence resolve split-screen attribution?

### Experiment 4 — LightGlue verification

1. For the top 3–5 temporal candidates per segment, run LightGlue.
2. Replace inlier-fraction gating with absolute match support + temporal support.
3. Compare against ORB/RANSAC.

**Question answered:** does learned matching recover the 41-inlier / 99.76%-correlation true positive your old gate rejected?

### Experiment 5 — TransVCL alignment

1. Feed SSCD or DINOv2 frame features into TransVCL.
2. Compare its segment boundaries with temporal Hough + DP.
3. Keep whichever is more robust on your labeled holdout.

**Question answered:** is learned temporal alignment worth the integration cost?

## Critical cautions

- **Do not use VideoHash as a core component.** It targets near-duplicate videos and produces a 64-bit whole-video hash; that is too coarse for partial-copy localization and regional provenance.[^2_24][^2_25][^2_26]
- **Do not trust ASR alignment as a gate.** Use it only to add candidate samples or as a small prior term.
- **Do not fuse canvas and panel evidence by averaging.** A split screen can be half source and half inserted; keep separate region tracks and reconcile them only at the final reporting layer.
- **Do not use a single inlier-fraction threshold.** Use absolute support, temporal persistence, and regional consistency.
- **Do not deploy DINOv2 weights commercially without checking the license.** The code is Apache-2.0, but the published weights carry a FAIR noncommercial research license according to the repository.[^2_22][^2_21]
- **Do not add a VLM.** It may describe “this looks like the same scene,” but it will not give you the frame-time correspondence, crop transform, and panel-level provenance your pipeline needs.


## Updated final recommendation

For IDEOGEN, the most likely successful system is:

1. **SSCD embeddings at 1–2 fps** for cheap, transformation-tolerant candidate retrieval.[^2_1][^2_2]
2. **Guaranteed 0.5 s short-video sampling**, with dense refinement around cuts and low-confidence windows.
3. **Multi-region SSCD retrieval** for crop, 9:16, PiP, and split-screen hypotheses.
4. **Temporal Hough voting + DP/DTW** to recover source-time alignment without relying on ASR.
5. **DINOv2 patch evidence** for ambiguous regional/split-screen cases.[^2_14][^2_16]
6. **LightGlue + DISK/ALIKED** for final geometric verification, using absolute and temporal support rather than inlier fraction.[^2_17]
7. **HMM/Viterbi track smoothing** to output continuous `SOURCE_MATCH` / `INSERTED_VISUAL` / `UNKNOWN` intervals.
8. **VCSL-style segment-level evaluation** from the beginning.[^2_4][^2_6]

The first repos to clone and test are:

- [facebookresearch/sscd-copy-detection](https://github.com/facebookresearch/sscd-copy-detection) — primary retrieval fingerprint.[^2_2]
- [facebookresearch/dinov2](https://github.com/facebookresearch/dinov2) — patch-level regional evidence.[^2_22]
- [cvg/lightglue](https://github.com/cvg/lightglue) — geometric verification.[^2_17]
- [alipay/VCSL](https://github.com/alipay/VCSL) — evaluation protocol and segment-localization benchmark.[^2_4]
- [transvcl/TransVCL](https://github.com/transvcl/TransVCL) — optional learned temporal alignment.[^2_8]
- [facebook/ThreatExchange](https://github.com/facebook/ThreatExchange) — TMK+PDQF/vPDQ baseline and prefilter.[^2_19]

<span style="display:none">[^2_27][^2_28][^2_29][^2_30][^2_31][^2_32][^2_33][^2_34][^2_35][^2_36][^2_37][^2_38][^2_39][^2_40][^2_41][^2_42][^2_43][^2_44][^2_45][^2_46][^2_47][^2_48][^2_49][^2_50][^2_51]</span>

<div align="center">⁂</div>

[^2_1]: https://openaccess.thecvf.com/content/CVPR2022/papers/Pizzi_A_Self-Supervised_Descriptor_for_Image_Copy_Detection_CVPR_2022_paper.pdf

[^2_2]: https://github.com/facebookresearch/sscd-copy-detection

[^2_3]: https://github.com/facebookresearch/sscd-copy-detection/blob/main/README.md

[^2_4]: https://github.com/alipay/VCSL

[^2_5]: https://opendatalab.com/OpenDataLab/VCSL_Video_Copy_SegmentLocalization

[^2_6]: https://github.com/alipay/VCSL/blob/main/run_video_eval.py

[^2_7]: https://arxiv.org/html/2211.13090v2

[^2_8]: https://github.com/transvcl/TransVCL

[^2_9]: https://github.com/transvcl

[^2_10]: https://www.drivendata.org/competitions/101/meta-video-similarity-descriptor/

[^2_11]: https://www.drivendata.org/competitions/184/competition-meta-vsc-descriptor-p2/page/754/

[^2_12]: https://www.drivendata.org/competitions/101/meta-video-similarity-descriptor/page/580/

[^2_13]: https://mixpeek.com/research/video-similarity-challenge

[^2_14]: https://dinov2.com/

[^2_15]: https://github.com/RueRC/dinov2/blob/main/MODEL_CARD.md

[^2_16]: https://github.com/facebookresearch/dinov2/blob/main/MODEL_CARD.md?plain=1

[^2_17]: https://github.com/cvg/lightglue

[^2_18]: https://about.fb.com/news/2019/08/open-source-photo-video-matching/

[^2_19]: https://github.com/facebook/ThreatExchange

[^2_20]: https://github.com/facebook/ThreatExchange/blob/main/README.md

[^2_21]: https://raw.githubusercontent.com/facebookresearch/dinov2/main/README.md

[^2_22]: https://github.com/facebookresearch/dinov2

[^2_23]: https://github.com/facebook/ThreatExchange/blob/443542c1/README.md?plain=1

[^2_24]: https://pypi.org/project/videohash/2.0.2/

[^2_25]: https://github.com/akamhy/videohash/wiki

[^2_26]: https://github.com/akamhy/videohash

[^2_27]: https://openaccess.thecvf.com/content/WACV2025/papers/Rahman_Frame_by_Familiar_Frame_Understanding_Replication_in_Video_Diffusion_Models_WACV_2025_paper.pdf

[^2_28]: https://www.sciencedirect.com/science/article/abs/pii/S092523121200687X

[^2_29]: https://arxiv.org/html/2401.00463v1

[^2_30]: https://hal.science/hal-04376640v1/file/2304.07193.pdf

[^2_31]: https://arxiv.org/html/2405.14529v2

[^2_32]: https://arxiv.org/html/2605.20821v1

[^2_33]: https://github.com/mr-lz/VCSL/blob/main/README.md

[^2_34]: https://www.alphaxiv.org/abs/2304.07193

[^2_35]: https://github.com/XP-PY/llm-prep-2026/blob/main/docs/Model_Zoo/Vision_Models/DINOv2.md

[^2_36]: https://github.com/guozihang/awesome-video-copy-localization

[^2_37]: https://arxiv.org/pdf/1912.07745v1.pdf

[^2_38]: https://arxiv.org/pdf/2304.11964.pdf

[^2_39]: https://ar5iv.labs.arxiv.org/html/2305.15679

[^2_40]: https://github.com/fkatada/meta-ThreatExchange

[^2_41]: https://github.com/facebook/ThreatExchange/blob/main/LICENSE

[^2_42]: https://arxiv.org/html/2202.10261v2

[^2_43]: https://arxiv.org/html/2401.04136v2

[^2_44]: https://arxiv.org/html/2407.03463v1

[^2_45]: https://arxiv.org/html/2405.17928v5

[^2_46]: https://www.drivendata.org/competitions/group/meta-video-similarity/

[^2_47]: https://www.drivendata.org/competitions/185/competition-meta-vsc-matching-p2/

[^2_48]: https://sites.google.com/view/vcdw2023/video-similarity-challenge

[^2_49]: https://huggingface.co/birder-project/sscd_resnext_101_c1

[^2_50]: https://arxiv.org/html/2203.02654v2

[^2_51]: https://arxiv.org/pdf/2306.09489.pdf


---

# search more

The additional search materially sharpens the recommendation. The strongest external evidence now says: use **frame-level copy-detection descriptors**, explicitly handle **collages/stacked video by extracting per-region descriptors**, normalize scores against a background distribution, then run **temporal-network or DP alignment** on the frame-to-frame similarity matrix. That is almost exactly the architecture IDEOGEN needs, and it is validated at production scale by Meta’s Video Similarity Challenge.[^3_1]

## Most important new evidence

### 1. Meta’s benchmark matches your failure modes

Meta’s 2023 Video Similarity Dataset and Challenge explicitly targets **partial video copy detection and localization**, including queries that contain only a fraction of reference footage and require predicted `(query_start, query_end, reference_start, reference_end)` intervals.[^3_1]

Its transformation list is unusually close to IDEOGEN:

- crop, padding, rotation, flip, aspect-ratio change, rescale;
- brightness/color/grayscale changes;
- emojis, text, and frame overlays;
- horizontal/vertical video stacking;
- screenshot overlays;
- multi-video grids (“rooms”);
- blur, noise, pixelization, encoding changes, blending;
- speed changes and temporal decimation;
- multiple copied segments from one or more references.[^3_1]

Critically, Meta’s analysis found that the hardest transformations are **crop, screenshot overlays, and frames mixed from multiple videos**—precisely the cases where your canvas-level ORB/RANSAC pipeline failed.[^3_1]

### 2. The winning systems do not use video-level embeddings

Across the top submissions, every finalist used **frame-level features**, not a single video-level embedding. The challenge paper explicitly notes that video-level aggregation is less effective for partial-copy detection because irrelevant content pollutes the representation.[^3_1]

The common winning pattern was:

```text
frame descriptors
  → query-reference similarity matrix
  → temporal network / alignment
  → copied segment boxes + confidence
```

This validates replacing your “expected aligned timestamp” matcher with a full similarity-matrix alignment stage.[^3_2][^3_3][^3_1]

### 3. Split screens need region descriptors, not canvas descriptors

The third-place LINE CVL solution handled spatially concatenated videos by splitting each frame into fixed regions and extracting **one descriptor per region**, stored with repeated timestamps. It then concatenated adjacent frame descriptors and applied PCA for temporal context.[^3_1]

This is direct evidence for your split-screen requirement:

- Do **not** rely on a whole-canvas descriptor.
- Do **not** average panel evidence.
- Extract independent descriptors for each plausible panel/crop region.
- Let each region produce its own temporal match track.
- Reconcile panel tracks only at the final provenance-reporting layer.[^3_1]


### 4. Score normalization matters more than expected

Meta’s SSCD baseline found that plain L2-normalized SSCD descriptors can produce spurious matches on low-content frames, such as solid-color frames. Their fix was **score normalization**: subtract a background-similarity term computed against negative/reference frames.[^3_1]

For IDEOGEN, this matters because shorts often contain:

- black bars,
- solid-color transition cards,
- caption-only frames,
- blurred backgrounds,
- low-texture B-roll,
- static logos or end cards.

Without normalization, these can create false `SOURCE_MATCH` evidence or destabilize temporal alignment.[^3_1]

### 5. The best VCL solution used a two-stage align-refine design

The first-place VSC22 solution, publicly available at [FeipengMa6/VSC22-Submission](https://github.com/FeipengMa6/VSC22-Submission), won both the Descriptor and Matching tracks and is MIT licensed.[^3_4]

Its matching approach is described as a **similarity-alignment model for video-copy segment matching**: first align, then refine. The repository explicitly says its matching solution depends on descriptor-track results, confirming the practical two-stage design:

1. cheap descriptor-based candidate detection;
2. stronger temporal alignment/localization only for candidate pairs.[^3_5][^3_4]

This is the right cost model for IDEOGEN: do not run expensive geometric verification on every frame; run it only after retrieval and temporal alignment nominate a candidate source interval.

## Revised architecture: highest-confidence version

```text
SOURCE VIDEO
  │
  ├─ Decode + shot detection
  ├─ Adaptive frames: 1 fps base; dense around cuts/low-confidence windows
  │
  ├─ Whole-frame SSCD descriptor
  ├─ Regional SSCD descriptors:
  │    • center crop
  │    • halves / thirds / quadrants
  │    • PiP and overlay-masked regions
  ├─ DINOv2 patch tokens for ambiguous regions
  └─ FAISS indexes:
       • global SSCD
       • regional SSCD
       • DINOv2 patch vectors

SHORT EDIT
  │
  ├─ 2 fps guaranteed base sampling
  ├─ Shot detection
  ├─ Collage / stacked-video detection
  ├─ Region proposals + per-region descriptors
  │
  ▼
STAGE 1 — RETRIEVAL
  ├─ SSCD top-K source frames per short frame and per region
  ├─ Background score normalization
  └─ Keep multiple candidates, never one expected timestamp

STAGE 2 — SIMILARITY MATRIX
  ├─ Build S[short_frame, source_frame]
  ├─ Build separate S for each region hypothesis
  └─ Preserve multiple diagonal bands / alignment hypotheses

STAGE 3 — TEMPORAL ALIGNMENT
  ├─ Temporal Hough voting for a fast prior
  ├─ Dynamic Programming / DTW for flexible alignment
  ├─ Optional Temporal Network for graph-based segment extraction
  └─ Output candidate copied intervals with confidence

STAGE 4 — REGIONAL RESOLUTION
  ├─ For split screens, retain independent panel tracks
  ├─ Use DINOv2 patch similarity only where SSCD is ambiguous
  └─ Do not force panel agreement with whole-canvas evidence

STAGE 5 — GEOMETRIC VERIFICATION
  ├─ LightGlue/DISK or SIFT/AKAZE on top candidates only
  ├─ Estimate crop/scale/affine transform
  ├─ Use absolute support + temporal persistence
  └─ Never reject a track because of one frame’s low inlier fraction

STAGE 6 — PROVENANCE TRACKS
  ├─ HMM/Viterbi over SOURCE / INSERTED / UNKNOWN
  ├─ Shot-aware transitions
  └─ Output continuous time intervals and panel-level labels
```


## What the Meta results change

| Earlier recommendation | Updated recommendation | Reason |
| :-- | :-- | :-- |
| DINOv2 global embeddings as main retrieval | **SSCD as main retrieval; DINOv2 for regional disambiguation** | SSCD is purpose-built for copy detection and was the challenge baseline; DINOv2 patch tokens are better reserved for split-screen/PiP ambiguity. [^3_1][^3_6] |
| Generic temporal Hough + DTW | **Temporal Network or align-refine model as the main localizer**, with Hough/DP as fallback | Top challenge systems used temporal networks on the frame similarity matrix; the first-place solution used an align-refine approach. [^3_1][^3_4] |
| Simple regional crops | **Explicit collage/stack detection and per-region descriptors** | LINE CVL explicitly split frames into regions for stacked videos and extracted separate descriptors. [^3_1] |
| Plain cosine similarity | **Background-normalized similarity** | Prevents false matches from blank, caption, logo, and low-texture frames. [^3_1] |
| Single global provenance track | **Separate canvas and panel tracks, reconciled at output** | Mixed-frame and stacked-video transformations were among the hardest cases. [^3_1] |
| LightGlue everywhere | **LightGlue only after temporal candidate selection** | The winning systems first reduce candidates, then align; exhaustive verification is unnecessary and costly. [^3_1][^3_4] |

## Concrete implementation upgrades

### Add background score normalization

For each short-frame descriptor $q$, compute its similarity to a background set $B$ of nonmatching frames:

$$
s_{\text{norm}}(q, r) =
s(q, r) - \beta \cdot \max_{b \in B_k} s(q, b)
$$

Meta’s baseline used the query frame’s similarity to its $k$-th nearest background frame, with $k=1$ and $\beta=1.2$.[^3_1]

Use background frames from:

- other source videos,
- solid-color/transition frames,
- caption/title cards,
- logo/end-card frames,
- known nonmatching B-roll.

This should reduce false positives from overlays, black frames, and static graphics without lowering your main match threshold.

### Add a temporal similarity matrix as a first-class artifact

For every candidate source video and every region hypothesis, store:

```text
S[i, j] = normalized_similarity(short_frame_i, source_frame_j)
```

Then visualize it during debugging:

- A strong diagonal band means a stable source segment.
- Multiple diagonal bands mean repeated or noncontiguous source usage.
- A strong horizontal/vertical band often means a static frame, logo, caption, or black frame.
- Scattered high similarities with no temporal structure usually mean weak evidence, not a source match.

This matrix should be the central debugging tool for your current 0/19 holdout failure.

### Use temporal network, not only DTW

A Temporal Network builds a graph from frame matches, where nodes are frames and weighted edges connect temporally compatible matches; copied segments are extracted as high-scoring paths. Meta’s baseline and multiple top systems used this approach.[^3_3][^3_2][^3_1]

Use this priority:

1. **Temporal Hough voting** — fastest, good first diagnostic.
2. **DP/DTW** — good for smooth nonlinear time warping.
3. **Temporal Network** — best for multiple copied segments and noisy matches.
4. **TransVCL / align-refine model** — only after the simpler methods are calibrated.

### Detect collages before embedding

Add a lightweight layout detector:

- detect large straight edges and rectangular panels;
- detect letterbox/pillarbox;
- detect PiP rectangles;
- detect horizontal/vertical split boundaries;
- detect screenshot-like borders or UI chrome.

Then extract descriptors per detected region. Meta specifically found that teams detecting collages and processing collage elements separately performed better on mixed-frame transformations.[^3_1]

## Updated stack

| Layer | Primary choice | Backup |
| :-- | :-- | :-- |
| Frame descriptor | **SSCD 512-D** | DINOv2 global embedding |
| Regional descriptor | **SSCD on panel crops** | DINOv2 patch-token pooling |
| Split-screen disambiguation | **DINOv2 patch similarity** | SIFT/AKAZE + RANSAC |
| Vector search | **FAISS** | Brute-force NumPy for small datasets |
| Temporal alignment | **Temporal Network** | Hough voting, DP/DTW |
| Learned alignment | **VSC22 first-place align-refine model** | TransVCL |
| Geometric verification | **LightGlue + DISK/ALIKED** | SIFT/AKAZE + RANSAC |
| Track smoothing | **HMM/Viterbi** | Constrained DP |
| Evaluation | **VSC2022/VCSL-style temporal-box metrics** | Manual interval IoU |

Repos to test now:

- [facebookresearch/vsc2022](https://github.com/facebookresearch/vsc2022) — official benchmark, baseline, SSCD descriptor pipeline, temporal-network localization, and evaluation code.[^3_1]
- [FeipengMa6/VSC22-Submission](https://github.com/FeipengMa6/VSC22-Submission) — first-place descriptor and matching solutions; MIT license.[^3_4]
- [line/Meta-AI-Video-Similarity-Challenge-3rd-Place-Solution](https://github.com/line/Meta-AI-Video-Similarity-Challenge-3rd-Place-Solution) — regional descriptors for stacked video, temporal-context PCA, and temporal-network localization.[^3_2][^3_3]
- [alipay/VCSL](https://github.com/alipay/VCSL) — segment-level copy-localization benchmark and alignment baselines.[^3_7][^3_8]
- [transvcl/TransVCL](https://github.com/transvcl/TransVCL) — alternative learned copy-localization model.[^3_9][^3_10]
- [cvg/lightglue](https://github.com/cvg/lightglue) — final geometric verification.[^3_11]


## What this means for your current system

Your current pipeline should be restructured around a **similarity matrix**, not around per-frame expected timestamps.

Specifically:

- Replace `match short frame i to source frame at ASR_time(i)` with `retrieve top-K source frames for short frame i, then align the resulting match graph`.
- Replace one canvas fingerprint with **canvas + regional fingerprints**.
- Replace raw cosine thresholds with **background-normalized scores**.
- Replace a frozen inlier-fraction gate with **temporal-path support + absolute geometric support**.
- Replace sparse sampling with **guaranteed 0.5 s coverage plus adaptive densification**.
- Replace a single `SOURCE/INSERTED` decision with **separate canvas and panel tracks**, merged only in the final report.


## Best next engineering step

Build one diagnostic notebook that, for each reviewed short:

1. extracts SSCD descriptors at 2 fps;
2. retrieves top-20 source frames;
3. builds and saves the normalized similarity matrix;
4. runs temporal Hough, DP, and Temporal Network;
5. overlays predicted source intervals against human labels;
6. separately computes the same for top/bottom and left/right panel hypotheses.

This one experiment will tell you whether your remaining errors come from:

- descriptors,
- sampling,
- alignment,
- regional layout,
- geometric verification,
- or decision calibration.

Based on the Meta challenge evidence, the most likely outcome is that **SSCD + regional descriptors + Temporal Network alignment** fixes most of the alignment and split-screen failures before you need LightGlue or LoFTR at all.[^3_2][^3_4][^3_1]

<span style="display:none">[^3_12][^3_13][^3_14][^3_15][^3_16][^3_17][^3_18][^3_19][^3_20][^3_21][^3_22][^3_23][^3_24][^3_25][^3_26][^3_27][^3_28][^3_29][^3_30][^3_31][^3_32]</span>

<div align="center">⁂</div>

[^3_1]: https://arxiv.org/html/2306.09489v1

[^3_2]: https://arxiv.org/pdf/2304.11964v1.pdf

[^3_3]: https://github.com/line/Meta-AI-Video-Similarity-Challenge-3rd-Place-Solution/blob/main/README.md

[^3_4]: https://github.com/FeipengMa6/VSC22-Submission

[^3_5]: https://github.com/drivendataorg/video-similarity-challenge

[^3_6]: https://github.com/facebookresearch/sscd-copy-detection

[^3_7]: https://github.com/alipay/VCSL

[^3_8]: https://openaccess.thecvf.com/content/CVPR2022/papers/He_A_Large-Scale_Comprehensive_Dataset_and_Copy-Overlap_Aware_Evaluation_Protocol_for_CVPR_2022_paper.pdf

[^3_9]: https://github.com/transvcl/TransVCL

[^3_10]: https://arxiv.org/html/2211.13090v2

[^3_11]: https://github.com/cvg/lightglue

[^3_12]: https://dl.acm.org/doi/10.1145/3474085.3475549

[^3_13]: https://arxiv.org/html/2106.09672v4

[^3_14]: https://arxiv.org/html/2108.01817v1

[^3_15]: https://www.cs.cornell.edu/~chenxiawu/papers/ccd.pdf

[^3_16]: http://www.cs.bilkent.edu.tr/~oulusoy/jvcir.pdf

[^3_17]: https://arxiv.org/abs/2304.11964

[^3_18]: https://inria.hal.science/inria-00604034v1/document

[^3_19]: https://arxiv.org/ftp/arxiv/papers/1503/1503.00843.pdf

[^3_20]: https://ar5iv.labs.arxiv.org/html/2203.02654

[^3_21]: https://arxiv.org/pdf/2105.01713v1.pdf

[^3_22]: https://arxiv.org/html/1506.02588v2

[^3_23]: https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/01818.pdf

[^3_24]: https://arxiv.org/html/1908.07410v1

[^3_25]: https://link.springer.com/article/10.1007/s11042-018-6345-2?error=cookies_not_supported\&code=75080441-eadb-4697-bb7d-e705163ea216

[^3_26]: https://www.computer.org/csdl/journal/bd/2016/01/07416633/13rRUzpQPNq

[^3_27]: https://mixpeek.com/research/video-similarity-challenge

[^3_28]: https://github.com/guozihang/awesome-video-copy-localization

[^3_29]: https://openaccess.thecvf.com/content_cvpr_2018/papers/Baraldi_LAMV_Learning_to_CVPR_2018_paper.pdf

[^3_30]: https://arxiv.org/pdf/2306.09489.pdf

[^3_31]: https://ar5iv.labs.arxiv.org/html/2305.15679

[^3_32]: https://sites.google.com/view/vcdw2023/video-similarity-challenge


---

# continue more deep

The deepest useful finding is that your problem has essentially been solved in three layers by prior work: **SSCD-style frame descriptors** for transformed-copy retrieval, **Temporal Network alignment** for partial-segment localization, and **regional-token ViT features** for PiP/split-screen copies. You should implement those layers separately rather than trying to make one model do everything.[^4_1][^4_2][^4_3]

## The core mathematical formulation

For a short $Q$ and source $R$, extract frame features:

$$
Q = \{q_1, q_2, \dots, q_m\}, \qquad R = \{r_1, r_2, \dots, r_n\}
$$

Build a normalized similarity matrix:

$$
S[i,j] = \cos(q_i, r_j) - \beta \cdot s^-_i
$$

where $s^-_i$ is a background/negative similarity for query frame $i$. Meta’s official baseline found that score normalization raised SSCD descriptor micro-AP from **0.4754 to 0.6499** and matching micro-AP from **0.3650 to 0.4692**—a very large gain from a post-processing change, not a model change.[^4_1]

A copied segment appears as a **diagonal band** in $S$:

```text
source time →
short time ↓   ▒▒▒
               ▒▒▒▒▒
                  ▒▒▒▒▒
                     ▒▒▒▒
```

Your system should therefore output:

```text
copy interval in short:     [qs, qe]
corresponding source interval: [rs, re]
confidence: c
region: canvas | top | bottom | left | right | PiP
```

That is exactly the output format used by Meta’s matching track and VCSL-style localization benchmarks.[^4_4][^4_1]

## Temporal Network: the right alignment algorithm

The Temporal Network (TN) method treats each plausible frame match as a node and connects matches only when their temporal order is compatible. Partial alignment becomes a network-flow / longest-path problem; keypoint-based pairwise constraints can iteratively refine segment boundaries.[^4_5]

This is better than plain DTW for IDEOGEN because:

- it supports **partial copies**, not just end-to-end alignment;
- it tolerates **missing frames**, inserted B-roll, and time decimation;
- it can recover **multiple disjoint source intervals**;
- it does not require ASR alignment;
- it naturally produces temporal boundaries rather than only a similarity score.[^4_6][^4_5]

The official Meta VSC baseline uses TN, and two of the top-three challenge teams adopted it.[^4_2][^4_6]

### Practical TN implementation

For each short frame $i$, retain its top $K$ source-frame candidates:

```text
matches[i] = [(j1, s1), (j2, s2), ..., (jK, sK)]
```

Create a directed edge from match $(i,j)$ to $(i',j')$ when:

$$
i' > i \quad \text{and} \quad j' > j
$$

Optionally require a monotonic time-ratio constraint:

$$
0.5 \le \frac{j' - j}{i' - i} \le 2.0
$$

Then find high-scoring paths. Each path is a candidate provenance track:

```text
short 00:14.0 → source 03:11.8
short 00:14.5 → source 03:12.3
short 00:15.0 → source 03:12.8
```

Merge paths into intervals and assign confidence from path score, length, and geometric support.

## Regional-token localization: direct solution to PiP

An ECCV 2024 approach, **Self-Supervised Video Copy Localization with Regional Token Representation**, directly addresses the case where copied material occupies only a small part of the frame. It adds learnable Regional Tokens to a ViT, trains them to align local views with global views, then detects diagonal copy patterns in a frame-to-frame similarity map.[^4_3]

This is more relevant to IDEOGEN than generic DINOv2 because standard CLS/global features dilute a small source panel among irrelevant pixels; the paper explicitly identifies PiP as a failure mode of global-only representations.[^4_3]

### What to borrow now

Even without training their model, borrow the architecture:

```text
For each short frame:
  global descriptor       → whole-canvas evidence
  regional descriptors    → panel/crop/PiP evidence
  patch descriptors       → fine-grained regional verification

For each region:
  build its own S_region[i,j]
  run TN separately
  emit its own temporal track
```

Then reconcile at reporting time:

```text
CANVAS:       UNKNOWN
TOP PANEL:    SOURCE_MATCH 00:00–00:35
BOTTOM PANEL: INSERTED_VISUAL 00:00–00:35
FINAL:        PARTIAL_SOURCE / SPLIT_SOURCE
```

The paper’s ablations report that removing Regional Tokens reduces F1 by roughly 3–5%, with the largest losses in PiP scenarios—strong evidence that regional representations are not optional for your split-screen requirement.[^4_3]

## Use transitivity to manufacture training data

You do **not** need to manually label thousands of IDEOGEN examples before training a temporal detector. The ECCV 2024 method generates annotation-free training pairs through copy transitivity:

1. Start with source video $A$.
2. Create edited copy $B$ using known crop, speed, overlay, PiP, color, and temporal transformations.
3. Create $C$ from $B$ with further edits.
4. Derive $A \leftrightarrow C$ timestamp correspondence from the known $A \leftrightarrow B$ and $B \leftrightarrow C$ mappings.[^4_3]

For IDEOGEN, make the synthetic edits match your real failure modes:

- 9:16 center/side crops;
- zoom and pan;
- captions and lower thirds;
- logo/watermark overlays;
- split screen and PiP;
- inserted stills and short B-roll;
- color grading;
- frame-rate changes and decimation;
- speed ramps;
- screenshot overlays.

This gives you a scalable training/evaluation corpus with exact temporal ground truth, while your human-reviewed real cases remain the final acceptance set.[^4_3]

## ViSiL: useful middle ground

**ViSiL** is an Apache-2.0 PyTorch implementation of fine-grained spatio-temporal video similarity learning. It uses regional frame features and a temporal convolution module to detect matching patterns, making it more suitable than whole-video embeddings for partial-copy matching.[^4_7][^4_8]

Use ViSiL in one of two ways:

1. **As a baseline**: compare its similarity/localization output against SSCD + TN.
2. **As a regional feature extractor**: if its CNN region features prove more robust than DINOv2 patches on your overlays and reframes.

Do not treat it as the complete answer: it was not designed specifically for modern short-form collage edits, and its temporal module may need retraining or calibration on IDEOGEN-style transformations.

## Revised production architecture

```text
                    ┌────────────────────────────┐
                    │ SOURCE VIDEO PREPROCESSING │
                    └─────────────┬──────────────┘
                                  │
       FFmpeg/Decord → shot detection → adaptive frame sampling
                                  │
      ┌───────────────┬───────────┴────────────┬─────────────────┐
      ▼               ▼                        ▼                 ▼
 SSCD global   SSCD regional crops      DINOv2 patches      ORB/AKAZE
 descriptors   halves/thirds/quads/PiP  for hard regions    fallback keys
      │               │                        │                 │
      └───────┬───────┴───────────┬────────────┘                 │
              ▼                   ▼                              ▼
        FAISS indexes      regional metadata             local-feature store

                    ┌────────────────────────────┐
                    │ SHORT EDIT PREPROCESSING   │
                    └─────────────┬──────────────┘
                                  │
       2 fps guaranteed + cut-adjacent + low-confidence densification
                                  │
       collage/layout detection → canvas, panels, PiP, crop hypotheses
                                  │
                                  ▼
                     SSCD + regional + patch descriptors
                                  │
                                  ▼
                     FAISS top-K source candidates
                                  │
                                  ▼
             normalized similarity matrices S_canvas, S_region...
                                  │
                                  ▼
              Temporal Network / DP alignment per matrix
                                  │
                                  ▼
              candidate copied intervals + confidence
                                  │
                                  ▼
       LightGlue / SIFT verification on top candidates only
                                  │
                                  ▼
       HMM/Viterbi smoothing → SOURCE / INSERTED / UNKNOWN tracks
                                  │
                                  ▼
       canvas + panel track reconciliation → final provenance report
```


## Detailed scoring and track logic

For each short timestamp $t$, compute separate evidence channels:

```text
E_global[t]   = best normalized SSCD canvas similarity
E_region[t,r] = best normalized SSCD regional similarity
E_patch[t,r]  = DINOv2 patch/regional-token similarity
E_geom[t,r]   = LightGlue/SIFT absolute support
E_time[t,r]   = TN path support / temporal consistency
E_asr[t]      = bounded ASR-alignment prior
```

Then compute:

$$
P(\text{SOURCE} \mid t, r) =
\sigma(
w_g E_{\text{global}} +
w_r E_{\text{region}} +
w_p E_{\text{patch}} +
w_m E_{\text{geom}} +
w_t E_{\text{time}} +
w_a E_{\text{asr}} - b
)
$$

Use separate parameters for:

- full-frame source usage,
- cropped/reframed source usage,
- split-screen source usage,
- PiP source usage,
- still-image inserts,
- B-roll inserts.

Do **not** use one global threshold. A PiP source panel may have weak canvas evidence but very strong regional and temporal evidence.

## How to prevent false SOURCE matches

Add explicit negative-evidence rules:

- If the best match is a black, white, solid-color, blurred, or caption-only frame, suppress or flag it.
- If similarity is high but the TN path has no temporal persistence, label it `UNKNOWN`, not `SOURCE`.
- If geometric matches exist but their estimated transforms disagree across neighboring frames, do not create a source track.
- If a region matches source but the canvas does not, preserve the regional result; do not average it away.
- If ASR alignment disagrees with TN by more than a tolerance, trust TN but retain ASR as an audit signal.

Meta’s baseline specifically found that unnormalized SSCD overmatched fully white or black frames; score normalization was necessary.[^4_2][^4_1]

## What to build first: a diagnostic matrix viewer

Before optimizing accuracy, build an internal viewer that shows:

```text
Left:   short timeline with shot boundaries
Middle: similarity heatmap short_time × source_time
Right:  predicted SOURCE / INSERTED / UNKNOWN track
Bottom: per-region heatmaps and TN paths
```

For every reviewed failure, you should be able to answer:

- Was the relevant short frame sampled?
- Did SSCD retrieve the correct source frame?
- Did score normalization suppress or preserve it?
- Did TN form a path?
- Did a regional matrix contain the correct diagonal band?
- Did geometric verification destroy a valid path?
- Did HMM smoothing merge or split tracks incorrectly?

This converts your current opaque 0/19 holdout failure into diagnosable subsystem errors.

## Revised testing order

| Order | Experiment | Decision it informs |
| --: | :-- | :-- |
| 1 | SSCD at 2 fps + normalized similarity matrix + temporal Hough | Is open retrieval sufficient without ASR? |
| 2 | Add TN path extraction | Does TN recover partial/multiple source intervals? |
| 3 | Add regional SSCD descriptors | Does this fix crop, 9:16, and split-screen misses? |
| 4 | Add DINOv2 patch / regional-token evidence | Does this fix PiP and small-panel cases? |
| 5 | Add LightGlue verification after TN | Does geometric verification improve precision without killing recall? |
| 6 | Train a similarity-map detector on synthetic transitive edits | Can you automate segment extraction and reduce hand-tuned thresholds? |
| 7 | Compare against ViSiL and TransVCL | Is a learned alignment model worth operational complexity? |

## Final technical judgment

Your current idea—“match every reference frame to the expected aligned source timestamp”—is fundamentally too brittle. Replace it with:

**normalized SSCD similarity matrix → regional matrices → Temporal Network alignment → selective geometric verification → HMM provenance tracks.**

The most important immediate changes are:

1. **SSCD, not pHash or generic DINOv2 global features**, as the primary retrieval descriptor.[^4_1]
2. **Score normalization**, because it alone produced a large gain in Meta’s baseline.[^4_1]
3. **Temporal Network alignment**, because it is designed for partial, noisy, multi-segment copy localization.[^4_5][^4_6]
4. **Separate regional similarity matrices**, because canvas-level evidence cannot represent split-screen or PiP provenance.[^4_2][^4_3]
5. **Regional-token / patch-level evidence**, because global features dilute small source regions.[^4_3]
6. **Synthetic transitive edit generation**, so you can train and calibrate without manually labeling every possible edit.[^4_3]

The best first codebase to adapt is [facebookresearch/vsc2022](https://github.com/facebookresearch/vsc2022): it is MIT licensed, includes the SSCD baseline, score normalization, Temporal Network matching, and the exact descriptor/matching evaluation setup your team needs.[^4_1]

<span style="display:none">[^4_10][^4_11][^4_12][^4_13][^4_14][^4_15][^4_16][^4_17][^4_9]</span>

<div align="center">⁂</div>

[^4_1]: https://github.com/facebookresearch/vsc2022

[^4_2]: https://github.com/line/Meta-AI-Video-Similarity-Challenge-3rd-Place-Solution/blob/main/README.md

[^4_3]: https://github.com/zhaoyang97/Paper-Notes-en/blob/main/docs/ECCV2024/self_supervised/self-supervised_video_copy_localization_with_regional_token_representation.md

[^4_4]: https://openaccess.thecvf.com/content/CVPR2022/papers/He_A_Large-Scale_Comprehensive_Dataset_and_Copy-Overlap_Aware_Evaluation_Protocol_for_CVPR_2022_paper.pdf

[^4_5]: https://scholarbank.nus.edu.sg/entities/publication/1df58776-a96d-434e-ae4e-298d79393417

[^4_6]: https://www.alphaxiv.org/abs/2306.09489

[^4_7]: https://github.com/MKLab-ITI/visil

[^4_8]: https://github.com/orgs/MKLab-ITI/repositories

[^4_9]: https://www.sciencedirect.com/science/article/abs/pii/S1047320318301081

[^4_10]: http://arxiv.org/pdf/2304.11964.pdf

[^4_11]: https://eccv.ecva.net/virtual/2024/session/94

[^4_12]: https://github.com/yashrode774/video-similarity

[^4_13]: https://github.com/line/Meta-AI-Video-Similarity-Challenge-3rd-Place-Solution

[^4_14]: https://github.com/sschnug/pyVideoPartialCopyDetector

[^4_15]: https://arxiv.org/html/1908.07410v1

[^4_16]: https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/01818.pdf

[^4_17]: https://arxiv.org/html/2203.02654v2


---

# continue more

This continuation turns the research into an implementable engineering specification. The decisive fact is that Meta’s official VSC2022 baseline already combines the exact components IDEOGEN needs—**SSCD descriptors, FAISS retrieval, score normalization, and VCSL’s Temporal Network localization**—and reports that score normalization alone raises SSCD descriptor mAP from 0.4754 to 0.6499 and matching mAP from 0.3650 to 0.4692.[^5_1][^5_2]

## Exact baseline to clone first

Use [facebookresearch/vsc2022](https://github.com/facebookresearch/vsc2022) as the starting codebase, not as a black box.

Its SSCD baseline already provides:

- SSCD 512-D global copy-detection descriptors;
- 1 fps descriptor extraction;
- FAISS retrieval;
- score normalization;
- VCSL Temporal Network flow localization;
- localized-match scoring.[^5_1]

Its DINO baseline uses the same retrieval/localization machinery but produces 768-D global descriptors; it is evaluated only with score normalization because raw DINO similarity performs poorly.[^5_3]

That gives you a clear division of labor:


| Component | SSCD | DINOv2 |
| :-- | :-- | :-- |
| Primary role | Copy retrieval and temporal localization | Regional / patch evidence |
| Descriptor | 512-D global vector | 768-D global vector plus patch tokens |
| Normalization | Required | Required |
| Split-screen strength | Moderate, if applied per region | Strong |
| Production readiness | High: official VSC baseline | Medium: adapt for regional evidence |

SSCD outperformed DINO on the VSC training set even with normalization: SSCD reached 0.6499 descriptor mAP versus 0.4402 for DINO. Therefore, **SSCD is the main provenance fingerprint; DINOv2 is the regional disambiguator**, not the reverse.[^5_2]

## Exact data schema

Store every extracted frame as a record like this:

```json
{
  "video_id": "source_001",
  "frame_id": "source_001_000123",
  "t_sec": 123.5,
  "shot_id": 18,
  "is_shot_boundary": false,
  "sampling_reason": "base_1fps",
  "sscd_global": [512 floats],
  "regions": [
    {
      "region_id": "canvas",
      "bbox": [0, 0, 1920, 1080],
      "sscd": [512 floats]
    },
    {
      "region_id": "top_half",
      "bbox": [0, 0, 1920, 540],
      "sscd": [512 floats]
    },
    {
      "region_id": "bottom_half",
      "bbox": [0, 540, 1920, 1080],
      "sscd": [512 floats]
    }
  ],
  "dino_patch_grid": "optional: stored separately or compressed",
  "keypoints": "optional: ORB/AKAZE or LightGlue features"
}
```

For the short, add:

```json
{
  "layout_hypotheses": [
    {"type": "canvas", "confidence": 0.92},
    {"type": "vertical_split", "confidence": 0.81},
    {"type": "pip", "bbox": [1180, 120, 620, 350], "confidence": 0.74}
  ],
  "asr_alignment": {
    "source_time": 191.2,
    "confidence": 0.41,
    "used_as": "prior_only"
  }
}
```

The `sampling_reason` field is essential: it lets you audit exactly why a reviewed 2-second interval was or was not inspected.

## Similarity matrix implementation

For each region $r$, compute:

$$
S_r[i,j] = \frac{q_{i,r} \cdot r_j}{\|q_{i,r}\| \|r_j\|} - \beta s^-_{i,r}
$$

Meta’s SSCD baseline removes L2 normalization before inference so that score normalization can operate correctly; it then uses FAISS for retrieval and VCSL’s Temporal Network for localization.[^5_1]

Recommended defaults:


| Parameter | Initial value | Purpose |
| :-- | --: | :-- |
| Source sampling | 1 fps | Baseline retrieval |
| Short sampling | 2 fps minimum | Ensures 2-second B-roll coverage |
| Top-K retrieval | 20–50 | Preserves multiple temporal hypotheses |
| Background neighbors $k$ | 1 | Meta-style score normalization [^5_1] |
| Normalization strength $\beta$ | 1.0–1.5 | Suppresses generic/background similarity |
| TN top-K per frame | 5–10 | Limits graph size |
| Minimum TN path length | 3–5 frames | Avoids one-frame false tracks |
| Minimum track duration | 0.5–1.0 s | Avoids flickering labels |
| Geometric verification | Top 3–5 TN candidates only | Controls cost |

Do not begin by tuning these as magic numbers. First visualize the similarity matrices and TN paths on your 19 reviewed cases.

## Temporal Network pseudo-code

```python
def build_temporal_network(
    short_features,      # N x D
    source_features,     # M x D
    region_id="canvas",
    top_k=10,
    background=None,     # B x D negative/background descriptors
    beta=1.2,
    max_time_ratio=2.0,
):
    sims = cosine_matrix(short_features, source_features)

    if background is not None:
        bg = topk_cosine(short_features, background, k=1)
        sims = sims - beta * bg

    candidates = topk_matches(sims, k=top_k)

    edges = []
    for (i, j, score) in candidates:
        for (i2, j2, score2) in candidates:
            if i2 <= i or j2 <= j:
                continue

            dt_short = i2 - i
            dt_source = j2 - j

            if dt_source / dt_short > max_time_ratio:
                continue
            if dt_short / dt_source > max_time_ratio:
                continue

            edge_score = score + score2
            edges.append((i, j, i2, j2, edge_score))

    paths = extract_high_scoring_paths(edges)
    return merge_paths_into_intervals(paths, region_id=region_id)
```

The important part is that a match is not accepted because it is individually similar. It becomes provenance evidence only when it participates in a **temporally coherent path**.

## Regional track reconciliation

Do not average canvas and panel probabilities. Maintain independent tracks:

```text
CANVAS:
  00:00–00:35 UNKNOWN

TOP PANEL:
  00:00–00:14 SOURCE_MATCH → source 02:10–02:24
  00:14–00:21 INSERTED_VISUAL
  00:21–00:35 SOURCE_MATCH → source 02:24–02:38

BOTTOM PANEL:
  00:00–00:35 INSERTED_VISUAL
```

Then apply reconciliation rules:


| Canvas evidence | Panel evidence | Final interpretation |
| :-- | :-- | :-- |
| Strong source | Strong source | `SOURCE_MATCH` |
| Weak canvas, strong panel | One panel source | `PARTIAL_SOURCE` |
| Weak canvas, one source panel + one inserted panel | Split screen | `SPLIT_SOURCE` |
| Strong source canvas, weak panels | Full-frame source | `SOURCE_MATCH` |
| Strong regional conflict | Different panels match different source times | `MULTI_SOURCE` or `UNKNOWN` |
| No temporal path anywhere | No reliable evidence | `UNKNOWN` |

This directly resolves your canvas-versus-panel conflicts instead of forcing them into one global decision.

## How to use ASR correctly

Treat ASR as a **soft prior**, never as a search constraint.

```python
asr_bonus = max(0, 1 - abs(tn_source_time - asr_source_time) / tolerance)
```

Use it only to:

- add extra dense samples around the ASR-estimated source time;
- break ties between equally strong TN paths;
- provide an audit field in the final report.

It must not:

- restrict FAISS retrieval;
- reject a TN path;
- override regional evidence;
- determine `SOURCE_MATCH` by itself.


## Training-data generation

Build a synthetic transformation engine that creates known short/source correspondences.

For each source clip:

1. Select a random 10–60 second source interval.
2. Apply a temporal edit: trim, reorder, speed ramp, drop/duplicate frames.
3. Apply a spatial edit: crop, resize, pad, rotate slightly, change aspect ratio.
4. Apply overlays: captions, lower thirds, logos, emoji, screenshot frames.
5. Apply appearance edits: brightness, contrast, saturation, grain, compression.
6. Insert distractors: still images, unrelated B-roll, color cards, text cards.
7. Create split-screen and PiP variants.
8. Record exact `(short_start, short_end, source_start, source_end, region)` ground truth.

Then use **transitivity**: if you know the mapping $A \rightarrow B$ and $B \rightarrow C$, derive $A \rightarrow C$. The ECCV 2024 regional-token work uses this property to generate copied pairs without human annotation.[^5_4]

This gives you:

- exact temporal labels;
- exact regional labels;
- controlled difficulty buckets;
- a calibration set;
- a training set for a later learned alignment model.

Keep your human-reviewed IDEOGEN examples untouched as the final test set.

## Model-training path

Do **not** train a model on day one. Follow this sequence:

### Phase 1 — No training

- SSCD + score normalization + FAISS + TN.
- Regional SSCD descriptors.
- HMM/Viterbi smoothing.
- Evaluate on reviewed holdout.

This may already solve a large share of your failures.

### Phase 2 — Train only the regional representation

Fine-tune or distill a regional-token model using synthetic PiP/split-screen data.

The ECCV 2024 approach adds Regional Tokens to a ViT and trains them to focus on local frame regions; it reports state-of-the-art copy localization without human-annotated training data.[^5_4]

Use this only if Phase 1 shows that regional SSCD is insufficient.

### Phase 3 — Train a similarity-map segmenter

Input:

```text
S_canvas, S_top, S_bottom, S_left, S_right, S_pip
```

Output:

```text
per-short-frame SOURCE / INSERTED / UNKNOWN probabilities
plus source-time regression / alignment offset
```

This is a small temporal model, not a large VLM. It can be a 1D CNN, temporal transformer, or lightweight BiLSTM over similarity-matrix features.

### Phase 4 — Optional end-to-end alignment

Only if Phase 3 still leaves too many `UNKNOWN` cases, evaluate TransVCL or an align-refine model. The first-place VSC22 solution used an align-then-refine strategy, and TransVCL jointly optimizes feature enhancement, similarity-matrix construction, and temporal alignment.[^5_5][^5_6]

## Failure taxonomy to instrument

Log every reviewed interval under exactly one root cause:


| Code | Failure | Likely fix |
| :-- | :-- | :-- |
| `SAMPLE_MISS` | Relevant frame never embedded | 0.5 s base grid + cut-adjacent sampling |
| `RETRIEVAL_MISS` | Correct source frame not in top-K | Better descriptor, regional crops, larger K |
| `NORM_FAILURE` | Correct match suppressed by normalization | Tune beta / background set |
| `TN_MISS` | Correct matches exist but no temporal path | Relax ratio constraints, increase K, inspect matrix |
| `REGION_MISS` | Correct panel not proposed | Better layout/collage detection |
| `PATCH_MISS` | Regional evidence too weak | DINOv2 patches or regional-token model |
| `GEOM_FALSE_REJECT` | TN found correct path but geometry rejected it | Replace inlier-fraction gate |
| `OVERLAY_CONFUSION` | Caption/logo creates false match | Mask overlays, background normalization |
| `TRACK_SPLIT` | Correct source interval fragmented | HMM smoothing / minimum duration |
| `TRACK_MERGE` | Source and inserted B-roll merged | Shot-aware transitions, regional evidence |

Your first goal is not maximum accuracy. It is to make every one of the 19 holdout failures assignable to one of these codes.

## Compute and storage planning

For a 20-minute source at 1 fps:


| Item | Estimate |
| :-- | --: |
| Frames | 1,200 |
| SSCD global vectors | 1,200 × 512 floats = about 2.4 MB |
| Four regional SSCD vectors per frame | about 9.6 MB |
| DINOv2 ViT-S/16 patch tokens | Tens to hundreds of MB depending on storage format |
| FAISS global index | Small; in-memory |
| FAISS regional index | Still modest |
| TN matrices | Compute on demand; do not persist full $N \times M$ matrices for every pair |

For a 60-second short at 2 fps plus densification:


| Item | Estimate |
| :-- | --: |
| Frames | 150–400 |
| Regional hypotheses | 1–8 per frame |
| SSCD vectors | Roughly 0.3–1.6 MB |
| Retrieval | Milliseconds to seconds with FAISS |
| TN alignment | Seconds |
| LightGlue | Only for top candidates |

This is practical for offline batch analysis. Do not store full DINOv2 patch tensors for every source frame unless you have a specific regional-retrieval need; store them for source frames and selectively for ambiguous short frames.

## Critical implementation warnings

- **Do not L2-normalize SSCD before score normalization.** Meta’s baseline explicitly removes L2 normalization before inference to support its normalization scheme.[^5_1]
- **Do not use DINOv2 without normalization.** Meta benchmarked DINO only with score normalization because unnormalized DINO performed poorly.[^5_3]
- **Do not use one descriptor per video.** Partial-copy localization requires frame-level descriptors; Meta’s challenge found video-level aggregation inadequate for partial copies.[^5_7]
- **Do not average panel and canvas evidence.** Keep separate tracks and reconcile only at reporting.
- **Do not use inlier fraction as a veto.** Use absolute support and temporal-path support.
- **Do not use ASR as a gate.** Use it as a prior.
- **Do not train on synthetic data only.** Synthetic data gives coverage; real reviewed IDEOGEN cases define acceptance.


## Final implementation sequence

1. Clone and run `facebookresearch/vsc2022`’s SSCD baseline end to end.[^5_1]
2. Replace its 1 fps short sampling with guaranteed 2 fps plus adaptive densification.
3. Add regional SSCD descriptors for canvas, halves, thirds, quadrants, center crop, and PiP.
4. Build normalized similarity matrices per region.
5. Run VCSL Temporal Network localization per region.
6. Add a matrix/path visualizer.
7. Run your 19 reviewed cases through it and assign every failure a root-cause code.
8. Add DINOv2 patch or regional-token evidence only for `REGION_MISS` and `PATCH_MISS` cases.
9. Add LightGlue verification only after TN paths exist.
10. Add HMM/Viterbi track smoothing and panel reconciliation.
11. Build the synthetic transitive-edit generator.
12. Train a small regional/similarity-map model only if the non-learned pipeline still underperforms.

The most probable winning configuration for IDEOGEN is therefore:

**SSCD global + regional descriptors → score-normalized FAISS retrieval → per-region Temporal Network alignment → selective LightGlue verification → HMM provenance tracks**, with DINOv2/regional-token evidence reserved for PiP, split-screen, and low-texture ambiguity.[^5_2][^5_4][^5_1]

<span style="display:none">[^5_10][^5_11][^5_12][^5_13][^5_14][^5_15][^5_16][^5_8][^5_9]</span>

<div align="center">⁂</div>

[^5_1]: https://github.com/facebookresearch/vsc2022/blob/main/docs/baseline.md

[^5_2]: https://github.com/facebookresearch/vsc2022

[^5_3]: https://github.com/facebookresearch/vsc2022/blob/main/docs/baseline_dino.md

[^5_4]: https://eccv.ecva.net/virtual/2024/poster/1083

[^5_5]: https://github.com/FeipengMa6/VSC22-Submission

[^5_6]: https://arxiv.org/html/2211.13090v2

[^5_7]: https://arxiv.org/html/2306.09489v1

[^5_8]: https://openaccess.thecvf.com/content/ICCV2025/papers/Lu_Tracing_Copied_Pixels_and_Regularizing_Patch_Affinity_in_Copy_Detection_ICCV_2025_paper.pdf

[^5_9]: https://arxiv.org/html/2304.11964v2

[^5_10]: https://www.ecva.net/papers.php/papers/eccv_2024/papers_ECCV/papers/03697.pdf

[^5_11]: https://www.link.springer.com/book/10.1007/978-3-031-73254-6

[^5_12]: https://github.com/facebookresearch/sscd-copy-detection/blob/main/docs/Evaluation.md

[^5_13]: https://huggingface.co/datasets/IAMJB/ECCV2024-papers/viewer/default/train?p=2

[^5_14]: https://openaccess.thecvf.com/content/CVPR2022/papers/Pizzi_A_Self-Supervised_Descriptor_for_Image_Copy_Detection_CVPR_2022_paper.pdf

[^5_15]: https://github.com/guozihang/awesome-video-copy-localization

[^5_16]: https://github.com/facebookresearch/sscd-copy-detection/blob/main/README.md


---

# Draft the video ingestion pipeline

Below is a concrete **video ingestion pipeline** for IDEOGEN. It is designed to produce reusable, region-aware frame descriptors—not merely cached JPEGs—and to guarantee that short B-roll intervals are never skipped.

## Design principles

- **Ingest once, analyze many times.** Store normalized metadata, frame indices, region proposals, and embeddings so later model changes do not require re-decoding every video.
- **Separate source and short ingestion.** Sources need broad coverage and compact indexes; shorts need guaranteed fine temporal coverage and layout hypotheses.
- **Make sampling auditable.** Every frame must record why it was sampled: base grid, shot boundary, ASR prior, low-confidence densification, or retrieval-triggered refinement.
- **Never rely on ASR timestamps during ingestion.** ASR is stored as a prior only.
- **Preserve regional evidence.** A split-screen short must yield separate canvas and panel descriptors.

Use PySceneDetect’s `AdaptiveDetector` for cut detection: it applies a rolling average to content-change scores and is intended to reduce false detections during fast camera movement; `ContentDetector` is the simpler fixed-threshold alternative. FFmpeg’s `scene` filter can also flag cuts, but for this pipeline PySceneDetect is preferable because it integrates cleanly with Python frame iteration and produces structured scene boundaries.[^6_1][^6_2][^6_3][^6_4]

## Pipeline overview

```text
INPUT VIDEO
   │
   ├─ 1. Register video + probe metadata
   ├─ 2. Normalize / validate media
   ├─ 3. Decode once through a deterministic frame iterator
   ├─ 4. Detect shots and motion/low-texture windows
   ├─ 5. Build adaptive sampling plan
   ├─ 6. Extract selected frames
   ├─ 7. Detect overlays / text / static frames
   ├─ 8. Generate region hypotheses
   ├─ 9. Compute descriptors
   ├─ 10. Write frame records + vector indexes
   └─ 11. Run ingestion QA
```


## Stage 1 — Register and probe

Create an immutable ingestion record before processing.

```json
{
  "video_id": "src_001",
  "role": "source",
  "uri": "s3://ideogen/raw/source_001.mp4",
  "sha256": "...",
  "duration_sec": 1240.318,
  "width": 1920,
  "height": 1080,
  "fps_avg": 29.97,
  "fps_mode": "vfr",
  "codec": "h264",
  "audio_present": true,
  "ingest_version": "v1",
  "status": "registered"
}
```

Rules:

- Hash the original file before processing.
- Preserve original URI, checksum, duration, resolution, FPS, codec, and audio presence.
- Do not modify the original.
- Store all derived artifacts under a versioned prefix such as `processed/v1/src_001/`.
- Reject or quarantine videos with unreadable containers, zero frames, or impossible durations.


## Stage 2 — Normalize decoding

Use one decoding path for both sources and shorts:

- **PyAV** for deterministic Python-level frame access and precise PTS handling.
- **OpenCV** only for image operations after decoding.
- **FFmpeg** for container probing, thumbnail generation, and optional transcoding.

Normalize decoded frames to a stable analysis resolution:


| Video type | Analysis resolution | Reason |
| :-- | --: | :-- |
| Source, 16:9 | 640 × 360 or 512 × 288 | Cheap descriptors; preserve enough detail |
| Short, 9:16 | 360 × 640 or 288 × 512 | Matches vertical layout |
| Any video | Longest side 640 px | Consistent embedding scale |
| OCR / overlay analysis | Original or 1280 px | Better text detection |

Do **not** resize to a square. Preserve aspect ratio and record the transform:

```json
{
  "analysis_width": 360,
  "analysis_height": 640,
  "resize_scale_x": 0.25,
  "resize_scale_y": 0.25,
  "letterbox_added": false
}
```


## Stage 3 — First pass: shots, motion, and quality

Run a lightweight pass at native or reduced resolution to compute:

- frame PTS and wall-clock time;
- content-change score;
- detected shot boundaries;
- motion magnitude;
- luminance / contrast;
- blur estimate;
- black / white / solid-color frame flag;
- likely caption or overlay regions.

Use `AdaptiveDetector` for shot boundaries. It is a two-pass detector: it first computes frame-change scores, then applies a rolling average to reduce false cuts during rapid motion.[^6_2][^6_5]

Store a compact per-frame QA record:

```json
{
  "frame_idx": 4821,
  "t_sec": 160.833,
  "content_change": 0.183,
  "motion_score": 0.22,
  "luma_mean": 0.41,
  "contrast": 0.28,
  "blur_score": 0.71,
  "is_black": false,
  "is_white": false,
  "is_static": false,
  "is_low_texture": false,
  "scene_id": 31,
  "near_scene_cut": true
}
```


## Stage 4 — Adaptive sampling plan

This is the component that fixes your “reviewed interval was never sampled” failure.

### Source sampling policy

| Trigger | Sampling rate | Extra frames |
| :-- | --: | :-- |
| Base coverage | 1 fps | Every second |
| Shot boundary | Dense | `cut-0.5s`, `cut-0.25s`, `cut`, `cut+0.25s`, `cut+0.5s` |
| High motion | 2–4 fps | While motion remains high |
| Low texture / static | 0.5 fps | Avoid wasting descriptors |
| ASR prior | Dense local burst | ±2 seconds around ASR-aligned time |
| Known difficult content | 2 fps | Fast motion, overlays, screen recordings |

### Short sampling policy

| Trigger | Sampling rate | Extra frames |
| :-- | --: | :-- |
| Base coverage | **2 fps guaranteed** | Every 0.5 seconds |
| Shot boundary | Dense | `cut-0.25s`, `cut`, `cut+0.25s` |
| Low-confidence window | 5–10 fps | Until evidence stabilizes |
| ASR prior | Dense local burst | ±1–2 seconds |
| Retrieval hit | Dense local burst | ±1–2 seconds around a strong candidate |
| Static frame | 0.5 fps | Avoid redundant embeddings |

### Minimum coverage contract

For every short:

```text
Every 2-second interval must contain:
  • at least 2 embedded frames
  • plus boundary frames if a detected cut occurs inside it
```

Implement this as a post-sampling assertion:

```python
def validate_short_coverage(sample_times, duration_sec, max_gap=0.75):
    required = np.arange(0, duration_sec, 0.5)
    covered = np.zeros_like(required, dtype=bool)

    for t in required:
        covered[int(t / 0.5)] = np.any(
            np.abs(np.asarray(sample_times) - t) <= max_gap
        )

    missing = required[~covered]
    if len(missing):
        raise SamplingCoverageError(missing)
```

If coverage fails, schedule a repair pass rather than silently continuing.

## Stage 5 — Overlay, text, and static-frame detection

Before embedding, detect content that should not dominate provenance evidence.

Run cheap detectors:

- OCR or text-box detection for captions and titles;
- logo/watermark detector or fixed-corner variance detector;
- black/white/solid-color detector;
- near-duplicate frame detector;
- blur / low-texture detector.

Store masks, not just flags:

```json
{
  "overlay_mask": "masks/src_001/000123.png",
  "text_boxes": [[120, 900, 700, 1010]],
  "logo_boxes": [[1700, 40, 1880, 130]],
  "static_score": 0.94,
  "embedding_policy": "mask_text_then_embed"
}
```

Embedding policy:

- For **source frames**, embed the full frame and optionally a text-masked version.
- For **short frames**, embed:
    - full canvas;
    - text-masked canvas;
    - each detected panel/crop region;
    - each non-overlay region when the canvas is heavily covered by captions.

This prevents captions, watermarks, and end cards from becoming false provenance anchors.

## Stage 6 — Region and layout hypotheses

For every short frame, generate a fixed set of region hypotheses plus detected-layout hypotheses.

### Always generate

| Region | Purpose |
| :-- | :-- |
| `canvas` | Full-frame source usage |
| `center_9_16` | Reframed horizontal source inside vertical short |
| `top_half`, `bottom_half` | Vertical split screens |
| `left_half`, `right_half` | Horizontal split screens |
| `top_third`, `middle_third`, `bottom_third` | Lower-third / caption layouts |
| `quadrant_tl/tr/bl/br` | Grid layouts |
| `center_square` | Square reposts or centered source |

### Add detected hypotheses

- PiP rectangle;
- screenshot border / phone-screen rectangle;
- letterbox/pillarbox content area;
- detected collage panels;
- overlay-free maximal rectangle.

Each region gets:

```json
{
  "region_id": "pip_1",
  "bbox": [1180, 120, 620, 350],
  "source": "detected_layout",
  "confidence": 0.74,
  "contains_text": false,
  "embedding_required": true
}
```

For sources, generate fewer hypotheses: `canvas`, letterbox-removed content area, and optionally halves/quadrants only if source-side split-screen material is expected.

## Stage 7 — Descriptor extraction

Use a two-tier descriptor strategy.

### Tier 1: SSCD

Extract SSCD descriptors for:

- every selected source frame;
- every selected short frame;
- every selected short region;
- selected source regions if split-screen source material is expected.

SSCD is the primary retrieval descriptor because it is a 512-D global feature specifically designed for copy detection, and Meta’s VSC baseline uses it with FAISS retrieval, score normalization, and Temporal Network localization.[^6_6]

```text
frame → SSCD 512-D descriptor
region → SSCD 512-D descriptor
```


### Tier 2: DINOv2 patch features

Extract DINOv2 patch tokens only for:

- source frames;
- short frames or regions with ambiguous retrieval;
- detected PiP / split-screen panels;
- low-texture or overlay-heavy regions.

Do not extract DINOv2 patches for every region of every short frame by default; that would be wasteful. Use SSCD to decide where patch-level analysis is worth the cost.

### Optional Tier 3: local features

Extract ORB/AKAZE—or LightGlue-compatible DISK/ALIKED features—only for:

- top TN candidates;
- reviewed dispute cases;
- low-texture cases where dense matching may be needed.

Do not extract local features for every frame during ingestion.

## Stage 8 — Write artifacts

Use this storage layout:

```text
processed/v1/
  src_001/
    meta.json
    frames.parquet
    shots.parquet
    regions.parquet
    embeddings/
      sscd_global.f32
      sscd_regions.f32
      dino_patches.npz
    indexes/
      sscd_global.faiss
      sscd_regions.faiss
      dino_patches.faiss
    qa/
      sampling_report.json
      coverage_report.json
      static_frames.parquet

  short_001/
    meta.json
    frames.parquet
    shots.parquet
    regions.parquet
    layout_hypotheses.parquet
    embeddings/
      sscd_global.f32
      sscd_regions.f32
      dino_patches.npz
    qa/
      sampling_report.json
      coverage_report.json
```


### `frames.parquet`

| Column | Type | Purpose |
| :-- | :-- | :-- |
| `video_id` | string | Video identity |
| `frame_id` | string | Stable frame key |
| `frame_idx` | int | Decode order |
| `t_sec` | float | Presentation timestamp |
| `shot_id` | int | Scene grouping |
| `sampling_reason` | string | Audit trail |
| `analysis_path` | string | Optional cached JPEG/PNG |
| `is_black` | bool | Static-frame filtering |
| `is_static` | bool | Duplicate suppression |
| `is_low_texture` | bool | Retrieval caution |
| `has_text` | bool | Overlay handling |
| `embedding_status` | string | `ok`, `skipped`, `masked`, `failed` |

### `regions.parquet`

| Column | Type | Purpose |
| :-- | :-- | :-- |
| `video_id` | string | Video identity |
| `frame_id` | string | Parent frame |
| `region_id` | string | `canvas`, `top_half`, `pip_1`, etc. |
| `bbox` | list[int] | Region coordinates |
| `hypothesis_source` | string | `fixed`, `detected`, `asr_prior` |
| `confidence` | float | Layout confidence |
| `sscd_vector_offset` | int | Location in region-vector blob |
| `embedding_status` | string | Ingestion QA |

## Stage 9 — Index construction

Build separate FAISS indexes:

```text
sscd_global.faiss
  key: video_id + frame_id
  vector: 512-D SSCD

sscd_regions.faiss
  key: video_id + frame_id + region_id
  vector: 512-D SSCD

dino_patches.faiss
  key: video_id + frame_id + patch_y + patch_x
  vector: DINOv2 patch descriptor
```

For thousands of videos, start with:

- `IndexFlatIP` for exact inner-product search;
- or `IndexIVFFlat` once the corpus becomes large enough that brute-force search is slow.

Do not deploy Milvus or Qdrant until you need concurrent online retrieval, multi-tenant isolation, or frequent incremental updates across services. For an offline analyzer, Parquet plus FAISS is simpler and faster to operate.

## Stage 10 — Ingestion QA

Every ingestion job must emit a report:

```json
{
  "video_id": "short_001",
  "duration_sec": 47.2,
  "frames_decoded": 1416,
  "frames_selected": 118,
  "base_coverage_ok": true,
  "min_frames_per_2s_ok": true,
  "shot_boundaries": 14,
  "dense_windows": 6,
  "regions_per_frame_avg": 4.3,
  "sscd_global_vectors": 118,
  "sscd_region_vectors": 507,
  "dino_patch_frames": 22,
  "failed_embeddings": 0,
  "static_frame_ratio": 0.11,
  "text_frame_ratio": 0.38,
  "warnings": [
    "3 consecutive low-texture frames",
    "ASR prior available but low confidence"
  ]
}
```

Fail ingestion—or trigger repair—when:

- base 0.5-second coverage is missing;
- a 2-second window has fewer than two embedded frames;
- descriptor extraction fails for more than a small tolerated fraction;
- shot detection produces implausibly many or zero cuts;
- video duration, frame count, and PTS range disagree.


## Pseudocode

```python
def ingest_video(video):
    meta = probe(video.uri)
    register_video(meta)

    stream = PyAVFrameStream(video.uri, target_long_side=640)

    qa_frames = []
    scene_boundaries = detect_shots(stream, detector="adaptive")

    sampling_plan = build_sampling_plan(
        duration=meta.duration_sec,
        role=video.role,
        scene_boundaries=scene_boundaries,
        asr_priors=video.asr_priors,
        base_fps=1.0 if video.role == "source" else 2.0,
    )

    validate_coverage(
        sampling_plan.times,
        duration=meta.duration_sec,
        role=video.role,
    )

    for frame in stream.frames_at(sampling_plan.times):
        stats = compute_frame_stats(frame)
        masks = detect_overlays(frame)
        regions = propose_regions(frame, masks, video.role)

        record = FrameRecord(
            video_id=video.id,
            frame_id=make_frame_id(video.id, frame.pts),
            t_sec=frame.pts_sec,
            shot_id=locate_shot(frame.pts_sec, scene_boundaries),
            sampling_reason=sampling_plan.reason_at(frame.pts_sec),
            stats=stats,
            masks=masks,
        )

        if should_embed(stats, masks):
            record.sscd_global = extract_sscd(frame, masks)
            record.region_embeddings = [
                extract_sscd(frame.crop(r.bbox), masks)
                for r in regions
            ]
            record.dino_patches = maybe_extract_dino_patches(
                frame, stats, masks
            )

        write_frame_record(record)
        qa_frames.append(record.qa())

    write_indexes(video.id)
    write_ingestion_report(video.id, qa_frames)
```


## What not to do during ingestion

- Do **not** store only whole-video hashes; they cannot localize partial copies.
- Do **not** sample shorts uniformly at 1 fps or sparsely at 2–5 second intervals; short B-roll will be missed.
- Do **not** discard “boring” frames before checking whether they are static captions, black frames, or transition cards; those need explicit negative handling.
- Do **not** embed only the full canvas of a split-screen short.
- Do **not** bake ASR alignment into the frame index as truth.
- Do **not** run LightGlue, LoFTR, or expensive verification during bulk ingestion.
- Do **not** overwrite derived artifacts when models change; create a new `ingest_version`.


## Minimal v1 implementation

For the first working version, implement only:

1. PyAV decoding.
2. PySceneDetect `AdaptiveDetector`.
3. 1 fps source sampling and guaranteed 2 fps short sampling.
4. Shot-boundary densification.
5. Black/static/low-texture flags.
6. SSCD global descriptors.
7. Fixed region hypotheses: canvas, center 9:16, halves, thirds, quadrants.
8. Regional SSCD descriptors.
9. FAISS global and regional indexes.
10. Coverage QA report.

Defer until v2:

- DINOv2 patch storage;
- OCR and overlay masks;
- learned collage detection;
- retrieval-triggered densification;
- local-feature extraction;
- Temporal Network alignment;
- LightGlue verification.

This v1 ingestion layer gives you the data substrate for the full provenance system: normalized SSCD retrieval, per-region similarity matrices, Temporal Network alignment, and continuous `SOURCE_MATCH` / `INSERTED_VISUAL` / `UNKNOWN` tracks. PySceneDetect’s adaptive shot detection and FFmpeg’s scene-score mechanism are useful primitives, but the pipeline’s key innovation is the **auditable, coverage-guaranteed, region-aware frame plan**.[^6_3][^6_1]

<span style="display:none">[^6_10][^6_11][^6_12][^6_13][^6_14][^6_15][^6_16][^6_17][^6_18][^6_7][^6_8][^6_9]</span>

<div align="center">⁂</div>

[^6_1]: https://www.scenedetect.com/docs/0.6.1/api/detectors.html

[^6_2]: https://www.scenedetect.com/docs/0.6.4/api/detectors.html

[^6_3]: https://salivity.github.io/ffmpeg/article/how-to-use-the-f-fmpeg-select-filter

[^6_4]: https://salivity.github.io/ffmpeg/article/adjust-scene-change-threshold-in-f-fmpeg-select-filter

[^6_5]: https://www.scenedetect.com/docs/latest/api/detectors.html

[^6_6]: https://github.com/facebookresearch/vsc2022/blob/main/docs/baseline.md

[^6_7]: https://www.semanticscholar.org/paper/VCDB:-A-Large-Scale-Database-for-Partial-Copy-in-Jiang-Jiang/538101a20ea7f125c673b076409b75fa637493a0

[^6_8]: https://github.com/facebookresearch/vsc2022/blob/main/docs/baseline_dino.md

[^6_9]: https://www.scenedetect.com/docs/0.6.6/api/detectors.html

[^6_10]: https://www.scenedetect.com/docs/0.6.3/api/detectors.html

[^6_11]: https://www.scenedetect.com/docs/head/api/detectors.html

[^6_12]: https://www.scenedetect.com/docs/0.6.3/index.html

[^6_13]: https://www.scenedetect.com/docs/0.6.3/api.html

[^6_14]: https://www.scenedetect.com/docs/0.6.3/genindex.html

[^6_15]: https://www.scenedetect.com/docs/latest/api.html

[^6_16]: https://www.ffmpeg-micro.com/blog/ffmpeg-scene-detection-auto-split-a-long-video-at-scene-changes

[^6_17]: https://www.ffmpeglab.com/articles/ffmpeg-scene-detection-automated-editing.html

[^6_18]: https://salivity.github.io/ffmpeg/article/f-fmpeg-export-scene-change-frames-with-select-filter


---

# ok continue seraching more ways of solving my problems and future solving ways

The most important new direction is **pixel/patch traceability**: instead of merely asking “does this short frame resemble a source frame?”, future systems can ask “which source pixels/patches produced this short region, through which crop and edit chain?” That is directly aligned with IDEOGEN’s need for panel-level provenance and interpretable evidence.

## 1. PixTrace + CopyNCE: pixel-level provenance

**PixTrace** is an ICCV 2025 image-copy-detection method with two ideas worth adopting:

- **PixTrace:** maintains explicit pixel-coordinate mappings across editing transformations, supporting reversible/bidirectional tracing and tracing between copies that share a source.
- **CopyNCE:** a geometrically guided contrastive loss that regularizes patch affinity using overlap ratios derived from verified pixel mappings.[^7_1][^7_2]

It reports 88.7% mAP / 83.9% RP90 for its matcher and 72.6% mAP / 68.4% RP90 for its descriptor on DISC21, with code available.[^7_1]

### Why it matters for IDEOGEN

Your hardest cases are not “is this the same video?” They are:

- this 9:16 crop came from that 16:9 source region;
- this top panel is source-native while the bottom is inserted;
- this PiP window came from a different source time;
- this overlay covers part of a real source match.

PixTrace’s core idea—**explicit geometric mapping between original and edited regions**—is exactly the evidence structure your current inlier-fraction gate lacks. Rather than requiring a high inlier fraction over the whole frame, you can require a consistent mapping over the *visible copied region*.

### How to adapt it

```text
For each TN candidate interval:
  1. Select representative short/source frame pairs
  2. Estimate a crop/affine/homography mapping
  3. Back-project each short region onto the source frame
  4. Compute overlap between:
       • predicted source region
       • actual high-similarity source patches
  5. Accept only if mapping, patch affinity, and temporal path agree
```

This gives you interpretable output:

```text
00:14–00:21 INSERTED_VISUAL
00:21–00:35 SOURCE_MATCH
  source interval: 03:12.1–03:26.4
  source region: x=310..1180, y=90..760
  estimated transform: crop + scale 1.83x
  patch overlap: 0.87
  temporal path support: 27 frames
```


## 2. Audio-visual fusion for degraded or heavily edited visuals

A 2026 audio-visual copy-localization approach aligns per-second audio and visual embeddings, fuses them into one representation, and adds an **Interleaved Subsampling Module (ISM)** to preserve fine spatial structure in the similarity map. Its explicit target is better localization of **short copied segments**, where ordinary similarity-map detectors tend to fail.[^7_3]

### Where it helps IDEOGEN

Use audio as a **secondary temporal channel**, not as a replacement for visual provenance:

- Original speech, music, ambient sound, or distinctive SFX may survive visual cropping.
- Audio can help disambiguate whether a visually ambiguous segment came from the source.
- Audio can provide a coarse temporal anchor when visual overlays, reframing, or low texture weaken image matching.
- Audio should never determine *which pixels* are source-native; it should only support or reject temporal hypotheses.


### Practical integration

```text
Visual TN path:
  short 00:21–00:35 → source 03:12–03:26

Audio alignment:
  short 00:21–00:35 → source 03:12–03:26

Fusion:
  visual_score = 0.80
  audio_score  = 0.74
  agreement    = high
  final        = SOURCE_MATCH, high confidence
```

If visual and audio paths disagree, do not average them blindly:


| Visual evidence | Audio evidence | Action |
| :-- | :-- | :-- |
| Strong source | Strong source | `SOURCE_MATCH` |
| Strong source | Weak/absent | `SOURCE_MATCH`, lower confidence |
| Weak visual | Strong source | `UNKNOWN` or low-confidence `SOURCE_MATCH` |
| Strong source | Strong contradiction | Human review / `UNKNOWN` |
| No visual path | Strong audio | `AUDIO_ONLY_CANDIDATE`, not visual provenance |

A relevant open implementation is [romanak/VideoSimilarityLocalization](https://github.com/romanak/VideoSimilarityLocalization), which explores multimodal video-similarity detection and localization using audio-visual features.[^7_4]

## 3. Contrastive video-reuse learning

A 2025/2026 manuscript proposes a Siamese network fine-tuned with contrastive learning for **video reuse detection** under online-sharing conditions.[^7_5]

This is relevant if IDEOGEN evolves beyond “was this copied from this exact source?” into:

- detecting reused footage across many sources;
- grouping near-duplicate source clips;
- detecting reposts with new overlays or music;
- building a source-footprint database.


### Use case

Train a contrastive model so that:

- two views of the same source footage are close;
- different footage from the same event is not forced together;
- transformed crops/reframes remain close to their origin;
- inserted B-roll remains far from unrelated source footage.

This could eventually replace hand-tuned SSCD similarity thresholds with a learned reuse score—but only after your deterministic SSCD + TN pipeline is stable.

## 4. Robustness to temporal attacks

A 2025 paper addresses temporal attacks in video-copy detection and proposes selecting frames at **local maxima of inter-frame differences**, improving robustness while reducing computation.[^7_6]

This is useful for IDEOGEN because editors may:

- drop frames;
- change speed;
- duplicate frames;
- insert short B-roll;
- use jump cuts;
- apply time remapping.


### Ingestion improvement

Instead of sampling only at fixed 0.5-second intervals, add frames at local motion/change maxima:

```text
base grid:          0.0, 0.5, 1.0, 1.5, 2.0
motion maxima:      0.37, 1.18, 1.83
shot boundaries:    0.92
```

This improves the chance of capturing distinctive frames while avoiding redundant near-identical frames.

## 5. Efficient retrieval at larger scale

A 2026 paper on efficient logic-gate networks targets video-copy detection under diverse distortions at very large scale. It is not a first-choice component for IDEOGEN today, but it signals where the field is going: **binary/compact descriptors and cheap similarity estimation** for massive corpora.[^7_7]

For IDEOGEN, the practical version is:

1. SSCD float descriptors for accurate retrieval.
2. Optional binary quantization for a coarse first-pass index.
3. Exact float verification only for top candidates.

This preserves accuracy while reducing memory and search cost as your source library grows.

## 6. Regional-token copy localization

The ECCV 2024 **Self-Supervised Video Copy Localization with Regional Token Representation** remains one of the most directly relevant future directions. It incorporates regional tokens into a ViT and uses self-supervised learning for copy localization, specifically addressing local regional information.[^7_8][^7_9]

The successor direction, **Tracing Copied Pixels and Regularizing Patch Affinity in Copy Detection**, extends this from regional similarity toward explicit pixel traceability.[^7_2][^7_1]

### Future IDEOGEN model

A realistic future model would output:

```json
{
  "short_interval": [21.0, 35.0],
  "source_interval": [192.1, 206.4],
  "region": "top_panel",
  "label": "SOURCE_MATCH",
  "confidence": 0.91,
  "evidence": {
    "temporal_path_frames": 27,
    "sscd_score": 0.78,
    "patch_affinity": 0.84,
    "geometric_inliers": 63,
    "estimated_transform": "crop+scale",
    "source_bbox": [310, 90, 1180, 760],
    "short_bbox": [0, 0, 1080, 960]
  }
}
```

That is much more useful than a scalar similarity score.

## Updated technology roadmap

### Now: deterministic, explainable baseline

**0–3 months**

- SSCD global + regional descriptors.
- FAISS retrieval.
- Background score normalization.
- Temporal Network / DP alignment.
- HMM/Viterbi track smoothing.
- LightGlue verification for top candidates.
- VCSL-style temporal evaluation.

This should solve most ASR-alignment, sampling, crop, and split-screen failures.

### Near term: regional intelligence

**3–6 months**

- Collage/PiP layout detection.
- Overlay and text masking.
- DINOv2 patch or regional-token evidence.
- Per-region TN tracks.
- Synthetic transitive-edit data generation.
- Separate calibration for full-frame, cropped, PiP, and split-screen cases.

This is where you should expect the biggest gain on your real IDEOGEN dataset.

### Medium term: learned provenance

**6–12 months**

- Train a small similarity-map segmenter:
    - input: normalized visual/audio similarity matrices;
    - output: per-frame `SOURCE` / `INSERTED` / `UNKNOWN` probabilities and source-time offsets.
- Fine-tune regional-token features using synthetic PiP/split-screen edits.
- Add audio as a bounded secondary channel.
- Use active learning: send only uncertain or contradictory cases to human review.


### Long term: pixel-traceable provenance

**12+ months**

- Adopt PixTrace-style pixel-coordinate tracing.
- Train CopyNCE-style patch-affinity learning.
- Produce pixel masks showing exactly which short regions came from which source regions.
- Support multi-generation tracing: original → edited copy → repost → re-edited short.

This is the most defensible long-term product capability: not just “source match,” but **visual provenance with spatial evidence**.

## What to avoid

| Tempting approach | Why to avoid |
| :-- | :-- |
| Large VLM as primary matcher | Expensive, coarse, weak at dense temporal/region correspondence |
| One global video embedding | Cannot localize partial copies or split-screen panels |
| Lowering thresholds to improve recall | Will recreate false positives and make `UNKNOWN` meaningless |
| Audio-only matching | Cannot establish visual pixel provenance |
| End-to-end learned system before a deterministic baseline | Hard to debug; likely repeats your current 0/19 failure |
| Dense LoFTR on every frame | Too expensive; reserve for hard candidate pairs |
| A single universal threshold | Different edit types need separate calibration |
| Canvas-only matching | Fundamentally unable to resolve split-screen provenance |

## Updated strongest recommendation

Keep the near-term architecture:

```text
SSCD global + regional descriptors
  → score-normalized FAISS retrieval
  → per-region Temporal Network alignment
  → selective LightGlue verification
  → HMM/Viterbi provenance tracks
```

Then evolve it toward:

```text
+ audio-visual temporal fusion
+ regional-token ViT features
+ synthetic transitive-edit training
+ learned similarity-map segmenter
+ PixTrace-style pixel traceability
```

The most valuable future capability is not a bigger classifier. It is a system that outputs a **traceable mapping**:

```text
short time × short region → source time × source region → transform → confidence
```

That formulation directly solves your current failures and gives IDEOGEN a defensible, explainable provenance product. The strongest immediate research threads to track are PixTrace/CopyNCE for pixel traceability, regional-token copy localization for PiP/split screens, and audio-visual localization for short or visually degraded copied segments.[^7_3][^7_8][^7_1]

<span style="display:none">[^7_10][^7_11][^7_12][^7_13][^7_14][^7_15][^7_16][^7_17][^7_18][^7_19][^7_20][^7_21][^7_22][^7_23][^7_24][^7_25][^7_26][^7_27][^7_28][^7_29][^7_30][^7_31][^7_32][^7_33][^7_34][^7_35][^7_36][^7_37]</span>

<div align="center">⁂</div>

[^7_1]: https://openaccess.thecvf.com/content/ICCV2025/html/Lu_Tracing_Copied_Pixels_and_Regularizing_Patch_Affinity_in_Copy_Detection_ICCV_2025_paper.html

[^7_2]: https://arxiv.org/abs/2602.17484v2

[^7_3]: https://link.springer.com/article/10.1007/s44443-026-00578-w?error=cookies_not_supported\&code=00cdea10-c5ef-4bb6-a87f-f4276a4936d7

[^7_4]: https://github.com/romanak/VideoSimilarityLocalization

[^7_5]: https://arxiv.org/pdf/2610.17098.pdf

[^7_6]: https://arxiv.org/html/2501.11171v1

[^7_7]: https://arxiv.org/html/2604.21694v1

[^7_8]: https://eccv.ecva.net/virtual/2024/poster/1083

[^7_9]: https://www.ecva.net/papers.php/papers/eccv_2024/papers_ECCV/papers/03697.pdf

[^7_10]: https://arxiv.org/abs/2304.11964

[^7_11]: https://openaccess.thecvf.com/ICCV2025?day=2025-10-22

[^7_12]: https://iccv.thecvf.com/virtual/2025/papers.html

[^7_13]: https://openaccess.thecvf.com/content/ICCV2025/papers/Cai_DeepShield_Fortifying_Deepfake_Video_Detection_with_Local_and_Global_Forgery_ICCV_2025_paper.pdf

[^7_14]: https://arxiv.org/html/2604.12148v1

[^7_15]: https://arxiv.org/html/2606.02441v1

[^7_16]: https://iccv.thecvf.com/media/iccv-2025/Slides/828_8JhyCpe.pdf

[^7_17]: https://openaccess.thecvf.com/content/WACV2026/html/Anshul_A-V_Representation_Learning_via_Audio_Shift_Prediction_for_Multimodal_Deepfake_WACV_2026_paper.html

[^7_18]: https://link.springer.com/article/10.1007/s11263-025-02687-x?error=cookies_not_supported\&code=7d53e73b-724a-4a69-b01a-efd15dfa92d8

[^7_19]: https://openaccess.thecvf.com/content/WACV2026/papers/Koutlis_AuViRe_Audio-visual_Speech_Representation_Reconstruction_for_Deepfake_Temporal_Localization_WACV_2026_paper.pdf

[^7_20]: https://arxiv.org/html/2607.04472v1

[^7_21]: https://arxiv.org/html/2605.08723v1

[^7_22]: https://arxiv.org/html/2606.07090v1

[^7_23]: https://openaccess.thecvf.com/content/CVPR2026F/papers/Sun_Background-Compensated_Audio-Visual_Semantic_Modulation_Framework_for_Audio-Visual_Event_Localization_CVPRF_2026_paper.pdf

[^7_24]: https://arxiv.org/html/2203.09324v2

[^7_25]: https://github.com/topics/audio-visual-learning?o=desc\&s=updated

[^7_26]: https://github.com/topics/audio-visual-learning

[^7_27]: https://openaccess.thecvf.com/content/ICCV2025/papers/Lu_Tracing_Copied_Pixels_and_Regularizing_Patch_Affinity_in_Copy_Detection_ICCV_2025_paper.pdf

[^7_28]: https://openaccess.thecvf.com/content/WACV2025/papers/Rahman_Frame_by_Familiar_Frame_Understanding_Replication_in_Video_Diffusion_Models_WACV_2025_paper.pdf

[^7_29]: https://scholarbank.nus.edu.sg/entities/publication/1df58776-a96d-434e-ae4e-298d79393417

[^7_30]: https://arxiv.org/pdf/2108.01817v1.pdf

[^7_31]: https://mixpeek.com/research/video-similarity-challenge

[^7_32]: https://ar5iv.labs.arxiv.org/html/2203.02654

[^7_33]: https://github.com/guozihang/awesome-video-copy-localization

[^7_34]: https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/01818.pdf

[^7_35]: https://arxiv.org/html/2211.13090v2

[^7_36]: https://link.springer.com/article/10.1007/s11042-018-6345-2?error=cookies_not_supported\&code=75080441-eadb-4697-bb7d-e705163ea216

[^7_37]: https://arxiv.org/html/2605.20821v1


---

# contineu

Continuing from the implementation side: the most actionable detail is that Meta’s own VCL pipeline computes a full query-reference frame similarity matrix $S = QR^\top$, feeds it to a Temporal Network, and outputs **temporal bounding boxes**—not a single similarity score. That is the exact data structure IDEOGEN should make central.[^8_1]

## The similarity matrix is the product

For IDEOGEN, stop thinking of matching as:

```text
short frame → one expected source frame
```

Think of it as:

```text
short descriptor matrix Q  ×  source descriptor matrix Rᵀ
                  ↓
        similarity matrix S
                  ↓
        temporal paths / boxes
                  ↓
        provenance tracks
```

Formally:

$$
S_{i,j} = q_i \cdot r_j
$$

where $q_i$ is a short-frame descriptor and $r_j$ is a source-frame descriptor. Meta’s challenge baseline explicitly constructs this matrix and passes it to a Temporal Network to estimate localization as temporal bounding boxes.[^8_1]

For IDEOGEN, build one matrix per evidence channel:

```text
S_canvas  = SSCD(short_canvas_frames, source_canvas_frames)
S_top     = SSCD(short_top_region,    source_frames)
S_bottom  = SSCD(short_bottom_region, source_frames)
S_pip     = SSCD(short_pip_region,    source_frames)
S_patch   = DINOv2_patch(short_region, source_frames)
S_audio   = audio_embedding(short, source)
```

Each matrix can support a different provenance conclusion.

## Sparse TN: practical scaling trick

You do **not** need to compare every short frame with every source frame. The fast PVCD approach builds a reconstructed similarity matrix from KNN results: only the top-K retrieved source frames for each query frame receive nonzero similarity; all other entries are zero. It then applies TN to that sparse matrix.[^8_2]

This is the right default for IDEOGEN:

```text
1. FAISS retrieves top-K source frames for each short frame/region.
2. Build sparse S with only those K entries.
3. Run TN over the sparse graph.
4. Extract high-scoring temporal paths.
```

Benefits:

- retrieval remains cheap;
- TN operates on a small candidate graph;
- multiple source-time hypotheses survive;
- you avoid dense $N \times M$ matrix storage.

The fast PVCD paper also uses a diagonalization CNN to refine the similarity matrix before TN, explicitly to improve localization. That is a good future upgrade, but do not build it before the sparse SSCD + TN baseline works.[^8_2]

## TN path extraction in more detail

Treat every retained match $(i,j,s)$ as a node, where:

- $i$ = short-frame index,
- $j$ = source-frame index,
- $s$ = normalized similarity.

Connect node $(i,j)$ to $(i',j')$ when:

$$
i' > i,\quad j' > j,\quad \rho_{\min} \le \frac{j'-j}{i'-i} \le \rho_{\max}
$$

The path score is:

$$
\text{score}(P) =
\sum_{(i,j) \in P} s_{i,j}
-
\lambda \cdot \text{gap\_penalty}(P)
-
\mu \cdot \text{ratio\_penalty}(P)
$$

Then extract the best path or multiple non-overlapping high-scoring paths.

### Recommended initial constraints

| Parameter | Start value | Notes |
| :-- | --: | :-- |
| Top-K per short frame | 10 | Enough to tolerate retrieval noise |
| $\rho_{\min}$ | 0.5 | Allows 2x speed-up |
| $\rho_{\max}$ | 2.0 | Allows 2x slow-down |
| Minimum path length | 3 matches | Avoids one-frame artifacts |
| Maximum short gap | 1.0 s | Handles dropped/inserted frames |
| Maximum source gap | 2.0 s | Handles time remapping |
| Minimum normalized score | Calibrated | Do not freeze prematurely |

The third-place Meta solution describes TN exactly this way: matched frames become nodes, similarities become edge weights, and the maximum-weight path indicates the copied segment.[^8_3]

## Multi-region fusion without destroying evidence

For each short timestamp $t$, retain separate region tracks:

```text
t = 22.0s

canvas:
  best source time: none
  score: 0.18
  state: UNKNOWN

top_panel:
  best source time: 192.4s
  score: 0.81
  TN path length: 28
  state: SOURCE_MATCH

bottom_panel:
  best source time: none
  score: 0.11
  state: INSERTED_VISUAL
```

Then reconcile using explicit rules:


| Condition | Output |
| :-- | :-- |
| Canvas source path strong | `SOURCE_MATCH` |
| One panel strong source, other weak/inserted | `SPLIT_SOURCE` |
| Two panels match different source intervals | `MULTI_SOURCE` |
| Canvas weak but one panel strong | `PARTIAL_SOURCE` |
| No canvas or panel path | `UNKNOWN` |
| Canvas source but panels conflict | `REVIEW` or region-level output |

Never compute:

```python
final_score = mean(canvas_score, top_score, bottom_score)
```

That is how a valid top-panel source match gets erased by an inserted bottom panel.

## Better negative handling

Your current system likely conflates three different kinds of “no match”:

1. **True insertion** — visually unrelated B-roll, still image, graphic, or generated footage.
2. **Unmatchable source content** — blurred, low-texture, heavily overlaid, or visually degraded source footage.
3. **Pipeline failure** — frame not sampled, retrieval missed, alignment failed, or gate rejected a true match.

Emit separate states internally:

```text
SOURCE_MATCH
INSERTED_VISUAL
UNMATCHABLE_VISUAL
PIPELINE_FAILURE
UNKNOWN
```

Then map to the user-facing taxonomy:

```text
SOURCE_MATCH          → SOURCE_MATCH
INSERTED_VISUAL       → INSERTED_VISUAL
UNMATCHABLE_VISUAL    → UNKNOWN
PIPELINE_FAILURE      → UNKNOWN + repair queue
UNKNOWN               → UNKNOWN
```

This prevents “abstention” from hiding real engineering defects.

## Calibration by edit type

Do not calibrate one global threshold. Build separate calibration sets and thresholds for:


| Edit class | Primary evidence | Main risk |
| :-- | :-- | :-- |
| Full-frame source clip | SSCD canvas + TN | Overlays, color grading |
| Cropped/reframed source | Regional SSCD + TN + geometry | Wrong crop hypothesis |
| Split-screen source | Panel SSCD + TN | Canvas/panel conflict |
| PiP source | Regional SSCD + patch evidence | Small-region dilution |
| Still-image insert | Repeated frames, no TN path | False match to static source frame |
| Short B-roll insert | No stable TN path | Sparse sampling miss |
| Screen recording / UI footage | Patch/local features | Low texture and text confusion |
| Speed-ramped source | TN with flexible ratio | Path fragmentation |

For each class, track precision, recall, temporal IoU, and `UNKNOWN` rate separately.

## A concrete calibration dataset

Build four buckets from your reviewed examples:

### Bucket A — easy source

- Full-frame source clips.
- Minimal crop or overlay.
- Goal: validate SSCD + TN baseline.


### Bucket B — reframed source

- 9:16 crops of 16:9 source.
- Zoom, pan, padding, aspect-ratio changes.
- Goal: validate regional SSCD and crop-hypothesis search.


### Bucket C — split-screen source

- Top/bottom or left/right source/inserted mixes.
- PiP source windows.
- Goal: validate independent regional tracks.


### Bucket D — hard negatives

- Inserted B-roll.
- Still images.
- Captions, logos, end cards.
- Color cards and black frames.
- Similar but non-source footage.

Bucket D is essential. Without it, you will again improve recall by making the system call everything `SOURCE_MATCH`.

## Future model: provenance transformer

Once the deterministic pipeline works, train a compact model on the similarity matrices—not on raw video.

Input features per short frame:

```text
[
  best_canvas_score,
  best_region_score,
  second_best_region_score,
  TN_path_score,
  TN_path_length,
  source_time_variance,
  audio_alignment_score,
  geometric_support,
  overlay_ratio,
  static_frame_flag,
  low_texture_flag
]
```

Output:

```text
P(SOURCE_MATCH)
P(INSERTED_VISUAL)
P(UNKNOWN)
source_time_offset
region attribution
```

This is a small sequence model over time, not a video foundation model. It learns how to combine evidence channels and can materially reduce hand-tuned thresholds.

## Research threads worth tracking

| Direction | Why it matters | Status for IDEOGEN |
| :-- | :-- | :-- |
| SSCD + score normalization + TN | Proven production baseline for partial-copy localization | Build now [^8_4][^8_1] |
| Sparse KNN similarity matrices | Makes TN scalable without dense comparison | Build now [^8_2] |
| Regional-token ViT copy localization | Directly targets PiP/local copied regions | Test after baseline [^8_5] |
| PixTrace / CopyNCE | Pixel-level traceability and patch-affinity learning | Future differentiator [^8_6][^8_7] |
| Audio-visual localization | Helps short/degraded copied segments; not a pixel-provenance substitute | Add as secondary channel [^8_8][^8_9] |
| Contrastive video-reuse learning | Useful for source-footprint databases and repost detection | Later [^8_10] |
| Temporal-attack-robust sampling | Better frame selection under speed/frame manipulation | Add to ingestion sampler [^8_11] |
| Efficient compact descriptors | Relevant at very large source-library scale | Later [^8_12] |

## Next concrete build milestone

Build a **Provenance Matrix Explorer**:

```text
Input:
  short_id, source_id, region_id

Output:
  1. Short timeline with sampled frames and shot cuts
  2. Source timeline with retrieved candidates
  3. Normalized similarity heatmap
  4. TN paths overlaid on heatmap
  5. Per-region heatmaps
  6. Predicted SOURCE / INSERTED / UNKNOWN track
  7. Human-label overlay
  8. Failure-code assignment
```

This is the highest-leverage engineering artifact because it makes every current failure observable:

- missing sampling;
- retrieval miss;
- normalization suppression;
- TN failure;
- regional mismatch;
- geometric false rejection;
- bad HMM smoothing.

Once you can see **where** the evidence breaks, you can fix the right subsystem instead of lowering thresholds.

## Final position

Your system should converge on this architecture:

```text
Region-aware SSCD ingestion
  → score-normalized sparse FAISS retrieval
  → per-region similarity matrices
  → Temporal Network alignment
  → selective geometric verification
  → HMM/Viterbi provenance tracks
  → future pixel-traceable explanations
```

The near-term implementation should be deterministic and debuggable. The medium-term upgrade should learn how to fuse canvas, regional, patch, audio, and geometric evidence. The long-term differentiator is **pixel-level provenance**: showing not only that a short interval came from the source, but exactly which source region, under which transform, with what confidence. Meta’s VCL formulation, sparse PVCD retrieval, and the newer regional-token/pixel-tracing work all point toward that same architecture.[^8_6][^8_1][^8_2]

<span style="display:none">[^8_13][^8_14][^8_15][^8_16][^8_17][^8_18][^8_19][^8_20][^8_21][^8_22]</span>

<div align="center">⁂</div>

[^8_1]: https://arxiv.org/html/2306.09489

[^8_2]: https://arxiv.org/html/2105.01713v2

[^8_3]: https://arxiv.org/pdf/2304.11964v2.pdf

[^8_4]: https://github.com/facebookresearch/vsc2022/blob/main/docs/baseline.md

[^8_5]: https://eccv.ecva.net/virtual/2024/poster/1083

[^8_6]: https://openaccess.thecvf.com/content/ICCV2025/html/Lu_Tracing_Copied_Pixels_and_Regularizing_Patch_Affinity_in_Copy_Detection_ICCV_2025_paper.html

[^8_7]: https://arxiv.org/abs/2602.17484v2

[^8_8]: https://link.springer.com/article/10.1007/s44443-026-00578-w?error=cookies_not_supported\&code=00cdea10-c5ef-4bb6-a87f-f4276a4936d7

[^8_9]: https://github.com/romanak/VideoSimilarityLocalization

[^8_10]: https://arxiv.org/pdf/2610.17098.pdf

[^8_11]: https://arxiv.org/html/2501.11171v1

[^8_12]: https://arxiv.org/html/2604.21694v1

[^8_13]: https://bridges.monash.edu/articles/dataset/AV-Deepfake1M/24631812

[^8_14]: https://research.monash.edu/en/publications/iglitch-in-the-matrixi-a-large-scale-benchmark-for-content-driven

[^8_15]: https://unav100.github.io/

[^8_16]: https://iccv.thecvf.com/media/iccv-2025/Slides/828_8JhyCpe.pdf

[^8_17]: https://openaccess.thecvf.com/content/CVPR2023W/L3D-IVU/papers/Kordopatis-Zilos_Self-Supervised_Video_Similarity_Learning_CVPRW_2023_paper.pdf

[^8_18]: https://arxiv.org/html/2211.13090v2

[^8_19]: https://arxiv.org/pdf/2108.01817v1.pdf

[^8_20]: https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/01818.pdf

[^8_21]: https://ar5iv.labs.arxiv.org/html/2203.02654

[^8_22]: https://github.com/guozihang/awesome-video-copy-localization


---

# continue more deep see if there are projects of that of ideas that i do and to see what are their ways

Yes—there are projects adjacent to IDEOGEN, but **none appears to combine all of your requirements**: source-to-short temporal localization, crop/reframe tolerance, split-screen region attribution, inserted-B-roll detection, and continuous provenance tracks. The closest projects split into four families: reuse detection, duplicate finding, provenance metadata, and research copy localization.

## Closest existing projects

| Project | What it does | What it shares with IDEOGEN | What it lacks |
| :-- | :-- | :-- | :-- |
| [humlab/video_reuse_detector](https://github.com/humlab/video_reuse_detector) | Library for analyzing video material and finding reuse | Explicit “video reuse” framing; useful reference for pipeline structure | Likely not built for 9:16 reframes, split-screen attribution, or fine inserted-B-roll tracks [^9_1] |
| [0x90d/videoduplicatefinder](https://github.com/0x90d/videoduplicatefinder) | Cross-platform duplicate finder; supports partial clips, transformed copies, and audio fingerprinting | Detects cropped, mirrored, zoomed, letterboxed, and color-graded copies; reports clip offset | Duplicate-finder UX, not temporal provenance tracks or panel-level attribution [^9_2][^9_3] |
| [Light1Knight/video-fingerprinting-system](https://github.com/Light1Knight/video-fingerprinting-system) | “Shazam-like” visual video identification with fingerprint database | Content-based identification and fingerprint registry concept | Focused on identifying videos, not attributing regions or producing continuous source/inserted tracks [^9_4] |
| [metaloom/video4j-fingerprint](https://github.com/metaloom/video4j-fingerprint) | Java digital-video fingerprinting implementation | Practical fingerprint-index design | Explicitly notes weakness to rotation/mirroring; not a provenance system [^9_5] |
| [facebookresearch/vsc2022](https://github.com/facebookresearch/vsc2022) | Meta’s Video Similarity Challenge baseline: SSCD, FAISS, score normalization, TN localization | Closest research/engineering baseline for partial-copy temporal localization | Not a product; no split-screen panel attribution or inserted-B-roll semantics [^9_6][^9_7] |
| [FeipengMa6/VSC22-Submission](https://github.com/FeipengMa6/VSC22-Submission) | First-place VSC22 descriptor and matching solution | Align-then-refine localization; strong temporal matching reference | Research competition code; needs adaptation for editorial provenance [^9_8] |
| [line/Meta-AI-Video-Similarity-Challenge-3rd-Place-Solution](https://github.com/line/Meta-AI-Video-Similarity-Challenge-3rd-Place-Solution) | Regional descriptors for stacked/collage video plus TN alignment | Directly relevant to split-screen and stacked-video handling | Still framed as copy detection, not editor-facing provenance [^9_9][^9_10] |
| [MKLab-ITI/visil](https://github.com/MKLab-ITI/visil) | ViSiL fine-grained spatio-temporal video similarity | Region/frame features plus temporal similarity | General similarity model; not source-attribution product logic [^9_11][^9_12] |
| [transvcl/TransVCL](https://github.com/transvcl/TransVCL) | End-to-end video-copy localization | Learned temporal boundaries and confidence | Requires adaptation and may not handle your editorial transformations robustly [^9_13][^9_14] |
| [MarmikKaila/PRISM](https://github.com/MarmikKaila/PRISM-Provenance-Rich-Integrity-Semantic-Media-Authentication-System) | Multi-signal media authentication: video hash, audio fingerprint, motion, AV sync | Multi-evidence architecture and manipulation/splicing focus | More integrity/forensics-oriented than source-to-edit visual attribution [^9_15] |

## What their approaches teach you

### 1. Duplicate finders: transformed-copy matching

Video Duplicate Finder explicitly supports:

- partial clip detection,
- cropped, mirrored, zoomed, letterboxed, and color-graded copies,
- clip-offset estimation,
- audio fingerprinting,
- keyframe matching with consistent time offsets.[^9_2][^9_3]

Its useful idea is **reporting where in the source a clip begins**, not merely “these files match.” IDEOGEN should generalize that into a full mapping:

```text
short interval → source interval → transform → region → confidence
```

But duplicate finders generally operate at whole-clip granularity. They will not naturally tell you:

```text
00:14–00:21 INSERTED
00:21–00:35 SOURCE
TOP PANEL SOURCE / BOTTOM PANEL INSERTED
```


### 2. Meta VSC: temporal localization

Meta’s VSC2022 codebase is the strongest open reference for your core matching engine. Its SSCD baseline uses 512-D copy-detection descriptors, FAISS retrieval, score normalization, and VCSL’s Temporal Network for localization.[^9_6]

The challenge formulation estimates temporal correspondences between candidate copied pairs and produces temporal localization boxes. This is precisely the machinery needed to turn frame matches into:[^9_7]

```text
00:21–00:35 SOURCE_MATCH → source 03:12–03:26
```


### 3. LINE CVL: split-screen handling

The third-place VSC solution is especially relevant to your split-screen failures. It splits each frame into regions, extracts separate descriptors per region, concatenates adjacent frame descriptors for temporal context, and uses TN for alignment.[^9_9][^9_10]

That validates a key IDEOGEN design rule:

```text
Do not embed only the canvas.
Do not average panel evidence.
Build one temporal track per region hypothesis.
```


### 4. C2PA: provenance data model, not visual matching

C2PA / Content Credentials is not a visual-copy matcher. It is a standard for cryptographically bound provenance metadata: origin, edits, tools, AI involvement, and—more recently—regions of interest for localized modifications.[^9_16][^9_17]

It matters to IDEOGEN in a different way: **output schema and trust model**.

A future IDEOGEN report could align with C2PA-style assertions:

```json
{
  "assertion_type": "ideogen.visual_provenance",
  "short_interval": [21.0, 35.0],
  "source_asset": "src_001",
  "source_interval": [192.1, 206.4],
  "region": "top_panel",
  "label": "SOURCE_MATCH",
  "transform": {
    "type": "crop_and_scale",
    "source_bbox": [310, 90, 1180, 760],
    "short_bbox": [0, 0, 1080, 960]
  },
  "evidence": {
    "temporal_path_frames": 27,
    "sscd_score": 0.78,
    "patch_affinity": 0.84,
    "geometric_inliers": 63
  }
}
```

C2PA can record editing history and localized modifications, but it cannot discover that an unmarked short reused source footage. Your visual-provenance engine fills that gap; C2PA-style metadata can make the result portable and auditable.[^9_17][^9_18]

## Ideas from your approach that already exist

Your instinct to combine several signals is well supported:


| Your idea | Existing analogue |
| :-- | :-- |
| Perceptual fingerprints + ORB/RANSAC | Classic copy detection: global filtering followed by local geometric verification [^9_19] |
| Registered appearance correlation | Fine-grained spatio-temporal similarity, as in ViSiL [^9_11] |
| Temporal consistency | Temporal Network alignment and temporal Hough voting [^9_20][^9_21] |
| Whole-canvas vs panel evidence | LINE CVL regional descriptors for stacked video [^9_9] |
| Source-native vs inserted B-roll | Partial-copy localization with temporal boxes [^9_7] |
| Cached embeddings | SSCD/FAISS descriptor-index workflow [^9_6] |
| Human-reviewed examples | Calibration/evaluation sets; synthetic transitive-edit generation can extend them [^9_22] |

So your idea is not wrong—it is **under-specified**. The missing piece is not another fingerprint; it is a formal evidence-fusion and temporal-localization layer.

## What no existing project fully solves

IDEOGEN’s differentiated product would combine:

1. **Open-vocabulary source retrieval** — do not assume the correct source timestamp.
2. **Partial-copy temporal localization** — recover `short_interval → source_interval`.
3. **Region-aware attribution** — canvas, crop, PiP, split-screen panels.
4. **Insertion detection** — identify intervals with no stable source path.
5. **Continuous tracks** — not frame-by-frame labels.
6. **Explainable evidence** — similarity, temporal path, geometry, patch affinity, and transform.
7. **Provenance export** — C2PA-compatible assertions or a similar structured report.

That combination is your product moat.

## A practical “build versus borrow” map

| Need | Borrow / adapt | Build yourself |
| :-- | :-- | :-- |
| Frame descriptors | SSCD from `vsc2022` | Regional descriptor policy |
| Vector retrieval | FAISS | Region-aware index schema |
| Temporal localization | VCSL TN from `vsc2022` | Multi-path and multi-region fusion |
| Split-screen matching | LINE CVL regional approach | Layout hypothesis manager |
| Geometric verification | LightGlue | Evidence scoring and gating |
| Track smoothing | HMM/Viterbi | Shot-aware state machine |
| Evaluation | VCSL / VSC metrics | IDEOGEN-specific failure taxonomy |
| Provenance export | C2PA concepts | IDEOGEN provenance schema |
| Training data | Synthetic edit generator | Transitive-edit ground truth |

## Recommended project strategy

### Phase 1 — Reproduce the closest baseline

Use `facebookresearch/vsc2022` to reproduce:

```text
SSCD descriptors → score normalization → FAISS → Temporal Network → temporal boxes
```

Evaluate it on your 19 reviewed cases using temporal IoU. This tells you how much of the problem is already solved by existing machinery.[^9_6][^9_7]

### Phase 2 — Add IDEOGEN-specific regional logic

Borrow LINE CVL’s regional-descriptor idea:

```text
canvas
center crop
top/bottom
left/right
thirds
quadrants
PiP
overlay-free regions
```

Build separate similarity matrices and TN paths per region. This is the most direct fix for your 64 canvas/panel conflicts.[^9_10][^9_9]

### Phase 3 — Add editorial provenance semantics

Add labels and transitions that duplicate finders do not have:

```text
SOURCE_MATCH
INSERTED_VISUAL
SPLIT_SOURCE
MULTI_SOURCE
PARTIAL_SOURCE
UNMATCHABLE_VISUAL
PIPELINE_FAILURE
UNKNOWN
```

Use shot boundaries as permissible transition points and HMM smoothing to prevent flickering.

### Phase 4 — Add explainability

For every track, retain:

```json
{
  "short_interval": [21.0, 35.0],
  "source_interval": [192.1, 206.4],
  "region": "top_panel",
  "label": "SOURCE_MATCH",
  "tn_path_score": 18.4,
  "sscd_score": 0.78,
  "patch_affinity": 0.84,
  "geometric_inliers": 63,
  "estimated_transform": "crop+scale",
  "source_bbox": [310, 90, 1180, 760]
}
```

This is what distinguishes IDEOGEN from a duplicate finder.

### Phase 5 — Add provenance export

Map internal tracks to C2PA-like assertions:

```text
created
edited
cropped
resized
region_modified
source_referenced
```

C2PA supports assertions about origin, modifications, and localized regions of interest, so it is a sensible interoperability target for the report layer—even though it does not perform the visual matching itself.[^9_16][^9_17]

## Bottom line

The closest existing systems are:

- **Meta VSC2022** for the matching/localization engine;
- **LINE CVL’s third-place solution** for regional/split-screen descriptors;
- **Video Duplicate Finder** for transformed-copy and clip-offset UX;
- **C2PA** for provenance metadata and report interoperability.

But IDEOGEN’s actual product—**continuous, region-aware, editor-facing source provenance for short-form derivative videos**—does not appear to exist as a complete open-source system. Your best strategy is to borrow the VSC2022/LINE CVL matching core, then build the missing provenance semantics, regional track reconciliation, and explainable evidence layer around it.[^9_2][^9_9][^9_6][^9_16]

<span style="display:none">[^9_23][^9_24][^9_25][^9_26][^9_27][^9_28][^9_29][^9_30][^9_31][^9_32][^9_33][^9_34][^9_35][^9_36][^9_37][^9_38][^9_39][^9_40][^9_41][^9_42][^9_43]</span>

<div align="center">⁂</div>

[^9_1]: https://github.com/humlab/video_reuse_detector

[^9_2]: https://github.com/0x90d/videoduplicatefinder

[^9_3]: https://hysenlabs.com/projects/0x90d-videoduplicatefinder

[^9_4]: https://github.com/Light1Knight/video-fingerprinting-system

[^9_5]: https://github.com/metaloom/video4j-fingerprint

[^9_6]: https://github.com/facebookresearch/vsc2022/blob/main/docs/baseline.md

[^9_7]: https://arxiv.org/html/2306.09489

[^9_8]: https://github.com/FeipengMa6/VSC22-Submission

[^9_9]: https://github.com/line/Meta-AI-Video-Similarity-Challenge-3rd-Place-Solution

[^9_10]: https://arxiv.org/html/2304.11964v2

[^9_11]: https://github.com/MKLab-ITI/visil

[^9_12]: https://github.com/orgs/MKLab-ITI/repositories

[^9_13]: https://github.com/transvcl/TransVCL

[^9_14]: https://arxiv.org/html/2211.13090v2

[^9_15]: https://github.com/MarmikKaila/PRISM-Provenance-Rich-Integrity-Semantic-Media-Authentication-System

[^9_16]: https://spec.c2pa.org/specifications/specifications/2.4/explainer/Explainer.html

[^9_17]: https://c2pa.org/a-new-implementation-guide-for-content-credentials/

[^9_18]: https://digitalpreservation.gov/meetings/DSA2025/010303_murray-potter_DSA2025-C2PA-G_LAM.pdf

[^9_19]: https://arxiv.org/html/2106.09672v4

[^9_20]: https://scholarbank.nus.edu.sg/entities/publication/1df58776-a96d-434e-ae4e-298d79393417

[^9_21]: https://arxiv.org/html/1908.07410v1

[^9_22]: https://eccv.ecva.net/virtual/2024/poster/1083

[^9_23]: https://arxiv.org/abs/2304.11964

[^9_24]: https://arxiv.org/pdf/1912.05018v4.pdf

[^9_25]: https://arxiv.org/html/2610.04151v1

[^9_26]: https://arxiv.org/html/2511.12834

[^9_27]: https://github.com/cgallic/video-review-os

[^9_28]: https://github.com/zenstory-ai/video-recap-skills/blob/main/README.en.md

[^9_29]: https://wieslawsoltes.github.io/UnoSpace/projects/videospace/index.html

[^9_30]: https://github.com/cgallic/video-review-os/blob/main/README.md

[^9_31]: https://datascale-ai.github.io/data_engineering_book/en/part14/p14_video_generation/

[^9_32]: https://media.defense.gov/2025/Jan/29/2003634788/-1/-1/0/CSI-CONTENT-CREDENTIALS.PDF

[^9_33]: https://spec.c2pa.org/specifications/specifications/2.2/explainer/Explainer.html

[^9_34]: http://spec.c2pa.org/specifications/specifications/2.3/explainer/\_attachments/Explainer.pdf

[^9_35]: https://spec.c2pa.org/specifications/specifications/1.4/explainer/Explainer.html

[^9_36]: https://spec.c2pa.org/specifications/specifications/2.2/explainer/\_attachments/Explainer.pdf

[^9_37]: https://spec.c2pa.org/specifications/specifications/2.3/specs/ContentCredentials.html

[^9_38]: https://spec.c2pa.org/specifications/specifications/2.4/specs/C2PA_Specification.html

[^9_39]: https://c2pa.org/wp-content/uploads/sites/33/2026/07/Content-Credentials-Deployment-Guidance.pdf

[^9_40]: https://contentcredentials.org/

[^9_41]: https://spec.c2pa.org/specifications/specifications/2.2/specs/C2PA_Specification

[^9_42]: https://en.wikipedia.org/wiki/Content_Credentials

[^9_43]: https://github.com/sschnug/pyVideoPartialCopyDetector


---

# continue more

A major additional research thread is **Alignable Video Retrieval (AVR)**. It is not framed as copyright detection, but its pipeline is almost exactly IDEOGEN’s: retrieve candidate clips from a large collection, rerank them by whether they can be temporally aligned, then align the best candidate with DTW over contextualized frame features.[^10_1][^10_2]

## AVR: a better retrieval formulation

AVR defines the task as: given a query clip, find the best alignable clip in a large collection and temporally synchronize it. Its three-stage pipeline is:

1. **Candidate retrieval:** KNN over clip-level embeddings.
2. **Alignability reranking:** a novel metric, DRAQ, filters candidates that merely look similar but cannot be temporally aligned.
3. **Temporal alignment:** DTW over contextualized per-frame features.[^10_2][^10_1]

This solves a subtle failure in your current system: a source clip can have high average visual similarity but poor **alignability** because its internal event order, pacing, or temporal structure does not match. AVR explicitly optimizes for alignability, not just appearance similarity.[^10_1]

### IDEOGEN translation

```text
IDEOGEN query = short segment / region
IDEOGEN corpus = source video frames or clips

Stage 1: SSCD/DINOv2 KNN retrieval
Stage 2: DRAQ-like alignability reranking
Stage 3: DTW / TN temporal alignment
Stage 4: provenance track construction
```

This is a stronger formulation than “find nearest frame,” because it explicitly models whether a sequence of short frames can be mapped onto a coherent source-time trajectory.

## Coarse-to-fine retrieval is a proven pattern

The “Needle in a Haystack” work decomposes retrieval from a large video collection into two mutually reinforcing subtasks:

1. retrieve the right video from the collection;
2. localize the relevant temporal moment within that video.[^10_3]

It uses a coarse-to-fine alignment network with multi-level alignment information. This supports a two-tier IDEOGEN index:[^10_3]

```text
Tier 1: clip-level / second-level source embeddings
  → find likely source videos and broad time windows

Tier 2: frame-level / patch-level embeddings
  → localize exact source interval and region
```

This matters when your source library grows beyond a handful of videos. Instead of comparing a short against every source frame, first retrieve likely source videos and windows, then perform expensive regional and geometric analysis only there.

## Partially relevant retrieval is the right abstraction

**Partially Relevant Video Retrieval (PRVR)** treats retrieval as a multiple-instance-learning problem and learns both clip-scale and frame-scale similarity to determine partial relevance.[^10_4]

That is conceptually identical to IDEOGEN:

- a short may use only part of a source;
- a source may contribute several disjoint intervals;
- relevance may exist at clip level but require frame-level confirmation;
- a whole-video score is insufficient.

A useful future loss function is therefore multi-scale:

$$
L =
L_{\text{clip}} +
\alpha L_{\text{frame}} +
\beta L_{\text{region}} +
\gamma L_{\text{temporal-order}}
$$

Where:

- $L_{\text{clip}}$: short clip matches correct source clip;
- $L_{\text{frame}}$: frame-level temporal alignment is correct;
- $L_{\text{region}}$: correct panel/crop region matches;
- $L_{\text{temporal-order}}$: source-time ordering is preserved.


## Composed retrieval: future “edit-aware” search

ICCV 2025’s **Beyond Simple Edits** addresses composed video retrieval: retrieve a target video using a query video plus a textual description of dense modifications. It uses cross-attention fusion between visual and textual information to align dense query modifications with target videos.[^10_5]

For IDEOGEN, this suggests a future analyst interface:

```text
Query:
  “Find source footage used in this short,
   ignoring the captions and music,
   especially the cropped interview footage.”

System:
  visual provenance engine
  + edit-aware text conditioning
  → ranked source intervals and regions
```

This should **not** replace the deterministic provenance engine. But it could become a powerful analyst tool for ambiguous cases: “find likely source material, excluding captions/logos,” or “find source footage where the speaker appears.”

## SAGA: attribution as multi-granular output

SAGA addresses source attribution for generative AI videos, but its output structure is instructive. It performs attribution at five levels: authenticity, generation task, model version, development team, and precise generator.[^10_6]

IDEOGEN can adopt the same multi-granular philosophy:


| Level | IDEOGEN output |
| :-- | :-- |
| Authenticity | Is this short derived from a known source? |
| Source identity | Which source video(s)? |
| Temporal attribution | Which source intervals? |
| Spatial attribution | Which canvas/panel/region? |
| Transformation attribution | Crop, scale, reframe, overlay, speed change |
| Evidence attribution | Which signals supported the decision? |

That turns IDEOGEN from a binary matcher into a layered provenance system.

## Provenance metadata: complementary, not sufficient

C2PA/Content Credentials provides cryptographically verifiable manifests describing origin, edits, and modifications. Recent guidance emphasizes localized modification through Regions of Interest, including specific parts of an asset.[^10_7][^10_8]

But C2PA cannot discover provenance when metadata is absent, stripped, or falsified. IDEOGEN’s visual engine should therefore produce **inferred provenance assertions**, which can later be exported in a C2PA-compatible structure.

```json
{
  "type": "ideogen.inferred_source_usage",
  "short_asset": "short_001",
  "source_asset": "src_001",
  "short_interval": [21.0, 35.0],
  "source_interval": [192.1, 206.4],
  "region": "top_panel",
  "label": "SOURCE_MATCH",
  "confidence": 0.91,
  "evidence": {
    "visual_temporal_path": true,
    "regional_similarity": 0.84,
    "geometric_support": 63,
    "audio_alignment": 0.72
  }
}
```


## Revised future architecture

```text
                         ┌────────────────────────┐
                         │ SOURCE LIBRARY         │
                         └───────────┬────────────┘
                                     │
              clip-level index ← frame-level index ← patch/region index
                                     │
                                     ▼
        ┌────────────────────────────────────────────────────┐
        │ SHORT INGESTION                                    │
        │ guaranteed 2 fps + cuts + motion maxima + regions  │
        └────────────────────────┬───────────────────────────┘
                                 │
                                 ▼
                    Stage 1: coarse clip retrieval
                                 │
                                 ▼
                    Stage 2: alignability reranking
                                 │
                                 ▼
                    Stage 3: frame/region retrieval
                                 │
                                 ▼
                    Stage 4: similarity matrices
                                 │
              ┌──────────────────┼──────────────────┐
              ▼                  ▼                  ▼
        canvas TN          panel TN            audio TN
              └──────────────────┼──────────────────┘
                                 ▼
                    Stage 5: evidence fusion
                                 │
                                 ▼
                    Stage 6: geometric verification
                                 │
                                 ▼
                    Stage 7: HMM provenance tracks
                                 │
                                 ▼
                    Stage 8: provenance report / C2PA export
```


## What to test next

| Priority | Experiment | Hypothesis |
| --: | :-- | :-- |
| 1 | Add clip-level source index before frame-level retrieval | Reduces search cost and improves candidate quality |
| 2 | Add DRAQ-style alignability reranking | Filters visually similar but temporally inconsistent candidates |
| 3 | Add multi-scale clip/frame similarity | Improves partial-copy retrieval |
| 4 | Add audio as a bounded secondary channel | Helps when visual evidence is weak but not corrupted |
| 5 | Add motion-maxima sampling | Improves robustness to speed changes and frame drops |
| 6 | Add text-conditioned retrieval for analyst queries | Helps disambiguate hard cases without replacing visual provenance |
| 7 | Add C2PA-style provenance export | Makes output auditable and interoperable |

## Critical distinction

Do not confuse three different tasks:


| Task | Question | Suitable method |
| :-- | :-- | :-- |
| Duplicate detection | Is this the same video? | Hashes, global descriptors |
| Partial-copy localization | Which source interval was used? | SSCD + TN / DTW |
| Visual provenance | Which source region produced which short region? | Regional descriptors, patch affinity, geometry |
| Edit-aware retrieval | Find source footage matching this edit intent? | Composed retrieval / text-conditioned search |
| Media integrity | Was this file altered or signed? | C2PA, watermarking, forensic signals |

IDEOGEN needs the middle three. It should not collapse them into one model.

## Final roadmap

### Now

- SSCD global + regional descriptors.
- FAISS.
- Score normalization.
- TN/DTW alignment.
- HMM provenance tracks.
- VCSL-style temporal evaluation.


### Next

- Clip-level coarse index.
- DRAQ-style alignability reranking.
- Multi-scale clip/frame similarity.
- Regional TN tracks.
- Audio as secondary evidence.
- Motion-maxima sampling.


### Later

- Regional-token ViT fine-tuning.
- Synthetic transitive-edit training.
- Learned similarity-map segmenter.
- PixTrace-style pixel traceability.
- C2PA-compatible provenance export.
- Text-conditioned analyst retrieval.

The strongest new insight is that IDEOGEN should be positioned as an **alignable-video provenance system**, not merely a copy detector: first decide *which source material can be temporally aligned*, then decide *which regions and intervals are source-native*, then explain the transform and evidence. AVR’s retrieve–rerank–align pipeline, PRVR’s partial-relevance framing, and C2PA’s region-aware provenance model together provide a strong conceptual blueprint for that product.[^10_8][^10_4][^10_1]

<span style="display:none">[^10_10][^10_11][^10_12][^10_13][^10_14][^10_15][^10_16][^10_17][^10_18][^10_19][^10_20][^10_21][^10_22][^10_23][^10_24][^10_25][^10_26][^10_27][^10_28][^10_29][^10_30][^10_31][^10_32][^10_9]</span>

<div align="center">⁂</div>

[^10_1]: https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/01318.pdf

[^10_2]: https://en.papernotes.org/ECCV2024/llm_evaluation/sync_from_the_sea_retrieving_alignable_videos_from_large-scale_datasets/

[^10_3]: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0320661

[^10_4]: https://arxiv.org/html/2208.12510v2

[^10_5]: https://openaccess.thecvf.com/content/ICCV2025/html/Thawakar_Beyond_Simple_Edits_Composed_Video_Retrieval_with_Dense_Modifications_ICCV_2025_paper.html

[^10_6]: https://arxiv.org/html/2511.12834v2

[^10_7]: https://spec.c2pa.org/specifications/specifications/2.4/explainer/Explainer.html

[^10_8]: https://c2pa.org/a-new-implementation-guide-for-content-credentials/

[^10_9]: https://openaccess.thecvf.com/content/ICCV2025/supplemental/Thawakar_Beyond_Simple_Edits_ICCV_2025_supplemental.pdf

[^10_10]: https://arxiv.org/html/2606.23327v1

[^10_11]: https://arxiv.org/pdf/2501.11171v1.pdf

[^10_12]: https://arxiv.org/html/2601.08828v2

[^10_13]: https://pmc.ncbi.nlm.nih.gov/articles/PMC12080789/

[^10_14]: https://arxiv.org/html/2507.02790v1

[^10_15]: https://arxiv.org/html/2605.21002

[^10_16]: https://arxiv.org/html/2409.01445v1

[^10_17]: https://arxiv.org/html/2601.08565v2

[^10_18]: https://arxiv.org/html/2610.08137v2

[^10_19]: https://www.arxiv.org/pdf/2602.18681.pdf

[^10_20]: https://arxiv.org/html/2312.06729v2

[^10_21]: https://arxiv.org/pdf/2610.00973.pdf

[^10_22]: https://arxiv.org/pdf/2302.09522.pdf

[^10_23]: https://arxiv.org/abs/2110.07201

[^10_24]: https://mcml.ai/news/2026-02-05-research-insight-hannan/

[^10_25]: https://arxiv.org/pdf/2205.12886.pdf

[^10_26]: https://paperity.org/journal/188895/plos-one

[^10_27]: https://openreview.net/pdf/7cb827e17d12f52417581040008c770580e05874.pdf

[^10_28]: https://openreview.net/pdf/875d019fb5070873ce0564e8a175d24d3df4dc3f.pdf

[^10_29]: https://patents.google.com/patent/US20250342699A1/en

[^10_30]: https://link.springer.com/article/10.1007/s44443-026-00578-w?error=cookies_not_supported\&code=00cdea10-c5ef-4bb6-a87f-f4276a4936d7

[^10_31]: https://arxiv.org/html/1506.02588v2

[^10_32]: https://arxiv.org/pdf/2610.17098.pdf


---

# continue and find also youtobe content id ways

YouTube Content ID is best understood as a **rights-management matching system**, not a visual-provenance engine. It fingerprints rights-holder reference files, scans uploads for partial matches, and applies a preconfigured policy—monetize, track, or block. Its matching concepts are useful for IDEOGEN, but its policy layer is not what you need.[^11_1][^11_2]

## How Content ID works

Content ID has four conceptual stages:

```text
1. Rights holder submits reference file + ownership metadata
2. YouTube creates audio and/or visual fingerprints
3. Uploaded videos are scanned against the fingerprint database
4. A match triggers the rights holder’s policy
```

Google describes Content ID as an automated, scalable system in which copyright owners provide reference copies; YouTube scans uploads for matching content and applies the owner’s preferred policy. Its transparency report similarly describes reference files being converted into digital fingerprints and compared against uploads.[^11_2][^11_1]

## What Content ID measures

YouTube’s reference best practices define match results using several dimensions that are directly relevant to IDEOGEN:


| Content ID concept | Meaning | IDEOGEN equivalent |
| :-- | :-- | :-- |
| **User video match amount** | Length or percentage of the uploaded video that matches the reference | How much of the short is source-native |
| **Reference match amount** | Length or percentage of the reference that appears in the upload | How much of the source was reused |
| **Match type** | Audio only, video only, or audiovisual | Separate visual, audio, and combined provenance |
| **Match duration / segment** | A portion of the reference can match | Your `short_interval → source_interval` mapping |
| **Policy** | Monetize, track, block | Your analyst action: approve, flag, review, license, attribute |

YouTube explicitly supports matching **portions** of a reference file, and its documentation distinguishes match amount on both the upload and reference sides. That is exactly the partial-copy localization problem IDEOGEN faces.[^11_3][^11_4]

## Content ID’s likely internal design

Google does not publish the full Content ID algorithm, but public descriptions and reporting indicate a layered design:

```text
Upload
  │
  ├─ Audio fingerprint extraction
  ├─ Visual fingerprint extraction
  │
  ├─ Reference database lookup
  ├─ Candidate reference matching
  ├─ Temporal alignment / segment matching
  ├─ Match scoring and thresholds
  └─ Policy decision
```

For audio, reporting describes a recording-level Audio ID match using acoustic fingerprints, followed by a compositional Melody ID path if no recording match is found. For video, reporting describes reference videos being sliced into frames, with each frame fingerprinted; matches can then be represented as heatmaps showing how much official content appears in a user video.[^11_5][^11_6]

That last idea is very close to IDEOGEN’s similarity-matrix approach:

```text
short time →
              ▒▒▒▒▒ source time
                 ▒▒▒▒▒▒
                    ▒▒▒▒
```

A Content-ID-like heatmap is essentially a coarse visual provenance matrix.

## What IDEOGEN should borrow

### 1. Separate audio, video, and audiovisual evidence

Content ID treats audio-only, video-only, and combined matches as distinct outcomes. IDEOGEN should do the same:[^11_4]

```json
{
  "visual_provenance": {
    "label": "SOURCE_MATCH",
    "short_interval": [21.0, 35.0],
    "source_interval": [192.1, 206.4],
    "confidence": 0.88
  },
  "audio_provenance": {
    "label": "SOURCE_MATCH",
    "short_interval": [21.0, 35.0],
    "source_interval": [192.0, 206.5],
    "confidence": 0.74
  },
  "combined_provenance": {
    "label": "SOURCE_MATCH",
    "confidence": 0.91
  }
}
```

This prevents a common failure: strong audio evidence being interpreted as proof of visual provenance, or vice versa.

### 2. Use bidirectional match amounts

Content ID distinguishes:

- how much of the **upload** matches the reference;
- how much of the **reference** appears in the upload.[^11_4]

IDEOGEN should compute both:

```text
short_source_fraction =
  duration(SOURCE_MATCH intervals) / short_duration

source_usage_fraction =
  duration(unique matched source intervals) / source_duration
```

Example:

```text
Short: 45 seconds
Source-native intervals: 00:00–00:14, 00:21–00:35
short_source_fraction = (14 + 14) / 45 = 62.2%

Source: 20 minutes
Unique matched source intervals: 28 seconds
source_usage_fraction = 28 / 1200 = 2.3%
```

This is more informative than a single “match score.”

### 3. Use match policies, not only classifications

Content ID’s policy layer—monetize, track, block—shows the value of separating **detection** from **action**. IDEOGEN should do the same:[^11_1]


| Detection output | Possible IDEOGEN policy |
| :-- | :-- |
| High-confidence full-frame source use | Auto-attribute |
| Partial source use | Attribute + notify editor |
| Split-screen source use | Region-level attribution |
| Short B-roll insert | Flag as inserted |
| Low-confidence source use | Human review |
| Audio-only match | Audio attribution only |
| Conflicting visual/audio evidence | Review queue |

Never let a policy decision alter the underlying provenance label.

### 4. Use minimum-duration thresholds carefully

YouTube’s developer example shows a policy that tracks worldwide matches longer than 10 seconds. That is sensible for rights enforcement, but dangerous for IDEOGEN if applied too early.[^11_7]

Your goal includes detecting **2-second B-roll** and producing continuous tracks. Therefore:

- Use short minimum durations for **candidate tracks**.
- Use longer minimum durations only for **high-confidence automatic attribution**.
- Keep short low-confidence tracks visible as `UNKNOWN` or `LOW_CONFIDENCE_SOURCE`, rather than deleting them.


## Where Content ID is insufficient for IDEOGEN

| IDEOGEN requirement | Content-ID-like approach | Gap |
| :-- | :-- | :-- |
| Continuous provenance tracks | Likely segment/heatmap matching | Public docs do not describe editor-facing region tracks |
| Split-screen attribution | Unknown / likely limited | Needs explicit regional descriptors and separate tracks |
| 9:16 reframing | Likely handled to some degree | Needs crop/affine verification and regional retrieval |
| Inserted B-roll detection | Implicit through non-match intervals | Needs explicit `INSERTED_VISUAL` state and temporal smoothing |
| Overlay/caption tolerance | Likely partial | Needs overlay masks and regional evidence |
| Explainability | Heatmaps / match amount | Needs transform, source bbox, patch affinity, and evidence trail |
| Source-camera changes | Likely handled as normal video matching | Needs shot-aware alignment so camera changes are not called insertions |

Public descriptions indicate that heavily edited, sped-up, chopped, reverberated, or layered uses can be harder to match and may require review. That is precisely why IDEOGEN needs stronger local/geometric and regional evidence than a Content-ID-style fingerprint alone.[^11_8]

## IDEOGEN’s Content-ID-inspired scoring

Use a Content-ID-style match record, but make it provenance-aware:

```json
{
  "short_id": "short_001",
  "source_id": "src_001",
  "match_type": "video_visual",
  "short_match_amount": 0.622,
  "reference_match_amount": 0.023,
  "matched_segments": [
    {
      "short_interval": [0.0, 14.0],
      "source_interval": [171.2, 185.2],
      "region": "canvas",
      "confidence": 0.93
    },
    {
      "short_interval": [21.0, 35.0],
      "source_interval": [192.1, 206.4],
      "region": "top_panel",
      "confidence": 0.88
    }
  ],
  "inserted_segments": [
    {
      "short_interval": [14.0, 21.0],
      "region": "canvas",
      "confidence": 0.81
    }
  ],
  "policy": "attribute_and_notify"
}
```

This is more useful than a single claim/no-claim result because it preserves:

- temporal localization,
- regional attribution,
- bidirectional coverage,
- confidence,
- and an action policy.


## How to combine Content ID thinking with your architecture

```text
IDEOGEN provenance engine
  │
  ├─ Content-ID-inspired layer:
  │    • reference/source fingerprint database
  │    • audio + visual fingerprints
  │    • partial segment matching
  │    • match amount in both directions
  │    • policy separation
  │
  ├─ PVCD / VSC layer:
  │    • SSCD frame/region descriptors
  │    • FAISS retrieval
  │    • score normalization
  │    • Temporal Network alignment
  │
  ├─ Regional provenance layer:
  │    • canvas, crop, PiP, split-screen tracks
  │    • DINOv2 patch / regional-token evidence
  │
  ├─ Verification layer:
  │    • LightGlue / SIFT + RANSAC
  │    • crop/scale/affine transform estimation
  │
  └─ Provenance reporting layer:
       • SOURCE_MATCH / INSERTED_VISUAL / UNKNOWN
       • source and short match amounts
       • C2PA-style export
```


## Final positioning

Borrow Content ID’s **product semantics**:

- reference database,
- audio/visual separation,
- partial matching,
- bidirectional match amount,
- policy decoupled from detection.

But borrow your **technical core** from modern PVCD/VSC research:

- SSCD descriptors,
- regional descriptors,
- FAISS retrieval,
- score normalization,
- Temporal Network alignment,
- geometric verification,
- HMM provenance tracks.

Content ID answers: **“Does this upload contain protected content, and what should happen?”**\
IDEOGEN should answer: **“Which parts of this short came from which source regions and times, which parts were inserted, and what evidence supports that conclusion?”**

That is a more demanding—and more valuable—problem than Content ID’s public matching contract.[^11_2][^11_1][^11_4]

<span style="display:none">[^11_10][^11_11][^11_12][^11_13][^11_14][^11_15][^11_16][^11_17][^11_18][^11_19][^11_20][^11_21][^11_22][^11_9]</span>

<div align="center">⁂</div>

[^11_1]: https://support.google.com/youtube/answer/3244015?hl=en

[^11_2]: https://transparencyreport.google.com/youtube-copyright/intro

[^11_3]: https://support.google.com/youtube/answer/2605065?hl=en-GB

[^11_4]: https://support.google.com/youtube/answer/107008?hl=en

[^11_5]: https://questromworld.bu.edu/platformstrategy/wp-content/uploads/sites/49/2026/06/1111_Peukert_ContentID_Arnorsson_Bechtold_Peukert_Tucker-1.pdf

[^11_6]: https://musically.com/2016/08/12/inside-youtube-content-id-music/

[^11_7]: https://developers.google.com/youtube/partner/asset_reference_upload_example

[^11_8]: https://usethirdchair.com/blog/content-id-system-youtube-how-matching-and-policies-work

[^11_9]: https://support.google.com/youtube/answer/2797370?hl=en

[^11_10]: https://transparencyreport.google.com/youtube-copyright/cutting-edge?hl=en_GB

[^11_11]: https://www.tunecore.com/guides/how-does-youtube-content-id-and-rights-ownership-work

[^11_12]: https://www.tunecore.com/en-au/guides/how-does-youtubes-content-id-rights-ownership-work

[^11_13]: https://milx.app/en/guidelines/what-is-content-id-and-how-does-it-detect-copyright-violations-on-youtube

[^11_14]: https://outlierkit.com/resources/youtube-content-id/

[^11_15]: https://www.foximusic.com/blog/how-to-use-youtube-content-id-claims-licensing/

[^11_16]: https://help.toolost.com/hc/en-us/articles/360054818411-YouTube-Content-ID-Explained

[^11_17]: https://www.slideshare.net/slideshow/you-tube-content-id-handbook/29082944?nway-=,

[^11_18]: https://support.google.com/youtube/answer/2605065?hl=en

[^11_19]: https://blog.youtube/news-and-events/improving-rights-management-at-youtube/

[^11_20]: https://downtownmusic.africa/youtube-content-id-what-african-rightsholders-should-set-up-and-what-to-avoid/

[^11_21]: https://www.thepolarbears.co.uk/insights/youtube-content-id-explained-how-rights-holders-protect-and-monetise-their-ip

[^11_22]: https://audiodrome.net/for-creators/youtube-content-id/


---

# more

The deepest useful insight from Content ID–related patents and public reporting is that its architecture is **not one fingerprint per video**. It is a layered system of frame/segment fingerprints, candidate segment retrieval, temporal localization, classification, and policy application. That maps almost perfectly onto IDEOGEN’s needed architecture.[^12_1][^12_2][^12_3]

## Content ID’s likely internal pattern

Public Google patents describe a scalable media identification system in which:

- reference clips are decomposed into temporal components—video frames or audio segments;
- fingerprints are generated for those components;
- query content is matched against a reference database;
- systems support both single-frame and multi-frame fingerprints, including relative frame timing;
- matching is designed to tolerate compression and scale variation.[^12_2][^12_3][^12_4]

Another Google patent describes the matching flow explicitly:

```text
input video fingerprint
  → compare against reference fingerprint database
  → generate candidate time-localized reference segments
  → classify each candidate segment as match / non-match
  → output matching portion of reference video
```

That is a **candidate-segment → classifier → localized match** architecture, not a whole-video hash comparison.[^12_1]

## What this means for IDEOGEN

Your system should mirror that structure:

```text
Short ingestion
  → frame/region descriptors
  → candidate source segments
  → temporal alignment
  → segment classifier
  → provenance track
```

But IDEOGEN needs one addition Content ID does not publicly expose: **region-level provenance**. Content ID-style systems can say “this upload contains a segment matching this reference interval.” IDEOGEN must also say:

```text
00:21–00:35 TOP PANEL = SOURCE
00:21–00:35 BOTTOM PANEL = INSERTED
```


## Content ID-inspired matching layers

### Layer 1 — Reference database

Treat each source video as a collection of reference units:

```text
source video
  ├── frame fingerprints
  ├── 1-second clip fingerprints
  ├── shot fingerprints
  ├── regional fingerprints
  └── audio segment fingerprints
```

Do not index only whole videos. Index:


| Unit | Granularity | Use |
| :-- | :-- | :-- |
| Frame | Per sampled frame | Fine temporal alignment |
| 1-second clip | Pooled frame descriptors | Coarse retrieval |
| Shot | Shot-pooled descriptors | Cut-aware candidate retrieval |
| Region | Canvas, crop, panel, PiP | Split-screen attribution |
| Audio segment | 0.5–1 second | Secondary temporal evidence |

This mirrors the patent idea of multi-frame fingerprints with relative timing, while extending it to regions.[^12_3][^12_4]

### Layer 2 — Candidate segment generation

For each short frame or region, retrieve top-K source units:

```text
short frame 22.0s
  → source frame 192.4s, score 0.81
  → source frame 192.8s, score 0.79
  → source frame 193.1s, score 0.74
  → ...
```

Then group nearby matches into candidate segments:

```text
candidate segment:
  short: 21.0–35.0s
  source: 192.1–206.4s
  region: top_panel
  initial score: 0.78
```

This is the “time-localized portion of a reference video” concept described in Google’s matching patent.[^12_1]

### Layer 3 — Segment classification

For each candidate segment, compute a rich feature vector:

```text
[
  mean SSCD similarity,
  max SSCD similarity,
  TN path score,
  TN path length,
  temporal-offset variance,
  regional similarity,
  patch affinity,
  geometric inliers,
  estimated transform stability,
  audio alignment score,
  overlay ratio,
  static-frame ratio,
  source-shot continuity
]
```

Then classify:

```text
SOURCE_MATCH
INSERTED_VISUAL
UNMATCHABLE_VISUAL
PIPELINE_FAILURE
UNKNOWN
```

This is more robust than a single threshold because it separates “visually similar” from “temporally and geometrically consistent.”

## A stronger matching score

Use a segment-level score rather than a frame-level score:

$$
M =
\sigma(
w_s \bar{s}_{\text{sscd}} +
w_p p_{\text{patch}} +
w_t \text{TN}_{\text{path}} +
w_g g_{\text{geom}} +
w_a a_{\text{audio}} -
w_o o_{\text{overlay}} -
b
)
$$

Where:

- $\bar{s}_{\text{sscd}}$: normalized regional/canvas descriptor similarity;
- $p_{\text{patch}}$: DINOv2/regional-token affinity;
- $\text{TN}_{\text{path}}$: temporal-network path support;
- $g_{\text{geom}}$: absolute geometric support;
- $a_{\text{audio}}$: bounded audio alignment support;
- $o_{\text{overlay}}$: penalty for caption/logo/screenshot occlusion;
- $b$: calibrated bias.

Crucially, $g_{\text{geom}}$ should measure **absolute correspondence support and transform stability**, not inlier fraction.

## Content ID-style match report

IDEOGEN should emit a report closer to a rights-management system than a classifier:

```json
{
  "short_id": "short_001",
  "source_id": "src_001",
  "match_type": "video_visual",
  "short_match_amount": 0.622,
  "reference_match_amount": 0.023,
  "matched_segments": [
    {
      "short_interval": [0.0, 14.0],
      "source_interval": [171.2, 185.2],
      "region": "canvas",
      "confidence": 0.93,
      "evidence": {
        "tn_path_frames": 27,
        "sscd_score": 0.81,
        "geometric_inliers": 71,
        "transform": "identity"
      }
    },
    {
      "short_interval": [21.0, 35.0],
      "source_interval": [192.1, 206.4],
      "region": "top_panel",
      "confidence": 0.88,
      "evidence": {
        "tn_path_frames": 24,
        "sscd_score": 0.78,
        "patch_affinity": 0.84,
        "geometric_inliers": 63,
        "transform": "crop_and_scale"
      }
    }
  ],
  "inserted_segments": [
    {
      "short_interval": [14.0, 21.0],
      "region": "canvas",
      "confidence": 0.84
    }
  ],
  "policy": "attribute_and_notify"
}
```

YouTube’s Copyright Match Tool publicly reports the percentage of an uploaded video composed of the rights holder’s content and shows sample frames; that confirms the value of **coverage percentage plus visual evidence**, not merely a binary match.[^12_5]

## Additional matching signals worth adding

### 1. Motion fingerprints

Google patents describe using motion over time to create motion fingerprints, identifying peaks/troughs and matching peak-pair distances.[^12_6]

For IDEOGEN, motion is useful when appearance is altered by grading, overlays, or reframing:

```text
short motion pattern:   rise, pause, sharp cut, rise
source motion pattern:  rise, pause, sharp cut, rise
→ temporal-structure support
```

Use it as a secondary channel, especially for:

- sports footage,
- handheld camera footage,
- dance/performance clips,
- action B-roll,
- screen recordings.


### 2. Multi-scale regional fingerprints

A Google patent describes matching a target fingerprint against multiple regions of interest in reference fingerprints, using scale/shift-tolerant fragmentation and multi-resolution analysis.[^12_7]

That is directly relevant to your crop and split-screen problem. Implement multi-scale region proposals:

```text
scale 1.0: full canvas
scale 0.75: center crop
scale 0.5: quadrants
scale 0.33: thirds / PiP candidates
```

Then retrieve independently at each scale.

### 3. Audio-visual agreement

Google research describes hybrid audio/video matching and classifiers trained on audio/video features and metadata; EUIPO also describes Content ID as using both audio and video fingerprinting.[^12_8][^12_9]

For IDEOGEN, audio should be a **bounded secondary channel**:

```text
if visual and audio agree:
    increase confidence
if visual strong, audio absent:
    keep visual result, lower confidence slightly
if visual weak, audio strong:
    mark AUDIO_ONLY_CANDIDATE
if visual and audio strongly disagree:
    route to review
```


## Improved state machine

Use a five-state internal model:

```text
SOURCE_MATCH
  ↔ INSERTED_VISUAL
  ↔ UNKNOWN
  ↔ UNMATCHABLE_VISUAL
  ↔ PIPELINE_FAILURE
```

Transition rules:


| From | To | Condition |
| :-- | :-- | :-- |
| `SOURCE_MATCH` | `INSERTED_VISUAL` | TN path ends; no new source path begins |
| `SOURCE_MATCH` | `SOURCE_MATCH` | New TN path, possibly new source interval |
| `SOURCE_MATCH` | `UNKNOWN` | Evidence becomes weak but not clearly inserted |
| `UNKNOWN` | `SOURCE_MATCH` | Strong TN path + geometry appears |
| `UNKNOWN` | `INSERTED_VISUAL` | Sustained absence of source evidence across a shot |
| `PIPELINE_FAILURE` | any | Repair/reingest required |

Only expose `SOURCE_MATCH`, `INSERTED_VISUAL`, and `UNKNOWN` to end users; keep diagnostic states internal.

## What to build next

### 1. Segment-level matcher

Move from:

```text
frame → label
```

to:

```text
candidate segment → label + source interval + region + evidence
```

This is the single biggest architectural improvement.

### 2. Match-amount calculator

Compute:

```text
short_source_fraction
source_usage_fraction
unique_source_seconds
matched_segment_count
inserted_segment_count
unknown_segment_count
```

This gives you Content ID-style coverage reporting without losing temporal detail.[^12_10][^12_5]

### 3. Evidence heatmap UI

Show:

```text
short time × source time similarity heatmap
TN paths
region-specific heatmaps
shot boundaries
human labels
predicted provenance track
```

This is your main debugging and trust-building tool.

### 4. Policy layer

Separate detection from action:

```text
if confidence >= 0.90 and duration >= 3s:
    auto_attribute
elif confidence >= 0.70:
    attribute_and_notify
elif match_type == audio_only:
    audio_attribution_only
elif region_conflict:
    human_review
else:
    unknown
```


## Updated final architecture

```text
SOURCE LIBRARY
  │
  ├─ frame fingerprints
  ├─ 1-second clip fingerprints
  ├─ shot fingerprints
  ├─ regional fingerprints
  └─ audio segment fingerprints
                │
                ▼
        FAISS / candidate-segment index
                │
SHORT VIDEO
  │
  ├─ guaranteed 2 fps sampling
  ├─ shot boundaries
  ├─ region hypotheses
  ├─ SSCD + DINOv2 + audio descriptors
  │
  ▼
Candidate segment generation
  │
  ▼
Temporal Network / DTW alignment
  │
  ▼
Segment classifier:
  visual + regional + temporal + geometric + audio evidence
  │
  ▼
Provenance tracks:
  SOURCE_MATCH / INSERTED_VISUAL / UNKNOWN
  │
  ▼
Match report:
  short_match_amount,
  reference_match_amount,
  matched segments,
  inserted segments,
  evidence,
  policy
```


## Bottom line

Content ID’s transferable lesson is not “use a perceptual hash.” It is:

1. **Index temporal components, not whole videos.**
2. **Generate candidate time-localized segments.**
3. **Classify segments using multiple evidence channels.**
4. **Report bidirectional match coverage.**
5. **Separate detection from policy.**

IDEOGEN should implement that structure, then extend it with regional provenance, modern learned descriptors, TN alignment, and explainable geometric evidence. The public patent and reporting evidence strongly supports this layered candidate-segment architecture as the right production pattern.[^12_2][^12_3][^12_5][^12_1]

<span style="display:none">[^12_11][^12_12][^12_13][^12_14][^12_15][^12_16][^12_17][^12_18][^12_19][^12_20][^12_21][^12_22][^12_23][^12_24][^12_25][^12_26][^12_27]</span>

<div align="center">⁂</div>

[^12_1]: https://pubchem.ncbi.nlm.nih.gov/patent/WO-2009026564-A1

[^12_2]: https://patents.google.com/patent/US11074288B2/en

[^12_3]: https://patents.google.com/patent/US12406000B2/en

[^12_4]: https://patents.google.com/patent/US9323840B2/en

[^12_5]: https://transparencyreport.google.com/youtube-copyright?hl=en

[^12_6]: https://patents.google.com/patent/US8433108B2

[^12_7]: https://patents.google.com/patent/US8934545B2

[^12_8]: https://scispace.com/authors/gheorghe-postelnicu-5fsexlbmic?papers_page=7

[^12_9]: https://euipo.europa.eu/tunnel-web/secure/webdav/guest/document_library/observatory/documents/reports/2020_Automated_Content_Recognition/2020_Automated_Content_Recognition_Discussion_Paper_Full_EN.pdf

[^12_10]: https://support.google.com/youtube/answer/107008?hl=en

[^12_11]: https://en.wikipedia.org/wiki/Content_ID

[^12_12]: https://patents.google.com/patent/US10423654

[^12_13]: https://patents.google.com/patent/US20160246878A1/en

[^12_14]: https://app.copyrightcapital.com/guides/youtube-content-id-protection

[^12_15]: https://patents.google.com/patent/US8150096B2/en

[^12_16]: https://usethirdchair.com/blog/video-content-id-explained-for-rights-and-media-teams

[^12_17]: https://www.esprockets.com/papers/Baluja_Covell_ICASSP2007_1888.pdf

[^12_18]: https://legalclarity.org/youtube-content-id-how-automated-copyright-detection-works/

[^12_19]: https://patents.google.com/patent/CN101673266B/en

[^12_20]: http://dihana.cps.unizar.es/proceedings/ICASSP/2013/pdfs/0003776.pdf

[^12_21]: https://patents.google.com/patent/US20150125036A1/en

[^12_22]: https://patents.google.com/patent/US20130006951A1/en

[^12_23]: https://ijrpr.com/uploads/V7ISSUE4/IJRPR62619.pdf

[^12_24]: https://patents.google.com/patent/US20070291979A1

[^12_25]: https://patents.google.com/patent/US10685257B2/en

[^12_26]: https://transparencyreport.google.com/youtube-copyright/cutting-edge?hl=en_GB

[^12_27]: https://support.google.com/youtube/answer/3244015?hl=en


---

# continue searching

Two recent studies give unusually direct evidence for IDEOGEN’s design: a real-world TikTok “freebooting” study found that **multimodal late fusion reached 0.91 recall / 0.96 precision**, while visual pHash alone reached only 0.61 recall and audio fingerprinting only 0.58; and a Meta-challenge follow-up found that fixed 1-fps sampling is vulnerable to temporal attacks, while adaptive frame selection based on inter-frame differences is both more robust and faster.[^13_1][^13_2]

## 1. Multimodal fusion is not optional

The freebooting study evaluated a real TikTok-ad reuse-detection pipeline using:

- pHash/dHash perceptual hashes;
- chroma-based audio fingerprints;
- ViT frame embeddings;
- Sentence-BERT text embeddings from captions, hashtags, and landing pages;
- late-fusion logistic regression over normalized modality scores.[^13_1]

Results:


| Modality | Recall | Precision | Main failure |
| :-- | --: | --: | :-- |
| Visual pHash | 0.61 | 0.94 | Crops and pixel overlays |
| Audio fingerprint | 0.58 | 0.97 | Pitch/time shifts, TTS, music |
| ViT embeddings | 0.72 | — | More robust to moderate edits |
| Full multimodal fusion | **0.91** | **0.96** | Robust to composite transforms |

The ablation is important: visual+embedding recall was 0.84, visual+audio 0.77, audio+embedding 0.79, and all modalities together 0.91.[^13_1]

### IDEOGEN implication

Do not build a single-modality provenance engine. Use **late fusion**, but keep visual provenance primary:

```text
visual_temporal_score   = SSCD + TN + geometry
regional_visual_score   = regional SSCD + DINOv2 patches
audio_temporal_score    = audio fingerprint / embedding alignment
text_context_score      = caption/transcript similarity, bounded
final_score             = calibrated late fusion
```

The study’s key lesson is that fusion should **down-weight unreliable modalities under specific transformations**, rather than blindly averaging them. For example, audio becomes unreliable under TTS overdubs; pHash becomes unreliable under crops and overlays.[^13_1]

## 2. Use modality-specific reliability gates

Add a per-modality reliability estimate before fusion:

```text
visual_reliability =
  f(texture, blur, overlay_ratio, crop_confidence, motion)

audio_reliability =
  f(music_ratio, speech_ratio, TTS_likelihood,
    time_stretch, background_noise)

text_reliability =
  f(OCR_confidence, caption_length, language, duplication)
```

Then fuse conditionally:


| Condition | Fusion behavior |
| :-- | :-- |
| Visual reliable, audio reliable | Full fusion |
| Visual reliable, audio unreliable | Visual-dominant fusion |
| Visual unreliable, audio reliable | Audio can raise candidate priority, not prove pixels |
| Both weak | `UNKNOWN`, not a guess |
| Visual and audio disagree | Review / lower confidence |
| Text agrees but visual weak | Useful lead, not provenance |

This avoids the failure mode where a matching music track causes a false `SOURCE_MATCH` on visually unrelated B-roll.

## 3. Fixed-rate sampling is a real vulnerability

The temporal-attack paper shows that deterministic one-frame-per-second extraction can be attacked by blacking out or manipulating the sampled frame each second. A targeted attack caused the prior dual-level method’s mAP to fall from 0.9343 to 0.3705; their adaptive “middle frame between local maxima” method retained 0.8835 under the same attack.[^13_2]

Their method selects frames using local maxima of the inter-frame difference curve, smoothed with a Hanning window. It reduced representation size by about 56% and doubled inference speed, with less than 1% mAP loss on DVSC2023.[^13_2]

### IDEOGEN sampler upgrade

Do not rely only on:

```text
0.0, 0.5, 1.0, 1.5, 2.0 ...
```

Use:

```text
base grid:
  every 0.5s for shorts
  every 1.0s for sources

adaptive additions:
  local maxima of inter-frame difference
  midpoints between major local maxima
  shot boundaries
  ASR-prior windows
  low-confidence windows
```

A practical implementation:

```python
diff[t] = mean_abs_difference(frame[t], frame[t-1])
diff_smooth = hanning_smooth(diff, window=30)

motion_peaks = find_peaks(diff_smooth, distance=0.25_sec)
motion_midpoints = midpoints_between_significant_peaks(motion_peaks)

sample_times = union(
    base_grid,
    shot_boundaries,
    motion_peaks,
    motion_midpoints,
    asr_prior_windows,
    low_confidence_windows,
)
```

This improves robustness to speed ramps, frame drops, black-frame insertions, and jump cuts.

## 4. Separate “unedited” from “edited” processing

The temporal-attack paper critiques a dual-level design that treats allegedly unedited videos differently from edited ones, noting that its assumption can fail even for exact copies.[^13_2]

For IDEOGEN, do **not** create a fast path that skips full provenance analysis because a short “looks unedited.” Instead:

```text
Always run:
  SSCD retrieval
  temporal alignment
  regional matching

Conditionally run:
  LightGlue verification
  DINOv2 patch analysis
  audio alignment
  human review routing
```

A cheap prefilter may reduce compute, but it must not be able to veto a match found by stronger evidence.

## 5. Frame embeddings beat hashes under edits

In the freebooting study, ViT frame embeddings retained false-negative rates below 0.22 for crops up to 15% and below 0.30 under light Gaussian noise, while pHash degraded sharply under crops and overlays.[^13_1]

This supports the earlier recommendation:

- **pHash/PDQ:** cheap prefilter and exact-duplicate detection.
- **SSCD:** primary transformed-copy descriptor.
- **DINOv2 / ViT embeddings:** regional and semantic fallback.
- **Local features:** final geometric verification.

Do not make pHash the gatekeeper for reframed or overlay-heavy shorts.

## 6. Human review should be structured, not ad hoc

The freebooting study used a conservative adjudication workflow: two independent annotators compared distinctive spatial and temporal features, with disagreements escalated to a third reviewer; non-unanimous cases were excluded from ground truth.[^13_1]

IDEOGEN should adopt the same discipline:

```text
Review packet:
  short timeline
  source timeline
  similarity heatmap
  TN paths
  regional heatmaps
  estimated crop/transform
  audio alignment
  model confidence
  failure-code hypothesis

Reviewer output:
  SOURCE_MATCH / INSERTED_VISUAL / UNKNOWN
  region labels
  confidence
  reason code
```

This turns human review into calibrated training and evaluation data.

## 7. Add provenance-network features later

The freebooting study also models reuse as a diffusion network: uploader accounts are nodes, reupload relationships are edges, and metrics include centrality and diffusion speed.[^13_1]

For IDEOGEN, this becomes useful once you have many shorts and sources:

```text
source video → many derivative shorts
short → multiple source videos
creator → repeated reuse patterns
editor/account → coordinated reuse cluster
```

This does not improve per-frame matching, but it can:

- prioritize likely reuse clusters;
- surface systematic misuse;
- support rights-holder dashboards;
- detect coordinated repost networks.


## Updated IDEOGEN architecture

```text
SOURCE INGESTION
  ├─ adaptive frames: 1 fps + motion maxima + shot boundaries
  ├─ SSCD global + regional descriptors
  ├─ DINOv2 patches for selected frames
  ├─ audio segment embeddings
  └─ FAISS indexes

SHORT INGESTION
  ├─ guaranteed 2 fps + motion maxima + cuts
  ├─ overlay/text detection
  ├─ layout/region hypotheses
  ├─ SSCD global + regional descriptors
  ├─ DINOv2 patches for ambiguous regions
  └─ audio embeddings

MATCHING
  ├─ coarse source/clip retrieval
  ├─ alignability reranking
  ├─ frame/region FAISS retrieval
  ├─ normalized similarity matrices
  ├─ Temporal Network / DTW alignment
  └─ candidate source intervals

FUSION
  ├─ visual temporal evidence
  ├─ regional visual evidence
  ├─ audio temporal evidence
  ├─ text/transcript context
  └─ modality reliability weighting

VERIFICATION
  ├─ LightGlue / SIFT + RANSAC
  ├─ crop/scale/affine estimation
  └─ absolute support + temporal consistency

OUTPUT
  ├─ SOURCE_MATCH / INSERTED_VISUAL / UNKNOWN
  ├─ source and short match amounts
  ├─ region-level attribution
  ├─ evidence heatmap and transform
  └─ policy / review routing
```


## What to change in your current plan

| Current plan | Upgrade |
| :-- | :-- |
| Fixed sparse sampling | Base grid + motion maxima + shot boundaries + low-confidence densification |
| Single visual descriptor | SSCD + regional SSCD + DINOv2 patches |
| Single similarity threshold | Calibrated late fusion with modality reliability |
| Audio ignored or dominant | Bounded secondary temporal channel |
| Binary source/inserted decision | Five-state internal model, three user-facing states |
| Frame-level labels | Segment-level provenance tracks |
| pHash as primary | pHash as prefilter; SSCD as primary; ViT/DINOv2 as fallback |
| Human labels as simple ground truth | Structured review packets with reason codes and adjudication |

## Most valuable next experiments

1. **Replicate the fusion ablation on IDEOGEN data.** Measure pHash, SSCD, DINOv2, audio, and fused recall/precision separately on your reviewed cases.
2. **Test adaptive sampling against fixed 1-fps and 2-fps sampling.** Measure recall on 1–2 second B-roll and robustness to speed changes.
3. **Build modality-reliability features.** Especially overlay ratio, blur, texture, TTS likelihood, and music ratio.
4. **Train a small late-fusion classifier.** Start with logistic regression; it is interpretable and matches the proven external result.[^13_1]
5. **Add a provenance matrix viewer.** This is essential for diagnosing your 0/19 holdout failure.

## Bottom line

The external evidence now strongly supports a **multimodal, region-aware, temporally aligned provenance system**:

```text
SSCD + regional descriptors + DINOv2 patches
  + adaptive sampling
  + TN/DTW alignment
  + bounded audio evidence
  + calibrated late fusion
  + selective geometric verification
```

The freebooting study shows that fusion can raise recall from 0.61–0.72 to 0.91 without sacrificing precision; the temporal-attack study shows that adaptive, motion-aware frame selection is more robust and cheaper than fixed 1-fps sampling. Both findings point to the same conclusion: IDEOGEN should not rely on one fingerprint, one sampling rate, or one threshold.[^13_2][^13_1]

<span style="display:none">[^13_10][^13_11][^13_12][^13_13][^13_14][^13_15][^13_16][^13_17][^13_18][^13_19][^13_20][^13_21][^13_22][^13_23][^13_24][^13_25][^13_26][^13_27][^13_28][^13_29][^13_3][^13_30][^13_4][^13_5][^13_6][^13_7][^13_8][^13_9]</span>

<div align="center">⁂</div>

[^13_1]: https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2025.1717129/full

[^13_2]: https://arxiv.org/html/2501.11171v1

[^13_3]: https://www.sciencedirect.com/science/article/abs/pii/S0030402616311317

[^13_4]: https://arxiv.org/html/2609.34232v1

[^13_5]: https://arxiv.org/html/2607.28955v1

[^13_6]: https://arxiv.org/html/2504.02898v2

[^13_7]: https://pmc.ncbi.nlm.nih.gov/articles/PMC13285715/

[^13_8]: https://news.ucr.edu/articles/2026/07/24/new-tool-identifies-sources-fake-videos

[^13_9]: https://research.google/conferences-and-events/google-at-cvpr-2026/

[^13_10]: https://en.papernotes.org/CVPR2026/ai_safety/saga_source_attribution_of_generative_ai_videos/

[^13_11]: https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2025.1717129/pdf

[^13_12]: https://public-pages-files-2025.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2025.1717129/reference

[^13_13]: https://data.mendeley.com/datasets/2vbk4fcrsz/1

[^13_14]: https://huggingface.co/datasets/ai-conferences/CVPR2026/viewer/default/train?p=40

[^13_15]: https://github.com/zhihengli-casia/AI-Paper-Trends/blob/main/docs/topic-atlas/2026/CVPR/topic-060.md

[^13_16]: https://github.com/dxhou/AI-Generated-Video-Detection/blob/main/methods/layer-2-spatiotemporal.md

[^13_17]: https://github.com/dxhou/AI-Generated-Video-Detection/blob/main/README.md

[^13_18]: https://github.com/dxhou/AI-Generated-Video-Detection

[^13_19]: https://github.com/52CV/CVPR-2026-Papers/blob/main/21-40.md

[^13_20]: https://link.springer.com/article/10.1007/s44443-026-00578-w?error=cookies_not_supported\&code=00cdea10-c5ef-4bb6-a87f-f4276a4936d7

[^13_21]: https://arxiv.org/html/2604.21694v1

[^13_22]: https://arxiv.org/pdf/2108.01817v1.pdf

[^13_23]: https://arxiv.org/html/2511.12834v2

[^13_24]: https://scholarbank.nus.edu.sg/entities/publication/1df58776-a96d-434e-ae4e-298d79393417

[^13_25]: https://arxiv.org/html/2604.12148v1

[^13_26]: https://ar5iv.labs.arxiv.org/html/2203.02654

[^13_27]: https://mixpeek.com/research/video-similarity-challenge

[^13_28]: https://github.com/guozihang/awesome-video-copy-localization

[^13_29]: https://arxiv.org/html/2511.12834

[^13_30]: https://arxiv.org/pdf/2501.11171v1.pdf


---

# continue more

The newest benchmark evidence adds an important correction: **stronger descriptors are not automatically better once false positives are controlled**. In a 2026 provenance benchmark, copy detectors trained on noncommercial data detected up to 75.5% of transformed images at a pair-level false-match rate of $10^{-7}$, while permissively licensed DINOv2 reached 65.0%; notably, geometric verification did **not** improve results once decision thresholds were calibrated to the same false-binding constraint.[^14_1]

That does not mean LightGlue is useless for IDEOGEN. It means geometric verification must be evaluated **at a fixed false-match operating point**, not added as an unconditional extra filter.

## 1. Calibrate thresholds before adding components

The benchmark’s central methodological rule is: fix the decision rule first, then measure robustness. It calibrates fingerprint thresholds on held-out negatives at query-level and registry-size-independent pair-level false-match rates as low as $10^{-7}$.[^14_1]

For IDEOGEN, this directly addresses your “false insertion rate improved only because the system abstained” problem.

Do this:

```text
1. Split reviewed negatives into calibration and evaluation sets.
2. Choose a target false-SOURCE rate per short, e.g. 1% or 0.1%.
3. Calibrate each evidence channel separately.
4. Calibrate the fused score on calibration negatives.
5. Evaluate recall and temporal IoU only on the held-out set.
```

Do **not** tune thresholds on the same 19 cases used to measure performance.

### Required negative sets

Build at least four negative families:


| Negative family | Purpose |
| :-- | :-- |
| Different source, similar scene | Prevent generic visual similarity false positives |
| Same creator, different footage | Prevent creator/style shortcuts |
| Same event, different camera/time | Prevent event-level false attribution |
| Stock/music/caption overlaps | Prevent audio/text-driven false visual claims |
| Solid color, captions, logos, end cards | Prevent low-information frames from matching |

This is more important than adding another embedding model.

## 2. SSCD remains the right primary descriptor

The benchmark identifies SSCD as a self-supervised contrastive copy-detection descriptor trained with entropy regularization and heavy augmentation, outperforming classification-oriented self-supervised features by a wide margin.[^14_1]

It also notes the key distinction:

- **SSCD / copy-detection descriptors** optimize for copy identity.
- **DINOv2 / CLIP** capture semantics, which helps under heavy geometric change but risks matching different photographs of the same object.[^14_1]

For IDEOGEN:

```text
SSCD       → primary frame/region retrieval descriptor
DINOv2     → regional disambiguation and patch evidence
CLIP       → optional semantic/context signal only
pHash/PDQ  → cheap prefilter, not decision-maker
```

This is a more precise division of labor than using DINOv2 as the main global matcher.

## 3. Geometric verification: use it conditionally

The benchmark found no detection improvement from geometric verification under a matched-calibration false-binding constraint in its evaluated image pipelines.[^14_1]

But IDEOGEN differs in an important way: you need not only retrieval but also:

- crop/scale/affine transform estimation;
- source-region localization;
- panel-level attribution;
- explainable evidence for human review.

So use geometry as an **evidence and localization layer**, not as a universal recall filter.

### Recommended geometry policy

```text
If SSCD/TN already gives a strong temporal path:
    run geometry to estimate transform and source bbox
    use geometry to refine confidence, not to veto

If SSCD/TN is ambiguous:
    run geometry only on top 3–5 candidates

If geometry contradicts a strong TN path:
    do not automatically reject
    inspect regional evidence and transform stability
```

Your earlier true positive with 41 inliers and 99.76% registered correlation should never have been rejected merely because inlier fraction was below a global cutoff.

## 4. Watermarks are complementary, not a substitute

The benchmark frames watermarks and fingerprints as complementary “soft bindings”: watermarks require embedding before release, while fingerprints work on existing archives but require registry lookup and careful false-positive control.[^14_1]

For IDEOGEN:


| Mechanism | Best use |
| :-- | :-- |
| Fingerprinting / visual provenance | Analyze existing shorts and sources with no embedded signal |
| Invisible watermark | Optional future feature for IDEOGEN-owned exports |
| C2PA manifest | Portable, signed provenance record |
| Fingerprint + watermark union | Highest coverage, but still not a security boundary |

The study found that watermark and fingerprint successes overlapped only partially: their union covered 69% of attacked image copies, and the two families failed differently across audio and video.[^14_1]

**Do not build IDEOGEN around watermarks.** Build the fingerprint/provenance engine first; add watermarking later only for content you control.

## 5. Temporal sampling: use midpoint-of-motion strategy

The temporal-attack paper gives a concrete, tested sampling upgrade. Instead of selecting frames exactly at local maxima of inter-frame differences, it selects the **middle frame between significant local maxima**, after smoothing the difference curve with a Hanning window.[^14_2]

Results on DVSC2023:


| Sampler | No attack mAP | Targeted attack mAP | Representation reduction |
| :-- | --: | --: | --: |
| Dual-level / 1 fps-style | 0.9343 | 0.3705 | Baseline |
| Midpoint, window 30 | 0.9300 | 0.8835 | 40.71 MB vs 57.09 MB |
| Midpoint, window 50 | 0.9261 | 0.8577 | 25.16 MB, 3.27 videos/s |

The midpoint strategy retained nearly the same accuracy while reducing representation size by about 56% and doubling inference speed.[^14_2]

### IDEOGEN sampler

```python
diff[t] = mean_abs_pixel_difference(frame[t], frame[t - 1])
smoothed = hanning_smooth(diff, window=30)

peaks = find_peaks(smoothed, min_distance=0.25_sec)
midpoints = [
    (peaks[i] + peaks[i + 1]) / 2
    for i in range(len(peaks) - 1)
]

sample_times = deduplicate_union(
    base_grid,          # 1 fps source, 2 fps short
    shot_boundaries,
    midpoints,
    asr_prior_windows,
    low_confidence_windows,
)
```

For shorts, retain the guaranteed 0.5-second base grid. For sources, adaptive midpoint sampling can reduce cost substantially without losing temporal coverage.

## 6. Do not trust “unedited video” shortcuts

The paper found that a prior winning approach’s Video Editing Detection component misclassified **100 out of 100 exact copies** as non-copies because it assumed unedited videos could not contain copied fragments.[^14_2]

IDEOGEN must avoid the equivalent trap:

```text
“This short looks like a simple re-upload,
 so skip deep provenance analysis.”
```

Even an apparently unedited short may contain:

- a source segment;
- a music replacement;
- a caption overlay;
- a cropped region;
- a platform re-encode;
- an inserted still;
- a different source version.

Always run the core retrieval and temporal-alignment path.

## 7. Evaluation must be source-level, not trial-level

The benchmark treats the **source item**, not each transformed copy, as the independent evaluation unit, because transformed copies of one source fail or succeed together far more often than independent trials would.[^14_1]

For IDEOGEN, do the same:

```text
Evaluation unit = one human-reviewed short/source relationship

Not:
  one frame = one trial
  one region = one independent trial
  one transformation = one independent trial
```

Report:

- source-level recall;
- source-level false-match rate;
- temporal IoU;
- region-level accuracy;
- calibration/evaluation split performance;
- confidence calibration curves.

This prevents overly optimistic results caused by many correlated frames from the same edit.

## 8. Updated decision architecture

```text
Stage 1 — Candidate generation
  SSCD global + regional retrieval
  FAISS top-K
  coarse clip/source retrieval

Stage 2 — Temporal candidate filtering
  normalized similarity matrix
  Temporal Network / DTW
  alignability reranking
  top candidate intervals

Stage 3 — Evidence extraction
  regional SSCD
  DINOv2 patch affinity
  audio alignment
  motion consistency
  overlay / static-frame reliability

Stage 4 — Calibrated fusion
  per-modality reliability
  separate calibration by edit class
  fixed false-SOURCE operating point

Stage 5 — Selective verification
  LightGlue / SIFT for transform estimation
  geometry refines confidence and localizes source bbox
  geometry does not unconditionally veto

Stage 6 — Track construction
  HMM/Viterbi smoothing
  shot-aware transitions
  canvas + panel reconciliation

Stage 7 — Reporting
  SOURCE_MATCH / INSERTED_VISUAL / UNKNOWN
  short_match_amount
  source_usage_fraction
  evidence heatmap
  transform and source bbox
  policy / review routing
```


## What to build next

| Priority | Build | Why |
| --: | :-- | :-- |
| 1 | Calibration/evaluation split with source-level units | Prevents optimistic or unstable evaluation |
| 2 | Negative-set generator | Controls false SOURCE matches |
| 3 | SSCD + score normalization + FAISS + TN | Strong deterministic baseline |
| 4 | Regional SSCD matrices | Solves crop and split-screen evidence |
| 5 | Adaptive midpoint sampler | Improves robustness and reduces cost |
| 6 | Modality-reliability late fusion | Uses audio/text without letting them corrupt visual provenance |
| 7 | Geometry-as-evidence layer | Produces transform and source bbox without brittle veto gates |
| 8 | Provenance report/export | Makes output actionable and auditable |

## Final judgment

The research now converges on a clear architecture:

```text
SSCD-first copy descriptors
+ region-aware indexing
+ score-normalized retrieval
+ adaptive motion-aware sampling
+ Temporal Network alignment
+ calibrated multimodal fusion
+ geometry for localization, not blanket rejection
+ HMM provenance tracks
```

The most important lesson from the newest benchmark is that **false-positive calibration is as important as recall**. The most important lesson from the temporal-attack paper is that **fixed-rate frame sampling is a hidden failure mode**. Together, they suggest IDEOGEN should prioritize a calibrated, region-aware, adaptively sampled SSCD/TN pipeline before investing in larger models or watermarking.[^14_2][^14_1]

<span style="display:none">[^14_10][^14_11][^14_12][^14_13][^14_14][^14_15][^14_3][^14_4][^14_5][^14_6][^14_7][^14_8][^14_9]</span>

<div align="center">⁂</div>

[^14_1]: https://arxiv.org/html/2610.04151

[^14_2]: https://arxiv.org/html/2501.11171v1

[^14_3]: https://ojs.aaai.org/index.php/AAAI/article/view/25158/24930

[^14_4]: https://arxiv.org/pdf/2609.00742.pdf

[^14_5]: https://link.springer.com/article/10.1007/s44443-026-00578-w?error=cookies_not_supported\&code=00cdea10-c5ef-4bb6-a87f-f4276a4936d7

[^14_6]: https://www.sciencedirect.com/science/article/abs/pii/S0030402616311317

[^14_7]: https://arxiv.org/html/2604.21694v1

[^14_8]: https://arxiv.org/pdf/2108.01817v1.pdf

[^14_9]: https://arxiv.org/html/2511.12834v2

[^14_10]: https://scholarbank.nus.edu.sg/entities/publication/1df58776-a96d-434e-ae4e-298d79393417

[^14_11]: https://arxiv.org/html/2604.12148v1

[^14_12]: https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/01818.pdf

[^14_13]: https://ar5iv.labs.arxiv.org/html/2203.02654

[^14_14]: https://mixpeek.com/research/video-similarity-challenge

[^14_15]: https://github.com/guozihang/awesome-video-copy-localization


---

# moree

A very practical discovery: **Towhee already ships a reusable Temporal Network operator for video-copy alignment**. It takes two frame-feature matrices and returns aligned ranges and scores, with configurable `tn_max_step`, `tn_top_k`, `max_path`, `min_sim`, `min_length`, and `max_iou`. That means you do not need to implement TN from scratch to validate the architecture.[^15_1]

## Towhee TN: what it gives you

The operator accepts two NumPy arrays of shape `(N, D)`—query frames and reference frames—and returns:

```text
range        → aligned temporal range
range_score  → alignment confidence
```

Example parameters:

```python
ops.video_copy_detection.temporal_network(
    tn_max_step=...,
    tn_top_k=...,
    max_path=...,
    min_sim=...,
    min_length=...,
    max_iou=...,
)
```

It is designed exactly for the “given frame embeddings from two videos, find temporally aligned copied ranges” problem.[^15_1]

### IDEOGEN usage

```python
from towhee import pipe, ops

tn = ops.video_copy_detection.temporal_network(
    tn_max_step=10,
    tn_top_k=10,
    max_path=5,
    min_sim=0.35,
    min_length=3,
    max_iou=0.5,
)

result = tn(short_frame_embeddings, source_frame_embeddings)
# → candidate aligned source intervals + scores
```

Run this separately for:

```text
canvas embeddings
top-panel embeddings
bottom-panel embeddings
left-panel embeddings
right-panel embeddings
PiP-region embeddings
```

Then reconcile the resulting ranges into provenance tracks.

## VCSL confirms the matrix formulation

VCSL’s supplementary material defines the core representation exactly as:

$$
S_{ij} = f_i \cdot f'_j
$$

where $f_i$ is a frame feature from video A and $f'_j$ is a frame feature from potential copy B. The frame-to-frame similarity matrix represents temporal structure between copied videos and is the basis for learning pairwise similarity patterns.[^15_2]

This is the formal justification for making the similarity matrix—not frame labels—the central intermediate artifact in IDEOGEN.

```text
Q = short frame features       # N × D
R = source frame features      # M × D
S = Q @ R.T                    # N × M
```

Then TN extracts temporally coherent paths from $S$.

## TN internals: why it fits partial copies

The original TN paper describes a network whose nodes come from reference-video frames, with directed edges enforcing temporal coherence from source to sink. Flow conservation ensures that paths represent coherent temporal alignments rather than isolated frame matches.[^15_3]

That is precisely why TN is superior to a simple “best frame match” for IDEOGEN:

- It requires **temporal coherence**.
- It supports **partial alignment**.
- It can find **multiple disjoint copied intervals**.
- It tolerates inserted material between source segments.
- It does not require ASR alignment.


## Practical TN configuration for IDEOGEN

| Parameter | Initial value | Purpose |
| :-- | --: | :-- |
| `tn_top_k` | 10 | Number of source-frame candidates per short frame |
| `tn_max_step` | 10–30 | Maximum temporal jump allowed |
| `max_path` | 3–5 | Number of non-overlapping copied ranges |
| `min_sim` | Calibrated | Minimum normalized similarity for a node |
| `min_length` | 3–5 frames | Avoid one-frame artifacts |
| `max_iou` | 0.5 | Merge/suppress overlapping ranges |

Start with permissive values, inspect the matrices and paths, then tighten only after measuring false-positive behavior.

## VVS: suppress irrelevant frames

A recent VVS paper tackles video-to-video retrieval by suppressing irrelevant frames, which is directly relevant to shorts containing B-roll, captions, intros, and outros.[^15_4]

For IDEOGEN, add an **irrelevant-frame suppressor** before TN:

```text
Frame is likely irrelevant if:
  • it is black / white / solid color
  • it is a caption-only frame
  • it is a logo / end card
  • it has very low texture
  • it has no temporal path support
  • it matches many unrelated source frames
```

Then either:

- exclude it from TN;
- assign it a low weight;
- or label it `UNKNOWN` rather than `INSERTED_VISUAL`.

This prevents transition cards and caption screens from breaking otherwise valid source tracks.

## Feature disentanglement direction

Another line of work, *Video Infringement Detection via Feature Disentanglement and Mutual Information Maximization*, uses TN as its alignment method while learning disentangled representations. The useful idea is to separate:[^15_5]

```text
content identity
  vs
editing style
  vs
overlay/text
  vs
audio
  vs
temporal structure
```

For IDEOGEN, a future model could learn representations that are invariant to captions, logos, color grading, and platform re-encoding, while preserving source-content identity.

## Concrete IDEOGEN matching service

```python
def analyze_short(short_id, source_id):
    short = load_short_features(short_id)
    source = load_source_features(source_id)

    results = {}

    for region in short.region_hypotheses:
        Q = short.get_region_embeddings(region)
        R = source.get_frame_embeddings()

        tn_result = temporal_network(
            Q,
            R,
            top_k=10,
            min_sim=calibrated_min_sim(region.type),
            min_length=3,
            max_path=5,
        )

        results[region] = {
            "ranges": tn_result.ranges,
            "scores": tn_result.scores,
            "matrix": build_sparse_similarity_matrix(Q, R),
        }

    tracks = reconcile_region_tracks(results)
    tracks = hmm_smooth(tracks, shot_boundaries=short.shot_boundaries)

    return build_provenance_report(short_id, source_id, tracks)
```


## Region reconciliation rules

```text
If canvas TN range is strong:
    emit SOURCE_MATCH for that interval

If one panel TN range is strong and canvas is weak:
    emit PARTIAL_SOURCE
    attach region attribution

If top and bottom panels have conflicting TN ranges:
    emit SPLIT_SOURCE or MULTI_SOURCE
    preserve both region tracks

If no TN range survives:
    if frame is static / caption / low-texture:
        emit UNKNOWN
    else if absence persists across a shot:
        emit INSERTED_VISUAL
    else:
        emit UNKNOWN
```


## What to build this week

1. **Extract SSCD embeddings** for source and short frames.
2. **Run Towhee TN** on canvas embeddings.
3. **Visualize the resulting ranges** against your 19 reviewed cases.
4. **Add regional embeddings** for top/bottom, left/right, center crop, and PiP.
5. **Run TN per region.**
6. **Build a reconciliation layer** that emits canvas and panel tracks separately.
7. **Add a similarity-matrix viewer.**

This is the shortest path to replacing your timestamp-constrained matcher with a robust partial-copy localization system.

## Final architecture update

```text
SSCD frame/region embeddings
  → score-normalized sparse similarity matrices
  → Towhee Temporal Network per region
  → candidate source intervals
  → regional reconciliation
  → HMM/Viterbi smoothing
  → SOURCE_MATCH / INSERTED_VISUAL / UNKNOWN tracks
```

Towhee’s existing TN operator makes this immediately testable: you can validate whether TN recovers your reviewed source intervals before investing in custom graph code, learned alignment, or geometric verification.[^15_2][^15_1]

<span style="display:none">[^15_10][^15_11][^15_12][^15_13][^15_14][^15_15][^15_16][^15_17][^15_18][^15_19][^15_20][^15_21][^15_22][^15_23][^15_24][^15_25][^15_26][^15_27][^15_28][^15_29][^15_30][^15_31][^15_32][^15_33][^15_6][^15_7][^15_8][^15_9]</span>

<div align="center">⁂</div>

[^15_1]: https://towhee.io/video-copy-detection/temporal-network

[^15_2]: https://openaccess.thecvf.com/content/CVPR2022/supplemental/He_A_Large-Scale_Comprehensive_CVPR_2022_supplemental.pdf

[^15_3]: https://scispace.com/pdf/scalable-detection-of-partial-near-duplicate-videos-by-22bv0prywq.pdf

[^15_4]: https://openreview.net/pdf?id=YazNHaQ6Jh

[^15_5]: https://ar5iv.labs.arxiv.org/html/2309.06877

[^15_6]: https://ar5iv.labs.arxiv.org/html/1506.02588

[^15_7]: https://www.videovfy.com/en/guides/ai-generated-video-fact-checking-how-to-verify-video-provenance

[^15_8]: https://arxiv.org/html/2608.14790v3

[^15_9]: https://detectvideo.ai/c2pa-metadata/

[^15_10]: https://link.springer.com/article/10.1007/s44443-026-00578-w?error=cookies_not_supported\&code=00cdea10-c5ef-4bb6-a87f-f4276a4936d7

[^15_11]: https://arxiv.org/html/2511.12834v2

[^15_12]: https://arxiv.org/html/2604.21694v1

[^15_13]: https://arxiv.org/pdf/2108.01817v1.pdf

[^15_14]: https://arxiv.org/html/2211.13090v2

[^15_15]: https://arxiv.org/html/2501.11171v1

[^15_16]: https://arxiv.org/html/2607.28955v1

[^15_17]: https://arxiv.org/html/2604.12148v1

[^15_18]: https://arxiv.org/html/2609.34232v1

[^15_19]: https://arxiv.org/pdf/2304.11964.pdf

[^15_20]: https://ar5iv.labs.arxiv.org/html/2203.02654

[^15_21]: https://mixpeek.com/research/video-similarity-challenge

[^15_22]: https://github.com/guozihang/awesome-video-copy-localization

[^15_23]: https://openaccess.thecvf.com/content/WACV2025/papers/Rahman_Frame_by_Familiar_Frame_Understanding_Replication_in_Video_Diffusion_Models_WACV_2025_paper.pdf

[^15_24]: https://arxiv.org/html/2605.20821v1

[^15_25]: https://arxiv.org/html/2511.12834

[^15_26]: https://arxiv.org/html/2610.04151

[^15_27]: https://arxiv.org/html/2306.09489v1

[^15_28]: https://openaccess.thecvf.com/content/CVPR2023W/L3D-IVU/papers/Kordopatis-Zilos_Self-Supervised_Video_Similarity_Learning_CVPRW_2023_paper.pdf

[^15_29]: https://arxiv.org/pdf/2306.09489.pdf

[^15_30]: https://github.com/sschnug/pyVideoPartialCopyDetector

[^15_31]: https://github.com/line/Meta-AI-Video-Similarity-Challenge-3rd-Place-Solution

[^15_32]: https://github.com/alipay/VCSL

[^15_33]: https://github.com/line/Meta-AI-Video-Similarity-Challenge-3rd-Place-Solution/blob/main/README.md

