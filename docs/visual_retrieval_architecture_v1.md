# Visual source retrieval architecture v1

## CURRENT — repository facts

Graphify query/path and code inspection agree on a direct call:
`reverse_edit.visual_alignment.local_visual_candidates → match_features`.
The caller searches around speech/source anchors, fits ORB/affine-RANSAC for each
frame option, ranks surviving fits by inliers, then applies ambiguity/coherence rules.
This mixes **candidate search, verification and temporal acceptance**. A frame
rejected by geometry vanishes before retrieval recall can be measured.

Other existing pieces are more separable:

| Existing code | Actual responsibility | Limitation |
|---|---|---|
| `reverse_edit/discovery.py` | Source-video shortlist from audio fingerprints, transcript trigrams, speaker vectors | Not a visual frame retrieval benchmark |
| `reverse_edit/signatures.py` | Audio/visual compact signatures | A signature match is not pixel correspondence |
| `visual_provenance/fingerprint.py` | DCT64 perceptual signatures and bounded regions | Crops/transforms may break similarity |
| `visual_provenance/retrieval.py` | Versioned cached ORB/signature index, temporal candidate filter, pHash ranking | Existing sparse source samples are prior-seeded |
| `visual_provenance/local_verify.py:tentative` | Ratio/Hamming filtered ORB matches, usable as a ranking primitive | Match count can be dominated by branding |
| `local_verify.py:verify` / `reverse_edit/visual_alignment.py:match_features` | Local affine geometry and spatial/inlier gates | Local fit is not whole-region provenance |
| `reverse_edit/visual_embeddings.py` | Optional offline sparse CLIP vectors and relative semantic prompt observations | Not source-instance retrieval, FAISS indexing or independent visual proof |
| `visual_provenance/temporal.py` | Experimental interval fusion | Not a general learned sequence alignment model |
| `regional_ground_truth/*` | Review, contracts and frozen evaluation evidence | Evaluation-only; must not feed a detector |

The old E2 index samples near recorded ASR/source priors plus eight coarse source
points. It is **not an unbiased whole-video retrieval pool**. Fixed-candidate results
also isolate verification, not the ability to find an unknown time across a whole source.

Graphify helped find the call coupling. Code/artifact hashes determine what exists;
graph edges, research prose and System Lab diagrams are not execution telemetry.

System Lab's current registry already proposes SSCD/FAISS and lists ORB/RANSAC.
This task adds a separate read-only benchmark definition, not a production assignment
or a new fake execution node. Explore/Signals/Models & tools remain unchanged.

## TARGET — experimental boundaries

```text
pinned query frame + explicit region + independent mask axis
    ↓ representation provider
candidate retrieval: rank source-frame IDs by descriptor distance
    ↓
temporal candidate localization: expand/group candidate windows
    ↓
visual verification: local correspondences → unchanged geometric gates
    ↓
provenance: target-scoped evidence, partial correspondence, UNKNOWN
    ↓
abstention whenever available evidence cannot establish a result
```

- **Retrieval** belongs beside the existing `visual_provenance/retrieval.py`, behind
  the new candidate contract. It emits candidates, including later verifier failures.
- **Embeddings** belong behind `VisualEmbeddingProvider`, not inside a source matcher
  or UI route. The foundation's providers are deliberately unavailable. Existing sparse
  CLIP enrichment is not repurposed silently.
- **Indexing** consumes vectors/IDs; exact NumPy search is enough to test contracts.
  FAISS is a future search adapter, not a required dependency, encoder or verifier.
- **Temporal localization** consumes ranked candidates, not final provenance answers.
  Its contract records neighboring times, monotonicity, shot continuity and votes;
  its score is UNKNOWN until separately preregistered. No weights were invented.
- **Verification** consumes a candidate and the edited region. It returns a separate
  evidence record: VERIFIED / REJECTED / ABSTAIN / INSUFFICIENT_GEOMETRY.
- **Provenance** owns pixel/content claims and abstention. A retrieved source time,
  semantically similar frame, or RANSAC fit cannot alone establish every target pixel.

The geometric verifier stays a **second-stage correspondence check**. ORB is currently
asked to search and verify in the coupled legacy path, but its tentative matches can
be measured as retrieval separately. No large rewrite is justified or performed here.

## MIGRATION PATH

1. Preserve the existing workflow. Freeze and evaluate graphic-boundary truth separately.
2. Register independent **retrieval** truth: original source video, correct visual
   window/region, compatible timestamp precision, and explicit negative/unknown scopes.
3. Use an execution protocol derived from this foundation, with source-family/show
   leakage checks, fixed sampling, runtime budgets and metric tolerances pinned before
   runs. Current80 targets are exposed development, not fresh holdout.
4. Build one unbiased global source-frame index. Keep all hard-negative sources.
   Reuse already cached descriptors only when their sample identity/config matches;
   source-prior-seeded caches remain diagnostic rather than exhaustive retrieval evidence.
5. Run a **pure ORB tentative-match ranking** baseline; measure Recall@K/MRR before
   the unchanged verifier. Compare no-prior versus recorded-prior localization using
   the same source pool. Never replace query windows with human-confirmed source times.
6. Only after independent mask safety and baseline evidence justify it, compare one
   learned representation. SSCD is the first copy-specific **research hypothesis**;
   DINOv2 patch features address regional/crop failures; CLIP is a semantic-confusion
   comparison arm. There is no measured performance ranking yet.
7. Test FAISS against exact search only if index scale makes it useful. Add an isolated
   adapter after checkpoint/preprocessing/license/dependency checks, without promotion.
8. Consider production integration only in a separate reviewed task after retrieval,
   verified precision, negative safety, generalization and measured cost all pass.

No model is loaded, downloaded or run here. No source matcher, ORB parameter,
RANSAC gate, mask policy, review answer, Analyzer, ReferenceDNA or timeline changes.
