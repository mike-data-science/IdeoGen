"""Independent layout/provenance/role dimensions above immutable detector evidence."""
from collections import Counter
from copy import deepcopy
from statistics import median
import re
from ..video_intelligence.calibration import digest
from .text_tracks_v2 import union,duration,intersection,geometry

VERSION='canonical_editing_timeline_v1.0'
LAYOUTS={'FULL_SPEAKER':'FULL_FRAME','FULL_VISUAL':'FULL_FRAME','FRAMED':'FULL_FRAME','IMAGE_FULL':'FULL_FRAME',
 'SPLIT_HORIZONTAL':'TOP_BOTTOM_SPLIT','SPLIT_VERTICAL':'LEFT_RIGHT_SPLIT','PIP':'PICTURE_IN_PICTURE','MULTI_PANEL':'MULTI_PANEL'}
PROVENANCE={'SOURCE_NATIVE','SOURCE_REFRAMED','SOURCE_PLUS_INSERT','INSERTED_VIDEO','INSERTED_IMAGE','GENERATED_GRAPHIC','UNKNOWN_PROVENANCE'}
ROLES={'TALKING_HEAD','BROLL','REACTION','GAMEPLAY','SCREEN_RECORDING','IMAGE_REFERENCE','GRAPHIC','END_CARD','UNKNOWN_ROLE'}


def uid(kind,value):return kind+'_'+digest([VERSION,value])[:20]
def overlaps(a,b):return max(a['start_ms'],b['start_ms'])<min(a['end_ms'],b['end_ms'])
def refs(rows):return sorted({str(x) for r in rows for x in [r.get('event_id') or r.get('region_id') or digest(r),*r.get('evidence_refs',[])]})
def confidence(rows):return min([r['confidence'] for r in rows if r.get('confidence') is not None],default=None)


def complement(spans,a,b):
 out=[];at=a
 for r in union(spans):
  x,y=max(a,r['start_ms']),min(b,r['end_ms'])
  if y<=x:continue
  if at<x:out.append({'start_ms':at,'end_ms':x})
  at=max(at,y)
 if at<b:out.append({'start_ms':at,'end_ms':b})
 return out


def box_of(track):
 boxes=track.get('bbox_samples') or ([track['bbox']] if track.get('bbox') else [])
 return {k:median(b[k] for b in boxes) for k in ['x','y','width','height']} if boxes else None


def caption_affinity(a,b):
 x,y=box_of(a),box_of(b)
 if not x or not y:return False
 if abs(x['y']+x['height']/2-y['y']-y['height']/2)>.07 or abs(x['x']+x['width']/2-y['x']-y['width']/2)>.15:return False
 sa=a.get('relative_font_size_range') or [x['height']];sb=b.get('relative_font_size_range') or [y['height']]
 if max(median(sa),median(sb))/max(1e-6,min(median(sa),median(sb)))>1.6:return False
 for key in ['background','stroke','shadow','font_category']:
  va,vb=a.get(key),b.get(key)
  if va and vb and va!=vb:return False
 # MIXED OCR case is not a style identity; preserve disagreement in the aggregate.
 if a.get('capitalization')!=b.get('capitalization') and a.get('case_verified') and b.get('case_verified'):return False
 return True


