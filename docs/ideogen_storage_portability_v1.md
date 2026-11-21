# IDEOGEN storage portability v1

## Canonical boundary

The repository alone is not IDEOGEN. Protect both `/data/IDEOGEN` and
`/data/ideogen` (`/home/azureuser/.ideogen` currently points to the latter).
The active Analyzer uses `/data/ideogen/db.sqlite3` and the native Dataset
registry at `/data/IDEOGEN/data/dataset_registry/ideogen_dataset`.

Canonical evidence comprises native Dataset JSONLs, human labels/preferences/
edits/performance, SourceIdentity and Library intake records, collection/item and
acquisition worker/job tables, source media, reference media, and the exact analysis
artifacts bound to those records. Existing registry summaries can be stale;
they are not the authority over current append-only records.

`dataset_factory.object_store.ObjectStore` already provides local and Azure
implementations. This task reuses it; there is no new store or database. Identity
is `artifact:sha256:<digest>`, independent of account or provider. Local Analyzer
cache paths remain `objects/<first-two>/<digest>`. Backup object keys remain the
existing `artifacts/sha256/<first-two>/<digest>` contract. Different physical
prefixes do not change artifact identity. Local cache locators are disposable.

The VM manifest maps each root-relative path to its content hash, size, logical
category, priority, object key, and current local source hint. Root labels are
`repo`, `home`, and optional `model_cache`. A new provider needs the existing
`exists/put_if_absent/verify/download/read_bytes` interface. A future GCS adapter
would use create-if-absent generation preconditions, streamed hash verification,
and the identical keys; no GCS implementation or dependency is added here.

## What belongs where

| Data | Git | Private object storage | Recovery |
|---|---|---|---|
| Code, tests, docs, schemas, examples, dependency pins | Yes | Working-tree snapshot and Git bundle too | Restore dirty/untracked work as well as HEAD |
| Reviewed, small example manifests | Yes | Yes | Keep sensitive/live metadata out of public repositories |
| Live jobs DB, worker tokens/hashes, registry JSONLs, reviews | No new live dumps | MUST_BACKUP | SQLite online backup; append-only JSONL snapshot |
| Source/reference media, registered analysis objects | No | MUST_BACKUP | Exact SHA-256, never account URLs as identity |
| Gold annotations, verified pair evidence, DNA/timelines/receipts | Small contracts only | MUST_BACKUP | Preserve evidence/trust, do not infer approval |
| Useful benchmark renders, historical experiments, corruption receipts | No large payloads | SHOULD_BACKUP | Review before discarding |
| Model weights, virtualenv, Node dependencies, graph/build caches | No | Optional | REGENERABLE; preserve model IDs and package versions |
| Browser cookies, passwords, Azure login tokens | Never | Do not collect from laptop | Reauthenticate locally after migration |
| Server config/pairing files already on this VM | Never | Restricted private backup | Contains secrets; rotate pairing/worker credentials when appropriate |

Existing tracked videos/audio are **still tracked** despite the new ignore rules.
No `git rm`, history rewriting, staging or committing is performed. Remove them
from future Git checkpoints only after a separately verified durable backup and
an explicit review. Do not automatically remove authoritative Gold JSON/scripts.

## Inventory and classification

Run from the repository:

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.portability inventory --output artifacts/portability_v1/inventory.json --model-cache /data/cache
```

`inventory.json` lists every regular file under these roots, full hashes for
stable files, observed errors/changes, logical and unique-inode byte totals,
largest 100, zero-byte paths, seven-day-old temporary files, ignored/tracked
flags, symlinks, and SHA duplicate groups. Symlink destinations are recorded,
not silently followed. Duplicate paths may be hard links; their logical sizes
must not be mistaken for recoverable disk savings. Zero-length lockfiles and
empty append-only collections are not automatically corrupt. Hash-addressed
objects with zero/mismatching bytes are explicitly CORRUPT.

For a delta inventory, pass `--previous artifacts/portability_v1/inventory.json`.
Unchanged size/mtime entries reuse the prior hash and explicitly record
`UNCHANGED_STAT_CACHE`; changed/new files are fully hashed. This is an inventory
optimization, not a fresh integrity proof. Actual transfers always verify bytes.

`cleanup_candidates.json` groups SAFE_NOW (rebuildable Python/test caches), REVIEW_FIRST
(models, temp/experiment/render/duplicate paths) and KEEP (canonical evidence,
including corruption). SAFE_NOW is classification, not deletion authorization.
Active temporary files, deployed frontend builds and installed environments still require operator review.
Nothing in this tool deletes original data.

## Reference/regression Gold archive

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.portability import-gold
```

