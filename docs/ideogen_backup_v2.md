# IDEOGEN Azure Blob Backup v2

## Existing system and compatibility

The existing Dataset Backups tab called `POST /api/dataset/backup` and polled
`GET /api/dataset/backup/status`. Its service was `dataset_factory/backup.py`,
with `LocalObjectStore` / `AzureBlobObjectStore` in `object_store.py`.
Azure authentication already used `DefaultAzureCredential` and required an
existing container. No new storage account, container, credential store or
acquisition database is introduced.

The v1 payload protected Dataset JSONLs and their referenced objects, not the
whole application. Its manifest is `dataset_backup_snapshot_v1`, with immutable
`snapshots/<snapshot_id>/...` metadata, shared hash-addressed objects and a
separate restore check. Old snapshots and the original Dataset Factory backup /
restore CLI remain readable; they are not relabeled as full VM backups.

A locally available legacy snapshot
`62986007afd990d2151dfe685b3eca6c2cb102885fa713725845e3249d2ebec6`
passed its existing verifier: 16 objects / 455,819,278 bytes. This proves local
legacy compatibility, not current Azure connectivity. The native registry's
recorded `restore_verified` status is historical and remains unchanged.

## One workflow

```mermaid
flowchart LR
  UI[Existing Backups / CLI] --> V2[BackupRunV2 coordinator]
  V2 --> SNAP[Existing portability snapshot]
  SNAP --> CHECK[Validate / declare exclusions]
  CHECK --> PLAN[Dry run and explicit upload approval]
  PLAN --> STORE[Existing ObjectStore transfer]
  STORE --> HASH[Streamed remote SHA-256]
  HASH --> RESTORE[Bounded isolated restore]
  RESTORE --> RECEIPT[Immutable verified receipt]
```

`backup_v2.py` coordinates `portability.scan`, `prepare`, `transfer` and the
existing adapters. It does not implement a second uploader. The existing HTTP
entry point now prepares only; a second explicit `action: upload` authorizes the
measured transfer. CLI `start` is an explicit transfer command; `--prepare-only`
never uploads. Preparing without Azure config is supported, with remote totals
UNKNOWN. No model, ASR, matching or collection operation runs.

## Configuration and security

Precedence:

1. `IDEOGEN_DATASET_STORAGE_ACCOUNT`, `IDEOGEN_DATASET_CONTAINER`.
2. Existing-name aliases: `AZURE_STORAGE_ACCOUNT`, `AZURE_STORAGE_ACCOUNT_NAME`;
   `AZURE_STORAGE_CONTAINER`, `AZURE_STORAGE_CONTAINER_NAME`, `AZURE_BLOB_CONTAINER`.
3. Private operator file `<IDEOGEN_HOME>/backup_azure_v2.json`.

The settings file contains account/container names, UI enablement and optional
local export root, **not** Azure credentials. Existing `DefaultAzureCredential`
authentication supports the host's managed identity or operator Azure login
where available. The identity needs Storage Blob Data Contributor on the
existing container; metadata-only restores need read permission. Keys, SAS and
connection strings are not newly accepted or sent to the browser.

Configure the verified existing destination (replace uppercase placeholders):

```bash
cd /data/IDEOGEN
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 configure --account EXISTING_ACCOUNT --container EXISTING_CONTAINER --allow-ui
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 connection
```

Alternatively retain existing environment settings and set
`IDEOGEN_DATASET_ALLOW_UI_BACKUP=1`; environment changes need a backend reload,
while private settings are read on each operation. `--no-allow-ui` disables UI
writes. Configuration is operator-only, not a remotely writable API setting.
It never creates a container. The UI receives a connection verdict and safe
container display name; SDK exceptions are sanitized. Private manifests/DBs may
include server secrets already present on this VM: use a private destination,
restricted IAM and encrypted storage; never publish these files to Git.

