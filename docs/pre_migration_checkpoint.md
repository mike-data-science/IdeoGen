# IDEOGEN pre-migration checkpoint — 2026-10-21

## Recovery sources

1. **Git:** product code, experimental workers/evaluators, System Lab views, tests,
   contracts, scripts, configuration, documentation and selected compact protocols.
2. **`/data/IDEOGEN_migration_bundle`:** persistent DB/job state, all human truth,
   frozen datasets, Gold/media, exact models, SSCD/temporal caches, full experiment
   histories, original research and explicitly private operational configuration.

No source data or labels are deleted, reset or reinterpreted. Removing Gold runtime
media from the Git index does not remove its original bytes. Existing history is not
rewritten, so old media and the previously recorded credential material remain there.

## Git identity

Branch: `checkpoint/pre-vm-migration-2026-10`.
Parent before this task: `ae986ed4c9b179ff4ade1ec187d68187b5b034b0`.
Checkpoint message: `checkpoint: preserve IDEOGEN before VM migration`.
Main checkpoint: `b69f73329b2664eaf25a0759b33ec295b5430753`.
The final recovery tip also includes a narrow restore correctness fix: deduplicated
payloads must regain each original path's recorded nanosecond timestamp. This keeps
frozen source-media stat checks valid. A second preservation fix permits explicit
resume of an incomplete capture only after validating every existing file's bytes.
Restricted service metadata can be read with `--sudo-read` (`sudo -n cat`), without
changing source permissions. Closed/sealed bundles and mismatched copies are refused.
Original history is retained, not amended.

The exact final recovery SHA is the latest commit containing this document:

```bash
git log -1 --format=%H -- docs/pre_migration_checkpoint.md
```

A commit cannot contain its own literal hash. The exact resulting SHA is also saved
outside Git in `IDEOGEN_migration_bundle/GIT_CHECKPOINT.txt` and in the final report.
No second documentation commit or history rewrite is needed.

The configured origin is publicly visible. **Do not push historical credentials to a
public remote.** The checkpoint remains local until an authorized private remote is
selected and reviewed. A private `/data/IDEOGEN_git_checkpoint.bundle` preserves
Git source A without nesting a repository inside the Data Pack. Keep it private too.
For a reviewed private destination:

```bash
git remote add recovery-private <PRIVATE_REPOSITORY_URL>
git push recovery-private checkpoint/pre-vm-migration-2026-10
```

## Architecture milestone

Current code includes Regional Provenance Contract v2, immutable human-review flows,
System Lab experiment/sandbox contracts, architecture snapshots, graphic-boundary
truth/evaluation, retrieval truth bridge, ORB and SSCD baselines, and bounded temporal
localization. ReferenceDNA, Reverse Edit, Retention Planner, canonical EditTimeline
and renderer implementations are retained without new production changes.

Latest completed evidence:

- SSCD source-video R@1: **59/62 = 95.2%**; development 100%, holdout 88.9%.
- Bounded recorded-prior ORB: median **0.500 s**, P90 **3.834 s**, **63.6%** within
  one second, **100%** within five seconds, on 22 T4 nominal-point diagnostics.
- Prior-only control is stronger (median 0.0335 s, 22/22 within one second).
  Independent visual temporal-localization improvement is **not established**.
- Proposed next experiment: **bounded multi-frame temporal-sequence verification**,
  with prior-only control and independent evaluation windows. **Not run here.**

Compact records: `docs/experiment_checkpoints/pre_migration_v1.json`.
Full frozen artifacts and private truth are in the Data Pack. T2 approximate windows
are not exact point truth; the historically exposed five-point holdout is limited.

## Capture and restore

Migration tools: `scripts/prepare_pre_migration_checkpoint_v1.py` (inventory only),
`scripts/migration_bundle_v1.py` (explicit copy, verification, checksum seal and
non-overwriting dry-run-first restore). No models or production workers are started.

The Data Pack uses independent copies and internal deduplication hardlinks, never
hardlinks to live source. HF model symlink files are materialized; restores preserve
expected paths. The live application SQLite DB uses a consistent online backup.
Private operational files require manual restoration. SSH keys and agent login
credentials are deliberately excluded. Keep the archive private/encrypted in storage.

Use the bundle's `RESTORE.md`, `MANIFEST.json`, `SHA256SUMS.txt` and environment
inventory. Preserve `/data/IDEOGEN`, `/data/ideogen` and the initial `azureuser`
home layout before attempting any broader portability changes.

No `/data` bundle or local Git checkpoint is an off-VM backup until transferred and
verified independently. Do not retire the old VM before a restored application and
human truth pass verification. The archive can be stored on Windows unchanged;
extract on Linux/WSL ext4, not NTFS (some model filenames contain colons).
