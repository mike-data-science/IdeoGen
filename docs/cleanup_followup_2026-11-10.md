# Cleanup follow-up — 2026-11-10

Applied directly to the existing working tree. This records completed work, not a proposed plan.

## Fixes

- `analysis_runs.ensure_schema` now upgrades missing metadata columns before creating indexes. Previously, an older `analysis_runs` table could fail with `no such column: creator_video_id`. Existing rows and artifact pointers are retained. Historical analyzer versions remain `unknown`, schema versions remain `0`, and unknown source/creator identities remain NULL. Repeated migrations are safe; concurrent duplicate-column migrations are tolerated only after confirming the column exists. No production database was manually edited during this work: the normal schema initializer performs this upgrade when needed.
- `clipping_styles.apply_layout_plan` now normalizes automatic tight/wide source-reframing events when an explicit manual crop owns the source geometry. Deliberate split-screen/B-roll events remain intact. The initial broad fix failed the existing explicit-dynamic-intent regression; it was narrowed before completion. Four previously failing manual-crop regression cases now pass.

## Validation

78 tests passed across analysis-run migration/persistence, source-intelligence runs, crop geometry, clipping styles and dynamic layouts. Added tests check preservation of legacy rows, explicit unknown metadata, index creation, migration idempotence and preservation of current metadata. Existing tests verify manual crop pixels and split-screen intent. `git diff --check` passed.

The complete suite was not rerun for these bounded changes. This does not claim the other missing benchmark artifacts or remaining analyzer projection/retention failures are fixed. No reference truth, frozen hashes or review records were reconstructed. Graphify update was attempted; the executable remains unavailable.

Before-files, the incremental patch and the test log are saved at `/home/mike/ideogen-followup-2026-11-10/`. Earlier cleanup backups remain intact.
