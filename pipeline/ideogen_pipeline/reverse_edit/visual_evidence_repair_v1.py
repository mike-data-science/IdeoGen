"""Bounded label-blind visual repair; cached evidence plus sparse installed OCR only."""
from copy import deepcopy
from collections import Counter
from statistics import median
from pathlib import Path
from functools import lru_cache
import json,time,hashlib,re
import cv2
import numpy as np
from .visual_identity_v2 import frames_at,panel_metrics,hash_distance
from .visual_alignment import describe_frame,match_features
from .media_fingerprint import perceptual,persist_knowledge
from .visual_grammar import text_geometry
from .text_tracks_v2 import union,intersection,duration
from .canonical_editing_timeline_v1 import complement,overlaps,box_of as box_of_track
from ..video_intelligence.calibration import digest,asset
from ..video_intelligence.automated.integrity import atomic_json

VERSION='visual_evidence_repair_candidate_v1.0'
FUSION_VERSION='visual_repair_fusion_v1.1'
CONFIG={'max_reference_frames':128,'max_source_frames':96,'source_reference_samples':32,'base_step_ms':2000,
 'boundary_radius_ms':1000,'refinement_step_ms':250,'split_edge_coverage':.72,'split_min_samples':3,'split_min_span_ms':750,
 'caption_gap_ms':1500,'max_layout_hold_ms':2000,'max_provenance_hold_ms':1500,'decode_width':320,'max_missing_ocr_frames':8}


@lru_cache(maxsize=1)
def ocr_identity():
 import importlib.util
 spec=importlib.util.find_spec('rapidocr_onnxruntime')
 if spec is None:return {}
 return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(spec.origin).parent.rglob('*.onnx'))}


@lru_cache(maxsize=1)
def ocr_engine():
 from rapidocr_onnxruntime import RapidOCR
 return RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1,det_use_cuda=False,rec_use_cuda=False,cls_use_cuda=False)


def repair_missing_ocr(frames,raw_text,transcript):
 if sum((r.get('speech_lexical_overlap') or 0)>=.6 for r in raw_text)>=5:return [],{'calls':0,'reason':'Compatible cached lexical OCR reused'}
 if not ocr_identity() or not transcript.get('segments'):return [],{'calls':0,'reason':'Local OCR model or cached transcript unavailable'}
 times=sorted(frames);times=[times[round(i*(len(times)-1)/max(1,min(len(times),CONFIG['max_missing_ocr_frames'])-1))] for i in range(min(len(times),CONFIG['max_missing_ocr_frames']))] if times else []
 result=[];started=time.perf_counter();stop={'the','and','that','this','you','your','are','was','with','for','its'}
 tokens=lambda text:{w for w in re.findall(r"[\w']+",str(text).lower()) if len(w)>=3 and w not in stop}
 for t in times:
  frame=frames[t];h,w=frame.shape[:2];found,_=ocr_engine()(frame,use_cls=False)
  spoken=tokens(' '.join(str(s.get('text','')) for s in transcript['segments'] if float(s.get('start',0))*1000<=t+2000 and float(s.get('end',0))*1000>=t-2000))
  for polygon,text,conf in found or []:
   p=np.asarray(polygon);x,y=p.min(axis=0);right,bottom=p.max(axis=0);words=tokens(text);common=words&spoken;overlap=len(common)/max(1,len(words))
   row={'start_ms':t,'end_ms':t+500,'text':text,'bbox':{'x':float(x/w),'y':float(y/h),'width':float((right-x)/w),'height':float((bottom-y)/h)},
    'role':'CAPTIONS' if len(common)>=2 and overlap>=.6 else 'OTHER_TEXT','speech_lexical_overlap':overlap if len(common)>=2 else 0,
    'confidence':float(conf),'line_count':1,'evidence_refs':[f'repair_frame:{t}','existing:RapidOCR_local_bundled_weights'],'observation_origin':'bounded_missing_ocr'}
   row['event_id']='repair_ocr_'+digest(row)[:20];result.append(row)
 return result,{'calls':len(times),'runtime_ms':(time.perf_counter()-started)*1000,'model_hashes':ocr_identity(),'reason':'Missing lexical evidence only; no full-video OCR'}


