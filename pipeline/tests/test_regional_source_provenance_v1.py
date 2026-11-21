import cv2
import numpy as np
from ideogen_pipeline.reverse_edit.regional_source_provenance_v1 import frame_signature, match_region, temporal_tracks, SignatureCache, canonical_track, registered_appearance
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
from ideogen_pipeline.video_intelligence.automated.assets import Assets


def picture(seed=8):
 rng=np.random.default_rng(seed);im=rng.integers(0,256,(360,640,3),dtype=np.uint8)
 for i in range(24):cv2.putText(im,str(i),(20+i*23%530,40+i*19%290),cv2.FONT_HERSHEY_SIMPLEX,1,(255,255,255),2)
 return im


def compare(ref,source):
 return match_region(frame_signature(ref,orb=True),[dict(frame_signature(source,orb=True),timestamp_ms=1000)],appearance=lambda r,s,affine:registered_appearance(ref,source,affine))


def test_exact_frame_uses_cheap_stage():
 r=compare(picture(),picture());assert r['decision']=='SOURCE_MATCH' and r['stage']=='A'


def test_cropped_source_matches():
 s=picture();assert compare(s[65:310,120:520],s)['decision']=='SOURCE_MATCH'


def test_scaled_source_matches():
 s=picture();assert compare(cv2.resize(s,(240,135)),s)['decision']=='SOURCE_MATCH'


def test_mild_overlay_and_color_preserve_source():
 s=picture();r=np.clip(s.astype(float)*.9+12,0,255).astype('uint8');cv2.rectangle(r,(0,310),(640,360),(30,30,30),-1)
 assert compare(r,s)['decision']=='SOURCE_MATCH'


def test_unrelated_visual_not_source_and_unknown_available():
 assert compare(picture(77),picture())['decision']!='SOURCE_MATCH'
 assert compare(np.zeros((360,640,3),np.uint8),picture())['decision']=='UNKNOWN'


def sample(t,state,**kw):return {'timestamp_ms':t,'decision':state,'trusted_alignment':True,'evidence_refs':[f'frame:{t}'],**kw}


def test_source_camera_change_stays_source():
 rows=[sample(0,'SOURCE_MATCH'),sample(1000,'SOURCE_MATCH',internal_cut=True),sample(2000,'SOURCE_MATCH')]
 assert temporal_tracks(rows,2250)[0]['provenance']=='SOURCE_MATCH'


def test_inserted_visual_persists_through_internal_cut_and_source_return_closes():
 rows=[sample(0,'SOURCE_MATCH'),sample(1000,'MISMATCH'),sample(2000,'MISMATCH',internal_cut=True),sample(3000,'MISMATCH'),sample(4000,'SOURCE_MATCH')]
 r=temporal_tracks(rows,4250);inserted=next(x for x in r if x['provenance']=='INSERTED_VISUAL')
 assert (inserted['start_ms'],inserted['end_ms'])==(1000,4000)
 assert next(x for x in r if x['start_ms']==4000)['provenance']=='SOURCE_MATCH'


def test_top_source_bottom_inserted_regionally():
 s=picture();top=cv2.resize(s,(320,180));bottom=cv2.resize(picture(71),(320,180))
 assert compare(top,s)['decision']=='SOURCE_MATCH'
 assert compare(bottom,s)['decision']!='SOURCE_MATCH'
 tracks=temporal_tracks([sample(t,'MISMATCH') for t in [0,1000,2000]],2250)
 assert tracks[0]['provenance']=='INSERTED_VISUAL'


def test_both_panels_source_never_inserted():
 s=picture();assert compare(s[:240],s)['decision']=='SOURCE_MATCH' and compare(s[120:],s)['decision']=='SOURCE_MATCH'


def test_noisy_sample_does_not_flip_and_negative_needs_trust():
 rows=[sample(0,'SOURCE_MATCH'),sample(500,'MISMATCH'),sample(1000,'SOURCE_MATCH')]
 tracks=temporal_tracks(rows,1250);assert len(tracks)==1 and tracks[0]['provenance']=='SOURCE_MATCH'
 assert tracks[0]['inferred_short_gaps']
 rows=[sample(t,'MISMATCH',trusted_alignment=False) for t in [0,1000,2000]]
 assert all(r['provenance']=='UNKNOWN' for r in temporal_tracks(rows,2250))


def test_temporal_output_deterministic_and_long_gap_unknown():
 rows=[sample(0,'SOURCE_MATCH'),sample(10000,'SOURCE_MATCH')]
 a=temporal_tracks(rows,10250);assert a==temporal_tracks(rows,10250)
 assert any(r['provenance']=='UNKNOWN' for r in a)


def test_signature_cache_reusable_after_restart(tmp_path):
 a=Assets(DatasetRegistry(tmp_path));s=SignatureCache(a);im=picture();x=s.get('a'*64,1000,[0,0,1,1],im);f=s.features(x)
 restarted=SignatureCache(a);y=restarted.get('a'*64,1000,[0,0,1,1],im);g=restarted.features(y)
 assert x==y and np.array_equal(f.descriptors,g.descriptors) and restarted.stats['hits']==2


def test_canonical_compatible_track_is_independent_and_nonoverlapping():
 rows=temporal_tracks([sample(0,'SOURCE_MATCH'),sample(1000,'SOURCE_MATCH')],1250)
 a=canonical_track({'canvas':rows},[{'start_ms':0,'end_ms':1250,'layout_state':'FULL_FRAME'}],1250)
 assert len(a)==1 and a[0]['regions'][0]['provenance']=='SOURCE_MATCH'
 assert set(a[0]) >= {'start_ms','end_ms','regions'} and 'caption_track_ids' not in a[0]


def test_holdout_metrics_distinguish_abstention_from_false_provenance():
 from benchmark_regional_source_provenance_v1 import evaluate,metrics
 review={'review_id':'r','reference_id':'ref','modality':'B-roll','human_verdict':'INCORRECT','corrected_label':'source video','prediction':{'start_ms':0,'end_ms':1000,'mode':'FULL'}}
 unknown=evaluate(review,{'canvas':[]});assert unknown['prediction']=='UNKNOWN'
 m=metrics([unknown]);assert m['abstentions']==1 and m['false_inserted_visual_rate']['numerator']==0 and m['recall'] is None
 wrong=evaluate(review,{'canvas':[{'start_ms':0,'end_ms':1000,'provenance':'INSERTED_VISUAL'}]});assert metrics([wrong])['false_inserted_visual_rate']['value']==1


def test_correction_boundary_errors_do_not_turn_missing_match_into_zero():
 from benchmark_regional_source_provenance_v1 import evaluate
 review={'review_id':'r','reference_id':'ref','modality':'B-roll','human_verdict':'PARTIAL','corrected_label':'b-roll','corrected_start_ms':100,'corrected_end_ms':1000,'prediction':{'start_ms':0,'end_ms':1200,'mode':'FULL'}}
 empty=evaluate(review,{});assert empty['start_error_ms'] is None and empty['missing_corrected_boundary']
 hit=evaluate(review,{'canvas':[{'start_ms':200,'end_ms':1100,'provenance':'INSERTED_VISUAL'}]});assert hit['start_error_ms']==100 and hit['end_error_ms']==100
