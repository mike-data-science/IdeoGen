"""Shared stage order and display labels for clipping and source analysis."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .jobs.queue import Stage


# Stage ID, UI label, module, class, included in research.
# Keep this literal so System Lab can read the plan without importing stages.
STAGE_CATALOG = (
    ("ingest", "Ingest", ".ingest.stage", "IngestStage", True),
    ("asr", "ASR / Transcription", ".asr.stage", "AsrStage", True),
    ("diarize", "Diarization", ".diarize.stage", "DiarizeStage", True),
    ("events", "Audio / Events", ".events.stage", "EventsStage", True),
    ("clipping_evidence", "Story boundaries", ".clipping_evidence", "ClippingEvidenceStage", False),
    ("candidates", "Finding moments", ".candidates.stage", "CandidatesStage", False),
    ("score", "Scoring", ".scoring.stage", "ScoreStage", False),
    ("retention_edit_planner", "Planning story edits", ".retention_edit_production", "RetentionEditPlannerStage", False),
    ("micro_speech_cleanup", "Cleaning speech", ".retention_edit_production", "MicroSpeechCleanupStage", False),
    ("safe_edit_execution", "Preparing edits", ".retention_edit_production", "RetentionSafetyStage", False),
    ("camera", "Camera / Editing", ".camera.stage", "CameraStage", False),
    ("visual_join_treatment", "Preparing visual transitions", ".visual_join_treatment_stage", "VisualJoinTreatmentStage", False),
    ("ai_edit_plan", "Planning captions and overlays", ".ai_edit_plan_stage", "AiEditPlanStage", False),
    ("render", "Rendering", ".render.stage", "RenderStage", False),
    ("source_analysis", "Source analysis", ".source_analysis.stage", "SourceAnalysisStage", True),
)

CLIPPING_STAGE_LABELS = tuple((stage_id, label) for stage_id, label, *_ in STAGE_CATALOG)
RESEARCH_STAGE_NAMES = tuple(row[0] for row in STAGE_CATALOG if row[4])


def _build_stages(stage_names: tuple[str, ...]) -> list[Stage]:
    stages = []
    for stage_id, _, module_name, class_name, _ in STAGE_CATALOG:
        if stage_id not in stage_names:
            continue
        stage_class = getattr(import_module(module_name, __package__), class_name)
        if stage_class.name != stage_id:
            raise ValueError(f"{class_name} registers as {stage_class.name!r}, expected {stage_id!r}")
        stages.append(stage_class())
    return stages


def build_clipping_stages(include_post_render_analysis: bool = True) -> list[Stage]:
    """Build the clipping pipeline with optional analysis after rendering."""
    names = tuple(name for name, _ in CLIPPING_STAGE_LABELS
                  if include_post_render_analysis or name != "source_analysis")
    return _build_stages(names)


def build_research_stages() -> list[Stage]:
    """Build the whole-source Video DNA research pipeline."""
    return _build_stages(RESEARCH_STAGE_NAMES)
