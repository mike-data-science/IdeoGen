"""Read-only LibraryItem projection over the frozen identity index and live stores."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
import json
from pathlib import Path
import sqlite3

from .identity import SourceIdentity
from .visibility import VERSION as VISIBILITY_VERSION, visibility_states
from .identity_index import INDEX_VERSION

VERSION = "library_item_v1"
SORTS = {"newest", "title", "duration", "analysis_updated", "dataset_activity"}


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []


def _json(path: Path) -> dict:
    return json.loads(path.read_text()) if path.is_file() else {}


def _epoch(value: object) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    return 0.0


def _db_rows(path: Path) -> tuple[dict[str, dict], dict[str, dict], dict[str, dict]]:
    jobs: dict[str, dict] = {}
    videos: dict[str, dict] = {}
    runs: dict[str, dict] = {}
    if not path.is_file():
        return jobs, videos, runs
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "jobs" in tables:
            jobs = {row["id"]: dict(row) for row in conn.execute(
                "SELECT id,title,status,created_at,campaign_dir,source_provenance_json FROM jobs")}
        if "creator_videos" in tables and "creator_sources" in tables:
            videos = {str(row["id"]): dict(row) for row in conn.execute(
                "SELECT v.id,v.title,v.thumbnail_url,v.platform,v.external_video_id,v.creator_source_id,"
                "v.analysis_status,v.download_status,v.first_seen_at,v.analysis_job_id,"
                "c.handle,c.display_name,c.external_creator_id FROM creator_videos v "
                "LEFT JOIN creator_sources c ON c.id=v.creator_source_id")}
        if "analysis_runs" in tables:
            for row in conn.execute(
                "SELECT analysis_run_id,job_id,status,created_at,completed_at,artifact_path "
                "FROM analysis_runs ORDER BY created_at DESC,analysis_run_id DESC"):
                runs.setdefault(row["job_id"], dict(row))
    return jobs, videos, runs


@dataclass
class LibraryItem:
    identity_id: str
    source_title: str
    creator: str | None
    creator_ids: list[str]
    platform: str | None
    normalized_url: str | None
    platform_media_id: str | None
    duration_s: float | None
    thumbnail_url: str | None
    identity_state: str
    identity_confidence: str
    match_methods: list[str]
    match_evidence: list[dict]
    local_available: bool
    local_media_refs: list[str]
    durable_available: bool
    durable_artifact_refs: list[str]
    metadata_only: bool
    media_sha256: str | None
    analyzer_job_ids: list[str]
    latest_analysis_run: dict | None
    analysis_status: str
    analysis_updated_at: float | None
    source_analysis_available: bool
    transcript_available: bool
    story_available: bool
    visual_evidence_available: bool
    audio_evidence_available: bool
    dataset_source_ids: list[str]
    short_count: int
    training_example_count: int
    review_count: int
    preference_count: int
    performance_record_count: int
    dataset_activity_at: float | None
    creator_catalog_ids: list[str]
    creator_catalog_metadata: list[dict]
    source_job_ids: list[str]
    edit_timeline_refs: list[str]
    project_ids: list[str]
    library_source_ids: list[str]
    long_form: bool
    legacy_analyzer_hidden: bool
    missing_evidence: list[str]
    newest_at: float | None
    source_analysis_status: dict | None = None
    visibility_state: str = "active"
    visibility_schema_version: str = VISIBILITY_VERSION
    schema_version: str = VERSION

    def __post_init__(self) -> None:
        if self.visibility_state not in {"active", "archived"} or self.visibility_schema_version != VISIBILITY_VERSION:
            raise ValueError("invalid Library visibility state")
        if self.schema_version != VERSION or not self.identity_id:
            raise ValueError("invalid LibraryItem version or identity ID")
        if self.identity_state not in {"verified", "probable", "unresolved", "conflict"}:
            raise ValueError("invalid LibraryItem identity state")
        if any(value < 0 for value in (self.short_count, self.training_example_count, self.review_count,
                                        self.preference_count, self.performance_record_count)):
            raise ValueError("negative LibraryItem count")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> LibraryItem:
        return cls(**value)


def build_library(*, index: dict, registry_root: Path, jobs_db: Path, jobs_root: Path,
                  intake_path: Path | None = None, visibility_path: Path | None = None) -> list[LibraryItem]:
    if index.get("schema_version") != INDEX_VERSION:
        raise ValueError("unsupported source identity index version")
    visibility = visibility_states(visibility_path) if visibility_path else {}
    jobs, videos, runs = _db_rows(jobs_db)
    sources = {row["source_id"]: row for row in _rows(registry_root / "sources_v1.jsonl")}
    intake_sources = {row["source_id"]: row for row in _rows(intake_path)} if intake_path else {}
    shorts = _rows(registry_root / "shorts_v1.jsonl")
    examples = _rows(registry_root / "training_examples_v1.jsonl")
    labels = _rows(registry_root / "human_labels_v1.jsonl")
    preferences = _rows(registry_root / "preferences_v1.jsonl")
    performance = _rows(registry_root / "performance_v1.jsonl")
    links: dict[str, list[dict]] = {}
    for pair in index.get("match_links", []):
        for ref in (pair["left"], pair["right"]):
            links.setdefault(ref, []).append(pair)
    items = []
    safe_root = jobs_root.resolve()
    for raw in index["source_identities"]:
        identity = SourceIdentity.from_dict(raw)
        own_refs = set(identity.provenance.get("linked_record_refs") or [])
        evidence = sorted({json.dumps(pair, sort_keys=True): pair for ref in own_refs
                           for pair in links.get(ref, [])}.values(), key=lambda pair: (pair["left"], pair["right"]))
        state = ("conflict" if any(pair["status"] == "conflict" for pair in evidence) else
                 "probable" if any(pair["status"] == "probable" for pair in evidence) else identity.match_status)
        linked_sources = [sources[source_id] for source_id in identity.dataset_source_ids if source_id in sources]
        linked_intake = [intake_sources[source_id] for source_id in identity.library_source_ids if source_id in intake_sources]
        source_ids = {row["source_id"] for row in linked_sources}
        linked_shorts = [row for row in shorts if row.get("source_id") in source_ids]
        short_ids = {row["short_id"] for row in linked_shorts}
        linked_videos = [videos[video_id] for video_id in identity.creator_research_ids if video_id in videos]
        linked_jobs = [jobs[job_id] for job_id in identity.analyzer_job_ids if job_id in jobs]
        title = next((str(row["title"]) for row in linked_videos if row.get("title")), None)
        title = title or next((str(row["title"]) for row in linked_jobs
                               if row.get("title") and str(row["title"]).lower() not in {"media", "video", "clip"}), None)
        title = title or next((str(row.get("provenance", {}).get("display_title")) for row in linked_sources
                               if row.get("provenance", {}).get("display_title")), None)
        title = title or next((row.get("title") for row in linked_intake if row.get("title")), None)
        title = title or identity.platform_media_id or identity.normalized_original_url or identity.source_id
        creator = next((row.get("display_name") or row.get("handle") for row in linked_videos
                        if row.get("display_name") or row.get("handle")), None)
        creator = creator or next((row.get("creator") for row in linked_intake if row.get("creator")), None)
        thumbnail = next((row.get("thumbnail_url") for row in linked_videos if row.get("thumbnail_url")), None)
        thumbnail = thumbnail or next((row.get("thumbnail_url") for row in linked_intake if row.get("thumbnail_url")), None)
        if not thumbnail:
            for job in linked_jobs:
                provenance = json.loads(job.get("source_provenance_json") or "{}")
                if provenance.get("thumbnail_url"):
                    thumbnail = provenance["thumbnail_url"]
                    break
        local = any(Path(ref).is_file() for ref in identity.local_media_refs)
        # A logical artifact:sha256 URI alone does not prove cloud availability.
        object_refs = [row.get("media", {}).get("object_uri") for row in linked_sources]
        durable = any(ref for ref in object_refs) or any(
            ref for ref in identity.durable_artifact_refs if not ref.startswith("artifact:sha256:"))
        source_analysis = False
        transcript = False
        story = False
        visual = False
        audio = False
        updated = 0.0
        newest = 0.0
        latest = None
        timeline_refs = []
        for job in linked_jobs:
            newest = max(newest, _epoch(job.get("created_at")))
            job_dir = (jobs_root / (job.get("campaign_dir") or "") / job["id"]).resolve()
            if not job_dir.is_relative_to(safe_root):
                continue
            analysis_path = job_dir / "source_analysis.json"
            source_analysis |= analysis_path.is_file()
            transcript |= (job_dir / "diarize.json").is_file() or (job_dir / "asr.json").is_file()
            if analysis_path.is_file():
                envelope = _json(analysis_path)
                data = envelope.get("data") or {}
                story |= bool(data.get("story_semantics"))
                visual |= bool(data.get("visual_observations") or data.get("raw_visual_observations") or
                               data.get("source_layout"))
                audio |= bool(data.get("audio_intelligence"))
                updated = max(updated, _epoch(envelope.get("created_at")))
            visual |= (job_dir / "scenes.json").is_file() or (job_dir / "camera.json").is_file()
            audio |= (job_dir / "events.json").is_file() or (job_dir / "curves.json").is_file()
            run = runs.get(job["id"])
            if run:
                updated = max(updated, _epoch(run.get("completed_at")), _epoch(run.get("created_at")))
                if latest is None or (_epoch(run.get("created_at")), run["analysis_run_id"]) > (
                    _epoch(latest.get("created_at")), latest["analysis_run_id"]):
                    latest = {key: run.get(key) for key in ("analysis_run_id", "job_id", "status", "created_at",
                                                             "completed_at", "artifact_path")}
            for path in sorted((job_dir / "clips").glob("*.edit_timeline_v1.json")):
                timeline = _json(path)
                if timeline.get("source_job_id") == job["id"]:
                    timeline_refs.append(str(path))
        for row in linked_sources:
            newest = max(newest, _epoch(row.get("created_at")))
            refs = row.get("artifact_refs") or {}
            source_analysis |= "semantic_timeline" in refs
            transcript |= "asr" in refs or "diarization" in refs
            story |= "semantic_timeline" in refs
            visual |= "camera" in refs or "scenes" in refs
        newest = max(newest, *(_epoch(row.get("first_seen_at")) for row in linked_videos), 0.0)
        newest = max(newest, *(_epoch(row.get("created_at")) for row in linked_intake), 0.0)
        short_count = len(linked_shorts)
        activity = max([_epoch(row.get("created_at")) for row in linked_sources + linked_shorts] +
                       [_epoch(row.get("label", {}).get("created_at")) for row in labels if row.get("short_id") in short_ids] +
                       [_epoch(row.get("created_at")) for row in preferences if
                        row.get("short_a_id") in short_ids or row.get("short_b_id") in short_ids] + [0.0])
        status = ("completed" if source_analysis and transcript and linked_jobs else
                  latest["status"] if latest else linked_jobs[0]["status"] if linked_jobs else
                  "artifact_reference" if source_analysis else "not_analyzed")
        item = LibraryItem(
            identity_id=identity.source_id, source_title=title, creator=creator, creator_ids=identity.creator_ids,
            platform=identity.platform, normalized_url=identity.normalized_original_url,
            platform_media_id=identity.platform_media_id, duration_s=identity.duration_s,
            thumbnail_url=thumbnail, identity_state=state,
            identity_confidence="high" if state == "verified" else "medium" if state == "probable" else "low",
            match_methods=sorted({pair["method"] for pair in evidence}), match_evidence=evidence,
            local_available=local, local_media_refs=identity.local_media_refs,
            durable_available=bool(durable), durable_artifact_refs=identity.durable_artifact_refs,
            metadata_only=not local and not durable, media_sha256=identity.media_sha256,
            analyzer_job_ids=identity.analyzer_job_ids, latest_analysis_run=latest,
            analysis_status=status, analysis_updated_at=updated or None,
            source_analysis_available=source_analysis, transcript_available=transcript,
            story_available=story, visual_evidence_available=visual, audio_evidence_available=audio,
            dataset_source_ids=identity.dataset_source_ids, short_count=short_count,
            training_example_count=sum(row.get("source_id") in source_ids for row in examples),
            review_count=sum(row.get("short_id") in short_ids for row in labels),
            preference_count=sum(row.get("short_a_id") in short_ids or row.get("short_b_id") in short_ids
                                 for row in preferences),
            performance_record_count=sum(row.get("short_id") in short_ids for row in performance),
            dataset_activity_at=activity or None, creator_catalog_ids=identity.creator_research_ids,
            creator_catalog_metadata=[{key: row.get(key) for key in
                                       ("id", "creator_source_id", "external_creator_id", "handle", "display_name",
                                        "analysis_status", "download_status")}
                                      for row in linked_videos],
            source_job_ids=identity.analyzer_job_ids, edit_timeline_refs=sorted(set(timeline_refs)),
            project_ids=identity.project_ids, library_source_ids=identity.library_source_ids,
            long_form=bool(identity.duration_s and identity.duration_s > 180),
            legacy_analyzer_hidden=bool(identity.analyzer_job_ids and identity.duration_s and identity.duration_s > 180),
            missing_evidence=identity.missing_evidence, newest_at=newest or None,
            visibility_state=visibility[identity.source_id].state if identity.source_id in visibility else "active",
        )
        items.append(item)
    return sorted(items, key=lambda item: item.identity_id)


def filter_library(items: list[LibraryItem], *, platform: str | None = None, creator: str | None = None,
                   analysis_status: str | None = None, media_available: bool | None = None,
                   dataset_available: bool | None = None, identity_state: str | None = None,
                   long_form: bool | None = None, sort: str = "newest") -> list[LibraryItem]:
    if sort not in SORTS:
        raise ValueError("unsupported Library sort")
    result = [item for item in items if
              (platform is None or item.platform == platform) and
              (creator is None or creator.casefold() in " ".join(
                  [item.creator or "", *item.creator_ids] +
                  [str(row.get(key) or "") for row in item.creator_catalog_metadata
                   for key in ("handle", "display_name", "external_creator_id", "creator_source_id")]
              ).casefold()) and
              (analysis_status is None or item.analysis_status == analysis_status) and
              (media_available is None or item.local_available == media_available) and
              (dataset_available is None or bool(item.dataset_source_ids) == dataset_available) and
              (identity_state is None or item.identity_state == identity_state) and
              (long_form is None or item.long_form == long_form)]
    keys = {"newest": lambda x: x.newest_at or 0, "duration": lambda x: x.duration_s or -1,
            "analysis_updated": lambda x: x.analysis_updated_at or 0,
            "dataset_activity": lambda x: x.dataset_activity_at or 0}
    result.sort(key=lambda item: item.identity_id)
    if sort == "title":
        result.sort(key=lambda item: item.source_title.casefold())
    else:
        result.sort(key=keys[sort], reverse=True)
    return result
