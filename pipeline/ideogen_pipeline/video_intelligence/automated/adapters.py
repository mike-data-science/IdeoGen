"""Public metadata/acquisition boundary; no cookies, private access or invented support."""
from __future__ import annotations
import json
import sqlite3
from pathlib import Path
from urllib.parse import urlparse, quote
from .store import now
from ...video_intelligence.intake import validate_source_url
from ...reverse_edit.alignment import stable_id

class AdapterError(ValueError):
    def __init__(self, code, message):
        self.code=code
        super().__init__(message)

def failure(error):
    from ...ingest.ytdlp import is_auth_error
    text=str(error)
    if any(t in text.lower() for t in ['429', 'too many requests', 'rate limit']): return 'RATE_LIMITED'
    if is_auth_error(text) or any(t in text.lower() for t in ['sign in', 'login required', '401', '403', 'confirm you’re not a bot', "confirm you're not a bot"]): return 'AUTH_REQUIRED'
    return 'UNSUPPORTED' if 'unsupported' in text.lower() else 'FAILED'

def item_metadata(raw, role, provenance):
    value=raw.get('webpage_url') or raw.get('canonical_url') or raw.get('url')
    video_id=raw.get('external_video_id') or raw.get('id')
    if provenance.get('platform')=='youtube' and video_id:
        value=f'https://www.youtube.com/watch?v={video_id}'
    try:
        url, platform, media_id=validate_source_url(value or '')
    except ValueError as error:
        raise AdapterError('UNSUPPORTED',str(error)) from error
    classification, basis = youtube_classification(raw, provenance) if platform=='youtube' else (None, None)
    return {'content_class':classification, 'classification_basis':basis, 'captured_at':now(),
            'item_id':stable_id('collection_item',platform,media_id or url), 'role':role,
            'state':'DISCOVERED','platform':platform,'platform_item_id':media_id,'canonical_url':url,
            'creator_handle':raw.get('uploader_id') or raw.get('handle'),
            'creator_id':raw.get('channel_id') or raw.get('creator_id'),
            'creator':raw.get('uploader') or raw.get('channel') or raw.get('creator'),
            'title':raw.get('title'), 'description':raw.get('description'), 'hashtags':raw.get('tags'),
            'publish_time':raw.get('timestamp') or raw.get('published_at') or raw.get('upload_date'),
            'duration_s':raw.get('duration') or raw.get('duration_sec'),
            'dimensions':[raw['width'],raw['height']] if raw.get('width') and raw.get('height') else None,
            'thumbnail':raw.get('thumbnail') or raw.get('thumbnail_url'),
            'engagement_snapshot':{k:raw.get(field,raw.get(k)) for k,field in [('views','view_count'),('likes','like_count'),
                ('comments','comment_count'),('shares','share_count'),('saves','save_count')]},
            'audio_metadata':{k:raw.get(k) for k in ['track','artist','album','music','original_sound']},
            'discovery_provenance':[provenance], 'raw_metadata':raw, 'identity_state':'unresolved',
            'duplicate_state':'SEPARATE','error':None,'artifact_refs':{}}

def youtube_classification(raw, provenance):
    url=raw.get('webpage_url') or raw.get('url') or ''
    tab=raw.get('tab_origin') or provenance.get('tab')
    if '/shorts/' in url or tab=='shorts' or raw.get('is_short') is True:
        return 'SHORT_FORM','YouTube Shorts URL/catalog'
    if tab=='videos' or raw.get('live_status') in {'is_live','was_live','post_live'}:
        return 'LONG_FORM_SOURCE','YouTube videos catalog/live metadata'
    # Duration alone cannot verify Shorts membership.
    if raw.get('duration',0) and raw['duration']>180 and raw.get('width',0)>raw.get('height',0)>0:
        return 'LONG_FORM_SOURCE','landscape dimensions and duration'
    return 'UNKNOWN','no verified YouTube catalog/type metadata'


def public_catalog(url, *, max_items=None):
    from ...ingest import ytdlp
    args=['--ignore-config','--skip-download','--flat-playlist','--extractor-retries','0',
          '--retries','0','--socket-timeout','15','--dump-single-json']
    if max_items is not None: args+=['--playlist-end',str(max_items)]
    # Existing extractor owns pagination; never add credentials or retry a platform denial.
    return json.loads(ytdlp._run(ytdlp.ensure_ytdlp(lambda *_:None),args+[url]))


