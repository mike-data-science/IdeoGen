from copy import deepcopy
import numpy as np
import pytest
from ideogen_pipeline.reverse_edit.text_tracks_v2 import text_tracks,deduplicate
from ideogen_pipeline.reverse_edit.temporal_coherence_v2 import layout_regions,music_beds,fuse,review_predictions
from ideogen_pipeline.reverse_edit.visual_identity_v2 import validate_panel_sequence,source_origin
from test_analyzer_human_calibration_v1 import registry,frozen,review
from ideogen_pipeline.video_intelligence.calibration import submit_review,validated_view


def text(i,a,b,word='HELLO',role='OTHER_TEXT',x=.2,y=.1,w=.4,h=.04,**kw):
    return {'event_id':str(i),'start_ms':a,'end_ms':b,'text':word,'role':role,'bbox':{'x':x,'y':y,'width':w,'height':h},'zone':'top','capitalization':'UPPERCASE',**kw}

def test_duplicates_and_intervals_collapse():
    row=text('a',0,1000);other={**row,'event_id':'b'}
    clean,stats=deduplicate([row,other]);assert len(clean)==1 and stats['removed']==1
    tracks,_=text_tracks([row,other],duration_ms=10000,speech=[]);assert tracks[0]['active_intervals']==[{'start_ms':0,'end_ms':1000}]
    assert set(tracks[0]['evidence_refs'])=={'a','b'}

def test_unrelated_top_zone_does_not_merge():
    rows=[text('a',0,1000,x=.1,word='SCORE'),text('b',10000,11000,x=.7,w=.15,h=.12,word='FOLLOW')]
    tracks,_=text_tracks(rows,duration_ms=20000,speech=[]);assert len(tracks)==2

def test_same_watermark_repeats():
    rows=[text('a',0,1000,'BRAND',role='WATERMARK',x=.8,y=.85,w=.15),text('b',2000,3000,'BRAND',role='WATERMARK',x=.8,y=.85,w=.15)]
    tracks,_=text_tracks(rows,duration_ms=5000,speech=[]);assert len(tracks)==1 and tracks[0]['role']=='WATERMARK'

def test_caption_gap_bridge_supported_only():
    rows=[text('a',0,1000,'ONE',role='CAPTIONS',y=.7),text('b',2000,3000,'TWO',role='CAPTIONS',y=.7)]
    tracks,_=text_tracks(rows,duration_ms=5000,speech=[{'start_ms':0,'end_ms':3000}])
    assert len(tracks)==1 and tracks[0]['coverage']['inferred_ms']==1000
    assert tracks[0]['gaps'][0]['state']=='SUPPORTED_BRIDGE'
    no_speech,_=text_tracks(rows,duration_ms=5000,speech=[]);assert no_speech[0]['coverage']['inferred_ms']==0

def test_long_caption_gap_remains_unknown():
    rows=[text('a',0,1000,role='CAPTIONS',y=.7),text('b',6000,7000,role='CAPTIONS',y=.7)]
    tracks,_=text_tracks(rows,duration_ms=10000,speech=[{'start_ms':0,'end_ms':10000}]);assert tracks[0]['coverage']['inferred_ms']==0
    assert any(g['state']=='UNKNOWN' for g in tracks[0]['gaps'])

def sample(t,**kw):
    return {'start_ms':t,'end_ms':t+500,'seam':.5,'orientation':'HORIZONTAL','geometry_supported':True,'independent_content':True,'independent_motion':True,'panel_texture':[20,25],'panel_hashes':['0123456789abcdef','fedcba9876543210'],'end_card':False,**kw}

def test_transient_seam_rejected():assert not validate_panel_sequence([sample(0)])[0]['split_supported']
def test_persistent_seam_supported():assert all(s['split_supported'] for s in validate_panel_sequence([sample(0),sample(500),sample(1000)]))
def test_endcard_and_gradient_not_split():
    for flag in [{'end_card':True},{'geometry_supported':False,'panel_texture':[0,25]}]:
        assert not any(s['split_supported'] for s in validate_panel_sequence([sample(t,**flag) for t in [0,500,1000]]))

