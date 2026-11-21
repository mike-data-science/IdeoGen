# Temporal Coherence + Source-aware Visual Identity v2

## Scope and integration

A correction layer over frozen Analyzer Multimodal v2. Existing v1 fusion remains replayable. No ASR, diarization, source matching, download, model or renderer changes. Only five explicit cached references received bounded new CPU visual evidence. Anton, Boxer and Lacy received pure cached projection regression checks.

`cached predictions + verified pair + candidate visual context → v2 text identities / stable layouts / visual regions / music beds → review projection v4`

The Review UI uses the existing `projection=regions` request; `regions_v1` retains the old fused projection and raw remains available lazily. UI reads never decode media. The explicit benchmark builds missing context, stores it in existing content-addressed knowledge storage and atomically indexes it. This is not a new acquisition/analysis engine.

## TextTrackIdentityV2

Deduplicate same-time, same-text overlapping boxes or identical detection IDs, retaining all provenance. Identity uses spatial overlap/centroid, relative glyph dimensions (including line-count normalization), case, available color/background/style and OCR similarity for persistent objects. Caption text may change without becoming a new style. Zone alone never establishes identity.

Semantic tracks: CAPTION, HEADLINE, WATERMARK, LOGO_TEXT, LOWER_THIRD, CALLOUT, END_CARD_TEXT, OTHER_TEXT. A stable changing-geometry lane with speech can recover captions when OCR is absent. Competing simultaneous text outside that lane remains separate. Unrelated unknown objects are retained in technical evidence rather than forced into one broad review item.

Caption tracks expose unioned observed/active intervals, explicit gaps, observed versus inferred coverage, speech-relative coverage, placement/line-count/size/case distributions, phrase cadence, available color/style/animation and font shortlist. Exact font stays UNKNOWN. Bridge at most 1.5 seconds with compatible neighboring caption style and ≥80% speech overlap; unsupported longer gaps stay UNKNOWN. End-card text is not speech captioning.

## Split validation and panel tracking

A seam alone is insufficient: require neighboring seam persistence, textured independent content and independent panel change. Cached affine spatial support rejects narrow recurring logos and full-canvas fits as pane proof. Once established, short dropouts can be held only between compatible validated panels, with stable seam/orientation and texture or broad visual correspondence. A panel cut does not end the parent layout.

Priority is validated split before generic full-canvas classification. PiP lacks new dedicated geometric validation and stays uncertain when cached evidence is insufficient. Panel tracks retain hashes, internal cuts and optional source match YES/NO/UNKNOWN. Recurring visual does not imply a known person or verified source. Source matching is optional for panel validation.

Late text-heavy, static, low-speech composition supports an end-card candidate. It suppresses seam-only split classifications and is reviewed once, with text children retained underneath. Brief unknown framing dropouts are bridged only between matching supported neighboring layouts.

## Source-aware visual regions

Sparse 2s base samples plus bounded 250ms samples around existing scenes/layouts/B-roll candidates, at most 160 reference frames and 64 source comparisons. Perceptual hashes and existing ORB support use local KEEP-mapped source positions. No global source brute force or new model. Texture, panel hashes, local spectral continuity and existing ASR alignment provide corroboration.

Visual mismatch alone is never inserted-origin proof. A speaker layout can indicate crop/camera changes, so visual mismatch there remains UNKNOWN even with retained audio. INSERTED_VISUAL requires a verified hash-bound source pair, comparable visual mismatch, local cached audio support and ASR evidence. Final-only / probable examples can expose bounded reference-composition diversions as candidate B-roll while origin stays UNKNOWN. Whole-reference anchors and known speaker/source returns end the region. Speech pauses and internal cuts do not end continuing visual replacement. Static visual stability distinguishes image candidates from moving B-roll; static video versus still image can remain uncertain.

KEEP/REMOVE/MOVE stays authoritative and unchanged. KEEP gains `visual_overrides` child references for candidate visual replacement; this never creates a source-removal decision.

## Audio and motion

MUSIC_BED versus MUSIC_STING, separate SFX impact/riser/UI/other audio. Fuse compatible music detections across speech using cached mixed spectral signatures, level, gaps, explicit transition/silence evidence and detector labels. Unknown holes remain in `internal_gaps`; one possible bed does not assert uninterrupted audible music or the same exact recording. Explicit music changes remain separate.

CUT/TRANSITION remain edit transitions. A supported affine punch/zoom/reframe may coexist with CUT. No cut alone becomes camera motion. Human reviews are not migrated: v2 IDs start `fused_v2:`; raw and `fused_v1:` reviews remain attached to their original predictions. No labels were submitted or styles activated.

