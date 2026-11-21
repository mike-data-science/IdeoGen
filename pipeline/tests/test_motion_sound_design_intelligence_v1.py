from copy import deepcopy
from test_analyzer_human_calibration_v1 import registry
import numpy as np
from ideogen_pipeline.reverse_edit.motion_intelligence_v1 import analyze_motion,tracking_event,attribute_motion,TAXONOMY
from ideogen_pipeline.reverse_edit.sound_design_v1 import classify_candidate,sound_fingerprint,deduplicate_events,extract_sound
from ideogen_pipeline.reverse_edit.motion_sound_v1 import editorial_beats,review_projection


def pair(a,b,scale=1,dx=0,dy=0):
    return {'start_ms':a,'end_ms':b,'metrics':{'scale':scale,'center_delta':[dx,dy],'rotation_rad':0,'inliers':80,'inlier_fraction':.95,'spatial_span_px':[280,400]}}


def test_abrupt_scale_is_punch():
    assert analyze_motion([pair(0,250,1.18)])['events'][0]['type']=='PUNCH_IN'


def test_gradual_scale_is_zoom():
    rows=[pair(i*250,(i+1)*250,1.03) for i in range(6)]
    assert analyze_motion(rows)['events'][0]['type']=='ZOOM_IN'


def test_translation_jump_is_reframe():
    assert analyze_motion([pair(0,250,dx=.1)])['events'][0]['type']=='REFRAME_RIGHT'


def test_continuous_translation_is_pan():
    rows=[pair(i*250,(i+1)*250,dx=.02) for i in range(6)]
    assert analyze_motion(rows)['events'][0]['type']=='PAN_RIGHT'


def test_subject_moves_without_background_transform_is_not_reframe():
    assert not analyze_motion([pair(0,250),pair(250,500)])['events']


def test_subject_tracking_requires_source_and_viewport_trajectory():
    rows=[{'start_ms':i*500,'subject_id':'face_1','source_x':.3+i*.04,'source_y':.5,'viewport_x':.3+i*.04,'viewport_y':.5,'screen_x':.5,'screen_y':.5} for i in range(6)]
    assert tracking_event(rows)['type']=='SUBJECT_TRACK'
    assert tracking_event([{**r,'viewport_x':.3} for r in rows]) is None


def test_source_zoom_native_and_editorial_origin_needs_correspondence():
    e={'scale_delta':.18,'translation_x':0,'translation_y':0}
    assert attribute_motion(e,{'scale_delta':.18,'translation_x':0,'translation_y':0},verified_pair=True,visual_correspondence=True)=='SOURCE_NATIVE'
    assert attribute_motion(e,{'scale_delta':0,'translation_x':0,'translation_y':0},verified_pair=True,visual_correspondence=True)=='EDITORIAL_ADDED'
    assert attribute_motion(e,{},verified_pair=True,visual_correspondence=False)=='UNKNOWN'


def candidate(**kw):
    return {'start_ms':1000,'end_ms':1200,'timestamp_ms':1010,'attack_ms':10,'decay_ms':160,'duration_ms':200,'spectral_flux':.5,'flux_prominence':8,'low_band_ratio':.6,'high_band_ratio':.15,'centroid_rise_hz':0,'energy_rise_ratio':1,'envelope_rise_fraction':.4,'speech_overlap_ratio':0,'music_overlap_ratio':0,'periodic_music':False,'detector_types':[],**kw}


def test_transient_impact_has_audio_evidence():assert classify_candidate(candidate())['type']=='IMPACT_HIT'
def test_loud_speech_consonant_not_impact():assert classify_candidate(candidate(speech_overlap_ratio=1))['type']=='OTHER_SFX'
def test_music_drum_not_impact():assert classify_candidate(candidate(music_overlap_ratio=1,periodic_music=True))['type']=='OTHER_SFX'