def sample_times(base):
 total=base['duration_ms'];coarse=set(range(0,total,CONFIG['base_step_ms']));boundaries={r[t] for key in ('layout_track','visual_replacements') for r in base[key] for t in ('start_ms','end_ms')}
 extra=sorted({max(0,min(total-1,round((b+d)/250)*250)) for b in boundaries for d in range(-1000,1001,250)}-coarse)
 remaining=max(0,CONFIG['max_reference_frames']-len(coarse))
 if len(extra)>remaining:extra=[extra[round(i*(len(extra)-1)/max(1,remaining-1))] for i in range(remaining)]
 result=sorted(coarse|set(extra))
 if len(result)>CONFIG['max_reference_frames']:result=[result[round(i*(len(result)-1)/(CONFIG['max_reference_frames']-1))] for i in range(CONFIG['max_reference_frames'])]
 return sorted(set(result))


def layout_estimate(samples,total):
 rows=deepcopy(sorted(samples,key=lambda s:s['start_ms']))
 if not rows:return [{'start_ms':0,'end_ms':total,'layout_state':'UNKNOWN_LAYOUT','presentation_state':'UNKNOWN','supporting_frame_times':[],'confidence':None,'seam_geometry':None,'uncertainty':['No sampled frame evidence'],'evidence_refs':[],'event_id':'unknown_layout'}]
 for row in rows:
  near=[s for s in rows if abs(s['start_ms']-row['start_ms'])<=1250 and s.get('geometry_supported') and s.get('edge_coverage',0)>=CONFIG['split_edge_coverage']
   and s.get('orientation')==row.get('orientation') and abs(s.get('seam',0)-row.get('seam',0))<=.025 and min(s.get('panel_texture') or [0])>=8 and not s.get('end_card')]
  supported=(row.get('geometry_supported') and row.get('edge_coverage',0)>=CONFIG['split_edge_coverage'] and row.get('independent_content')
   and len(near)>=CONFIG['split_min_samples'] and max(s['start_ms'] for s in near)-min(s['start_ms'] for s in near)>=CONFIG['split_min_span_ms'] and not row.get('end_card'))
  row['state']='TOP_BOTTOM_SPLIT' if supported and row['orientation']=='HORIZONTAL' else 'LEFT_RIGHT_SPLIT' if supported else 'END_CARD' if row.get('end_card') else 'UNKNOWN_LAYOUT' if row.get('geometry_supported') else 'FULL_FRAME'
  row['presentation_state']='SPEAKER_FULL' if not supported and row.get('face_count',0) and row.get('source_match')=='SOURCE_MATCH' else 'UNKNOWN'
 for i,row in enumerate(rows):
  if 'SPLIT' in row['state']:continue
  near=[s for s in rows if abs(s['start_ms']-row['start_ms'])<=2500 and s['state']=='FULL_FRAME']
  if i and i+1<len(rows) and rows[i-1]['state']==rows[i+1]['state']=='FULL_FRAME' and len(near)>=3 and rows[i+1]['start_ms']-rows[i-1]['start_ms']<=1500:
   row['state']='FULL_FRAME';row['ambiguity']='Isolated seam rejected inside independently supported full-frame structure'
  elif i and i+1<len(rows) and rows[i-1]['state']==rows[i+1]['state'] and 'SPLIT' in rows[i-1]['state'] and rows[i+1]['start_ms']-rows[i-1]['start_ms']<=1000:
   p,n=rows[i-1],rows[i+1]
   if row.get('orientation')==p.get('orientation')==n.get('orientation') and abs(p.get('seam',0)-n.get('seam',0))<=.025 and all(len(s.get('panel_hashes',[]))==2 for s in (p,row,n)) and any(hash_distance(p['panel_hashes'][j],row['panel_hashes'][j])<=10 and hash_distance(row['panel_hashes'][j],n['panel_hashes'][j])<=10 for j in (0,1)):
    row['state']=p['state'];row['ambiguity']='One pane persists across a briefly weak seam/internal cut'
  if row['state']=='UNKNOWN_LAYOUT' and i and 'SPLIT' in rows[i-1]['state'] and not row.get('end_card'):
   p=rows[i-1]
   if row.get('geometry_supported') and row.get('independent_content') and row['start_ms']-p['start_ms']<=750 and row.get('orientation')==p.get('orientation') and abs(row.get('seam',0)-p.get('seam',0))<=.025 and all(len(s.get('panel_hashes',[]))==2 for s in (p,row)) and any(hash_distance(p['panel_hashes'][j],row['panel_hashes'][j])<=10 for j in (0,1)):
    row['state']=p['state'];row['ambiguity']='Established split continues with stable seam and one persistent pane'
 regions=[]
 for i,row in enumerate(rows):
  end=min(total,rows[i+1]['start_ms'] if i+1<len(rows) else total,row['start_ms']+CONFIG['max_layout_hold_ms'])
  candidate={'start_ms':row['start_ms'],'end_ms':end,'layout_state':row['state'],'presentation_state':row['presentation_state'],
   'supporting_frame_times':[row['start_ms']],'seam_geometry':{'orientation':row.get('orientation'),'position':row.get('seam')} if 'SPLIT' in row['state'] else None,
   'confidence':None,'uncertainty':['Sparse structural estimate, not human-confirmed; full frame does not assert source provenance'], 'evidence_refs':row.get('evidence_refs',[])}
  if regions and regions[-1]['layout_state']==candidate['layout_state'] and regions[-1]['end_ms']==candidate['start_ms']:
   regions[-1]['end_ms']=end;regions[-1]['supporting_frame_times']+=candidate['supporting_frame_times'];regions[-1]['evidence_refs']+=candidate['evidence_refs']
  else:regions.append(candidate)
  if i+1<len(rows) and end<rows[i+1]['start_ms']:regions.append({**deepcopy(candidate),'start_ms':end,'end_ms':rows[i+1]['start_ms'],'layout_state':'UNKNOWN_LAYOUT','supporting_frame_times':[]})
 if regions[0]['start_ms']>0:regions.insert(0,{**deepcopy(regions[0]),'start_ms':0,'end_ms':regions[0]['start_ms'],'layout_state':'UNKNOWN_LAYOUT','supporting_frame_times':[]})
 if regions[-1]['end_ms']<total:regions.append({**deepcopy(regions[-1]),'start_ms':regions[-1]['end_ms'],'end_ms':total,'layout_state':'UNKNOWN_LAYOUT','supporting_frame_times':[]})
 # A split boundary uses its first/last supported sample, never an inherited coarse envelope.
 for r in regions:r['event_id']='repair_layout_'+digest(r)[:20]
 return regions


