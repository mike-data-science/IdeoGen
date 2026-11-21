"""Packaged guard behavior against focused cases and frozen decisions."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ideogen_pipeline.retention_planner import (
    causal_setup_preservation_v1 as causal,
    context_minimality_v1 as context,
    opening_self_containment_v1 as opening,
    planner_safety_pass_v1 as safety,
    semantic_continuity_guard_v1 as semantic,
    variant_decision_planner_v1 as variants,
)
from test_selected_candidate_input_adapter_v1 import selected_job


GOLD_FIXTURES = Path(__file__).resolve().parents[2] / "gold" / "retention_planner_v1"


def _unit(text):
    return {"source_s": [0.0, 2.0], "text": text}


def test_missing_antecedent_and_preserved_antecedent():
    words = [{"word": "someone", "start": 1.0, "end": 1.3},
             {"word": "came", "start": 1.4, "end": 1.6},
             {"word": "chat,", "start": 2.1, "end": 2.4}]
    missing = semantic.assess_cut("I had no money.", "Someone came in my chat.",
                                  "They said they would donate.", words)
    assert missing["classification"] == "requires_context"
    assert missing["minimum_context_end_s"] == 2.4
    preserved = semantic.assess_cut("Someone came in my chat.", "I was tired.",
                                    "They said they would donate.")
    assert preserved["classification"] == "safe"


def test_duplicate_setup_and_unclear_dependency():
    result = semantic.assess_duplicate_setup(
        "And I was doing a sub-a-thon.",
        "I was doing the sub-a-thon, living in a studio apartment.")
    assert result["classification"] == "redundant_setup"
    assert result["retained_version"] == "later"
    assert semantic.assess_cut("I was streaming.", "It was late.",
                               "They told me to stop.")["classification"] == "uncertain"


@pytest.mark.parametrize(("text", "expected"), [
    ("Do you think you're different compared to Ryan in the ring?", "self_contained"),
    ("They said they would donate.", "needs_minimal_context"),
    ("Because the offer was too good to ignore.", "needs_minimal_context"),
    ("Things happened.", "ambiguous"),
])
def test_opening_classifications(text, expected):
    assert opening.assess_opening(text)["classification"] == expected


@pytest.mark.parametrize(("setup", "entry", "following", "expected"), [
    ("Because the bridge collapsed, we took a detour through town.",
     "We took a detour through town.", "", "required_causal_setup"),
    ("I had no money to my name.", "Someone offered me $3,000 for rent.",
     "", "useful_causal_setup"),
    ("The room had blue walls.", "Do you think Ryan can win the fight?",
     "", "noncausal_optional_context"),
    ("I was doing a sub-a-thon.", "Someone came in my chat.",
     "They offered to donate gifts.", "useful_causal_setup"),
    ("It happened.", "I started walking down the road.", "", "uncertain"),
])
def test_causal_classifications(setup, entry, following, expected):
    assert causal.assess_causal_setup([_unit(setup)], entry, following)["classification"] == expected


def _decision_fields(value):
    if isinstance(value, dict):
        return {key: _decision_fields(item) for key, item in value.items()
                if key in {"decision", "checks", "source_s", "required_context", "optional_context",
                           "rejected_context", "candidate_id"}}
    if isinstance(value, list):
        return [_decision_fields(item) for item in value]
    return value


@pytest.mark.parametrize("story", ["lacy", "boxer", "anton"])
def test_saved_safety_decisions_unchanged(story):
    prior = safety.select_plan(json.loads((GOLD_FIXTURES / f"{story}_plan_safety_v1.json").read_text()))
    _, current = safety.inspect(GOLD_FIXTURES / f"{story}_plan_opening_v1.json")
    expected = prior["planner_safety_pass_v1"]
    for field in ("current_opening_decision", "alternate_opening_decision",
                  "cut_decisions", "rejected_original_candidates", "minimum_context_protected"):
        assert _decision_fields(current[field]) == _decision_fields(expected[field])
    assert current["gate_decision"] == "safe"
    if story == "lacy":
        assert current["alternate_opening_decision"]["decision"] == "variant_only"
        assert current["alternate_opening_decision"]["checks"]["causal_setup"] == "useful_causal_setup"
        assert any("someone came in my chat" in item["text"] for item in current["minimum_context_protected"])
        assert current["current_opening_decision"]["checks"]["duplicate_setup"] == "verified_redundant_setup_removed"
    elif story == "boxer":
        assert current["alternate_opening_decision"]["decision"] == "safe"
        assert current["alternate_opening_decision"]["checks"]["causal_setup"] == "noncausal_optional_context"
    else:
        assert current["alternate_opening_decision"] is None
        assert current["current_opening_decision"]["decision"] == "safe"


@pytest.mark.parametrize("story", ["lacy", "boxer", "anton"])
def test_saved_context_and_variant_decisions_unchanged(story):
    prior_context = json.loads((GOLD_FIXTURES / "context_minimality" /
                                f"{story}_context_minimality_v1.json").read_text())
    current_context = context.analyze(GOLD_FIXTURES / f"{story}_plan_safety_v1.json")
    assert current_context["variants"] == prior_context["variants"]
    assert current_context["safety_revalidation"] == prior_context["safety_revalidation"]

    prior = json.loads((GOLD_FIXTURES / "variant_decisions" /
                        f"{story}_variant_decision_v1.json").read_text())
    specs = [(item["variant"], Path(item["path"])) for item in prior["input_variants"]]
    current = variants.decide(prior["story_id"], specs, Path(prior["context_report"]["path"]))
    assert [(item["review_status"], item["eligibility"]["status"]) for item in current["variants"]] == [
        (item["review_status"], item["eligibility"]["status"]) for item in prior["variants"]]
    assert current["pairwise_comparisons"] == prior["pairwise_comparisons"]
    assert current["fallback_variant"] == prior["fallback_variant"]


def test_package_only_sidecar_runs_without_gold_python_modules(selected_job, tmp_path):
    """Copy only the planner package into a clean import root and run its CLI."""
    source_package = Path(safety.__file__).parent
    clean_root = tmp_path / "clean"
    clean_package = clean_root / "ideogen_pipeline"
    clean_package.mkdir(parents=True)
    (clean_package / "__init__.py").write_text("")
    shutil.copytree(source_package, clean_package / "retention_planner",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    job_dir, candidate = selected_job
    output = tmp_path / "clean-run"
    env = {**os.environ, "PYTHONPATH": str(clean_root)}
    result = subprocess.run(
        [sys.executable, "-m", "ideogen_pipeline.retention_planner.sidecar",
         "--job-dir", str(job_dir), "--candidate-id", candidate["candidate_id"],
         "--output-dir", str(output)],
        cwd=clean_root, env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert (output / "decision.json").is_file()
    assert "/gold/" not in (output / "planner_input.json").read_text().lower()
