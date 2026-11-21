from copy import deepcopy
from ideogen_pipeline.reverse_edit.canonical_editing_timeline_v1 import canonical_timeline,review_predictions
from ideogen_pipeline.reverse_edit.human_timeline_calibration_v1 import apply_calibration
from ideogen_pipeline.video_intelligence.human_validation_calibration_v1 import normalize_reviews,metrics,boundaries
from ideogen_pipeline.video_intelligence.calibration import digest
from test_canonical_editing_timeline_v1 import base,track,split
from test_analyzer_human_calibration_v1 import registry,frozen,save


def reviewed(p,modality='Caption/Text',verdict='PARTIAL',label=None,start=None,end=None,id='r1'):
 return {'review_id':id,'reference_id':'ref','baseline_id':'baseline','observation_id':'canonical_v1:'+id,'prediction':deepcopy(p),'prediction_sha256':digest(p),
  'modality':modality,'human_verdict':verdict,'corrected_label':label,'corrected_start_ms':start,'corrected_end_ms':end,
  'notes':'','reviewer':'fixture human','reviewed_at':'2026-10-17T00:00:00+00:00','prediction_confidence':p.get('confidence')}


def test_caption_position_correction_is_local_and_unknown_gaps_preserved():
 f=base();f['caption_tracks']=[track('a',1000,2000,y=.8)]
 t=canonical_timeline(f);p=t['caption_tracks'][0];r=reviewed(p,label='center',start=0,end=9000)
 c=apply_calibration(t,[r]);assert c['caption_tracks'][0]['zone']=='center'
 assert c['caption_tracks'][0]['coverage']['unknown_ms']==8000 and c['caption_tracks'][0]['bbox_samples']==[]
 assert t['caption_tracks'][0]['zone']=='lower_middle'
 other=deepcopy(t);other['reference_id']='different'
 assert apply_calibration(other,[r])['caption_tracks'][0]['zone']=='lower_middle'


def test_same_human_caption_extent_reconciles_without_approving_style():
 f=base();f['caption_tracks']=[track('a',1000,2000,y=.3),track('b',1000,2000,y=.6)]
 t=canonical_timeline(f);reviews=[reviewed(p,label='center',start=0,end=9000,id=str(i)) for i,p in enumerate(t['caption_tracks'])]
 c=apply_calibration(t,reviews);assert len(c['caption_tracks'])==1
 assert c['caption_tracks'][0]['calibration']['not_automatic_confirmation'] and c['caption_tracks'][0]['coverage']['unknown_ms']>0


def test_sparse_bottom_text_ownership_guard_and_watermark_separation():
 f=base();f['caption_tracks']=[track('tv',1000,2000,y=.92)]
 f['text_tracks']=[{'event_id':'brand','role':'WATERMARK','start_ms':0,'end_ms':10000,'evidence_refs':[]}]
 t=apply_calibration(canonical_timeline(f),[])
 assert not t['caption_tracks'] and t['embedded_text_tracks'][0]['role']=='TEXT_OWNERSHIP_UNKNOWN'
 assert t['brand_tracks'][0]['role']=='WATERMARK'


def test_supported_lexical_bottom_caption_is_preserved():
 f=base();f['caption_tracks']=[track('c',1000,2000,y=.92)]
 raw=[{'event_id':'c','speech_lexical_overlap':.9}]
 t=apply_calibration(canonical_timeline(f),[],raw)
 assert len(t['caption_tracks'])==1


def test_human_source_native_visual_is_not_broll_and_keep_semantics_unchanged():
 f=base();f['editing_regions']=[{'region_id':'b','start_ms':2000,'end_ms':4000}]
 f['source_operations']['operations']=[{'event_id':'keep','type':'KEEP_SOURCE','start_ms':0,'end_ms':10000,'source_span':{'start_ms':10000,'end_ms':20000}}]
 t=canonical_timeline(f);r=reviewed(t['visual_replacements'][0],modality='B-roll',verdict='INCORRECT',label='original source')
 c=apply_calibration(t,[r]);assert not c['visual_replacements']
 assert c['human_visual_identity_regions'][0]['provenance']=='SOURCE_NATIVE'
 o=c['source_operations'][0];assert o['type']=='KEEP_SOURCE' and o['source_span']==t['source_operations'][0]['source_span']
 assert not o['visual_overrides'] and not c['verified_source_pair']


