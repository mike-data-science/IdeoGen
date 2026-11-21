# Visual retrieval truth bridge v1

## What this bridge does

Retrieval asks **which original video and moment contain the edited pixels**. The foundation retained 80 targets but could score none. This bridge joins their existing frozen final human decisions to pinned source identities. It runs no retrieval, decoder, model or review job.

Human labels are evaluation evidence and must not be used as detector input.

## Frozen evidence and results

| Truth level | Meaning | Queries |
|---|---|---:|
| T0_NO_TRUTH | No compatible positive source relation for this query. Includes inserted/unknown targets; does not erase their original labels. | 18 |
| T1_SOURCE_VIDEO_ONLY | Frozen human evidence confirms a source-derived component and its source identity, without a reliable source time. | 13 |
| T2_SOURCE_WINDOW_APPROXIMATE | Positive source membership plus an existing KEEP/MOVE alignment span covering the edited moment. The interval remains derived. | 27 |
| T3_SOURCE_WINDOW_VERIFIED | Explicit independent source-coordinate interval, with evidence references. | 0 |
| T4_FRAME_OR_REGION_EXACT | Frozen final human source-region decision plus explicit confirmation of the same nominated source timestamp and source identity. | 22 |

**T4 is a human-confirmed nominal frame/region mapping, not native-frame PTS, pixel equality, or a measured timestamp tolerance.** Those unrecorded details remain UNKNOWN. Crop/reframe does not become a materially transformed label. Original provenance labels are preserved by a separate relation projection; frame composition does not determine source identity.

| Eligible metric | Total | Development | Historically exposed holdout |
|---|---:|---:|---:|
| Source-video recall | 62 | 35 | 27 |
| Source-window recall | 0 | 0 | 0 |
| Nominal timestamp error | 22 | 17 | 5 |
| Target-region source recall | 22 | 17 | 5 |

The three MIXED targets qualify only for component source-video membership. They do not prove whole-region correspondence. The 13 INSERTED labels remain selected-region negative evidence, not positive source retrieval truth. They must not be counted as ordinary positive Recall@K queries. Human UNKNOWN never becomes a negative by default.

No Recall@K, retrieval quality, runtime or timestamp-error results were calculated here.

## Truth versus candidates

- **Source-video truth:** evidence says some selected content comes from this known original video.
- **Approximate window:** saved speech/audio/visual alignment suggests an interval. It can guide diagnosis, but cannot score itself.
- **Verified window:** evidence independently confirms start/end in **source coordinates**. Edited-video provenance boundaries are not source windows.
- **Exact-frame truth:** an independently checked source point for this explicit edited target. This snapshot records nominal requested times; tolerance and decoded PTS are not known.
- **Independent truth:** an additional frozen human judgment establishes the relevant fact.
- **Derived truth:** an existing computation supplies a suggested fact. It remains labeled as derived.
- **Candidate-only evidence:** a machine suggested a source/time without compatible confirmation. It cannot become truth through copying, renaming or confidence scores.

The 22 human time confirmations were made after machine evidence was revealed. They provide an additional human decision, but retain **SHARED_SIGNAL** disclosure and candidate-selection bias. They are not independently searched/exhaustively annotated source windows.

### Leakage inspector

| Flag | Meaning |
|---|---|
| SELF_REFERENTIAL | A nominated machine time lacks explicit compatible human confirmation. Using that time as its own answer is blocked. |
| SHARED_SIGNAL | Candidate-generating alignment/context also contributes evidence, or a human confirmed a nominated point. Additional human confirmation is explicit; no machine-only time metric is enabled. |
| INDEPENDENT | The inspected truth artifact is distinct and a compatible human source relation is recorded. This does not imply all metric dimensions have truth. |
| UNKNOWN | No independent positive relation can be established. |

There are **39 blocked unconfirmed candidate-time flags**, **49 shared-signal flags**, 13 independent flags and 18 unknown flags. Flags overlap: these are risk disclosures, not counts of executed leaking benchmarks. All source-window metrics remain disabled. Hash matching catches copied candidate artifacts even if their paths differ.

## Gold compatibility

Identity uses recorded full media hashes from the migration Gold manifest, verified against existing size/path metadata, rather than globally ambiguous `manual_short_01` identifiers. No videos are rehashed or decoded in this task.

| Family | Manual media present | Queries in this bridge | Evidence limit |
|---|---:|---:|---|
| Anton | 5 | 12 | Saved reverse-edit spans are derived, not independently verified visual intervals. |
| Boxer | 2 | 12 | Same; Gold/manual origin does not make machine alignments human truth. |
| Lacy | 7 | 13 | Only compatible manual03 supplies current queries. manual01/02/06/07 remain excluded by the existing unrelated-source gate. |