def test_riser_needs_sustained_energy_and_spectral_rise():
    c=candidate(end_ms=3000,duration_ms=2000,attack_ms=800,energy_rise_ratio=5,centroid_rise_hz=1300,envelope_rise_fraction=.9)
    assert classify_candidate(c)['type']=='RISER'
    assert classify_candidate({**c,'energy_rise_ratio':1})['type']!='RISER'


def test_whoosh_spectral_sweep():
    assert classify_candidate(candidate(duration_ms=400,end_ms=1400,attack_ms=80,low_band_ratio=.05,high_band_ratio=.65,centroid_rise_hz=1800))['type']=='WHOOSH'


def test_repeated_sound_fingerprint_stable():
    y=np.sin(np.arange(1600)*.1)*np.exp(-np.arange(1600)/300)
    assert sound_fingerprint(y)['identity_sha256']==sound_fingerprint(y.copy())['identity_sha256']
    assert sound_fingerprint(y)['shape_signature']==sound_fingerprint(y*.5)['shape_signature']


def test_duplicate_sound_observations_collapse():
    rows=[{'event_id':'a','start_ms':1000,'end_ms':1200,'timestamp_ms':1010,'type':'IMPACT_HIT','confidence':.6,'fingerprint':{'identity_sha256':'same'},'evidence_refs':['a']},{'event_id':'b','start_ms':1010,'end_ms':1210,'timestamp_ms':1020,'type':'IMPACT_HIT','confidence':.7,'fingerprint':{'identity_sha256':'same'},'evidence_refs':['b']}]
    f=deduplicate_events(rows);assert len(f)==1 and set(f[0]['evidence_refs'])=={'a','b'}


def test_cut_not_motion_and_compound_beat_keeps_ids():
    motion=analyze_motion([pair(8000,8250,1.18)])['events'][0]
    cut={'event_id':'cut_1','type':'CUT','event_family':'EDIT_TRANSITION','start_ms':8000,'end_ms':8000,'confidence':.9}
    hit={'event_id':'hit_1','type':'IMPACT_HIT','start_ms':8018,'end_ms':8180,'timestamp_ms':8018,'confidence':.7}
    beats=editorial_beats([cut,motion],[hit]);assert len(beats)==1
    assert len(beats[0]['visual_events'])==2 and beats[0]['audio_events'][0]['delta_ms']==18
    assert 'CUT' not in TAXONOMY['CAMERA_OR_EDITORIAL_MOTION']
    assert not editorial_beats([cut],[{**hit,'start_ms':9000,'timestamp_ms':9000}])


def test_old_projection_and_source_semantics_untouched():
    rows=[{'observation_id':'fused_v2:Layout:old','modality':'Layout','prediction':{'layout':'FRAMED','start_ms':0,'end_ms':1000},'prediction_sha256':'a','label':'Frame'}];before=deepcopy(rows)
    projected=review_projection(rows,{'motion_events':[],'sound_events':[],'editorial_beats':[]})
    assert projected[0]['prediction']==rows[0]['prediction'] and projected[0]['observation_id']==rows[0]['observation_id'] and rows==before


def test_unknown_audio_does_not_become_review_sfx():
    sound=classify_candidate(candidate(speech_overlap_ratio=1));assert sound['reviewable'] is False


def test_bed_and_sting_stay_separate():
    from ideogen_pipeline.reverse_edit.temporal_coherence_v2 import music_beds
    bed=music_beds([{'start_ms':0,'end_ms':4000,'presence':'background'},{'start_ms':5000,'end_ms':15000,'presence':'background'}],[{'start_ms':0,'end_ms':15000}])
    assert len(bed)==1 and bed[0]['type']=='MUSIC_BED'
    sting=music_beds([{'start_ms':0,'end_ms':900,'presence':'dominant'}],[])
    assert sting[0]['type']=='MUSIC_STING'