def reconcile_captions(tracks,total,speech,embedded,*,raw=()):
 candidates=[deepcopy(t) for t in tracks if t.get('event_id') not in set(embedded)];groups=[];by_id={r.get('event_id'):r for r in raw}
 for t in sorted(candidates,key=lambda t:(-t.get('fragment_count',0),t['start_ms'],t.get('event_id',''))):
  group=next((g for g in groups if all(caption_affinity(t,p) for p in g)),None)
  if group is None:groups.append([t])
  else:group.append(t)
 output=[]
 for group in groups:
  observations=[];phrase_keys=set();evidence=refs(group)
  for t in group:
   children=[by_id[e] for e in t.get('evidence_refs',[]) if e in by_id]
   if not children:
    observations+=deepcopy(t.get('observed_intervals',t.get('active_intervals',[])));phrase_keys.update(('cached_track',t.get('event_id'),i) for i,_ in enumerate(t.get('observed_intervals',[])))
   for r in children:
    sparse=(r.get('evidence') or {}).get('sample_hits',r.get('sample_hits'))==1
    if r['end_ms']-r['start_ms']>4000 and (r.get('observation_origin')=='geometry_track' or sparse):
     times={r['start_ms'],*r.get('change_times_ms',[])}
     times.update(int(m.group(1)) for e in r.get('evidence_refs',[]) if (m:=re.fullmatch(r'frame:(\d+)',str(e))))
     observations += [{'start_ms':t,'end_ms':min(total,t+500,r['end_ms'])} for t in times if r['start_ms']<=t<r['end_ms']]
    else:
     observations.append({'start_ms':max(0,r['start_ms']),'end_ms':min(total,r['end_ms'])})
     phrase_keys.add((round(r['start_ms']/250),round(r['end_ms']/250)))
  observed=union(observations);bridges=[]
  for a,b in zip(observed,observed[1:]):
   gap={'start_ms':a['end_ms'],'end_ms':b['start_ms']};length=gap['end_ms']-gap['start_ms']
   if 0<length<=1500 and intersection([gap],speech)/length>=.8:bridges.append(gap)
  active=union(observed+bridges);start=min(t['start_ms'] for t in group);end=max(t['end_ms'] for t in group)
  unknown=complement(active,start,end)
  anchor=group[0];track={**deepcopy(anchor),'schema_version':'canonical_caption_style_track_v1','role':'CAPTION','start_ms':start,'end_ms':end,
   'child_track_ids':sorted(t['event_id'] for t in group),'observed_intervals':observed,'supported_intervals':bridges,'active_intervals':active,
   'gaps':[dict(r,state='SUPPORTED_BRIDGE') for r in bridges]+[dict(r,state='UNKNOWN') for r in unknown],
   'phrase_observations':len(phrase_keys),'fragment_count':len(phrase_keys),'bbox_samples':[b for t in group for b in t.get('bbox_samples',[])],
   'coverage':{'observed_ms':duration(observed),'supported_inferred_ms':duration(bridges),'inferred_ms':duration(bridges),'unknown_ms':duration(unknown),
    'scope_ms':end-start,'video_duration_ms':total,'observed_video_ratio':duration(observed)/total},
   'capitalization_distribution':dict(Counter(t.get('capitalization','UNKNOWN') for t in group)),
   'evidence_refs':evidence,'confidence':confidence(group),'uncertainty':['Caption system is reconciled; unknown gaps are not visible-caption claims']}
  track['event_id']=uid('canonical_caption',track);output.append(track)
 return sorted(output,key=lambda t:(t['start_ms'],t['event_id']))


def visual_identity(sample,*,verified):
 match=sample.get('visual_match',sample.get('source_match','UNKNOWN'));p='UNKNOWN_PROVENANCE';state='UNKNOWN'
 if verified:
  if match=='YES':p='SOURCE_REFRAMED' if sample.get('reframed') else 'SOURCE_NATIVE';state='SUPPORTED'
  elif match=='NO' and sample.get('comparable_visual',sample.get('comparison_verified',False)) and sample.get('audio_source_aligned'):
   p='INSERTED_IMAGE' if sample.get('static_image_verified') else 'INSERTED_VIDEO';state='SUPPORTED'
 return {'schema_version':'visual_identity_match_v1','candidate_region':sample.get('region_id') or sample.get('panel_id'),
  'start_ms':sample.get('start_ms'),'end_ms':sample.get('end_ms'),'source_frame_or_span':sample.get('source_span'),
  'similarity':sample.get('similarity'),'verification':state,'provenance_result':p,'source_match':match,
  'evidence_refs':sample.get('evidence_refs',[]),'method':'cached perceptual signature / local feature evidence; no global search'}


