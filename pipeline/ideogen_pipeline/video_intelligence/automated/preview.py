"""Read-only collection work estimate from readable compatible evidence, never analysis."""
import json
from pathlib import Path
from urllib.parse import urlparse
from .contracts import PROFILE


def cache_state(engine, row, *, lightweight=False):
    refs=row.get('artifact_refs',{})
    previous=row.get('cache',{}).get('completed') or {}
    analysis=row.get('analysis') or previous.get('analysis') or {}
    refs={**previous.get('artifact_refs',{}),**refs}
    if lightweight:
        def available(path):
            try:return path.is_file() and path.stat().st_size>0
            except OSError:return False
        def recorded(name):
            sha=(refs.get(name) or {}).get('sha256','')
            return isinstance(sha,str) and len(sha)==64 and all(c in '0123456789abcdef' for c in sha) and available(engine.registry.root/'objects'/sha[:2]/sha)
        compatible=analysis.get('profile')==PROFILE['profile_id'] and recorded('signature')
        media=(row.get('media') or {}).get('sha256') or ''
        downloaded=len(media)==64 and all(c in '0123456789abcdef' for c in media) and available(engine.registry.root/'objects'/media[:2]/media)
        transcript_fact=(row.get('coverage') or analysis.get('coverage') or {}).get('transcript_coverage') or {}
        return {'downloaded':bool(downloaded or available(Path(row.get('cache',{}).get('media_path') or ''))),
                'transcribed':recorded('transcript') and row.get('speech_status')!='UNAVAILABLE' and transcript_fact.get('status') in {'AVAILABLE','COMPLETE','PARTIAL'},
                'analyzed':bool(compatible or recorded('source_analysis')),'fast_ready':bool(compatible),
                'deep_analyzed':bool(recorded('source_analysis'))}
    transcript=False
    if refs.get('transcript'):
        try: transcript=bool(engine.assets.read(refs['transcript']).get('segments'))
        except (OSError,ValueError,KeyError):pass
    directory=row.get('cache',{}).get('job_dir')
    deep=False
    if directory:
        from ...asr.stage import AsrStage
        from ...source_analysis.stage import SourceAnalysisStage
        for name,version in [('asr',AsrStage.schema_version),('source_analysis',SourceAnalysisStage.schema_version)]:
            try:
                value=json.loads((Path(directory)/(name+'.json')).read_text())
                valid=value.get('schema_version')==version and isinstance(value.get('data'),dict)
                if name=='asr':transcript |= valid and bool(value['data'].get('segments'))
                else:deep=valid
            except (OSError,ValueError,KeyError):pass
    compatible=False
    if analysis.get('profile')==PROFILE['profile_id']:
        try:
            compatible=bool(refs.get('signature') and engine.assets.read(refs['signature']))
            deep |= bool(refs.get('source_analysis') and engine.assets.read(refs['source_analysis']))
        except (OSError,ValueError,KeyError):pass
    media=row.get('media') or {}
    available=(engine.registry.root/'objects'/str(media.get('sha256',''))[:2]/str(media.get('sha256',''))).is_file() if media.get('sha256') else False
    return {'downloaded':bool(available or Path(row.get('cache',{}).get('media_path','')).is_file()),
            'transcribed':bool(transcript),'analyzed':bool(compatible or deep),'fast_ready':bool(compatible),'deep_analyzed':bool(deep)}


def collection_preview(engine, cid, *, lightweight=False):
    collection=engine.store.report(cid);items=engine.store.items(cid)
    cache=[cache_state(engine,r,lightweight=lightweight) for r in items]
    platforms={}
    for platform in ['instagram','tiktok','youtube']:
        inputs=[r for r in collection['inputs'] if r.get('platform')==platform or platform in (urlparse(r['value']).hostname or '')]
        diagnostics=[d for d in collection['discovery'] if d.get('input') in inputs]
        blocked=[d for d in diagnostics if d['status'] not in {'SUPPORTED','AVAILABLE'}]
        rows=[r for r in items if r.get('platform')==platform]
        supported=any(d['status'] in {'SUPPORTED','AVAILABLE'} for d in diagnostics)
        state=blocked[0]['status'] if blocked else 'SUPPORTED' if supported else 'NOT_DISCOVERED' if inputs else 'NOT_CONFIGURED'
        platforms[platform]={'status':state,'discovered':len(rows) if supported or rows else None,
            'references':sum(r['role']=='reference' for r in rows) if supported or rows else None,
            'sources':sum(r['role']=='source' for r in rows) if supported or rows else None,
            'metadata_accessible':len(rows),'auth_required_inputs':sum(d['status']=='AUTH_REQUIRED' for d in diagnostics),
            'rate_limited_inputs':sum(d['status']=='RATE_LIMITED' for d in diagnostics),
            'discovery_complete':bool(inputs and not blocked and len(diagnostics)==len(inputs)),
            'posts':sum('/p/' in r.get('canonical_url','') for r in rows) if platform=='instagram' and supported else None,
            'reels':sum('/reel/' in r.get('canonical_url','') for r in rows) if platform=='instagram' and supported else None}
    counts={key:sum(r[key] for r in cache) for key in ['downloaded','transcribed','analyzed','deep_analyzed']}
    sources=[r for r in items if r['role']=='source']
    need_asr=sum(not r['transcribed'] for r in cache);need_fast=sum(not r['fast_ready'] for r in cache)
    return {'schema_version':'analysis_collection_dry_run_v1','collection_id':cid,'platforms':platforms,
        'evidence_basis':'REGISTERED_NONEMPTY_LOCAL_CHECKPOINTS' if lightweight else 'READABLE_COMPATIBLE_ARTIFACTS',
        'social_items_discovered':sum(r['role']=='reference' for r in items),
        'youtube_shorts_discovered':sum(r.get('content_class')=='SHORT_FORM' for r in items),
        'youtube_sources_discovered':sum(r['role']=='source' and r.get('platform')=='youtube' for r in items),
        'youtube_long_form_discovered':sum(r.get('content_class')=='LONG_FORM_SOURCE' for r in sources),
        'youtube_unknown_type':sum(r.get('platform')=='youtube' and r.get('content_class') in {None,'UNKNOWN'} for r in items),
        'already_cached':counts['downloaded'],'already_transcribed':counts['transcribed'],'already_analyzed':counts['analyzed'],
        'already_deep_analyzed':counts['deep_analyzed'],'need_download':len(items)-counts['downloaded'],
        'known_media_duration_s':sum(r.get('duration_s') or 0 for r in items),
        'estimated_source_hours':round(sum(r.get('duration_s') or 0 for r in sources)/3600,3),
        'unknown_duration_count':sum(r.get('duration_s') is None for r in items),
        'unknown_source_duration_count':sum(r.get('duration_s') is None for r in sources),
        'estimated_download_bytes':None,'estimate_warning':'Counts cover discovered items only; blocked accounts remain unknown. No media downloaded.',
        'analysis_work':{'need_asr':need_asr,'fast_items':need_fast,
            'matching_references':sum(r['role']=='reference' and not r.get('match') for r in items),
            'reverse_engineering_references':sum(r['role']=='reference' and not r.get('reference_dna') for r in items),
            'deep_policy':PROFILE['deep_when']},'discovery':collection['discovery'],
        'discovery_complete':bool(collection['discovery']) and all(d['status'] in {'SUPPORTED','AVAILABLE'} for d in collection['discovery']),
        'discovery_truncated':collection.get('discovery_truncated',0)}