def test_graphic_motion_requires_same_object_not_caption_replacement():
    from ideogen_pipeline.reverse_edit.motion_intelligence_v1 import graphic_motion
    box={'x':.1,'y':.1,'width':.2,'height':.1}
    a={'start_ms':0,'end_ms':200,'text':'SAME','bbox':box,'event_id':'a'}
    b={'start_ms':200,'end_ms':400,'text':'DIFFERENT','bbox':{**box,'width':.3},'event_id':'b'}
    assert not graphic_motion([a,b])
    assert graphic_motion([a,{**b,'text':'SAME'}])[0]['type']=='TEXT_SCALE'


def test_real_signal_extraction_is_serializable_and_speech_safe():
    from ideogen_pipeline.video_intelligence.calibration import digest
    y=np.zeros(16000,dtype=np.float32);y[8000:8200]=np.sin(np.arange(200)*.15)*np.exp(-np.arange(200)/50)
    result=extract_sound(y,speech=[{'start_ms':0,'end_ms':1000}]);assert digest(result)
    assert not result['events'] and result['candidates']


def test_audio_origin_needs_verified_independent_evidence():
    from ideogen_pipeline.reverse_edit.sound_design_v1 import attribute_audio
    assert attribute_audio(verified_pair=True,local_waveform_cosine=.995)=='SOURCE_AUDIO'
    assert attribute_audio(verified_pair=True,aligned_speech=True,source_event_absence_verified=True)=='EDITORIAL_AUDIO_ADDITION'
    assert attribute_audio(verified_pair=True,aligned_speech=True)=='UNKNOWN'


def test_old_review_survives_new_event_projection(registry):
    from test_analyzer_human_calibration_v1 import frozen,review
    from ideogen_pipeline.video_intelligence.calibration import validated_view,reviewable_predictions
    b,r=frozen(registry);saved=review(registry,b,r);before=deepcopy(registry.read('observation_reviews'))
    rows=reviewable_predictions(r,registry);assert len({r['observation_id'] for r in rows})==len(rows)
    assert any(o['review_id']==saved['review_id'] for o in validated_view(b,r,before,registry)['confirmed_observations'])
    assert registry.read('observation_reviews')==before


def test_cache_read_never_executes_analysis_and_old_context_rejected(registry,monkeypatch):
    from test_analyzer_human_calibration_v1 import frozen
    from ideogen_pipeline.video_intelligence.automated.assets import Assets
    from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
    from ideogen_pipeline.video_intelligence.calibration import digest,fused_predictions
    from ideogen_pipeline.reverse_edit import motion_sound_v1 as ms
    b,r=frozen(registry);a=Assets(registry)
    sound=classify_candidate(candidate());stage={'version':ms.VERSION,'input_sha256':digest(r),'config':ms.CONFIG,
        'provenance':{'visual_context_stage_key':None,'versions':[ms.VERSION,ms.MOTION_VERSION,ms.AUDIO_VERSION]},
        'motion_events':[],'sound_events':[sound],'editorial_beats':[]}
    ref=a.json(stage,'motion_sound');atomic_json(ms.index_path(registry.root,r),ref)
    monkeypatch.setattr(ms,'decode_audio',lambda *a,**kw:(_ for _ in ()).throw(AssertionError('UI must never decode')))
    before=registry.read('observation_reviews');rows=fused_predictions(r,registry,version='motion_sound')
    assert any(o['observation_id'].startswith('sound_design_event_v1:') for o in rows)
    assert registry.read('observation_reviews')==before
    assert ms.load_stage(registry,r,visual_context_stage_key='changed')=={}


def test_review_new_events_append_without_reinterpreting_old(registry):
    from test_analyzer_human_calibration_v1 import frozen,review
    from ideogen_pipeline.video_intelligence.automated.assets import Assets
    from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
    from ideogen_pipeline.video_intelligence.calibration import digest,fused_predictions,submit_review
    from ideogen_pipeline.reverse_edit import motion_sound_v1 as ms
    b,r=frozen(registry);saved=review(registry,b,r);a=Assets(registry)
    stage={'version':ms.VERSION,'input_sha256':digest(r),'config':ms.CONFIG,
        'provenance':{'visual_context_stage_key':None,'versions':[ms.VERSION,ms.MOTION_VERSION,ms.AUDIO_VERSION]},
        'motion_events':[],'sound_events':[classify_candidate(candidate())],'editorial_beats':[]}
    atomic_json(ms.index_path(registry.root,r),a.json(stage,'motion_sound'))
    row=next(o for o in fused_predictions(r,registry,version='motion_sound') if o['modality']=='SFX')
    new=submit_review(registry,b,row['observation_id'],human_verdict='UNVERIFIABLE',reviewer='fixture')
    assert new['prediction']==row['prediction'] and registry.read('observation_reviews')[0]==saved