def test_internal_panel_cut_keeps_layout():
    samples=[sample(t,split_supported=True) for t in [0,500,1000]]
    samples[1]['panel_hashes'][1]='1234123412341234'
    r=layout_regions([],1500,samples,events=[{'type':'CUT','start_ms':500,'end_ms':500}]);assert len(r)==1 and r[0]['layout']=='SPLIT_HORIZONTAL'
    assert r[0]['panel_tracks'][1]['internal_events']

def test_panel_source_match_optional_support():
    s=sample(0,panel_source_matches=['YES','UNKNOWN'])
    assert source_origin(s,verified_pair=True,audio=True,asr=True)['origin']=='MIXED_LAYOUT'
    assert source_origin(sample(0),verified_pair=False,audio=True,asr=True)['origin']=='UNKNOWN'

def test_audio_plus_visual_mismatch_only_paired():
    s=sample(0,visual_match='NO',comparable_visual=True)
    assert source_origin(s,verified_pair=True,audio=True,asr=True)['origin']=='INSERTED_VISUAL'
    assert source_origin(s,verified_pair=True,audio=False,asr=True)['origin']=='UNKNOWN'

def test_music_bed_continues_across_speech():
    rows=[{'start_ms':0,'end_ms':2000,'presence':'background','relative_energy':{'mean_rms':.02}}, {'start_ms':5000,'end_ms':7000,'presence':'background','relative_energy':{'mean_rms':.021}}]
    sig={'audio_frames':[[.2,.3,.4]]*28}
    beds=music_beds(rows,[{'start_ms':0,'end_ms':7000}],signature=sig)
    assert len(beds)==1 and beds[0]['internal_gaps'] and beds[0]['speech_overlap_ratio']==1

def test_actual_music_change_separate():
    rows=[{'start_ms':0,'end_ms':2000},{'start_ms':2200,'end_ms':4000}]
    assert len(music_beds(rows,[],transitions=[{'type':'MUSIC_CHANGE','start_ms':2000,'end_ms':2200}]))==2

def test_cut_and_punch_coexist(registry):
    b,r=frozen(registry);r['motion']['observations']=[{'type':'CUT','start_ms':500,'end_ms':500}]
    pair={'start_ms':0,'end_ms':500,'type':'zoom_in','metrics':{'scale':1.14,'center_delta':[0,0],'inliers':30,'inlier_fraction':.9}}
    events=fuse(r,transform_pairs=[pair])['events'];assert {'CUT','PUNCH_IN'}<={e['type'] for e in events}

def test_v2_ids_old_reviews_untouched(registry):
    b,r=frozen(registry);before=deepcopy(r);saved=review(registry,b,r);rows=registry.read('observation_reviews')
    pred=review_predictions(r)[0];assert pred['observation_id'].startswith('fused_v2:')
    submit_review(registry,b,pred['observation_id'],human_verdict='CORRECT',reviewer='fixture')
    assert registry.read('observation_reviews')[0]==saved and r==before
    assert any(o['review_id']==saved['review_id'] for o in validated_view(b,r,rows)['confirmed_observations'])


def test_broll_internal_cuts_and_source_return(registry):
    b,r=frozen(registry);r['duration_ms']=5000
    r['timeline']['tracks']['speech']=[{'start_ms':0,'end_ms':5000}]
    r['timeline']['tracks']['layout']=[{'start_ms':0,'end_ms':1000,'layout':'speaker_full'},{'start_ms':1000,'end_ms':4000,'layout':'full_visual'},{'start_ms':4000,'end_ms':5000,'layout':'speaker_full'}]
    r['broll']['observations']=[{'start_ms':1000,'end_ms':2000,'evidence_refs':['broll']}]
    r['motion']['observations']=[{'type':'CUT','start_ms':2000,'end_ms':2000}]
    samples=[sample(t,geometry_supported=False,split_supported=False,reference_appearance='ANCHOR_MATCH' if t in {0,4000} else 'DISTINCT',visual={'full':{'phash':f'{t:016x}'}}) for t in range(0,5000,500)]
    f=fuse(r,context={'samples':samples});regions=f['editing_regions']
    assert len(regions)==1 and regions[0]['start_ms']==1000 and regions[0]['end_ms']==4000
    assert any(e['type']=='CUT' for e in regions[0]['internal_events'])


