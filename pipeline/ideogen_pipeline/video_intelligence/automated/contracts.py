"""Collection orchestration contracts; existing jobs and Dataset records own evidence."""
from __future__ import annotations
import copy
from urllib.parse import urlparse

PROFILE = {
    'schema_version': 'analyzer_profile_v1', 'profile_id': 'automated_analyzer_v1',
    'fast_stages': ['ingest', 'asr', 'diarize', 'events'],
    'deep_stages': ['source_analysis'], 'scene_method': 'PySceneDetect',
    'visual_method': 'visual_editing_grammar_v1', 'matching_top_k': 3,
    'deep_when': ['EXACT_SOURCE', 'AMBIGUOUS', 'human_requested', 'training_selected'],
    'resource_limits': {'download': 1, 'asr': 1, 'audio': 1, 'visual': 1, 'matching': 1, 'deep': 1},
    'quality_policy': 'same stage schemas and models for every duration; unavailable remains unknown',
}
STATES = ['DISCOVERED', 'DOWNLOADED', 'TRANSCRIBED', 'FAST_ANALYZED', 'MATCHED',
          'DEEP_ANALYZED', 'REVERSE_ENGINEERED', 'COMPLETE', 'FAILED']
OPERATIONS = {'start', 'pause', 'resume', 'retry'}
MODALITIES = ['transcript', 'audio', 'scene', 'visual', 'text', 'motion', 'broll', 'source_match']
INPUT_KINDS = {'url', 'creator', 'youtube_channel', 'youtube_playlist', 'hashtag', 'search'}

def collection_config(value):
    if not isinstance(value, dict) or value.get('schema_version', 'analysis_collection_v1') != 'analysis_collection_v1':
        raise ValueError('Expected analysis_collection_v1')
    name = value.get('name')
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 160:
        raise ValueError('Collection name is required (1–160 characters)')
    inputs = value.get('inputs', [])
    if not isinstance(inputs, list) or not 1 <= len(inputs) <= 100:
        raise ValueError('Provide 1–100 discovery inputs')
    for row in inputs:
        if not isinstance(row, dict) or row.get('kind') not in INPUT_KINDS or row.get('role') not in {'source', 'reference'}:
            raise ValueError('Invalid input kind or role')
        if row.get('platform') not in {None,'youtube','instagram','tiktok'}:raise ValueError('Unknown input platform')
        text = row.get('value')
        if not isinstance(text, str) or not text.strip() or len(text) > 2000:
            raise ValueError('Discovery input is required')
        if row['kind'] in {'url', 'creator', 'youtube_channel', 'youtube_playlist'}:
            u = urlparse(text)
            host = (u.hostname or '').lower()
            if u.scheme != 'https' or u.username or u.password or u.port not in (None,443) or not any(
                    host == h or host.endswith('.'+h) for h in ['youtube.com','youtu.be','instagram.com','tiktok.com']):
                raise ValueError('Use a public HTTPS YouTube, Instagram or TikTok URL')
    policy = value.get('policy', {})
    if not isinstance(policy, dict):
        raise ValueError('Invalid policy')
    if policy.get('analysis_profile', PROFILE['profile_id']) != PROFILE['profile_id']:
        raise ValueError('Unknown analysis profile')
    maximum = policy.get('max_items')
    if maximum is not None and (isinstance(maximum, bool) or not isinstance(maximum, int) or not 1 <= maximum <= 100000):
        raise ValueError('max_items must be null (all) or 1–100000')
    from datetime import date
    if policy.get('since'): date.fromisoformat(policy['since'])
    if policy.get('platform') not in {None,'youtube','instagram','tiktok'}:raise ValueError('Unknown platform filter')
    if policy.get('download_policy', 'public_only') not in {'public_only', 'cached_only'}:
        raise ValueError('Unknown download policy')
    return {'schema_version':'analysis_collection_v1', 'name':name.strip(), 'inputs':copy.deepcopy(inputs),
            'policy':{'max_items':maximum, 'download_policy':policy.get('download_policy','public_only'),
                      'analysis_profile':PROFILE['profile_id'], 'matching_profile':'reverse_edit_cascade_v1', 'since':policy.get('since'), 'platform':policy.get('platform')}}

def coverage(*, duration_s, transcript=None, audio=None, grammar=None, match=None):
    from ...reverse_edit.reference_video import union_duration
    duration = max(1, round(duration_s * 1000))
    result = {f'{name}_coverage':{'status':'UNKNOWN','ratio':None} for name in MODALITIES}
    if transcript and transcript.get('segments'):
        spans = [(max(0,round(s['start']*1000)),min(duration,round(s['end']*1000))) for s in transcript['segments']
                 if isinstance(s.get('start'),(float,int)) and isinstance(s.get('end'),(float,int)) and s['end']>s['start']]
        result['transcript_coverage'] = {'status':'AVAILABLE','ratio':min(1,round(union_duration(spans)/duration,4)),
                                         'basis':'observed speech time, not ASR accuracy'}
    if audio:
        result['audio_coverage'] = {'status': 'AVAILABLE' if audio.get('status')=='available' else 'UNKNOWN',
                                    'ratio':None, 'basis':'detector/signal coverage; not absence of events'}
    if grammar:
        measured = grammar.get('coverage', {})
        for name in ['visual','motion']:
            unknown = measured.get('layout_unknown_pct' if name=='visual' else 'transform_unknown_pct')
            ratio=max(0,min(1,round(1-unknown/100,4))) if unknown is not None else None
            result[f'{name}_coverage']={'status':'UNKNOWN' if ratio in {None,0} else 'AVAILABLE' if ratio==1 else 'PARTIAL','ratio':ratio}
        scene_method=grammar.get('provenance',{}).get('scene_method')
        result['scene_coverage']={'status':'AVAILABLE' if scene_method and scene_method!='unavailable' else 'UNKNOWN',
                                  'ratio':None,'basis':'scene boundary observations'}
        result['text_coverage']={'status':'PARTIAL' if grammar.get('text_observations') else 'UNKNOWN','ratio':None,'basis':'geometry candidates; OCR may be unavailable'}
        result['broll_coverage']={'status':'PARTIAL' if grammar.get('broll_observations') else 'UNKNOWN','ratio':None,'basis':'candidate observations, not dense verified classification'}
    if match:
        result['source_match_coverage']={'status':match['verdict'],'ratio':match.get('alignment_coverage')}
    return result
