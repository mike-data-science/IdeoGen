"""Capture a human verdict for a frozen experimental render review packet."""

from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..file_hash import sha256_file as _sha

from .review_packet import ISSUE_CATEGORIES, VERSION as PACKET_VERSION

VERSION = "human_review_decision_v1"
STATUSES = frozenset({"approved", "needs_fix", "rejected"})
SEVERITIES = frozenset({"minor", "major", "blocking"})
_HASH = re.compile(r"[0-9a-f]{64}\Z")




@dataclass(frozen=True)
class ReviewIssue:
    category: str
    note: str
    severity: str
    timestamp_s: float | None = None

    def __post_init__(self) -> None:
        if self.category not in ISSUE_CATEGORIES:
            raise ValueError("unknown issue category")
        if self.severity not in SEVERITIES:
            raise ValueError("unknown issue severity")
        if not isinstance(self.note, str) or not self.note.strip():
            raise ValueError("issue note must be nonempty text")
        stamp = self.timestamp_s
        if stamp is not None and (isinstance(stamp, bool) or not isinstance(stamp, (int, float))
                                  or not math.isfinite(stamp) or stamp < 0):
            raise ValueError("issue timestamp must be nonnegative")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> "ReviewIssue":
        if not isinstance(value, dict):
            raise ValueError("review issue must be an object")
        return cls(**value)


@dataclass(frozen=True)
class ReviewDecision:
    schema_version: str
    review_packet_sha256: str
    render_route_sha256: str
    status: str
    issues: list[ReviewIssue]
    reviewer_notes: str
    created_at: str

    def __post_init__(self) -> None:
        if self.schema_version != VERSION:
            raise ValueError(f"review decision requires {VERSION}")
        if not _HASH.fullmatch(self.review_packet_sha256) or not _HASH.fullmatch(self.render_route_sha256):
            raise ValueError("review packet and route hashes must be SHA-256 hex")
        if self.status not in STATUSES:
            raise ValueError("unknown review status")
        if not isinstance(self.issues, list) or any(not isinstance(item, ReviewIssue) for item in self.issues):
            raise ValueError("issues must be review issue records")
        if not isinstance(self.reviewer_notes, str):
            raise ValueError("reviewer_notes must be text")
        try:
            when = datetime.fromisoformat(self.created_at)
        except (TypeError, ValueError) as error:
            raise ValueError("created_at must be an ISO timestamp") from error
        if when.tzinfo is None:
            raise ValueError("created_at must include a timezone")
        if self.status == "needs_fix" and not self.issues:
            raise ValueError("needs_fix requires at least one issue")
        if self.status == "rejected" and not any(item.severity in {"major", "blocking"} for item in self.issues):
            raise ValueError("rejected requires a major or blocking issue")
        if self.status == "approved" and any(item.severity == "blocking" for item in self.issues):
            raise ValueError("approved cannot contain a blocking issue")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> "ReviewDecision":
        if not isinstance(value, dict):
            raise ValueError("review decision must be an object")
        return cls(**{**value, "issues": [ReviewIssue.from_dict(item) for item in value.get("issues", [])]})


def capture_decision(*, review_packet_path: str | Path, status: str,
                     issues: list[ReviewIssue] | None = None, reviewer_notes: str = "",
                     output_path: str | Path | None = None) -> ReviewDecision:
    """Hash the packet and route, then write only a new verdict artifact."""
    packet_path = Path(review_packet_path).resolve()
    output = Path(output_path).resolve() if output_path else packet_path.with_name("review_decision.json")
    if not packet_path.is_file():
        raise FileNotFoundError(packet_path)
    if output.exists():
        raise FileExistsError(f"review decision already exists: {output}")
    packet = json.loads(packet_path.read_text())
    if packet.get("schema_version") != PACKET_VERSION or packet.get("review_status") != "pending_review":
        raise ValueError("input must be a pending Human Review Packet v1")
    provenance = packet.get("provenance") or {}
    route = Path(provenance.get("route_path") or "").resolve()
    if not route.is_file():
        raise FileNotFoundError(f"review packet route is missing: {route}")
    route_hash = _sha(route)
    if route_hash != provenance.get("render_route_sha256"):
        raise ValueError("render route hash differs from review packet provenance")
    decision = ReviewDecision(
        schema_version=VERSION, review_packet_sha256=_sha(packet_path),
        render_route_sha256=route_hash, status=status, issues=issues or [],
        reviewer_notes=reviewer_notes, created_at=datetime.now(timezone.utc).isoformat(),
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(decision.to_dict(), indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    return decision


def _parse_issue(value: str) -> ReviewIssue:
    parts = value.split(":", 3)
    if len(parts) != 4:
        raise ValueError("issue must be CATEGORY:TIMESTAMP:SEVERITY:NOTE")
    category, stamp, severity, note = parts
    return ReviewIssue(category=category, timestamp_s=float(stamp) if stamp else None,
                       severity=severity, note=note)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-packet", required=True)
    parser.add_argument("--status", required=True, choices=sorted(STATUSES))
    parser.add_argument("--issue", action="append", default=[], metavar="CATEGORY:TIMESTAMP:SEVERITY:NOTE")
    parser.add_argument("--notes", default="")
    parser.add_argument("--output")
    args = parser.parse_args()
    try:
        issues = [_parse_issue(item) for item in args.issue]
        decision = capture_decision(review_packet_path=args.review_packet, status=args.status,
                                    issues=issues, reviewer_notes=args.notes, output_path=args.output)
    except (ValueError, FileNotFoundError, FileExistsError) as error:
        parser.error(str(error))
    print(json.dumps({"status": decision.status,
                      "output": str(Path(args.output or Path(args.review_packet).with_name("review_decision.json")).resolve())}))


if __name__ == "__main__":
    main()