def regional_match(region,source_frames,source_time,*,trusted_anchor=False):
 rf=describe_frame(region);ph=perceptual(region);options=[]
 for t,frame,features in source_frames:
  if abs(t-source_time)>750:continue
  fit=match_features(rf,features);dist=hash_distance(ph['phash'],perceptual(frame)['phash'])
  strong=fit and fit['inliers']>=24 and fit['inlier_fraction']>=.7 and min(fit['spatial_span_px'])>=90 and max(fit['spatial_span_px'])>=150
  options.append((bool(strong),fit['inliers'] if fit else 0,t,fit,dist))
 if not options:return {'classification':'UNKNOWN','source_timestamp_ms':None,'similarity':None,'confidence':None,'reason':'No aligned local source sample'}
 best=max(options,key=lambda x:(x[0],x[1],-abs(x[2]-source_time)));matched=best[0]
 non_source=not matched and trusted_anchor and len(options)>=2 and len(rf.points)>=60 and all(o[4]>=22 for o in options)
 return {'classification':'SOURCE_MATCH' if matched else 'NON_SOURCE_VISUAL' if non_source else 'UNKNOWN','source_timestamp_ms':best[2] if matched else None,
  'similarity':round(1-best[4]/63,4),'confidence':None,'feature_fit':best[3],
  'reason':'Broad ORB/RANSAC crop match' if matched else 'Independent temporal anchor and multiple textured local mismatches' if non_source else 'Absence of feature match is inconclusive'}


