from copy import deepcopy
import json
from pathlib import Path

import pytest

from ideogen_pipeline.technology_registry import RegistryValidationError, load_registry, validate_registry


def test_canonical_registry_loads_with_required_initial_records():
    registry = load_registry()
    records = {record["id"]: record for record in registry["technologies"]}
    assert set(records) == {"remotion", "hyperframes", "motion-canvas", "lottiefiles-motion-design-skill",
                            "latent-spaces-brag", "supoclip", "opentimelineio", "omnivoice",
                            "mediabunny", "canvas-timeline", "agent-reach"}
    assert records["supoclip"]["license"] == "AGPL-3.0"
    assert records["supoclip"]["status"] == "study_low_priority"
    assert "Do not copy SupoClip code or add it as a dependency." in records["supoclip"]["do_not_reuse"]


def test_contract_contains_required_architecture_categories_and_flow():
    registry = load_registry()
    required = {"acquisition", "clipping", "semantic_analysis", "visual_analysis", "audio_analysis",
                "captions", "framing", "dynamic_layout", "motion_graphics", "composition",
                "browser_editor", "timeline", "rendering", "asset_library", "professional_export",
                "agent_skill"}
    assert required <= set(registry["contract"]["categories"])
    assert registry["architecture_hypothesis"]["flow"] == ["MediaAsset", "EvidenceTimeline",
        "Learned Editing Policy", "EditPlan / EditTimeline", "CompositionGraph", "Execution Adapters"]
    assert "structured edit plans" in registry["architecture_hypothesis"]["generation_rule"]


def test_architecture_freeze_matches_registry_and_keeps_code_out_of_generation():
    registry = load_registry()
    path = Path(__file__).resolve().parents[2] / "docs" / "ideogen_architecture_freeze_v1.json"
    freeze = json.loads(path.read_text())
    assert freeze["schema_version"] == "ideogen_architecture_freeze_v1"
    assert freeze["north_star_flow"][:6] == registry["architecture_hypothesis"]["flow"]
    records = {item["id"]: item["status"] for item in registry["technologies"]}
    aliases = {"brag": "latent-spaces-brag"}
    for name, status in freeze["research_decisions"].items():
        if name == "final_render_engine": continue
        assert records[aliases.get(name, name.replace("_", "-"))] == status
    assert "hyperframes_html" in freeze["contracts"]["CompositionGraph"]["prohibited"]
    assert "remotion_react" in freeze["contracts"]["CompositionGraph"]["prohibited"]


@pytest.mark.parametrize("mutation,match", [
    (lambda value: value["technologies"][1].update(id=value["technologies"][0]["id"]), "duplicate id"),
    (lambda value: value["technologies"][0].update(status="maybe"), "status"),
    (lambda value: value["technologies"][0]["category"].append("made_up"), "unknown values"),
    (lambda value: value["technologies"][0].pop("license"), "field mismatch"),
    (lambda value: value["architecture_hypothesis"].update(flow=[]), "canonical v1 flow"),
])
def test_invalid_registry_is_rejected(mutation, match):
    registry = deepcopy(load_registry())
    mutation(registry)
    with pytest.raises(RegistryValidationError, match=match):
        validate_registry(registry)
