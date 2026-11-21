from copy import deepcopy
import json
import numpy as np
import cv2
import pytest
from ideogen_pipeline.reverse_edit.media_fingerprint import visual_fingerprint,visual_compare,audio_continuity,visual_origin,transcript_fingerprint
from ideogen_pipeline.reverse_edit.temporal_fusion import fuse,layout_regions,broll_regions,caption_tracks,music_regions,taxonomy,geometry_motion,review_predictions
from test_analyzer_human_calibration_v1 import registry,frozen,review
from ideogen_pipeline.video_intelligence.calibration import submit_review,validated_view,baseline_result,predictions


def image(seed=1):
    rng=np.random.default_rng(seed);im=np.zeros((240,240,3),np.uint8)
    for _ in range(25):
        x,y=rng.integers(0,200,2);cv2.rectangle(im,(x,y),(x+30,y+30),tuple(int(v) for v in rng.integers(30,255,3)),-1)
    return im

def state(a,b,layout,**more):return {'start_ms':a,'end_ms':b,'layout':layout,**more}
def test_same_fingerprint_stable():assert visual_fingerprint(image())==visual_fingerprint(image())
def test_scale_and_supported_center_crop():
    im=image();f=visual_fingerprint(im)
    assert visual_compare(f,visual_fingerprint(cv2.resize(im,(480,480))))['state']=='MATCH_CANDIDATE'
    assert visual_compare(f,visual_fingerprint(im[36:204,36:204]))['state']=='MATCH_CANDIDATE'
def test_unrelated_visual_not_match():assert visual_compare(visual_fingerprint(image()),visual_fingerprint(image(999)))['state']!='MATCH_CANDIDATE'
def test_flat_unknown():assert visual_compare(visual_fingerprint(np.zeros((100,100,3),np.uint8)),visual_fingerprint(image()))['state']=='UNKNOWN'
def test_audio_continuity():
    a=np.random.default_rng(1).normal(size=(6,12));assert audio_continuity(a,a)['state']=='SUPPORTED'
    assert audio_continuity(np.zeros((6,12)),a)['state']=='UNKNOWN'
def test_visual_origin_needs_verified_independent_support():
    kw={'comparison':{'state':'MISMATCH_CANDIDATE'},'audio_supported':True,'asr_supported':True}
    assert visual_origin(0,1000,verified_pair=True,**kw)['origin']=='INSERTED_VISUAL'
    assert visual_origin(0,1000,verified_pair=False,**kw)['origin']=='UNKNOWN'
    assert visual_origin(0,1000,verified_pair=True,comparison=kw['comparison'])['origin']=='UNKNOWN'
def test_asr_order_and_numbers():
    a=transcript_fingerprint([{'token':x} for x in ['300','million','visits']]);assert a['numbers']==['300']
    assert a['ordered_words_sha256']!=transcript_fingerprint([{'token':x} for x in ['visits','million','300']])['ordered_words_sha256']
def test_hysteresis_and_panels():
    rows=[state(0,1000,'split'),state(1000,1500,'unknown'),state(1500,3000,'split')]
    out=layout_regions(rows);assert len(out)==1 and out[0]['end_ms']==3000
    rows[1]['layout']='speaker_full';assert len(layout_regions(rows))==3

def test_split_survives_panel_cut():
    rows=[state(0,1000,'split',panel_evidence={'layout':'split','confidence':.7}),state(1000,2000,'unknown',panel_evidence={'layout':'split','confidence':.7})]
    out=layout_regions(rows);assert len(out)==1 and len(out[0]['panel_tracks'])==2

def test_broll_fusion_supported_not_just_nearby():
    rows=[{'start_ms':0,'end_ms':1000,'origin':'INSERTED_VISUAL'},{'start_ms':2000,'end_ms':3000,'origin':'INSERTED_VISUAL'}]
    assert len(broll_regions(rows,[],[],[],[]))==2
    origins=[{'start_ms':0,'end_ms':3000,'origin':'INSERTED_VISUAL'}]
    out=broll_regions(rows,[],origins,[{'start_ms':500,'end_ms':500,'type':'CUT'}],[])
    assert len(out)==1 and out[0]['end_ms']==3000 and out[0]['internal_events'][0]['type']=='CUT'

