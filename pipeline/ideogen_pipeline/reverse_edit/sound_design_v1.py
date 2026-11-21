"""Cheap onset/envelope candidates; measured audio evidence precedes class/visual association."""
from copy import deepcopy
import hashlib
import subprocess
import numpy as np
from scipy.signal import find_peaks
from ..video_intelligence.calibration import digest
from .text_tracks_v2 import intersection

VERSION='sound_design_intelligence_v1.2'
SAMPLE_RATE=16000
KNOWN_SOUND_ASSET_CONTRACT={'schema_version':'known_sound_asset_v1','fields':['asset_id','fingerprint_ref','embedding_ref','label','source','confidence'],
    'identity':'Exact PCM SHA or candidate compact acoustic shape; mixture signatures are not isolated-asset proof','embedding_required':False,'assets_downloaded':False}
ALIASES={'IMPACT':'IMPACT_HIT','HIT':'IMPACT_HIT','BASS_HIT':'BASS_HIT','WHOOSH':'WHOOSH','SWISH':'SWISH','RISER':'RISER','DOWNER':'DOWNER','CLICK':'CLICK','POP':'POP','NOTIFICATION':'UI_SOUND','GLITCH_SOUND':'GLITCH_SOUND','TRANSITION_SOUND':'TRANSITION_SOUND','MUSIC_STING':'MUSIC_STING'}


def decode_audio(path,duration_ms,*,start_ms=0):
    # Explicit selected references only; no ASR or separation. Bounded short reference PCM.
    if start_ms<0 or not 0<duration_ms<=600000:raise ValueError('Sound design enrichment is bounded to references <=10min')
    p=subprocess.run(['ffmpeg','-nostdin','-v','error','-threads','2','-ss',str(start_ms/1000),'-i',str(path),'-t',str(duration_ms/1000),'-vn','-ac','1','-ar',str(SAMPLE_RATE),'-f','f32le','-'],capture_output=True,check=True,timeout=120)
    y=np.frombuffer(p.stdout,dtype='<f4').copy()
    if len(y)<512 or not np.isfinite(y).all():raise ValueError('Readable finite audio required; unavailable is not empty sound')
    return y


def sound_fingerprint(y):
    y=np.asarray(y,dtype=np.float32);pcm=np.asarray(np.clip(y,-1,1)*32767,dtype='<i2')
    # Gain-normalized 12-band x 12-time signature; exact identity is separate from shape similarity.
    windows=np.array_split(y,12);freq=np.fft.rfftfreq(512,1/SAMPLE_RATE);edges=np.geomspace(40,8000,13)
    values=[]
    for window in windows:
        spec=np.abs(np.fft.rfft(window,n=512));values.extend(float(spec[(freq>=a)&(freq<b)].sum()) for a,b in zip(edges,edges[1:]))
    values=np.asarray(values);values=np.log1p(values/max(1e-9,float(values.max()))*100)
    quant=np.rint(values/max(1e-9,float(values.max()))*31).astype(np.uint8)
    return {'schema_version':'sound_fingerprint_v1','identity_sha256':hashlib.sha256(pcm.tobytes()).hexdigest(),
        'shape_signature':quant.tolist(),'shape_sha256':hashlib.sha256(quant.tobytes()).hexdigest(),'duration_ms':round(len(y)*1000/SAMPLE_RATE),
        'scope':'mixed_audio_window; approximate asset reuse candidate, not an exact isolated effect'}


def signal_features(y):
    frames=np.lib.stride_tricks.sliding_window_view(y,512)[::160];spec=np.abs(np.fft.rfft(frames*np.hanning(512),axis=1));freq=np.fft.rfftfreq(512,1/SAMPLE_RATE)
    sums=np.maximum(spec.sum(axis=1),1e-8);norm=spec/sums[:,None]
    flux=np.r_[0,np.maximum(np.diff(norm,axis=0),0).sum(axis=1)]
    return {'rms':np.sqrt(np.mean(frames**2,axis=1)),'flux':flux,'centroid':(spec*freq).sum(axis=1)/sums,
        'low':spec[:,freq<400].sum(axis=1)/sums,'high':spec[:,freq>3000].sum(axis=1)/sums,'grid_ms':10}


