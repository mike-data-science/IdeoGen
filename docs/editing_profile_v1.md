# EditingProfile v1

## Safe input

This is a deterministic, observational aggregation over
ValidatedReferenceDNAViewV1. It does not modify CREATE, Retention Planner,
selection, presentation or matching. Existing reference approval/professional
provenance stays authoritative and is never granted by a detector or profile.

Four populations remain separate: DoubleCoverage, Anton, Boxer and Lacy. Labels
are reference- and baseline-specific; probable sources/creators are not merged.
The initial DoubleCoverage profile has9 frozen references but0 reviewed videos,
so it is INSUFFICIENT_EVIDENCE. One verified Ravens removal is a story-specific
source fact, not a general instruction to cut context.

## Contract

EditingProfileV1 (Double Coverage specialization
`doublecoverage_editing_profile_v1`):

- population, status, frozen reference_count;
- references_reviewed, validated_observations;
- sections: HOOK, PACING, CAPTIONS, MOTION, BROLL, LAYOUT, AUDIO, SOURCE_EDIT;
- rules with field, value, classification, sample_count, support_count,
  contradiction_count, confidence, supporting/contradicting reference_ids, basis;
- qualified_metrics, reviewed clip duration, explicit unknown_fields and scope.

Each reference contributes at most one support vote per categorical value,
regardless of how many caption/frame samples it contains. The denominator is
references with confirmed evidence for that field, not every downloaded clip.
Known alternate observed labels count as contradictions; missing labels never do.
A clip can demonstrate multiple contextual modes; observation count is not a
vote that one mode dominates its entire duration.

Classification rules:

| Classification | Conservative minimum |
|---|---|
| CONSISTENT_PATTERN | >=5 informative references, >=90% support, no contradiction |
| COMMON_PATTERN | >=3 support, >=60% of informative references |
| CONTEXTUAL_PATTERN | >=2 support, without sufficient consistent/common support |
| STORY_SPECIFIC | One informative reference |
| CONTRADICTED | >=2 support and >=2 contradictory references |
| INSUFFICIENT_EVIDENCE | Other sparse/unsupported cases |

Contradiction takes precedence over common/consistent classification. Confidence
is HIGH/MEDIUM/LOW evidence strength, not a calibrated probability. Every rule
links to supporting references and retains denominator/basis. No universal editing
policy is learned from a single professional short or generated clip.

## Metrics and missing evidence

Caption zone/lines/behavior, motion types, B-roll modes, observed music/SFX, layout
families and source operations are aggregated only when supported. Original hook
intent, payoff preservation, emphasis, music added vs preserved and negative
absence of effects stay unknown without appropriate reviewed evidence.

Rate/ratio summaries require all predictions of the modality in a reference to
be CORRECT, plus a recorded metric, and at least3 qualified references. They are
medians, not arbitrary averages across editors. They still describe detected and
confirmed observations, not recall-complete ground truth. A few clicked positive
captions cannot establish whole-reference caption cadence. Clip duration uses
references with human-confirmed observations, not unreviewed videos.

## CrossReferencePatternsV1

Records field/value, contributing populations/reference IDs, classification and
`universal_rule:false`. Supported across datasets requires common/consistent
within at least2 independent populations. Single-population evidence stays
story-specific; sparse agreement across single Gold examples stays UNKNOWN.
Gold examples are regression data, not creator campaigns or one synthetic editor.

## EditingProfileInstructionV1 — bridge only

A renderer/planner-neutral list of field/value preferences, supporting refs,
sample count, classification and confidence. Kinds:
HARD_FACT / PREFERENCE / OPTIONAL_STYLE / UNKNOWN. v1 emits PREFERENCE only for
common/consistent categorical presentation observations; source decision patterns
and insufficient/contradicted/story-specific rules remain UNKNOWN. It emits no
renderer commands and `execution_enabled:false`.

HARD_FACT and OPTIONAL_STYLE are reserved vocabulary, not fabricated policy.
No timestamp, KEEP/REMOVE/MOVE command, target B-roll quota or motion command is
injected into CREATE. Even strong source-removal evidence for one story is not a
future automatic deletion policy.

## Persistence and UI

Append-only `editing_profiles_v1.jsonl` stores snapshot IDs, population, CAS
artifact ref, baseline IDs and the exact review IDs used. An explicit review POST
persists a new snapshot if its evidence changed. GET recomputes a read-only current
projection; Refresh reviews updates the Learning display without editing labels.
Old profile versions remain inspectable through their immutable artifact refs.

Video Intelligence → Learning shows reviewed/validated counts and the eight
sections. Every rule links to the frozen reference review workspace. The queue
includes all12 references and modality groups, with no raw JSON normal view.
Insights from unreviewed Analyzer outputs remain separate from validated learning.

## First real profile and next step

Current real profile:0 reviewed Double Coverage videos,0 validated observations;
no repeatable caption/motion/B-roll/audio preferences. Cross-reference removed-span
facts exist, but do not establish universal professional grammar. Detector precision
is unmeasured, not0%. No claimed false-positive cause is available yet.

Next: a human reviews Motion/B-roll/Text/Music/SFX/Layout/source operations in the
nine frozen Double Coverage references, including ambiguous cases. Then refresh
reports, inspect confidence buckets/contradictions and expand only weakly covered
modalities. Negative/missed-event annotation is required before recall or verified
absence claims. CREATE integration remains a separate task after evidence review.
