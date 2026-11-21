from copy import deepcopy
from ideogen_pipeline.reverse_edit.canonical_editing_timeline_v1 import canonical_timeline,reconcile_captions,visual_identity,audio_origin,review_predictions
from test_analyzer_human_calibration_v1 import registry,frozen,review


def track(id,a,b,y=.75,size=.04,**extra):
 return {'event_id':id,'role':'CAPTION','start_ms':a,'end_ms':b,'zone':'lower_middle','bbox_samples':[{'x':.2,'y':y,'width':.6,'height':size}],
  'relative_font_size_range':[size,size],'capitalization':'UPPERCASE','observed_intervals':[{'start_ms':a,'end_ms':b}],'active_intervals':[{'start_ms':a,'end_ms':b}],
  'evidence_refs':[id],'fragment_count':1,**extra}


def base(duration=10000):
 return {'reference_id':'ref','duration_ms':duration,'caption_tracks':[],'text_tracks':[],
  'layout_regions':[{'start_ms':0,'end_ms':duration,'layout':'FULL_SPEAKER','region_id':'layout'}],
  'editing_regions':[],'visual_origin_map':[],'events':[],'music_regions':[],'sfx_events':[],'speech_regions':[{'start_ms':0,'end_ms':duration}],
  'source_operations':{'source_pair_verified':False,'operations':[]},'provenance':{}}


def test_duplicate_caption_styles_merge_without_word_identity():
 c=reconcile_captions([track('a',0,6000),track('b',1000,7000,y=.77)],10000,[],[])
 assert len(c)==1 and set(c[0]['child_track_ids'])=={'a','b'}


def test_different_caption_style_does_not_merge():
 assert len(reconcile_captions([track('a',0,6000),track('b',0,6000,y=.2)],10000,[],[]))==2


def test_unknown_gaps_remain_and_supported_bridge_explicit():
 a=track('a',0,1000);b=track('b',2000,3000);c=track('c',7000,8000)
 tracks=reconcile_captions([a,b,c],10000,[{'start_ms':0,'end_ms':10000}],[])
 t=tracks[0];assert t['coverage']['supported_inferred_ms']==1000 and t['coverage']['unknown_ms']>=4000
 assert any(g['state']=='SUPPORTED_BRIDGE' for g in t['gaps']) and any(g['state']=='UNKNOWN' for g in t['gaps'])


def test_layout_and_state_segments_do_not_overlap():
 f=base();f['layout_regions']=[{'start_ms':0,'end_ms':6000,'layout':'FULL_SPEAKER'},{'start_ms':5000,'end_ms':10000,'layout':'FULL_VISUAL'}]
 out=canonical_timeline(f);s=out['segments'];assert s[0]['start_ms']==0 and s[-1]['end_ms']==10000
 assert all(a['end_ms']==b['start_ms'] for a,b in zip(s,s[1:])) and len(out['layout_track'])==1


def split():
 return {'start_ms':0,'end_ms':10000,'layout':'SPLIT_HORIZONTAL','region_id':'split','panel_tracks':[
 {'panel_id':'top','source_match':'YES','evidence_refs':['verified_top']},{'panel_id':'bottom','source_match':'YES','evidence_refs':['verified_bottom']}]}


def test_split_requires_two_regions_and_source_native_is_not_broll():
 f=base();f['source_operations']['source_pair_verified']=True;f['layout_regions']=[split()]
 t=canonical_timeline(f);s=t['segments'][0]
 assert s['layout_state']=='TOP_BOTTOM_SPLIT' and len(s['visual_regions'])==2
 assert all(v['provenance']=='SOURCE_NATIVE' and v['semantic_role']!='BROLL' for v in s['visual_regions'])
 f['layout_regions'][0]['panel_tracks']=[];assert canonical_timeline(f)['segments'][0]['layout_state']=='UNKNOWN_LAYOUT'


def test_split_source_plus_insert_and_keep_coexist():
 f=base();f['source_operations']={'source_pair_verified':True,'operations':[{'event_id':'keep','type':'KEEP_SOURCE','start_ms':0,'end_ms':10000,'source_span':{'start_ms':20000,'end_ms':30000}}]}
 f['layout_regions']=[split()];f['layout_regions'][0]['panel_tracks'][1].update(source_match='NO',audio_source_aligned=True,comparison_verified=True,semantic_role='BROLL')
 t=canonical_timeline(f);s=t['segments'][0]
 assert s['visual_regions'][1]['provenance']=='INSERTED_VIDEO' and s['visual_regions'][1]['semantic_role']=='BROLL'
 assert s['source_operation_ids'] and t['source_operations'][0]['visual_overrides']


def test_visual_mismatch_alone_does_not_prove_inserted():
 assert visual_identity({'visual_match':'NO'},verified=True)['provenance_result']=='UNKNOWN_PROVENANCE'
 assert visual_identity({'visual_match':'NO','comparable_visual':True,'audio_source_aligned':True},verified=True)['provenance_result']=='INSERTED_VIDEO'


