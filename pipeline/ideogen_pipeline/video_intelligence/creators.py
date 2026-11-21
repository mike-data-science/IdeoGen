"""Local catalog projection. No lookup, acquisition, matching-by-title or job writes."""
from dataclasses import asdict, is_dataclass
from ideogen_pipeline.creator_sources import read_catalog, _creator_view, _video_view
from .identity import SourceEvidence, compare_sources


def project_creators(db_path, library_items, creator_id=None):
    library = [asdict(row) if is_dataclass(row) else row for row in library_items]
    def project_video(row):
        row = _video_view(row)
        direct = [item for item in library if str(row['id']) in item.get('creator_catalog_ids', [])]
        matches = []
        if not direct:
            left = SourceEvidence('creator_video', str(row['id']), original_url=row.get('canonical_url'),
                                  platform=row.get('platform'), platform_media_id=row.get('external_video_id'),
                                  duration_s=row.get('duration_sec') or None)
            for item in library:
                right = SourceEvidence('library_source', item['identity_id'], media_sha256=item.get('media_sha256'),
                                       original_url=item.get('normalized_url'), platform=item.get('platform'),
                                       platform_media_id=item.get('platform_media_id'), duration_s=item.get('duration_s'),
                                       explicit_refs=[left.ref] if row.get('analysis_job_id') and row['analysis_job_id'] in item.get('analyzer_job_ids', []) else [])
                match = compare_sources(left, right)
                if match.status != 'unresolved':
                    matches.append({'identity_id': item['identity_id'], 'state': match.status,
                                    'method': match.method, 'reason': match.reason})
        verified = [match for match in matches if match['state'] == 'verified']
        chosen = None
        if len(direct) == 1:
            chosen = direct[0]
        elif not direct and len(verified) == 1:
            chosen = next(item for item in library if item['identity_id'] == verified[0]['identity_id'])
        conflict = (len(direct) > 1 or len(verified) > 1 or
                    any(match['state'] == 'conflict' for match in matches) or
                    bool(chosen and chosen['identity_state'] == 'conflict'))
        if conflict:
            state, chosen = 'conflict', None
        elif chosen:
            state = chosen['identity_state'] if direct else 'verified'
        else:
            state = 'probable' if matches else 'unresolved'
        possible = [{'identity_id': item['identity_id'], 'state': item['identity_state']} for item in direct] if direct and not chosen else matches if not chosen else []
        return {key: row.get(key) for key in ('id', 'title', 'platform', 'external_video_id', 'canonical_url',
                'thumbnail_url', 'published_at', 'duration_sec', 'views', 'likes', 'comments', 'first_seen_at',
                'last_metadata_refresh_at', 'content_type', 'tab_origin', 'analysis_job_id', 'research_queue_status',
                'derived_performance_label', 'manual_performance_label', 'performance_label', 'performance_metric')} | {
            'selected_for_analysis': bool(row.get('selected_for_analysis')), 'selection_reason': row.get('selection_reason'),
            'is_reference': bool(row.get('is_reference')), 'is_editing_reference': bool(row.get('is_editing_reference')),
            'source_identity': chosen['identity_id'] if chosen else None, 'identity_state': state,
            'match_methods': chosen.get('match_methods', []) if chosen else sorted({match['method'] for match in matches}),
            'possible_sources': possible,
            'duration_sec': row.get('duration_sec') if row.get('duration_sec') is not None else chosen.get('duration_s') if chosen else None,
            'analysis_status': chosen.get('analysis_status', 'unknown') if chosen else 'unknown',
            'analysis_available': bool(chosen and chosen.get('source_analysis_available')),
            'local_available': chosen.get('local_available') if chosen else None,
            'visibility_state': chosen.get('visibility_state') if chosen else None,
            'catalog_analysis_status': row.get('analysis_status')}
    result = []
    for creator in read_catalog(db_path, creator_id):
        videos = [project_video(row) for row in creator['videos']]
        result.append({**_creator_view(creator, include_videos=False), 'schema_version': 'creator_catalog_projection_v1',
                       'videos': videos, 'analyzed_count': sum(video['analysis_available'] for video in videos),
                       'local_media_count': sum(video['local_available'] is True for video in videos),
                       'library_count': sum(video['source_identity'] is not None for video in videos)})
    return result
