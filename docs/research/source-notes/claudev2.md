# Source-to-edit visual provenance for IDEOGEN: research findings and architecture

**Bottom line.** The failures come from the architecture, not the thresholds. Three design choices caused them:

- Verification happens only against an audio-derived timestamp.
- Hard AND-gates (inlier fraction, then canvas vs panel) are applied independently.
- Sampling is sparse and uniform with no coverage guarantee.

The copy-detection literature converges on a different shape:

1. Cheap dense global descriptors.
2. A frame-to-frame similarity matrix.
3. Temporal alignment.
4. Local geometric verification only on the surviving candidates.

**One framing point.** You know the source for every short. This is 1:1 pair alignment against a roughly 40-minute haystack, not web-scale retrieval. You do not need Milvus or Qdrant, and FAISS is optional.

Tags: [F] sourced fact, [I] my inference, [H] hypothesis to validate.

## Is "match every reference frame to the expected aligned source timestamp" wrong?

It is wrong as the only mechanism and right as the cheapest first hypothesis.

- **Why it fails.** The expected timestamp comes from ASR/audio alignment. B-roll is usually laid over continuing speech, so the audio says "source time T" exactly where the picture is not the source. It is least reliable at the intervals you most care about [I].
- **No alignment means UNKNOWN.** When alignment is missing, the design falls to UNKNOWN by construction.
- **Internal cuts and camera changes break it.** A source-native camera change or reordered cut sits at a different source time, so a check at the expected timestamp reports a mismatch that looks like an insertion [I].
- **The better cascade.** Use the audio time as a soft prior:
  1. Test "is this consistent with the source near t_audio?" This is cheap and will settle most frames.
  2. If it fails, run retrieval over the whole source index, across all crop/scale views.
  3. Call something INSERTED only when exhaustive retrieval and calibrated verification both fail.
- **Why this matters for the labels.** "Not found" only means something if the search was exhaustive. That is the main reason to index the whole source.

## What the literature says