def test_embedded_tv_text_and_watermark_are_not_caption():
 f=base();f['caption_tracks']=[track('tv',1000,5000,y=.85,source_text_role='LOWER_THIRD',visual_region_owner='insert')]
 f['text_tracks']=[{'event_id':'brand','role':'WATERMARK','start_ms':0,'end_ms':10000,'evidence_refs':['brand']}]
 t=canonical_timeline(f);assert not t['caption_tracks'] and t['embedded_text_tracks'][0]['role']=='EMBEDDED_SOURCE_TEXT'
 assert len(t['brand_tracks'])==1


def test_music_continuity_sfx_independent_and_origin_guard():
 f=base();f['music_regions']=[{'event_id':'m1','type':'MUSIC_BED','start_ms':0,'end_ms':4000},{'event_id':'m2','type':'MUSIC_BED','start_ms':4500,'end_ms':10000}]
 f['sfx_events']=[{'event_id':'hit','type':'IMPACT_HIT','start_ms':3000,'end_ms':3100}]
 t=canonical_timeline(f);assert len(t['music_tracks'])==1 and len(t['sound_events'])==1
 assert audio_origin({'audio_origin':'SOURCE_AUDIO'},True)=='SOURCE_AUDIO_NATIVE'
 assert audio_origin({'type':'MUSIC_BED','source_event_absence_verified':True,'aligned_speech':True},True)=='EDITORIAL_MUSIC_ADDITION'
 assert audio_origin({'type':'MUSIC_BED','source_event_absence_verified':True},True)=='UNKNOWN_AUDIO_ORIGIN'


def test_removal_join_exposes_source_duration_and_old_operations_immutable():
 f=base();op={'event_id':'remove','type':'REMOVE_SOURCE','start_ms':5000,'end_ms':5000,'source_span':{'start_ms':20000,'end_ms':23200},'verification_state':'VERIFIED'}
 f['source_operations']={'source_pair_verified':True,'operations':[op]};before=deepcopy(f)
 t=canonical_timeline(f);r=t['source_operations'][0]
 assert r['display_type']=='SOURCE_REMOVAL' and r['removed_source_duration_ms']==3200 and r['edit_join_ms']==5000 and f==before


def test_caption_words_do_not_split_primary_state():
 f=base();f['caption_tracks']=[track('cap',0,10000,observed_intervals=[{'start_ms':i,'end_ms':i+100} for i in range(0,10000,200)])]
 assert len(canonical_timeline(f)['segments'])==1


def test_mixed_ocr_case_is_not_a_new_style_but_known_style_changes_are():
 a=track('a',0,6000);b=track('b',1000,7000,capitalization='MIXED')
 t=reconcile_captions([a,b],10000,[],[])
 assert len(t)==1 and t[0]['capitalization_distribution']=={'UPPERCASE':1,'MIXED':1}
 a['case_verified']=True;b['case_verified']=True
 assert len(reconcile_captions([a,b],10000,[],[]))==2


def test_sparse_long_geometry_does_not_claim_continuous_caption():
 a=track('a',0,10000)
 raw=[{'event_id':'a','start_ms':0,'end_ms':10000,'observation_origin':'geometry_track','evidence_refs':['frame:0','frame:9000']}]
 c=reconcile_captions([a],10000,[],[],raw=raw)[0]
 assert c['coverage']['observed_ms']==1000 and c['coverage']['unknown_ms']==9000


def test_broll_internal_cut_preserved_and_source_return_ends_region():
 f=base();f['source_operations']['source_pair_verified']=True
 f['editing_regions']=[{'region_id':'b','start_ms':0,'end_ms':8000,'semantic_role':'BROLL','internal_events':[{'type':'CUT','start_ms':3000,'end_ms':3000}]}]
 f['visual_origin_map']=[{'start_ms':i,'source_audio_continues':True} for i in range(0,8000,1000)]
 context={'samples':[{'start_ms':i,'end_ms':i+1000,'visual_match':'YES' if i in {0,6000,7000} else 'NO','comparable_visual':True} for i in range(0,8000,1000)]}
 t=canonical_timeline(f,context=context);r=t['visual_replacements'][0]
 assert (r['start_ms'],r['end_ms'])==(1000,6000) and r['classification']=='BROLL'
 assert len(r['internal_events'])==1 and r['source_returned_ms']==6000


def test_internal_cut_does_not_end_parent_inserted_identity():
 f=base();f['source_operations']['source_pair_verified']=True
 f['editing_regions']=[{'region_id':str(i),'start_ms':a,'end_ms':b,'semantic_role':'BROLL','internal_events':[{'type':'CUT','start_ms':a,'end_ms':a}]} for i,(a,b) in enumerate([(1000,3000),(3000,5000)])]
 f['visual_origin_map']=[{'start_ms':i,'source_audio_continues':True} for i in range(1000,5000,500)]
 c={'samples':[{'start_ms':i,'end_ms':i+500,'visual_match':'NO','comparable_visual':True} for i in range(1000,5000,500)]}
 t=canonical_timeline(f,context=c)
 assert len(t['visual_replacements'])==1 and t['visual_replacements'][0]['end_ms']==5000
 assert len(t['visual_replacements'][0]['internal_events'])==2