def audio_origin(row,verified):
 if not verified:return 'UNKNOWN_AUDIO_ORIGIN'
 if row.get('audio_origin') in {'SOURCE_AUDIO','SOURCE_NATIVE_AUDIO','SOURCE_AUDIO_NATIVE'}:return 'SOURCE_AUDIO_NATIVE'
 if row.get('source_event_absence_verified') and row.get('aligned_speech'):
  return 'EDITORIAL_MUSIC_ADDITION' if row.get('type') in {'MUSIC_BED','MUSIC_STING'} else 'EDITORIAL_SFX_ADDITION'
 return 'UNKNOWN_AUDIO_ORIGIN'


def layout_track(fused,context):
 total=fused['duration_ms'];rows=deepcopy(fused['layout_regions']);pieces=[]
 boundaries=sorted({0,total,*[max(0,min(total,t)) for r in rows for t in [r['start_ms'],r['end_ms']]]})
 for a,b in zip(boundaries,boundaries[1:]):
  active=[r for r in rows if r['start_ms']<=a and b<=r['end_ms']]
  def structural(r):return 3 if r.get('visual_kind')=='END_CARD' else 2 if len(r.get('panel_tracks',[]))>=2 else 1
  row=max(active,key=structural,default={});state='END_CARD' if row.get('visual_kind')=='END_CARD' else LAYOUTS.get(row.get('layout'),'UNKNOWN_LAYOUT')
  panels=row.get('panel_tracks',[])
  if state in {'TOP_BOTTOM_SPLIT','LEFT_RIGHT_SPLIT','MULTI_PANEL'} and len(panels)<2:state='UNKNOWN_LAYOUT'
  if state in {'TOP_BOTTOM_SPLIT','LEFT_RIGHT_SPLIT'} and context.get('samples'):
   support=[s for s in context['samples'] if row.get('start_ms',a)<=s['start_ms']<row.get('end_ms',b) and s.get('split_supported')]
   if len({s['start_ms'] for s in support})<2:state='UNKNOWN_LAYOUT'
  if state=='MULTI_PANEL' and not all(p.get('bbox') for p in panels):state='UNKNOWN_LAYOUT'
  if state=='PICTURE_IN_PICTURE' and not any(p.get('bbox') for p in panels):state='UNKNOWN_LAYOUT'
  if a<b:pieces.append({'start_ms':a,'end_ms':b,'layout_state':state,'panels':panels,'old_layout':row.get('layout'),
    'confidence':row.get('confidence'),'evidence_refs':refs(active),'child_region_ids':[r.get('region_id') for r in active if r.get('region_id')],
    'uncertainty':[] if state!='UNKNOWN_LAYOUT' else ['Cached observations do not establish panel structure']})
 # Short split dropout only with compatible pane geometry/identity support, not proximity alone.
 samples=context.get('samples',[])
 for i in range(1,len(pieces)-1):
  p,r,n=pieces[i-1:i+2];middle=[s for s in samples if r['start_ms']<=s['start_ms']<r['end_ms']]
  if (p['layout_state']==n['layout_state'] and p['layout_state'] in {'TOP_BOTTOM_SPLIT','LEFT_RIGHT_SPLIT'} and r['end_ms']-r['start_ms']<=1500
   and middle and all(s.get('stable_panel_visual_support') and s.get('independent_content') and not s.get('end_card') for s in middle)):
   r.update(layout_state=p['layout_state'],panels=p['panels'],uncertainty=['Short structural dropout bridged using independent persistent pane evidence'])
 merged=[]
 for row in pieces:
  if merged and merged[-1]['layout_state']==row['layout_state']:
   merged[-1]['end_ms']=row['end_ms'];merged[-1]['evidence_refs']=sorted(set(merged[-1]['evidence_refs']+row['evidence_refs']));merged[-1]['child_region_ids']+=row['child_region_ids']
   if merged[-1]['old_layout']!=row['old_layout']:merged[-1]['old_layout']='MIXED_OR_UNKNOWN'
   # Pane fingerprints may change across internal cuts; retain all pane evidence under one structure.
   for p in row['panels']:
    old=next((x for x in merged[-1]['panels'] if x.get('panel_id')==p.get('panel_id')),None)
    if old is None:merged[-1]['panels'].append(p)
    else:
     old.setdefault('evidence_refs',[]).extend(p.get('evidence_refs',[]))
     if old.get('source_match')!=p.get('source_match'):old['source_match']='UNKNOWN'
  else:merged.append(row)
 for row in merged:row['event_id']=uid('canonical_layout',row)
 return merged


