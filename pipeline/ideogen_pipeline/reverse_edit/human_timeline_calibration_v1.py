"""Explicit human constraints above immutable v1 predictions; no detector/model calls."""
from copy import deepcopy
from statistics import median
from .canonical_editing_timeline_v1 import box_of,visual_regions,overlaps,complement
from .text_tracks_v2 import union,duration
from ..video_intelligence.calibration import digest,latest_reviews

VERSION='canonical_editing_timeline_v1.1'
LAYOUT_LABELS={'speaker_full':'FULL_FRAME','full_visual':'FULL_FRAME','FULL_FRAME':'FULL_FRAME',
 'TOP_BOTTOM_SPLIT':'TOP_BOTTOM_SPLIT','LEFT_RIGHT_SPLIT':'LEFT_RIGHT_SPLIT','END_CARD':'END_CARD'}
CAPTION_LABELS={'center':'center','near_end':'near_end','end':'end','top':'top','bottom':'bottom'}
NATIVE_LABELS={'original source','source video'}


def changed(row,review_ids,reason):
 row.setdefault('original_event_id',row.get('event_id') or row.get('region_id'))
 row.setdefault('original_detector_confidence',row.get('confidence'));row['confidence']=None
 row['calibration_version']=VERSION
 row['calibration']={'basis':'HUMAN_CONSTRAINT' if review_ids else 'CONSERVATIVE_EVIDENCE_GUARD',
  'review_ids':sorted(set(review_ids)),'reason':reason,'not_automatic_confirmation':True}
 row['event_id']='calibrated_'+digest(row)[:20]
 return row


