# IDEOGEN VM migration runbook v1

## Current readiness

See `artifacts/portability_v1/` for measured inventory, Gold import result,
backup manifest, integrity issues, Azure dry-run readiness and Git checkpoint
report. The local snapshot is preparatory and does not protect against loss of
the VM. Do not delete the VM until an external backup and independent restore
are verified. The Double Coverage worker is left running.

## Exact restore procedure

1. Copy the immutable store and its
   `vm-snapshots/<snapshot_id>/manifest.json` to the recovery machine. The
   manifest is itself content-bound and must come from your private trusted
   backup. For Azure, download that manifest with Azure CLI or the portal first.
2. Bootstrap Python 3.12/Git on a Linux recovery machine. The backup ships
   `vm-snapshots/<snapshot_id>/recovery.pyz`, containing these same restore
   routines. A local restore needs only Python's standard library, including
   `fcntl`; no current Git checkout, ASR/model packages or existing VM are needed.
   Copy that archive and manifest from the private backup first. Azure-direct
   restore additionally needs the existing Azure SDKs and cloud authentication.
3. Restore into a **new empty** directory, never over an active deployment:

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.portability restore --manifest /path/to/manifest.json --backend local --store-root /mnt/external/ideogen-backup --output /data/ideogen-restored
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.dataset_factory.portability check --output /data/ideogen-restored
```

   If the new VM has no current checkout, use the packaged recovery command:

```bash
python3 /mnt/external/ideogen-backup/vm-snapshots/<snapshot_id>/recovery.pyz restore --manifest /mnt/external/ideogen-backup/vm-snapshots/<snapshot_id>/manifest.json --backend local --store-root /mnt/external/ideogen-backup --output /data/ideogen-restored
python3 /mnt/external/ideogen-backup/vm-snapshots/<snapshot_id>/recovery.pyz check --output /data/ideogen-restored
```

   For direct Azure restore, replace `--backend local --store-root ...` with
   `--backend azure` after configuring the account/container and authentication.
   The restore streams bytes, checks sizes/SHA, opens SQLite with integrity_check,
   parses structured metadata, verifies Gold object resolution and reconstructs
   local ArtifactRef locators. Failed integrity makes the command nonzero; services
   are never started automatically. An existing output directory is rejected.
4. Recover history into an empty sibling checkout:

```bash
git clone /data/ideogen-restored/repo/.migration/git.bundle /data/ideogen-recovery-checkout
```

   The restored `repo/` contains the captured working files, including modified
   and untracked files; it is not itself a checkout. Overlay those onto the
   recovered checkout. Apply the manifest's recorded deletions/renames when
   reproducing dirty status; **do not commit automatically**. The original index
   staging state is recorded as status, not replayed. Use `git diff` to review.
5. Once verified, provision the final empty `/data/IDEOGEN` checkout and
   `/data/ideogen` home from those recovered directories. Retain the same
   paths and the `/home/azureuser/.ideogen` symlink where practical. This
   avoids rewriting historical job/media path hints. If paths must change,
   review/rebase path hints separately; the content-hash identity must not change.
6. Restore server secrets privately, reauthenticate cloud access, and rotate
   pairing credentials as needed. Never copy laptop cookies to Azure. Connect
   the existing laptop worker to the new server URL with scoped pairing.
7. Install FFmpeg and the documented runtime/GPU drivers; recreate Python/Node
   dependencies from pins. Preserve `pip_freeze.txt`, Node/Python/FFmpeg versions
   from the readiness report. Redownload compatible model caches only when
   needed; no ASR/source analysis rerun is part of migration verification.
8. Open native Dataset metadata, SourceIdentity, a Gold reference and the
   Double Coverage collection read-only. Confirm media, analysis refs, reviews,
   matches, ReferenceDNA/timelines, job checkpoints and acquisition worker queue
   records resolve. Compare counts to the snapshot, not a later live collection.
9. Only after those checks, start the backend and one worker using the existing
   runbook. Resume persisted jobs rather than create a duplicate collection.
   Do not run old and new servers against the same mutable DB simultaneously.

## Active-run cutover

This task does not pause, restart or alter current scheduling. Online SQLite
backups are transactionally consistent; filesystem/JSONL artifacts can continue
to appear during the snapshot. Repeat inventory → prepare → transfer for a final
delta after the collection finishes or in a separately authorized cutover window.
Copy-once hashes skip prior objects. Verify that no required object is missing
and that integrity problems have either been recovered or explicitly accepted
as known loss. A preserved corrupt object is not repaired evidence.

## Azure → Azure / GCP / local

The account URL is transport configuration, never artifact identity. Move the
same immutable object keys and manifests to a new Azure account, or copy the
store to an external filesystem and use the local adapter on GCP/local machines.
A native GCS adapter can implement the existing ObjectStore interface later;
it is not necessary to restore from a copied local store. Check bytes before
changing the sole durable location and retain the old copy until restore passes.

## Git checkpoint plan

The working tree is heavily dirty and contains important untracked production
modules. HEAD is insufficient. First protect the full dirty tree plus Git bundle
externally. Review workstreams separately: core clipping/Editor Brain; reference
learning/Reverse Engineering; collections/acquisition/laptop worker; Video
Intelligence read projections/UI; portability; graph/docs/research.

Then run focused tests per group and explicitly review file lists. Stage only
source/tests/docs/small contracts/configs; omit native live data, secrets and
large media. Removing already tracked binaries requires a reviewed follow-up
after verified object backup. Do not rewrite Git history while the VM is the
only copy. This task performs no staging, commits, pushes or destructive cleanup.

## Handoff

`docs/ideogen_notion_handoff_v1.json` is a local structured update for the
existing IDEOGEN pages. No Notion update is authorized or performed. Anton,
Boxer and Lacy are reference/regression datasets; Anton/Lovable campaigns are
legacy product focus, not current active campaigns. Preserve their evidence.
