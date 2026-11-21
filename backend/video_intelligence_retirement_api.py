"""Compatibility navigation and compact research activity; storage/execution stay separate."""
import sqlite3
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from ideogen_pipeline import config
from ideogen_pipeline.creator_sources import read_catalog
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
from ideogen_pipeline.video_intelligence.legacy import resolve_legacy
from ideogen_pipeline.research_queue import ACTIVE_STATES

router = APIRouter()


def vi_api():
    if __package__:
        from . import video_intelligence_api
    else:
        import video_intelligence_api
    return video_intelligence_api


@router.get('/legacy/resolve')
def legacy_resolution(kind: Literal['job', 'creator', 'source', 'batch', 'short', 'compare'], record_id: str,
                      context_id: str | None = None, a: str | None = None, b: str | None = None):
    vi = vi_api()
    try:
        return resolve_legacy(kind, record_id, vi.library_items(), DatasetRegistry(vi._paths()[1]),
                              read_catalog(config.db_path()), context_id=context_id, a=a, b=b)
    except (ValueError, OSError, sqlite3.Error):
        raise HTTPException(503, 'Legacy records could not be read. No record was changed.') from None


@router.get('/research-activity')
def research_activity(offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    vi = vi_api()
    db = config.db_path()
    result = {'schema_version': 'research_activity_v1', 'items': [], 'total': 0, 'active_count': 0, 'offset': offset, 'limit': limit}
    if not db.is_file():
        return result
    try:
        with sqlite3.connect(f'file:{db}?mode=ro', uri=True) as conn:
            conn.row_factory = sqlite3.Row
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'research_queue_items' not in tables:
                return result
            result['total'] = conn.execute('SELECT count(*) FROM research_queue_items').fetchone()[0]
            result['active_count'] = conn.execute(f"SELECT count(*) FROM research_queue_items WHERE status IN ({','.join('?' for _ in ACTIVE_STATES)})", ACTIVE_STATES).fetchone()[0]
            rows = conn.execute('SELECT r.*, (SELECT stage FROM stage_runs s WHERE s.job_id=r.job_id AND s.status=\'running\' ORDER BY started_at DESC LIMIT 1) current_stage FROM research_queue_items r ORDER BY r.created_at DESC,r.id DESC LIMIT ? OFFSET ?', (limit, offset)).fetchall()
        library = vi.library_items() if rows else []
        reg = DatasetRegistry(vi._paths()[1])
        for row in rows:
            route = resolve_legacy('job', row['job_id'] or '', library, reg)
            result['items'].append({key: row[key] for key in ('id', 'catalog_title', 'creator_display_name', 'creator_handle', 'status', 'created_at', 'current_stage')} | {
                'source_route': route['destination'], 'can_retry': row['status'] == 'failed',
                'failure_summary': 'Research failed. Retry explicitly; existing successful evidence is preserved.' if row['status'] == 'failed' else None})
        return result
    except (ValueError, OSError, sqlite3.Error):
        raise HTTPException(503, 'Research activity could not be read. Existing work remains unchanged.') from None

@router.get('/library/{identity_id}/source-artifacts/{artifact}')
def cached_source_artifact(identity_id: str, artifact: Literal['source_analysis', 'curves', 'events', 'scenes']):
    from ideogen_pipeline.jobs import queue
    vi = vi_api()
    identity = vi._evidence_identity(identity_id)
    # Fixed source-evidence allowlist; never expose config, credentials or generated edit artifacts.
    for job_id in sorted(identity.analyzer_job_ids):
        job = queue.get_job(job_id)
        if job:
            data, _ = vi._read_cached_envelope(job.dir, artifact)
            if isinstance(data, (dict, list)):
                return {'artifact': artifact, 'job_id': job_id, 'data': data, 'scope': 'cached_source_evidence'}
    raise HTTPException(404, 'This cached source artifact is unavailable. No analysis was started.')