def visual_regions(layout,*,verified,identities=()):
 state=layout['layout_state'];panels=layout.get('panels',[])
 if state in {'TOP_BOTTOM_SPLIT','LEFT_RIGHT_SPLIT','PICTURE_IN_PICTURE','MULTI_PANEL'}:
  output=[]
  for i,panel in enumerate(panels):
   horizontal=state=='TOP_BOTTOM_SPLIT';box=panel.get('bbox')
   if not box:
    box={'x':0 if horizontal else i/2,'y':i/2 if horizontal else 0,'width':1 if horizontal else .5,'height':.5 if horizontal else 1}
   identity=visual_identity(panel,verified=verified);role=panel.get('semantic_role','UNKNOWN_ROLE')
   if identity['provenance_result'] not in {'INSERTED_VIDEO','INSERTED_IMAGE'} and role=='BROLL':role='UNKNOWN_ROLE'
   output.append({'schema_version':'visual_region_v1','region_id':uid('visual_panel',[layout['event_id'],panel.get('panel_id',i)]),'panel_id':panel.get('panel_id',str(i)),
    'bbox':box,'bbox_basis':'CACHED' if panel.get('bbox') else 'STRUCTURAL_ESTIMATE; exact seam unknown',
    'provenance':identity['provenance_result'],'semantic_role':role if role in ROLES else 'UNKNOWN_ROLE','source_match':identity,
    'visual_identity':panel.get('visual_asset_ref'),'confidence':panel.get('confidence'),'evidence_refs':panel.get('evidence_refs',[])})
  return output
 identity=next((x for x in identities if x.get('verification')!='UNKNOWN'),'UNKNOWN')
 provenance=identity['provenance_result'] if isinstance(identity,dict) else 'UNKNOWN_PROVENANCE'
 return [{'schema_version':'visual_region_v1','region_id':uid('visual_canvas',[layout['event_id'],provenance]),'panel_id':'canvas',
  'bbox':{'x':0,'y':0,'width':1,'height':1},'bbox_basis':'CANVAS','provenance':'GENERATED_GRAPHIC' if state=='END_CARD' else provenance,
  'semantic_role':'END_CARD' if state=='END_CARD' else 'TALKING_HEAD' if layout.get('old_layout')=='FULL_SPEAKER' else 'UNKNOWN_ROLE',
  'source_match':identity if isinstance(identity,dict) else None,'visual_identity':None,'confidence':layout.get('confidence'),'evidence_refs':layout['evidence_refs']}]


def audio_tracks(music,sfx,verified):
 groups=[]
 for r in sorted(deepcopy(music),key=lambda r:(r['start_ms'],r['end_ms'])):
  same=groups and r.get('type')==groups[-1][0].get('type')=='MUSIC_BED' and r['start_ms']-max(g['end_ms'] for g in groups[-1])<=1500
  contradictory=r.get('music_change_verified') or r.get('silence_break_verified')
  if groups:
   fingerprints={g.get('audio_fingerprint') for g in groups[-1] if g.get('audio_fingerprint')}
   contradictory=contradictory or bool(fingerprints and r.get('audio_fingerprint') and r['audio_fingerprint'] not in fingerprints)
  if same and not contradictory:groups[-1].append(r)
  else:groups.append([r])
 beds=[]
 for group in groups:
  r=deepcopy(group[0]);r.update(schema_version='canonical_audio_track_v1',start_ms=min(g['start_ms'] for g in group),end_ms=max(g['end_ms'] for g in group),
   child_event_ids=[g.get('event_id') for g in group],evidence_refs=refs(group),audio_origin=audio_origin(group[0],verified),confidence=confidence(group))
  r['observed_intervals']=union([s for g in group for s in g.get('observed_intervals',[g])]);r['internal_gaps']=[gap for g in group for gap in g.get('internal_gaps',[])]+[dict(g,state='UNKNOWN') for g in complement(r['observed_intervals'],r['start_ms'],r['end_ms'])]
  r['event_id']=uid('canonical_audio',r);beds.append(r)
 sounds=[]
 for e in sfx:
  r=deepcopy(e);r['audio_origin']=audio_origin(r,verified);r['child_event_ids']=[e.get('event_id')];r['event_id']=uid('canonical_sound',r);sounds.append(r)
 return beds,sounds


