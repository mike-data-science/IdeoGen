"""Shared file identity remains compatible with persisted SHA-256 references."""

import hashlib
import importlib

import pytest

from ideogen_pipeline.file_hash import sha256_file


@pytest.mark.parametrize("payload", [b"", b"hello\x00world", bytes(range(256)) * 8193])
def test_content_identity_for_paths_and_strings(tmp_path, payload):
    path = tmp_path / "media.bin"
    path.write_bytes(payload)
    expected = hashlib.sha256(payload).hexdigest()
    assert sha256_file(path) == sha256_file(str(path)) == expected


def test_missing_files_are_not_assigned_an_identity(tmp_path):
    with pytest.raises(FileNotFoundError):
        sha256_file(tmp_path / "missing.mp4")


@pytest.mark.parametrize("module,name", [
    ("adapters", "_hash"), ("input_adapter", "_hash"),
    ("orchestrator", "_hash"), ("render_sidecar", "_hash"),
    ("review_packet", "_sha"), ("review_decision", "_sha"),
    ("framing", "_sha"), ("framing_timeline_adapter", "_sha"),
    ("sidecar", "_sha256"), ("planner_safety_pass_v1", "sha256"),
    ("context_minimality_v1", "sha256"), ("variant_decision_planner_v1", "sha256"),
])
def test_existing_planner_import_contracts(module, name):
    legacy = importlib.import_module("ideogen_pipeline.retention_planner." + module)
    assert getattr(legacy, name) is sha256_file
