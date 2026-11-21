"""Selected source candidate → PlannerInput, using the real Selection v2 shape."""

import json

import pytest

from ideogen_pipeline.candidates.selection import build_selection
from ideogen_pipeline.retention_planner.contracts import PlannerInput
from ideogen_pipeline.retention_planner.input_adapter import (
    planner_input_from_candidate, planner_input_from_job_candidate,
)
from ideogen_pipeline.scoring.stage import _selection_v2_output


def test_fast_source_evidence_without_deep_analysis(selected_job):
    job_dir, candidate = selected_job
    path = job_dir / 'source_analysis.json'
    envelope = json.loads(path.read_text())
    envelope['stage'] = 'clipping_evidence'
    (job_dir / 'clipping_evidence.json').write_text(json.dumps(envelope))
    path.unlink()
    adapted = planner_input_from_job_candidate(candidate, job_dir)
    assert adapted.provenance['source_analysis_ref'].endswith('clipping_evidence.json')


def _semantic_unit(unit_id, start, end, role, text, secondary=None):
    return {
        "semantic_unit_id": unit_id, "start_ms": start, "end_ms": end,
        "speaker_ids": ["speaker-0"], "transcript": text, "semantic_summary": text,
        "primary_story_role": role, "secondary_roles": secondary or [],
        "confidence": .8, "source": "derived", "status": "interpreted",
        "references": {"source_editing_event_ids": [], "visual_unit_ids": [],
                       "caption_event_ids": [], "audio_event_ids": []},
        "evidence": {},
    }


@pytest.fixture
def selected_job(tmp_path):
    """Build a selected ScoreStage candidate from the repository's own code."""
    units = [
        _semantic_unit("unit-question", 2000, 4000, "question", "What happened next?"),
        _semantic_unit("unit-answer", 4200, 9000, "claim", "The result came the next day.", ["payoff"]),
        _semantic_unit("unit-ending", 9200, 13000, "conclusion", "That resolved the problem."),
    ]
    semantics = {
        "schema_version": 1, "semantic_units": units,
        "story_segments": [{
            "story_id": "story-existing-01", "start_ms": 2000, "end_ms": 13000,
            "semantic_unit_ids": [item["semantic_unit_id"] for item in units],
            "topic_summary": "problem and result", "start_reason": "new_idea", "end_reason": "source_end",
            "confidence": .8, "completeness": {"setup_complete": True, "claim_complete": True,
                "payoff_present": True, "conclusion_present": True, "unresolved": False,
                "next_topic_started": False, "likely_semantic_end_ms": 13000},
        }],
        "hooks": [{"id": "hook-1", "semantic_unit_id": "unit-question", "confidence": .8}],
        "speech_signals": [{"id": "signal-q", "type": "question", "semantic_unit_id": "unit-question"}],
        "payoff_relationships": [{"id": "payoff-1", "story_id": "story-existing-01",
                                  "setup_unit_ids": ["unit-question"],
                                  "payoff_unit_id": "unit-answer", "confidence": .8}],
    }
    selection = build_selection(story_semantics=semantics, source_editing={"metrics": {}}, maximum=12)
    segments = [{"start": 2.0, "end": 13.0, "words": [
        {"word": "What", "start": 2.0, "end": 2.3},
        {"word": "happened?", "start": 2.4, "end": 3.0},
        {"word": "The", "start": 4.2, "end": 4.4},
        {"word": "result", "start": 4.5, "end": 4.9},
        {"word": "resolved", "start": 9.2, "end": 9.8},
    ]}]
    score = _selection_v2_output(selection, segments)
    candidate = score["clips"][0]
    job_dir = tmp_path / "ordinary-job"
    job_dir.mkdir()
    (job_dir / "source.mp4").write_bytes(b"source fixture; no media is decoded")
    for stage, data in (
        ("ingest", {"media_path": "source.mp4", "source_hash": "abcdef0123456789",
                    "probe": {"duration_sec": 20.0}}),
        ("diarize", {"segments": segments}),
        ("source_analysis", {"story_semantics": semantics}),
        ("score", score),
    ):
        (job_dir / f"{stage}.json").write_text(json.dumps({"stage": stage, "schema_version": 1,
                                                            "data": data}))
    return job_dir, candidate


def _adapt(selected_job, candidate=None):
    job_dir, selected = selected_job
    return planner_input_from_candidate(
        candidate or selected, source_id="source_abcdef0123456789",
        source_media_path=job_dir / "source.mp4", source_asr_path=job_dir / "diarize.json",
        source_duration_s=20, source_analysis_path=job_dir / "source_analysis.json",
        selection_stage_path=job_dir / "score.json",
    )


