# IDEOGEN VM restore contract v1

## Two restore sources

**GitHub defines the software:** application, pipeline, backend, contracts, tests, docs,
lockfiles, configuration templates and selected small scientific fixtures.
**The Data Pack preserves state:** databases, human truth, frozen benchmarks,
analysis evidence, media, job state, experiment artifacts and private configuration.
A planned pack is not a backup until it has left the old VM and passed verification.

The authoritative local plan is `artifacts/vm_migration_v1/`. Its inventory has
ownership classes, byte counts, Git disposition, restore dependencies and unknowns.
`data_pack_manifest.json` maps every selected file to its pack and restore path;
`private_config_manifest.json` separates credentials requiring manual restoration.
Optional entries are omitted by default. Do not use `--include-optional` as a shortcut:
it also includes historical backups, model caches and diagnostics.

## What the tools guarantee

All four entry points use `scripts/ideogen_data_pack.py`, with Python's standard
library only. No models, cloud SDK, installation, worker or application startup.

- Build is a dry-run unless `--copy`; staging must be new. It copies files without
  deleting sources, preserves timestamps, hashes every copied file and finishes
  with a source manifest and pack index. Private content needs `--include-private`.
- Inventory hashes cover critical metadata and analysis objects. Large media are
  size/count inventoried; copy-time SHA-256 and subsequent verification are mandatory.
- Build detects source changes during copy and checks DB/review freshness guards.
  A changed source or guard means **stop and refresh the snapshot/inventory**;
  never bypass the mismatch or substitute predictions for human truth.
- Verify checks all packed hashes, pinned hashes, path metadata and omitted required
  files. It fails if required private files were skipped. Optional omissions are allowed.
- Restore defaults to dry-run, preflights all destinations and never overwrites
  differing existing files. Identical files are skipped. Every planned/action path
  is emitted in its JSON log. There is no delete/clean option.
- Paths reject traversal and symlink components. The inspected original
  `~/.ideogen` alias is recreated deliberately, not followed blindly by these tools.
- VM verification checks required files/hashes, JSON/JSONL readability, read-only
  SQLite schema/integrity, Git, core code, tools and Python dependencies. Missing
  models/GPU can be WARN for CPU inspection. It does not prove model equivalence,
  rendering quality or every cross-artifact media locator.

Pack/index checksums detect corruption, not a hostile replacement of both index and
files. Keep an independently saved archive SHA-256. Pack directories/files are private
(0700/0600); POSIX executable bits and symlinks are not automatically restored.

## Capture tomorrow — on the old VM

First stop **writes** deliberately: no new reviews/jobs/analysis during final capture.
Do not start/stop production workers casually: normal backend startup can recover and
resume research queues. The DB source is never copied live; the plan points to the
consistent backup identified by `database_snapshot.json`.

The current plan is a dated snapshot, not a continuous backup. If new work exists,
refresh the SQLite snapshot, file inventory, review/DB guards and manifests before
capture. In particular, a newly created DB WAL must not be ignored. Keep every prior
snapshot and reset backup. Do not reset/relabel anything while refreshing.

```bash
cd /data/IDEOGEN
umask 077
python3 scripts/build_ideogen_data_pack.py \
  --manifest artifacts/vm_migration_v1/data_pack_manifest.json \
  --staging /data/IDEOGEN_MIGRATION --include-private
# After reviewing counts, free disk and the source freeze; this copies ~50 GiB:
python3 scripts/build_ideogen_data_pack.py \
  --manifest artifacts/vm_migration_v1/data_pack_manifest.json \
  --staging /data/IDEOGEN_MIGRATION --include-private --copy
python3 scripts/verify_ideogen_data_pack.py --pack /data/IDEOGEN_MIGRATION
# Separate private configuration pack; do not merge blindly into a new user's home.
python3 scripts/build_ideogen_data_pack.py \
  --manifest artifacts/vm_migration_v1/private_config_manifest.json \
  --staging /data/IDEOGEN_PRIVATE_CONFIG --include-private --copy
python3 scripts/verify_ideogen_data_pack.py --pack /data/IDEOGEN_PRIVATE_CONFIG
```

The current inventory directory is excluded from recursive self-capture. Save it as
a separate manifests sidecar after finalization. Keep the Git bundle pair (base plus
latest incremental) private: historical Git commits contain old cookies/env material.
Do not push this history into a public repository or print credential contents.
The migration branch must be pushed to an authorized **private** GitHub remote, or
its verified bundle pair copied off VM, before it is an independent code backup.
See the exact commands in `artifacts/vm_migration_v1/transfer_instructions.md`.