This imports Antonv1, Boxerv1 and Lacyv1 source/manual/final-only reference media,
small annotations and analysis evidence, plus corresponding DNA/timeline/
receipt/calibration JSONs into the **existing canonical** `Assets` store.
`reference_datasets/gold_v1.json` maps original paths/roles to ArtifactRefs and
marks usage REFERENCE/REGRESSION. It is an archive index, not a second learning
registry. Reviews, alignment classifications and eligible operations remain in
their native evidence; no generated approval or Tier-A promotion is inferred.
The earlier isolated acceptance registry remains untouched and is backed up too.

Old Gold folders remain in place. Experimental render/video/audio intermediates
are excluded from this canonical Gold import; they remain inventoried and
SHOULD_BACKUP. The full VM snapshot additionally preserves shared experiment
JSONs, native human reviews, and all older authoritative Gold paths.

## Snapshot and copy-once backup

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.portability prepare --inventory artifacts/portability_v1/inventory.json --output /data/ideogen-portability/snapshot-20261015-release
```

Preparation creates a mode-0700 private directory. SQLite's online backup API
captures committed WAL pages and checks DB integrity without pausing writers.
Small files are copied, fsynced and hashed; JSONL uses the writer's flock contract
and complete-line validation. A Git bundle preserves history; dirty/untracked
source files and Git status preserve the working state independently of HEAD.
Large stable originals remain hash-bound inputs until transfer. A changed file
fails hash validation rather than silently replacing the intended snapshot.
Malformed/zero-byte evidence is retained with an explicit readiness problem.

The snapshot is per-file/per-DB consistent, **not** an application-wide atomic
transaction. A final delta snapshot after active acquisition settles is required
before retiring this VM. Keep current stable mount paths on the replacement VM
to preserve historical absolute-path hints; logical identity remains portable.
Preparation closes the frozen DB/registry's artifact references: newly completed
objects missed by the initial inventory are copied only after exact hash
verification. Missing/corrupt dependencies stay explicit, without chasing new
live DB updates or rerunning analysis.

### Local/external SSD

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.portability transfer --manifest /data/ideogen-portability/snapshot-20261015-release/manifest.json --backend local --store-root /mnt/external/ideogen-backup --dry-run
# Run only with the external disk actually mounted:
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.portability transfer --manifest /data/ideogen-portability/snapshot-20261015-release/manifest.json --backend local --store-root /mnt/external/ideogen-backup
```

The portable package is `artifacts/sha256/...` plus
`vm-snapshots/<snapshot_id>/manifest.json`. It includes databases and registry
snapshots as ordinary immutable objects; restore reconstructs their named paths.
The same directory also contains `recovery.pyz`, an isolated Linux/standard-library
restore toolkit built from the existing modules; an old Git HEAD is not required
to bootstrap recovery of current untracked code.
All entries are SHA-verified; the manifest is published last. Repeating transfer
skips verified existing objects. A backup on the VM's `/data` disk is **not**
disaster recovery.

### Azure (prepared, never bulk-started by this task)

Set `IDEOGEN_DATASET_STORAGE_ACCOUNT` and `IDEOGEN_DATASET_CONTAINER` for an
existing **private** container and authenticate `DefaultAzureCredential`.
The existing SDKs are installed. No account keys/cookies are written by the tool.

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.portability transfer --manifest /data/ideogen-portability/snapshot-20261015-release/manifest.json --backend azure --dry-run
# Exact bulk upload command, for operator approval:
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.portability transfer --manifest /data/ideogen-portability/snapshot-20261015-release/manifest.json --backend azure
```

Dry-run checks object existence only; it does not claim remote content validity.
Actual transfer verifies SHA-256 locally and streams remote verification. Conflicting
objects are never overwritten. Resume is at completed-object granularity; Azure
SDK handles transient chunk retries, but restarting a process can restart the
current individual object. Use storage-native replication/retention and a second
account/provider copy to protect against account deletion. Metadata/private token
tables require restricted access and encryption at rest; no client-side encryption
implementation is claimed.

## Known safety limits

Never retire the VM based on an inventory or dry-run. Require verified external
transfer **and** restore check. Existing corrupt registered objects remain a
separate recovery problem, even if their corrupt bytes were safely archived.
VM replacement does not restore laptop-local browser sessions; those stay on
the laptop. Installer/model caches are regenerable, not guaranteed available
forever: preserve pinned versions and any irreplaceable custom weights separately.