def classify_candidate(candidate):
    c=deepcopy(candidate);kind='OTHER_SFX';reason='Signal transient may be speech, percussion or ambience; exact effect unsupported'
    labels=[ALIASES[t] for t in c.get('detector_types',[]) if t in ALIASES]
    protected=c.get('periodic_music') or c.get('speech_overlap_ratio',0)>.25
    if c.get('low_energy'):protected=True;labels=[]
    if labels:kind=labels[0];reason='Cached AudioSet/category evidence with independently measured event window'
    elif not protected:
        if (800<=c['duration_ms']<=4000 and c.get('energy_rise_ratio',0)>=3 and c.get('centroid_rise_hz',0)>=700 and c.get('envelope_rise_fraction',0)>=.75):kind='RISER';reason='Sustained measured energy and spectral rise'
        elif (120<=c['duration_ms']<=700 and c.get('high_band_ratio',0)>=.45 and abs(c.get('centroid_rise_hz',0))>=1000 and c.get('attack_ms',0)>=30):kind='WHOOSH';reason='Broad high-frequency short envelope with spectral sweep'
        elif (c.get('music_overlap_ratio',0)<.25 and 30<=c['duration_ms']<=450 and c.get('attack_ms',100)<=30 and c.get('flux_prominence',0)>=5 and c.get('low_band_ratio',0)>=.35):
            kind='BASS_HIT' if c.get('low_band_ratio',0)>=.8 else 'IMPACT_HIT';reason='Sharp, spectrally novel low/mid-band attack and decay; not amplitude alone'
        elif c['duration_ms']<=120 and c.get('high_band_ratio',0)>=.65 and c.get('flux_prominence',0)>=6:kind='CLICK';reason='Very short high-band transient; exact UI asset unknown'
    c.update(timing_uncertainty_ms=32,schema_version='sound_design_event_v1',type=kind,event_family='SOUND_DESIGN',audio_origin='UNKNOWN',confidence=.65 if kind!='OTHER_SFX' else None,
        reviewable=kind!='OTHER_SFX',verification_state='CANDIDATE',classification_reason=reason,
        evidence_refs=c.get('evidence_refs') or ['measured:spectral_flux_envelope'],uncertainty=['Audio category is unreviewed; inserted versus source audio needs independent comparison'])
    c['event_id']='sound_design_event_v1_'+digest(c)[:20];return c


def same_shape(a,b):
    x=a.get('shape_signature');y=b.get('shape_signature')
    if not x or not y or len(x)!=len(y):return False
    x=np.asarray(x,float);y=np.asarray(y,float);den=np.linalg.norm(x)*np.linalg.norm(y)
    return bool(den>0 and np.dot(x,y)/den>=.985)


def attribute_audio(*,verified_pair=False,local_waveform_cosine=None,aligned_speech=False,source_event_absence_verified=False):
    if not verified_pair:return 'UNKNOWN'
    if local_waveform_cosine is not None and local_waveform_cosine>=.98:return 'SOURCE_AUDIO'
    if aligned_speech and source_event_absence_verified:return 'EDITORIAL_AUDIO_ADDITION'
    return 'UNKNOWN'


def deduplicate_events(rows):
    groups=[]
    for original in sorted(rows,key=lambda e:(e.get('timestamp_ms',e['start_ms']),e['type'])):
        row=deepcopy(original);near=next((r for r in reversed(groups) if abs(r.get('timestamp_ms',r['start_ms'])-row.get('timestamp_ms',row['start_ms']))<=120
            and r['type']==row['type'] and (bool(r.get('fingerprint',{}).get('identity_sha256')) and r['fingerprint']['identity_sha256']==row.get('fingerprint',{}).get('identity_sha256') or same_shape(r.get('fingerprint',{}),row.get('fingerprint',{})) and min(r['end_ms'],row['end_ms'])>max(r['start_ms'],row['start_ms']))),None)
        if near:
            near['evidence_refs']=sorted(set(near.get('evidence_refs',[])+row.get('evidence_refs',[])));near['start_ms']=min(near['start_ms'],row['start_ms']);near['end_ms']=max(near['end_ms'],row['end_ms'])
            near['confidence']=max(near.get('confidence') or 0,row.get('confidence') or 0) or None
        else:groups.append(row)
    for r in groups:r['event_id']='sound_design_event_v1_'+digest({k:v for k,v in r.items() if k!='event_id'})[:20]
    return groups


