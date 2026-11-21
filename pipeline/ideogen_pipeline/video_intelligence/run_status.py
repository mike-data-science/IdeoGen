"""Read-only source status; execution and evidence completeness are separate."""

import json
import sqlite3
from pathlib import Path


def read_source_records(job_ids, db_path):
    jobs, runs, stages = [], [], []
    if db_path.is_file():
        with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as conn:
            conn.row_factory = sqlite3.Row
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "jobs" in tables:
                jobs = [dict(row) for row in conn.execute("SELECT * FROM jobs") if row["id"] in job_ids]
            if "analysis_runs" in tables:
                runs = [dict(row) for row in conn.execute("SELECT * FROM analysis_runs") if row["job_id"] in job_ids]
            if "stage_runs" in tables:
                stages = [dict(row) for row in conn.execute("SELECT * FROM stage_runs") if row["job_id"] in job_ids]
    jobs.sort(key=lambda row: (row["created_at"], row["id"]), reverse=True)
    runs.sort(key=lambda row: (row["created_at"], row["analysis_run_id"]), reverse=True)
    return jobs, runs, stages


def read_run_snapshot(run, job, jobs_root):
    if run["status"] != "completed" or not run.get("artifact_path") or not job:
        return None, "missing"
    directory = (jobs_root / (job.get("campaign_dir") or "") / job["id"]).resolve()
    path = (directory / run["artifact_path"]).resolve()
    if not directory.is_relative_to(jobs_root.resolve()) or not path.is_relative_to(directory):
        return None, "unknown"
    try:
        document = json.loads(path.read_text())
        if (document.get("analysis_run_id") != run["analysis_run_id"] or
            document.get("schema_version") != run["schema_version"] or
            not isinstance(document.get("video_dna"), dict)):
            return None, "unknown"
        return document, "available"
    except FileNotFoundError:
        return None, "missing"
    except (OSError, ValueError, TypeError, AttributeError):
        return None, "unknown"


def project_status(identity_id, job_ids, db_path, jobs_root, evidence, active, local_available, evidence_jobs=()):
    jobs, runs, stages = read_source_records(job_ids, db_path)
    failed_stages = [row for row in stages if row["status"] == "failed"]
    def public(run):
        return {key: run.get(key) for key in (
            "analysis_run_id", "job_id", "status", "created_at", "started_at", "completed_at",
            "artifact_path", "schema_version", "analyzer_version", "pipeline_version", "config_fingerprint")} if run else None
    latest = runs[0] if runs else None
    successful = next((run for run in runs if run["status"] == "completed"), None)
    dna_run, dna_created = None, None
    dna_unknown = False
    for run in runs:
        job = next((row for row in jobs if row["id"] == run["job_id"]), None)
        document, availability = read_run_snapshot(run, job, jobs_root)
        dna_unknown |= availability == "unknown"
        if document is not None:
            dna_run, dna_created = run, document.get("created_at")
            break
    live = next((job for job in jobs if job["id"] in active), None)
    job = live or (next((row for row in jobs if latest and row["id"] == latest["job_id"]), None)) or (jobs[0] if jobs else None)
    current = next((run for run in runs if live and run["job_id"] == live["id"] and run["status"] == "running"), None)
    running = job and job["status"] in {"pending", "running"}
    try:
        owned = job and json.loads(job.get("source_provenance_json") or "{}").get("video_intelligence_profile") == "video_intelligence_analysis_v1"
    except (TypeError, ValueError):
        owned = False
    interrupted = not live and ((running and owned) or (latest and latest["status"] == "running" and not running))
    if not current and running and not interrupted:
        current = next((run for run in runs if run["job_id"] == job["id"] and run["status"] == "running"), None)
    if live:
        state = "queued" if job["status"] == "pending" or (not current and not active[live["id"]].get("stage")) else "running"
    elif interrupted:
        state = "interrupted"
    elif running:
        state = "queued" if job["status"] == "pending" else "running"
    elif (latest and latest["status"] == "failed") or (not latest and job and job["status"] == "failed"):
        state = "failed"
    elif all(value == "available" for value in evidence.values()):
        state = "complete"
    elif any(value == "available" for value in evidence.values()) or dna_run or successful:
        state = "partial"
    elif "unknown" in evidence.values() or jobs or runs or job_ids:
        state = "unknown"
    else:
        state = "never_analyzed"
    previous = bool((dna_run and latest and dna_run["analysis_run_id"] != latest["analysis_run_id"]) or
                    (job and any(row["id"] in evidence_jobs and
                                 (row["created_at"], row["id"]) < (job["created_at"], job["id"]) for row in jobs)))
    availability = {**evidence, "dna": "available" if dna_run else "unknown" if dna_unknown else "missing"}
    for stage in failed_stages:
        if job and stage["job_id"] == job["id"]:
            for key in {"asr": ("transcript",), "diarize": ("transcript",),
                        "source_analysis": ("story", "visual"), "events": ("audio",)}.get(stage["stage"], ()):
                if availability[key] == "missing":
                    availability[key] = "failed"
    return {"schema_version": "source_analysis_status_v1", "source_identity_id": identity_id,
            "analysis_state": state, "current_run": public(current), "latest_run": public(latest),
            "latest_successful_run": public(successful), "dna_run": public(dna_run),
            "dna_run_id": dna_run["analysis_run_id"] if dna_run else None,
            "dna_schema_version": dna_run["schema_version"] if dna_run else None, "dna_created_at": dna_created,
            "evidence_availability": availability, "can_analyze": bool(local_available and state not in {"queued", "running", "complete"}),
            "can_retry": bool(local_available and state in {"failed", "interrupted"}),
            "has_usable_previous_analysis": previous,
            "job_id": job["id"] if job else None, "current_stage": active.get(job["id"], {}).get("stage") if job else None,
            "progress": active.get(job["id"], {}).get("progress") if job else None}
