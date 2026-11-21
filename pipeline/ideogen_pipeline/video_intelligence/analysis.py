"""Explicit analysis-only profile for a collected Library source."""

from __future__ import annotations

from ..jobs import queue

PROFILE = "video_intelligence_analysis_v1"
STAGE_NAMES = ("ingest", "asr", "diarize", "events", "source_analysis")


def stages() -> list[queue.Stage]:
    from ..ingest.stage import IngestStage
    from ..asr.stage import AsrStage
    from ..diarize.stage import DiarizeStage
    from ..events.stage import EventsStage
    from ..source_analysis.stage import SourceAnalysisStage

    return [IngestStage(), AsrStage(), DiarizeStage(), EventsStage(), SourceAnalysisStage()]


def evidence(job: queue.Job) -> dict[str, bool]:
    checkpoints = {stage.name: queue.read_checkpoint(job, stage.name, stage.schema_version)
                   for stage in stages()}
    asr = checkpoints["asr"] or {}
    diarize = checkpoints["diarize"] or {}
    source = checkpoints["source_analysis"] or {}
    return {
        "media": bool(checkpoints["ingest"]),
        "transcript": bool(asr.get("segments") or diarize.get("segments")),
        "diarization": bool(checkpoints["diarize"]),
        "audio": checkpoints["events"] is not None or bool(source.get("audio_intelligence")),
        "source_analysis": bool(checkpoints["source_analysis"]),
        "story": bool(source.get("story_semantics")),
        "visual": bool(source.get("visual_observations") or source.get("raw_visual_observations") or
                       source.get("source_layout")),
    }


def compatible_complete(job: queue.Job) -> bool:
    state = evidence(job)
    return state["media"] and state["transcript"] and state["diarization"] and state["source_analysis"]