def test_riser_end_relation_and_no_transitive_chain():
    from ideogen_pipeline.reverse_edit.motion_sound_v1 import editorial_beats
    cut={'event_id':'cut','type':'CUT','start_ms':3000,'end_ms':3000}
    riser={'event_id':'rise','type':'RISER','start_ms':1000,'end_ms':2960}
    beat=editorial_beats([cut],[riser])[0];relation=beat['timing_relationships'][0]
    assert relation['relation']=='END' and relation['delta_ms']==-40 and relation['audio_start_delta_ms']==-2000
    distant={'event_id':'far','type':'PUNCH_IN','start_ms':3501,'end_ms':3700}
    assert not editorial_beats([cut,distant],[])


def test_speed_ramp_does_not_use_source_gap_or_energy_alone():
    from ideogen_pipeline.reverse_edit.motion_intelligence_v1 import speed_ramp_candidate
    anchors=[{'final_ms':i*250,'source_ms':t,'visual_correspondence':True,'audio_timing_verified':True,'evidence_refs':['fixture']} for i,t in enumerate([0,250,550,900,1300])]
    assert speed_ramp_candidate(anchors)['type']=='SPEED_RAMP_VISUAL'
    assert speed_ramp_candidate([{**a,'audio_timing_verified':False} for a in anchors]) is None
    assert speed_ramp_candidate([{**a,'source_ms':a['source_ms']+5000 if i>=2 else a['source_ms']} for i,a in enumerate(anchors)]) is None


def test_measured_low_band_impulse_can_reach_impact_classifier():
    y=np.zeros(16000,dtype=np.float32);t=np.arange(1600)/16000
    y[8000:9600]=np.sin(2*np.pi*180*t)*np.exp(-t*55)
    result=extract_sound(y)
    assert any(e['type'] in {'IMPACT_HIT','BASS_HIT'} for e in result['events'])


def test_missing_fingerprint_is_not_duplicate_evidence():
    rows=[{'event_id':'a','start_ms':1000,'end_ms':1040,'timestamp_ms':1000,'type':'CLICK'}, {'event_id':'b','start_ms':1080,'end_ms':1120,'timestamp_ms':1080,'type':'CLICK'}]
    assert len(deduplicate_events(rows))==2


def test_compound_review_collapses_children_without_changing_event_ids():
    m=analyze_motion([pair(0,250,1.18)])['events'][0]
    c={'event_id':'cut','type':'CUT','start_ms':0,'end_ms':0};beats=editorial_beats([c,m],[])
    before=deepcopy(m);rows=review_projection([],{'motion_events':[m],'sound_events':[],'editorial_beats':beats})
    assert len(rows)==1 and rows[0]['modality']=='Editorial beats' and m==before
    assert m['event_id'] in {v['event_id'] for v in beats[0]['visual_events']}


def test_near_silence_does_not_precisely_locate_coarse_sfx():
    e=classify_candidate(candidate(detector_types=['CLICK'],low_energy=True))
    assert e['type']=='OTHER_SFX' and not e['reviewable']


def test_coarse_audio_timing_does_not_make_precise_beat():
    cut={'event_id':'c','type':'CUT','start_ms':1000,'end_ms':1000}
    coarse={'event_id':'s','type':'CLICK','start_ms':950,'end_ms':1900,'timestamp_ms':1000,'timing_uncertainty_ms':475}
    assert editorial_beats([cut],[coarse])==[]
