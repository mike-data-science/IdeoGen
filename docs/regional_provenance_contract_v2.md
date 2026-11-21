# Regional Provenance Contract v2

## Five independent judgments

`regional_ground_truth/schema_v2.py` and `provenance_contract_v2.schema.json` define a new decision contract inside the existing append-only review envelope. Frozen benchmark items, media, hashes, candidates, old review IDs and v1 rows are unchanged.

1. **Target:** FULL_FRAME / TOP_REGION / BOTTOM_REGION / LEFT_REGION / RIGHT_REGION / CUSTOM_REGION, always with normalized xywh bbox. The server binds it to the frozen item; a client cannot change it.
2. **Pixel provenance:** EXACT_SOURCE / TRANSFORMED_SOURCE / INSERTED / MIXED_SOURCE_AND_INSERT / UNKNOWN. EXACT means direct source correspondence allowing ordinary crop/resize/reframe. TRANSFORMED means materially altered source-derived content. MIXED applies inside the selected target, not merely to a multi-panel canvas. This human meaning is not E2's exact decoded-pixel-hash test.
3. **Composition:** independent `scope=FULL_FRAME`, value FULL_FRAME / SPLIT_SCREEN / PICTURE_IN_PICTURE / OVERLAY / OTHER / UNKNOWN, plus source_native YES / NO / UNKNOWN. The requested composition_source_native judgment is stored as `composition.source_native`, scoped explicitly to the canvas. Two source-derived panels never automatically set native=YES.
4. **Source check:** frozen candidate source hash (null before reveal), time result CORRECT / INCORRECT / UNKNOWN. Corrected source milliseconds remain in the existing source_timestamp envelope. Time correctness never sets pixel provenance or vice versa.
5. **Confidence:** `provenance_confidence` HIGH / MEDIUM / LOW applies only to target provenance. UNKNOWN + HIGH is valid. It is not composition confidence, timestamp confidence or a calibrated model probability.

Example: a top source panel and bottom inserted panel yield three different target facts: top EXACT_SOURCE, bottom INSERTED, canvas MIXED_SOURCE_AND_INSERT. All may independently describe the canvas as SPLIT_SCREEN; source-native composition remains UNKNOWN until directly checked.

## Review flow and safety

The API remains the existing isolated experiment API. BLIND with `payload.contract_version=regional_provenance_contract_v2` creates a v2 row; subsequent REVEAL/COMPLETE follow that row's version. New UI submissions use v2. Existing v1 clients/rows remain readable through their original path. The UI displays legacy reviews read-only rather than rewriting them.

Before blind save, source identity, candidate timestamps, machine predictions and source frames are hidden. Blind origin choices are impressions, not scoring truth. Completing without source comparison can finalize UNKNOWN only; a positive provenance claim requires a separate assisted decision. Reveal never fills a final provenance label from a machine output. Source correction stays inside frozen bounded windows. No new human reviews are collected by this implementation task; tests use temporary ledgers only.

The page names the target beside both imagery and answers, shows a full-frame context with outside pixels dimmed and an outline, retains Before/Target/After labels and fixed timestamp during context inspection. An optional helper explains uncertainty without adding saved semantics. Composition asks about the full canvas, separately from target pixels. The source-native question appears only after source comparison is allowed.

## Legacy adapter, not migration

`adapt_v1` returns a projection with `legacy_semantics=true`; raw v1 rows, hashes and chain are not changed. Final explicit v1 EXACT_SOURCE+SOURCE and INSERTED_VISUAL+INSERTED can preserve their broad direct-source/insert meaning when source identity was recorded. Missing source identity remains UNKNOWN. Blind source-like, source-native-layout and mixed labels remain UNKNOWN. Old TRANSFORMED_SOURCE also remains UNKNOWN because ordinary crop/reframe counted as transformed in older semantics but is EXACT in v2; material alteration cannot be invented.

Composition/native status stays UNKNOWN for old labels because their scope and original arrangement were not independently recorded. Ambiguous legacy provenance confidence is null; original confidence is retained as legacy metadata, not reassigned to layout or source time. Recorded source-time checks map independently. See `artifacts/regional_provenance_contract_v2/migration_report.json` for actual archived records and safe/ambiguous mapping counts. The report is a read-only analysis, not rewritten labels.

## Evaluator v2

Default metrics use **final** decisions, not blind source-like impressions. Explicit blind-channel scoring projects provenance as UNKNOWN. Binary source/insert precision and recall exclude UNKNOWN and mixed targets; mixed-target accuracy and source-overclaim rate are separate. Composition is scored only against explicit comparable full-frame composition outputs. An E2 frame summary is never compared with a panel's origin label. LOW provenance confidence and reviewer provenance disagreement are excluded from provenance metrics; they do not filter independent composition judgments. Composition disagreement does not rewrite pixel provenance.

Saved E2 results remain frozen. The report's default output moves to `artifacts/regional_visual_ground_truth_v2/` so previous v1 exports are not overwritten. New freezes use final eligibility and explicit source-native-composition coverage. Coverage thresholds alone do not prove low false-source rates; report source-group counts, exposure, prediction coverage and denominators. Forty added items have no saved E2 predictions, and prior exposure to reset cases remains exposure.

## Limits

This task fixes the human truth contract, not the classifier. E2's partial geometry and categorical frame summaries are unchanged. Neither model quality nor B-roll boundaries improve merely because the review UI is clearer. Future promotion still needs source-verified human labels, independent source-family evaluation and a fixed false-source budget.