def canonical_timeline(fused,*,context=None,result=None,stage=None):
 f=deepcopy(fused);context=context or {};stage=stage or {};total=f['duration_ms'];verified=bool(f['source_operations'].get('source_pair_verified'))
 layouts=layout_track(f,context);identities=[]
 for s in context.get('samples',[]):
  row=deepcopy(s);origin=next((o for o in f.get('visual_origin_map',[]) if o['start_ms']==s['start_ms']),{})
  op=next((o for o in f['source_operations']['operations'] if o['type']=='KEEP_SOURCE' and o['start_ms']<=s['start_ms']<o['end_ms']),{})
  independent=any(e.get('kind')=='audio_spectral_match' and e.get('mean_cosine',0)>=.95 for e in op.get('evidence',[])) and any('asr' in e.get('kind','') for e in op.get('evidence',[]))
  row['audio_source_aligned']=origin.get('source_audio_continues') is True or independent
  if s.get('cached_layout') in {'speaker_full','speaker_framed'} and row.get('visual_match')=='NO':row['comparable_visual']=False
  identities.append(visual_identity(row,verified=verified))
 replacements=[]
 for raw in f['editing_regions']:
  r=deepcopy(raw);matches=[x for x in identities if r['start_ms']<=x.get('start_ms',-1)<r['end_ms']]
  if matches and all(x['provenance_result'].startswith('SOURCE_') for x in matches):continue
  known_source=[x for x in matches if x['provenance_result'].startswith('SOURCE_')]
  inserted=[x for x in matches if x['provenance_result'] in {'INSERTED_VIDEO','INSERTED_IMAGE'}]
  disappeared=None;returned=None
  if inserted:
   first=min(x['start_ms'] for x in inserted)
   preceding=[x for x in known_source if x['start_ms']<first]
   if preceding:r['start_ms']=max(first,max(x.get('end_ms') or x['start_ms'] for x in preceding));disappeared=r['start_ms']
   returns=[x['start_ms'] for x in known_source if x['start_ms']>=first]
   if returns:r['end_ms']=min(returns);returned=r['end_ms']
   inserted=[x for x in inserted if r['start_ms']<=x['start_ms']<r['end_ms']]
  if r['end_ms']<=r['start_ms']:continue
  supported=bool(inserted and len(inserted)>=2 and r['end_ms']-r['start_ms']>=750)
  semantic=raw.get('semantic_role') or ('BROLL' if raw.get('semantic_relation') in {'literal','illustrative','product_demo','reaction'} else 'UNKNOWN_ROLE')
  r.update(schema_version='canonical_visual_replacement_v1',provenance=inserted[0]['provenance_result'] if supported else 'UNKNOWN_PROVENANCE',
   semantic_role=semantic if supported and semantic in ROLES else 'UNKNOWN_ROLE',classification='BROLL' if supported and semantic=='BROLL' else 'INSERTED_VISUAL_CANDIDATE',
   source_disappeared_ms=disappeared,source_returned_ms=returned,child_region_ids=[raw.get('region_id')],
   identity_match_ids=[uid('identity_match',x) for x in matches],uncertainty=raw.get('uncertainty',[])+['Supporting speech/change alone does not establish B-roll purpose or inserted origin'])
  r['region_id']=uid('canonical_replacement',r);replacements.append(r)
 # Internal cuts do not split a parent when cached origin evidence explicitly spans the join.
 merged=[]
 for r in sorted(replacements,key=lambda r:(r['start_ms'],r['end_ms'])):
  previous=merged[-1] if merged else None
  continuity=previous and any(x['start_ms']<=previous['end_ms'] and (x.get('end_ms') or x['start_ms'])>=r['start_ms'] and x['provenance_result'] in {'INSERTED_VIDEO','INSERTED_IMAGE'} for x in identities)
  if (continuity and r['start_ms']<=previous['end_ms']+500 and r['provenance']==previous['provenance'] and r['semantic_role']==previous['semantic_role'] and r.get('target_panel_id')==previous.get('target_panel_id')):
   previous['end_ms']=max(previous['end_ms'],r['end_ms']);previous['child_region_ids']+=r['child_region_ids']
   previous['internal_events']=previous.get('internal_events',[])+r.get('internal_events',[])
   previous['source_returned_ms']=r['source_returned_ms'];previous['region_id']=uid('canonical_replacement',previous)
  else:merged.append(r)
 replacements=merged
 for layout in layouts:
  for panel in visual_regions(layout,verified=verified):
   if panel['provenance'] not in {'INSERTED_VIDEO','INSERTED_IMAGE'}:continue
   r={'schema_version':'canonical_visual_replacement_v1','start_ms':layout['start_ms'],'end_ms':layout['end_ms'],
    'provenance':panel['provenance'],'semantic_role':panel['semantic_role'],'classification':'BROLL' if panel['semantic_role']=='BROLL' else 'INSERTED_VISUAL_CANDIDATE',
    'target_panel_id':panel['panel_id'],'bbox':panel['bbox'],'child_region_ids':[panel['region_id']],'internal_events':[],
    'source_disappeared_ms':None,'source_returned_ms':None,'evidence_refs':panel.get('evidence_refs',[]),'confidence':panel.get('confidence'),
    'uncertainty':['Panel origin and role are independent of its split layout']}
   r['region_id']=uid('canonical_replacement',r);replacements.append(r)
 # Embedded ownership is explicit when known; geometry-only corner tracks cannot silently become editor captions.
 embedded=[];caption_candidates=[];raw_text=(result or {}).get('text',{}).get('observations',[])
 for t in f['caption_tracks']:
  box=box_of(t);known=t.get('source_text_role') in {'LOWER_THIRD','TV_CHYRON','SOURCE_TEXT'} or t.get('visual_region_owner')
  lexical=[r.get('speech_lexical_overlap') for r in raw_text if r.get('event_id') in t.get('evidence_refs',[]) and r.get('speech_lexical_overlap') is not None]
  corner=box and abs(box['x']+box['width']/2-.5)>.2 and box['y']>.7
  if known or corner and not any(v>=.6 for v in lexical):
   e=deepcopy(t);e.update(role='EMBEDDED_SOURCE_TEXT' if known else 'TEXT_OWNERSHIP_UNKNOWN',caption_eligibility=False,
    uncertainty=['Text belongs to an observed visual region or corner object; editor-caption ownership is not established'])
   e['event_id']=uid('canonical_embedded_text',e);embedded.append(e)
  else:caption_candidates.append(t)
 captions=reconcile_captions(caption_candidates,total,f['speech_regions'],[],raw=raw_text)
 brands=[];text=[]
 for t in f['text_tracks']:
  if t['role']=='END_CARD_TEXT':continue
  if t['role'] in {'WATERMARK','LOGO_TEXT'}:
   prior=next((p for p in brands if geometry(box_of(p),box_of(t)) and geometry(box_of(p),box_of(t))[1]<.075),None)
   if prior:
    prior['start_ms']=min(prior['start_ms'],t['start_ms']);prior['end_ms']=max(prior['end_ms'],t['end_ms']);prior['evidence_refs']=sorted(set(prior['evidence_refs']+refs([t])));prior['child_track_ids'].append(t['event_id'])
   else:brands.append({**deepcopy(t),'schema_version':'canonical_brand_track_v1','child_track_ids':[t['event_id']],'evidence_refs':refs([t])})
  elif t['role']!='OTHER_TEXT' or t.get('fragment_count',0)>=3:text.append(deepcopy(t))
 for b in brands:b['event_id']=uid('canonical_brand',b)
 music,sounds=audio_tracks(f['music_regions'],stage.get('sound_events',f['sfx_events']),verified)
 motions=deepcopy(stage.get('motion_events',[])+stage.get('graphic_events',[])) if stage else [e for e in f['events'] if e['event_family']=='CAMERA_OR_EDITORIAL_MOTION']
 operations=[]
 for old in f['source_operations']['operations']:
  if old['type'] not in {'KEEP_SOURCE','REMOVE_SOURCE','MOVE_SOURCE'}:continue
  o=deepcopy(old);span=o.get('source_span') or {};o['original_operation_id']=old.get('event_id') or old.get('id');o['source_operation_type']=o['type']
  o['display_type']='SOURCE_REMOVAL' if o['type']=='REMOVE_SOURCE' else o['type'];o['edit_join_ms']=o['start_ms'] if o['type']=='REMOVE_SOURCE' else None
  o['removed_source_duration_ms']=span.get('end_ms',0)-span.get('start_ms',0) if span and o['type']=='REMOVE_SOURCE' else None
  o['visual_overrides']=[{'region_id':r['region_id'],'start_ms':max(o['start_ms'],r['start_ms']),'end_ms':min(o['end_ms'],r['end_ms']),'provenance':r['provenance'],'semantic_role':r['semantic_role']} for r in replacements if o['type']=='KEEP_SOURCE' and overlaps(o,r)]
  o['event_id']=uid('canonical_source_operation',o);operations.append(o)
 identity_runs=[]
 for match in sorted(identities,key=lambda m:m.get('start_ms') or 0):
  if match['verification']=='UNKNOWN':continue
  if identity_runs and identity_runs[-1]['provenance_result']==match['provenance_result'] and match['start_ms']<=identity_runs[-1]['end_ms']:
   identity_runs[-1]['end_ms']=max(identity_runs[-1]['end_ms'],match['end_ms'])
  else:identity_runs.append(deepcopy(match))
 identity_runs=[m for m in identity_runs if m['end_ms']-m['start_ms']>=750]
 identity_boundaries=[t for m in identity_runs for t in (m['start_ms'],m['end_ms']) if 0<=t<=total]
 boundaries=sorted({0,total,*identity_boundaries,*[t for r in layouts+replacements+operations for t in [r['start_ms'],r['end_ms']] if 0<=t<=total]})
 segments=[]
 for a,b in zip(boundaries,boundaries[1:]):
  if a==b:continue
  layout=next(l for l in layouts if l['start_ms']<=a<l['end_ms']);matches=[m for m in identity_runs if m['start_ms']<=a and b<=m['end_ms']]
  regions=visual_regions(layout,verified=verified,identities=matches);active_replacements=[r for r in replacements if r['start_ms']<=a<r['end_ms']]
  if len(regions)==1 and active_replacements:
   replacement=active_replacements[0];regions[0].update(provenance=replacement['provenance'],semantic_role=replacement['semantic_role'])
  segment={'schema_version':'canonical_editing_state_v1','start_ms':a,'end_ms':b,'layout_state':layout['layout_state'],'visual_regions':regions,
   'caption_track_ids':[c['event_id'] for c in captions if overlaps(c,{'start_ms':a,'end_ms':b})],
   'text_graphic_ids':[t['event_id'] for t in text+embedded if overlaps(t,{'start_ms':a,'end_ms':b})],
   'brand_ids':[t['event_id'] for t in brands if overlaps(t,{'start_ms':a,'end_ms':b})],
   'motion_event_ids':[t['event_id'] for t in motions if overlaps(t,{'start_ms':a,'end_ms':b})],
   'audio_event_ids':[t['event_id'] for t in music+sounds if overlaps(t,{'start_ms':a,'end_ms':b})],
   'source_operation_ids':[o['event_id'] for o in operations if o['type']!='REMOVE_SOURCE' and overlaps(o,{'start_ms':a,'end_ms':b})],
   'visual_replacement_ids':[r['region_id'] for r in active_replacements],'confidence':layout.get('confidence'),
   'uncertainty':layout['uncertainty']+(['Visual origin remains unknown'] if any(v['provenance']=='UNKNOWN_PROVENANCE' for v in regions) else []),'evidence_refs':layout['evidence_refs']}
  key=lambda s:{k:v for k,v in s.items() if k not in {'start_ms','end_ms','segment_id'}}
  if segments and key(segments[-1])==key(segment) and a not in {o['start_ms'] for o in operations if o['type']=='REMOVE_SOURCE'}:segments[-1]['end_ms']=b
  else:segments.append(segment)
 for s in segments:s['segment_id']=uid('canonical_state',s)
 assert segments and segments[0]['start_ms']==0 and segments[-1]['end_ms']==total and all(a['end_ms']==b['start_ms'] for a,b in zip(segments,segments[1:]))
 return {'schema_version':'canonical_editing_timeline_v1','version':VERSION,'reference_id':f['reference_id'],'duration_ms':total,'segments':segments,
  'layout_track':layouts,'caption_tracks':captions,'text_graphic_tracks':text,'brand_tracks':brands,'embedded_text_tracks':embedded,
  'visual_replacements':replacements,'visual_identity_matches':identities,'music_tracks':music,'sound_events':sounds,'motion_events':motions,
  'editorial_beats':deepcopy(stage.get('editorial_beats',[])),'source_operations':operations,'verified_source_pair':verified,'raw_input_sha256':digest(fused),
  'provenance':{'original_predictions_unchanged':True,'analysis_calls':0,'source_match_policy_unchanged':True,'old_reviews':'No migration or reinterpretation'}}


