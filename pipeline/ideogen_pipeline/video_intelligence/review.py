"""Read-only short review projection; Dataset remains the append-only record owner."""
from dataclasses import asdict, dataclass
from pathlib import Path
import re

from ..dataset_factory.contracts import HUMAN_STATUSES
from .library import _rows
from .reference_shorts import _cached_documents, project_reference_shorts


@dataclass
class ReviewItem:
    short_id: str
    display_title: str
    short_type: str
    origin: str
    platform: str | None
    source_id: str | None
    source_identity: str | None
    source_title: str
    source_thumbnail_url: str | None
    source_media_url: str | None
    source_visibility: str
    media_url: str | None
    thumbnail_url: str | None
    duration_s: float | None
    alignment_state: str
    alignment_confidence: float | None
    current_status: str
    current_review: dict | None
    review_count: int
    previous_review_count: int
    history: list[dict]
    evidence_availability: dict[str, str]
    performance_available: bool
    created_at: str | None
    correction_required: bool
    can_review: bool
    review_block_reason: str | None
    schema_version: str = "review_item_v1"
    selection_verdict: str | None = None
    edit_verdict: str | None = None
    overall_human_review: str | None = None
    reference_eligible: bool = False

    def to_dict(self):
        return asdict(self)


def review_history(short_id: str, examples: list[dict], labels: list[dict]) -> tuple[list[dict], dict | None]:
    """Keep append-order precedence; embedded labels have locators, not invented IDs."""
    history = []
    matching = [row for row in examples if row.get("short_id") == short_id]
    for example in matching:
        for position, label in enumerate(example.get("human_labels") or []):
            history.append({"label_id": None, "example_id": example["example_id"],
                            "position": position, "storage": "embedded", "label": label})
    current = next((row for row in reversed(history) if matching and row["example_id"] == matching[-1]["example_id"]), None)
    for record in labels:
        if record.get("short_id") == short_id:
            row = {"label_id": record["label_id"], "example_id": None, "position": None,
                   "storage": "standalone", "label": record["label"]}
            history.append(row)
            current = row
    for row in history:
        if row["label"].get("status") not in HUMAN_STATUSES:
            raise ValueError("Unreadable review verdict")
    return history, current


def _supported(value):
    if isinstance(value, dict):
        return any(_supported(v) for k, v in value.items() if k not in {"confidence", "method", "status", "unknown"}
                   and not k.endswith(("_ref", "_refs")))
    if isinstance(value, list):
        return any(_supported(v) for v in value)
    return value is not None and value != "unknown" and value != ""


def project_reviews(root: Path, library: list, identities: list) -> list[ReviewItem]:
    sources = {r["source_id"]: r for r in _rows(root / "sources_v1.jsonl")}
    shorts = _rows(root / "shorts_v1.jsonl")
    examples = _rows(root / "training_examples_v1.jsonl")
    labels = _rows(root / "human_labels_v1.jsonl")
    performance = _rows(root / "performance_v1.jsonl")
    _, local = _cached_documents(root) if shorts else ({}, {})
    # Resolve only native membership; probable counterparts never contribute records.
    owners = {}
    for item in library:
        for source_id in item.dataset_source_ids:
            owners.setdefault(source_id, []).append(item)
    mappings = {}
    for identity in identities:
        if identity.dataset_source_ids:
            mappings[identity.source_id] = {r["short_id"]: r for r in project_reference_shorts(identity, root, [])}
    results = []
    for short in shorts:
        short_id, source_id = short["short_id"], short["source_id"]
        owner = owners.get(source_id, [])
        item = owner[0] if len(owner) == 1 else None
        mapping = mappings.get(item.identity_id, {}).get(short_id, {}) if item else {}
        history, current = review_history(short_id, examples, labels)
        matching = [e for e in examples if e.get("short_id") == short_id and e.get("source_id") == source_id]
        example = matching[-1] if matching else None
        evidence = {name: "available" if example and _supported(example.get(name + "_dna")) else "unknown"
                    for name in ("story", "edit", "visual", "caption", "audio")}
        if mapping.get("alignment_state") != "unavailable" and mapping.get("retained_source_spans"):
            evidence["edit"] = "available"
        media = short.get("media") or {}
        available = media.get("uri") in local and bool(media.get("sha256"))
        source = sources.get(source_id, {})
        source_media = source.get("media") or {}
        source_url = f"/api/dataset/media/{source_media['sha256']}" if source_media.get("uri") in local and source_media.get("sha256") else None
        provenance = short.get("provenance") or {}
        title = provenance.get("display_title") or provenance.get("title") or mapping.get("display_title") or f"{short.get('origin', 'Unknown').title()} short"
        source_title = source.get("provenance", {}).get("display_title") or (item.source_title if item else source.get("provenance", {}).get("title"))
        if not source_title or source_title == source_id or re.fullmatch(r"[a-f0-9]{64}|source_identity_\w+", source_title):
            source_title = f"Untitled {getattr(item, 'platform', None) or 'source'} video"
        short_type = provenance.get("short_type", "unknown")
        if short_type not in {"reference", "generated", "published", "unknown"}:
            short_type = "unknown"
        if short_type == "unknown" and mapping.get("alignment_state") == "known_generation":
            short_type = "generated"
        can_review = available and item is not None
        status = current["label"]["status"] if current else "unreviewed"
        results.append(ReviewItem(
            short_id=short_id, display_title=title, short_type=short_type, origin=short.get("origin", "unknown"),
            platform=short.get("platform"), source_id=source_id, source_identity=item.identity_id if item else None,
            source_title=source_title,
            source_thumbnail_url=item.thumbnail_url if item else None, source_media_url=source_url,
            source_visibility=item.visibility_state if item else "unknown",
            media_url=f"/api/dataset/media/{media['sha256']}" if available else None,
            thumbnail_url=f"/api/dataset/media/{media['sha256']}/thumbnail" if available else None,
            duration_s=short.get("duration_s"), alignment_state=mapping.get("alignment_state", "unavailable"),
            alignment_confidence=mapping.get("confidence"), current_status=status, current_review=current,
            review_count=len(history), previous_review_count=max(0, len(history) - int(current is not None)),
            history=history, evidence_availability=evidence,
            performance_available=any(r.get("short_id") == short_id for r in performance),
            created_at=short.get("created_at"), correction_required=status == "needs_fix", can_review=can_review,
            overall_human_review=status, reference_eligible=status == 'approved',
            review_block_reason=None if can_review else "Short media unavailable" if not available else "Source relationship unresolved"))
    priority = {"needs_fix": 0, "unreviewed": 1, "approved": 2, "rejected": 3}
    return sorted(results, key=lambda r: (priority[r.current_status], r.short_id))


def filter_reviews(items: list[ReviewItem], *, status="attention", source_identity=None, origin=None,
                   short_type=None, alignment=None, evidence=None, visibility="active") -> list[ReviewItem]:
    visible = []
    for item in items:
        statuses = {"needs_fix", "unreviewed"} if status == "attention" else {status}
        if status != "all" and item.current_status not in statuses:
            continue
        if source_identity and item.source_identity != source_identity:
            continue
        if origin and item.origin != origin or short_type and item.short_type != short_type:
            continue
        if alignment and item.alignment_state != alignment:
            continue
        if evidence and any(v == "available" for v in item.evidence_availability.values()) != (evidence == "available"):
            continue
        if visibility == "active" and item.source_visibility == "archived":
            continue
        visible.append(item)
    return visible
