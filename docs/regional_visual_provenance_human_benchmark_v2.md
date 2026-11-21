# Regional visual provenance: human benchmark v2

## What you labeled

Mike completed **80/80 target-region items**. The append-only ledger has **243
revisions**, not 243 separate examples. The completed snapshot has 80 unique item
IDs with no omissions: 41 EXACT_SOURCE, 18 TRANSFORMED_SOURCE, 13 INSERTED,
3 MIXED_SOURCE_AND_INSERT and 5 UNKNOWN. Confidence is HIGH for 76, MEDIUM for 2
and LOW for 2. All final decisions followed a separately saved blind decision and
explicit machine-evidence reveal. These are **machine-assisted final human labels**,
not 80 independent blind source-localization judgments.

The targets were 28 whole frames, 22 top halves, 22 bottom halves, 4 left halves and
4 right halves. Those are **80 questions about 28 moments in six source families**.
Top/bottom/left/right targets intentionally test regional attribution; they do not
assert that every video actually has multiple panels.

For Bobby at 10 seconds, the answers are coherent across scopes:

```text
whole frame: MIXED       composition: SPLIT_SCREEN, editor-created
       top: EXACT_SOURCE
    bottom: INSERTED
left/right: MIXED        each half intersects both panels
```

All raw blind/final decisions, confidence, notes, target boxes, source timestamps,
reviewer/timestamps and revision IDs are preserved. No notes or interval boundaries
were entered. The frozen copy is read-only and hash-checked. **Human labels are
evaluation evidence and must not be used as detector input.**

## Four separate questions

| Question | Meaning | This benchmark |
|---|---|---|
| Provenance | Does this selected region contain source footage, transformed footage, an insert, a mixture, or insufficient evidence? | Explicit target/bbox and raw final label |
| Composition | Is the whole canvas full-frame, split, PiP, overlay, other or unknown? | Full-frame judgment even when reviewing a top/bottom target |
| Source matching | Which source and approximate time might correspond? | ASR/audio prior and saved retrieval candidates; not pixel proof |
| Regional attribution | Which part of the selected image actually corresponds spatially? | Local matches/inliers are evidence, not proof about unexplained pixels |

Ordinary crop/resize/reframe is allowed within v2 EXACT_SOURCE. E2 instead emits
TRANSFORMED_SOURCE when its affine verifier accepts a match. We preserve both raw
labels and report strict agreement separately from coarse source correspondence.
No label rename is presented as a detector improvement.

## Freeze and safety

Authoritative output: `artifacts/regional_visual_provenance_v2/`.

- `human_ground_truth_v1.json`: 80 raw latest completed reviews plus a separately
  identified field-only normalized view. Blind answers remain in the raw rows.
- `human_ground_truth_manifest.json`: hashes, source paths, reviewer/time range,
  Git HEAD, benchmark identity and verified image hashes.
- `frozen_sources/reviews.jsonl`: all 243 original ledger revisions, byte-for-byte.
- Frozen candidate/split/E2 artifacts and machine contexts support repeatable scoring.

The current candidate manifest still says REVIEWS_PENDING. It is retained verbatim;
completion comes from the ledger, not that stale descriptive field. The pre-review
migration audit pins exactly the same candidate manifest SHA-256. E2 hashes match
those frozen in each item before these reviews. No machine processing was rerun.

All 131 query/neighbor images were hash-verified. Existing source-pair examples are
referenced, not regenerated. No new video decoding/model calls were made. The active
review ledger, prior reset backups, other reviews and old experiment artifacts remain
unchanged. A local snapshot is not an off-VM backup: the previous migration capture
predates these completed labels and must be refreshed before transfer/shutdown.

## Current machine evidence

Only **40/80 targets** have saved E2 predictions. The other 40 are **NOT_RECORDED**,
not UNKNOWN and not detector failures. All 40 comparable targets have HIGH human
confidence; the MEDIUM/LOW subsets have no saved E2 provenance predictions.