def extract_sound(y,*,speech=(),music=(),cached_events=(),beats=()):
    f=signal_features(y);rms=f['rms'];flux=f['flux'];total_ms=len(y)*1000/SAMPLE_RATE
    med=float(np.median(flux));mad=float(np.median(np.abs(flux-med)))
    peaks,_=find_peaks(flux,height=med+max(.06,3*mad),distance=12,prominence=.05)
    # Audio-only bounded candidates. Visual event positions never enter candidate detection.
    candidates=[]
    for peak in sorted(peaks,key=lambda i:-flux[i])[:min(240,max(20,round(total_ms/1000)*3))]:
        peak=int(peak)
        left=max(0,peak-4);right=min(len(rms)-1,peak+60);base=float(np.median(rms[max(0,peak-30):max(1,peak)]));apex=peak+int(np.argmax(rms[peak:min(len(rms),peak+12)]))
        end=apex+1
        while end<right and rms[end]>max(base*1.2,rms[apex]*.22):end+=1
        end=max(apex+3,end);a=left*10;b=min(total_ms,end*10);sl=slice(left,end);values=rms[sl]
        attack_start=next((i for i in range(left,apex+1) if rms[i]>=max(base*1.2,rms[apex]*.2)),apex)
        onset=apex*10;localpeaks=[int(p)*10 for p in peaks if abs(p-peak)<=180]
        diffs=np.diff(localpeaks);periodic=len(diffs)>=3 and float(np.std(diffs)/max(1,np.mean(diffs)))<.2
        c={'schema_version':'sound_event_candidate_v1','timestamp_ms':int(peak)*10,'start_ms':a,'end_ms':round(b),'duration_ms':round(b-a),
            'attack_ms':max(0,(apex-attack_start)*10),'decay_ms':max(0,b-onset),'spectral_centroid_hz':float(np.mean(f['centroid'][sl])),
            'low_energy':bool(float(np.max(values))<max(.0001,float(np.median(rms))*.15)),'peak_rms':float(np.max(values)),
            'spectral_flux':float(flux[peak]),'flux_prominence':float(flux[peak]/max(.02,med)),
            'low_band_ratio':float(np.mean(f['low'][sl])),'high_band_ratio':float(np.mean(f['high'][sl])),
            'energy_rise_ratio':float(np.mean(values[-3:])/max(1e-6,np.mean(values[:3]))),
            'envelope_rise_fraction':float(np.mean(np.diff(values)>=0)) if len(values)>1 else 0,
            'centroid_rise_hz':float(np.mean(f['centroid'][max(left,end-3):end])-np.mean(f['centroid'][left:left+3])),
            'speech_overlap_ratio':intersection([{'start_ms':a,'end_ms':b}],speech)/max(1,b-a),
            'music_overlap_ratio':intersection([{'start_ms':a,'end_ms':b}],music)/max(1,b-a),
            'periodic_music':bool(periodic and intersection([{'start_ms':a,'end_ms':b}],music)>0 or any(abs(t-peak*10)<=80 for t in beats)),
            'detector_types':[e['type'] for e in cached_events if e['type'] in ALIASES and e['start_ms']<=peak*10<=e['end_ms']],
            'evidence_refs':[f'audio_flux:{int(peak)*10}']}
        c['fingerprint']=sound_fingerprint(y[round(a/1000*SAMPLE_RATE):round(b/1000*SAMPLE_RATE)]);c['candidate_id']='sound_candidate_v1_'+digest(c)[:20];candidates.append(c)
    # Longer candidate envelopes for risers; an onset peak alone cannot represent a buildup.
    for first in range(0,max(0,len(rms)-150),50):
        last=first+150;v=rms[first:last].reshape(6,25).mean(axis=1);cent=f['centroid'][first:last].reshape(6,25).mean(axis=1)
        a,b=first*10,last*10;span={'start_ms':a,'end_ms':b};speech_ratio=intersection([span],speech)/(b-a)
        if v[-1]/max(1e-6,v[0])<3 or cent[-1]-cent[0]<700 or np.mean(np.diff(v)>0)<.8:continue
        c={'schema_version':'sound_event_candidate_v1',**span,'timestamp_ms':b,'duration_ms':b-a,'attack_ms':b-a,'decay_ms':None,
            'energy_rise_ratio':float(v[-1]/max(1e-6,v[0])),'centroid_rise_hz':float(cent[-1]-cent[0]),'envelope_rise_fraction':float(np.mean(np.diff(v)>0)),
            'spectral_centroid_hz':float(np.mean(cent)),'spectral_flux':float(np.mean(flux[first:last])),'flux_prominence':0,
            'low_band_ratio':float(np.mean(f['low'][first:last])),'high_band_ratio':float(np.mean(f['high'][first:last])),
            'speech_overlap_ratio':speech_ratio,'music_overlap_ratio':intersection([span],music)/(b-a),'periodic_music':False,'detector_types':[],
            'evidence_refs':[f'measured_rising_envelope:{a}:{b}'],'fingerprint':sound_fingerprint(y[first*160:last*160])}
        c['candidate_id']='sound_candidate_v1_'+digest(c)[:20];candidates.append(c)
    events=[classify_candidate(c) for c in candidates]
    # Cached laughter and other vocal events stay evidence; they are not invented editorial SFX.
    for cached in cached_events:
        if cached['type'] not in ALIASES or any(e['reviewable'] and e['type']==ALIASES[cached['type']] and max(e['start_ms'],cached['start_ms'])<min(e['end_ms'],cached['end_ms']) for e in events):continue
        a,b=cached['start_ms'],cached['end_ms'];fingerprint=sound_fingerprint(y[round(a/1000*SAMPLE_RATE):round(b/1000*SAMPLE_RATE)])
        c={'start_ms':a,'end_ms':b,'timestamp_ms':a,'duration_ms':b-a,'detector_types':[cached['type']],'fingerprint':fingerprint,'evidence_refs':[cached.get('event_id','cached_AudioSet')]}
        coarse=classify_candidate(c);coarse['timing_uncertainty_ms']=max(32,round((b-a)/2));coarse['onset_state']='UNKNOWN; cached classifier interval only';events.append(coarse)
    events=deduplicate_events(events)
    return {'candidates':sorted(candidates,key=lambda c:c['start_ms']),'events':[e for e in events if e['reviewable']],
        'held_events':[e for e in events if not e['reviewable']],
        'audio_summary':{'sample_rate':SAMPLE_RATE,'feature_grid_ms':10,'samples':len(y),'rms_peak':float(np.max(rms)),
            'feature_method':'512sample Hann FFT, positive normalized spectral flux, RMS, centroid, bands'},
        'coverage':'PARTIAL','unclassified_is_absence':False}
