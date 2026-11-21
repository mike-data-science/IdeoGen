"""Renderer-independent observations from existing AudioSet and measured signal evidence."""
from __future__ import annotations
from ...events.intelligence import build_audio_intelligence

AUDIO_REFERENCE_LIBRARY = {'schema_version':'audio_reference_library_v1','required':False,
    'categories':['impact','whoosh','riser','pop','click','notification','meme','transition'],
    'asset_policy':'user_supplied_or_licensed_only','recognition_status':'not_implemented',
    'future_method':'hash/fingerprint candidates, then acoustic corroboration; no automatic copyrighted packs'}


def beat_observations(intelligence,curves):
    result={'status':'UNKNOWN','tempo_bpm':None,'beat_times_ms':[],
            'reason':'No reliable measured music-only onset sequence'}
    windows=[r for r in intelligence.get('audio_segments',[]) if r['type']=='music' and r['end_ms']-r['start_ms']>=5000]
    if not windows or not curves.get('flux'):return result
    import numpy as np
    import librosa
    grid=float(curves.get('grid_sec') or .1)
    if not 0<grid<=.25:return result
    times=[];tempos=[]
    for window in windows:
        first=int(window['start_ms']/1000/grid);last=int(window['end_ms']/1000/grid)
        flux=np.asarray(curves['flux'][first:last],dtype=float)
        if len(flux)<30 or not np.isfinite(flux).all() or float(flux.std())<1e-6:continue
        tempo,beats=librosa.beat.beat_track(onset_envelope=flux,sr=1000,hop_length=max(1,round(grid*1000)))
        bpm=float(np.asarray(tempo).reshape(-1)[0])
        if len(beats)>=3 and 40<=bpm<=240:
            tempos.append(bpm);times.extend(round((first+int(i))*grid*1000) for i in beats)
    if times:result.update(status='CANDIDATE',tempo_bpm=round(float(np.median(tempos)),2),
                           beat_times_ms=sorted(set(times)),reason='librosa beat tracking on measured music-only spectral flux; not exact musical ground truth')
    return result


def project_audio(*,duration_s,transcript,events=None,curves=None,existing=None):
    events=events or {};curves=curves or {}
    intelligence=existing or build_audio_intelligence(duration=duration_s,transcript_segments=transcript.get('segments',[]),
        legacy_events=events.get('timeline',[]),raw_audio_observations=events.get('raw_audio_observations',[]),
        curves=curves,visual_units=[],shot_cuts=[],caption_emphasis_events=[],text_tracks=[],
        panns_intelligence_available=bool(events))
    speech=[{'schema_version':'speech_region_v1','start_ms':round(s['start']*1000),'end_ms':round(s['end']*1000),
             'speaker':s.get('speaker'),'evidence':'ASR/diarization'} for s in transcript.get('segments',[]) if s.get('end',0)>s.get('start',0)]
    extra=[{'schema_version':'sfx_event_v1','id':e.get('id'),'start_ms':round(e['start']*1000),'end_ms':round(e['end']*1000),
            'type':'vocal_event','subtype':'laughter','confidence':e.get('confidence'),'source_relation':'unknown',
            'evidence':'existing AudioSet/event detector; not proof of an inserted SFX'} for e in events.get('timeline',[])
           if e.get('type') in {'laugh','laughter'} and e.get('end',0)>e.get('start',0)]
    return {**intelligence,'sfx_events':intelligence.get('sfx_events',[])+extra,'observation_version':'audio_observations_v1','speech_regions':speech,
            'music_regions':intelligence.get('music_segments',[]),'audio_transitions':intelligence.get('ducking_events',[]),
            'energy_observations':intelligence.get('dynamics',{}),
            'beat_observations':beat_observations(intelligence,curves),
            'event_coverage':'AVAILABLE' if events else 'UNKNOWN','audio_reference_library_required':False}
