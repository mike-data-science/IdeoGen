"""Build a read-only identity projection from existing jobs, catalog, and Dataset rows."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sqlite3

from .identity import SourceEvidence, SourceIdentity, bridge_id, compare_sources
from .intake import latest_sources

INDEX_VERSION = "source_identity_index_v1"


def _rows(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _checkpoint(job_dir: Path, stage: str) -> dict:
    path = job_dir / f"{stage}.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text()).get("data") or {}


def collect_evidence(*, registry_root: Path, jobs_db: Path, jobs_root: Path,
                     intake_path: Path | None = None) -> list[SourceEvidence]:
    """Read existing stores only. Ingest fingerprints are not full media hashes."""
    records: list[SourceEvidence] = []
    for row in latest_sources(intake_path) if intake_path else []:
        records.append(SourceEvidence(
            "library_source", row["source_id"], media_sha256=row.get("media_sha256"),
            original_url=row.get("source_url"), platform=row.get("platform"),
            platform_media_id=row.get("platform_media_id"), duration_s=row.get("duration_s"),
            local_media_ref=row.get("local_media_ref"), title=row.get("title"),
            provenance={"record": "library_sources_v1.jsonl"},
        ))
    cache = {row["uri"]: row["local_path"] for row in _rows(registry_root / "local_cache_index_v1.jsonl")}
    for row in _rows(registry_root / "sources_v1.jsonl"):
        media = row["media"]
        provenance = row.get("provenance") or {}
        records.append(SourceEvidence(
            "dataset_source", row["source_id"], media_sha256=media["sha256"],
            original_url=row.get("source_url"), duration_s=row.get("duration_s"),
            local_media_ref=cache.get(media["uri"]),
            durable_artifact_ref=media.get("object_uri") or media["uri"],
            explicit_refs=([f"analyzer_job:{provenance['job_id']}"] if provenance.get("job_id") else []),
            provenance={"record": "sources_v1.jsonl", "job_id": provenance.get("job_id")},
        ))
    if not jobs_db.is_file():
        return records
    with sqlite3.connect(f"file:{jobs_db}?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "jobs" in tables:
            for row in conn.execute("SELECT id, source_type, source, title, campaign_dir, source_provenance_json FROM jobs"):
                job = dict(row)
                provenance = json.loads(job.get("source_provenance_json") or "{}")
                job_dir = jobs_root / (job.get("campaign_dir") or "") / job["id"]
                ingest = _checkpoint(job_dir, "ingest")
                media_value = ingest.get("media_path") or (job["source"] if job["source_type"] == "file" else None)
                media_path = str(job_dir / media_value) if media_value and not Path(media_value).is_absolute() else media_value
                duration = (ingest.get("probe") or {}).get("duration_sec")
                records.append(SourceEvidence(
                    "analyzer_job", job["id"],
                    original_url=provenance.get("canonical_url") or provenance.get("original_source_url") or
                                 (job["source"] if job["source_type"] == "url" else None),
                    platform=provenance.get("platform"), platform_media_id=provenance.get("external_video_id"),
                    creator_id=(str(provenance["creator_source_id"]) if provenance.get("creator_source_id") else None),
                    duration_s=duration, local_media_ref=media_path, title=job.get("title"),
                    explicit_refs=([f"creator_video:{provenance['creator_video_id']}"] if provenance.get("creator_video_id") else []) +
                                  ([provenance["source_ref"]] if isinstance(provenance.get("source_ref"), str) else []),
                    provenance={"checkpoint": str(job_dir / "ingest.json") if ingest else None,
                                "sample_fingerprint": ingest.get("source_hash"),
                                "source_hash_semantics": "ingest sample only; not full SHA-256"},
                ))
        if "creator_videos" in tables:
            for row in conn.execute("SELECT v.id, v.platform, v.external_video_id, v.creator_source_id, "
                                    "v.canonical_url, v.title, v.duration_sec, v.analysis_job_id, "
                                    "c.external_creator_id, c.handle FROM creator_videos v "
                                    "LEFT JOIN creator_sources c ON c.id=v.creator_source_id"):
                video = dict(row)
                records.append(SourceEvidence(
                    "creator_video", str(video["id"]), original_url=video["canonical_url"],
                    platform=video["platform"], platform_media_id=video["external_video_id"],
                    creator_id=(f"{video['platform']}:{video['external_creator_id']}" if video["external_creator_id"]
                                else f"catalog:{video['creator_source_id']}"), duration_s=video["duration_sec"],
                    title=video["title"],
                    explicit_refs=([f"analyzer_job:{video['analysis_job_id']}"] if video["analysis_job_id"] else []),
                    provenance={"record": "creator_videos", "analysis_job_id": video["analysis_job_id"],
                                "creator_handle": video["handle"]},
                ))
    return sorted(records, key=lambda item: item.ref)


def build_index(records: list[SourceEvidence]) -> dict:
    refs = [record.ref for record in records]
    if len(refs) != len(set(refs)):
        raise ValueError("duplicate subsystem reference")
    by_ref = {record.ref: record for record in records}
    pairs = []
    for i, left in enumerate(records):
        for right in records[i + 1:]:
            result = compare_sources(left, right)
            if result.status != "unresolved" or result.method == "weak_metadata":
                pairs.append({"left": left.ref, "right": right.ref, **result.__dict__})
    parent = {ref: ref for ref in refs}

    def root(ref: str) -> str:
        while parent[ref] != ref:
            ref = parent[ref]
        return ref

    # A transitive provenance chain cannot override an observed hash conflict.
    priority = {"exact_media_sha256": 0, "explicit_provenance": 1, "exact_platform_media_id": 2}
    for pair in sorted((p for p in pairs if p["status"] == "verified"), key=lambda p: priority[p["method"]]):
        left_group = {ref for ref in refs if root(ref) == root(pair["left"])}
        right_group = {ref for ref in refs if root(ref) == root(pair["right"])}
        if left_group == right_group:
            continue
        if any(compare_sources(by_ref[a], by_ref[b]).status == "conflict" for a in left_group for b in right_group):
            pair["status"] = "conflict"
            pair["reason"] = "Transitive link blocked by conflicting evidence"
            continue
        parent[root(pair["right"])] = root(pair["left"])
    groups: dict[str, list[SourceEvidence]] = {}
    for record in records:
        groups.setdefault(root(record.ref), []).append(record)
    identities = []
    for group in groups.values():
        group_refs = {item.ref for item in group}
        methods = [p["method"] for p in pairs if p["status"] == "verified" and
                   p["left"] in group_refs and p["right"] in group_refs]
        hashes = sorted({item.media_sha256 for item in group if item.media_sha256})
        if len(hashes) > 1:
            raise ValueError("conflicting media hashes in verified identity")
        missing = []
        if not hashes: missing.append("full_media_sha256")
        if not any(item.local_media_ref and Path(item.local_media_ref).is_file() for item in group):
            missing.append("available_local_media")
        if not any(item.durable_artifact_ref for item in group): missing.append("durable_artifact_reference")
        dangling = sorted({ref for item in group for ref in item.explicit_refs if ref not in by_ref})
        if dangling: missing.append("referenced_record_unavailable")
        identity = SourceIdentity(
            source_id=bridge_id(list(group_refs)), media_sha256=hashes[0] if hashes else None,
            normalized_original_url=next((item.original_url for item in group if item.original_url), None),
            platform=next((item.platform for item in group if item.platform), None),
            platform_media_id=next((item.platform_media_id for item in group if item.platform_media_id), None),
            creator_ids=sorted({item.creator_id for item in group if item.creator_id}),
            duration_s=next((item.duration_s for item in group if item.duration_s is not None), None),
            local_media_refs=sorted({item.local_media_ref for item in group if item.local_media_ref}),
            durable_artifact_refs=sorted({item.durable_artifact_ref for item in group if item.durable_artifact_ref}),
            analyzer_job_ids=sorted(item.record_id for item in group if item.subsystem == "analyzer_job"),
            dataset_source_ids=sorted(item.record_id for item in group if item.subsystem == "dataset_source"),
            creator_research_ids=sorted(item.record_id for item in group if item.subsystem == "creator_video"),
            project_ids=sorted(item.record_id for item in group if item.subsystem == "project"),
            library_source_ids=sorted(item.record_id for item in group if item.subsystem == "library_source"),
            match_status="verified" if len(group) > 1 else "unresolved",
            match_method=min(methods, key=priority.get) if methods else None,
            confidence="high" if len(group) > 1 else "low", missing_evidence=missing,
            provenance={"linked_record_refs": sorted(group_refs), "dangling_explicit_refs": dangling},
        )
        identities.append(identity.to_dict())
    return {"schema_version": INDEX_VERSION, "source_identities": sorted(identities, key=lambda x: x["source_id"]),
            "match_links": sorted(pairs, key=lambda p: (p["left"], p["right"])),
            "counts": {"input_records": len(records), "identities": len(identities),
                       "verified_links": sum(p["status"] == "verified" for p in pairs),
                       "probable_links": sum(p["status"] == "probable" for p in pairs),
                       "conflicts": sum(p["status"] == "conflict" for p in pairs)}}


def overlay_intake(index: dict, rows: list[dict]) -> dict:
    """Project new Library records over a frozen index without rewriting existing identities."""
    # Explicit source-scoped acquisition enriches its existing identity, not a new group.
    identities = [dict(item) for item in index["source_identities"]]
    links = list(index.get("match_links", []))
    attached = 0
    for row in rows:
        owner = next((item for item in identities if item["source_id"] == row.get("source_identity_id")), None)
        if owner is None:
            continue
        ref = f"library_source:{row['source_id']}"
        refs = owner.get("provenance", {}).get("linked_record_refs", [])
        if ref not in refs:
            attached += 1
            links.append({"left": ref, "right": refs[0], "status": "verified", "method": "explicit_provenance",
                          "reason": "Acquisition explicitly names the selected source identity"})
        owner["provenance"] = {**owner["provenance"], "linked_record_refs": sorted(set([*refs, ref]))}
        owner["library_source_ids"] = sorted(set([*owner["library_source_ids"], row["source_id"]]))
        if row.get("local_media_ref"):
            owner["local_media_refs"] = sorted(set([*owner["local_media_refs"], row["local_media_ref"]]))
        for field in ("media_sha256", "duration_s"):
            if row.get(field) is not None:
                owner[field] = row[field]
        owner['missing_evidence'] = [missing for missing in owner['missing_evidence'] if not (
            missing == 'full_media_sha256' and owner.get('media_sha256') or
            missing == 'available_local_media' and any(Path(ref).is_file() for ref in owner['local_media_refs']))]
        for other in identities:
            if other is owner or not row.get("media_sha256") or other.get("media_sha256") != row["media_sha256"]:
                continue
            pair = {"left": ref, "right": other["provenance"]["linked_record_refs"][0], "status": "verified",
                    "method": "exact_media_sha256", "reason": "Acquired media matches a recorded full hash"}
            if pair not in links:
                links.append(pair)
    index = {**index, "source_identities": identities, "match_links": links,
             "counts": {**index["counts"], "input_records": index["counts"]["input_records"] + attached,
                        "verified_links": sum(pair["status"] == "verified" for pair in links)}}
    known_refs = {ref for identity in index["source_identities"]
                  for ref in identity.get("provenance", {}).get("linked_record_refs", [])}
    records = [SourceEvidence(
        "library_source", row["source_id"], media_sha256=row.get("media_sha256"),
        original_url=row.get("source_url"), platform=row.get("platform"),
        platform_media_id=row.get("platform_media_id"), duration_s=row.get("duration_s"),
        local_media_ref=row.get("local_media_ref"), title=row.get("title"))
        for row in rows if f"library_source:{row['source_id']}" not in known_refs]
    if not records:
        return index
    addition = build_index(records)
    links = list(index.get("match_links", [])) + addition["match_links"]
    for record in records:
        for existing in index["source_identities"]:
            refs = existing.get("provenance", {}).get("linked_record_refs") or []
            if not refs:
                continue
            subsystem, record_id = refs[0].split(":", 1)
            representative = SourceEvidence(
                subsystem, record_id, media_sha256=existing.get("media_sha256"),
                original_url=existing.get("normalized_original_url"), platform=existing.get("platform"),
                platform_media_id=existing.get("platform_media_id"), duration_s=existing.get("duration_s"))
            match = compare_sources(record, representative)
            if match.status != "unresolved" or match.method == "weak_metadata":
                links.append({"left": record.ref, "right": representative.ref, **match.__dict__})
    identities = [dict(identity) for identity in index["source_identities"]]
    for added in addition["source_identities"]:
        target = next((identity for identity in identities if identity.get("media_sha256") and
                       identity["media_sha256"] == added.get("media_sha256")), None)
        if any(row.get('source_identity_id') and row['source_id'] in added['library_source_ids'] for row in rows):
            target = None  # Keep a Library-only source's existing route identity after hash discovery.
        if not target:
            identities.append(added)
            continue
        for field in ("library_source_ids", "local_media_refs"):
            target[field] = sorted(set(target[field] + added[field]))
        target["match_status"] = "verified"
        target["match_method"] = "exact_media_sha256"
        target["confidence"] = "high"
        target["missing_evidence"] = [item for item in target["missing_evidence"] if
                                      item != "available_local_media" or not added["local_media_refs"]]
        target["provenance"] = dict(target["provenance"])
        target["provenance"]["linked_record_refs"] = sorted(set(
            target["provenance"].get("linked_record_refs", []) + added["provenance"].get("linked_record_refs", [])))
    identities.sort(key=lambda x: x["source_id"])
    return {"schema_version": INDEX_VERSION, "source_identities": identities,
            "match_links": sorted(links, key=lambda pair: (pair["left"], pair["right"])),
            "counts": {"input_records": index["counts"]["input_records"] + len(records),
                       "identities": len(identities),
                       "verified_links": sum(pair["status"] == "verified" for pair in links),
                       "probable_links": sum(pair["status"] == "probable" for pair in links),
                       "conflicts": sum(pair["status"] == "conflict" for pair in links)}}


def overlay_dataset_sources(index: dict, registry_root: Path) -> dict:
    """Attach new learning records without renaming canonical Library identities."""
    import copy
    result = copy.deepcopy(index)
    cache = {row['uri']: row['local_path'] for row in _rows(registry_root / 'local_cache_index_v1.jsonl')}
    for source in _rows(registry_root / "sources_v1.jsonl"):
        ref = f"dataset_source:{source['source_id']}"
        if any(ref in row.get("provenance", {}).get("linked_record_refs", []) for row in result["source_identities"]):
            continue
        explicit = source.get("provenance", {}).get("source_identity_id")
        digest = source["media"]["sha256"]
        owners = [row for row in result["source_identities"] if row["source_id"] == explicit] if explicit else []
        owners = owners or [row for row in result["source_identities"] if row.get("media_sha256") == digest]
        if not owners:
            # A new native source must enter Library even before it has a job or intake alias.
            fresh = build_index([SourceEvidence('dataset_source', source['source_id'], media_sha256=digest,
                original_url=source.get('source_url'), duration_s=source.get('duration_s'),
                local_media_ref=cache.get(source['media']['uri']),
                durable_artifact_ref=source['media'].get('object_uri') or source['media']['uri'],
                title=source.get('provenance', {}).get('display_title'),
                provenance={'record': 'sources_v1.jsonl'})])
            result['source_identities'].extend(fresh['source_identities'])
            result['counts']['identities'] = len(result['source_identities'])
            result['counts']['input_records'] += 1
            continue
        if len(owners) != 1 or owners[0].get("media_sha256") not in {None, digest}:
            continue
        owner = owners[0]
        owner["dataset_source_ids"] = sorted(set(owner["dataset_source_ids"] + [source["source_id"]]))
        owner["provenance"]["linked_record_refs"] = sorted(set(owner["provenance"]["linked_record_refs"] + [ref]))
    return result


def overlay_analysis_jobs(index: dict, links: list[tuple[str, str]]) -> dict:
    """Link explicit research job provenance without changing subsystem IDs."""
    identities = [dict(identity) for identity in index["source_identities"]]
    pairs = list(index.get("match_links", []))
    added = 0
    for job_id, source_ref in links:
        identity = next((item for item in identities if source_ref in
                         item.get("provenance", {}).get("linked_record_refs", [])), None)
        if identity is None or job_id in identity["analyzer_job_ids"]:
            continue
        identity["analyzer_job_ids"] = sorted([*identity["analyzer_job_ids"], job_id])
        identity["provenance"] = dict(identity["provenance"])
        identity["provenance"]["linked_record_refs"] = sorted([
            *identity["provenance"]["linked_record_refs"], f"analyzer_job:{job_id}"])
        identity["match_status"] = "verified"
        identity["match_method"] = "explicit_provenance"
        identity["confidence"] = "high"
        pairs.append({"left": f"analyzer_job:{job_id}", "right": source_ref, "status": "verified",
                      "method": "explicit_provenance", "reason": "Analysis job names its Library source record"})
        added += 1
    return {**index, "source_identities": identities,
            "match_links": sorted(pairs, key=lambda pair: (pair["left"], pair["right"])),
            "counts": {**index["counts"], "input_records": index["counts"]["input_records"] + added,
                       "verified_links": index["counts"]["verified_links"] + added}}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a read-only Video Intelligence source identity index")
    parser.add_argument("--registry-root", type=Path, required=True)
    parser.add_argument("--jobs-db", type=Path, required=True)
    parser.add_argument("--jobs-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = build_index(collect_evidence(registry_root=args.registry_root, jobs_db=args.jobs_db, jobs_root=args.jobs_root))
    if args.output.exists():
        raise FileExistsError(f"identity index already exists: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result["counts"], sort_keys=True))


def overlay_catalog_links(index: dict, rows: list[dict]) -> dict:
    """Attach explicit intake provenance, preserving existing IDs and probable counterparts."""
    identities = [dict(item) for item in index['source_identities']]
    pairs = list(index.get('match_links', []))
    added = 0
    for row in rows:
        catalog_id = (row.get('provenance') or {}).get('creator_video_id')
        if not isinstance(catalog_id, int):
            continue
        catalog_ref, source_ref = f'creator_video:{catalog_id}', f"library_source:{row['source_id']}"
        if any(catalog_ref in item.get('provenance', {}).get('linked_record_refs', []) for item in identities):
            continue
        owner = next((item for item in identities if source_ref in item.get('provenance', {}).get('linked_record_refs', [])), None)
        if owner is None or owner['match_status'] == 'conflict':
            continue
        owner['creator_research_ids'] = sorted(set([*owner['creator_research_ids'], str(catalog_id)]))
        owner['provenance'] = {**owner['provenance'], 'linked_record_refs': sorted([*owner['provenance']['linked_record_refs'], catalog_ref])}
        if owner['match_status'] != 'probable':
            owner.update(match_status='verified', match_method='explicit_provenance', confidence='high')
        pairs.append({'left': catalog_ref, 'right': source_ref, 'status': 'verified', 'method': 'explicit_provenance',
                      'reason': 'Library intake explicitly names its catalog video'})
        added += 1
    return {**index, 'source_identities': identities, 'match_links': pairs,
            'counts': {**index['counts'], 'input_records': index['counts']['input_records'] + added,
                       'verified_links': index['counts']['verified_links'] + added}}


if __name__ == "__main__":
    main()