- **Meta's Video Similarity Challenge (VSC).** All winners used image models on sampled frames rather than video models. All winning solutions found that pipelines and models built on frames sampled from videos, rather than video clips, were sufficient. This rules out VideoMAE, InternVideo and ImageBind as primary tools. Descriptors were capped at one embedding per second, and the top matching-track solution reached 0.92 micro-AP against a 0.44 baseline. [Challenge paper](https://arxiv.org/abs/2306.09489), [winners blog](https://blog.drivendata.org/blog/meta-vsc-winners).
- **The baseline is a template.** It uses SSCD descriptors at 1 fps, a similarity matrix S = QRᵀ between query and reference frames, a temporal-network localization step, and score normalization against background frames. Reuse it.
- **The recipe is retrieval, then pairwise verification.** The image-copy-detection winners attribute success to strong augmentation training, self-supervision, score normalization, explicit overlay detection, and global descriptor matching followed by pairwise image comparison. That is retrieval then verification, the opposite of your current order.
- **Local features should estimate the transform, then guide matching.** One TRECVID-era paper uses local features to estimate the copy transformation first and then uses it to guide cheaper global matching, because transformations stay stable within a clip. This is how to handle crop/reframe without paying for RANSAC on every frame.
- **Split-screen and picture-in-picture are a layout problem first.** TRECVID systems exploited the fact that a PiP boundary persists across the whole video. Detect panels from persistent edges, then match per panel.
- **Temporal Hough voting is old and still right.** Douze et al. used a modified temporal Hough voting scheme to rank videos and localize matching segments. [ECCV 2010](https://mlanthology.org/eccv/2010/douze2010eccv-compact).
- **VCSL provides reusable aligners.** It re-implements several temporal alignment algorithms, adapted to find more than one copied segment per pair. Multiple segments per pair is your case. [VCSL](https://github.com/ant-research/VCSL).

## Method scorecard

Columns are condensed. All frame-based methods share the same traits:

- They need roughly 1 fps extraction, plus extra frames per shot.
- Their embeddings and fingerprints are cacheable.
- None can tell source-native camera changes from inserted footage by itself. Only an exhaustive retrieval miss does that.
- Overlay robustness comes from training augmentations (SSCD) or from local geometry (RANSAC on features outside the overlay).

| Method | Failure class it solves | Crop/reframe | Regional | Temporal loc. | Hardware | Verdict |
|---|---|---|---|---|---|---|
| PDQ, pHash, VideoHash | Near-exact duplicates | Weak [I] | No | No | CPU, trivial | Drop as primary; at best a cheap prefilter for uncropped frames |
| TMK+PDQF | Whole-video duplicate | Weak [I] | No | No (whole video) | CPU | Drop. vPDQ finds shared frames but is still whole-frame PDQ |
| FFmpeg signature / scene filter | Cut detection | n/a | n/a | Cuts only | CPU | Use the scene filter or PySceneDetect for cuts only. I did not verify the signature filter |
| ORB + RANSAC | Weak local matching | Poor under strong scale/blur [I] | Possible | No | CPU | Replace |
| SIFT/AKAZE (OpenCV) | Classic local matching | Good | Yes, per panel | No | CPU, ~0.05–0.2 s/pair [H] | Fine for Architecture A |
| ALIKED/DISK + LightGlue | Learned matching | Good | Yes | No | GPU preferred; XFeat runs on CPU | Verifier for B/C |
| XFeat | Lightweight learned features | Good | Yes | No | CPU-capable | Good B-tier verifier |
| LoFTR, RoMa | Dense matching for hard cases | Very good | Yes | No | GPU, heavy | C only, for low-texture or heavy crops |
| SuperGlue | Matching | Good | Yes | No | GPU | Skip (non-commercial licensing) |
| SSCD | Copy-specific global descriptor | Moderate; strong crops degrade it [I] | Via crops/tiles | Via 1 fps matrix | CPU ok, GPU fast | Primary retrieval |
| DINOv2 | Patch features, region retrieval | Good with patch tokens | Yes | Via matrix | GPU | C, or B for panel retrieval |
| CLIP, SigLIP, ImageBind | Semantic similarity | Semantic only | No | No | GPU | Skip for provenance. They say "same kind of scene", not "same pixels" [I] |
| VideoMAE, InternVideo | Action/semantic video features | n/a | No | Coarse | GPU, heavy | Skip |
| ViSiL | Region-level frame similarity | Good | Yes (region Chamfer) | Via CNN on similarity matrix | GPU | Borrow the idea, not necessarily the repo |
| SAM (VSC22 1st), TransVCL | Learned alignment on similarity matrix | Inherits descriptor | No | Yes | GPU | Fallback if classical alignment plateaus |
| Temporal Hough, DTW, Temporal Network | Alignment | n/a | n/a | Yes | CPU, trivial | Core |
| FAISS | Nearest-neighbor search | n/a | n/a | n/a | CPU | Optional. Brute-force matmul is enough at this scale |

**Licenses and weights (sourced).**

- **SSCD.** The codebase is MIT-licensed and ships standalone TorchScript models with 512-dimension outputs.
- **LightGlue.** Weights and code are Apache-2.0, DISK follows suit, ALIKED is BSD-3, but SuperPoint carries a restrictive license. It runs at about 20 FPS at 512 keypoints and is 4–10x faster than SuperGlue. SuperGlue and original SuperPoint sit in the "nonfree" section of Glue Factory.
- **XFeat.** It is designed for real-time operation on an inexpensive laptop CPU. A mirror lists it as Apache-2.0.
- **DINOv2.** It is Apache-2.0 (relicensed from CC-BY-NC), CLIP is MIT, SigLIP is Apache-2.0.
- **DINOv3.** It uses a custom license that permits commercial use but carries redistribution terms. Prefer DINOv2 unless you need the newer features.
- **RoMa.** Code is MIT, built on DINOv2, with default matching at 560 px upsampled to 864.
- **TMK/PDQ.** PDQ makes 256-bit photo hashes, TMK+PDQF makes 256 KB video signatures, and vPDQ matches by shared similar frames. These are whole-video or whole-frame duplicate tools, not crop or partial-copy tools.
- **TransNetV2.** The MIT-licensed shot-boundary detector reports F1 of 77.9, 96.2 and 93.9 on ClipShots, BBC Planet Earth and RAI.

**Not verified:** LoFTR license, ImageBind license, SAM/TransVCL repo licenses, ViSiL repo license, FFmpeg signature behavior. Check these before adopting.

## Fixing your specific failures

- **41 inliers, 99.76% correlation, rejected.** Inlier fraction depends on how many keypoints the overlays, captions and background produce, so it measures the wrong thing. Replace it with three measures:
  1. Absolute inlier count.
  2. Spatial coverage of the inliers (hull area, not fraction of keypoints).
  3. A false-alarm probability under a random-match model (a-contrario style).

  Fit with MAGSAC++ (`cv2.USAC_MAGSAC`, as in the XFeat demo's `findHomography` call). Keep your registered appearance correlation as an independent evidence channel. This is not threshold lowering. It changes the statistic and calibrates it on labeled data.
- **Canvas vs panel conflicts (64 cases).** This was a design error. A single canvas-level transform is invalid in a split-screen by construction. Make the panel the primitive:
  1. Detect the layout from persistent edges.
  2. Match each panel with its own transform.
  3. Derive the canvas verdict as the union of panel verdicts.
  4. Never compute canvas and panel evidence independently and then reconcile them.
- **0/19, all UNKNOWN.** Chained hard gates multiply abstention. Fuse the evidence into one calibrated P(SOURCE) per shot (a logistic regression is enough), then decide. Report coverage-risk curves (accuracy at a stated UNKNOWN rate), because "false insertion improved by abstaining" is not an improvement.
- **Source alignment unavailable.** With retrieval first, alignment becomes a prior and is no longer a precondition.

## Sampling: how to never miss a 2-second region

[I] Treat coverage as an invariant, not a hope.

1. **1 fps global descriptors over the whole short.** Any event of at least 1 s gets at least one sample. This is cheap.
2. **Shot-driven sampling.** Detect cuts in the short (PySceneDetect or TransNetV2) and sample first, middle and last frames of every shot, offset a few frames from the cut. Sampling is per shot, not per second, so a 0.4 s B-roll with cuts on both sides still gets sampled.
3. **Dissolves and static inserted images.** Add within-shot descriptor-change detection, because crossfades hide cuts.
4. **Label-disagreement bisection.** Where adjacent samples disagree on SOURCE vs INSERTED, bisect down to about 0.1 s (a few frames) around the boundary, using the global descriptor first and local verification last.
5. **Hard assertion.** Every frame of the short belongs to some track segment. "Unsampled" is a bug, never a label.

Cost for a 60 s short is roughly 150–200 frames, which is negligible.

## Recommended pipeline (Architecture B)

```
SOURCE (once per source, cached)
 ffmpeg 1 fps + scene keyframes
   -> views per frame: full, 3 sliding 9:16 windows, 1-2 zoom levels (~6)
   -> SSCD 512-d (score-normalized)  -> brute-force/FAISS-flat index
   -> (optional) DINOv2-S patch tokens for panel-level retrieval

SHORT
 1 fps + shot detection + >=3 frames/shot
   -> layout/panel detection (persistent edges; static rectangles)
   -> descriptors per panel + full canvas

CANDIDATE RETRIEVAL
 S = Q·Rᵀ per panel/view; soft prior boost near ASR-aligned t_src
   -> top-k per shot -> temporal Hough on (t_short, t_src), slope ~0.8-1.25

REGIONAL + GEOMETRIC VERIFICATION
 for top candidates: XFeat or ALIKED+LightGlue (SIFT fallback)
   -> MAGSAC similarity/affine, one transform per shot-pair, propagated
   -> evidence vector: inlier count, hull coverage, a-contrario NFA,
      registered NCC, descriptor sim, ASR-prior agreement

TEMPORAL CONSISTENCY -> PROVENANCE TRACKS
 per-panel Viterbi over {SOURCE(t_src), INSERTED, UNKNOWN}
   emissions = calibrated evidence; transitions penalized, aligned to shot cuts
   INSERTED requires: exhaustive miss on all views + coherent shot + negative verifier
   output: 00:00-00:14 SOURCE | 00:14-00:21 INSERTED | ...; TOP=SOURCE, BOTTOM=INSERTED
```

**A vs C as deltas from B.**

| Stage | A: low-cost | C: high-accuracy |
|---|---|---|
| Descriptors | SSCD on CPU, ~4 views | SSCD + DINOv2 patch tokens, ViSiL-style region Chamfer |
| Verifier | SIFT/AKAZE + MAGSAC | ALIKED+LightGlue, RoMa for low-texture or heavy crops |
| Alignment | Hough + DP | Hough + learned (SAM/TransVCL-style, or small fine-tuned head) |
| Calibration | Logistic regression on evidence | Same, plus fine-tuned descriptor on your augmentations |
| Hardware | CPU only | One T4-class GPU, offline |

No VLM is needed in any of them. If you later want to categorize what the INSERTED footage is, a CLIP/SigLIP pass is optional and runs only on segments already labeled INSERTED.

## Final output

**1. Strongest recommendation.** Architecture B. Index every source once with multi-crop SSCD, run shot-driven short sampling, retrieve, align (Hough/Viterbi), and verify with transform-estimating local features. Do the estimation per panel, with calibrated evidence fusion in place of hard gates.

**2. Open-source stack.**

- ffmpeg
- PySceneDetect or TransNetV2
- SSCD (MIT)
- numpy/torch matmul (FAISS optional)
- OpenCV SIFT/AKAZE plus `USAC_MAGSAC`
- XFeat and/or ALIKED+LightGlue (Apache/BSD, avoid SuperPoint/SuperGlue)
- Reuse the VSC baseline and VCSL temporal aligners
- scikit-learn for calibration

**3. Architecture diagram.** See above.

**4. Expected performance.** I cannot give a number for your data. [F] VSC's best matching-track result (0.92 micro-AP) is on a different distribution, without heavy 9:16 reframing or split-screen. [H] On clean single-panel cases, high shot-level SOURCE recall is plausible. Split-screen and low-texture shots are the likely weak spots, and talking-head footage will produce near-tie descriptors that only pixel-level verification and the audio prior resolve. Judge success by segment IoU, boundary error (about 0.5 s or better), false-INSERTED rate, and accuracy at a stated UNKNOWN rate.

**5. Compute cost.** These are estimates to benchmark, not measurements.

- 40-minute source: ~2,400 frames at 1 fps × ~6 views is ~14,400 images. Embeddings take ~30 MB at 512-d fp32. Indexing takes minutes on CPU and under a minute on a T4. It is one-time per source and shared by every short derived from it.
- Per short: ~150–200 frames plus a few hundred verification pairs, which is seconds to ~1 minute.
- At typical cloud rates this is cents per source.

**6. Replace.**

- pHash/ORB fingerprints as primary retrieval.
- The inlier-fraction gate.
- Uniform sparse sampling.
- Expected-timestamp-only verification.
- Independent canvas and panel decisions.
- The abstention-driven metric.

**7. Keep.**

- ASR alignment, as a prior.
- Cached frames.
- The human-reviewed examples, as calibration and held-out evaluation.
- OpenCV RANSAC machinery.
- Registered appearance correlation, as one evidence channel.
- UNKNOWN as a state, but a reasoned one.
- Temporal consistency, moved into the Viterbi step.

**8. Staged plan (fewest steps).**

1. **Eval harness plus synthetic ground truth.** Programmatically crop to 9:16, add captions, overlays, logos, split-screen and spliced B-roll onto known source segments. This gives thousands of labeled positives at near-zero cost [I]. Add the coverage-risk metric and the coverage assertion.
2. **Source index and shot-driven short sampling.**
3. **Retrieval, similarity matrix, Hough and audio prior.**
4. **New verifier and evidence calibration**, replacing the ORB gates.
5. **Panel detection and per-panel Viterbi tracks.**
6. **Only if needed:** fine-tune the descriptor, or add learned alignment (SAM/TransVCL).

**9. Most likely to work on your dataset.** [H] B, because it keeps the failure-prone parts (geometric verification) off the critical path until retrieval has narrowed things down. Run the synthetic harness first to find which transformation classes break it.

**10. Test first.**

- [SSCD](https://github.com/facebookresearch/sscd-copy-detection) and its [paper](https://arxiv.org/abs/2202.10261)
- [VSC 2023 paper and baseline](https://arxiv.org/abs/2306.09489), plus the [matching-track winner (SAM) code](https://github.com/FeipengMa6/VSC22-Submission/tree/main/VSC22-Matching-Track-1st) and [paper](https://arxiv.org/abs/2305.15679)
- [VCSL aligners](https://github.com/ant-research/VCSL) and [TransVCL](https://github.com/transvcl/TransVCL)
- [LightGlue](https://github.com/cvg/lightglue) and [XFeat](https://github.com/verlab/accelerated_features)
- [ISC21 first-place descriptor](https://github.com/lyakaap/ISC21-Descriptor-Track-1st), for overlay handling and score normalization
- [ViSiL](https://github.com/MKLab-ITI/visil), for region-level similarity ideas
- [Douze et al. 2010](https://mlanthology.org/eccv/2010/douze2010eccv-compact), for temporal Hough
- [RoMa](https://github.com/Parskatt/roma) and DINOv2, held in reserve for hard cases

I'd start with step 1, since the synthetic harness tells you which transformation classes to worry about before you write any retrieval code. I can sketch that generator or the Viterbi track-builder next if useful.



I'm building a runnable test harness on synthetic edits, so the pipeline and metrics can be checked before you plug in real data. Writing the end-to-end script now, then I'll run it.

The full run hit the 5-minute tool limit because the brute-force stub retriever is slow. I'm cutting the feature count and running it in the background so I can poll the log.

The background job was killed when its shell exited. I'm relaunching it fully detached.

I built the Stage 0 to 5 skeleton from the plan and ran it end to end on synthetic data. It reproduced the ground-truth tracks exactly: 100% coverage, 0 false-INSERTED, 0 false-SOURCE and 0 s boundary error. That checks the plumbing only, not accuracy. The synthetic scenes are textured, pan-only and never near-duplicate each other, which real footage will be.

All files are in `provenance/`:

- **synth.py** generates an edit from a source with a 9:16 crop and zoom, grading, captions, a logo, split-screen and spliced B-roll, plus ground-truth tracks.
- **sampler.py** detects cuts and samples per shot. It asserts that no shot goes unsampled, and bisects where adjacent labels disagree.
- **verify.py** replaces the inlier-fraction gate with MAGSAC, absolute inlier count, hull coverage, a simplified false-alarm score, and a registered NCC that is robust to captions.
- **tracks.py** calibrates the evidence with a logistic regression, turns it into emissions, and runs Viterbi to build the tracks. It also reports coverage-risk metrics.
- **pipeline.py** ties these together with a split-layout detector and the demo run.

What the run showed:

- **Cuts in one panel of a split screen.** A global-histogram cut detector missed them, so `detect_cuts` also runs on the top and bottom halves.
- **Source-native camera changes.** Three of the detected cuts were scene changes inside the source footage. The pipeline correctly kept them as SOURCE, because the retrieval over the source index finds them.
- **Split detection.** It found the divider at row 319 of 640 in the split shot.
- **Two bugs of mine, fixed.** The generator applied random grading per frame, which made the video flicker. The boundary metric also counted GT boundaries where the label doesn't change, giving a spurious 4.0 s maximum.
- **Retrieval speed.** `SourceIndex` is a brute-force stand-in that compares each query against every source keyframe. It took about 36 s for a 26 s short against a 40 s source. It will not scale to a 40-minute source, and the SSCD shortlist described in the README replaces it.

Decision for you: the demo uses SIFT for local matching. XFeat or ALIKED+LightGlue should help on low-texture or blurred footage, but I haven't tested them here. The swap is confined to `extract` and `match`, so you can decide after the first run on real data.

Next I'd put real data through it:

1. Run `make_edit` on one of your real sources with real B-roll, and run the calibrator on the human-reviewed intervals.
2. Swap in the SSCD shortlist.
3. Read the coverage-risk numbers before touching any threshold.

I can write the SSCD multi-crop indexer next if you want it.



# Provenance harness (Stage 0-5 skeleton)

Run: `pip install opencv-python-headless numpy scikit-learn && python pipeline.py [workdir]`
Generates a synthetic source + 2 edits (train/test) with ground-truth tracks, calibrates, analyzes, scores.

| file | role |
|---|---|
| synth.py | edit generator: crop/zoom 9:16, grading, captions, logo, split-screen, B-roll, GT tracks. Point `make_edit` at REAL source + REAL b-roll for real augmentation tests |
| sampler.py | cuts (full + top/bottom halves), per-shot sampling, coverage assertion, bisection |
| verify.py | RootSIFT + MAGSAC, absolute inliers, hull coverage, a-contrario NFA, block-NCC; `SourceIndex` is a BRUTE-FORCE STUB |
| tracks.py | logistic calibrator, emission model, Viterbi, segments, coverage-risk metrics |
| pipeline.py | glue + split-layout detector + demo |

## What the demo proves / does not prove
- Proves: plumbing, coverage invariant, per-panel tracks, UNKNOWN/INSERTED policy, metrics.
- Does NOT prove accuracy: the synthetic scenes are textured, pan-only, and never near-duplicate each other.

## Replace for real data
1. `SourceIndex.query` -> SSCD multi-crop shortlist (top-k keyframes), then `verify_pair` on the shortlist only.
2. Add ASR-time prior as a soft score boost in the shortlist, never as a gate.
3. `detect_cuts` -> TransNetV2 / PySceneDetect (keep the top/bottom-half trick).
4. `extract/match` -> XFeat or ALIKED+LightGlue if SIFT misses on low-texture or blurred footage.
5. Calibrator: fit on synthetic augmentations of YOUR source + the human-reviewed intervals.




"""End-to-end: short + source -> per-panel provenance tracks.  `python pipeline.py` runs a synthetic demo."""
import json
import os
import sys
import time
import cv2
import numpy as np

import sampler
import synth
import tracks
import verify

MARGIN = 6  # px kept away from a detected split line


def detect_hsplit(frames, lo=0.25, hi=0.75, z_thr=8.0, persist=0.8):
    """Persistent full-width horizontal edge in the middle band => 2 stacked panels. Returns y or None.
    Known limitation: a persistent mid-screen caption bar can look like a split."""
    if len(frames) < 3:
        return None
    idx = np.linspace(0, len(frames) - 1, min(8, len(frames))).astype(int)
    prof = []
    for i in idx:
        g = cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY).astype(np.float32)
        prof.append(np.abs(np.diff(g, axis=0)).mean(1))
    prof = np.array(prof)
    H = prof.shape[1] + 1
    med = np.median(prof, axis=1, keepdims=True)
    mad = np.median(np.abs(prof - med), axis=1, keepdims=True) * 1.4826 + 1e-3
    z = (prof - med) / mad
    band = slice(int(lo * H), int(hi * H))
    frac = (z[:, band] > z_thr).mean(0)
    if frac.max() < persist:
        return None
    y = int(np.argmax(frac)) + band.start
    # centre on contiguous run (divider lines are several px)
    ys = [yy for yy in range(max(y - 4, 0), min(y + 5, H - 1)) if frac[min(max(yy - band.start, 0), len(frac) - 1)] >= persist]
    return int(np.mean(ys)) if ys else y


def panels_for(layout_y, H):
    if layout_y is None:
        return {"top": (0, H), "bottom": (0, H)}  # same crop; both tracks share evidence
    return {"top": (0, layout_y - MARGIN), "bottom": (layout_y + MARGIN, H)}


def analyze_short(short_path, index, calib, base_hz=1.0, per_shot=3, verbose=False):
    frames, fps = sampler.read_frames(short_path)
    duration = len(frames) / fps
    cuts = sampler.detect_cuts(frames, fps)
    shots = sampler.shots_from_cuts(cuts, duration)
    samples = sampler.sample_times(shots, fps, base_hz, per_shot)
    sampler.assert_coverage(samples, shots, per_shot)  # coverage invariant

    layout = {}
    for sid, (t0, t1) in enumerate(shots):
        fr = frames[int(t0 * fps):max(int(t1 * fps), int(t0 * fps) + 1)]
        layout[sid] = detect_hsplit(fr)

    per_panel = {"top": [], "bottom": []}
    diag = []
    H = frames[0].shape[0]
    for t, sid in samples:
        fr = frames[min(int(t * fps), len(frames) - 1)]
        spans = panels_for(layout[sid], H)
        cache = {}
        for panel, (y0, y1) in spans.items():
            if (y0, y1) not in cache:
                fq = verify.extract(fr[y0:y1])
                ev = index.query(fq)
                cache[(y0, y1)] = ev
            ev = cache[(y0, y1)]
            p = calib.p_source(verify.features_vec(ev)) if calib.clf is not None else 0.5
            first = (t == min(tt for tt, ss in samples if ss == sid))
            per_panel[panel].append(dict(t=t, shot=sid, first_in_shot=first, ev=ev, p=p,
                                         emit=tracks.emission(ev, p)))
            diag.append((round(t, 2), panel, ev["inliers"], round(ev["cov"], 2), round(ev["lognfa"], 1),
                         round(ev["ncc"], 2), round(p, 2), ev.get("t_src")))
    out = {}
    for panel, ss in per_panel.items():
        st = tracks.viterbi(ss)
        out[panel] = tracks.to_segments(ss, st, shots, duration)
    return dict(tracks=out, merged=tracks.merge_panels(out["top"], out["bottom"]), shots=shots,
                layout=layout, diag=diag, duration=duration)


def training_pairs(short_path, gt, index, base_hz=1.0):
    """Collect (features, y) from a short with known GT to fit the calibrator (synthetic or human-reviewed)."""
    frames, fps = sampler.read_frames(short_path)
    duration = len(frames) / fps
    shots = sampler.shots_from_cuts(sampler.detect_cuts(frames, fps), duration)
    X, y = [], []
    H = frames[0].shape[0]
    for t, sid in sampler.sample_times(shots, fps, base_hz, 3):
        fr = frames[min(int(t * fps), len(frames) - 1)]
        fr_s = frames[int(shots[sid][0] * fps):max(int(shots[sid][1] * fps), int(shots[sid][0] * fps) + 1)]
        spans = panels_for(detect_hsplit(fr_s), H)
        for panel, (y0, y1) in spans.items():
            ev = index.query(verify.extract(fr[y0:y1]))
            g = synth.gt_label_at(gt, t, panel)
            if g is not None and ev["n_kp"] >= 60:
                X.append(verify.features_vec(ev))
                y.append(1 if g == "SOURCE" else 0)
    return X, y


PLAN_TEST = [
    dict(kind="source", dur=6, src_t0=4, zoom=1.0, cx=0.5),
    dict(kind="inserted", dur=2, scene=1),
    dict(kind="source", dur=6, src_t0=20, zoom=1.4, cx=0.4),     # internal jump cut, tighter crop
    dict(kind="split", dur=4, src_t0=26, zoom=1.2, cx=0.55, scene=2),
    dict(kind="inserted", dur=2, scene=3),
    dict(kind="source", dur=6, src_t0=12, zoom=1.0, cx=0.6),
]
PLAN_TRAIN = [
    dict(kind="source", dur=5, src_t0=1, zoom=1.0, cx=0.5),
    dict(kind="inserted", dur=3, scene=4),
    dict(kind="source", dur=5, src_t0=31, zoom=1.5, cx=0.5),
    dict(kind="split", dur=4, src_t0=8, zoom=1.0, cx=0.45, scene=5),
    dict(kind="inserted", dur=2, scene=6),
    dict(kind="source", dur=4, src_t0=17, zoom=1.3, cx=0.4),
]

if __name__ == "__main__":
    work = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/provenance/demo"
    os.makedirs(work, exist_ok=True)
    src_path = f"{work}/source.mp4"
    if not os.path.exists(src_path):
        sv = synth.SyntheticVideo(seed_offset=0)
        synth.write_video(src_path, sv.frame, 40, 10, (640, 360))
    synth.make_edit(src_path, f"{work}/train.mp4", f"{work}/train_gt.json", PLAN_TRAIN, seed=1)
    synth.make_edit(src_path, f"{work}/test.mp4", f"{work}/test_gt.json", PLAN_TEST, seed=2)

    t0 = time.time()
    index = verify.SourceIndex(synth.VideoReader(src_path))
    print(f"source indexed: {len(index.keys)} keyframes in {time.time() - t0:.1f}s")

    gt_tr = json.load(open(f"{work}/train_gt.json"))
    X, y = training_pairs(f"{work}/train.mp4", gt_tr, index)
    print(f"calibration pairs: {len(y)} (source={sum(y)}, inserted={len(y) - sum(y)})")
    calib = tracks.Calibrator().fit(X, y)

    t0 = time.time()
    res = analyze_short(f"{work}/test.mp4", index, calib)
    print(f"analysis: {time.time() - t0:.1f}s, shots={len(res['shots'])}")
    print("layout per shot:", res["layout"])
    print("MERGED TRACKS:")
    for a, b, panel, lab in res["merged"]:
        print(f"  {a:5.1f}-{b:5.1f}  {panel:5s} {lab}")
    gt = json.load(open(f"{work}/test_gt.json"))
    print("GT:")
    for s in gt["segments"]:
        print(f"  {s['t0']:5.1f}-{s['t1']:5.1f}  {s['panel']:6s} {s['label']}")
    print("METRICS:", json.dumps(tracks.evaluate(res["tracks"], gt), indent=1))
    json.dump(dict(tracks=res["tracks"], merged=res["merged"], diag=res["diag"]), open(f"{work}/result.json", "w"))




    """Geometric verification that replaces 'inlier fraction' gates.
    
    Evidence per (query panel, source keyframe):
      inliers   absolute inlier count            (NOT a fraction: overlays/captions inflate the denominator)
      cov       convex-hull area of inliers / query area   (spatial support, not just a count)
      lognfa    log10 number-of-false-alarms, simplified a-contrario (more negative = more significant)
      ncc       median block-wise NCC after registration   (robust to captions/logos covering part of the hull)
    Swap SIFT for XFeat / ALIKED+LightGlue by changing extract() and match(); everything downstream is unchanged.
    """
    import math
    import cv2
    import numpy as np
    
    _sift = cv2.SIFT_create(nfeatures=700)
    
    
    class Feats:
        __slots__ = ("xy", "des", "shape", "gray")
    
        def __init__(self, xy, des, shape, gray):
            self.xy, self.des, self.shape, self.gray = xy, des, shape, gray
    
    
    def extract(img_bgr, upscale_min_w=480):
        g = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        if g.shape[1] < upscale_min_w:
            s = upscale_min_w / g.shape[1]
            g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
        kp, des = _sift.detectAndCompute(g, None)
        if des is None or len(kp) == 0:
            return Feats(np.zeros((0, 2), np.float32), np.zeros((0, 128), np.float32), g.shape, g)
        des = des / (des.sum(1, keepdims=True) + 1e-7)  # RootSIFT
        des = np.sqrt(des).astype(np.float32)
        xy = np.array([k.pt for k in kp], np.float32)
        return Feats(xy, des, g.shape, g)
    
    
    _bf = cv2.BFMatcher(cv2.NORM_L2)
    
    
    def match(fq, fs, ratio=0.85):
        """Ratio test is only candidate generation; acceptance is decided by geometry + NFA."""
        if len(fq.xy) < 8 or len(fs.xy) < 8:
            return np.zeros((0, 2), np.float32), np.zeros((0, 2), np.float32)
        m = _bf.knnMatch(fq.des, fs.des, k=2)
        good = [a for a, b in (x for x in m if len(x) == 2) if a.distance < ratio * b.distance]
        if not good:
            return np.zeros((0, 2), np.float32), np.zeros((0, 2), np.float32)
        return fq.xy[[g.queryIdx for g in good]], fs.xy[[g.trainIdx for g in good]]
    
    
    def _log10_comb(n, k):
        return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)) / math.log(10)
    
    
    def lognfa(n, k, area_q, r=4.0, s=4):
        """Simplified ORSA-style NFA for a homography (s=4). p = chance a random match lands within r px."""
        if k <= s:
            return 0.0
        p = min(1.0, math.pi * r * r / area_q)
        return math.log10(max(n - s, 1)) + _log10_comb(n, k) + _log10_comb(k, s) + (k - s) * math.log10(p)
    
    
    def plausible(H, wq, hq):
        """Reject homographies that are not crop/scale/translate-like (+ slight rotation)."""
        if H is None or abs(H[2, 2]) < 1e-9:
            return False
        H = H / H[2, 2]
        sx, sy = math.hypot(H[0, 0], H[1, 0]), math.hypot(H[0, 1], H[1, 1])
        if not (0.15 < sx < 6 and 0.15 < sy < 6) or not (0.85 < sx / sy < 1.18):
            return False
        return abs(H[2, 0]) * wq < 0.35 and abs(H[2, 1]) * hq < 0.35
    
    
    def block_ncc(a, b, mask, blk=16):
        H, W = a.shape
        vals = []
        for y in range(0, H - blk + 1, blk):
            for x in range(0, W - blk + 1, blk):
                if mask[y:y + blk, x:x + blk].mean() < 0.95:
                    continue
                pa, pb = a[y:y + blk, x:x + blk].astype(np.float32), b[y:y + blk, x:x + blk].astype(np.float32)
                if pa.std() < 6 or pb.std() < 6:
                    continue
                vals.append(float(((pa - pa.mean()) * (pb - pb.mean())).mean() / (pa.std() * pb.std() + 1e-6)))
        return float(np.median(vals)) if len(vals) >= 3 else 0.0
    
    
    def verify_pair(fq, fs, gray_s):
        """Returns evidence dict. gray_s = source keyframe gray image (for registered NCC)."""
        ev = dict(n_kp=len(fq.xy), n_match=0, inliers=0, cov=0.0, lognfa=0.0, ncc=0.0, H=None)
        pq, ps = match(fq, fs)
        ev["n_match"] = len(pq)
        if len(pq) < 8:
            return ev
        Hq, mask = cv2.findHomography(ps, pq, cv2.USAC_MAGSAC, 4.0, maxIters=2000, confidence=0.999)
        hq, wq = fq.shape
        if Hq is None or mask is None or not plausible(Hq, wq, hq):
            return ev
        inl = mask.ravel() > 0
        k = int(inl.sum())
        ev.update(inliers=k, H=Hq, lognfa=lognfa(len(pq), k, wq * hq))
        if k >= 4:
            pts = pq[inl].astype(np.float32)
            hull = cv2.convexHull(pts)
            ev["cov"] = float(cv2.contourArea(hull) / (wq * hq))
            m = np.zeros((hq, wq), np.uint8)
            cv2.fillConvexPoly(m, hull.astype(np.int32), 1)
            warped = cv2.warpPerspective(gray_s, Hq, (wq, hq))
            ev["ncc"] = block_ncc(cv2.GaussianBlur(fq.gray, (5, 5), 0), cv2.GaussianBlur(warped, (5, 5), 0), m)
        return ev
    
    
    def features_vec(ev):
        """Calibrator input. Monotone, bounded transforms; NO hard gates."""
        return [math.log10(1 + ev["inliers"]), min(ev["cov"], 1.0), min(-ev["lognfa"], 60) / 60.0, max(ev["ncc"], 0.0)]
    
    
    class SourceIndex:
        """Brute-force local index over source keyframes. This is the STUB retriever: in production,
        shortlist keyframes with SSCD multi-crop descriptors first and only verify the top-k.
        Interface: query(feats_q) -> best evidence dict (with 't_src')."""
    
        def __init__(self, reader, hz=1.0):
            self.keys = []
            t = 0.0
            while t < reader.duration:
                f = reader.frame(t)
                if f is not None:
                    fe = extract(f, upscale_min_w=0)
                    self.keys.append((t, fe))
                t += 1.0 / hz
    
        def query(self, fq, topn=4):
            if len(fq.xy) < 8:
                return dict(n_kp=len(fq.xy), n_match=0, inliers=0, cov=0.0, lognfa=0.0, ncc=0.0, H=None, t_src=None)
            raw = []
            for t, fs in self.keys:
                pq, _ = match(fq, fs)
                raw.append((len(pq), t, fs))
            raw.sort(key=lambda x: -x[0])
            best = None
            for n, t, fs in raw[:topn]:
                ev = verify_pair(fq, fs, fs.gray)
                ev["t_src"] = t
                if best is None or ev["inliers"] > best["inliers"]:
                    best = ev
            return best



            """Evidence -> calibrated emissions -> Viterbi provenance tracks -> metrics.
            
            States: 0=SOURCE 1=INSERTED 2=UNKNOWN. Switching is cheap at shot starts, expensive mid-shot.
            INSERTED needs POSITIVE evidence: an informative query (enough keypoints) AND a failed verification.
            """
            import math
            import numpy as np
            
            S, I, U = 0, 1, 2
            NAMES = ["SOURCE", "INSERTED", "UNKNOWN"]
            
            
            class Calibrator:
                def __init__(self):
                    self.clf = None
            
                def fit(self, X, y):
                    from sklearn.linear_model import LogisticRegression
                    self.clf = LogisticRegression(C=2.0, class_weight="balanced", max_iter=1000).fit(np.array(X), np.array(y))
                    return self
            
                def p_source(self, x):
                    return float(self.clf.predict_proba(np.array([x]))[0, 1])
            
            
            def emission(ev, p_src, min_kp=60, u_base=0.15):
                """(pS, pI, pU). Uninformative queries (few keypoints: blank, fades, flat graphics) go to UNKNOWN.
                exh = how exhaustive the search was (all source views searched); here 1.0 for brute force."""
                if ev["n_kp"] < min_kp:
                    return (0.08, 0.08, 0.8)
                exh = 1.0
                return (p_src, (1.0 - p_src) * exh, u_base)
            
            
            def viterbi(samples, lam_cut=1.0, lam_mid=6.0, eps=1e-6):
                """samples: [{t, shot, first_in_shot, emit:(pS,pI,pU)}] sorted by t. Returns state list."""
                n = len(samples)
                E = np.log(np.array([s["emit"] for s in samples]) + eps)
                dp = np.zeros((n, 3))
                bp = np.zeros((n, 3), int)
                dp[0] = E[0]
                for i in range(1, n):
                    lam = lam_cut if samples[i]["first_in_shot"] else lam_mid
                    for s in range(3):
                        cand = [dp[i - 1][p] - (0 if p == s else lam) for p in range(3)]
                        bp[i, s] = int(np.argmax(cand))
                        dp[i, s] = max(cand) + E[i, s]
                st = [int(np.argmax(dp[-1]))]
                for i in range(n - 1, 0, -1):
                    st.append(int(bp[i, st[-1]]))
                return st[::-1]
            
            
            def to_segments(samples, states, shots, duration):
                """Contiguous cover of [0,duration]. Boundaries snap to shot starts when the change coincides with a cut."""
                segs = []
                cur, t0 = states[0], 0.0
                for i in range(1, len(samples)):
                    if states[i] != cur:
                        if samples[i]["shot"] != samples[i - 1]["shot"]:
                            tb = shots[samples[i]["shot"]][0]
                        else:
                            tb = 0.5 * (samples[i - 1]["t"] + samples[i]["t"])
                        segs.append((t0, tb, NAMES[cur]))
                        cur, t0 = states[i], tb
                segs.append((t0, duration, NAMES[cur]))
                return segs
            
            
            def label_at(segs, t):
                for a, b, l in segs:
                    if a <= t < b:
                        return l
                return segs[-1][2]
            
            
            def merge_panels(top, bottom):
                """Collapse to 'full' wherever both panels agree."""
                cuts = sorted({0.0} | {a for a, _, _ in top} | {a for a, _, _ in bottom} | {top[-1][1]})
                out = []
                for a, b in zip(cuts[:-1], cuts[1:]):
                    lt, lb = label_at(top, a + 1e-6), label_at(bottom, a + 1e-6)
                    out.append((a, b, "full", lt) if lt == lb else (a, b, "split", f"top={lt} bottom={lb}"))
                merged = []
                for seg in out:
                    if merged and merged[-1][2:] == seg[2:]:
                        merged[-1] = (merged[-1][0], seg[1]) + seg[2:]
                    else:
                        merged.append(seg)
                return merged
            
            
            def evaluate(pred, gt, hz=10):
                """pred = {'top': segs, 'bottom': segs}; gt from synth. Reports selective-classification numbers, not just accuracy."""
                from synth import gt_label_at
                n = {k: 0 for k in ["all", "gtS", "gtI", "unk", "correct_nonunk", "nonunk", "S_as_I", "I_as_S"]}
                for panel in ("top", "bottom"):
                    for k in range(int(gt["duration"] * hz)):
                        t = (k + 0.5) / hz
                        g = gt_label_at(gt, t, panel)
                        if g is None:
                            continue
                        p = label_at(pred[panel], t)
                        n["all"] += 1
                        n["gtS"] += g == "SOURCE"
                        n["gtI"] += g == "INSERTED"
                        if p == "UNKNOWN":
                            n["unk"] += 1
                            continue
                        n["nonunk"] += 1
                        n["correct_nonunk"] += p == g
                        n["S_as_I"] += (g == "SOURCE" and p == "INSERTED")
                        n["I_as_S"] += (g == "INSERTED" and p == "SOURCE")
                res = dict(
                    coverage=1 - n["unk"] / max(n["all"], 1),
                    acc_at_coverage=n["correct_nonunk"] / max(n["nonunk"], 1),
                    false_inserted_rate=n["S_as_I"] / max(n["gtS"], 1),
                    false_source_rate=n["I_as_S"] / max(n["gtI"], 1),
                )
                # boundary error on top-panel GT *label changes* only (a full->split layout change with the same label is not a boundary)
                errs = []
                gts = sorted([x for x in gt["segments"] if x["panel"] in ("full", "top")], key=lambda x: x["t0"])
                pch = [a for a, _, _ in pred["top"][1:]]
                for prev, cur in zip(gts[:-1], gts[1:]):
                    if prev["label"] != cur["label"] and pch:
                        errs.append(min(abs(cur["t0"] - c) for c in pch))
                res["boundary_err_median_s"] = float(np.median(errs)) if errs else None
                res["boundary_err_max_s"] = float(np.max(errs)) if errs else None
                return res


"""Shot-driven adaptive sampling. Guarantees: every shot gets >= per_shot samples,
plus a uniform base grid; label disagreements are bisected to min_dt.

Swap detect_cuts() for TransNetV2 / PySceneDetect in production; the interface is just cut times.
"""
import cv2
import numpy as np


def _hist(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1, 2], None, [12, 4, 4], [0, 180, 0, 256, 0, 256]).ravel()
    return h / (h.sum() + 1e-9)


def read_frames(path, max_side=None):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    return frames, fps


def detect_cuts(frames, fps, min_gap=0.3, thr=0.30):
    """Cut times = first frame of a new shot. Runs on full frame AND top/bottom halves so a cut
    that happens in only one panel of a split screen is not missed."""
    cuts = set()
    H = frames[0].shape[0]
    for sl in (slice(0, H), slice(0, H // 2), slice(H // 2, H)):
        hs = [_hist(f[sl]) for f in frames]
        d = np.array([0.5 * np.abs(hs[i] - hs[i - 1]).sum() for i in range(1, len(hs))])
        base = np.median(d) if len(d) else 0
        for i, v in enumerate(d, start=1):
            if v > max(thr, 6 * base):
                cuts.add(i / fps)
    out = []
    for c in sorted(cuts):
        if not out or c - out[-1] >= min_gap:
            out.append(c)
    return out


def shots_from_cuts(cuts, duration):
    b = [0.0] + list(cuts) + [duration]
    return [(b[i], b[i + 1]) for i in range(len(b) - 1)]


def sample_times(shots, fps, base_hz=1.0, per_shot=3, guard_frames=2):
    """Returns sorted list of (t, shot_id). Coverage invariant: len(samples in shot) >= min(per_shot, #frames)."""
    out = {}
    g = guard_frames / fps
    for sid, (t0, t1) in enumerate(shots):
        d = t1 - t0
        gg = min(g, d / 4)
        for t in (t0 + gg, (t0 + t1) / 2 - 0.5 / fps, t1 - gg - 1.0 / fps):
            if t0 <= t < t1:
                out[round(t, 3)] = sid
        t = np.ceil(t0 * base_hz) / base_hz
        while t < t1:
            if t >= t0 + gg and t < t1 - gg:
                out[round(float(t), 3)] = sid
            t += 1.0 / base_hz
    return sorted((t, s) for t, s in out.items())


def assert_coverage(samples, shots, per_shot=3):
    cnt = [0] * len(shots)
    for _, s in samples:
        cnt[s] += 1
    bad = [i for i, c in enumerate(cnt) if c < min(per_shot, 1 if shots[i][1] - shots[i][0] < 0.2 else per_shot)]
    assert not bad, f"unsampled shots (coverage invariant violated): {bad}"


def bisect_boundaries(samples, classify, min_dt=0.1, max_calls=40):
    """samples: sorted [(t, hard_label)] with hard_label in {'SOURCE','INSERTED','UNKNOWN'}.
    classify(t) -> hard_label. Adds samples between adjacent SOURCE/INSERTED disagreements."""
    out = list(samples)
    calls = 0
    stack = [(out[i], out[i + 1]) for i in range(len(out) - 1)
             if {out[i][1], out[i + 1][1]} == {"SOURCE", "INSERTED"}]
    extra = []
    while stack and calls < max_calls:
        (ta, la), (tb, lb) = stack.pop()
        if tb - ta <= min_dt:
            continue
        tm = (ta + tb) / 2
        lm = classify(tm)
        calls += 1
        extra.append((tm, lm))
        if lm == la:
            stack.append(((tm, lm), (tb, lb)))
        elif lm == lb:
            stack.append(((ta, la), (tm, lm)))
        # UNKNOWN in the middle: no hard disagreement to chase; leave it to the Viterbi layer
    return sorted(out + extra)


"""Synthetic source + edit generator with ground-truth provenance tracks.

Real use: point make_edit() at a REAL source mp4 and REAL b-roll mp4s. The
procedural generator below only exists so the pipeline can be tested without data.

GT format: list of dicts {t0, t1, panel('full'|'top'|'bottom'), label('SOURCE'|'INSERTED'), src_t0}
"""
import json
import random
import cv2
import numpy as np

WORDS = ["GOAL", "SPEED", "ALPHA", "MARKET", "RIVER", "NORTH", "SIGNAL", "BRAVO", "TITAN", "LUMEN"]


def _scene_canvas(seed, w, h, pan):
    rng = np.random.RandomState(seed)
    W = w + pan
    base = np.zeros((h, W, 3), np.float32)
    for k, amp in [(4, 90), (10, 50), (24, 30), (60, 18)]:
        n = rng.rand(max(2, h // k), max(2, W // k), 3).astype(np.float32)
        base += cv2.resize(n, (W, h), interpolation=cv2.INTER_CUBIC) * amp
    base = np.clip(base, 0, 255).astype(np.uint8)
    for _ in range(70):
        c = tuple(int(x) for x in rng.randint(0, 255, 3))
        x, y = rng.randint(0, W), rng.randint(0, h)
        if rng.rand() < 0.5:
            cv2.circle(base, (x, y), rng.randint(6, 40), c, -1)
        else:
            cv2.rectangle(base, (x, y), (x + rng.randint(10, 80), y + rng.randint(10, 80)), c, -1)
    for _ in range(40):
        c = tuple(int(x) for x in rng.randint(0, 255, 3))
        cv2.line(base, (rng.randint(0, W), rng.randint(0, h)), (rng.randint(0, W), rng.randint(0, h)), c, 2)
    for _ in range(14):
        cv2.putText(base, rng.choice(WORDS) + str(rng.randint(0, 99)), (rng.randint(0, W - 100), rng.randint(20, h - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6 + rng.rand(), tuple(int(x) for x in rng.randint(0, 255, 3)), 2)
    return base


class SyntheticVideo:
    """Scenes of scene_len seconds, each with a slow pan. seed_offset separates source from b-roll."""

    def __init__(self, seed_offset=0, w=640, h=360, scene_len=5.0, pan=120):
        self.w, self.h, self.scene_len, self.pan, self.so = w, h, scene_len, pan, seed_offset
        self._cache = {}

    def frame(self, t):
        i = int(t // self.scene_len)
        u = (t % self.scene_len) / self.scene_len
        if i not in self._cache:
            self._cache[i] = _scene_canvas(self.so + i, self.w, self.h, self.pan)
        s = int(u * self.pan)
        return self._cache[i][:, s:s + self.w].copy()


def write_video(path, frame_fn, seconds, fps, size):
    vw = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for k in range(int(seconds * fps)):
        vw.write(frame_fn(k / fps))
    vw.release()


class VideoReader:
    def __init__(self, path):
        self.cap = cv2.VideoCapture(path)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.duration = self.n / self.fps

    def frame(self, t):
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, int(min(max(round(t * self.fps), 0), self.n - 1)))
        ok, f = self.cap.read()
        return f if ok else None


def crop_window(img, tw, th, zoom, cx):
    H, W = img.shape[:2]
    wh = H / zoom
    ww = wh * tw / th
    if ww > W:
        ww, wh = W, W * th / tw
    x0 = int(np.clip(cx * W - ww / 2, 0, W - ww))
    y0 = int((H - wh) / 2)
    return cv2.resize(img[y0:y0 + int(wh), x0:x0 + int(ww)], (tw, th), interpolation=cv2.INTER_LINEAR)


def grade_params(rng):
    return 1.0 + rng.uniform(-0.12, 0.12), rng.uniform(-10, 10), 1.0 + rng.uniform(-0.15, 0.15)


def grade(img, params):
    gain, bias, gamma = params
    x = np.clip(img.astype(np.float32) * gain + bias, 0, 255) / 255.0
    return (np.power(x, gamma) * 255).astype(np.uint8)


def overlays(img, t):
    h, w = img.shape[:2]
    out = img.copy()
    bar = out[int(h * 0.88):, :].copy()
    out[int(h * 0.88):, :] = (bar * 0.35).astype(np.uint8)
    cv2.putText(out, WORDS[int(t) % len(WORDS)] + " " + WORDS[(int(t) + 3) % len(WORDS)], (10, int(h * 0.88) + 34),
                cv2.FONT_HERSHEY_DUPLEX, 0.9, (255, 255, 255), 2)
    cv2.rectangle(out, (w - 70, 10), (w - 10, 50), (30, 30, 200), -1)
    cv2.putText(out, "LOGO", (w - 66, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    return out


def make_edit(src_path, out_path, gt_path, plan, seed=0, size=(360, 640), fps=10, broll_seed=1000):
    """plan: list of dicts
       {kind:'source', dur, src_t0, zoom, cx}
       {kind:'inserted', dur, scene}
       {kind:'split', dur, src_t0, zoom, cx, scene}   # top = source, bottom = inserted
    """
    rng = np.random.RandomState(seed)
    src = VideoReader(src_path)
    broll = SyntheticVideo(seed_offset=broll_seed)
    tw, th = size
    vw = cv2.VideoWriter(out_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    gt, T = [], 0.0
    for seg in plan:
        n = int(seg["dur"] * fps)
        gp = grade_params(rng)  # fixed per segment (per-frame random grading would flicker)
        for k in range(n):
            u = k / fps
            if seg["kind"] == "source":
                f = crop_window(src.frame(seg["src_t0"] + u), tw, th, seg["zoom"], seg["cx"] + 0.01 * u)
            elif seg["kind"] == "inserted":
                f = crop_window(broll.frame(seg["scene"] * 5 + u), tw, th, 1.0 + 0.05 * u, 0.5)
            else:
                hh = th // 2
                top = crop_window(src.frame(seg["src_t0"] + u), tw, hh - 2, seg["zoom"], seg["cx"] + 0.01 * u)
                bot = crop_window(broll.frame(seg["scene"] * 5 + u), tw, th - hh - 2, 1.0, 0.5)
                f = np.zeros((th, tw, 3), np.uint8)
                f[:hh - 2] = top
                f[hh + 2:] = bot
                f[hh - 2:hh + 2] = 15
            vw.write(overlays(grade(f, gp), T + u))
        if seg["kind"] == "source":
            gt.append(dict(t0=T, t1=T + seg["dur"], panel="full", label="SOURCE", src_t0=seg["src_t0"]))
        elif seg["kind"] == "inserted":
            gt.append(dict(t0=T, t1=T + seg["dur"], panel="full", label="INSERTED", src_t0=None))
        else:
            gt.append(dict(t0=T, t1=T + seg["dur"], panel="top", label="SOURCE", src_t0=seg["src_t0"]))
            gt.append(dict(t0=T, t1=T + seg["dur"], panel="bottom", label="INSERTED", src_t0=None))
        T += seg["dur"]
    vw.release()
    json.dump(dict(duration=T, segments=gt), open(gt_path, "w"), indent=1)
    return T


def gt_label_at(gt, t, panel):
    """panel in {'top','bottom'}; 'full' GT segments apply to both."""
    for s in gt["segments"]:
        if s["t0"] <= t < s["t1"] and s["panel"] in ("full", panel):
            return s["label"]
    return None





Here are the ways I'd attack each problem, with the trade-offs, no code. The first section covers the problem that causes most of your failures.

## The core question: how do you decide "SOURCE" vs "INSERTED"?

**Way 1: Retrieval first.** Search the whole source for every short shot, and treat "found" or "not found" as the evidence. This is my recommendation. It fixes missing audio alignment and internal cuts, and it makes "not found" meaningful. The cost is building a source index once per source.

**Way 2: Search in reverse.** Instead of asking "where is this short frame in the source?", slice the source into crops that look like 9:16 reframes and ask "which crop looks like this short frame?". This is easier to make crop-robust, but the index gets about 5 to 10 times larger.

**Way 3: Audio-anchored with a visual veto.** Trust audio alignment for the timeline, and use vision only to say "the picture here is not the source". It is the cheapest option, but it is blind wherever B-roll plays over continuing speech, and that is the hardest case.

**Way 4: Detect B-roll directly.** Look for traits of inserted footage rather than proof of source. Examples are a different native resolution or sharpness, a different frame rate or motion signature, or a stock-library watermark. It is weak on its own. It works as a second opinion where matching is ambiguous.

**Way 5: Use your own edit data.** For shorts IDEOGEN produces itself, your EditTimeline already records exactly what came from where. You only need visual matching for external reference shorts, so you could limit the hard problem to your training data.

## Each failure and its alternatives

**Short intervals never sampled**
- Sample per shot instead of per second, so every shot gets some frames.
- Sample densely and cheaply, with a low-cost global fingerprint on every frame, and only verify the doubtful ones.
- Work backwards from edit cuts: wherever the picture cuts, inspect both sides.

**Crop/scale gates rejecting true matches**
- Replace the pass/fail gate with a score that combines several signals (match count, spatial spread, appearance similarity).
- Estimate the crop once per shot and reuse it, so you stop re-deciding it per frame.
- Compare appearance only inside the matched region, so overlays and captions don't count against you.

**41 inliers and 99.76% correlation still rejected**
- Judge by the absolute number of agreeing points and how widely they spread, not by their share of all points.
- Ask how likely that match is by chance. Forty-one agreeing points on a plain geometric model is essentially never luck.
- Let pixel-level appearance after alignment outvote any single geometric rule.

**Source alignment sometimes unavailable**
- Make it an optional hint that narrows the search, never a prerequisite.
- Recover the alignment from the visuals instead, by matching a few confident frames and extending outward.
- Run a rough audio fingerprint as a backup that doesn't depend on transcripts.

**Whole-canvas and panel evidence conflicting**
- Find the panel layout first, then match each panel separately. Derive the canvas answer from the panels.
- Alternatively, drop canvas-level matching entirely when a split is detected.
- If layout detection is uncertain, report it as uncertain, rather than letting the two levels vote.

**0/19 correct, all UNKNOWN**
- Combine the evidence into one probability instead of chaining pass/fail gates. Chained gates multiply abstentions.
- Judge the system by accuracy at a stated UNKNOWN rate, so abstaining can't look like improving.
- Require UNKNOWN to carry a reason (too little texture, no candidate found, conflicting layouts), so you can see which reason is hurting you.

## Ways to reduce the engineering risk

1. **Synthetic edits.** Make fake shorts from your own sources with known answers (crop, captions, split-screen, B-roll). You get unlimited labeled tests.
2. **Human review for the hard 10%.** If the system is confident on most shots, a person can confirm the rest quickly, and those confirmations become training data.
3. **Narrow the goal.** If you only need to know *where B-roll was inserted* for training the editor, shot-level answers are enough. You don't need panel-level provenance on every frame.

My pick: Way 1 plus the synthetic tests, then add Way 4 only if retrieval leaves too many ambiguous shots.

Which matters more for the next step: reliably catching short B-roll inserts, or getting split-screen panels right?



Here are the ways to tackle both, then an order to do them in.

## Goal 1: Reliably catching short B-roll inserts

**Way A: Treat every cut as a checkpoint.** An insert almost always has a cut on both sides. Find all cuts in the short, then check at least a few frames inside every shot, however short it is. A 0.5-second insert then cannot be skipped, because the check follows the edit structure rather than the clock.

**Way B: Fingerprint every frame, verify only the doubtful ones.** Compute a cheap whole-frame fingerprint for every frame. Only frames that look unlike the source, or sit next to a label change, get the expensive check. This costs more upfront but leaves no gaps.

**Way C: Work backwards from the edges.** Where a long source segment ends, look at the first frames after it. If they don't continue the source, you have found an insert start. Then find where the source resumes and call everything between them inserted. This is good for the clean "SOURCE, INSERTED, SOURCE" pattern.

**Way D: Look for what inserts have in common.** Inserted footage often differs in sharpness, frame rate, motion style, or has a slow zoom added. Use these as a second opinion on shots where matching is ambiguous. It is a poor primary method.

**Way E: Treat very short or static inserts specially.** A still image held for 1 to 2 seconds gives you almost no motion to match. One clear frame is enough: if it has no match anywhere in the source, label it inserted. Don't ask for temporal consistency there.

## Goal 2: Getting split-screen panels right

**Way F: Find the layout first.** Detect the divider or panel boundaries from edges that persist across the shot, then match each panel on its own. This avoids the conflict between whole-canvas and panel evidence, since the panel is the unit and the canvas answer is derived.

**Way G: Detect layout from the match itself.** If matching succeeds on only part of the frame, the unmatched region is probably another panel. It handles layouts with no visible divider, but it is less reliable than Way F.

**Way H: Use your own layout knowledge.** If your pipeline produces the dynamic layouts, you may already know the possible templates (top/bottom, picture-in-picture, and so on). Match against that short list rather than detecting layouts blindly. For reference shorts from elsewhere this only partly works.

**Way I: Let each panel have its own timeline.** Top and bottom can switch between source and inserted at different times. Give each panel its own SOURCE/INSERTED/UNKNOWN track, and only merge them into one when they agree.

**Way J: Handle picture-in-picture separately.** A small inset is the hardest case, because it holds few pixels to match. Treat it as a separate region and expect more UNKNOWN there.

## How to combine them

1. **Make the test data first.** Build fake shorts from your sources with known answers: short inserts, split-screens, crops, captions. This tells you which of the ways above actually works, before you commit to any.
2. **Start with the structural ones.** Ways A and F together address both goals with the least effort: check every shot, and find panels before matching.
3. **Add fallbacks only where the tests fail.** If short inserts still slip through, add Way B. If layouts without dividers fail, add Way G.
4. **Keep UNKNOWN honest.** For both goals, report how many shots end up UNKNOWN and why. If most UNKNOWNs are one type (tiny insets, blank frames), that tells you where to spend effort next.

The hardest cases will be tiny picture-in-picture insets and static images, and I'd expect to accept some UNKNOWN there rather than force an answer.



The deeper search turned up several findings that change my earlier advice. The biggest one is that short queries make the alignment step the bottleneck, not the image features.

## What the new sources show

**1. Short edits break the standard alignment methods.**
- A 2024 study re-cut the VCSL benchmark into 10–60 s queries, like Shorts and Reels. Segment-level detection got harder as the query got shorter, and the methods tended to miss copied regions rather than falsely flag them. That matches your 0/19 all-UNKNOWN result.
- The same study tested the five standard aligners with an artificially perfect similarity matrix. Performance still did not recover, which points at video alignment, not the visual features, as the bottleneck for short queries. [Paper](https://arxiv.org/abs/2403.18158).
- At 10 s, Temporal Network scored best of the five. Its segment-level F1 was about 54, against roughly 22 for Hough voting, 28 for DTW, 31 for dynamic programming and 34 for SPD.
- That benchmark works at about 1 frame per second, so a 10 s query gives only 10 samples. [I] Sampling denser (about 4–5 fps for the cheap descriptors) should give the aligner more evidence, but this is untested.

**2. Global features fail on exactly your hard cases.** VCSL's own analysis found that on picture-in-picture, severe crop and cam-cording examples, almost all tested feature extractors showed no recognizable copy pattern in the similarity maps. So crops, insets and split-screens need local or regional matching, not just better embeddings.

**3. The VSC winners split the frame first.** Their Frame Scenes Detection step splits scenes that are stacked in one frame into separate videos, so each has one scene per frame. Adding it lifted micro-AP from 0.858 to 0.908. [Paper](https://arxiv.org/abs/2305.12361). This is strong support for finding the panels first and treating each panel as its own video.

**4. Change-driven sampling is already studied.** A 2025 follow-up proposes selecting frames at local maxima of inter-frame differences, which was 1.4 to 5.8 times more efficient than 1 fps while staying robust to temporal attacks. [Paper](https://arxiv.org/abs/2501.11171). That supports sampling by shot and change rather than by the clock. It saves compute, so for you the guarantee should be a floor on samples per shot, not a reduction.

**5. Image-forensics "provenance filtering" is closer to your task than video copy detection.**
- The two-tier approach first finds the main "host" image behind a composite, then searches for small parts that were spliced in from other images.
- The step between the tiers is useful. After finding the best match, it computes a mask of the regions that differ between query and match, and treats those as candidate regions for other donors.
- For split-screen that becomes: register the panel that matches the source, and treat whatever is left over as the inserted panel. [I] [Paper](https://arxiv.org/abs/1706.00447).

**6. Learned pairwise matchers beat global descriptors for partial copies.** On the DISC21 image benchmark, the ICCV 2025 CopyNCE work reports 88.7% micro-AP for its matcher against 72.6% for its descriptor. [Paper](https://arxiv.org/abs/2602.17484). This is images, not video, and I did not verify the repo's license. It still backs the retrieve-then-verify design over trusting embeddings alone.

**7. Audio fingerprinting is a viable backup when your ASR alignment is missing.** Panako identifies audio even when it was sped up, time-stretched or pitch-shifted, but it is AGPL-licensed. Alternatives include audfprint, NeuralFP and echoprint. Panako also supports audio-to-audio alignment. Check the AGPL terms before using it in a product. Audio only tells you *when*, never whether the picture is source.

## Ways to resolve your problems, updated

| Problem | Ways, in the order I'd try them |
|---|---|
| **Short inserts never inspected** | Floor of samples per shot; denser sampling for alignment (4–5 fps); change-driven sampling for compute savings only |
| **Alignment fails on short queries** | Use Temporal Network-style longest-path alignment, not Hough or DTW; align whole shots rather than single frames; add the audio fingerprint as an independent prior |
| **Crop/reframe rejecting true matches** | Local features estimate the transform once per shot, then reuse it; multi-crop views of the source for retrieval; pairwise matcher as a second opinion |
| **Split-screen conflicts** | Find the panels first (the winners' Frame Scenes Detection idea); match each panel alone; use the leftover region as the inserted-panel candidate |
| **Picture-in-picture insets** | Expect low confidence. Treat the inset as its own region and allow UNKNOWN |
| **All-UNKNOWN output** | Combine evidence into one calibrated probability; report accuracy at a stated UNKNOWN rate |

## What changed in my recommendation

- **Sampling.** Denser than 1 fps for alignment, with a per-shot floor.
- **Alignment.** Temporal Network, matched per shot, replacing the Hough/DP-style choices I leaned on before.
- **Source fingerprint.** Add an audio fingerprint as a backup prior.
- **Panel handling.** Splitting panels before matching is now backed by published evidence.
- **Verifier.** Keep the local-feature verifier, and treat a learned pairwise matcher as an optional upgrade only if the verifier plateaus.

Everything else stays: retrieve across the whole source, calibrated fusion, and tracks built over time.

**Still unverified:** the licenses for CopyNCE, LoFTR and ImageBind. The alignment results above come from 1 fps benchmarks, not your footage, so run your own held-out test before trusting any of these numbers.