No Azure credentials, transfer or large archive generation is required for preparation.
Use zstd level 1 for metadata archives; already-compressed media benefit little from
compression. An archive of a staged pack contains private data: encrypt it before Blob
upload or general shared storage. SCP is encrypted in transit but its basic command
has no reliable resume; prefer WSL rsync for large local transfers. Keep SHA-256 beside
archives and also independently on the PC.

## New VM — explicit restore

Use the same `/data/IDEOGEN` and `/data/ideogen` paths initially. Some saved
job/preview locators are absolute. Portable registry relinking is a separate, verified
action after restore, not an automatic mutation by these tools.

```bash
# On the new VM, after attaching sufficient persistent storage:
mkdir -p /data
cd /data
git clone git@github.com:mike-data-science/IDEOGEN.git IDEOGEN
cd /data/IDEOGEN
git switch checkpoint/pre-vm-migration-2026-10
git rev-parse HEAD  # compare with checkpoint_result.json in the manifests sidecar
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
# GPU extras only after selecting compatible driver/Torch/ORT versions:
# .venv/bin/python -m pip install -r requirements-gpu.txt
npm --prefix app ci
```

If GitHub was not updated, restore from the private base + incremental bundle pair
using the instructions in the sidecar instead of assuming the branch exists remotely.
The captured environment in `artifacts/migration_readiness_v1/environment/` records
Python 3.12, Node 22, Torch/CUDA and package versions. `pip freeze` is a comparison
record, not a replacement requirements file. Some direct imports rely on transitive
or optional dependencies; a freshly installed GPU environment remains unvalidated.

Download/copy the Data Pack and sidecar, validate external archive checksums, then:

```bash
python3 scripts/verify_ideogen_data_pack.py --pack /data/IDEOGEN_MIGRATION
python3 scripts/restore_ideogen_data.py \
  --pack /data/IDEOGEN_MIGRATION --destination-root / \
  > /data/restore-plan.json
# Inspect the plan. Only on the intended NEW VM:
python3 scripts/restore_ideogen_data.py \
  --pack /data/IDEOGEN_MIGRATION --destination-root / --apply \
  > /data/restore-actions.json
# Private config to a review directory first; selectively restore/re-authorize accounts.
python3 scripts/restore_ideogen_data.py \
  --pack /data/IDEOGEN_PRIVATE_CONFIG \
  --destination-root /data/private-config-review --apply \
  > /data/private-restore-actions.json
# Inspect existing ~/.ideogen first. If absent, deliberately create its alias:
test -e "$HOME/.ideogen" || ln -s /data/ideogen "$HOME/.ideogen"
export IDEOGEN_HOME=/data/ideogen
.venv/bin/python scripts/verify_vm_restore.py \
  --destination-root / --pack /data/IDEOGEN_MIGRATION \
  --repo /data/IDEOGEN > /data/restore-verification.json
```

Existing differing destination state is a conflict to resolve manually, never an
invitation to add `--force`. Do not restore archived seven-item review answers over
the intentionally empty active E3 ledger. Its queue has 80 items, starting at the first
incomplete item after page reload. The separate 185-row calibration ledger is distinct.

No new automatic schema migration is introduced. Review existing migration scripts
only if the restored application version requires one; preserve DB backups first.

## Validate, then start deliberately

```bash
PYTHONPATH=.:pipeline .venv/bin/python -m pytest \
  pipeline/tests/test_vm_data_pack_v1.py \
  pipeline/tests/test_migration_restore_v1.py -q
node --test app/tests/systemLabTrace.test.mjs app/tests/systemLabSandbox.test.mjs
npm --prefix app run build
# Metadata-only service; does not invoke production startup queue recovery:
PYTHONPATH=.:pipeline .venv/bin/python -m uvicorn \
  backend.system_lab_sandbox_api:app --host 127.0.0.1 --port 8000
```

After reviewing DB job/research queues and private config, stop the metadata-only
service and start the regular backend deliberately from `backend/` with
`PYTHONPATH=..:../pipeline ../.venv/bin/python -m uvicorn server:app --host 127.0.0.1 --port 8000`.
Start the frontend with `npm --prefix app run dev -- --host 127.0.0.1 --port 5173`.
Use SSH forwarding, then check System Lab real runs/frames, Video Intelligence
collections/reviews and projects/jobs. Do not use the stale `start.sh` as an installer.

Keep the old VM until data hashes, all human truth, representative job media,
System Lab locators and those UI checks pass on the new VM. No inference is needed
for the initial metadata checks. Models may be restored/downloaded later with approval.

## Limits and current readiness

This task tests a small real-data subset, never a second machine or the full media
pack. A local commit, local DB snapshot, manifest or local archive does not survive
VM loss by itself. Until the private Git checkpoint and required Data Pack are copied
off VM and verified, the migration verdict remains **NOT READY FOR SHUTDOWN**.