def caption_tracks(samples,raw_text,speech,total,brands=()):
 # Existing lexical OCR observations anchor ownership; geometry supplies no invented words.
 anchors=[r for r in raw_text if r.get('role') in {'CAPTION','CAPTIONS'} and (r.get('speech_lexical_overlap') or 0)>=.6 and r.get('bbox')]
 lanes=[]
 def add(obs):
  b=obs['bbox'];cy=b['y']+b['height']/2
  lane=next((l for l in lanes if abs(l['center_y']-cy)<=.075 and max(l['glyph_height'],b['height'])/max(.001,min(l['glyph_height'],b['height']))<=2),None)
  if lane is None:lanes.append({'center_y':cy,'glyph_height':b['height'],'observations':[obs]})
  else:lane['observations'].append(obs)
 for a in anchors:
  if a.get('source_text_role') or a.get('visual_region_owner'):continue
  end=min(a['end_ms'],a['start_ms']+500) if a['end_ms']-a['start_ms']>4000 else a['end_ms']
  add({'start_ms':a['start_ms'],'end_ms':end,'bbox':a['bbox'],'signature':a.get('text') or a.get('event_id'),'evidence_refs':a.get('evidence_refs',[]),'text':a.get('text')})
 for sample in samples:
  for g in sample.get('glyphs',[]):
   b=g['bbox'];cx=b['x']+b['width']/2;cy=b['y']+b['height']/2
   if any((bb:=box_of_track(brand)) and bb['x']<=cx<=bb['x']+bb['width'] and bb['y']<=cy<=bb['y']+bb['height'] for brand in brands if brand['start_ms']<=sample['start_ms']<brand['end_ms']):continue
   if b['width']<.15 or b['height']>.16 or not .12<cx<.88 or not .22<cy<.9:continue
   obs={'start_ms':sample['start_ms'],'end_ms':min(total,sample['start_ms']+500),'bbox':b,'signature':g.get('signature'),'evidence_refs':sample['evidence_refs']}
   add(obs)
 output=[]
 for lane in lanes:
  obs=lane['observations'];times=sorted({r['start_ms'] for r in obs});changes=len({r['signature'] for r in obs if r.get('signature')})
  lexical=[a for a in anchors if abs(a['bbox']['y']+a['bbox']['height']/2-lane['center_y'])<=.075]
  if len(times)<3 or changes<3:continue
  observed=union(obs);bridges=[]
  for a,b in zip(observed,observed[1:]):
   gap={'start_ms':a['end_ms'],'end_ms':b['start_ms']};n=gap['end_ms']-gap['start_ms']
   if 0<n<=CONFIG['caption_gap_ms'] and intersection([gap],speech)/n>=.8:bridges.append(gap)
  a,b=times[0],max(o['end_ms'] for o in obs);active=union(observed+bridges);unknown=complement(active,a,b)
  y=median(r['bbox']['y']+r['bbox']['height']/2 for r in obs);zone='center' if y<.65 else 'lower_middle' if y<.85 else 'bottom'
  lexical_texts={re.sub(r'\W+','',str(a.get('text') or '').lower()) for a in lexical if a.get('text')}
  track={'schema_version':'repair_caption_track_v1','start_ms':a,'end_ms':b,'role':'CAPTION' if len(lexical_texts)>=2 else 'CAPTION_CANDIDATE','zone':zone,
   'placement_distribution':dict(Counter('center' if o['bbox']['y']+o['bbox']['height']/2<.65 else 'lower_middle' if o['bbox']['y']+o['bbox']['height']/2<.85 else 'bottom' for o in obs)),
   'bbox_samples':[o['bbox'] for o in obs],'observed_intervals':observed,'supported_intervals':bridges,'active_intervals':active,'gaps':[dict(g,state='UNKNOWN') for g in unknown],
   'coverage':{'observed_ms':duration(observed),'supported_inferred_ms':duration(bridges),'unknown_ms':duration(unknown),'scope_ms':b-a},
   'lexical_anchor_count':len(lexical),'lexical_anchor_ids':sorted({a.get('event_id') or digest(a) for a in lexical}),'style_stability':'SUPPORTED' if len(times)>=5 else 'UNKNOWN','relative_font_size':median(o['bbox']['height'] for o in obs),
   'primary_color':None,'highlight_color':None,'confidence':None,'evidence_refs':sorted({e for o in obs for e in o['evidence_refs']}),
   'uncertainty':['Changing glyph geometry is not transcription; unanchored lanes remain candidates; persistent branding/lower-thirds are excluded from semantic promotion']}
  track['event_id']='repair_caption_'+digest(track)[:20];output.append(track)
 merged=[]
 for track in output:
  # Glyph lines and a phrase box may describe the very same lexical anchors.
  same=next((p for p in merged if p['role']==track['role']=='CAPTION' and p['zone']==track['zone'] and len(set(p['lexical_anchor_ids'])&set(track['lexical_anchor_ids']))/max(1,len(set(p['lexical_anchor_ids'])|set(track['lexical_anchor_ids'])))>=.6),None)
  if same is None:merged.append(track);continue
  same['start_ms']=min(same['start_ms'],track['start_ms']);same['end_ms']=max(same['end_ms'],track['end_ms'])
  for key in ('observed_intervals','supported_intervals'):same[key]=union(same[key]+track[key])
  same['active_intervals']=union(same['observed_intervals']+same['supported_intervals']);unknown=complement(same['active_intervals'],same['start_ms'],same['end_ms'])
  same['gaps']=[dict(g,state='UNKNOWN') for g in unknown];same['bbox_samples']+=track['bbox_samples'];same['evidence_refs']=sorted(set(same['evidence_refs']+track['evidence_refs']))
  same['lexical_anchor_ids']=sorted(set(same['lexical_anchor_ids']+track['lexical_anchor_ids']));same['lexical_anchor_count']=len(same['lexical_anchor_ids'])
  same['placement_distribution']=dict(Counter(same['placement_distribution'])+Counter(track['placement_distribution']))
  same['coverage']={'observed_ms':duration(same['observed_intervals']),'supported_inferred_ms':duration(same['active_intervals'])-duration(same['observed_intervals']),'unknown_ms':duration(unknown),'scope_ms':same['end_ms']-same['start_ms']}
  same['event_id']='repair_caption_'+digest({k:v for k,v in same.items() if k!='event_id'})[:20]
 return merged


