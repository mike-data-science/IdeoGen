"""Focused immutable backup and restore tests; no cloud account required."""

import json
from pathlib import Path

import pytest

from ideogen_pipeline.dataset_factory.backup import (backup, prepare_snapshot, restore,
                                                        snapshot_manifest, verify_backup)
from ideogen_pipeline.dataset_factory.contracts import ShortRecord, SourceRecord
from ideogen_pipeline.dataset_factory.object_store import (AzureBlobObjectStore,
                                                               LocalObjectStore, artifact_key)
from ideogen_pipeline.dataset_factory.registry import (COLLECTIONS, DatasetRegistry,
                                                          artifact_ref, sha256_file)
from ideogen_pipeline.dataset_factory.batches import create_batch, add_short


def _registry(tmp_path: Path):
    root = tmp_path / "registry"
    registry = DatasetRegistry(root)
    source_media = tmp_path / "source.bin";source_media.write_bytes(b"source media")
    short_media = tmp_path / "short.bin";short_media.write_bytes(b"finished short")
    source = SourceRecord("source_record_v1", "source_one", artifact_ref(source_media, "source_video"),
                          30, 30, [1920, 1080], "en", None, {}, "2026-01-01T00:00:00Z")
    short = ShortRecord("short_record_v1", "short_one", "source_one",
                        artifact_ref(short_media, "short_video"), 5, "human", None, None, None,
                        None, "ingested", "2026-01-01T00:00:00Z")
    registry.append("sources", source);registry.append("shorts", short)
    for path in (source_media, short_media):
        registry.register_local_asset(artifact_ref(path, "media"), path)
    for name, _, _ in COLLECTIONS.values():
        registry.path(next(k for k, v in COLLECTIONS.items() if v[0] == name)).touch(exist_ok=True)
    (root / "splits_v1.jsonl").write_text('{"source_id":"source_one","split":"train"}\n')
    (root / "manifest_v1.json").write_text(json.dumps({"created_at":"2026-01-01T00:00:00Z",
                                                       "media_backup_status":"local_only_not_durable"}))
    (root / "dataset_summary_v1.json").write_text(json.dumps(registry.summary()))
    (root / "dataset_summary_v1.md").write_text("# Summary\n")
    (root / "snapshot_manifest_v1.json").write_text('{}\n')
    return registry, source_media


def test_content_addressed_key_and_invalid_key():
    assert artifact_key("a" * 64) == "artifacts/sha256/aa/" + "a" * 64
    with pytest.raises(ValueError): artifact_key("broken")


def test_snapshot_deterministic_and_excludes_local_cache(tmp_path):
    registry, _ = _registry(tmp_path)
    first = prepare_snapshot(registry);second = prepare_snapshot(registry)
    assert first == second
    assert "local_cache_index_v1.jsonl" not in first["files"]
    assert len(first["artifacts"]) == 2
    assert snapshot_manifest(registry)["snapshot_id"] == first["snapshot_id"]


def test_batch_metadata_is_portable_in_new_snapshot(tmp_path):
    registry, _ = _registry(tmp_path)
    create_batch(registry, batch_id="batch_1", source_id="source_one")
    add_short(registry, batch_id="batch_1", short_id="future_short", url="https://example.invalid/short", origin="unknown")
    snapshot = prepare_snapshot(registry)
    assert "batches/batch_1/manifest_v1.json" in snapshot["files"]
    store = LocalObjectStore(tmp_path / "objects")
    result = backup(registry, store)
    restore(store, result["snapshot_id"], tmp_path / "restored")
    assert (tmp_path / "restored/registry/batches/batch_1/manifest_v1.json").is_file()


def test_duplicate_upload_is_skipped_and_verified(tmp_path):
    source = tmp_path / "blob";source.write_bytes(b"same content")
    store = LocalObjectStore(tmp_path / "objects")
    digest = sha256_file(source);key = artifact_key(digest)
    assert store.put_if_absent(key, source, digest)
    assert not store.put_if_absent(key, source, digest)
    assert store.verify(key, digest)