The pure source/insert subset contains 26 source targets and 10 inserts. Three mixed
and one human-UNKNOWN target are reported separately. The following is **coarse
source correspondence**, not strict exact-vs-transformed classification:

| Saved method | Source precision | Source recall | False source on inserts | Abstention |
|---|---:|---:|---:|---:|
| Prior + pHash | unavailable, 0 claims | 0/26 | 0/10 | 40/40 |
| No-prior pHash | unavailable, 0 claims | 0/26 | 0/10 | 40/40 |
| Prior + tentative ORB | 12/16, 75.0% | 12/26, 46.2% | 4/10 | 24/40 |
| No-prior tentative ORB | 22/27, 81.5% | 22/26, 84.6% | 5/10 | 10/40 |
| Prior + ORB/RANSAC | 3/3 | 3/26, 11.5% | 0/10 | 37/40 |
| No-prior ORB/RANSAC | 3/3 | 3/26, 11.5% | 0/10 | 37/40 |
| Timing prior only | unavailable, 0 claims | 0/26 | 0/10 | 40/40 |

Tentative ORB's PROBABLE_SOURCE is not one of the human v2 classes and is not proof.
Its no-prior version additionally overclaims three mixed targets. RANSAC rejects those
claims and the labeled inserts, but recovers little source correspondence. Three
acceptances and ten correlated negative regions cannot establish production safety.
No method emits INSERTED here, so inserted precision is **unavailable**, not 100%.
The index is bounded and was seeded by existing ASR priors plus coarse source samples.
The no-prior ablation removes query filtering, not the prior-assisted index construction;
it is not an exhaustive whole-source retrieval benchmark.

Strict exact-label agreement for the primary RANSAC method is 2/40 including UNKNOWN,
or 1/39 on known labels. Two accepted source matches differ only in the old transform
label semantics; the remaining deficit is predominantly abstention. Do not summarize
this as a single accuracy number. Confusion matrices, per-class P/R/F1, target/asset,
confidence, composition and source-split breakdowns are saved separately. Macro F1 is
not reported because rare classes and repeated panels do not support a robust average.

## UNKNOWN and confidence

UNKNOWN is a valid safety answer. Of 37 primary abstentions, 14 avoid an unsupported
claim on an insert, mixed target or human-unknown case; the other 23 are source-labeled
targets not recovered. The first group is not counted as correctly detecting inserts.
The second group is a coverage gap, not permission to weaken a gate.

Confidence applies to provenance only; composition has no separately recorded confidence. Its confidence-group breakdown therefore groups by provenance confidence, not composition certainty.

No saved E2 event has a numerical provenance probability. The requested probability
buckets therefore contain no observations. **Calibration is not measurable.** ORB
match counts, pHash similarity, RANSAC inlier fraction and ASR/alignment coverage must
not be relabeled as probabilities. Correct/wrong *confident* prediction rates are
unavailable; raw source claims and false claims are still measured above.

## Composition and source-native layout

Human composition is FULL_FRAME for 75 rows and SPLIT_SCREEN for 5. All five split
answers describe **one** Bobby moment, marked editor-created. There are **zero confirmed source-native split moments**; PiP/overlay/other are also not covered by this set.

Pre-E3 canonical composition context is available for 76 rows: 36 agree and 40 are
UNKNOWN. Deduplicating panels leaves 24 comparable moments: 10 agree, 14 abstain;
4 other moments have no context. Non-UNKNOWN context agrees on the ten moments where
it speaks. This may include **older human calibration**, so it is not independent raw
layout-detector accuracy.

There is no independent E2 source-native-composition prediction. A legacy no-prior
ORB summary calls Bobby's editor-created split SOURCE_NATIVE_LAYOUT because both
panels had tentative source matches. That implication is invalid and is exposed as a
legacy diagnostic, never accepted as source-native proof in this benchmark.