**Observed on this VM, 2026-10-15:** initial environment/config discovery found
no account/container names. The user then confirmed existing account
`ideogendata` and container `dataset`. They are now saved privately; the
existing DefaultAzureCredential successfully checked the container. No Azure
resource was created. Metadata listing found the old Dataset snapshot and 16
shared objects. Its manifest and existing 2-byte and 4,818-byte objects passed
hash verification. No mass upload or new remote VERIFIED v2 receipt was created.

## BackupRunV2

Version `backup_run_v2` records:

- backup ID, creation/update timestamps, snapshot ID and source Git state;
- status: CREATING_SNAPSHOT → VALIDATING → UPLOADING → VERIFYING_REMOTE →
  VERIFYING_RESTORE → VERIFIED; any failure → FAILED;
- total unique objects/bytes; uploaded/reused objects/bytes; failed objects;
- database/registry counts; account reference and container reference;
- manifest SHA-256, remote verification, bounded restore verification;
- explicit exclusions/pending counts, errors and provenance.

Journals use the existing `<home>/backups/runs_v2/` directory and atomic fsynced
JSON writes. A process lock bounds backup concurrency. Detached backup processes
survive API restarts. Interrupted transfers can be retried with `work ID
--upload`; completed verified objects are reused. Resume is **per object**, not
persisted per-block Azure upload state. A hard-killed process is not restarted
automatically. A new run detects stale journals; the original snapshot remains.

Immutable remote layout:

```text
artifacts/sha256/<first-two>/<sha256>              # existing shared CAS
vm-snapshots/<snapshot_id>/manifest.json           # published after objects
vm-snapshots/<snapshot_id>/recovery.pyz
backup-runs/v2/<backup_id>/<receipt_sha256>.json   # published after restore passes
```

No mutable latest pointer: restore selects the most recent hash-verified
VERIFIED receipt. Backups share identical objects; no automatic deletion or
retention expiry is added. Existing blobs are not uploaded again, but full
streamed SHA verification can still incur read bandwidth/time.

## Contents, live-data safety and exclusions

The portability manifest is the canonical payload (`ideogen_vm_backup_v1`
plus `backup_policy_version: backup_payload_v2`). Artifact identity remains SHA
and logical object key, independent of Azure account URLs.

MUST_BACKUP includes dirty/untracked code and Git bundle, SQLite DBs, native
Dataset JSONLs, source identity and collection/item/worker/job state, reviews /
preferences / performance, ReferenceDNA / ReferenceTimeline, reverse matches /
alignment / EditReceipts, Gold source/manual shorts/annotations and important
current source/reference media and analysis evidence. Original paths and roles
remain mapped in the manifest. Anton/Boxer/Lacy stay reference/regression
archives, not new campaigns. Optional benchmark renders/diagnostics are
separate; environments, weights and build caches are regenerable.

SQLite uses the existing online backup API, integrity check and committed WAL
snapshot. JSONL copying uses the native flock contract. Dependency capture
closes frozen DB/registry artifact references. Large immutable inputs remain
hash-bound and fail transfer if their bytes change. In-progress partial downloads
and coordination files are pending, not valid immutable backup objects. No live
worker files are moved or deleted; valid analysis is never rerun.

Invalid bytes are never uploaded as canonical evidence. CORRUPT and MISSING
objects may be explicitly excluded as REGENERABLE only with recorded analysis
kind/job evidence and retained source media, or a known nonauthoritative work
copy. Original settings/provenance duplicates require the native SQLite payload
to remain present. Empty optional timing diagnostics are labeled OPTIONAL, not
falsely regenerable. Unknown/canonical missing evidence blocks backup. Native
Dataset/collection records are not rewritten to hide missing references.

The snapshot is per-file/per-DB consistent, **not** a transaction across every
system. Take a final delta after active acquisition settles before VM retirement.
A verified backup with declared regeneration does not recreate missing evidence;
regeneration, if later needed, remains explicit and may require compute.

## Operations

