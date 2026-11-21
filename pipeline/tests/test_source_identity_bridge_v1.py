import json

import pytest

from ideogen_pipeline.video_intelligence.identity import (
    SourceEvidence, SourceIdentity, compare_sources, normalize_url,
)
from ideogen_pipeline.video_intelligence.identity_index import build_index, collect_evidence


def source(subsystem="analyzer_job", record_id="job", **kwargs):
    return SourceEvidence(subsystem, record_id, **kwargs)


def test_exact_full_hash_is_verified():
    digest = "a" * 64
    result = compare_sources(source(media_sha256=digest), source("dataset_source", "dataset", media_sha256=digest))
    assert (result.status, result.method) == ("verified", "exact_media_sha256")


def test_exact_platform_id_is_probable_without_byte_match():
    result = compare_sources(source(original_url="https://youtu.be/abc123?t=4"),
                             source("creator_video", "7", original_url="https://youtube.com/shorts/abc123"))
    assert (result.status, result.method) == ("probable", "exact_platform_media_id")
    assert "bytes not independently verified" in result.reason


def test_normalized_url_match_is_probable():
    assert normalize_url("https://youtube.com/watch?v=abc123&feature=share") == "https://www.youtube.com/watch?v=abc123"
    assert normalize_url("https://example.com/video/1?utm_source=x&part=2") == "https://example.com/video/1?part=2"
    result = compare_sources(source(original_url="https://example.com/video/1#share", duration_s=20),
                             source("dataset_source", "d", original_url="https://example.com/video/1", duration_s=20.4))
    assert (result.status, result.method) == ("probable", "normalized_url")
    assert build_index([source(original_url="https://example.com/video/1"),
                        source("dataset_source", "d", original_url="https://example.com/video/1")])["counts"]["identities"] == 2


def test_weak_metadata_does_not_merge():
    records = [source(title="A talk", duration_s=20), source("dataset_source", "d", title="A talk", duration_s=20)]
    index = build_index(records)
    assert index["counts"]["identities"] == 2
    assert index["match_links"][0]["method"] == "weak_metadata"


def test_conflicting_hash_blocks_merge_even_with_same_url():
    records = [source(media_sha256="a" * 64, original_url="https://example.com/v"),
               source("dataset_source", "d", media_sha256="b" * 64, original_url="https://example.com/v")]
    index = build_index(records)
    assert index["counts"]["conflicts"] == 1
    assert index["counts"]["identities"] == 2


def test_same_meaningful_title_with_incompatible_duration_is_conflict():
    result = compare_sources(source(title="Original long interview", duration_s=120),
                             source("dataset_source", "d", title="Original long interview", duration_s=12))
    assert (result.status, result.method) == ("conflict", "metadata_duration_mismatch")


def test_explicit_provenance_links_without_media_hash():
    index = build_index([source(explicit_refs=["creator_video:3"]), source("creator_video", "3")])
    assert index["counts"]["identities"] == 1
    assert index["source_identities"][0]["match_method"] == "explicit_provenance"


def test_serialization_roundtrip_and_duplicate_references():
    identity = SourceIdentity(source_id="bridge_1", analyzer_job_ids=["one"], missing_evidence=["full_media_sha256"])
    assert SourceIdentity.from_dict(json.loads(json.dumps(identity.to_dict()))) == identity
    with pytest.raises(ValueError, match="duplicate analyzer_job_ids"):
        SourceIdentity(source_id="bridge_1", analyzer_job_ids=["one", "one"])
    with pytest.raises(ValueError, match="duplicate subsystem reference"):
        build_index([source(), source()])


def test_missing_evidence_stays_explicit_and_no_bulk_hashing(tmp_path):
    registry = tmp_path / "registry"
    registry.mkdir()
    (registry / "sources_v1.jsonl").write_text(json.dumps({
        "source_id": "d", "source_url": None, "duration_s": 42,
        "media": {"uri": "artifact:sha256:" + "a" * 64, "sha256": "a" * 64},
    }) + "\n")
    records = collect_evidence(registry_root=registry, jobs_db=tmp_path / "missing.db", jobs_root=tmp_path)
    identity = build_index(records)["source_identities"][0]
    assert identity["media_sha256"] == "a" * 64
    assert "available_local_media" in identity["missing_evidence"]
    assert identity["match_status"] == "unresolved"
