from copy import deepcopy
import numpy as np
from ideogen_pipeline.reverse_edit.visual_evidence_repair_v1 import layout_estimate,regional_match,caption_tracks,provenance_tracks,candidate_projection
from ideogen_pipeline.reverse_edit.visual_alignment import describe_frame
from ideogen_pipeline.reverse_edit.canonical_editing_timeline_v1 import canonical_timeline
from test_canonical_editing_timeline_v1 import base


def sample(t,**extra):
 return {'start_ms':t,'geometry_supported':True,'edge_coverage':.9,'independent_content':True,'panel_texture':[20,20],
  'orientation':'HORIZONTAL','seam':.5,'evidence_refs':['frame:'+str(t)],**extra}


def test_one_frame_seam_not_split_and_sustained_split_preserved():
 assert layout_estimate([sample(0)],1000)[0]['layout_state']=='UNKNOWN_LAYOUT'
 r=layout_estimate([sample(t) for t in [0,500,1000]],1500)
 assert len(r)==1 and r[0]['layout_state']=='TOP_BOTTOM_SPLIT'


def test_split_boundaries_follow_sustained_evidence_and_ignore_internal_cuts():
 rows=[sample(0,geometry_supported=False)]+[sample(t,cut=t==1500) for t in [1000,1500,2000]]+[sample(2500,geometry_supported=False)]
 r=layout_estimate(rows,3000);split=next(p for p in r if p['layout_state']=='TOP_BOTTOM_SPLIT')
 assert (split['start_ms'],split['end_ms'])==(1000,2500) and len(split['supporting_frame_times'])==3


def test_one_source_panel_matches_crop_scaled_source_without_matching_other_panel():
 rng=np.random.default_rng(7);source=rng.integers(0,256,(420,620,3),dtype=np.uint8)
 import cv2
 # Structured texture is a deterministic positive; the lower panel is unrelated.
 for i in range(20):cv2.putText(source,str(i),(10+i*25%500,40+i*17%330),cv2.FONT_HERSHEY_SIMPLEX,1,(255,255,255),2)
 crop=cv2.resize(source[40:350,80:550],(320,210));sf=[(1000,source,describe_frame(source,1000))]
 positive=regional_match(crop,sf,1000);negative=regional_match(rng.integers(0,256,crop.shape,dtype=np.uint8),sf,1000)
 assert positive['classification']=='SOURCE_MATCH'
 assert negative['classification']=='UNKNOWN'


def test_provenance_ignores_internal_cut_and_ends_at_source_return():
 def r(t,state):return sample(t,regional_matches=[{'panel_id':'canvas','bbox':{},'classification':state}])
 rows=[r(0,'NON_SOURCE_VISUAL'),r(500,'NON_SOURCE_VISUAL'),r(1000,'NON_SOURCE_VISUAL'),r(1500,'SOURCE_MATCH')]
 rows[1]['cut']=True
 tracks=provenance_tracks(rows,2000)
 assert tracks[0]['state']=='INSERTED_VISUAL_CANDIDATE' and (tracks[0]['start_ms'],tracks[0]['end_ms'])==(0,1500)
 assert tracks[1]['state']=='SOURCE_NATIVE_VISUAL'


def glyph(t,y=.5,signature=None):
 return {'start_ms':t,'evidence_refs':['frame:'+str(t)],'glyphs':[{'bbox':{'x':.25,'y':y,'width':.5,'height':.04},'signature':signature or str(t)}]}


def test_caption_safe_short_gaps_bridge_and_long_gaps_remain_unknown():
 rows=[glyph(t) for t in [0,1000,2000,7000,8000]];speech=[{'start_ms':0,'end_ms':10000}]
 r=caption_tracks(rows,[],speech,10000)[0]
 assert r['coverage']['supported_inferred_ms']>0 and r['coverage']['unknown_ms']>=4000
 assert r['role']=='CAPTION_CANDIDATE'


def test_lower_third_and_watermark_not_creator_caption():
 rows=[glyph(t,y=.93) for t in [0,500,1000]]
 assert not caption_tracks(rows,[{'role':'LOWER_THIRD','bbox':{'x':0,'y':.93,'width':1,'height':.05}}],[],2000)
 brand={'start_ms':0,'end_ms':2000,'bbox':{'x':0,'y':.4,'width':1,'height':.3},'role':'WATERMARK'}
 assert not caption_tracks([glyph(t) for t in [0,500,1000]],[],[],2000,[brand]) and brand['role']=='WATERMARK'


def test_center_vs_bottom_caption_placement_and_lexical_ownership():
 raw=[{'role':'CAPTION','speech_lexical_overlap':.9,'text':'first phrase','start_ms':0,'end_ms':500,'bbox':{'x':.25,'y':.5,'width':.5,'height':.04}}]
 raw.append({**raw[0],'text':'second phrase','start_ms':500,'end_ms':1000})
 rows=[glyph(t) for t in [0,500,1000]]+[glyph(t,y=.86) for t in [0,500,1000]]
 tracks=caption_tracks(rows,raw,[{'start_ms':0,'end_ms':2000}],2000)
 assert {r['zone'] for r in tracks}=={'center','bottom'}
 assert next(r for r in tracks if r['zone']=='center')['role']=='CAPTION'
 assert next(r for r in tracks if r['zone']=='bottom')['role']=='CAPTION_CANDIDATE'