def test_broll_extends_same_supported_layout():
    rows=[{'start_ms':8000,'end_ms':10000,'combined_evidence':{'speech_ratio':1,'scene_novelty':True}}]
    out=broll_regions(rows,[{'start_ms':8000,'end_ms':12000,'layout':'FULL_VISUAL','region_id':'x'}],[],[],[{'start_ms':8000,'end_ms':12000}])
    assert out[0]['end_ms']==12000

def test_cut_not_motion():assert taxonomy({'type':'CUT'})['event_family']=='EDIT_TRANSITION'
@pytest.mark.parametrize('scale,delta,expected',[(1.14,[0,0],'PUNCH_IN'),(1,[.08,0],'REFRAME_RIGHT'),(1,[0,0],'UNKNOWN')])
def test_geometry_motion(scale,delta,expected):assert geometry_motion(scale,delta,inliers=30,inlier_fraction=.9)==expected

def test_bad_fit_unknown():assert geometry_motion(1.14,[0,0],inliers=2,inlier_fraction=.9)=='UNKNOWN'
def test_caption_tracks_and_dynamic_style():
    rows=[{'start_ms':i*1000,'end_ms':i*1000+900,'role':'CAPTIONS','zone':'near_end','bbox':{'y':.7,'height':.03},'text':str(i),'style':{'active_color':'green','active_scale':1.15}} for i in range(10)]
    out=caption_tracks(rows);assert len(out)==1 and out[0]['fragment_count']==10
    assert out[0]['dynamic_styles'][0]['active_scale']==1.15 and out[0]['font_exact']=='UNKNOWN'
    assert out[0]['animation_behavior']=='PHRASE_REPLACE'
def test_headline_separate():
    rows=[{'start_ms':0,'end_ms':2000,'role':'HEADLINE','zone':'top'}, {'start_ms':0,'end_ms':2000,'role':'CAPTIONS','zone':'near_end'}]
    assert len(caption_tracks(rows))==2

def test_music_across_speech():
    out=music_regions([{'start_ms':0,'end_ms':2000},{'start_ms':2400,'end_ms':5000}], [{'start_ms':1000,'end_ms':4000}])
    assert len(out)==1 and out[0]['speech_overlap_ratio']==.6

def test_aggregate_review_no_child_approval_and_old_review_preserved(registry):
    b,r=frozen(registry);raw=predictions(r)[0];review(registry,b,r,'INCORRECT')
    agg=review_predictions(r)[0]
    submit_review(registry,b,agg['observation_id'],human_verdict='CORRECT',reviewer='human')
    reviews=registry.read('observation_reviews');assert len(reviews)==2 and reviews[0]['observation_id']==raw['observation_id']
    view=validated_view(b,r,reviews);assert any(o['observation_id']==agg['observation_id'] for o in view['confirmed_observations'])
    assert view['held_observations'][0]['state']=='INCORRECT' and baseline_result(registry,b)==r

def test_fusion_immutable_and_deterministic(registry):
    b,r=frozen(registry);before=deepcopy(r);assert fuse(r)==fuse(r) and r==before
    assert fuse(r)['raw_evidence_ref']['result_sha256']

def test_source_semantics_unchanged(registry):
    b,r=frozen(registry);r['operations']={'source_pair_verified':True,'operations':[{'type':'KEEP_SOURCE','start_ms':0,'end_ms':2000,'verification_state':'SUPPORTED','source_span':{'start_ms':9000,'end_ms':11000}}]}
    op=fuse(r)['source_operations']['operations'][0];assert {k:v for k,v in op.items() if k!='visual_children'}==r['operations']['operations'][0]