## Real cached validation

| Reference | Raw observations | v1 review items | v2 review items | Duplicate text removed | Music regions v1 → v2 |
|---|---:|---:|---:|---:|---:|
| Baltimore Ravens | 174 | 33 | 26 | 2 | 1 → 1 |
| Bobby Green / Arman | 150 | 43 | 31 | 1 | 14 → 1 |
| Mark Sanchez | 68 | 5 | 11 | 0 | 1 → 1 |
| Khloe / Lamar | 22 | 10 | 4 | 0 | 1 → 1 |
| Ric Flair | 68 | 14 | 26 | 0 | 1 → 1 |

- Baltimore: first candidate B-roll 8.0–12.0s, internal events retained (v1 already had this coarse 4s span, so this is preserved rather than claimed as a new duration gain); 25.0–25.5s expands to 25.0–27.25s; next 18.0–22.0s. Two prior split regions become zero. Main caption track 41.0s including 1.0s supported bridge; v1's 42.951s included end-card-like text, so lower corrected coverage is not declared a regression. End card is one region.
- Bobby: one stable split 5.0–18.0s, independent top/bottom tracks. Total split count can increase because other disconnected regions remain separate, not forcibly joined. One caption style covers 126.351s versus 42.723s previously; music 31 raw /14 v1 → one possible bed with explicit uncertain holes. Frozen pair is not verified: source identities remain UNKNOWN.
- Mark: candidate inserted sequence 17.0–19.5s and further internal visual changes, without claiming verified source identity. Unsupported split removed. More review items are expected because v1 missed these diversions; false positives still need human review.
- Khloe: zero split regions versus two v1; closing card separated from source/speaker layout. No caption evidence is asserted where old geometry likely described branding.
- Ric Flair: semantic text identities intentionally increase review count over v1's overly broad merge; this is not presented as a universal reduction or measured detector precision.

Observed source-origin map for Baltimore: 4 supported inserted samples, 103 UNKNOWN; no positive source fingerprint match was established in this bounded sample. The other four frozen cases are not verified source pairs and therefore expose no source-origin fact. This remains a substantive coverage limitation, not evidence of absent source visuals.

## Runtime and storage

Measured CPU visual-context build: 5.81–17.36s/video. Cached lookup 37.4–46.3ms. Pure fusion 14.4–87.0ms.

330 added candidate timestamps across five references; compact context 938,365 bytes total (112,365–260,102/video). No frame images in the index. Approximate context projection 8.8 MiB/hour at this sample's density, not a promise for other content. Cold timings are preserved from original builds; rerun metrics explicitly distinguish cache hits. Debug contact sheets are separate artifacts.

Cache key includes media SHA, frozen result/grammar/signature hashes, visual-stage version and sample config. A backend restart preserves the CAS/index; the benchmark asserts cached second lookup. No whole-collection enrichment was launched.

## Safety, tests and review

Focused Python suite: 75 passing, including v1 replay, deduplication, conservative caption gaps, transient/persistent seams, gradients/end cards, pane-cut persistence, source-origin evidence, B-roll continuation/return, actual music changes, compound CUT+PUNCH, old reviews, source operation immutability and bounded cache inputs. Frontend unit tests: 10 passing. Production build passes (existing bundle-size advisory). Browser validation is read-only; screenshot fixtures do not submit real reviews.

The benchmark checks original typed registry JSONL hashes (excluding new knowledge cache) and collection item documents before/after. Both remained unchanged. Old artifacts and prototype outputs are preserved. New knowledge is append-only and portable through existing artifact backup.

## Limits

No exhaustive frame ground truth, detector accuracy/recall claim or music listening certification. Boundary granularity is 250ms near candidates and up to 2s elsewhere; sampled bounds are estimates. Static images versus static videos, camera alternation versus inserted visuals, unsupported PiP, font identity and exact source visual copying remain uncertain. Observed counts are not correctness scores. Some references legitimately need more review items after fixing false merges. Perform human review before learned CREATE styles become executable.

Artifacts: `artifacts/temporal_coherence_visual_identity_v2/` contains before/after, text/caption/split/B-roll/music/source cases, runtime/storage, regression and UI/debug captures. Reproduce only these cached cases with `PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_temporal_coherence_visual_identity_v2.py`.

Read-only browser checks passed at 1920/1440/1024/390px with no overflow or review submissions. Screenshots visually inspected: Bobby's 13s split and Khloe's closing card. One unrelated application Instagram-sync POST was blocked by the test. No production collection write was made.