def test_local_hash_mismatch_aborts_before_upload(tmp_path):
    registry, media = _registry(tmp_path)
    media.write_bytes(b"modified bytes")
    store = LocalObjectStore(tmp_path / "objects")
    with pytest.raises(FileNotFoundError): backup(registry, store)
    assert not any(store.root.rglob("*"))


def test_local_roundtrip_and_registry_load(tmp_path):
    registry, _ = _registry(tmp_path)
    store = LocalObjectStore(tmp_path / "objects")
    preview = backup(registry, store, dry_run=True)
    assert preview["objects_to_upload"] == preview["portable_files"] + 2 + 1
    assert not (registry.root / "backups").exists()
    assert not store.root.exists()
    result = backup(registry, store)
    assert result["backup_status"] == "local_test_verified_not_durable"
    assert result["snapshot_id"] == preview["snapshot_id"]
    assert backup(registry, store)["objects_to_upload"] == 0
    assert verify_backup(store, result["snapshot_id"])["snapshot_id"] == result["snapshot_id"]
    restored = restore(store, result["snapshot_id"], tmp_path / "fresh")
    assert restored["artifacts_restored"] == 2 and restored["hash_verified"]
    assert DatasetRegistry(tmp_path / "fresh" / "registry").summary()["sources"] == 1
    assert (tmp_path / "fresh" / "registry" / "local_cache_index_v1.jsonl").exists()
    with pytest.raises(FileExistsError): restore(store, result["snapshot_id"], tmp_path / "fresh")
    assert json.loads((registry.root / "manifest_v1.json").read_text())["media_backup_status"] == "local_only_not_durable"


def test_partial_upload_never_publishes_manifest_or_success(tmp_path):
    registry, _ = _registry(tmp_path)
    class FailingStore(LocalObjectStore):
        calls = 0
        def put_if_absent(self, key, source, digest):
            self.calls += 1
            if self.calls == 2: raise OSError("simulated network failure")
            return super().put_if_absent(key, source, digest)
    store = FailingStore(tmp_path / "objects")
    with pytest.raises(OSError): backup(registry, store, durable_backend=True)
    assert not list(store.root.rglob("manifest.json"))
    assert json.loads((registry.root / "manifest_v1.json").read_text())["media_backup_status"] == "remote_upload_incomplete"


def test_restore_rejects_remote_corruption(tmp_path):
    registry, _ = _registry(tmp_path)
    store = LocalObjectStore(tmp_path / "objects")
    result = backup(registry, store)
    digest = next(iter(prepare_snapshot(registry)["artifacts"]))
    store._path(artifact_key(digest)).write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="hash mismatch"):
        restore(store, result["snapshot_id"], tmp_path / "fresh")
    assert not (tmp_path / "fresh").exists()


def test_azure_configuration_and_no_credentials_in_manifest(tmp_path, monkeypatch):
    monkeypatch.setenv('IDEOGEN_HOME', str(tmp_path / 'isolated-home'))
    for name in ('IDEOGEN_DATASET_STORAGE_ACCOUNT', 'IDEOGEN_DATASET_CONTAINER',
                 'AZURE_STORAGE_ACCOUNT', 'AZURE_STORAGE_ACCOUNT_NAME', 'AZURE_STORAGE_CONTAINER',
                 'AZURE_STORAGE_CONTAINER_NAME', 'AZURE_BLOB_CONTAINER'):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValueError, match="IDEOGEN_DATASET_STORAGE_ACCOUNT"):
        AzureBlobObjectStore.from_environment()
    with pytest.raises(ValueError, match="invalid Azure storage account"):
        AzureBlobObjectStore("bad/account", "valid-container")
    registry, _ = _registry(tmp_path)
    manifest = prepare_snapshot(registry)
    serialized = json.dumps(manifest)
    assert "credential" not in serialized.lower() and "local_cache_index" not in serialized
    assert str(tmp_path) not in serialized