The human source-native answer is YES on 40 rows, NO on 39 and UNKNOWN on one. Three
Gold moments have conflicting full-frame source-native answers across regional
questions: Anton 3s, Anton 15s, Lacy 3s. Their nine answers remain intact and flagged;
no adjudication/relabeling is performed. In addition, an EXACT_SOURCE Bobby example
contains an added caption absent from its saved source preview. No mask records
whether the reviewer excluded text overlays from “pixels/content.” Do not interpret
these labels as a pixel-purity segmentation benchmark.

## Which level is failing?

1. **Candidate coverage:** ten source-labeled abstentions had an empty candidate set.
   The prior branch returns no candidates when no source-time anchor exists. No-prior
   ORB finds more tentative matches but also more false claims; no-prior RANSAC still
   accepts the same three. A fallback alone is not a demonstrated final recall fix.
2. **Geometric verification:** twelve source abstentions collapse multiple internal
   feature/fit failure reasons. Nine abstentions have explicitly human-confirmed
   candidate times. Replacing retrieval alone is not the evident remedy for those nine.
3. **Gate rejection:** Bobby's 77.25s canvas has 42/75 inliers = 0.56, below the frozen
   0.60 fraction. Do not add an individual exception or lower that threshold here.
4. **Regional support:** three mixed-target tentative source claims show why partial
   correspondence cannot explain the whole region. An inlier bbox is not a mask/IoU.
5. **Timing:** 22/80 source times were confirmed; 58 remain unknown, none corrected or
   rejected. Eleven comparable E2 times match the saved prior candidate (0ms recorded
   deviation), but this is conditional machine-assisted verification, not independent
   retrieval recall across the dataset. No temporal boundary accuracy is measurable.
6. **Taxonomy:** exact-vs-transformed mismatch, source-native conflicts and unspecified
   overlay exclusions limit broader conclusions. Preserve raw truth and these limits.

Nine labeled insert targets still have valid ASR/audio source alignment. Sound can
continue while the picture changes. The timing prior is useful without proving pixels.

## Next experiment — no production promotion

**PROCEED WITH CAUTION:** run a **fixed-candidate crop-aware regional ORB verification
ablation**, recording precise rejection stages and actual matched support. Keep
candidate lists identical across baseline/candidate and freeze all acceptance gates.
Use a bounded set of normalized source views, not per-example handpicked crops.
Never pass human labels, confidence or confirmed timestamps into the worker.

The current split is 49 calibration / 31 confirmation items by source family; only
19 confirmation items have E2 predictions, all Bobby. All labels were inspected in
this audit, so this is a **retrospective pilot**, not fresh independent validation.
A later unseen-family set is required before production promotion. No new labels or
models are collected here. Exact gates, cost budgets and exclusions are in
`next_experiment_plan.json`; they are proposals, not measured performance.

SSCD regional retrieval is a later third candidate, not installed/executed. FAISS is
index infrastructure, not a verifier, and is not justified solely by a small candidate
set. Saved research is crosswalked against actual code in `research_crosswalk.md`.

## System Lab and repeatability

`system_lab_projection.json` prepares 80 human-vs-machine rows with target/neighbor
hashes and all saved methods. `system_lab_artifact_index.json` connects metrics,
confusion, confidence and failures to existing real edited/source pairs when saved.
Retrieval → geometry → provenance is separate from parallel composition context.
No execution/write endpoint or frontend redesign was added; the current UI is unchanged.

```bash
PYTHONPATH=pipeline .venv/bin/python -m ideogen_pipeline.regional_ground_truth.benchmark_v2
PYTHONPATH=pipeline .venv/bin/python -m pytest \
  pipeline/tests/test_provenance_human_benchmark_v2.py \
  pipeline/tests/test_regional_provenance_contract_v2.py \
  pipeline/tests/test_regional_visual_ground_truth_v1.py -q
```

Repeated evaluation validates frozen hashes and refuses to overwrite different
outputs. A regression test denies reads outside the frozen output directory during
reproduction. Current production inference, source matching, ReferenceDNA, canonical
timeline, reviews and rendering are untouched. No model improvement is claimed.
