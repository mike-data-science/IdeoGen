"""Explicit catalog lookup and metadata-only Library handoff; no media/job execution."""
from urllib.parse import urlparse
from ideogen_pipeline.creator_sources import normalize_youtube_creator, read_catalog, _creator_view
from .identity import normalize_url
from .intake import append_source, url_record, validate_source_url, matching_source


def lookup_creator(db_path, source):
    parsed = normalize_youtube_creator(source)
    channel_id = urlparse(parsed['canonical_channel_url']).path.removeprefix('/channel/')
    for row in read_catalog(db_path):
        if (normalize_url(row['canonical_channel_url']) == normalize_url(parsed['canonical_channel_url']) or
            parsed['handle'] and (row.get('handle') or '').casefold() == parsed['handle'].casefold() or
            channel_id.startswith('UC') and row.get('external_creator_id') == channel_id):
            return {'state': 'existing', 'platform': 'youtube', 'normalized_source': parsed['canonical_channel_url'],
                    'creator': _creator_view(row, include_videos=False)}
    return {'state': 'not_in_catalog', 'platform': 'youtube', 'normalized_source': parsed['canonical_channel_url'],
            'handle': parsed['handle'], 'creator': None}


def add_catalog_sources(creator, video_ids, items, intake_path):
    """Each item resolves independently. A possible match never gets merged or acquired."""
    videos = {row['id']: row for row in creator['videos']}
    results = []
    for video_id in dict.fromkeys(video_ids):
        video = videos.get(video_id)
        result = {'video_id': video_id, 'identity_id': None}
        if not video:
            results.append({**result, 'state': 'could_not_resolve', 'message': 'Video is not in this creator catalog'}); continue
        if video['identity_state'] == 'conflict':
            results.append({**result, 'state': 'could_not_resolve', 'message': 'Conflicting source evidence'}); continue
        if video['identity_state'] == 'probable' or video.get('possible_sources'):
            results.append({**result, 'state': 'possible_match', 'identity_id': video.get('source_identity') or
                            next((match['identity_id'] for match in video.get('possible_sources', [])), None),
                            'message': 'Possible existing source; inspect it in Library before acquisition'}); continue
        if video.get('source_identity'):
            results.append({**result, 'state': 'already_in_library', 'identity_id': video['source_identity']}); continue
        try:
            url, platform, media_id = validate_source_url(video.get('canonical_url') or '')
            duplicate = matching_source(items, url=url, platform=platform, media_id=media_id)
            if duplicate['state'] != 'none':
                owner = next(item for item in items if item.identity_id == duplicate['identity_id'])
                # Library-owned metadata is already added even when it still needs media.
                state = 'already_in_library' if owner.library_source_ids or duplicate['state'] == 'already' else 'possible_match'
                if owner.identity_state == 'conflict':
                    state = 'could_not_resolve'
                results.append({**result, 'state': state, 'identity_id': owner.identity_id}); continue
            row = url_record({'normalized_url': url, 'platform': platform, 'platform_media_id': media_id,
                              'title': video.get('title'), 'creator': creator.get('display_name') or creator.get('handle'),
                              'thumbnail_url': video.get('thumbnail_url'), 'duration_s': video.get('duration_sec'),
                              'metadata_status': 'creator_catalog'})
            row['provenance'] = {'source': 'creator_catalog', 'creator_video_id': video_id, 'creator_source_id': creator['id']}
            try:
                append_source(intake_path, row)
                state = 'added'
            except FileExistsError:
                state = 'already_in_library'
            results.append({**result, 'state': state, 'library_source_id': row['source_id']})
        except (ValueError, OSError):
            results.append({**result, 'state': 'could_not_resolve', 'message': 'Stored URL could not be added; other selections are unaffected'})
    return results