Lacy's compatibility gate is based on ASR/audio. Its unrelated classification is respected as an exclusion, without inventing exhaustive visual-negative truth. `KEEP`, `MOVE`, `validated_gaps`, EXACT source-match names, and empty `human_corrections` do not establish independently validated source windows.

## Reviewed reference / Double Coverage bridge

The bridge maps each reviewed reference to its frozen source hash, pre-review nominated time, optional saved alignment span, final target-region provenance and independent time-confirmation field. Cris, Bobby, Mark and Baltimore have saved KEEP/MOVE contexts; Ric has no usable alignment span. A source-like impression, full-frame split layout, or source audio match never upgrades pixel/time truth. Detailed **development-only** mappings are available in System Lab; original holdout rows expose IDs/hashes only.

## Holdout discipline

The foundation registered the exposed pilot as development data. This bridge applies the stricter original E3 source-family split: **49 development / 31 holdout**. No family crosses this split. The API does not serialize source identity, point/window, relation, level or metric eligibility for individual holdout rows. Aggregate counts are visible. The private snapshot remains evaluator-only.

This restores display isolation; it cannot undo historical E2, human-review and later diagnostic exposure. Do not advertise these 31 cases as fresh untouched generalization evidence or tune thresholds with them. A future independent source-family holdout is still needed for promotion.

## Contracts and storage

`retrieval_truth_v1.py` defines `visual_retrieval_truth_v1`, strict metric booleans, source-coordinate fields, relation, confidence scope, provenance and leakage. Every row has a stable content-derived truth ID.

- Public metadata and aggregate audit: `artifacts/visual_retrieval_truth_v1/`.
- Private full canonical rows: `data/experiments/visual_retrieval_truth_v1/truth_snapshot.json` (Git ignored).
- Original frozen reviews: `artifacts/regional_visual_provenance_v2/`; unchanged.
- Candidates/protocol: `artifacts/visual_retrieval_benchmark_v1/`; unchanged.

The public manifest pins private snapshot bytes, canonical content hash, source artifacts and bridge code. Loading fails on missing/changed inputs, code, manifest or private snapshot. Read-only permissions and exclusive creation prevent accidental overwrite; these are local integrity guards, not cryptographic access control. Preserve the ignored private directory in the Data Pack. Public Git metadata alone cannot restore the truth snapshot.

The evaluator-only bridge imports the foundation reader and frozen review verifier. Candidate/index/provider modules do not import the bridge or open truth storage. System Lab has a GET-only truth endpoint; no freeze, evaluation, inference or write API.

## Commands

From `/data/IDEOGEN`:

```bash
# Read-only audit of prerequisites and all 80 compatible frozen rows.
PYTHONPATH=pipeline .venv/bin/python scripts/freeze_visual_retrieval_truth_v1.py

# Explicit freeze: executed once after prerequisites and focused contract tests passed.
# Refuses to overwrite an existing freeze. Do not repeat as an update mechanism.
PYTHONPATH=pipeline .venv/bin/python scripts/freeze_visual_retrieval_truth_v1.py --freeze

# Recommended next command: verify the existing snapshot and every pinned input.
PYTHONPATH=pipeline .venv/bin/python scripts/freeze_visual_retrieval_truth_v1.py --verify
```

Open **System Lab → Experiments → Visual retrieval truth**:

`/#/system-lab/experiments?experiment=visual-retrieval-truth`

## Is a real ORB retrieval benchmark ready?

**Truth is sufficient for a limited source-video recall diagnostic (62 positives), and nominal-point/region diagnostics (22). It is not sufficient for precise source-window recall or a promotion-grade holdout benchmark.**

The foundation does not yet contain an executable real ORB retrieval runner, so there is no honest benchmark execution command to give. Next implement a CPU-only, independently sampled full-source-pool ORB runner that reads queries/source assets only, seals its ranked candidates, and then invokes an evaluator-only truth join. Do not use the old prior-seeded index as an unbiased global retrieval baseline.

Missing truth for window recall: source-identity/target-linked, independently confirmed **source start/end intervals**, with explicit coordinate semantics and timing tolerance. For promotion, add new untouched source families and preregister metrics/budgets before evaluation. No new review or retrieval was run here.

## Architecture inspection

Graphify identifies `audit → foundation.validate`, `audit → frozen-review.verify_snapshot` and `audit → build_truth`. Direct imports and focused tests confirm the direction: the evaluator reads candidates and frozen truth; candidate/index/provider code has no dependency on the truth bridge. Verification remains in existing `visual_provenance/local_verify.py` and the isolated verifier experiments. The new bridge performs no geometric verification and no retrieval scoring. Graphify call edges describe code relationships, not stage execution.

The original foundation still reports its original zero eligible queries because its sealed protocol was not rewritten. These new eligibility counts belong to the separate truth snapshot. A future benchmark must pin both foundation protocol hash and truth snapshot hash in its evaluation manifest.