def provenance_tracks(samples,total):
 tracks=[]
 for panel_id in sorted({p['panel_id'] for s in samples for p in s.get('regional_matches',[])}):
  series=[]
  for s in samples:
   m=next((p for p in s.get('regional_matches',[]) if p['panel_id']==panel_id),None)
   if not m:continue
   state='SOURCE_NATIVE_VISUAL' if m['classification']=='SOURCE_MATCH' else 'INSERTED_VISUAL_CANDIDATE' if m['classification']=='NON_SOURCE_VISUAL' else 'UNKNOWN'
   row={'start_ms':s['start_ms'],'end_ms':min(total,s['start_ms']+500),'panel_id':panel_id,'bbox':m['bbox'],'state':state,'regional_evidence':[m],'confidence':None}
   if series and series[-1]['state']==state and 0<=row['start_ms']-series[-1]['end_ms']<=CONFIG['max_provenance_hold_ms']:
    series[-1]['end_ms']=row['end_ms'];series[-1]['regional_evidence']+=row['regional_evidence']
   else:series.append(row)
  # Bridge only a bounded unknown interval between two positively inserted samples; never source return.
  for i in range(1,len(series)-1):
   a,g,b=series[i-1:i+2]
   if a['state']==b['state']=='INSERTED_VISUAL_CANDIDATE' and g['state']=='UNKNOWN' and b['start_ms']-a['end_ms']<=500:
    g['state']='INSERTED_VISUAL_CANDIDATE';g['uncertainty']=['Short unknown gap bounded by independent inserted evidence']
  merged=[]
  for row in series:
   if merged and row['state']==merged[-1]['state'] and row['start_ms']<=merged[-1]['end_ms']:
    merged[-1]['end_ms']=max(merged[-1]['end_ms'],row['end_ms']);merged[-1]['regional_evidence']+=row['regional_evidence']
   else:merged.append(row)
  for row in merged:row['event_id']='repair_provenance_'+digest(row)[:20]
  tracks+=merged
 return tracks


