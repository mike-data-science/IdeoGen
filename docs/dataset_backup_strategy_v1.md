# Dataset backup and VM-loss recovery v1

The metadata registry is only locally staged today. Its hash-addressed references make records portable, but **the sample media and job artifacts are not durable until they are copied to object storage and verified**. No upload is performed by Dataset Factory v1.

## Storage boundary

- Git: dataset code, schemas, tests, documentation and small reviewed manifests/JSONL snapshots. No MP4, extracted audio, frame cache or credentials.
- Object storage (Azure Blob or equivalent): source videos, finished shorts, source ASR/diarization/semantic artifacts, edit timelines, extracted audio/frames and immutable registry snapshots. Use a private versioned container with lifecycle policy and restricted write access.
- Logical key: `artifacts/sha256/<first-two-hex>/<full-sha256>`; each manifest entry records kind, hash, bytes, optional object URI and upload verification time. Copy-once objects are immutable. New analyses and human corrections receive new hashes and records.
- A snapshot manifest records the JSONL file hashes and every referenced artifact hash. A snapshot is marked durable only after all objects and the manifest verify by full SHA-256. Local paths are hints, never keys.
- `local_cache_index_v1.jsonl` maps logical hashes to paths on the current VM. It is ignored by Git, excluded from portable snapshots, and can be rebuilt from downloaded objects after recovery.

## Recovery after VM deletion

1. Clone Git at the recorded commit and restore the latest verified registry snapshot manifest.
2. Download the manifest's JSONL and required media/artifacts from object storage into a new local cache.
3. Verify each downloaded object's full SHA-256 and each JSONL snapshot hash. Abort on missing or mismatched objects.
4. Rebuild local indexes from JSONL; logical IDs and hashes stay unchanged. Recompute deterministic source-level splits only if no frozen split manifest exists.
5. Run a small read-only sample check of source, short, EditTimeline and review provenance before resuming extraction.

Keep a second region/account copy or storage-native replication for deletion and account failure. Protect snapshots from accidental overwrite; test recovery periodically. Current `media_backup_status: local_only_not_durable` in the v1 manifest is intentional and must remain until a verified upload is configured.

## Dataset Factory v1 commands

Run from the repository with `PYTHONPATH=pipeline` and the package CLI. Every artifact is stored at `artifacts/sha256/<first-two>/<full-hash>`. Portable registry files are stored under `snapshots/<snapshot-id>/collections/`, and the immutable snapshot manifest is published last. The snapshot ID hashes its portable inventory, including file and artifact hashes. A backup verifies local bytes before upload and remote bytes after upload. Existing keys are reused only when their bytes match.

```bash
python -m ideogen_pipeline.dataset_factory.cli --registry data/dataset_registry/ideogen_dataset snapshot --dry-run
python -m ideogen_pipeline.dataset_factory.cli --registry data/dataset_registry/ideogen_dataset backup --backend azure --dry-run
python -m ideogen_pipeline.dataset_factory.cli --registry data/dataset_registry/ideogen_dataset backup --backend azure
python -m ideogen_pipeline.dataset_factory.cli --registry data/dataset_registry/ideogen_dataset verify-backup --backend azure --snapshot-id <snapshot-id>
python -m ideogen_pipeline.dataset_factory.cli --registry data/dataset_registry/ideogen_dataset restore --backend azure --snapshot-id <snapshot-id> --output /new/empty/recovery-dir
```

Configure `IDEOGEN_DATASET_STORAGE_ACCOUNT` and `IDEOGEN_DATASET_CONTAINER` in the environment and install `azure-identity` plus `azure-storage-blob`. The container must already exist. Azure uses `DefaultAzureCredential`; no account key or SAS token is written to code or artifacts. The local test backend uses `--backend local --store-root /path/to/store` with the same commands. It tests mechanics but **does not protect against VM loss when stored on the same VM**.

`--dry-run` writes nothing and reports counts, bytes, already uploaded objects and required uploads. `restore` refuses an existing output directory. It verifies every remote hash, restores metadata and media to the new directory, rebuilds `local_cache_index_v1.jsonl`, verifies all restored hashes, and loads `DatasetRegistry`. `--metadata-only` restores just metadata, without claiming full recovery. Only an Azure backup that passes full remote verification can set `remote_verified`; only a full Azure restore test can set `restore_verified`. Partial Azure upload sets `remote_upload_incomplete` and never publishes a completion manifest.