Prepare current data without uploading:

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 start --prepare-only
```

Inspect a frozen snapshot without creating a new one:

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 dry-run --manifest /data/ideogen-portability/snapshot-20261015-release/manifest.json
```

It reports unique bytes, remote present/missing objects and upload bytes when
connected, DB/registry counts, pending/excluded evidence and canonical failures.
Existence-only dry-run counts are estimates; actual transfer validates every
reused byte. Without a destination remote counts remain null, never zero.

Start a fresh **full** Azure backup only after reviewing the estimate:

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 start --backend azure
```

To upload an already approved prepared snapshot, use `work BACKUP_ID --upload`.
The normal UI path is **Video Intelligence → Learning → Backups → Check connection
→ Create backup → review measured plan → Start upload**. Old `#dataset/backups`
bookmarks resolve here. Status/history are read from journals. Progress polling
runs only during active work and stops when the panel closes. Technical IDs and
legacy Dataset-only status remain collapsed.

No manual backend or collection restart was performed during this upgrade. A
read-only request to the running API returned `backup_status_v2` and the prepared
snapshot. The UI also handles an older API safely during a future rolling update;
do not restart an active collection solely for this UI change.

## Restore verification and new VM

VERIFIED requires all transferred/reused object SHA checks, manifest hash,
then a maximum 128 MiB restore into a new private directory. The routine checks:

- SQLite integrity and native JSONL contracts;
- the smallest available archived Gold source/manual-reference pair binding;
- sampled ReferenceDNA, ReferenceTimeline and reverse-edit JSON/hash evidence;
- frozen Double Coverage collection counts;
- canonical artifact reference closure, allowing only explicit regeneration gaps.

Absent optional reference modalities are `NOT_AVAILABLE`, not fabricated.
The sample check is **not** a full media playback or complete restoration test.
A failed restore never publishes a VERIFIED receipt.

On a fresh VM with code/installed Python and Azure identity available:

```bash
cd /data/IDEOGEN
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 restore --backend azure --latest --mode metadata-only --output /data/ideogen-restored
# Or restore all valid backed-up files, potentially many GiB:
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 restore --backend azure --latest --mode full --output /data/ideogen-restored-full
```

Configure the same destination first. A verified **v2** receipt is required;
legacy Dataset snapshots use their original restore command. `recovery.pyz`
ships these exact routines so uncommitted backup code can be recovered before
installing the project. Download the relevant snapshot's toolkit using an
authenticated Azure client; install only the existing Azure SDK requirements.
Then `python recovery.pyz backup-v2 configure ...` and
`python recovery.pyz backup-v2 restore --backend azure --latest --mode
metadata-only --output /data/ideogen-restored` work without repository imports.

Restore refuses an existing destination, verifies hashes/sizes/DB integrity,
rebuilds disposable local artifact locators and does not start services. Output
contains `repo/`, `home/`, `manifest.json`, `lazy_objects_v2.json`.
METADATA_ONLY restores code/native metadata and records pending media locators;
it does not automatically fetch missing media when the player opens. FULL
restores valid backed-up media too. Keep stable mount paths on the new VM for
historical absolute-path hints, or explicitly remap them; SHA identity remains
portable. Provision Python/FFmpeg/Node/model caches from the runtime inventory.
Do not launch active RUNNING collection state until restore/operator checks pass.

