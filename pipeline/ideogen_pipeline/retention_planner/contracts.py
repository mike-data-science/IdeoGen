"""Small, source-only contracts between experimental planner stages.

Times are source seconds. These records describe existing decisions; they do
not make planning, safety, selection, or rendering decisions themselves.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, ClassVar


VARIANT_TYPES = frozenset({"safe_full", "minimal_context", "alternate_opening", "aggressive_candidate"})
SAFETY_STATES = frozenset({"safe", "variant_only", "uncertain", "reject", "not_revalidated", "unreported"})
REVIEW_STATES = frozenset({"primary_review_candidate", "secondary_review_candidate",
                           "hold_for_review", "reject_from_render"})
ROUTE_STATES = frozenset({"rendered", "render_verification_failed", "aborted_before_render"})
STORY_ROLES = frozenset({"hook", "context", "proof_example", "payoff", "ending"})


def _id(value: Any, label: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string")


def _reference(value: Any, label: str, *, required: bool = True) -> None:
    if value is None and not required:
        return
    _id(value, label)


def _object(value: Any, label: str) -> None:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")


def _list(value: Any, label: str) -> None:
    if not isinstance(value, list):
        raise ValueError(f"{label} must be a list")


def _range(value: Any, label: str) -> None:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{label} must be [start, end] in source seconds")
    start, end = value
    if (any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
            for v in (start, end)) or start < 0 or end <= start):
        raise ValueError(f"{label} has invalid source timestamps")


def _spans(spans: Any, label: str, *, window: list[float] | None = None) -> None:
    _list(spans, label)
    if not spans:
        raise ValueError(f"{label} must contain at least one retained span")
    previous_end = None
    for index, span in enumerate(spans):
        _range(span, f"{label}[{index}]")
        if previous_end is not None and span[0] < previous_end - 1e-9:
            raise ValueError(f"{label} must be ordered and nonoverlapping")
        if window and (span[0] < window[0] - .001 or span[1] > window[1] + .001):
            raise ValueError(f"{label}[{index}] is outside the source story range")
        previous_end = span[1]


def _duration(value: Any, spans: list, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{label} must be a nonnegative finite number")
    expected = sum(end - start for start, end in spans)
    if abs(value - expected) > .015:
        raise ValueError(f"{label} disagrees with retained source spans")


def _provenance(value: Any) -> None:
    _object(value, "provenance")
    if value.get("gold_artifacts_read") is True or value.get("gold_edit_artifacts_read") is True:
        raise ValueError("planner contracts must not contain Gold edit evidence")
    if any("manual_short" in str(key).lower() or "gold_edit_data" in str(key).lower()
           for key in value):
        raise ValueError("planner provenance must not contain Gold/manual edit data")


class Contract:
    VERSION: ClassVar[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]):
        _object(value, cls.__name__)
        return cls(**value)


@dataclass(frozen=True)
class PlannerInput(Contract):
    VERSION: ClassVar[str] = "planner_input_v1"
    schema_version: str
    source_id: str
    source_media_path: str
    source_asr_path: str
    story_id: str
    story_source_range: list[float]
    semantic_unit_refs: list[str]
    provenance: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.schema_version != self.VERSION:
            raise ValueError(f"PlannerInput requires {self.VERSION}")
        for name in ("source_id", "source_media_path", "source_asr_path", "story_id"):
            _id(getattr(self, name), name)
        _range(self.story_source_range, "story_source_range")
        _list(self.semantic_unit_refs, "semantic_unit_refs")
        for ref in self.semantic_unit_refs:
            _id(ref, "semantic_unit_ref")
        _provenance(self.provenance)


@dataclass(frozen=True)
class PlannerPlan(Contract):
    VERSION: ClassVar[str] = "planner_plan_v1"
    schema_version: str
    plan_id: str
    source_id: str
    story_id: str
    source_story_range: list[float]
    retained_source_spans: list[list[float]]
    removal_candidates: list[dict[str, Any]]
    reorder_candidates: list[dict[str, Any]]
    story_roles: dict[str, list[dict[str, Any]]]
    planned_duration_s: float
    safety: dict[str, Any]
    provenance: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.schema_version != self.VERSION:
            raise ValueError(f"PlannerPlan requires {self.VERSION}")
        for name in ("plan_id", "source_id", "story_id"):
            _id(getattr(self, name), name)
        _range(self.source_story_range, "source_story_range")
        _spans(self.retained_source_spans, "retained_source_spans", window=self.source_story_range)
        _duration(self.planned_duration_s, self.retained_source_spans, "planned_duration_s")
        for label, items in (("removal_candidates", self.removal_candidates),
                             ("reorder_candidates", self.reorder_candidates)):
            _list(items, label)
            for index, item in enumerate(items):
                _object(item, f"{label}[{index}]")
                if "source_s" in item:
                    _range(item["source_s"], f"{label}[{index}].source_s")
        _object(self.story_roles, "story_roles")
        if set(self.story_roles) != STORY_ROLES:
            raise ValueError("story_roles must contain hook, context, proof_example, payoff, ending")
        for role, passages in self.story_roles.items():
            _list(passages, f"story_roles.{role}")
            for passage in passages:
                _object(passage, f"story_roles.{role} passage")
                if "source_s" in passage:
                    _range(passage["source_s"], f"story_roles.{role}.source_s")
        _object(self.safety, "safety")
        if self.safety.get("status") not in SAFETY_STATES:
            raise ValueError("safety.status is unknown")
        _provenance(self.provenance)


@dataclass(frozen=True)
class PlannerVariant(Contract):
    VERSION: ClassVar[str] = "planner_variant_v1"
    schema_version: str
    variant_id: str
    variant_type: str
    parent_plan_id: str
    retained_source_spans: list[list[float]]
    removal_differences: list[dict[str, Any]]
    reorder_differences: list[dict[str, Any]]
    planned_duration_s: float
    safety_status: str
    uncertainty: list[str]
    provenance: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.schema_version != self.VERSION:
            raise ValueError(f"PlannerVariant requires {self.VERSION}")
        _id(self.variant_id, "variant_id")
        _id(self.parent_plan_id, "parent_plan_id")
        if self.variant_type not in VARIANT_TYPES:
            raise ValueError("variant_type is unknown")
        _spans(self.retained_source_spans, "retained_source_spans")
        _duration(self.planned_duration_s, self.retained_source_spans, "planned_duration_s")
        if self.safety_status not in SAFETY_STATES:
            raise ValueError("safety_status is unknown")
        for label, items in (("removal_differences", self.removal_differences),
                             ("reorder_differences", self.reorder_differences)):
            _list(items, label)
            for item in items:
                _object(item, f"{label} entry")
                if "source_s" in item:
                    _range(item["source_s"], f"{label}.source_s")
        _list(self.uncertainty, "uncertainty")
        _provenance(self.provenance)


@dataclass(frozen=True)
class PlannerDecision(Contract):
    VERSION: ClassVar[str] = "planner_decision_v1"
    schema_version: str
    decision_id: str
    story_id: str
    selected_variant_id: str
    selected_plan_path: str
    selected_plan_hash: str
    selected_safety_status: str
    fallback_variant_id: str | None
    fallback_plan_path: str | None
    fallback_plan_hash: str | None
    review_status: str
    reason: str
    uncertainty: list[str]
    input_hashes: dict[str, str]
    provenance: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.schema_version != self.VERSION:
            raise ValueError(f"PlannerDecision requires {self.VERSION}")
        for name in ("decision_id", "story_id", "selected_variant_id", "selected_plan_path", "selected_plan_hash", "reason"):
            _id(getattr(self, name), name)
        if self.selected_safety_status not in SAFETY_STATES:
            raise ValueError("selected_safety_status is unknown")
        if self.review_status not in REVIEW_STATES:
            raise ValueError("review_status is unknown")
        for name in ("fallback_variant_id", "fallback_plan_path", "fallback_plan_hash"):
            _reference(getattr(self, name), name, required=False)
        if any(value is None for value in (self.fallback_variant_id, self.fallback_plan_path, self.fallback_plan_hash)) and any(
                value is not None for value in (self.fallback_variant_id, self.fallback_plan_path, self.fallback_plan_hash)):
            raise ValueError("fallback metadata must be complete or absent")
        _list(self.uncertainty, "uncertainty")
        _object(self.input_hashes, "input_hashes")
        for value in self.input_hashes.values():
            _id(value, "input hash")
        _provenance(self.provenance)


@dataclass(frozen=True)
class RenderRoute(Contract):
    VERSION: ClassVar[str] = "render_route_v1"
    schema_version: str
    route_id: str
    decision_path: str
    decision_hash: str
    selected_variant_id: str
    selected_plan_path: str
    selected_plan_hash: str
    fallback_variant_id: str | None
    fallback_plan_path: str | None
    fallback_plan_hash: str | None
    pre_render_safety: dict[str, Any] | None
    timeline_output_path: str | None
    render_output_path: str | None
    renderer_validation_path: str | None
    status: str
    provenance: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.schema_version != self.VERSION:
            raise ValueError(f"RenderRoute requires {self.VERSION}")
        for name in ("route_id", "decision_path", "decision_hash", "selected_variant_id",
                     "selected_plan_path", "selected_plan_hash"):
            _id(getattr(self, name), name)
        for name in ("fallback_variant_id", "fallback_plan_path", "fallback_plan_hash",
                     "timeline_output_path", "render_output_path", "renderer_validation_path"):
            _reference(getattr(self, name), name, required=False)
        if any(value is None for value in (self.fallback_variant_id, self.fallback_plan_path, self.fallback_plan_hash)) and any(
                value is not None for value in (self.fallback_variant_id, self.fallback_plan_path, self.fallback_plan_hash)):
            raise ValueError("fallback metadata must be complete or absent")
        if self.pre_render_safety is not None:
            _object(self.pre_render_safety, "pre_render_safety")
            if self.pre_render_safety.get("gate_decision") not in SAFETY_STATES:
                raise ValueError("pre_render_safety.gate_decision is unknown")
        if self.status not in ROUTE_STATES:
            raise ValueError("route status is unknown")
        if self.status == "rendered" and (self.pre_render_safety is None or
                                          self.pre_render_safety.get("gate_decision") != "safe" or
                                          any(getattr(self, name) is None for name in
                                              ("timeline_output_path", "render_output_path", "renderer_validation_path"))):
            raise ValueError("rendered route requires safe pre-render review and output references")
        _provenance(self.provenance)