def test_unrelated_scenes_do_not_bridge(registry):
    b,r=frozen(registry);r['duration_ms']=5000;r['broll']['observations']=[]
    samples=[sample(t,geometry_supported=False,reference_appearance='UNKNOWN',visual={'full':{'phash':f'{t:016x}'}}) for t in range(0,5000,500)]
    assert not fuse(r,context={'samples':samples})['editing_regions']


def test_split_weak_seam_holds_between_independent_panels():
    samples=[sample(t,split_supported=t!=1000,stable_panel_visual_support=True,reference_appearance='DISTINCT',geometry_supported=t!=1000) for t in [0,500,1000,1500,2000]]
    f=layout_regions([],2500,samples);assert len(f)==1 and f[0]['layout']=='SPLIT_HORIZONTAL'


def test_existing_source_decisions_immutable(registry):
    b,r=frozen(registry);original=deepcopy(r['operations']);f=fuse(r)
    assert r['operations']==original
    for before,after in zip(original['operations'],f['source_operations']['operations']):
        assert all(after[k]==v for k,v in before.items())


def test_cache_version_and_read_only_lookup(tmp_path):
    from ideogen_pipeline.reverse_edit.visual_identity_v2 import load_context,times_for,CONFIG
    assert load_context(tmp_path,{'reference_id':'fixture'})=={}
    assert not list(tmp_path.iterdir())
    result={'duration_ms':60000,'timeline':{'tracks':{'scene':[{'start_ms':10000,'end_ms':20000}]}},'broll':{'observations':[]}}
    assert times_for(result,{})==times_for(result,{}) and len(times_for(result,{}))<=CONFIG['reference_samples']


def test_dynamic_caption_and_headline_separate():
    rows=[text('caption',0,1000,'HELLO',role='CAPTIONS',y=.7,style={'active_word_scale':1.15,'highlight_color':'green'}),text('headline',0,5000,'WHY THIS MATTERS',role='HEADLINE',y=.05,h=.12)]
    tracks,_=text_tracks(rows,duration_ms=10000,speech=[{'start_ms':0,'end_ms':1000}])
    caption=next(t for t in tracks if t['role']=='CAPTION');assert caption['dynamic_styles'][0]['active_word_scale']==1.15
    assert any(t['role']=='HEADLINE' for t in tracks)


def test_speaker_crop_mismatch_not_inserted_fact():
    s=sample(0,visual_match='NO',comparable_visual=True,cached_layout='speaker_full')
    assert source_origin(s,verified_pair=True,audio=True,asr=True)['origin']=='UNKNOWN'


def test_shared_evidence_reference_is_not_detection_identity():
    rows=[text('a',0,1000,x=.1),text('b',0,1000,x=.7,w=.1)]
    for row in rows:row.pop('event_id');row['evidence_refs']=['cached:ocr']
    assert len(deduplicate(rows)[0])==2


def test_zone_alone_without_geometry_does_not_merge():
    rows=[text('a',0,1000,role='CAPTIONS'),text('b',1000,2000,role='CAPTIONS')]
    for row in rows:row.pop('bbox')
    tracks,_=text_tracks(rows,duration_ms=3000,speech=[{'start_ms':0,'end_ms':3000}]);assert len(tracks)==2


def test_two_caption_lines_do_not_fake_font_size_change():
    rows=[text('a',0,1000,role='CAPTIONS',y=.7,line_count=1),text('b',1000,2000,role='CAPTIONS',y=.68,h=.08,line_count=2)]
    tracks,_=text_tracks(rows,duration_ms=3000,speech=[{'start_ms':0,'end_ms':3000}]);assert len(tracks)==1 and tracks[0]['size_variation']==1