class PublicPlatformAdapter:
    def __init__(self, db_path):
        self.db_path=Path(db_path)

    def discover(self, input, *, refresh=False, max_items=None):
        kind, value, role=input['kind'], input['value'], input['role']
        host=(urlparse(value).hostname or '').lower()
        platform=next((p for p in ['youtube','instagram','tiktok'] if host==p+'.com' or host.endswith('.'+p+'.com')),None)
        if host=='youtu.be':platform='youtube'
        platform=platform or input.get('platform')
        if kind=='url':
            return [self.inspect_url(value,role)] if refresh else [item_metadata({'url':value},role,{'input':input,'method':'explicit_url'})]
        if kind in {'hashtag','search'}:
            if platform=='youtube' and kind=='search':
                # Search is inherently bounded; complete creator catalogs are not.
                value='ytsearch'+str(max_items or 100)+':'+value
            elif platform=='instagram' and kind=='hashtag':
                tag=value.lstrip('#')
                if not tag.replace('_','').isalnum():raise AdapterError('UNSUPPORTED','Invalid public hashtag')
                value='https://www.instagram.com/explore/tags/'+quote(tag)+'/'
            else:raise AdapterError('UNSUPPORTED','Hashtag/search has no supported public extractor for this platform/search input')
        if not refresh:
            if platform!='youtube' or kind not in {'creator','youtube_channel'}:
                raise AdapterError('UNSUPPORTED','Public profile metadata requires explicit discovery')
            from ...creator_sources import read_catalog, normalize_youtube_creator
            parsed=normalize_youtube_creator(value)
            creators=read_catalog(self.db_path) if self.db_path.exists() else []
            creator=next((r for r in creators if r.get('canonical_channel_url')==parsed['canonical_channel_url']),None)
            if not creator:raise AdapterError('FAILED','No cached catalog; use Discover metadata')
            return [item_metadata({**v,'creator':creator.get('display_name'),'creator_id':creator.get('external_creator_id'),
                'handle':creator.get('handle')},role,{'platform':'youtube','tab':v.get('tab_origin'),'input':input,
                'method':'existing_creator_catalog','creator_catalog_id':v['id']}) for v in creator.get('videos',[]) if
                (v.get('tab_origin')=='videos' if role=='source' else v.get('tab_origin')=='shorts')]
        tab=None
        if platform=='youtube' and kind in {'creator','youtube_channel'}:
            from ...creator_sources import normalize_youtube_creator
            tab='videos' if role=='source' else 'shorts'
            value=normalize_youtube_creator(value)['canonical_channel_url'].rstrip('/')+'/'+tab
        elif platform=='instagram' and kind=='creator':
            parts=urlparse(value).path.strip('/').split('/')
            if not parts[0] or parts[0] in {'p','reel','explore'} or len(parts)>2 or len(parts)==2 and parts[1]!='reels':
                raise AdapterError('UNSUPPORTED','Use a public Instagram creator profile URL')
            value='https://www.instagram.com/'+parts[0]+'/'
        elif platform=='tiktok' and kind=='creator':
            parts=urlparse(value).path.strip('/').split('/')
            if len(parts)!=1 or not parts[0].startswith('@'):raise AdapterError('UNSUPPORTED','Use a public TikTok @creator profile URL')
        elif kind not in {'youtube_playlist','hashtag','search'}:
            raise AdapterError('UNSUPPORTED','Unknown profile adapter')
        try:
            raw=public_catalog(value,max_items=max_items)
            if not isinstance(raw,dict):raise ValueError('Extractor did not return public metadata')
            rows=[]; seen=set()
            for entry in raw.get('entries') or []:
                if not isinstance(entry,dict):continue
                entry={**{k:raw.get(k) for k in ['channel_id','channel','uploader','uploader_id']},**entry}
                row=item_metadata(entry,role,{'platform':platform,'tab':tab,'input':input,
                    'method':'public_flat_catalog','catalog_id':raw.get('id'),'catalog_url':raw.get('webpage_url')})
                if row['item_id'] not in seen:
                    rows.append(row);seen.add(row['item_id'])
            return rows
        except Exception as error:
            if isinstance(error,AdapterError):raise
            raise AdapterError(failure(error),'Public discovery unavailable: '+str(error)[:500]) from error

    def inspect_url(self, url, role):
        from ...ingest import ytdlp
        normalized, platform, _=validate_source_url(url)
        try:
            meta=ytdlp.fetch_meta(normalized,lambda *_:None,allow_cookies=False)
            return item_metadata({**meta.raw,'webpage_url':normalized},role,{'platform':platform,'method':'public_url_metadata'})
        except Exception as error:
            raise AdapterError(failure(error),'Public metadata unavailable: '+str(error)[:300]) from error

    def download_media(self, item, destination):
        from ...ingest import ytdlp
        try:
            ytdlp.download(item['canonical_url'],Path(destination),lambda *_:None,allow_cookies=False)
        except Exception as error:
            raise AdapterError(failure(error),'Public acquisition failed: '+str(error)[:300]) from error

    def cached_item(self, item):
        from ... import config
        # Collection worker supplies its own registry; this helper only searches existing jobs.
        if not self.db_path.exists(): return None
        with sqlite3.connect(f'file:{self.db_path}?mode=ro',uri=True) as db:
            try: rows=db.execute('SELECT id,source,source_provenance_json FROM jobs ORDER BY created_at DESC').fetchall()
            except sqlite3.OperationalError: return None
        for jid,source,raw in rows:
            provenance=json.loads(raw or '{}')
            matched=False
            for value in [source,provenance.get('canonical_url')]:
                try:
                    _,platform,identity=validate_source_url(value or '')
                    matched |= bool(identity and platform==item.get('platform') and identity==item.get('platform_item_id'))
                except ValueError:pass
            if matched:
                path=Path(source);info={}
                ingest=config.jobs_dir()/jid/'ingest.json'
                if ingest.is_file():
                    try:
                        envelope=json.loads(ingest.read_text());info=envelope.get('data',envelope)
                    except (OSError,ValueError):continue
                if not path.is_file():
                    path=Path(info.get('media_path') or '')
                    if not path.is_absolute():path=config.jobs_dir()/jid/path
                if path.is_file():return {'media_path':str(path),'job_id':jid,'job_dir':str(config.jobs_dir()/jid),
                    'duration_s':info.get('probe',{}).get('duration_sec'),
                    'dimensions':[info['probe'].get('width'),info['probe'].get('height')] if info.get('probe') else None,
                    'ingest_sample_hash':info.get('source_hash')}
        return None