def build_evidence(assets,baseline,result,base):
 started=time.perf_counter();media=baseline['media'];binding=result['dna'].get('provenance',{}).get('source_media_binding') or {};inputs=result.get('provenance',{}).get('input_refs',{})
 match=asset(assets.registry,{'sha256':inputs['source_match']}) if inputs.get('source_match') else {}
 source=next((s for s in assets.registry.read('sources') if s['source_id']==(binding.get('source_id') or match.get('source_id'))),None)
 source_ref=source.get('media') if source else {'sha256':binding['source_sha256']} if binding.get('source_sha256') else None
 if binding.get('source_sha256') and source_ref and source_ref['sha256']!=binding['source_sha256']:source_ref={'sha256':binding['source_sha256']}
 alignment=asset(assets.registry,{'sha256':inputs['reverse_alignment']}).get('alignment',[]) if inputs.get('reverse_alignment') else []
 code_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
 key=digest([VERSION,code_sha,CONFIG,ocr_identity(),media['sha256'],(source_ref or {}).get('sha256'),digest(result),digest(alignment)])
 index=assets.registry.root/'analysis_work/visual_evidence_repair_v1'/f'{key}.json'
 if index.exists():
  value=assets.read(json.loads(index.read_text()));return value,{'cache_hit':True,'wall_ms':(time.perf_counter()-started)*1000,'reference_frames':0,'source_frames':0,'stage_key':key}
 # Raw extractor VERSION is unchanged: reuse immutable raw observations when only fusion changes.
 # Bump VERSION for changes to decoding, OCR, source matching, or frame-feature extraction.
 wanted=sample_times(base)
 for record in reversed(assets.registry.read('media_knowledge')):
  if record['kind']!='fingerprint' or record['version']!=VERSION or record['media_hash']!=media['sha256'] or record['input_sha256']!=digest(result):continue
  prior=assets.read(record['artifact'])
  if 'ocr_runtime' not in prior or prior['sampling']['requested_reference_frames']!=len(wanted) or not all(r['start_ms'] in wanted for r in prior['samples']):continue
  if prior['ocr_runtime']['calls'] and prior['ocr_runtime'].get('model_hashes')!=ocr_identity():continue
  source_hashes={m['source_media_sha256'] for s in prior['samples'] for m in s.get('regional_matches',[])}
  if source_hashes and source_hashes!={(source_ref or {}).get('sha256')}:continue
  if not source_hashes and alignment and source_ref and (assets.registry.root/'objects'/source_ref['sha256'][:2]/source_ref['sha256']).exists():continue
  value=deepcopy(prior);value.update(stage_key=key,projection_version=FUSION_VERSION,raw_feature_source_stage_key=prior['stage_key'],projection_implementation_sha256=code_sha)
  value['layout_track']=layout_estimate(value['samples'],result['duration_ms'])
  value['caption_tracks']=caption_tracks(value['samples'],result['text']['observations']+value.get('new_ocr_observations',[]),result['timeline']['tracks'].get('speech',[]),result['duration_ms'],base['brand_tracks'])
  value['visual_provenance_track']=provenance_tracks(value['samples'],result['duration_ms'])
  ref=persist_knowledge(assets,media_hash=media['sha256'],kind='fingerprint',version=VERSION,value=value,input_sha256=digest(result));atomic_json(index,ref)
  return value,{'cache_hit':True,'cache_scope':'compatible raw features reused; fusion rebuilt','wall_ms':(time.perf_counter()-started)*1000,'reference_frames':0,'source_frames':0,'stage_key':key}
 times=sample_times(base);frames={t:f.copy() for t,f in frames_at(assets.path(media),times)};rows=[]
 for t,f in frames.items():
  p=panel_metrics(f);cached=next((l for l in result['timeline']['tracks'].get('layout',[]) if l['start_ms']<=t<l['end_ms']),{})
  rows.append({'start_ms':t,'end_ms':min(result['duration_ms'],t+500),**p,'face_count':cached.get('dominant_face_count') or 0,
   'glyphs':text_geometry(f,{'x':0,'y':0,'width':1,'height':1}),'full_hash':perceptual(f)['phash'],
   'evidence_refs':[f'repair_frame:{t}',f'media:sha256:{media["sha256"]}']})
 # Source search is restricted to local cached ASR/audio anchors, including probable candidates without promotion.
 eligible=[]
 for row in rows:
  anchor=next((a for a in alignment if a.get('decision') in {'KEEP','MOVE'} and a.get('source_start_ms') is not None and a['final_start_ms']<=row['start_ms']<a['final_end_ms']),None)
  if anchor:
   pos=round(anchor['source_start_ms']+(row['start_ms']-anchor['final_start_ms'])*(anchor['source_end_ms']-anchor['source_start_ms'])/max(1,anchor['final_end_ms']-anchor['final_start_ms']))
   eligible.append((row,pos,anchor))
 if len(eligible)>CONFIG['source_reference_samples']:eligible=[eligible[round(i*(len(eligible)-1)/(CONFIG['source_reference_samples']-1))] for i in range(CONFIG['source_reference_samples'])]
 source_times=sorted({max(0,p+d) for _,p,_ in eligible for d in (-500,0,500)})[:CONFIG['max_source_frames']]
 source_frames=[]
 if source_ref and source_times:
  path=assets.registry.root/'objects'/source_ref['sha256'][:2]/source_ref['sha256']
  if path.exists() and path.stat().st_size:
   for t,f in frames_at(path,source_times):source_frames.append((t,f.copy(),describe_frame(f,t)))
 for row,pos,anchor in eligible:
  if not source_frames:break
  frame=frames[row['start_ms']];h,w=frame.shape[:2];crops=[('canvas',{'x':0,'y':0,'width':1,'height':1},frame)]
  if row.get('geometry_supported'):
   k=round(row['seam']*(h if row['orientation']=='HORIZONTAL' else w));horizontal=row['orientation']=='HORIZONTAL'
   if horizontal:crops += [('top',{'x':0,'y':0,'width':1,'height':k/h},frame[:k]),('bottom',{'x':0,'y':k/h,'width':1,'height':1-k/h},frame[k:])]
   else:crops += [('left',{'x':0,'y':0,'width':k/w,'height':1},frame[:,:k]),('right',{'x':k/w,'y':0,'width':1-k/w,'height':1},frame[:,k:])]
  proof=anchor.get('evidence',[]);trusted=any(e.get('kind')=='audio_spectral_match' and e.get('mean_cosine',0)>=.95 for e in proof) and any('asr' in e.get('kind','') for e in proof)
  row['regional_matches']=[{'panel_id':name,'bbox':box,**regional_match(crop,source_frames,pos,trusted_anchor=trusted),
   'source_id':(source or {}).get('source_id') or binding.get('source_id'),'source_media_sha256':source_ref['sha256'],
   'aligned_source_ms':pos,'timing_uncertainty_ms':250,'anchor_id':anchor.get('id'),'evidence_refs':row['evidence_refs']+['cached:reverse_alignment']} for name,box,crop in crops]
  row['source_match']=row['regional_matches'][0]['classification']
 speech=result['timeline']['tracks'].get('speech',[])
 transcript=asset(assets.registry,{'sha256':inputs['transcript']}) if inputs.get('transcript') else {}
 new_ocr,ocr_runtime=repair_missing_ocr(frames,result['text']['observations'],transcript)
 raw_text=result['text']['observations']+new_ocr
 value={'schema_version':'visual_evidence_repair_v1','version':VERSION,'stage_key':key,'reference_id':result['reference_id'],'duration_ms':result['duration_ms'],
  'implementation_sha256':code_sha,'projection_version':FUSION_VERSION,'samples':rows,'layout_track':layout_estimate(rows,result['duration_ms']),'caption_tracks':caption_tracks(rows,raw_text,speech,result['duration_ms'],base['brand_tracks']),
  'visual_provenance_track':provenance_tracks(rows,result['duration_ms']),'sampling':{'requested_reference_frames':len(times),'reference_frames':len(frames),'source_frames':len(source_frames),'boundary_radius_ms':1000,'refinement_resolution_ms':250},
  'new_ocr_observations':new_ocr,'ocr_runtime':ocr_runtime,'no_review_input':True,'source_match_verdict_unchanged':True,'asr_calls':0,'llm_calls':0,'expensive_vision_model_calls':0,'ocr_calls':ocr_runtime['calls']}
 ref=persist_knowledge(assets,media_hash=media['sha256'],kind='fingerprint',version=VERSION,value=value,input_sha256=digest(result));atomic_json(index,ref)
 return value,{'cache_hit':False,'wall_ms':(time.perf_counter()-started)*1000,'reference_frames':len(frames),'source_frames':len(source_frames),'stage_key':key,'bytes':assets.path(ref).stat().st_size}


