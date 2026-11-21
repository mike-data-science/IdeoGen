"""Content-addressed dataset snapshots, remote verification, and fresh restore."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from .contracts import ArtifactRef
from .object_store import ObjectStore, artifact_key
from .registry import COLLECTIONS, DatasetRegistry, sha256_file

PORTABLE_EXTRA = ("splits_v1.jsonl", "manifest_v1.json", "dataset_summary_v1.json",
                  "dataset_summary_v1.md", "snapshot_manifest_v1.json")
SCHEMA = "dataset_backup_snapshot_v1"
_BATCH_FILE = re.compile(r"^batches/[A-Za-z0-9][A-Za-z0-9._-]{0,127}/(?:manifest_v1\.json|analysis_status_v1\.json|batch_summary\.json|batch_summary\.md|analysis/[A-Za-z0-9][A-Za-z0-9._-]{0,127}/reverse_edit_analysis_v1\.json)$")


def _bytes(value: dict) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()


def _digest(value: dict) -> str:
    return hashlib.sha256(_bytes(value)).hexdigest()


def _walk_refs(value: Any, result: set[str]) -> None:
    if isinstance(value, dict):
        if isinstance(value.get("uri"), str) and value["uri"].startswith("artifact:sha256:"):
            ref = ArtifactRef(value["uri"], value["sha256"], value.get("kind") or "referenced",
                              value.get("object_uri"))
            result.add(ref.sha256)
        for child in value.values(): _walk_refs(child, result)
    elif isinstance(value, list):
        for child in value: _walk_refs(child, result)
    elif isinstance(value, str) and value.startswith("artifact:sha256:"):
        digest = value.rsplit(":", 1)[-1]
        artifact_key(digest)
        result.add(digest)


def _manifest_body(manifest: dict) -> dict:
    return {key: value for key, value in manifest.items() if key != "snapshot_id"}


def validate_manifest(manifest: dict, snapshot_id: str | None = None) -> None:
    _check(manifest, snapshot_id)


def prepare_snapshot(registry: DatasetRegistry) -> dict:
    """Pure inventory: hash every local byte before any upload or registry write."""
    root = registry.root
    # Older registries/snapshots predate repair lineage; absent means no requests, not a new file.
    names = [entry[0] for key, entry in COLLECTIONS.items()
             if key not in {"repair_requests", "calibration_baselines", "observation_reviews", "editing_profiles"} or (root / entry[0]).is_file()] + list(PORTABLE_EXTRA)
    if (root / "batches").exists():
        names.extend(str(path.relative_to(root)) for path in sorted((root / "batches").glob("**/*"))
                     if path.is_file() and _BATCH_FILE.fullmatch(str(path.relative_to(root))))
    missing = [name for name in names if not (root / name).is_file()]
    if missing: raise FileNotFoundError(f"missing portable registry files: {', '.join(missing)}")
    files = {name: {"sha256": sha256_file(root / name), "bytes": (root / name).stat().st_size}
             for name in names}
    referenced: set[str] = set()
    versions: dict[str, list[str]] = {}
    for collection, (name, _, _) in COLLECTIONS.items():
        rows = registry.read(collection)
        versions[collection] = sorted({row["schema_version"] for row in rows})
        _walk_refs(rows, referenced)
    artifacts = {}
    for digest in sorted(referenced):
        reference = ArtifactRef(uri=f"artifact:sha256:{digest}", sha256=digest, kind="snapshot")
        path = registry.resolve_local_asset(reference)  # verifies the full hash
        artifacts[digest] = {"key": artifact_key(digest), "bytes": path.stat().st_size}
    original = json.loads((root / "manifest_v1.json").read_text())
    counts = registry.summary()
    body = {"schema_version": SCHEMA, "created_at": original.get("created_at") or datetime.now(timezone.utc).isoformat(),
            "registry_schema_versions": versions,
            "files": files, "artifacts": artifacts,
            "counts": {key: counts[key] for key in ("sources", "shorts", "training_examples",
                                                      "preference_pairs", "human_edit_logs", "performance_records",
                                                      "repair_requests", "repair_records")},
            "total_bytes": sum(x["bytes"] for x in files.values()) + sum(x["bytes"] for x in artifacts.values())}
    identity = _digest(body)
    body["snapshot_id"] = identity
    for name, item in files.items(): item["key"] = f"snapshots/{identity}/collections/{name}"
    validate_manifest(body)
    return body


def _manifest_body_without_keys(manifest: dict) -> dict:
    body = json.loads(json.dumps(_manifest_body(manifest)))
    for item in body["files"].values(): item.pop("key", None)
    return body


def _snapshot_identity(manifest: dict) -> str:
    return _digest(_manifest_body_without_keys(manifest))


def snapshot_manifest(registry: DatasetRegistry, *, dry_run: bool = False) -> dict:
    manifest = prepare_snapshot(registry)
    if dry_run: return manifest
    path = registry.root / "backups" / manifest["snapshot_id"] / "manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        existing = json.loads(path.read_text())
        if existing != manifest: raise ValueError("snapshot ID already exists with different manifest")
    else:
        with path.open("xb") as stream: stream.write(_bytes(manifest))
    return manifest


def _manifest_key(snapshot_id: str) -> str:
    artifact_key(snapshot_id)
    return f"snapshots/{snapshot_id}/manifest.json"


def _check(manifest: dict, snapshot_id: str | None = None) -> None:
    if manifest.get("schema_version") != SCHEMA or manifest.get("snapshot_id") != _snapshot_identity(manifest):
        raise ValueError("snapshot manifest ID mismatch")
    if snapshot_id and manifest["snapshot_id"] != snapshot_id:
        raise ValueError("requested snapshot ID mismatch")
    allowed = {x[0] for x in COLLECTIONS.values()} | set(PORTABLE_EXTRA)
    if any(name not in allowed and not _BATCH_FILE.fullmatch(name) for name in manifest["files"]):
        raise ValueError("unexpected snapshot file")
    for name, item in manifest["files"].items():
        artifact_key(item["sha256"])
        if item["key"] != f"snapshots/{manifest['snapshot_id']}/collections/{name}":
            raise ValueError("invalid snapshot file key")
    for digest, item in manifest["artifacts"].items():
        if item["key"] != artifact_key(digest): raise ValueError("invalid artifact key")


def backup(registry: DatasetRegistry, store: ObjectStore, *, dry_run: bool = False,
           durable_backend: bool = False) -> dict:
    manifest = snapshot_manifest(registry, dry_run=dry_run)
    _check(manifest)
    entries = [(item["key"], registry.root / name, item["sha256"])
               for name, item in manifest["files"].items()]
    for digest, item in manifest["artifacts"].items():
        ref = ArtifactRef(f"artifact:sha256:{digest}", digest, "snapshot")
        entries.append((item["key"], registry.resolve_local_asset(ref), digest))
    manifest_path = registry.root / "backups" / manifest["snapshot_id"] / "manifest.json"
    manifest_entry = (_manifest_key(manifest["snapshot_id"]), manifest_path,
                      hashlib.sha256(_bytes(manifest)).hexdigest())
    already = sum(store.exists(key) for key, _, _ in [*entries, manifest_entry])
    result = {"snapshot_id": manifest["snapshot_id"], "collections": len(COLLECTIONS),
              "portable_files": len(manifest["files"]), "artifacts": len(manifest["artifacts"]),
              "total_bytes": manifest["total_bytes"], "already_uploaded": already,
              "objects_to_upload": len(entries) + 1 - already, "dry_run": dry_run}
    if dry_run: return result
    try:
        for key, path, digest in entries:
            store.put_if_absent(key, path, digest)
        for key, _, digest in entries: store.verify(key, digest)
        # Publishing the manifest last is the completion marker.
        key, path, digest = manifest_entry
        store.put_if_absent(key, path, digest)
        verify_backup(store, manifest["snapshot_id"])
    except Exception:
        if durable_backend: _set_status(registry.root, "remote_upload_incomplete", manifest["snapshot_id"])
        raise
    if durable_backend: _set_status(registry.root, "remote_verified", manifest["snapshot_id"])
    result["verified"] = True
    result["backup_status"] = "remote_verified" if durable_backend else "local_test_verified_not_durable"
    return result


def verify_backup(store: ObjectStore, snapshot_id: str) -> dict:
    raw = store.read_bytes(_manifest_key(snapshot_id))
    manifest = json.loads(raw)
    _check(manifest, snapshot_id)
    for item in manifest["files"].values(): store.verify(item["key"], item["sha256"])
    for digest, item in manifest["artifacts"].items(): store.verify(item["key"], digest)
    return manifest


def restore(store: ObjectStore, snapshot_id: str, output: str | Path,
            *, artifacts: bool = True) -> dict:
    output = Path(output)
    if output.exists(): raise FileExistsError(f"restore output already exists: {output}")
    manifest = verify_backup(store, snapshot_id)
    output.mkdir(parents=True)
    registry_root = output / "registry"
    cache_root = output / "artifacts"
    registry_root.mkdir()
    for name, item in manifest["files"].items():
        store.download(item["key"], registry_root / name, item["sha256"])
    restored = 0
    if artifacts:
        registry = DatasetRegistry(registry_root)
        for digest, item in manifest["artifacts"].items():
            ref = ArtifactRef(f"artifact:sha256:{digest}", digest, "restored")
            destination = cache_root / digest[:2] / digest
            store.download(item["key"], destination, digest)
            registry.register_local_asset(ref, destination)
            restored += 1
    (output / "snapshot_manifest.json").write_bytes(_bytes(manifest))
    loaded = DatasetRegistry(registry_root).summary()
    for source, target in (("sources", "sources"), ("shorts", "shorts"),
                           ("training_examples", "training_examples"), ("preference_pairs", "preference_pairs"),
                           ("human_edit_logs", "human_edit_logs"), ("performance_records", "performance_records")):
        if loaded[target] != manifest["counts"][source]: raise ValueError("restored registry count mismatch")
    for key in ("repair_requests", "repair_records"):
        if loaded[key] != manifest["counts"].get(key, 0):
            raise ValueError("restored repair count mismatch")
    return {"snapshot_id": snapshot_id, "registry": str(registry_root),
            "artifacts_restored": restored, "artifacts_expected": len(manifest["artifacts"]),
            "collections_loaded": len(COLLECTIONS), "hash_verified": True}


def mark_restore_verified(registry: DatasetRegistry, snapshot_id: str) -> None:
    local_manifest = registry.root / "backups" / snapshot_id / "manifest.json"
    if not local_manifest.is_file():
        raise FileNotFoundError("restored snapshot is not linked to this registry")
    _check(json.loads(local_manifest.read_text()), snapshot_id)
    _set_status(registry.root, "restore_verified", snapshot_id)


def _set_status(root: Path, status: str, snapshot_id: str) -> None:
    for name, field in (("manifest_v1.json", "media_backup_status"),
                        ("dataset_summary_v1.json", "backup_status")):
        path = root / name
        data = json.loads(path.read_text())
        data[field] = status
        data["backup_snapshot_id"] = snapshot_id
        path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