def apply_calibration(timeline,reviews,raw_text=()):
 """Labels and boundaries are reference-specific constraints, never global timing shifts."""
 t=deepcopy(timeline);ref=t['reference_id'];total=t['duration_ms']
 rows=[r for r in latest_reviews(reviews).values() if r['reference_id']==ref and r['observation_id'].startswith('canonical_v1:')]
 if any(digest(r['prediction'])!=r['prediction_sha256'] for r in rows):raise ValueError('Human review prediction integrity mismatch')
 current_ids={p.get('event_id') or p.get('region_id') for key in ('layout_track','caption_tracks','embedded_text_tracks','text_graphic_tracks','brand_tracks','visual_replacements','source_operations','motion_events','music_tracks','sound_events','editorial_beats') for p in t[key]}
 rows=[r for r in rows if (r['prediction'].get('event_id') or r['prediction'].get('region_id')) in current_ids]
 by_event={r['prediction'].get('event_id') or r['prediction'].get('region_id'):r for r in rows}
 constraints=[]
 for r in rows:
  p=r['prediction']
  if r['modality']!='Layout' or r['human_verdict'] not in {'PARTIAL','INCORRECT'}:continue
  label=(r.get('corrected_label') or '').strip();a=r.get('corrected_start_ms');b=r.get('corrected_end_ms')
  state=LAYOUT_LABELS.get(label)
  if state is None and not label and r['human_verdict']=='PARTIAL' and a is not None:state=p.get('layout_state')
  if state is None:state='UNKNOWN_LAYOUT'
  # A corrected range does not validate the discarded tails of the old prediction.
  constraints.append({**deepcopy(p),'start_ms':p['start_ms'],'end_ms':p['end_ms'],'layout_state':'UNKNOWN_LAYOUT','review_id':r['review_id']})
  if state!='UNKNOWN_LAYOUT':constraints.append({**deepcopy(p),'start_ms':a if a is not None else p['start_ms'],'end_ms':b if b is not None else p['end_ms'],'layout_state':state,'review_id':r['review_id'],'explicit':True})
 layouts=[];bounds=sorted({0,total,*[x for l in t['layout_track']+constraints for x in (l['start_ms'],l['end_ms']) if 0<=x<=total]})
 for a,b in zip(bounds,bounds[1:]):
  original=next(l for l in t['layout_track'] if l['start_ms']<=a<l['end_ms']);active=[c for c in constraints if c['start_ms']<=a and b<=c['end_ms']]
  if not active:row={**deepcopy(original),'start_ms':a,'end_ms':b}
  else:
   explicit=[c for c in active if c.get('explicit')];states={c['layout_state'] for c in explicit}
   row=deepcopy(explicit[0] if len(states)==1 else original);row.update(start_ms=a,end_ms=b,layout_state=next(iter(states)) if len(states)==1 else 'UNKNOWN_LAYOUT')
   if row['layout_state'] in {'TOP_BOTTOM_SPLIT','LEFT_RIGHT_SPLIT'} and len(row.get('panels',[]))<2:row['layout_state']='UNKNOWN_LAYOUT'
   if row['layout_state'] not in {'TOP_BOTTOM_SPLIT','LEFT_RIGHT_SPLIT'}:row['panels']=[]
   changed(row,[c['review_id'] for c in active],'Explicit human layout constraint; conflicts/unspecified split geometry remain unknown')
  key=lambda r:(r['layout_state'],digest(r.get('panels',[])),digest(r.get('calibration',{})))
  if layouts and key(layouts[-1])==key(row):layouts[-1]['end_ms']=b
  else:layouts.append(row)
 t['layout_track']=layouts
 # A one-lane bottom glyph without speech evidence cannot teach creator-caption placement.
 held=[];captions=[];raw_by_id={r.get('event_id'):r for r in raw_text}
 for c in t['caption_tracks']:
  box=box_of(c);children=[raw_by_id[e] for e in c.get('evidence_refs',[]) if e in raw_by_id]
  lexical=any((r.get('speech_lexical_overlap') or 0)>=.6 for r in children)
  human=by_event.get(c['event_id']);explicit=human and human['human_verdict'] in {'PARTIAL','INCORRECT'} and (human.get('corrected_label') or '').strip().lower() in CAPTION_LABELS
  if box and box['y']+box['height']/2>.9 and len(c.get('bbox_samples',[]))<=1 and not lexical and not explicit:
   row=deepcopy(c);row.update(role='TEXT_OWNERSHIP_UNKNOWN',caption_eligibility=False)
   held.append(changed(row,[],'Sparse deep-bottom text without lexical support does not establish editor-caption ownership'))
  else:captions.append(c)
 # Explicit caption position corrections do not supply new pixel/font evidence.
 for c in captions:
  r=by_event.get(c['event_id'])
  if not r or r['human_verdict'] not in {'PARTIAL','INCORRECT'}:continue
  label=(r.get('corrected_label') or '').strip().lower();a=r.get('corrected_start_ms');b=r.get('corrected_end_ms')
  if label not in CAPTION_LABELS and a is None:continue
  if label in CAPTION_LABELS:c['zone']=CAPTION_LABELS[label]
  if a is not None:c.update(start_ms=a,end_ms=b)
  c['uncertainty']+=['Human correction does not validate font, geometry or unseen caption frames']
  c['bbox_samples']=[];c['geometry_state']='UNKNOWN_AFTER_HUMAN_CORRECTION'
  changed(c,[r['review_id']],'Reference-specific corrected caption placement/range; raw geometry remains available')
 # Merge explicit corrections to the same caption system; never merge from OCR words alone.
 grouped=[]
 for c in captions:
  match=next((p for p in grouped if c.get('calibration') and p.get('calibration') and c['zone']==p['zone'] and abs(c['start_ms']-p['start_ms'])<=250 and abs(c['end_ms']-p['end_ms'])<=250),None)
  if match:
   match['child_track_ids']+=c.get('child_track_ids',[]);match['observed_intervals']=union(match['observed_intervals']+c['observed_intervals']);match['supported_intervals']=union(match['supported_intervals']+c['supported_intervals'])
   match['evidence_refs']=sorted(set(match['evidence_refs']+c['evidence_refs']));match['end_ms']=max(match['end_ms'],c['end_ms'])
   match['phrase_observations']=len({e for e in match['evidence_refs'] if e.startswith('text_observation_') or e.startswith('text_geometry_')})
   changed(match,match['calibration']['review_ids']+c['calibration']['review_ids'],'Human corrections identify the same caption system; pixel/style gaps stay unknown')
  else:grouped.append(c)
 for c in grouped:
  if not c.get('calibration'):continue
  a,b=c['start_ms'],c['end_ms'];observed=union([{'start_ms':max(a,x['start_ms']),'end_ms':min(b,x['end_ms'])} for x in c['observed_intervals']]);supported=union([{'start_ms':max(a,x['start_ms']),'end_ms':min(b,x['end_ms'])} for x in c['supported_intervals']])
  c['observed_intervals']=observed;c['supported_intervals']=supported;c['active_intervals']=union(observed+supported)
  unknown=complement(c['active_intervals'],a,b);c['gaps']=[dict(g,state='UNKNOWN') for g in unknown]+[dict(g,state='SUPPORTED_BRIDGE') for g in supported]
  c['coverage'].update(observed_ms=duration(observed),supported_inferred_ms=duration(supported),inferred_ms=duration(supported),unknown_ms=duration(unknown),scope_ms=b-a,observed_video_ratio=duration(observed)/total)
 t['caption_tracks']=grouped;t['embedded_text_tracks']+=held
 native=[];remaining=[]
 for v in t['visual_replacements']:
  r=by_event.get(v['region_id']);label=(r.get('corrected_label') or '').strip().lower() if r else ''
  if r and r['human_verdict']=='INCORRECT' and label in NATIVE_LABELS:
   native.append(changed({**deepcopy(v),'provenance':'SOURCE_NATIVE','semantic_role':'UNKNOWN_ROLE'},[r['review_id']],'Human source-native visual correction, not a change to source matching policy'))
  else:remaining.append(v)
 t['visual_replacements']=remaining;t['human_visual_identity_regions']=native
 remaining_ids={v['region_id'] for v in remaining};operation_ids={}
 for o in t['source_operations']:
  overrides=o.get('visual_overrides',[]);filtered=[v for v in overrides if v['region_id'] in remaining_ids]
  if filtered!=overrides:
   old_id=o['event_id'];o['visual_overrides']=filtered;changed(o,[r for v in native for r in v['calibration']['review_ids']],'Visual override candidates corrected to source-native; narrative type/span unchanged');operation_ids[old_id]=o['event_id']
 # Partition primary states without conflating a human visual correction with source narrative truth.
 boundaries=sorted({0,total,*[x for r in t['segments']+layouts+native for x in (r['start_ms'],r['end_ms']) if 0<=x<=total]});segments=[]
 for a,b in zip(boundaries,boundaries[1:]):
  s=deepcopy(next(s for s in timeline['segments'] if s['start_ms']<=a<s['end_ms']));l=next(l for l in layouts if l['start_ms']<=a<l['end_ms'])
  s.update(start_ms=a,end_ms=b,layout_state=l['layout_state'])
  if l.get('calibration'):s['visual_regions']=visual_regions(l,verified=t['verified_source_pair'])
  for v in native:
   if overlaps(v,s) and len(s['visual_regions'])==1:
    s['visual_regions'][0].update(provenance='SOURCE_NATIVE',semantic_role='UNKNOWN_ROLE',provenance_basis='HUMAN_CORRECTION',source_match=None)
  s['caption_track_ids']=[c['event_id'] for c in grouped if overlaps(c,s)];s['text_graphic_ids']=[x['event_id'] for x in t['text_graphic_tracks']+t['embedded_text_tracks'] if overlaps(x,s)]
  s['visual_replacement_ids']=[v['region_id'] for v in remaining if overlaps(v,s)]
  s['source_operation_ids']=[operation_ids.get(o,o) for o in s['source_operation_ids']]
  if l.get('calibration'):s['uncertainty']=sorted(set(s['uncertainty']+['Layout incorporates explicit human constraints; unresolved conflicts remain unknown']))
  comparable=lambda s:{k:v for k,v in s.items() if k not in {'segment_id','start_ms','end_ms'}}
  if segments and comparable(segments[-1])==comparable(s) and not any(o['type']=='REMOVE_SOURCE' and o['start_ms']==a for o in t['source_operations']):segments[-1]['end_ms']=b
  else:segments.append(s)
 for s in segments:s['segment_id']='canonical_state_1_1_'+digest(s)[:20]
 t['segments']=segments;t['version']=VERSION;t['provenance']['human_constraint_review_ids']=sorted({r['review_id'] for r in rows})
 t['provenance']['calibration_policy']='Reference-specific explicit corrections + sparse text ownership guard; no global timing offset'
 assert all(a['end_ms']==b['start_ms'] for a,b in zip(segments,segments[1:]))
 return t
