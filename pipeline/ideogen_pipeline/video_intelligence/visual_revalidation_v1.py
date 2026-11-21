"""Scoring only after candidate rules are frozen. Unknown is not a correct negative."""
from statistics import mean
from ..reverse_edit.canonical_editing_timeline_v1 import overlaps,box_of
from ..reverse_edit.text_tracks_v2 import duration,intersection


def iou(a,b):
 overlap=max(0,min(a['end_ms'],b['end_ms'])-max(a['start_ms'],b['start_ms']))
 return overlap/max(1,(a['end_ms']-a['start_ms'])+(b['end_ms']-b['start_ms'])-overlap)


def truth(review):
 p=review['prediction'];v=review['human_verdict'];label=(review.get('corrected_label') or '').strip().lower()
 a=review.get('corrected_start_ms');b=review.get('corrected_end_ms');span={'start_ms':a if a is not None else p['start_ms'],'end_ms':b if b is not None else p['end_ms']}
 expected=None;kind=None
 if review['modality']=='Layout':
  states={'speaker_full':'FULL_FRAME','full_visual':'FULL_FRAME','top_bottom_split':'TOP_BOTTOM_SPLIT','left_right_split':'LEFT_RIGHT_SPLIT'}
  expected=p.get('layout_state') if v=='CORRECT' or v=='PARTIAL' and not label and a is not None else states.get(label)
  if label=='split':expected='SPLIT_UNSPECIFIED'
  kind='Layout'
 elif review['modality']=='B-roll':
  kind='Provenance';expected='SOURCE_NATIVE_VISUAL' if label in {'original source','source video'} else 'INSERTED_VISUAL_CANDIDATE' if v=='CORRECT' or 'b-roll' in label or v=='PARTIAL' and a is not None else None
 else:
  kind='Captions';expected='CAPTION' if p.get('role') in {'CAPTION','CAPTIONS'} and v in {'CORRECT','PARTIAL'} or 'center' in label else None
 return {'kind':kind,'expected':expected,'span':span,'placement':label if label in {'center','near_end','end','bottom','top'} else 'center' if 'has centered text' in label else p.get('zone') if v=='CORRECT' else None,'corrected_timestamps':a is not None}


def score(timeline,review):
 t=truth(review);span=t['span'];kind=t['kind'];expected=t['expected'];best=None
 if kind=='Layout':rows=timeline['layout_track']
 elif kind=='Captions':rows=timeline['caption_tracks']
 else:
  rows=timeline['visual_provenance_track'] if 'visual_provenance_track' in timeline else timeline.get('human_visual_identity_regions',[])+[dict(v,state='INSERTED_VISUAL_CANDIDATE') for v in timeline['visual_replacements']]
  rows=[r for r in rows if r.get('panel_id','canvas')=='canvas'] or rows
 options=[r for r in rows if overlaps(r,span)]
 if options:best=max(options,key=lambda r:iou(r,span))
 predicted=best.get('layout_state') if best and kind=='Layout' else best.get('role') if best and kind=='Captions' else best.get('state',best.get('provenance')) if best else None
 if predicted in {'SOURCE_NATIVE','SOURCE_REFRAMED','SOURCE_VISUAL','SOURCE_MATCH'}:predicted='SOURCE_NATIVE_VISUAL'
 exact=predicted==expected if expected is not None else None
 compatible=(exact or expected=='SPLIT_UNSPECIFIED' and predicted in {'TOP_BOTTOM_SPLIT','LEFT_RIGHT_SPLIT'} or expected=='CAPTION' and predicted=='CAPTION_CANDIDATE') if expected is not None else None
 placement=None
 if kind=='Captions' and t['placement']:
  normalize=lambda z:'lower_middle' if z in {'near_end','lower_middle'} else 'bottom' if z in {'end','bottom'} else z
  placement=bool(best and normalize(best.get('zone'))==normalize(t['placement']))
 boundary_error=(abs(best['start_ms']-span['start_ms'])+abs(best['end_ms']-span['end_ms']))/2 if best and t['corrected_timestamps'] else None
 return {'review_id':review['review_id'],'reference_id':review['reference_id'],'kind':kind,'expected':expected,'predicted':predicted,
  'exact_label_agreement':exact,'compatible_agreement':compatible,'placement_agreement':placement,
  'human_span':span,'predicted_span':{'start_ms':best['start_ms'],'end_ms':best['end_ms']} if best else None,
  'boundary_delta_ms':{'start':best['start_ms']-span['start_ms'],'end':best['end_ms']-span['end_ms']} if best and t['corrected_timestamps'] else None,
  'temporal_iou':iou(best,span) if best else 0 if expected else None,'boundary_mae_ms':boundary_error,
  'coverage_ratio':intersection([s for r in rows for s in r.get('active_intervals',[])],[span])/max(1,span['end_ms']-span['start_ms']) if kind=='Captions' and expected=='CAPTION' else None,
  'false_inserted':predicted=='INSERTED_VISUAL_CANDIDATE' if expected=='SOURCE_NATIVE_VISUAL' else None,
  'missing_corrected_boundary_match':bool(t['corrected_timestamps'] and best is None),'unknown_or_absent_prediction':predicted in {None,'UNKNOWN','UNKNOWN_LAYOUT'},
  'ground_truth_incomplete':expected is None}


def aggregate(scores):
 def ratio(key):
  values=[r[key] for r in scores if r[key] is not None]
  return {'count':len(values),'value':mean(values) if values else None}
 return {'count':len(scores),**{k:ratio(k) for k in ('exact_label_agreement','compatible_agreement','placement_agreement','temporal_iou','boundary_mae_ms','false_inserted','coverage_ratio')},
  'unresolved_ground_truth':sum(r['ground_truth_incomplete'] for r in scores),'missing_corrected_boundary_matches':sum(r['missing_corrected_boundary_match'] for r in scores),
  'unknown_or_absent_predictions':sum(r['unknown_or_absent_prediction'] for r in scores),'recall_available':False}
