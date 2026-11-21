"""Authoritative shared pipeline stage factories for CLI and Backend API."""

from __future__ import annotations

from .jobs import queue


def build_clipping_stages(include_post_render_analysis: bool = True) -> list[queue.Stage]:
    """Return the canonical 14-stage synchronous clipping pipeline (+ optional post-render analysis)."""
    from .ai_edit_plan_stage import AiEditPlanStage
    from .asr.stage import AsrStage
    from .camera.stage import CameraStage
    from .candidates.stage import CandidatesStage
    from .clipping_evidence import ClippingEvidenceStage
    from .diarize.stage import DiarizeStage
    from .events.stage import EventsStage
    from .ingest.stage import IngestStage
    from .render.stage import RenderStage
    from .retention_edit_production import (
        MicroSpeechCleanupStage,
        RetentionEditPlannerStage,
        RetentionSafetyStage,
    )
    from .scoring.stage import ScoreStage
    from .source_analysis.stage import SourceAnalysisStage
    from .visual_join_treatment_stage import VisualJoinTreatmentStage

    stages: list[queue.Stage] = [
        IngestStage(),
        AsrStage(),
        DiarizeStage(),
        EventsStage(),
        ClippingEvidenceStage(),
        CandidatesStage(),
        ScoreStage(),
        RetentionEditPlannerStage(),
        MicroSpeechCleanupStage(),
        RetentionSafetyStage(),
        CameraStage(),
        VisualJoinTreatmentStage(),
        AiEditPlanStage(),
        RenderStage(),
    ]
    if include_post_render_analysis:
        stages.append(SourceAnalysisStage())
    return stages


def build_research_stages() -> list[queue.Stage]:
    """Return the 5-stage whole-source Video DNA research pipeline."""
    from .asr.stage import AsrStage
    from .diarize.stage import DiarizeStage
    from .events.stage import EventsStage
    from .ingest.stage import IngestStage
    from .source_analysis.stage import SourceAnalysisStage

    return [
        IngestStage(),
        AsrStage(),
        DiarizeStage(),
        EventsStage(),
        SourceAnalysisStage(),
    ]
