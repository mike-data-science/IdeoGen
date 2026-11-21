# Review acceptance checks — 2026-11-10

This records applied changes and measured checks in response to the supplied v5 review. Further general cleanup is paused. The v5 reference code was not blindly substituted for the existing evaluator: its applicable acceptance cases were added to the project's implementation. The complete pasted fixture has not been copied verbatim into the repository, and none of its review labels were promoted.

## Changes applied

- Evaluator synthetic inputs now require an explicit `--smoke` flag (or `smoke=True` through the Python API). Production inputs remain validated before invoking the pruner. Unlike the reference's per-edit error record, invalid supplied inputs abort this implementation's run with an error; they cannot silently become smoke inputs.
- Review eligibility now requires SHA-256 binding for every declared edited file, in addition to reviewer/date and nonempty approved piece evidence. Optional `--media-dir` verifies actual file bytes and rejects paths escaping that directory. The separate media-verification flag does not imply human approval.
- Existing clipped truth, boundary exclusion, KEEP-only false-removal reporting, source-group exposure, strict source identity, prediction validation and region accounting were retained. A deterministic test now exercises 300 valid random truth layouts; it does not swallow invalid-layout exceptions as success.
- Thesis mapping now requires explicit `source_semantic_unit_ids`, unambiguous ownership, containment and full coverage. Units crossing a durable-unit boundary abstain, even if an overlapping unit would have covered the interval. Added tests cover straddling, missing IDs and multiple owners. The map and full thesis basis remain in provenance. The changed thesis prompt also invalidates retention evidence/model-request caches. The experiment stays off by default.
- Real cached input exposed a regression from the earlier media restriction: `.mkv` sources were rejected. Matroska support was restored and tested without broadening credential-file access.

## Actual data inspected

Historical jobs were found under `/data/.ideogen/jobs`, rather than the empty default `/home/mike/.ideogen/jobs`:

| Source | Historical job | Saved word count | Semantic units | Selected candidates |
|---|---|---:|---:|---:|
| Teofimo | `20261101-220659-745725` | 6,122 | 516 | 12 |
| Lacy | `20261101-194506-1067cc` | 7,694 | 859 | 12 |

Original saved candidate payloads, durable units and word transcripts were exported with input artifact hashes to `/home/mike/ideogen-review-validation-2026-11-10/`. Generation code revision was not established and is explicitly marked unknown. Exporting these artifacts is not a new model/pipeline run.

The supplied v5 hashes match the actual intact files for Lacy `3.mp4`, `4.mp4`, `5.mp4` and Teofimo `manual_short_01.mp4` under `training_extracted/Training/`. Another extracted tree contains zero-byte duplicate Lacy files. Those are excluded from review; intact copies were not overwritten or deleted.

Source binding remains unresolved. The Teofimo MKV is present and hashes to `61900cc7754be1ffa64fe17c34a830c68a5c1f69bb012e22a668f4fe97e88df8`, which differs from the supplied v5 source hash. Similar names/transcripts are not enough to substitute that identity: remux/alignment provenance is required. The saved Lacy source path is missing. No local Ollama executable/service was available. A fresh old/new planner comparison was therefore not run.

## Real delivery checks

A small test app mounted the actual delivery functions against existing job files. Job lookup was mapped to those saved directories to avoid starting workers or migrating the live database. These were actual media/file responses, not synthetic video bytes or a complete live-server/browser integration test.

- Both jobs' existing preview copies, MP4 byte-range playback, attachment downloads and edit-data downloads returned HTTP 206 with the requested 128 bytes.
- Both word transcripts returned HTTP 200.
- A cached Lacy thumbnail returned HTTP 200. No cached Teofimo thumbnail was found.
- The Teofimo MKV source returned HTTP 206 after restoring its extension support.
- The user SFX directory contained 98 audio assets. One existing MP3 was successfully probed (1.358367 seconds). This is not a listening review or a claim that every asset was validated.
- No previews were transcoded, jobs rerun, reference alignments approved or credentials rotated.

## Test evidence and failure IDs

60 focused evaluator, mapping, editor-brain and file-serving tests passed. The explicit Teofimo smoke run remains synthetic, exposed and unreviewed. Retiring lexical cuts is not evidence that the retention planner now handles the same tangents; that outcome is still unmeasured.

The three previously discussed retention failures were rerun and still fail:

1. `test_editor_brain_v2_1.py::test_omitted_reaction_can_be_resolved_by_source_guard_not_permanent_keep`
2. `test_editor_brain_v2_1.py::test_semantically_optional_reaction_uses_existing_source_certificate`
3. `test_retention_edit_production_v1.py::test_verified_stronger_opening_crosses_only_wordless_padding`

The earlier count difference came from test scope: a small initial group also included the selection-injecting-edits defect that was fixed; an expanded group included the opening-boundary failure. Exact logs are retained instead of treating the counts as equivalent runs.

`known-failure-baseline.json` preserves all 96 historical failure/error IDs and separately lists the four manual-crop cases subsequently fixed. Future comparisons must reject new failure IDs and remove resolved IDs from any operational allowlist. Known failures are not approval to release. The full suite was not rerun in this acceptance-focused turn.

The earlier cleanup report already distinguishes intentional route/media behavior changes from shared-code refactoring and documents the updated gallery/route test contracts. Its secret-scanner review contains only locations/classifications: 521 SHA-256 substrings, six public package-integrity values and one public model revision. The scanner's relevant matching/masking code was inspected before execution; this is not an audit of every installed third-party script. Historical external exposure of the vulnerable server cannot be established from these checks. Credential rotation, if needed after exposure review, has not been performed.

## Next evidence needed

Locate the original Lacy source and establish the Teofimo source/remux identity, make the local analysis model available, then produce current pipeline runs and compare rendered outputs. Have a human review the actual alignment and flagged duration mismatches before promoting labels. Blind preference and faithfulness review remain necessary. No cutting accuracy or retention improvement is claimed here.

Graphify update was attempted; its executable is unavailable. `git diff --check` passed.
