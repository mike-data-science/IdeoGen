# Visual source retrieval benchmark foundation v1

**Benchmark foundation ready. No retrieval benchmark executed.**

Open **System Lab → Experiments → Visual source retrieval benchmark**:
`/#/system-lab/experiments?experiment=visual-retrieval`.

## What exists now

- Versioned retrieval candidate contract and JSON Schema.
- Separate verification and temporal-localization contracts.
- Seven method descriptors, three deliberately unavailable embedding providers.
- A deterministic exact NumPy index over supplied vectors, exercised on synthetic
  test vectors only. No real embeddings/index are built in this task.
- Frozen query, candidate-pool, sampling, mask-axis, metric and decision definitions.
- Read-only UI showing real pinned stills, query regions and **NOT RUN** candidate slots.

### Canonical candidate

`pipeline/ideogen_pipeline/visual_provenance/visual_source_retrieval_candidate_v1.schema.json`
uses schema version `visual_source_retrieval_candidate_v1`.

A candidate records query/frame/time/region/mask/representation; source/frame/time/window;
method and representation versions; explicit distance/similarity metric and direction;
rank; source family/duration; artifact/config/code/model provenance; and
`preverification_status=NOT_VERIFIED`.

Null version/duration/family/score means UNKNOWN. Bboxes are normalized `[x,y,width,height]`.
Timestamps are integer milliseconds; windows are half-open `[start,end)` and contain
the candidate timestamp. Geometry, inlier counts, confidence and final provenance do
not belong in the retrieval score. Candidate identity can be `digest(validated_candidate)`;
a separate verification record references that identity.

Allowed raw retrieval metrics include tentative ratio-test match count, Hamming/pHash
distance, cosine, inner product, squared L2 and a separately specified hybrid rank.
A RANSAC inlier count cannot pass as retrieval score. A VERIFIED record needs saved
evidence, not merely a large similarity score. VERIFIED still does not mean that all
pixels in the selected region are source-derived.

Query classes: full frame, top/bottom/left/right, custom normalized region, shot
keyframe, temporal window. Only existing frozen frame/region targets are instantiated
now. Shot/temporal queries are future types; no synthetic scene boundaries are generated.
A temporal query will reference its explicit window in the query manifest; per-frame
retrieval candidates remain independently traceable.

## Dataset compatibility and honest limits

The foundation retains **all80** old blind-manifest targets, including the five that
had no fixed candidate. It references **28 existing full-frame JPEGs** and **10 existing
source assets** (six recorded candidate sources plus four external pool-only videos).
No videos, JPEGs or caches are copied, decoded or overwritten.

Potential source material includes Double Coverage, Anton, Boxer, Lacy and external
source footage. All source files are present; seven durations are recorded, three
remain UNKNOWN. Large media hashes are inherited recorded identities, not newly verified
full-file checksums. Cached preview bytes are checked against their actual SHA-256.

| Compatibility class | Meaning | Potential metric |
|---|---|---|
| EXACT_SOURCE_AVAILABLE | Frozen independent region/source/time correspondence | Video, window, timestamp, regional recall |
| SOURCE_WINDOW_AVAILABLE | Frozen independent region/source interval | Video/window/regional recall; no fake exact-time truth |
| SOURCE_VIDEO_ONLY | Source/candidate asset available; time/region truth absent | Video recall only after independent source relation is frozen |
| UNRELATED_SOURCE | Independently frozen negative relation for the relevant scope | Negative/false-candidate analysis |
| NO_GROUND_TRUTH | No compatible relation | Exclude from quality denominators |

The79 source-associated entries are provisionally SOURCE_VIDEO_ONLY, with
`truth_frozen=false` and `retrieval_truth_joined=false`: **recorded candidates are not
independent source truth**. Ric Flair's unbound entry is NO_GROUND_TRUTH. The four old
long-source comparison controls are retained as exposed development; their proposed
“unrelated” name is not converted into negative truth.

