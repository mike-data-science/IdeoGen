"""Human corrections remain separate from detector findings until reviewed."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any

from .alignment import stable_id

CORRECTION_FIELDS = {
    "source_identity": {"source_id", "status"},
    "alignment_span": {"final_start_ms", "final_end_ms", "source_start_ms", "source_end_ms"},
    "edit_label": {"decision"},
    "story_role": {"beat"},
}
STORY_BEATS = {"hook", "context", "proof", "escalation", "payoff", "cta"}


def validate_correction(correction: dict[str, Any], document: dict[str, Any]) -> None:
    kind, field = correction.get("target_kind"), correction.get("field")
    if kind not in CORRECTION_FIELDS or field not in CORRECTION_FIELDS[kind]:
        raise ValueError("Unsupported human correction target/field")
    target = correction.get("target_id")
    if kind == "source_identity":
        valid_targets = {document["source_resolution"]["id"]}
    elif kind in {"alignment_span", "edit_label"}:
        valid_targets = {item["id"] for item in document.get("alignment") or []}
    else:
        valid_targets = {item["id"] for values in (document.get("story") or {}).values() for item in values}
    if target not in valid_targets:
        raise ValueError("Human correction target does not exist")
    value = correction.get("value")
    if field == "decision" and value not in {"KEEP", "MOVE", "UNKNOWN", "CUT"}:
        raise ValueError("Invalid corrected edit label")
    if field == "beat" and value not in STORY_BEATS:
        raise ValueError("Invalid corrected story role")
    if field.endswith("_ms") and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
        raise ValueError("Corrected time must be nonnegative integer milliseconds")
    if field in {"source_id", "status"} and not isinstance(value, str):
        raise ValueError("Corrected source identity must be text")
    if field == "status" and value not in {"exact_source", "probable_source", "audio_only", "unavailable"}:
        raise ValueError("Invalid corrected source status")
    if field == "source_id" and not value:
        raise ValueError("Corrected source ID must be nonempty")
    if correction.get("source") != "human" or not isinstance(correction.get("reviewer_id"), str) or not correction["reviewer_id"]:
        raise ValueError("Human correction requires reviewer and human provenance")
    if not isinstance(correction.get("confidence"), (float, int)) or not 0 <= correction["confidence"] <= 1:
        raise ValueError("Human correction requires confidence")
    if not isinstance(correction.get("evidence"), list) or not correction["evidence"]:
        raise ValueError("Human correction requires nonempty evidence")
    if not isinstance(correction.get("created_at"), str) or not correction["created_at"]:
        raise ValueError("Human correction requires timestamp")


def with_human_correction(document: dict[str, Any], *, target_kind: str, target_id: str,
                          field: str, value: Any, reviewer_id: str, note: str,
                          confidence: float = 1.0, created_at: str | None = None) -> dict[str, Any]:
    """Return new document; do not rewrite machine observations as human fact."""
    if not note.strip():
        raise ValueError("Human correction needs an evidence note")
    copy_doc = copy.deepcopy(document)
    timestamp = created_at or datetime.now(timezone.utc).isoformat()
    correction = {"id": stable_id("human_correction", document["analysis_id"], target_kind,
                                   target_id, field, json.dumps(value, sort_keys=True), reviewer_id, timestamp),
                  "target_kind": target_kind, "target_id": target_id, "field": field,
                  "value": value, "reviewer_id": reviewer_id, "created_at": timestamp,
                  "source": "human", "confidence": confidence,
                  "evidence": [{"kind": "reviewer_note", "text": note}]}
    validate_correction(correction, copy_doc)
    copy_doc.setdefault("human_corrections", []).append(correction)
    copy_doc["identities"].setdefault("human_correction_ids", []).append(correction["id"])
    return copy_doc
