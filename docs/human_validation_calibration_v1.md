# Human Validation Calibration Pass v1

## Evidence and scope

The calibration snapshot contains **185 saved reviews across 12 references**:
157 canonical v1 observations and 28 older raw observations. All 12 canonical
reference queues were complete. Every stored prediction hash verifies and every
historical observation ID still resolves. Raw labels inflate caption metrics
because 23 short Cris Carter caption fragments were confirmed individually;
the canonical-only metrics below are the primary evaluation.

Authoritative reviews remain append-only in the existing Dataset registry:
`multimodal_observation_reviews_v1.jsonl`. Snapshot SHA-256:
`888cd274c77351005c3f1d30331e93ace0f3ecb676804bf738c24d85fe72bdec`.
The normalized evaluation table in `review_summary.json` includes every saved
judgment, original prediction/identity/hash, timestamps, confidence, corrections,
notes, reviewer, schema, projection and evidence lineage. Latest judgments are
used for metrics; no reviews are removed or rewritten.

## Measured quality

Precision-like correctness is **CORRECT / (CORRECT + PARTIAL + INCORRECT)**.
UNVERIFIABLE is excluded from that denominator. Partial remains distinct and
receives no fractional credit. No recall is calculated: exhaustive negative/event
ground truth does not exist. Compound beat approval does not separately validate
every motion/audio child. Unknown classifications do not become absence claims.

Canonical-only results:

| Category | Reviewed | Correct | Partial | Wrong | Cannot verify | Correctness |
|---|---:|---:|---:|---:|---:|---:|
| Layout | 32 | 13 | 8 | 11 | 0 | 40.6% |
| Captions / ownership | 18 | 7 | 7 | 3 | 1 | 41.2% |
| Headline / graphics / branding | 12 | 8 | 3 | 1 | 0 | 66.7% |
| Standalone motion | 3 | 0 | 1 | 0 | 2 | 0/1; insufficient sample |
| B-roll / inserted candidates | 31 | 15 | 10 | 6 | 0 | 48.4% |
| Source edits | 30 | 20 | 3 | 2 | 5 | 80.0% |
| Audio | 10 | 8 | 0 | 2 | 0 | 80.0% |
| Editorial beats | 21 | 17 | 1 | 0 | 3 | 94.4% |

Audio must be split further: music beds **7/7**, standalone SFX **1/3**.
The click was wrong; one whoosh was correct and one wrong. There are no reviewed
standalone impact/riser predictions supporting a precision estimate. No review
independently establishes source-vs-added audio origin. Per-label zero sample
counts have null correctness, not a zero detector score. Caption presence,
placement, identity, timing and font were not separately labeled: an aggregate
verdict cannot validate each property independently. `modality_metrics.json`
reports all-history and canonical-only populations separately.

## Error analysis and timing

`error_patterns.json` links each repeated pattern to affected references/review IDs.
The repeated failures concern:

- Geometric split envelopes starting early/ending late, and missed structure
  changes inside broad FULL_FRAME regions.
- Five visual candidates explicitly corrected to source-native footage: three
  Bobby Green intervals and two Mark Sanchez intervals.
- Caption fragments with incomplete extent or wrong ownership/position; sparse
  cached geometry does not reliably represent the visible centered caption lane.
- Headline purpose: source/sponsor text can look like a prominent headline.
  Similar geometry also received a CORRECT label, so a global relabel is unsafe.
- Two standalone SFX false positives with too little class evidence to tune a
  detector threshold safely.
- Source edits reviewed as pixel provenance rather than narrative selection.
  Treat the saved dispute as ground truth for eligibility; do not silently repair
  the human label or change KEEP/REMOVE/MOVE meaning.

Boundary corrections are **corrected minus predicted** (positive start = original
started early). Layout has five corrections across two references; median start
+700ms and median end -140ms, but mean absolute boundary error is 7504.8ms because
several corrections replace broad state envelopes. Inserted visuals have eight
corrections across two references, median end +742ms with mixed shorten/extend
cases. Caption extent changes are frequently tens of seconds and represent a
missing track/system, not detector latency. No universal timing shift is accepted.
No REMOVE join has a corrected timestamp in this set, so source-join timing bias is unavailable. See the individual examples in `boundary_analysis.json`; these corrections are
not automatically generalized to other references.

## Canonical v1.1 architecture

The immutable v1 compiler remains in
`reverse_edit/canonical_editing_timeline_v1.py`. Its optional calibrated path calls
`human_timeline_calibration_v1.apply_calibration` above the original timeline.
The helper is pure and deterministic and uses no media decode/model/LLM/ASR.
Layout, provenance, role, motion, audio, captions and narrative operations remain
independent dimensions.

### General changes accepted

1. **Sparse deep-bottom text ownership guard.** A one-box text track centered
   below 90% of the canvas without lexical speech support does not establish an
   editor-caption system. Hold its ownership unknown. Explicit human caption
   placement corrections take precedence locally. This addresses repeated
   deep-bottom errors in the reviewed Ric Flair and Boxer evidence; it does not
   invent a centered bbox or prove broadcast text ownership. Regression risk:
   sparse real captions can be held for review rather than automatically learned.
2. **Cross-projection source-fact dispute gate.** A PARTIAL/WRONG/UNVERIFIABLE
   source operation cannot reappear as a trusted learning fact via an older raw
   or fused projection with the same type, edit boundaries and source span.
   Conflicts stay held for explicit adjudication. Matching and source operation
   semantics are unchanged.

