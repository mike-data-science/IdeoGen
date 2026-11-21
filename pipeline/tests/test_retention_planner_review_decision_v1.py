"""Focused human verdict and hash-linkage tests."""

import hashlib
import json

import pytest

from ideogen_pipeline.retention_planner.review_decision import (
    ReviewDecision, ReviewIssue, capture_decision, _parse_issue,
)

HASH = "a" * 64
WHEN = "2026-10-04T00:00:00+00:00"


def decision(status="approved", issues=None):
    return ReviewDecision("human_review_decision_v1", HASH, HASH, status,
                          issues or [], "", WHEN)


@pytest.fixture
def packet(tmp_path):
    route = tmp_path / "render_route.json"
    route.write_text('{"status":"rendered"}\n')
    route_hash = hashlib.sha256(route.read_bytes()).hexdigest()
    path = tmp_path / "review_packet.json"
    path.write_text(json.dumps({"schema_version": "human_review_packet_v1",
                                "review_status": "pending_review",
                                "provenance": {"route_path": str(route),
                                               "render_route_sha256": route_hash}}))
    return path, route


def test_approved_valid_decision():
    assert decision().status == "approved"


def test_needs_fix_requires_issue():
    with pytest.raises(ValueError, match="needs_fix requires"):
        decision("needs_fix")


def test_rejected_requires_major_or_blocking():
    minor = ReviewIssue("framing", "small", "minor")
    with pytest.raises(ValueError, match="major or blocking"):
        decision("rejected", [minor])
    assert decision("rejected", [ReviewIssue("framing", "bad", "major")]).status == "rejected"


def test_invalid_category():
    with pytest.raises(ValueError, match="category"):
        ReviewIssue("quality", "note", "major")


def test_invalid_severity():
    with pytest.raises(ValueError, match="severity"):
        ReviewIssue("framing", "note", "high")


def test_negative_timestamp():
    with pytest.raises(ValueError, match="timestamp"):
        ReviewIssue("framing", "note", "major", -0.1)


def test_approved_blocking_rejected():
    with pytest.raises(ValueError, match="approved cannot"):
        decision("approved", [ReviewIssue("audio_join", "cut", "blocking")])


def test_hash_linkage(packet):
    path, route = packet
    result = capture_decision(review_packet_path=path, status="needs_fix",
                              issues=[ReviewIssue("framing", "outside crop", "major", 0.5)])
    assert result.review_packet_sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert result.render_route_sha256 == hashlib.sha256(route.read_bytes()).hexdigest()
    assert (path.parent / "review_decision.json").is_file()


def test_round_trip():
    original = decision("needs_fix", [ReviewIssue("framing", "outside crop", "major", 0.5)])
    assert ReviewDecision.from_dict(json.loads(json.dumps(original.to_dict()))) == original


def test_no_original_artifacts_mutated(packet):
    path, route = packet
    before = (path.read_bytes(), route.read_bytes())
    capture_decision(review_packet_path=path, status="approved")
    assert (path.read_bytes(), route.read_bytes()) == before


def test_no_evaluation_data_leak(packet):
    path, _ = packet
    capture_decision(review_packet_path=path, status="approved")
    text = (path.parent / "review_decision.json").read_text()
    assert "/gold/" not in text.lower() and "manual_short" not in text.lower()


def test_route_hash_drift_rejected(packet):
    path, route = packet
    route.write_text('{"status":"changed"}\n')
    with pytest.raises(ValueError, match="route hash differs"):
        capture_decision(review_packet_path=path, status="approved")


def test_cli_issue_parser_colons_in_note():
    issue = _parse_issue("framing:0.5:major:Speaker outside crop: opening")
    assert issue.note.endswith("crop: opening") and issue.timestamp_s == 0.5


def test_existing_decision_not_overwritten(packet):
    path, _ = packet
    capture_decision(review_packet_path=path, status="approved")
    with pytest.raises(FileExistsError):
        capture_decision(review_packet_path=path, status="approved")
