"""Conservative, versioned links between existing source records."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import math
import re
from urllib.parse import parse_qs, parse_qsl, urlencode, urlparse, urlunparse

VERSION = "source_identity_v1"
STATUSES = {"verified", "probable", "unresolved", "conflict"}
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def normalize_url(value: str | None) -> str | None:
    if not value:
        return None
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    host = parsed.hostname.lower().removeprefix("www.")
    path = parsed.path.rstrip("/") or "/"
    if host in {"youtube.com", "m.youtube.com", "youtu.be"}:
        video_id = (path.split("/")[1] if host == "youtu.be" and len(path.split("/")) > 1 else
                    parse_qs(parsed.query).get("v", [None])[0] if path == "/watch" else
                    path.split("/")[2] if path.startswith(("/shorts/", "/live/")) and len(path.split("/")) > 2 else None)
        if video_id:
            return f"https://www.youtube.com/watch?v={video_id}"
    # Preserve unknown query parameters: some identify media rather than track clicks.
    query = urlencode(sorted((key, val) for key, val in parse_qsl(parsed.query, keep_blank_values=True)
                           if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid", "si"}))
    return urlunparse(("https", host, path, "", query, ""))


def platform_identity(url: str | None) -> tuple[str | None, str | None]:
    normalized = normalize_url(url)
    if not normalized:
        return None, None
    parsed = urlparse(normalized)
    host = parsed.hostname or ""
    if host == "www.youtube.com":
        return "youtube", parse_qs(parsed.query).get("v", [None])[0]
    if host == "tiktok.com" or host.endswith(".tiktok.com"):
        match = re.search(r"/video/(\d+)", parsed.path)
        return "tiktok", match.group(1) if match else None
    if host == "instagram.com" or host.endswith(".instagram.com"):
        match = re.search(r"/(?:reel|p)/([^/]+)", parsed.path)
        return "instagram", match.group(1) if match else None
    return None, None


@dataclass
class SourceEvidence:
    subsystem: str
    record_id: str
    media_sha256: str | None = None
    original_url: str | None = None
    platform: str | None = None
    platform_media_id: str | None = None
    creator_id: str | None = None
    duration_s: float | None = None
    local_media_ref: str | None = None
    durable_artifact_ref: str | None = None
    title: str | None = None
    explicit_refs: list[str] = field(default_factory=list)
    provenance: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.subsystem not in {"analyzer_job", "dataset_source", "creator_video", "project", "library_source"} or not self.record_id:
            raise ValueError("source evidence requires a known subsystem and record ID")
        if self.media_sha256 and not SHA256.fullmatch(self.media_sha256):
            raise ValueError("media_sha256 must be a full SHA-256")
        if self.duration_s is not None and (not math.isfinite(self.duration_s) or self.duration_s <= 0):
            raise ValueError("invalid source duration")
        self.original_url = normalize_url(self.original_url)
        inferred_platform, inferred_id = platform_identity(self.original_url)
        self.platform = self.platform or inferred_platform
        self.platform_media_id = self.platform_media_id or inferred_id

    @property
    def ref(self) -> str:
        return f"{self.subsystem}:{self.record_id}"


@dataclass(frozen=True)
class MatchResult:
    status: str
    method: str
    reason: str


def compare_sources(left: SourceEvidence, right: SourceEvidence) -> MatchResult:
    if left.ref == right.ref:
        raise ValueError("cannot compare a record with itself")
    explicit = right.ref in left.explicit_refs or left.ref in right.explicit_refs
    same_platform_id = bool(left.platform and left.platform == right.platform and
                            left.platform_media_id and left.platform_media_id == right.platform_media_id)
    same_url = bool(left.original_url and left.original_url == right.original_url)
    if left.media_sha256 and right.media_sha256 and left.media_sha256 != right.media_sha256:
        if explicit or same_platform_id or same_url:
            return MatchResult("conflict", "different_media_sha256", "Shared identity evidence points to different media bytes")
        return MatchResult("unresolved", "different_media_sha256", "Different media without a shared identifier")
    if left.media_sha256 and left.media_sha256 == right.media_sha256:
        return MatchResult("verified", "exact_media_sha256", "Full media hashes match")
    duration_ok = (left.duration_s is None or right.duration_s is None or
                   abs(left.duration_s - right.duration_s) <= max(1.0, 0.01 * max(left.duration_s, right.duration_s)))
    if (same_platform_id or same_url) and not duration_ok:
        return MatchResult("conflict", "duration_mismatch", "Shared media identifier has incompatible durations")
    if explicit:
        return MatchResult("verified", "explicit_provenance", "Existing record explicitly references the other record")
    if same_platform_id:
        return MatchResult("probable", "exact_platform_media_id", "Same platform item; media bytes not independently verified")
    if same_url and duration_ok:
        return MatchResult("probable", "normalized_url", "URL matches; full media identity is unverified")
    title = left.title.casefold().strip() if left.title else ""
    if title and title not in {"media", "video", "untitled"} and right.title and title == right.title.casefold().strip():
        if not duration_ok:
            return MatchResult("conflict", "metadata_duration_mismatch", "Same title has incompatible durations")
        return MatchResult("unresolved", "weak_metadata", "Title and duration cannot verify identity")
    return MatchResult("unresolved", "insufficient_evidence", "No reliable shared identity evidence")


@dataclass
class SourceIdentity:
    source_id: str
    media_sha256: str | None = None
    normalized_original_url: str | None = None
    platform: str | None = None
    platform_media_id: str | None = None
    creator_ids: list[str] = field(default_factory=list)
    duration_s: float | None = None
    local_media_refs: list[str] = field(default_factory=list)
    durable_artifact_refs: list[str] = field(default_factory=list)
    analyzer_job_ids: list[str] = field(default_factory=list)
    dataset_source_ids: list[str] = field(default_factory=list)
    creator_research_ids: list[str] = field(default_factory=list)
    project_ids: list[str] = field(default_factory=list)
    library_source_ids: list[str] = field(default_factory=list)
    match_status: str = "unresolved"
    match_method: str | None = None
    confidence: str = "low"
    missing_evidence: list[str] = field(default_factory=list)
    provenance: dict = field(default_factory=dict)
    schema_version: str = VERSION

    def __post_init__(self) -> None:
        if self.schema_version != VERSION or not self.source_id:
            raise ValueError("invalid source identity version or ID")
        if self.match_status not in STATUSES or self.confidence not in {"high", "medium", "low"}:
            raise ValueError("invalid identity status or confidence")
        if self.media_sha256 and not SHA256.fullmatch(self.media_sha256):
            raise ValueError("media_sha256 must be a full SHA-256")
        if self.duration_s is not None and (not math.isfinite(self.duration_s) or self.duration_s <= 0):
            raise ValueError("invalid duration")
        for name in ("creator_ids", "local_media_refs", "durable_artifact_refs", "analyzer_job_ids",
                     "dataset_source_ids", "creator_research_ids", "project_ids", "library_source_ids", "missing_evidence"):
            values = getattr(self, name)
            if len(values) != len(set(values)):
                raise ValueError(f"duplicate {name}")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> SourceIdentity:
        return cls(**value)


def bridge_id(refs: list[str]) -> str:
    return "source_identity_" + hashlib.sha256("|".join(sorted(refs)).encode()).hexdigest()[:16]