def review_predictions(timeline):
 groups={'Layout':[r for r in timeline['layout_track'] if r['layout_state']!='END_CARD'],
  'Caption/Text':timeline['caption_tracks']+timeline['brand_tracks']+timeline['text_graphic_tracks']+timeline['embedded_text_tracks']+[dict(r,role='END_CARD_TEXT') for r in timeline['layout_track'] if r['layout_state']=='END_CARD'],
  'B-roll':timeline['visual_replacements'],'Motion':timeline['motion_events'],'Music':timeline['music_tracks'],'SFX':timeline['sound_events'],
  'Editorial beats':timeline['editorial_beats'],'Source/Edit operations':timeline['source_operations']}
 associated={c['event_id'] for b in timeline['editorial_beats'] for c in b['visual_events']+b['audio_events']}
 output=[]
 for modality,rows in groups.items():
  for original in rows:
   if modality=='Motion' and original.get('event_id') in associated:continue
   if modality=='SFX' and any(e in associated for e in original.get('child_event_ids',[])):continue
   p=deepcopy(original)
   if modality=='Layout':p['visual_regions']=visual_regions(p,verified=timeline['verified_source_pair'])
   prefix='canonical_v1_1:' if p.get('calibration_version') else 'canonical_v1:'
   sha=digest(p);output.append({'observation_id':prefix+modality+':'+sha[:20],'prediction':p,'prediction_sha256':sha,'modality':modality,
    'prediction_confidence':p.get('confidence'),'label':p.get('classification') or p.get('display_type') or p.get('role') or p.get('layout_state') or p.get('type') or modality,
    'review_priority':10 if modality in {'B-roll','Source/Edit operations'} else 20 if modality in {'Motion','SFX','Editorial beats'} else 30 if modality=='Caption/Text' else 70})
 return output


def reference_timeline(registry,result,*,calibrated=False,reviews=None):
 """Read-only compilation. Expensive detectors and registry writes are never invoked here."""
 from ..video_intelligence.calibration import asset
 from .visual_identity_v2 import load_context
 from .temporal_coherence_v2 import fuse
 from .motion_sound_v1 import load_stage
 sha=result.get('provenance',{}).get('input_refs',{}).get('visual_grammar');grammar=asset(registry,{'sha256':sha}) if sha else {}
 context=load_context(registry.root,result);stage=load_stage(registry,result,visual_context_stage_key=context.get('stage_key'))
 fused=fuse(result,context=context,transform_pairs=grammar.get('transform_pairs',[]))
 t=canonical_timeline(fused,context=context,result=result,stage=stage)
 t['provenance'].update(frozen_result_sha256=digest(result),visual_context_stage_key=context.get('stage_key'),motion_sound_stage_key=stage.get('stage_key'))
 if calibrated:
  from .human_timeline_calibration_v1 import apply_calibration
  t=apply_calibration(t,registry.read('observation_reviews') if reviews is None else reviews,result.get('text',{}).get('observations',[]))
 return t