def candidate_projection(base,evidence):
 """Experimental projection only. Original source operations and nonvisual evidence are untouched."""
 t=deepcopy(base);t['version']='canonical_editing_timeline_v1.2_candidate';t['layout_track']=deepcopy(evidence['layout_track']);t['visual_provenance_track']=deepcopy(evidence['visual_provenance_track'])
 t['caption_tracks']=deepcopy(evidence['caption_tracks']);t['text_graphics_track_ids']=[r['event_id'] for r in t['text_graphic_tracks']+t['brand_tracks']+t['embedded_text_tracks']]
 t['motion_track_ids']=[r['event_id'] for r in t['motion_events']];t['audio_track_ids']=[r['event_id'] for r in t['music_tracks']+t['sound_events']]
 pieces=[];bounds=sorted({0,t['duration_ms'],*[v for r in base['segments']+t['layout_track']+t['visual_provenance_track'] for v in (r['start_ms'],r['end_ms']) if 0<=v<=t['duration_ms']]})
 for a,b in zip(bounds,bounds[1:]):
  original=next(r for r in base['segments'] if r['start_ms']<=a<r['end_ms']);s=deepcopy(original);l=next(r for r in t['layout_track'] if r['start_ms']<=a<r['end_ms']);s.update(start_ms=a,end_ms=b,layout_state=l['layout_state'])
  matches=[r for r in t['visual_provenance_track'] if r['start_ms']<=a and b<=r['end_ms']]
  panels=[r for r in matches if r['panel_id']!='canvas'] if 'SPLIT' in l['layout_state'] else [r for r in matches if r['panel_id']=='canvas']
  s['visual_regions']=[{'region_id':r['event_id'],'bbox':r['bbox'],'provenance':r['state'],'semantic_role':'UNKNOWN_ROLE','source_match':r['regional_evidence'][0]} for r in panels]
  if not s['visual_regions']:s['visual_regions']=[{'region_id':'unknown_canvas','bbox':{'x':0,'y':0,'width':1,'height':1},'provenance':'UNKNOWN_PROVENANCE','semantic_role':'UNKNOWN_ROLE','source_match':None}]
  s['caption_track_ids']=[r['event_id'] for r in t['caption_tracks'] if overlaps(r,s)];s['uncertainty']=['Candidate evidence only; not human-approved or promoted'];s['segment_id']='repair_state_'+digest(s)[:20];pieces.append(s)
 t['segments']=pieces;t['candidate_evidence_stage_key']=evidence['stage_key'];t['provenance']['review_labels_used']=False
 assert all(a['end_ms']==b['start_ms'] for a,b in zip(pieces,pieces[1:]))
 assert t['source_operations']==base['source_operations']
 return t