## Local SSD / cross-cloud

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 configure --local-export-root /mnt/external/ideogen-backup --allow-ui
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 start --backend local --prepare-only
# Review, then explicitly export:
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 work BACKUP_ID --upload
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.backup_v2 restore --backend local --latest --mode full --output /data/ideogen-restored
```

Mount the external disk first; a directory on this same VM is not disaster
protection. Copy the CAS + snapshots + receipts, not just the manifest. Local
and Azure use identical keys/receipts. GCS would implement the same ObjectStore
boundary with generation preconditions; no GCS dependency or migration exists.

## Validation artifacts and limitations

See `artifacts/backup_v2/`: dry-run manifests/results, fresh snapshot journal,
legacy verifier result, real bounded local restore, focused backend/browser/route
tests, production frontend build log, UI screenshots. Screenshot connection /
upload states are explicitly intercepted fixtures, not evidence of Azure access.

The real bounded check restored 15 files / 39,310,674 bytes including Boxer,
SQLite/registry, three registered reference evidence types and Double Coverage
211 items. The exact counts/timestamps are in `real_bounded_restore.json`.
All media bytes were not exported; no production backup was marked VERIFIED.
Full v2 remote/restore verification follows the explicitly approved upload.
The existing Azure container and identity access are healthy; no large upload ran.

### Fresh preflight (2026-10-15)

`fresh_dry_run.json`: 11,644 unique objects / 53,370,056,635 bytes (49.70 GiB),
6 databases, 8 registry files, 75 exclusion records (not 75 unique objects),
23 distinct exclusion hashes including the empty-content hash, 2,715 pending
coordination/partial records, no remaining canonical fatal error. In particular,
22 missing/corrupt registered dependency hashes remain explicit regeneration
requirements. This is not a repair claim. The subsequent Azure metadata-only preflight (`azure_dry_run.json`) found 16
existing objects (455,801,040 bytes) and 11,628 missing objects requiring
52,914,255,595 bytes (49.28 GiB) of uploads. Listing took 196.21 ms. Presence is
an estimate; actual upload verifies every reused object's full SHA. Shared
content is reused across the legacy and v2 manifests.

`real_bounded_restore.json`: 3,609 native artifact references resolve to backed
objects or the 22 explicitly declared regeneration cases. The frozen Double
Coverage record has 211 items, 32 sources, 210 downloaded, 208 analyzed,
9 exact and 74 probable verdicts; RUNNING state is preserved. These are backup
snapshot observations, not newly computed matcher or analysis results.

Generated `artifacts/backup_v2/` reports, manifests and screenshots are ignored by
Git; source/tests/docs remain eligible for the next reviewed checkpoint.

### Operator-confirmed Azure activation

The private destination is now `ideogendata` / `dataset`, UI actions enabled.
`azure_connection.json` records CONNECTED. `azure_legacy_check.json` records real
remote evidence verification. The prepared run is still VALIDATING / awaiting
upload approval; zero v2 verified remote receipts currently exist. Open the
existing Backups panel and review **49.28 GiB new upload** before Start upload.
The local `real_bounded_restore.json` passes; a full Azure v2 backup remains
unverified until transfer and its remote bounded restore both complete.

### Final staged snapshot (supersedes earlier preflight counts)

`final_snapshot_run.json`: backup `backup_20261015T222917_fc9b5e2b4531`,
snapshot `adb25f7c3c87c0a30256f0ea88e85d51c164e9fa969d418ed160665f07b7343b`.
11,901 unique objects / 53,389,030,810 bytes (49.72 GiB); 16 remote objects reused,
11,885 missing / 52,933,229,770 bytes (49.30 GiB) to upload. 6 databases and
8 registry files. 74 exclusion records; 2,970 pending coordination/partial files;
0 canonical blockers. Still awaiting explicit upload approval, not VERIFIED.

The final bounded local restore passed: 15 files / 39,423,431 bytes, 3,626 native
artifact references accounted for, with 22 explicit regeneration dependencies.
Double Coverage remains RUNNING: 211 items, 32 sources, 210 downloaded,
208 analyzed, 9 exact / 85 probable verdicts. No collection mutation is performed
by backup; changing counts reflect the active pipeline's independent progress.
The new Azure full backup has not yet run its post-upload restore check.

### Azure write/read verification

An authorized **89-byte** non-secret immutable CAS probe also passed upload,
remote SHA-256 verification and isolated download/hash verification. Evidence:
`azure_write_read_probe.json`. It is retained as diagnostic evidence, not a
VERIFIED production backup. This confirms both read and write permission to the
existing container. It does not count among the 16 matching snapshot objects,
and no full snapshot upload has started.
