"""Read-only, paged learning views over Dataset Factory records."""
import hashlib
import json

from ..dataset_factory.batches import list_batches
from ..dataset_factory.registry import COLLECTIONS
from .review import _supported
from .legacy import batch_identity


def dataset_health(reg):
    manifest_path = reg.root / "manifest_v1.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
    snapshot_id = manifest.get("backup_snapshot_id")
    snapshot = {}
    if isinstance(snapshot_id, str) and len(snapshot_id) == 64 and all(c in "0123456789abcdef" for c in snapshot_id):
        path = reg.root / "backups" / snapshot_id / "manifest.json"
        if path.is_file():
            from ..dataset_factory.backup import validate_manifest
            snapshot = json.loads(path.read_text())
            validate_manifest(snapshot, snapshot_id)
    coverage = []
    for name, (filename, _, _) in COLLECTIONS.items():
        path = reg.path(name)
        if not path.is_file():
            continue
        saved = snapshot.get("files", {}).get(filename)
        matches = bool(saved and hashlib.sha256(path.read_bytes()).hexdigest() == saved.get("sha256"))
        coverage.append({"collection": name, "matches_snapshot": matches if snapshot else None})
    return {"snapshot_id": snapshot_id, "recorded_backup_status": manifest.get("media_backup_status", "unknown"),
            "snapshot_created_at": snapshot.get("created_at"), "coverage": coverage,
            "verification_scope": "Recorded snapshot only; no live cloud verification. Library media and job/catalog databases are separate.",
            "changed_collections": sum(row["matches_snapshot"] is False for row in coverage) if snapshot else None}


def project_learning(reg, reviews, library, *, identity_id=None, section="sources", offset=0, limit=20, batch_id=None):
    data = {name: reg.read(name) for name in ("sources", "shorts", "examples", "preferences", "performance")}
    batches = list_batches(reg)
    owner = next((item for item in library if item.identity_id == identity_id), None)
    source_ids = set(owner.dataset_source_ids) if owner else {r["source_id"] for r in data["sources"]} if identity_id is None else set()
    scoped = [r for r in reviews if identity_id is None or r.source_identity == identity_id]
    shorts = {r.short_id: r for r in scoped}
    examples = [r for r in data["examples"] if r["source_id"] in source_ids]
    preferences = [r for r in data["preferences"] if r["short_a_id"] in shorts and r["short_b_id"] in shorts]
    performance = [r for r in data["performance"] if r["short_id"] in shorts]
    scoped_batches = [b for b in batches if identity_id is None or b["source_id"] in source_ids or b.get("source_identity_id") == identity_id]
    counts = {"sources": len(source_ids), "reference_shorts": len(scoped), "training_examples": len(examples),
              "reviews": sum(r.review_count for r in scoped), "preferences": len(preferences), "performance": len(performance),
              "needs_review": sum(r.current_status == "unreviewed" for r in scoped),
              "needs_fix": sum(r.current_status == "needs_fix" for r in scoped),
              "missing_performance": sum(not r.performance_available for r in scoped),
              "source_groups": len({b["source_id"] for b in scoped_batches} | source_ids)}
    status_counts = {state: sum(r.current_status == state for r in scoped) for state in ("approved", "needs_fix", "rejected", "unreviewed")}
    title = lambda sid: shorts[sid].display_title if sid in shorts else "Unknown short"
    rows = []
    if section == "sources":
        for source in data["sources"]:
            if source["source_id"] not in source_ids:
                continue
            owners = [item for item in library if source["source_id"] in item.dataset_source_ids]
            item = owners[0] if len(owners) == 1 else None
            ids = {r.short_id for r in reviews if r.source_id == source["source_id"]}
            rows.append({"source_id": source["source_id"], "identity_id": item.identity_id if item else None,
                         "title": item.source_title if item else source.get("provenance", {}).get("display_title") or "Untitled source video",
                         "thumbnail_url": item.thumbnail_url if item else None, "duration_s": source["duration_s"],
                         "short_count": len(ids), "example_count": sum(r["source_id"] == source["source_id"] for r in data["examples"]),
                         "review_count": sum(r.review_count for r in reviews if r.short_id in ids),
                         "visibility": item.visibility_state if item else "unknown"})
    elif section == "shorts":
        rows = [{k: v for k, v in r.to_dict().items() if k != "history"} |
                {"example_count": sum(e["short_id"] == r.short_id for e in examples)} for r in scoped]
    elif section == "examples":
        rows = [{"example_id": r["example_id"], "short_id": r["short_id"], "title": title(r["short_id"]),
                 "source_id": r["source_id"], "source_identity": shorts[r["short_id"]].source_identity if r["short_id"] in shorts else None, "created_at": r["created_at"],
                 "evidence": {name: "available" if _supported(r.get(name + "_dna")) else "unknown" for name in ("story", "edit", "visual", "audio", "caption")},
                 "alignment_state": r["source_alignment"]["status"], "review_status": shorts[r["short_id"]].current_status if r["short_id"] in shorts else "unknown",
                 "provenance": {k: v for k, v in r["provenance"].items() if isinstance(v, (str, int, float, bool)) or v is None}}
                for r in reversed(examples)]
    elif section == "reviews":
        rows = [{"short_id": r.short_id, "title": r.display_title, "source_identity": r.source_identity,
                 "current": entry == r.current_review, **entry} for r in scoped for entry in reversed(r.history)]
    elif section == "preferences":
        latest = {tuple(sorted((r["short_a_id"], r["short_b_id"]))): r["preference_id"] for r in preferences}
        rows = [{**r, "title_a": title(r["short_a_id"]), "title_b": title(r["short_b_id"]),
                 "source_identity": shorts[r["short_a_id"]].source_identity if shorts[r["short_a_id"]].source_identity == shorts[r["short_b_id"]].source_identity else None,
                 "current": latest[tuple(sorted((r["short_a_id"], r["short_b_id"])))] == r["preference_id"]} for r in reversed(preferences)]
    elif section == "performance":
        rows = [{**r, "title": title(r["short_id"]), "source_identity": shorts[r["short_id"]].source_identity} for r in reversed(performance)]
    elif section == "intakes":
        if batch_id:
            scoped_batches = [row for row in scoped_batches if row["batch_id"] == batch_id]
        rows = [{"batch_id": b["batch_id"], "title": b.get("source_title") or "Reference intake",
                 "source_url": b.get("source_url"), "source_id": b["source_id"], "status": b["status"], "short_count": len(b["shorts"]),
                 "created_at": b["created_at"], "identity_id": batch_identity(b, library)} for b in scoped_batches]
    return {"schema_version": "learning_projection_v1", "source_identity": identity_id, "counts": counts,
            "review_status_counts": status_counts, "section": section, "items": rows[offset:offset + limit],
            "total": len(rows), "offset": offset, "limit": limit}