def test_candidate_deterministic_and_base_unchanged_with_source_operations():
 old=canonical_timeline(base());saved=deepcopy(old);e={'stage_key':'x','layout_track':layout_estimate([sample(t) for t in [0,500,1000]],10000),'caption_tracks':[],'visual_provenance_track':[]}
 a=candidate_projection(old,e);b=candidate_projection(old,e)
 assert a==b and old==saved and a['source_operations']==old['source_operations']
 assert all(a['end_ms']==b['start_ms'] for a,b in zip(a['segments'],a['segments'][1:]))


def test_scoring_normalizes_native_aliases_and_does_not_fallback_when_candidate_abstains():
 from ideogen_pipeline.video_intelligence.visual_revalidation_v1 import score
 review={'review_id':'r','reference_id':'ref','modality':'B-roll','human_verdict':'INCORRECT','corrected_label':'source video','prediction':{'start_ms':0,'end_ms':1000}}
 old=canonical_timeline(base());old['human_visual_identity_regions']=[{'start_ms':0,'end_ms':1000,'provenance':'SOURCE_NATIVE'}]
 assert score(old,review)['exact_label_agreement'] is True
 old['visual_provenance_track']=[];old['visual_replacements']=[{'start_ms':0,'end_ms':1000}]
 result=score(old,review)
 assert result['exact_label_agreement'] is False and result['unknown_or_absent_prediction'] is True


def test_missing_boundary_is_not_zero_error_or_silently_successful():
 from ideogen_pipeline.video_intelligence.visual_revalidation_v1 import score
 old=canonical_timeline(base());old['caption_tracks']=[]
 review={'review_id':'r','reference_id':'ref','modality':'Caption/Text','human_verdict':'PARTIAL','corrected_label':'center','corrected_start_ms':0,'corrected_end_ms':9000,'prediction':{'role':'CAPTION','start_ms':1000,'end_ms':2000}}
 result=score(old,review)
 assert result['boundary_mae_ms'] is None and result['missing_corrected_boundary_match'] and result['temporal_iou']==0


def test_continuous_pane_survives_weak_internal_cut():
 rows=[sample(t,panel_hashes=['1111111111111111','2222222222222222']) for t in [0,500,1000,1500,2000,2500]]
 rows[3].update(geometry_supported=False,cut=True)
 r=layout_estimate(rows,3000)
 assert len(r)==1 and r[0]['layout_state']=='TOP_BOTTOM_SPLIT'


def test_confirmed_unchanged_caption_is_not_queued_again():
 from ideogen_pipeline.reverse_edit.visual_evidence_repair_v1 import changed_review_items
 old=canonical_timeline(base());c={'event_id':'c','role':'CAPTION','zone':'center','start_ms':0,'end_ms':10000,'active_intervals':[{'start_ms':0,'end_ms':10000}]};old['caption_tracks']=[c]
 candidate=deepcopy(old);candidate['visual_provenance_track']=[]
 assert not [r for r in changed_review_items(old,candidate,{'c',old['layout_track'][0]['event_id']}) if r['modality']=='Captions']


def test_phrase_boxes_and_glyph_lines_with_same_lexical_anchors_merge_once():
 raw=[{'event_id':str(t),'role':'CAPTION','speech_lexical_overlap':.9,'text':str(t)+' different phrase','start_ms':t,'end_ms':t+500,'bbox':{'x':.2,'y':.7,'width':.6,'height':.08}} for t in [0,500,1000]]
 rows=[glyph(t,y=.71) for t in [0,500,1000]]
 tracks=caption_tracks(rows,raw,[{'start_ms':0,'end_ms':2000}],2000)
 assert len(tracks)==1 and tracks[0]['role']=='CAPTION'
 assert tracks[0]['coverage']['observed_ms']==1500


def test_separate_caption_styles_with_distinct_lexical_anchors_do_not_merge():
 raw=[{'event_id':str(t),'role':'CAPTION','speech_lexical_overlap':.9,'text':str(t)+' different phrase','start_ms':t,'end_ms':t+500,'bbox':{'x':.2,'y':y,'width':.6,'height':.04}} for y,times in [(.4,[0,500,1000]),(.8,[5000,5500,6000])] for t in times]
 assert len(caption_tracks([],raw,[{'start_ms':0,'end_ms':7000}],7000))==2


def test_legacy_visual_region_id_is_readable_and_confirmed_region_not_requeued():
 from ideogen_pipeline.reverse_edit.visual_evidence_repair_v1 import changed_review_items
 old=canonical_timeline(base());old['visual_replacements']=[{'region_id':'legacy','start_ms':0,'end_ms':1000}]
 new=deepcopy(old);new['visual_provenance_track']=[{'start_ms':0,'end_ms':1000,'state':'INSERTED_VISUAL_CANDIDATE'}]
 assert not [r for r in changed_review_items(old,new,{'legacy'}) if r['modality']=='Visual provenance']