def test_explicit_layout_correction_no_global_offset_and_nonoverlap():
 f=base();f['layout_regions']=[split()];t=canonical_timeline(f)
 r=reviewed(t['layout_track'][0],modality='Layout',start=2000,end=8000)
 c=apply_calibration(t,[r]);assert [(l['start_ms'],l['end_ms'],l['layout_state']) for l in c['layout_track']]==[(0,2000,'UNKNOWN_LAYOUT'),(2000,8000,'TOP_BOTTOM_SPLIT'),(8000,10000,'UNKNOWN_LAYOUT')]
 assert all(a['end_ms']==b['start_ms'] for a,b in zip(c['segments'],c['segments'][1:]))
 assert apply_calibration(t,[r])==c


def test_conflicting_human_layout_constraints_remain_unknown():
 f=base();f['layout_regions']=[split()];t=canonical_timeline(f);p=t['layout_track'][0]
 a=reviewed(p,modality='Layout',label='full_visual');b=reviewed(p,modality='Layout',start=0,end=10000,id='r2')
 # Distinct original observation identities, contradictory claims across the same interval.
 assert all(l['layout_state']=='UNKNOWN_LAYOUT' for l in apply_calibration(t,[a,b])['layout_track'])


def test_unchanged_review_ids_and_predictions_remain_readable():
 t=canonical_timeline(base());before=deepcopy(t);old=review_predictions(t)
 assert review_predictions(apply_calibration(t,[]))==old and t==before
 r=reviewed(t['layout_track'][0],modality='Layout',verdict='INCORRECT',label='speaker_full')
 new=review_predictions(apply_calibration(t,[r]))
 assert any(o['observation_id'].startswith('canonical_v1_1:') for o in new)
 assert review_predictions(t)==old


def test_metrics_exclude_cannot_verify_and_do_not_invent_recall():
 p=track('x',1000,2000);reviews=[reviewed(p,verdict=v,id=str(i)) for i,v in enumerate(['CORRECT','PARTIAL','INCORRECT','UNVERIFIABLE'])]
 rows=normalize_reviews([{'baseline_id':'baseline','title':'Test','population':'Creator'}],reviews)
 m=metrics(rows);assert m['overall']['precision_like_correctness']==1/3 and not m['recall_available']
 assert m['overall']['cannot_verify']==1
 assert boundaries(rows)['Captions']['count']==0


def test_disputed_canonical_source_fact_does_not_reappear_via_raw_projection(registry):
 from ideogen_pipeline.video_intelligence.calibration import fused_predictions,submit_review,validated_view
 _,r=frozen(registry);r['operations']={'source_pair_verified':True,'operations':[{'event_id':'keep','type':'KEEP_SOURCE','start_ms':0,'end_ms':1000,'source_span':{'start_ms':5000,'end_ms':6000},'verification_state':'VERIFIED'}]};r['reference_id']='dispute'
 b,r=save(registry,r);o=next(o for o in fused_predictions(r,registry,version='canonical') if o['modality']=='Source/Edit operations')
 submit_review(registry,b,o['observation_id'],human_verdict='PARTIAL',reviewer='fixture',corrected_label='needs checking')
 reviews=registry.read('observation_reviews');v=validated_view(b,r,reviews,registry)
 assert not v['high_trust_source_facts'] and len(reviews)==1


def test_invalid_review_hash_rejected_and_stale_event_not_applied():
 import pytest
 t=canonical_timeline(base());r=reviewed(t['layout_track'][0],modality='Layout',verdict='INCORRECT',label='speaker_full')
 bad=deepcopy(r);bad['prediction']['start_ms']=1
 with pytest.raises(ValueError,match='integrity'):apply_calibration(t,[bad])
 stale=deepcopy(r);stale['prediction']['event_id']='old-incompatible-event';stale['prediction_sha256']=digest(stale['prediction'])
 assert review_predictions(apply_calibration(t,[stale]))==review_predictions(t)