def changed_review_items(base,candidate,confirmed_event_ids=()):
 """Semantic review questions, never one item per sampled fingerprint or OCR word."""
 rows=[];confirmed=set(confirmed_event_ids)
 def emit(modality,old,new,a,b,reason):
  p={'modality':modality,'start_ms':a,'end_ms':b,'old_interpretation':old,'new_interpretation':new,
   'reason':reason,'confidence':None,'prior_human_review_preserved':True,
   'evidence_refs':sorted({e for r in new for e in r.get('evidence_refs',[])}),'requires_confirmation':True}
  p['observation_id']='visual_repair_candidate:'+digest(p)[:20];rows.append(p)
 old=base['layout_track'];new=candidate['layout_track']
 semantic=lambda r:(r['layout_state'],r['start_ms'],r['end_ms'])
 if [semantic(r) for r in old]!=[semantic(r) for r in new] or any(r['event_id'] not in confirmed for r in old):
  emit('Layout',old,new,0,candidate['duration_ms'],'Review the changed visual structure once; supporting frames remain child evidence')
 for r in candidate['caption_tracks']:
  matching=[p for p in base['caption_tracks'] if p['event_id'] in confirmed and p.get('role')==r.get('role') and p.get('zone')==r.get('zone') and abs(p['start_ms']-r['start_ms'])<=250 and abs(p['end_ms']-r['end_ms'])<=250 and abs(duration(p.get('active_intervals',[]))-duration(r['active_intervals']))<=base['duration_ms']*.1]
  if matching:continue
  emit('Captions',[p for p in base['caption_tracks'] if overlaps(p,r)],[r],r['start_ms'],r['end_ms'],'Caption placement/continuity changed or lacks lexical ownership evidence; no words are inferred')
 parents=base['visual_replacements']+base.get('human_visual_identity_regions',[])
 for parent in parents:
  evidence=[r for r in candidate['visual_provenance_track'] if overlaps(r,parent) and r['state']!='UNKNOWN']
  if not evidence:continue
  expected='SOURCE_NATIVE_VISUAL' if parent.get('provenance') in {'SOURCE_NATIVE','SOURCE_REFRAMED'} else 'INSERTED_VISUAL_CANDIDATE'
  if (parent.get('event_id') or parent.get('region_id')) in confirmed and all(r['state']==expected for r in evidence) and duration([{'start_ms':max(r['start_ms'],parent['start_ms']),'end_ms':min(r['end_ms'],parent['end_ms'])} for r in evidence])>=parent['end_ms']-parent['start_ms']:continue
  emit('Visual provenance',[parent],evidence,parent['start_ms'],parent['end_ms'],'Regional source evidence changes or corroborates visual origin; this does not assert B-roll purpose')
 return rows