def test_actual_music_fingerprint_change_does_not_merge():
 f=base();f['music_regions']=[{'event_id':'m'+str(i),'type':'MUSIC_BED','start_ms':i*5000,'end_ms':(i+1)*5000,'audio_fingerprint':str(i)} for i in range(2)]
 assert len(canonical_timeline(f)['music_tracks'])==2


def test_old_reviews_raw_evidence_readable_and_canonical_get_read_only(registry,monkeypatch):
 from fastapi import FastAPI
 from fastapi.testclient import TestClient
 from backend import video_intelligence_calibration_api as api
 from ideogen_pipeline.video_intelligence.calibration import baseline_result
 b,r=frozen(registry);review(registry,b,r);before=deepcopy(registry.read('observation_reviews'))
 hashes={str(p):p.read_bytes() for p in registry.root.rglob('*') if p.is_file()}
 monkeypatch.setattr(api,'registry',lambda:registry)
 app=FastAPI();app.include_router(api.router);client=TestClient(app)
 for projection in ('regions','regions_v6','regions_v5','regions_v2','regions_v1','raw'):
  response=client.get('/learning/calibration/references/reference_a',params={'projection':projection})
  assert response.status_code==200,response.text
  if projection=='regions':
   assert response.json()['projection_version']=='review_projection_v7'
   assert all(o['observation_id'].startswith('canonical_v1:') for o in response.json()['observations'])
 assert client.get('/learning/calibration/references/reference_a?projection=regions_v6').json()['projection_version']=='review_projection_v6'
 assert client.get('/learning/calibration/teaching?projection=regions').status_code==200
 assert before==registry.read('observation_reviews') and baseline_result(registry,b)==r
 assert hashes=={str(p):p.read_bytes() for p in registry.root.rglob('*') if p.is_file()}


def test_sparse_ocr_track_span_is_not_continuously_observed():
 a=track('a',0,10000)
 raw=[{'event_id':'a','start_ms':0,'end_ms':10000,'evidence':{'sample_hits':1}}]
 c=reconcile_captions([a],10000,[],[],raw=raw)[0]
 assert c['coverage']['observed_ms']==500 and c['coverage']['unknown_ms']==9500


def test_canonical_review_is_append_only_and_does_not_validate_old_ids(registry):
 from ideogen_pipeline.video_intelligence.calibration import fused_predictions,submit_review,validated_view
 b,r=frozen(registry);original=review(registry,b,r,'INCORRECT')
 rows=fused_predictions(r,registry,version='canonical');observation=rows[0]
 saved=submit_review(registry,b,observation['observation_id'],human_verdict='CORRECT',reviewer='fixture human')
 reviews=registry.read('observation_reviews')
 assert len(reviews)==2 and reviews[0]==original and saved['observation_id'].startswith('canonical_v1:')
 v=validated_view(b,r,reviews,registry)
 assert any(o['observation_id']==observation['observation_id'] for o in v['confirmed_observations'])
 assert not any(o['observation_id']==original['observation_id'] for o in v['confirmed_observations'])


def test_source_native_candidate_is_not_presented_as_broll():
 f=base();f['source_operations']['source_pair_verified']=True
 f['editing_regions']=[{'region_id':'hypothesis','start_ms':0,'end_ms':4000}]
 context={'samples':[{'start_ms':i,'end_ms':i+1000,'visual_match':'YES'} for i in range(0,4000,1000)]}
 t=canonical_timeline(f,context=context)
 assert not t['visual_replacements']
 assert t['segments'][0]['visual_regions'][0]['provenance']=='SOURCE_NATIVE'


def test_one_cached_panel_sample_does_not_establish_split():
 f=base();f['layout_regions']=[split()]
 c={'samples':[{'start_ms':0,'end_ms':500,'split_supported':True}]}
 assert canonical_timeline(f,context=c)['layout_track'][0]['layout_state']=='UNKNOWN_LAYOUT'
 c['samples'].append({'start_ms':1000,'end_ms':1500,'split_supported':True})
 assert canonical_timeline(f,context=c)['layout_track'][0]['layout_state']=='TOP_BOTTOM_SPLIT'


def test_unknown_panel_origin_does_not_assert_broll_role():
 f=base();f['layout_regions']=[split()]
 f['layout_regions'][0]['panel_tracks'][1].update(source_match='UNKNOWN',semantic_role='BROLL')
 region=canonical_timeline(f)['segments'][0]['visual_regions'][1]
 assert region['provenance']=='UNKNOWN_PROVENANCE' and region['semantic_role']=='UNKNOWN_ROLE'