def test_font_shortlist_supported_only():
    from ideogen_pipeline.reverse_edit.font_matching import inventory,synthetic,shortlist
    assert inventory() and synthetic('HELLO',inventory()[0]['family']).shape==(40,160)
    assert shortlist(np.zeros((50,100,3),np.uint8),'HELLO')['font_exact']=='UNKNOWN'

def test_cache_skips_decode(registry,monkeypatch,tmp_path):
    from ideogen_pipeline.video_intelligence.automated.assets import Assets
    from ideogen_pipeline.reverse_edit.media_fingerprint import build
    path=tmp_path/'tiny.mp4';v=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),10,(240,240))
    for _ in range(10):v.write(image())
    v.release();a=Assets(registry);ref=a.put(path,'media');first,meta=build(a,media_ref=ref,media_id='x',duration_ms=1000)
    from ideogen_pipeline.reverse_edit import media_fingerprint
    monkeypatch.setattr(media_fingerprint.subprocess,'Popen',lambda *_args,**_kwargs:pytest.fail('cache decoded media'))
    second,cached=build(a,media_ref=ref,media_id='x',duration_ms=1000)
    assert first==second and cached['cache_hit']


def test_local_audio_not_inherited_from_broad_span():
    assert audio_continuity([[1.0]*12]*2,[[1.0]*12]*2)['state']=='UNKNOWN'

def test_cached_geometry_emits_supported_motion_without_new_detector(registry):
    b,r=frozen(registry)
    pair={'start_ms':0,'end_ms':500,'type':'zoom_in','metrics':{'scale':1.14,'center_delta':[0,0],'inliers':30,'inlier_fraction':.9}}
    assert fuse(r,transform_pairs=[pair])['events'][0]['type']=='PUNCH_IN'

def test_canonical_knowledge_is_portable(registry):
    from ideogen_pipeline.reverse_edit.media_fingerprint import persist_knowledge
    from ideogen_pipeline.video_intelligence.automated.assets import Assets
    assets=Assets(registry);persist_knowledge(assets,media_hash='a'*64,kind='fingerprint',version='v1',value={'x':1},input_sha256='b'*64)
    assert registry.read('media_knowledge')[0]['artifact']['uri'].startswith('artifact:sha256:')
    persist_knowledge(assets,media_hash='a'*64,kind='fingerprint',version='v1',value={'x':1},input_sha256='b'*64)
    assert len(registry.read('media_knowledge'))==1
    record=registry.read('media_knowledge')[0]
    assert record['artifact']['sha256'] in registry.snapshot_manifest()['artifact_sha256']
    assert type(registry)(registry.root).read('media_knowledge')==[record]


def test_known_asset_lookup_is_candidate_not_identity_merge(registry):
    from ideogen_pipeline.reverse_edit.media_fingerprint import record_assets,lookup_visual_assets
    from ideogen_pipeline.video_intelligence.automated.assets import Assets
    assets=Assets(registry);frame={'start_ms':0,'visual':visual_fingerprint(image())};media={'sha256':'a'*64}
    record_assets(assets,media,'ref_a',[frame]);record_assets(assets,media,'ref_a',[frame])
    matches=lookup_visual_assets(assets,frame['visual']);assert matches[0]['state']=='COPY_CANDIDATE' and len(matches[0]['source_refs'])==1
    assert not lookup_visual_assets(assets,frame['visual'],exclude_media_hash='a'*64)


def test_same_seam_bridges_panel_cut_not_speaker_return():
    panel={'layout':'split','confidence':.7,'seam_y':.54}
    rows=[state(0,1000,'split',panel_evidence=panel),state(1000,1800,'full_visual'),state(1800,2600,'unknown'),state(2600,4000,'split',panel_evidence=panel)]
    assert len(layout_regions(rows))==1
    rows[1]['dominant_face_count']=1
    assert len(layout_regions(rows))>1


def test_unknown_coverage_not_negative_evidence(registry):
    b,r=frozen(registry);r['coverage']={'broll':{'status':'UNKNOWN','ratio':None}}
    assert fuse(r)['coverage']['broll']==r['coverage']['broll']
    assert fuse(r)['empty_track_is_verified_absence'] is False
