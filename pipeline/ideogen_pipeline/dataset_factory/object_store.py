"""Minimal immutable, content-verified object stores for dataset snapshots."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from typing import Protocol

from .registry import sha256_file


def azure_configuration(home=None) -> dict:
    """Operator-owned, identity-only settings; credentials never enter the UI."""
    from .. import config
    path = Path(home or config.home_dir()) / 'backup_azure_v2.json'
    saved = json.loads(path.read_text()) if path.is_file() else {}
    account = os.getenv('IDEOGEN_DATASET_STORAGE_ACCOUNT') or os.getenv('AZURE_STORAGE_ACCOUNT') or os.getenv('AZURE_STORAGE_ACCOUNT_NAME') or saved.get('account')
    container = os.getenv('IDEOGEN_DATASET_CONTAINER') or os.getenv('AZURE_STORAGE_CONTAINER') or os.getenv('AZURE_STORAGE_CONTAINER_NAME') or os.getenv('AZURE_BLOB_CONTAINER') or saved.get('container')
    account = account if isinstance(account, str) and re.fullmatch('[a-z0-9]{3,24}', account) else None
    container = container if isinstance(container, str) and re.fullmatch('[a-z0-9][a-z0-9-]{1,61}[a-z0-9]', container) and '--' not in container else None
    enabled = os.getenv('IDEOGEN_DATASET_ALLOW_UI_BACKUP')
    return {'account': account, 'container': container, 'allow_ui': enabled == '1' if enabled is not None else saved.get('allow_ui', False),
            'local_export_root': saved.get('local_export_root'), 'authentication': 'DefaultAzureCredential'}


def _key(key: str) -> str:
    parts = key.split("/")
    if not parts or any(not part or part in {".", ".."} or "\\" in part for part in parts):
        raise ValueError("invalid object key")
    return key


def artifact_key(digest: str) -> str:
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("invalid SHA-256")
    return f"artifacts/sha256/{digest[:2]}/{digest}"


class ObjectStore(Protocol):
    def exists(self, key: str) -> bool: ...
    def put_if_absent(self, key: str, source: Path, expected_sha256: str) -> bool: ...
    def verify(self, key: str, expected_sha256: str) -> bool: ...
    def download(self, key: str, destination: Path, expected_sha256: str) -> None: ...
    def read_bytes(self, key: str) -> bytes: ...
    def list_keys(self, prefix: str) -> list[str]: ...


class LocalObjectStore:
    """Immutable filesystem backend. A store on this VM is not disaster durable."""

    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        return self.root.joinpath(*_key(key).split("/"))

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def put_if_absent(self, key: str, source: Path, expected_sha256: str) -> bool:
        if sha256_file(source) != expected_sha256:
            raise ValueError(f"local hash mismatch: {key}")
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            self.verify(key, expected_sha256)
            return False
        descriptor, temporary = tempfile.mkstemp(prefix=".upload-", dir=target.parent)
        try:
            with os.fdopen(descriptor, "wb") as output, source.open("rb") as input_file:
                shutil.copyfileobj(input_file, output, 4 * 1024 * 1024)
                output.flush(); os.fsync(output.fileno())
            if sha256_file(temporary) != expected_sha256:
                raise ValueError(f"copy hash mismatch: {key}")
            try:
                os.link(temporary, target)  # Atomic create; never replace an existing object.
                uploaded = True
            except FileExistsError:
                uploaded = False
            self.verify(key, expected_sha256)
            return uploaded
        finally:
            Path(temporary).unlink(missing_ok=True)

    def verify(self, key: str, expected_sha256: str) -> bool:
        path = self._path(key)
        if not path.is_file() or sha256_file(path) != expected_sha256:
            raise ValueError(f"remote hash mismatch or missing object: {key}")
        return True

    def download(self, key: str, destination: Path, expected_sha256: str) -> None:
        self.verify(key, expected_sha256)
        if destination.exists():
            raise FileExistsError(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix=".restore-", dir=destination.parent)
        try:
            with os.fdopen(descriptor, "wb") as output, self._path(key).open("rb") as input_file:
                shutil.copyfileobj(input_file, output, 4 * 1024 * 1024)
                output.flush(); os.fsync(output.fileno())
            if sha256_file(temporary) != expected_sha256:
                raise ValueError(f"restored hash mismatch: {key}")
            os.link(temporary, destination)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def read_bytes(self, key: str) -> bytes:
        path = self._path(key)
        if path.stat().st_size > 32 * 1024 * 1024:
            raise ValueError("snapshot manifest too large")
        return path.read_bytes()

    def list_keys(self, prefix: str) -> list[str]:
        path = self._path(prefix.rstrip('/'))
        return sorted(p.relative_to(self.root).as_posix() for p in path.rglob('*') if p.is_file()) if path.exists() else []


class AzureBlobObjectStore:
    """Azure Blob via DefaultAzureCredential; no key or SAS configuration."""

    def __init__(self, account: str, container: str):
        if not account or not container:
            raise ValueError("Azure dataset storage account and container are required")
        if not re.fullmatch(r"[a-z0-9]{3,24}", account):
            raise ValueError("invalid Azure storage account name")
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{1,61})[a-z0-9]", container) or "--" in container:
            raise ValueError("invalid Azure container name")
        try:
            from azure.identity import DefaultAzureCredential
            from azure.storage.blob import BlobServiceClient
        except ImportError as exc:
            raise RuntimeError("Azure backup requires azure-identity and azure-storage-blob") from exc
        client = BlobServiceClient(account_url=f"https://{account}.blob.core.windows.net",
                                   credential=DefaultAzureCredential())
        self.container = client.get_container_client(container)
        if not self.container.exists():
            raise ValueError("configured Azure dataset container does not exist")

    @classmethod
    def from_environment(cls) -> AzureBlobObjectStore:
        settings = azure_configuration()
        account = settings['account']
        container = settings['container']
        if not account or not container:
            raise ValueError("set IDEOGEN_DATASET_STORAGE_ACCOUNT and IDEOGEN_DATASET_CONTAINER")
        return cls(account, container)

    def _blob(self, key: str):
        return self.container.get_blob_client(_key(key))

    def exists(self, key: str) -> bool:
        return self._blob(key).exists()

    def put_if_absent(self, key: str, source: Path, expected_sha256: str) -> bool:
        if sha256_file(source) != expected_sha256:
            raise ValueError(f"local hash mismatch: {key}")
        blob = self._blob(key)
        if blob.exists():
            self.verify(key, expected_sha256)
            return False
        from azure.core.exceptions import ResourceExistsError
        try:
            with source.open("rb") as stream:
                blob.upload_blob(stream, overwrite=False, metadata={"sha256": expected_sha256},
                                 max_concurrency=1)
            uploaded = True
        except ResourceExistsError:
            uploaded = False
        self.verify(key, expected_sha256)
        return uploaded

    def verify(self, key: str, expected_sha256: str) -> bool:
        blob = self._blob(key)
        properties = blob.get_blob_properties()
        if properties.metadata.get("sha256") != expected_sha256:
            raise ValueError(f"remote metadata hash mismatch: {key}")
        # Metadata alone is insufficient; stream every byte on verification.
        digest = hashlib.sha256()
        for chunk in blob.download_blob(max_concurrency=1).chunks():
            digest.update(chunk)
        if digest.hexdigest() != expected_sha256:
            raise ValueError(f"remote content hash mismatch: {key}")
        return True

    def download(self, key: str, destination: Path, expected_sha256: str) -> None:
        if destination.exists():
            raise FileExistsError(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix=".restore-", dir=destination.parent)
        try:
            digest = hashlib.sha256()
            with os.fdopen(descriptor, "wb") as output:
                for chunk in self._blob(key).download_blob(max_concurrency=1).chunks():
                    output.write(chunk); digest.update(chunk)
                output.flush(); os.fsync(output.fileno())
            if digest.hexdigest() != expected_sha256:
                raise ValueError(f"restored hash mismatch: {key}")
            os.link(temporary, destination)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def read_bytes(self, key: str) -> bytes:
        blob = self._blob(key)
        if blob.get_blob_properties().size > 32 * 1024 * 1024:
            raise ValueError("snapshot manifest too large")
        return blob.download_blob(max_concurrency=1).readall()

    def list_keys(self, prefix: str) -> list[str]:
        return sorted(blob.name for blob in self.container.list_blobs(name_starts_with=_key(prefix.rstrip('/')) + '/'))