def test_selected_score_candidate_converts_to_planner_input(selected_job):
    job_dir, candidate = selected_job
    result = planner_input_from_job_candidate(candidate, job_dir)
    assert result.schema_version == "planner_input_v1"
    assert result.source_id == "source_abcdef0123456789"
    assert result.story_id == candidate["story_id"]
    assert result.provenance["candidate_id"] == candidate["candidate_id"]
    assert result.provenance["selection_version"] == "clip-selection-v2"


def test_source_millisecond_range_is_preserved(selected_job):
    _, candidate = selected_job
    result = _adapt(selected_job)
    assert result.story_source_range == [candidate["start_ms"] / 1000, candidate["end_ms"] / 1000]


def test_story_id_uses_existing_id_or_deterministic_source_candidate_pair(selected_job):
    _, candidate = selected_job
    assert _adapt(selected_job).story_id == candidate["story_id"]
    without_story = {**candidate, "story_id": None}
    first = planner_input_from_candidate(without_story, source_id="source_abcdef0123456789",
        source_media_path=selected_job[0] / "source.mp4", source_asr_path=selected_job[0] / "diarize.json")
    second = planner_input_from_candidate(without_story, source_id="source_abcdef0123456789",
        source_media_path=selected_job[0] / "source.mp4", source_asr_path=selected_job[0] / "diarize.json")
    assert first.story_id == second.story_id and first.story_id.startswith("story_")


def test_existing_word_asr_reference_is_preserved(selected_job):
    job_dir, candidate = selected_job
    result = planner_input_from_job_candidate(candidate, job_dir)
    assert result.source_asr_path == str(job_dir / "diarize.json")
    assert result.provenance["source_asr_sha256"]


@pytest.mark.parametrize("change", [
    {"start_ms": -1}, {"end_ms": 20001}, {"end_ms": 25000},
    {"start_ms": 9000, "end_ms": 8000},
])
def test_invalid_source_range_rejected(selected_job, change):
    _, candidate = selected_job
    with pytest.raises(ValueError, match="source|disagrees"):
        _adapt(selected_job, {**candidate, **change})


def test_range_beyond_source_duration_rejected(selected_job):
    _, candidate = selected_job
    with pytest.raises(ValueError, match="exceeds source duration"):
        _adapt(selected_job, {**candidate, "end_ms": 21000, "end": 21.0})


def test_missing_source_identity_rejected(selected_job):
    job_dir, candidate = selected_job
    with pytest.raises(ValueError, match="source_id"):
        planner_input_from_candidate(candidate, source_id="", source_media_path=job_dir / "source.mp4",
                                     source_asr_path=job_dir / "diarize.json")


def test_gold_and_manual_fields_cannot_leak(selected_job, tmp_path):
    job_dir, candidate = selected_job
    contaminated = {**candidate, "manual_short": "manual_short_01", "gold_evaluation": {"score": 1}}
    result = _adapt(selected_job, contaminated).to_dict()
    serialized = json.dumps(result).lower()
    assert "/gold/" not in serialized and "manual_short" not in serialized and "gold_evaluation" not in serialized
    gold_media = tmp_path / "gold" / "source.mp4"
    gold_media.parent.mkdir()
    gold_media.write_bytes(b"fixture")
    with pytest.raises(ValueError, match="Gold"):
        planner_input_from_candidate(candidate, source_id="source", source_media_path=gold_media,
                                     source_asr_path=job_dir / "diarize.json")


def test_serialization_round_trip_does_not_change_data(selected_job):
    result = _adapt(selected_job)
    assert PlannerInput.from_dict(json.loads(json.dumps(result.to_dict()))) == result


def test_semantic_and_story_references_preserved_without_transcript_copy(selected_job):
    _, candidate = selected_job
    result = _adapt(selected_job)
    assert set(candidate["semantic_unit_ids"]) <= set(result.semantic_unit_refs)
    assert candidate["hook_unit_id"] in result.semantic_unit_refs
    assert set(candidate["payoff_reveal_unit_ids"]) <= set(result.semantic_unit_refs)
    assert result.provenance["candidate_role_refs"]["hook_unit_id"] == candidate["hook_unit_id"]
    assert result.provenance["candidate_role_refs"]["setup_context_unit_ids"] == candidate["setup_context_unit_ids"]
    assert result.provenance["candidate_role_refs"]["payoff_reveal_unit_ids"] == candidate["payoff_reveal_unit_ids"]
    assert "source_transcript_excerpt" not in result.to_dict()


def test_job_lookup_rejects_unselected_candidate(selected_job):
    job_dir, candidate = selected_job
    with pytest.raises(ValueError, match="absent from selected score clips"):
        planner_input_from_job_candidate({**candidate, "candidate_id": "not-selected"}, job_dir)


def test_selected_candidate_role_refs_must_match_checkpoint(selected_job):
    job_dir, candidate = selected_job
    with pytest.raises(ValueError, match="hook_unit_id differs"):
        planner_input_from_job_candidate({**candidate, "hook_unit_id": None}, job_dir)
