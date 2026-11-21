# Cleanup and refactoring — 2026-11-09

Changes were applied directly in `/data/IDEOGEN` after snapshotting its current dirty working tree. The snapshot and incremental patch are at `/home/mike/ideogen-refactor-2026-11-09`. No commits were created.

## Results

Live application source is 543 lines smaller: 661 lines removed and 118 added, excluding tests, documentation and the deleted backup file. An unused 872-line `Analytics.tsx.bak` was also removed from the source tree; its complete original contents are retained in the external baseline snapshot.

| Area | Previous behavior | Final behavior |
|---|---|---|
| Studio | A wrapper ran obsolete caption-preview state and a 420 ms interval, then returned the redesigned Studio before another 300+ lines of UI | A one-line re-export mounts the same active Studio directly; unused wrapper props and callbacks removed |
| Instagram overview | Two GET handlers and two Python definitions shared `/api/instagram/overview` | One calibration overview handler; preserves the handler previously selected first by HTTP dispatch |
| File identity | Thirteen registry/planner modules carried local SHA-256 file helpers, including whole-file reads | One streaming `file_hash.sha256_file`; previous helper names remain import aliases and return identical digest strings |
| Recovery archive | Standalone `recovery.pyz` omitted `media_knowledge_contracts`, failing outside the repository | Includes that contract and the shared hash module; isolated `python -I ... backup-v2 restore --help` regression passes |
| Headline fallback | Source-only fallback still constructed a removal list and walked retired regex-pruner branches | Directly retains the entire source interval; same output contract, no selection/editing-policy change |
| Frontend tests | Old physical package directory, working-directory-dependent Python commands, outdated gallery and route expectations | Canonical package path, one Python test runner, gallery IDs checked against shared JSON, current documented invalid-route behavior asserted |

## File-serving corrections

`backend/path_safety.py` centralizes validated relative paths and resolution within a declared root. Both media delivery and static frontend fallback use it.

- Traversal, NULs, backslashes, absolute paths, directory-only paths and file symlinks escaping their selected root are rejected.
- Explicit root aliases still work, including the project's `gold` symlink and separately registered job directories.
- Media requests permit supported media extensions; text/data artifacts are restricted to `jobs`, `gold` and `ideagen` namespaces. Home-level `secrets.json`, `instagram.json`, `.env` and `db.sqlite3` are not public media.
- Missing `/media/...` and `/api/...` requests return JSON 404 rather than the SPA HTML shell.
- Normal frontend assets, SPA navigation, job transcripts, media and reference clips remain covered by tests.

These are intentional correctness/security behavior changes. No new authentication system or deployment policy was introduced. The local path check assumes public roots are not being concurrently changed by an untrusted filesystem writer; it is not a replacement for filesystem permissions or API access control.

## Integrity and ambiguity review

- 327 application/backend Python files parse successfully after the changes.
- Tracked JSON/Python inputs have no syntax/JSON parse errors; the JSON audit found no duplicate object keys.
- Five registry JSONL files were read without modification. They were stable during inspection and contained no malformed lines. This checks syntax, not the semantic correctness of every historical annotation.
- Two empty files under `backend/wav2vec2_checkpoints/.../.no_exist/` are Hugging Face negative-cache markers, not corrupt JSON. They were retained.
- The secret scanner produced 528 pattern matches. Review classified 521 as substrings of SHA-256 values, six as public package-integrity values and one as a public model revision. No secret contents were placed in the report. This is a limited supported-pattern source/config scan, not a credential-history audit.
- The duplicate Instagram route had incompatible response shapes. The cleanup preserves the earlier calibration response used by the frontend rather than inventing a combined schema or adding external Instagram calls.
- Two `_connect` functions have identical source text but call different module-local schema initializers. They were deliberately retained as separate database boundaries.

## Code retained for a reason

The frontend dependency scan found inactive legacy screens, including `Analyzer.tsx`, `DatasetExplorer.tsx` and their dataset widgets. Existing retirement documentation explicitly retains them for compatibility and rollback. Caption/style preview helpers also have direct regression-test consumers. Absence from the current frontend entry graph alone does not establish that these files can be deleted.

The `ideogen_pipeline` compatibility package remains intact. Clipping selection, analyzer semantics, reference/training records, thresholds and presentation defaults were not redesigned by this cleanup. Existing experimental bridge code, media, archives and reference annotations were retained. No damaged historical truth was reconstructed or resealed.

## Validation

| Check | Result |
|---|---|
| Final focused Python regression suite | 215 passed |
| Final file-serving follow-up | 14 passed, including credential-file aliases |
| Frontend unit suite (`cd app && npm test`) | 160 passed |
| Production frontend build | Passed |
| Application Python AST parse audit | 327 files, zero syntax errors |
| Patch whitespace check | Passed |
| Browser smoke | Home rendered, Magic Clips opened/closed, screenshots visually inspected; isolated API and WebSocket mocks; fresh reload reported zero page runtime errors |
| Full Python suite checkpoint | 1,758 passed, 86 failed, 10 errors, 6 skipped, 5 deselected |
| Baseline replay of remaining failures | The same 96 failure/error cases reproduced against pre-cleanup Python source; no case-set difference |

The first baseline suite run stopped after 30 failures. To examine all remaining failures without overwriting project files, a dedicated import loader replayed the full-run failing cases using the saved pre-cleanup Python module contents and original module paths. On-disk fixtures remained in place. This comparison is documented in `failure-comparison.json`; it is not a claim that the complete original suite was green.

The full-suite problems include absent historical acceptance/benchmark artifacts, references to the old physical `pipeline/ideogen_pipeline/...` directory, missing System Lab fixtures, and existing retention/calibration failures. These were recorded rather than hidden by loosening guards or manufacturing reviewed data. The broad full-suite checkpoint preceded the final extra path-edge regression cases; the final 215-test focused run covers the completed source changes.

The browser used an isolated Vite server, empty job responses, disconnected social accounts and a mocked WebSocket. No jobs, acquisition, database recovery startup, model inference or video rendering were launched for it. CLI-browser cache files were installed in the user's tool cache, not as application dependencies. No project dependency versions changed.

The production build still reports its existing large-chunk warning. Initial JS gzip size decreased from 211.35 kB to 210.54 kB. No Core Web Vitals, mobile performance or full accessibility conformance claims are made.

Graphify is not installed in the session and no graph exists. The required `graphify update .` command was attempted and its absence recorded.

## Sources used for implementation choices

- Python's [hashlib file hashing](https://docs.python.org/3.12/library/hashlib.html#file-hashing): `file_digest` is available in Python 3.11+, matching the project's declared minimum.
- Python's [path resolution](https://docs.python.org/3.12/library/pathlib.html#pathlib.Path.resolve): resolve symlinks and `..` before checking root containment.
- React's [Escape Hatches](https://react.dev/learn/escape-hatches): effects should synchronize required external behavior; the retired preview interval had no rendered consumer.
- Hugging Face's [cache guide](https://huggingface.co/docs/huggingface_hub/guides/manage-cache): `.no_exist` uses empty files to remember unavailable optional assets.

Skills used where applicable: senior-architect, senior-backend, senior-frontend, security-best-practices, senior-security's secret scanner, and playwright. Document-generation, visual-redesign, UX-research and skill-installation workflows were not invoked for unrelated code changes.