Existing sustained-split, source-native/B-roll, internal-cut, music/SFX and
KEEP-with-visual-overrides invariants are retained and regression-tested. Human
reviews do not justify changing these globally in this pass.

### Reference-specific human constraints

These are recorded as HUMAN_CONSTRAINT, not new detector heuristics:

- Apply explicit, recognized layout labels and corrected ranges. Discarded tails
  and conflicting constraints remain UNKNOWN. A generic “split” correction does
  not supply panel orientation or geometry; a split still requires panel structure.
- Apply explicit caption position/range corrections only to that reference.
  Compatible human-corrected extents may identify one caption system despite
  conflicting cached OCR boxes. Cached observed/bridged intervals are retained;
  extended unseen intervals remain UNKNOWN. Corrected geometry/font is unknown.
- Explicit “original source” / “source video” corrections remove five false
  candidates from the B-roll queue. They remain human visual-identity regions in
  the canonical timeline, with HUMAN_CORRECTION provenance. They do not create a
  verified source match, an exact pair, or a new learning tier.
- Narrative source type, source span, edit range and verification are unchanged.
  Visual override references corrected to source-native are removed from the
  candidate overlay list, separately from narrative selection.

Free-text corrections with uncertain semantics are preserved verbatim and remain
human-only. No heuristic parses a note into a new source selection, music origin,
B-roll boundary, model threshold or CREATE instruction. Wrong audio predictions
remain rejected history; no automatic SFX subtype replacement is guessed.

Derived observations clear numeric detector confidence and retain
`original_detector_confidence`, original event identity and review IDs. PARTIAL
is not silently converted to CORRECT. Original reviews remain attached to their
original immutable predictions.

## Queue, API and persistence

The canonical queue changes **157 → 153**. There are **125 unchanged observation
identities** and **28 changed/new observations** needing independent confirmation.
No after-calibration precision gain is claimed: replay of training corrections is
not held-out validation.

| Reference | Before | After | Notes |
|---|---:|---:|---|
| Cris Carter, Top Trends | 4 | 4 | One caption system retained; disputed headline purpose stays human-only |
| Baltimore Ravens | 23 | 23 | Explicit layout correction; source-story disputes held |
| Bobby Green / Arman | 29 | 30 | Three source-native candidates removed; corrected layout creates meaningful boundaries/unknown tails |
| Mark Sanchez | 10 | 8 | Two source-native candidates removed; missing centered-caption detector evidence remains unresolved |
| Ric Flair / Wilt | 26 | 24 | Three corrected caption fragments → one system; geometry/long unseen gaps remain unknown |
| Boxer | 12 | 11 | Three caption candidates → one style plus ownership-unknown text |

Other references and their complete before/after states appear in
`before_after_queue.json` and `regression_cases.json`.

`projection=regions` now returns `review_projection_v7` / canonical v1.1.
`projection=regions_v6` retains the completed original 157-item canonical review
set. Raw, regions_v1/v2/v5 remain available. Unchanged prediction hashes keep
existing IDs/reviews. Changed rows use `canonical_v1_1:` identities and show a
small explanation that original feedback is preserved and the revision is not
automatically confirmed. No review is submitted automatically.

Twelve derived timelines are stored through the existing content-addressed
media-knowledge registry with version `canonical_editing_timeline_v1.1`. Back up
that registry and objects through the established portability workflow.
`artifacts/human_validation_calibration_v1/` contains regenerable evaluation
reports and lineage, not replacement authoritative labels.

## Reproduce and validation

```bash
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_human_validation_calibration_v1.py
```

This operates only on the 12 frozen references and saved reviews. It appends new
versioned derived timeline objects; no source, collection, review, matching,
Analyzer, download, or Editor Brain records are changed. Hash checks cover all
original registry JSONLs except additive derived-object/local-cache indexes.
Collection documents are checked read-only before/after. Every saved observation
ID/hash resolves after calibration.

Measured projection time: **25–197ms/reference** on this VM; exact individual
and repeated-read timings are in `runtime.json`. ASR, expensive vision model and
LLM calls are zero. Focused tests cover every accepted rule plus inherited split,
B-roll/source, caption, audio, operation and immutable-review invariants. Browser
validation checks archived review completeness, revised caption consolidation,
no automatic confirmation/submission, video loading and mobile overflow. The
production build retains the existing bundle-size advisory.

## Final decision

**A. Improved:** canonical caption ownership/identity, explicit caption placement
and layout constraints, human-corrected source-native candidate handling, and
cross-projection source-fact eligibility. These are representation/safety gains,
not independently measured gains in detector precision.

**B. Still weak:** general layout boundaries/content structure, missing centered
caption geometry, inserted-visual provenance outside explicit human correction,
and standalone motion/SFX subtype reliability. Audio origin remains unknown.

**C. Safe rules:** the two conservative general guards above and explicit local
human constraints with immutable review lineage.

**D. Human-only:** free-text headline/source explanations, unresolved panel roles,
missing geometry, individual B-roll refinements without continuity evidence,
single motion direction changes, and alleged added audio without source comparison.

**E. Editing DNA readiness: NO.** The low layout/caption correctness and unresolved
spatial evidence make broad reproducible style learning premature.

**F. Later input contract:** confirmed unchanged observations, independently
confirmed corrected tracks with field-level UNKNOWN preserved, compatible verified
source facts, and immutable baseline/media/review hashes. Do not consume every
field of an approved aggregate as automatically verified.

**G. One remaining task:** a bounded visual-evidence repair and independent
revalidation pass for the reviewed layout/caption continuity failures. Do not
rerun the full collection. Editing DNA was not started.