**Zero queries are metric-eligible in this foundation.** The existing80-item provenance
snapshot is frozen, but its answers were not opened or joined here. Provenance classes
and a source candidate do not automatically establish the true visual source timestamp.
The incomplete49-item graphic-boundary ledger is never read. Its truth must be frozen
and independently evaluated before using any human boundary diagnostically.

All80 are historically exposed **development**. There are no scored holdout queries
and no newly labeled controls. Four external videos are pool-only assets, not four
validated holdout query families. Same-show/speaker overlap remains explicit. Future
splitting must use connected source/media families and audit creator/show overlap;
shared episodes such as Mark/Baltimore cannot leak across calibration and holdout.

## Masking is an independent axis

NONE, CURRENT, ERODED, EXPANDED, HUMAN_TRUTH_MASK.

The first four refer to already frozen policies, never new erosion or halo tuning.
No compatible per-query masks are registered in this foundation: overlay is UNKNOWN,
not an invented empty/perfect mask. No hidden graphic-review machine prediction is
revealed through this page. HUMAN_TRUTH_MASK is **oracle diagnostic only**, requires
explicit oracle provenance, and can never be a production candidate. Its UI option
is disabled here. Do not use oracle answers to create a normal retrieval index.

## Sampling and candidate pool

Four deterministic interfaces/configs exist:

- Uniform requested timestamps:1,000ms step, at most10,000 frames per source.
- Shot keyframes: consume a pre-existing hash-pinned boundary artifact; no shot detector.
- Scene boundaries: same requirement; not synonymously presented as recorded shots.
- Adaptive prior neighborhoods: ±500ms/center from hash-pinned **pre-review** source
  priors; never corrected human timestamps. This is a localization/search-cost arm,
  not permission to remove global hard-negative sources.

Only timestamp configuration is implemented, not media extraction. Missing source
length, boundary artifact or required prior means unsupported/UNKNOWN, not a fallback
that silently changes sample density. A budget overflow fails, without hidden truncation.

All10 source IDs remain in the pool. Same creator/studio/background/speaker/episode/
camera/captions/crop/palette are hard-negative strata to establish independently.
Current entries are **distractor hypotheses**, not auto-labeled negatives; B-roll may
share footage across videos. Other timestamps from the same source remain candidates.
Do not filter candidates using known human-positive windows. Original prior-seeded79-frame
caches are not an unbiased whole-video retrieval benchmark.

## Method status

| Method | Repository-backed status | Foundation availability |
|---|---|---|
| ORB local retrieval | Tentative local matching/index primitives implemented | New pure retrieval benchmark adapter pending |
| SSCD | Research only | Unavailable; no weights loaded |
| DINOv2 | Research only | Unavailable; no weights loaded |
| CLIP | Sparse semantic observations/embeddings implemented elsewhere | Source retrieval adapter unavailable |
| Hybrid embeddings | Research only | Unavailable |
| Embedding + ORB | Future composition descriptor | Not implemented |
| Embedding + RANSAC | Future composition; needs local correspondences first | Not implemented |
| FAISS | Research/index adapter candidate | No hard dependency or real index |

All are **NOT BENCHMARKED under this protocol**. UI qualitative strengths/weaknesses
are research expectations, not scores. `VisualEmbeddingProvider` exposes embed_frame,
embed_batch, model_info and preprocess_info; SSCDProvider/DINOv2Provider/CLIPProvider
raise UnavailableEmbeddingError even for empty batches. No model-library imports,
downloads or GPU code are needed. Preprocessing/revision/dimension stays UNKNOWN until
pinned in a future adapter task.

`NumpyVisualRetrievalIndex` implements build_index/add/query/save/load/metadata over
caller-supplied finite nonzero vectors. It normalizes cosine vectors, sorts ties by
frame ID, writes exclusively, hashes bytes/metadata, and makes saved/loaded indexes
immutable. This is exact test infrastructure, not a claimed encoder or FAISS benchmark.

## Future metrics

Definitions are pinned in retrieval_protocol_v1.json; **results are null**:

- Recall@1/5/10 and MRR, with misses kept in positive denominators. Relevance uses
  independent source windows; source-video recall is reported separately.
