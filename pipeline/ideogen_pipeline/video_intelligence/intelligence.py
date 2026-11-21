"""Compact inspection of persisted source DNA and immutable run metadata."""

from .run_status import read_run_snapshot, read_source_records


FEATURES = {
    "Story": ("speech_story", ("semantic_units", "story_segments", "hooks", "payoff_relationships", "speaker_structure", "speech_signals", "story_beats"), "Story"),
    "Visual": ("visual", ("visual_units", "b_roll_segments"), "Visual"),
    "Audio": ("audio", ("music_segments", "sfx_events", "audio_segments", "events"), "Audio"),
    "Editing signals": ("source_editing", ("shots", "cuts", "transitions", "reframes", "zooms", "pattern_interrupts"), "Visual"),
    "Text and layout": ("text_system", ("title_hooks", "caption_tracks", "emphasis_events"), "Visual"),
    "Source layout": ("layout", ("source_layout",), "Visual"),
}


def dna_summary(dna):
    groups = []
    for label, (section, fields, inspector) in FEATURES.items():
        items = []
        for field in fields:
            feature = (dna.get(section) or {}).get(field)
            if not isinstance(feature, dict):
                continue
            value, state = feature.get("value"), feature.get("status")
            category = ("unknown" if state in {None, "unavailable"} else "human" if feature.get("source") == "human" else
                        "generated" if feature.get("source") == "generated" else "inferred" if state == "interpreted" else
                        "observed" if state == "raw" else "unknown")
            if category == "unknown":
                text = "Unknown"
            elif isinstance(value, list):
                text = f"{len(value)} recorded items"
                if value and isinstance(value[0], dict):
                    excerpt = next((value[0][key] for key in ("text", "role", "label", "type")
                                    if isinstance(value[0].get(key), str) and value[0][key]), None)
                    if excerpt:
                        text += f" · {excerpt[:120]}"
            elif isinstance(value, dict):
                facts = [f"{key.replace('_', ' ')}: {v}" for key, v in value.items()
                         if isinstance(v, (str, int, float)) and not isinstance(v, bool)]
                text = " · ".join(facts[:3])[:180] or "Recorded"
            else:
                text = str(value)[:180] if value is not None else "Unknown"
            items.append({"label": field.replace("_", " ").capitalize(), "value": text,
                          "evidence_class": category, "confidence": feature.get("confidence"),
                          "source": feature.get("source"), "method": feature.get("model_or_detector"),
                          "artifact": (feature.get("evidence") or {}).get("artifact"), "inspect": inspector})
        metrics_key = {"speech_story": "structural_metrics", "visual": "ratios_statistics",
                       "audio": "metrics", "source_editing": "metrics", "text_system": "caption_metrics"}.get(section)
        metrics = (dna.get(section) or {}).get(metrics_key, {})
        if isinstance(metrics, dict):
            for key, value in metrics.items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    items.append({"label": key.replace("_", " ").capitalize(), "value": str(value),
                                  "evidence_class": "inferred", "confidence": None, "source": "recorded_metrics",
                                  "method": ((dna.get(section) or {}).get("provenance") or {}).get("method"),
                                  "artifact": "source_analysis.json", "inspect": inspector})
        relationships = (dna.get(section) or {}).get("cross_modal_relationships")
        if isinstance(relationships, list):
            items.append({"label": "Cross-modal relationships", "value": f"{len(relationships)} recorded relationships",
                          "evidence_class": "inferred", "confidence": None, "source": "recorded_relationships",
                          "method": None, "artifact": "source_analysis.json", "inspect": inspector})
        if items:
            groups.append({"label": label, "items": items})
    return groups


def snapshot_evidence(dna):
    if not dna:
        return dict.fromkeys(("transcript", "story", "visual", "audio"), "unknown")
    fields = {"transcript": ("speech_story", "transcript"), "story": ("speech_story", "semantic_units"),
              "visual": ("visual", "visual_units"), "audio": ("audio", "audio_segments")}
    return {name: "available" if ((dna.get(section) or {}).get(field) or {}).get("status") in
            {"raw", "interpreted", "corrected"} else "missing" for name, (section, field) in fields.items()}


def safe_failure(run, stages):
    if run["status"] not in {"failed", "unavailable"}:
        return None
    failed = sorted((row for row in stages if row["status"] == "failed"),
                    key=lambda row: (row.get("started_at") or 0, row["stage"]), reverse=True)
    stage = failed[0]["stage"] if failed else None
    error = run.get("error") or ""
    summary = ("No speech was found. This profile needs dialogue." if "No speech was found" in error else
               "Required analysis output is unavailable." if "Required transcript or source analysis" in error else
               "DNA could not be persisted for this historical run." if "Analyzer detail scope" in error else
               f"Analysis failed during {stage.replace('_', ' ')}." if stage else
               "Analysis failed. Earlier evidence is preserved." if run["status"] == "failed" else None)
    return {"summary": summary, "stage": stage} if summary else None


def project_intelligence(identity_id, job_ids, db_path, jobs_root, status, cached_groups):
    jobs, runs, stages = read_source_records(job_ids, db_path)
    by_id = {job["id"]: job for job in jobs}
    history = []
    owner_dna = None
    for run in runs:
        envelope, available = read_run_snapshot(run, by_id.get(run["job_id"]), jobs_root)
        dna = envelope["video_dna"] if envelope else None
        if run["analysis_run_id"] == status["dna_run_id"]:
            owner_dna = dna
        # Mutable checkpoint/stage tables belong to the latest attempt for this job, not every old run.
        latest_for_job = next(row for row in runs if row["job_id"] == run["job_id"])
        run_stages = [row for row in stages if row["job_id"] == run["job_id"]] if run is latest_for_job else []
        history.append({"analysis_run_id": run["analysis_run_id"], "job_id": run["job_id"],
                        "status": run["status"], "created_at": run["created_at"], "completed_at": run.get("completed_at"),
                        "schema_version": run["schema_version"], "analyzer_version": run["analyzer_version"],
                        "pipeline_version": run["pipeline_version"], "config_fingerprint": run["config_fingerprint"],
                        "duration_s": (dna.get("source") or {}).get("duration_sec") if dna else None,
                        "dna_availability": available, "evidence_availability": snapshot_evidence(dna),
                        "summary": dna_summary(dna) if dna else [],
                        "provenance": {name: {key: value for key, value in component.items()
                                              if isinstance(value, (str, int, float)) or value is None}
                                       for name, component in ((dna.get("provenance") or {}).get("components") or {}).items()
                                       if isinstance(component, dict)} if dna else {},
                        "stage_states": [{"stage": row["stage"], "status": row["status"]} for row in run_stages],
                        "stage_state_scope": "latest_job_attempt" if run_stages else "unavailable",
                        "failure": safe_failure(run, run_stages)})
    limitations = []
    if owner_dna:
        for section in ("speech_story", "visual", "audio", "source_editing", "text_system"):
            limitations.extend(str(value)[:240] for value in (owner_dna.get(section) or {}).get("limitations", []) if isinstance(value, str))
    return {"schema_version": "source_intelligence_runs_v1", "source_identity_id": identity_id,
            "status": status, "summary_origin": "persisted_dna" if owner_dna else "cached_evidence",
            "summary": dna_summary(owner_dna) if owner_dna else cached_groups,
            "limitations": list(dict.fromkeys(limitations))[:12], "runs": history}
