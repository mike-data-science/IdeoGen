"""Portable acquisition metadata contract; imports no server or analysis modules."""
from datetime import datetime, timezone
from urllib.parse import urlparse

def public_metadata(raw):
    """Allowlist extractor metadata: never persist headers, cookies or signed format URLs."""
    keys = ('id', 'webpage_url', 'canonical_url', 'title', 'description', 'tags', 'timestamp', 'upload_date',
            'duration', 'width', 'height', 'thumbnail', 'uploader', 'uploader_id', 'channel', 'channel_id',
            'view_count', 'like_count', 'comment_count', 'share_count', 'save_count', 'track', 'artist',
            'album', 'original_sound', 'is_short', 'live_status')
    result = {}
    for key in keys:
        v = raw.get(key)
        if isinstance(v, (str, int, float, bool)) or v is None:
            if isinstance(v, str): v = v[:20000 if key == 'description' else 2000]
            result[key] = v
        elif key == 'tags' and isinstance(v, list): result[key] = [str(s)[:100] for s in v[:100]]
    for key in ('thumbnail', 'webpage_url', 'canonical_url'):
        if result.get(key):
            u = urlparse(result[key])
            if u.scheme != 'https' or u.username or u.password: result[key] = None
    return result


def acquisition_result(raw, *, worker_id=None, media=None, tool_version=None):
    from ..identity import normalize_url, platform_identity
    raw = public_metadata(raw)
    url = normalize_url(raw.get('webpage_url') or raw.get('canonical_url'))
    platform, item_id = platform_identity(url or '')
    if platform not in {'youtube','instagram','tiktok'} or not item_id: raise ValueError('Unsupported public video identity')
    return {'schema_version': 'acquisition_result_v1', 'platform': platform,
            'platform_item_id': item_id, 'canonical_url': url,
            'creator': {'creator': raw.get('uploader') or raw.get('channel'), 'creator_id': raw.get('channel_id'), 'creator_handle': raw.get('uploader_id')},
            'metadata': raw, 'media': media, 'content_hash': (media or {}).get('sha256'),
            'thumbnail_ref': raw.get('thumbnail'),
            'metrics_snapshot': {k:raw.get(v) for k,v in [('views','view_count'),('likes','like_count'),('comments','comment_count'),('shares','share_count'),('saves','save_count')]},
            'audio_metadata': {k:raw.get(k) for k in ('track','artist','album','original_sound')},
            'provenance': {'mode': 'local_worker' if worker_id else 'cloud', 'worker_id': worker_id,
                'tool': 'yt-dlp', 'tool_version': tool_version, 'captured_at': datetime.now(timezone.utc).isoformat()}}