- Source-window recall and region-source recall require region/time-compatible truth.
- Median/p90 timestamp error only for correct source IDs with exact frozen time truth;
  report the known count and retrieval misses separately. Requested seek timestamps
  are not magically exact decoded PTS.
- Candidate count before verification, verification success per attempted candidate,
  wrong-source candidate rate under complete negative/relevance truth, abstention.
- Cold/warm runtime per query, encoder/search/localization/verifier timings, index
  bytes and observed memory. Missing telemetry is UNKNOWN.

An execution protocol must pin window tolerance, exact-time convention, frame density,
truth join eligibility, source-group split, targets and resource budgets **before runs**.
No precision or false-candidate rate is computed from unlabeled distractors.

## Decision rules and protocol sealing

Decisions can be ORB_BASELINE_SUFFICIENT, EMBEDDING_RETRIEVAL_JUSTIFIED,
HYBRID_RETRIEVAL_JUSTIFIED, MASKING_NOT_USEFUL, MASKING_USEFUL or INSUFFICIENT_EVIDENCE.

No execution/frozen truth → INSUFFICIENT_EVIDENCE. Recall alone is never sufficient.
A research recommendation needs verified protocol/truth, at least two independently
eligible heldout source families, per-family retrieval benefit, noninferior verified
precision, zero observed false-source claims with an adequate negative denominator,
and measured runtime feasibility under a preregistered budget. Mask usefulness is an
independent safe paired comparison, not a reason to accept false source matches.
No decision replaces production. Current resource/sufficiency targets are UNKNOWN;
this foundation cannot authorize promotion or claim ORB is already sufficient.

The canonical protocol-body SHA-256 excludes its own hash field. Every bundle/input/core
contract hash is verified; files are exclusively written/read-only. Changed bytes or
bodies fail validation. The first task-internal draft is preserved under protocol_history/;
revision2 explicitly supersedes it to reject geometry scores before any execution or
truth access. A future amendment gets a new version/seal; do not hand-edit a frozen file.

## Research mapped to actual code

All seven named research files were scanned for relevant passages, with source hashes,
line numbers, excerpts and actual implementation references in research_inventory.json.
There are36 idea/source mappings, including an explicit rejected policy inference.
No literature speed/license/accuracy claim was externally verified or adopted here.

- ORB/RANSAC and pHash exist. Saved calls to “replace ORB” do not erase useful strict
  geometry evidence or justify a wholesale replacement.
- CLIP semantic enrichment exists; it has not demonstrated source-instance retrieval.
- SSCD, DINOv2, FAISS and regional learned retrieval remain research-only slots.
- Current anchor/coherence logic partially covers temporal matching, not general sequence
  localization. Future temporal scoring has no invented weights.
- A retrieval miss, even over an exhaustive weak index, is **not proof of INSERTED**.

## Validate now; execute nothing

```bash
cd /data/IDEOGEN
PYTHONPATH=pipeline .venv/bin/python scripts/prepare_visual_retrieval_benchmark_v1.py --validate
```

A fresh experimental definition can be prepared with `--prepare --output <NEW_DIRECTORY>`.
Preparation reads frozen candidate metadata and cached images, not review ledgers or
human answer snapshots. It refuses to overwrite a sealed protocol. The current image
references expect this repository/data layout on restore; preserve the28 pinned JPEGs
in the Data Pack. There is no image-decoding fallback in the API.

**First future experiment:** pure ORB tentative-count retrieval over a fixed global
source pool, scored before the unchanged verifier; compare no-prior and recorded-prior
localization with the same hard-negative pool. Existing exposed80 labels are development
only. Freeze compatible visual window truth and register genuinely source-grouped holdout
queries/budgets before calling it an independent benchmark. Only then consider SSCD as
the first learned instance-retrieval hypothesis, with DINOv2/CLIP comparison designs.

No real retrieval execution command exists yet, intentionally. Implementing the bounded
CPU baseline runner after truth/splits are ready is the next task, not a fake Run button.
