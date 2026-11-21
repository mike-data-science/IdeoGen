"""Experimental CPU-only regional identity; never changes narrative or detector evidence."""
from pathlib import Path
from collections import Counter
import base64,json,zlib,time
import cv2
import numpy as np
from .visual_alignment import describe_frame,match_features,FrameFeatures
from .media_fingerprint import perceptual,persist_knowledge
from .visual_identity_v2 import hash_distance,frames_at
from .text_tracks_v2 import union
from ..video_intelligence.calibration import digest,asset
from ..video_intelligence.automated.integrity import atomic_json

VERSION='regional_source_provenance_v1.0'
CONFIG={'max_reference_frames':32,'max_source_frames':96,'source_radius_ms':750,'sample_observation_ms':250,
 'max_hold_ms':2500,'bridge_ms':2500,'mismatch_min_span_ms':750,'local_inliers':16,'local_fraction':.6,
 'reference_axis_coverage':.18,'reference_area_coverage':.06,'registered_appearance_min':.91}
REGIONS={'canvas':[0,0,1,1],'top':[0,0,1,.5],'bottom':[0,.5,1,.5],'left':[0,0,.5,1],'right':[.5,0,.5,1]}


def frame_signature(frame,*,orb=False):
 gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY);tiny=cv2.resize(gray,(16,16));edges=cv2.resize(cv2.Canny(gray,70,140),(16,16));d=cv2.resize(gray,(9,8))
 result={'phash':perceptual(frame)['phash'],'dhash':format(int(''.join('1' if v else '0' for v in (d[:,1:]>d[:,:-1]).ravel()),2),'016x'),
  'gray':tiny.ravel().tolist(),'edges':edges.ravel().tolist(),'texture':float(gray.std()),'extent':[512*frame.shape[1]/max(frame.shape[:2]),512*frame.shape[0]/max(frame.shape[:2])]}
 if orb:
  f=describe_frame(frame);points=np.rint(f.points*16).astype('<u2');des=f.descriptors if f.descriptors is not None else np.empty((0,32),np.uint8)
  result['orb']={'count':len(points),'points':base64.b64encode(zlib.compress(points.tobytes())).decode(),'descriptors':base64.b64encode(zlib.compress(des.tobytes())).decode()}
 return result


def unpack(signature):
 o=signature['orb'];points=np.frombuffer(zlib.decompress(base64.b64decode(o['points'])),dtype='<u2').reshape(o['count'],2).astype(np.float32)/16
 des=np.frombuffer(zlib.decompress(base64.b64decode(o['descriptors'])),dtype=np.uint8).reshape(o['count'],32).copy()
 return FrameFeatures(0,points,des if len(des) else None)


class SignatureCache:
 def __init__(self,assets):
  self.assets=assets;self.directory=assets.registry.root/'analysis_work/regional_source_provenance_v1/signatures';self.frames={};self.stats=Counter()

 def get(self,media_hash,timestamp_ms,bbox,frame):
  if len(media_hash)!=64 or any(v not in '0123456789abcdef' for v in media_hash):raise ValueError('Media SHA-256 required')
  if len(bbox)!=4 or any(not np.isfinite(v) for v in bbox) or min(bbox)<0 or bbox[2]<=0 or bbox[3]<=0 or bbox[0]+bbox[2]>1.00001 or bbox[1]+bbox[3]>1.00001:raise ValueError('Normalized region required')
  identity={'media_hash':media_hash,'timestamp_ms':timestamp_ms,'bbox':bbox,'version':VERSION};key=digest(identity);self.frames[key]=frame
  path=self.directory/(key+'.fingerprint.json');self.stats['requests']+=1
  if path.exists():value=asset(self.assets.registry,json.loads(path.read_text()));self.stats['hits']+=1
  else:value={**identity,**frame_signature(frame),'cache_key':key};self._save(path,value)
  return value

 def _save(self,path,value):
  ref=self.assets.json(value,'regional_visual_signature_v1');atomic_json(path,ref);self.stats['new_bytes']+=self.assets.path(ref).stat().st_size

 def features(self,signature):
  path=self.directory/(signature['cache_key']+'.orb.json');self.stats['requests']+=1
  if path.exists():value=asset(self.assets.registry,json.loads(path.read_text()));self.stats['hits']+=1
  else:
   value={**signature,'orb':frame_signature(self.frames[signature['cache_key']],orb=True)['orb']};self._save(path,value);self.stats['orb_extractions']+=1
  return unpack(value)

 def appearance(self,reference,source,affine):
  return registered_appearance(self.frames[reference['cache_key']],self.frames[source['cache_key']],affine)


def correlation(a,b):
 a=np.asarray(a,dtype=float);b=np.asarray(b,dtype=float)
 return float(np.corrcoef(a,b)[0,1]) if min(a.std(),b.std())>1 else None


def registered_appearance(reference,source,affine):
 def canvas(frame):
  gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY);h,w=gray.shape;ratio=512/max(h,w);scaled=cv2.resize(gray,(round(w*ratio),round(h*ratio)));out=np.zeros((512,512),np.uint8);mask=out.copy();y=(512-scaled.shape[0])//2;x=(512-scaled.shape[1])//2;out[y:y+scaled.shape[0],x:x+scaled.shape[1]]=scaled;mask[y:y+scaled.shape[0],x:x+scaled.shape[1]]=255
  return cv2.GaussianBlur(out,(5,5),0),mask
 ref,rm=canvas(reference);src,sm=canvas(source);transform=np.asarray(affine);warped=cv2.warpAffine(src,transform,(512,512));valid=(cv2.warpAffine(sm,transform,(512,512))>250)&(rm>0)
 if valid.sum()<4096:return None
 a=ref[valid].astype(float);b=warped[valid].astype(float);residual=np.abs((a-a.mean())-(b-b.mean()));keep=residual<=np.quantile(residual,.8)
 return correlation(a[keep],b[keep])


def match_region(reference,sources,*,features=None,appearance=None):
 """A local mismatch is evidence only, not an automatic inserted-visual verdict."""
 candidates=[]
 for source in sources:
  p=hash_distance(reference['phash'],source['phash']);d=hash_distance(reference['dhash'],source['dhash']);corr=correlation(reference['gray'],source['gray']);edge=correlation(reference['edges'],source['edges'])
  row={'source_timestamp_ms':source['timestamp_ms'],'phash_distance':p,'dhash_distance':d,'luminance_correlation':corr,'edge_correlation':edge}
  if min(reference['texture'],source['texture'])>=12 and p<=3 and d<=5 and corr is not None and corr>=.97 and edge is not None and edge>=.9:
   return {'decision':'SOURCE_MATCH','stage':'A','source_timestamp_ms':source['timestamp_ms'],'source_match_score':corr,'confidence':None,'evidence':[row],'reason':'Independent low-resolution luminance/edge and hash agreement'}
  candidates.append((source,row))
 if not candidates:return {'decision':'UNKNOWN','stage':'NONE','source_timestamp_ms':None,'source_match_score':None,'confidence':None,'evidence':[],'reason':'No aligned local source frames'}
 rf=features(reference) if features else unpack(reference);plausible=False;matches=[]
 for source,row in sorted(candidates,key=lambda p:p[1]['phash_distance']):
  sf=features(source) if features else unpack(source);fit=match_features(rf,sf)
  if fit:
   plausible=True;affine=np.asarray(fit['affine']);span=np.abs(affine[:,:2])@np.asarray(fit['spatial_span_px']);coverage=np.minimum(1,span/np.asarray(reference['extent']));rotation=abs(float(np.degrees(np.arctan2(affine[1,0],affine[0,0]))))
   appearance_score=appearance(reference,source,fit['affine']) if appearance else None;row.update(feature_fit=fit,reference_axis_coverage=coverage.tolist(),rotation_degrees=rotation,registered_appearance=appearance_score)
   if fit['inliers']>=CONFIG['local_inliers'] and fit['inlier_fraction']>=CONFIG['local_fraction'] and min(coverage)>=CONFIG['reference_axis_coverage'] and np.prod(coverage)>=CONFIG['reference_area_coverage'] and rotation<=20 and appearance_score is not None and appearance_score>=CONFIG['registered_appearance_min']:matches.append(row)
 if matches:
  best=max(matches,key=lambda r:r['feature_fit']['inliers']);return {'decision':'SOURCE_MATCH','stage':'B','source_timestamp_ms':best['source_timestamp_ms'],'source_match_score':best['feature_fit']['inlier_fraction'],'confidence':None,'evidence':[best],'reason':'RANSAC support covers the displayed region; crop/scale tolerant'}
 mismatch=(not plausible and len(candidates)>=2 and len(rf.points)>=80 and reference['texture']>=12 and all(s['texture']>=12 and row['phash_distance']>=20 and (row['luminance_correlation'] or 0)<.5 for s,row in candidates))
 return {'decision':'MISMATCH' if mismatch else 'UNKNOWN','stage':'B','source_timestamp_ms':None,'source_match_score':None,'confidence':None,'evidence':[r for _,r in candidates],
  'reason':'Multiple textured local mismatches; requires independent temporal/source trust and persistence' if mismatch else 'Plausible partial fit or insufficient comparison evidence; absence of match is not insertion'}


def temporal_tracks(samples,total):
 rows=sorted(samples,key=lambda r:r['timestamp_ms']);states=[]
 for i,row in enumerate(rows):
  state='SOURCE_MATCH' if row['decision']=='SOURCE_MATCH' else 'UNKNOWN'
  if row['decision']=='MISMATCH' and row.get('trusted_alignment'):
   near=[r for r in rows[max(0,i-1):i+2] if r['decision']=='MISMATCH' and r.get('trusted_alignment') and abs(r['timestamp_ms']-row['timestamp_ms'])<=CONFIG['max_hold_ms']]
   if len(near)>=2 and max(r['timestamp_ms'] for r in near)-min(r['timestamp_ms'] for r in near)>=CONFIG['mismatch_min_span_ms']:state='INSERTED_VISUAL'
  states.append(state)
 observed_states=list(states)
 for i in range(1,len(rows)-1):
  if states[i]=='UNKNOWN' and states[i-1]==states[i+1] and states[i-1]!='UNKNOWN' and rows[i+1]['timestamp_ms']-rows[i-1]['timestamp_ms']<=CONFIG['bridge_ms']:states[i]=states[i-1]
 output=[]
 def add(a,b,state,row=None,inferred=False):
  if b<=a:return
  observed=[{'start_ms':a,'end_ms':min(b,a+CONFIG['sample_observation_ms'])}] if row and not inferred else []
  value={'start_ms':a,'end_ms':b,'provenance':state,'confidence':None,'observed_intervals':observed,'inferred_short_gaps':[],
   'bbox':row.get('bbox') if row else None,
   'supporting_frame_timestamps':[row['timestamp_ms']] if observed else [],'evidence_refs':row.get('evidence_refs',[]) if row else [],'boundary_uncertainty_ms':CONFIG['max_hold_ms']}
  if state!='UNKNOWN' and (inferred or observed and observed[-1]['end_ms']<b):value['inferred_short_gaps']=[{'start_ms':a if inferred else observed[-1]['end_ms'],'end_ms':b}]
  if output and output[-1]['provenance']==state and output[-1]['end_ms']==a and output[-1]['bbox']==value['bbox']:
   p=output[-1];p['end_ms']=b
   for key in ('observed_intervals','inferred_short_gaps','supporting_frame_timestamps','evidence_refs'):p[key]+=value[key]
  else:output.append(value)
 if rows:add(0,rows[0]['timestamp_ms'],'UNKNOWN')
 for i,(row,state) in enumerate(zip(rows,states)):
  a=row['timestamp_ms'];next_t=rows[i+1]['timestamp_ms'] if i+1<len(rows) else total;end=min(next_t,a+CONFIG['max_hold_ms'] if i+1<len(rows) else a+CONFIG['sample_observation_ms'])
  add(a,end,state,row,inferred=state!=observed_states[i]);add(end,next_t,'UNKNOWN')
 if not rows:add(0,total,'UNKNOWN')
 for r in output:
  r['observed_intervals']=union(r['observed_intervals']);r['inferred_short_gaps']=union(r['inferred_short_gaps']);r['evidence_refs']=sorted(set(r['evidence_refs']));r['region_id']='regional_provenance_'+digest(r)[:20]
 return output


def canonical_track(regional,layout,total):
 bounds=sorted({0,total,*[v for rows in regional.values() for r in rows for v in (r['start_ms'],r['end_ms'])],*[v for r in layout for v in (r['start_ms'],r['end_ms'])]});out=[]
 for a,b in zip(bounds,bounds[1:]):
  l=next((r for r in layout if r['start_ms']<=a<r['end_ms']),{});state=l.get('layout_state');names=['top','bottom'] if state=='TOP_BOTTOM_SPLIT' else ['left','right'] if state=='LEFT_RIGHT_SPLIT' else ['canvas'];regions=[]
  for name in names:
   row=next((r for r in regional.get(name,[]) if r['start_ms']<=a and b<=r['end_ms']),None);regions.append({'region_id':row['region_id'] if row else None,'panel_id':name,'bbox':(row.get('bbox') or REGIONS[name]) if row else REGIONS[name],'provenance':row['provenance'] if row else 'UNKNOWN','confidence':None})
  if out and out[-1]['end_ms']==a and out[-1]['regions']==regions:out[-1]['end_ms']=b
  else:out.append({'start_ms':a,'end_ms':b,'regions':regions})
 return out


def build_provenance(assets,entry,result,layout):
 """Latest alignment refs are frozen by the caller; human labels never enter this path."""
 started=time.perf_counter();cv2.setRNGSeed(0);media=entry['baseline']['media'];total=result['duration_ms'];source_ref=entry.get('source_media')
 key=digest([VERSION,Path(__file__).read_text(),CONFIG,entry,digest(result),layout]);index=assets.registry.root/'analysis_work/regional_source_provenance_v1/results'/(key+'.json')
 if index.exists():return asset(assets.registry,json.loads(index.read_text())),{'cache_hit':True,'wall_ms':(time.perf_counter()-started)*1000,'decoded_reference_frames':0,'decoded_source_frames':0}
 anchors=asset(assets.registry,entry['alignment_ref']).get('alignment',[]) if entry.get('alignment_ref') else []
 coarse={round(t/250)*250 for t in np.linspace(0,max(0,total-500),min(16,max(1,total//2000+1)))}
 boundaries=sorted({max(0,min(total-1,round((t+d)/250)*250)) for r in layout+result['broll']['observations'] for t in (r['start_ms'],r['end_ms']) for d in (-500,0,500)}-coarse)
 budget=CONFIG['max_reference_frames']-len(coarse)
 if len(boundaries)>budget:boundaries=[boundaries[round(i*(len(boundaries)-1)/max(1,budget-1))] for i in range(budget)]
 times=sorted(coarse|set(boundaries));anchored={}
 for t in times:
  a=next((a for a in anchors if a['decision'] in {'KEEP','MOVE'} and a.get('source_start_ms') is not None and a['final_start_ms']<=t<a['final_end_ms']),None)
  if a:
   expected=round(a['source_start_ms']+(t-a['final_start_ms'])*(a['source_end_ms']-a['source_start_ms'])/max(1,a['final_end_ms']-a['final_start_ms']));proof=a.get('evidence',[])
   independent=any('audio' in e.get('kind','') and e.get('mean_cosine',0)>=.95 for e in proof) and any('asr' in e.get('kind','') and e.get('matched_words',0)>=8 and not e.get('repeated_phrase_ambiguity') for e in proof)
   anchored[t]=(expected,a,independent)
 source_times=sorted({max(0,round((p+d)/250)*250) for p,_,_ in anchored.values() for d in (-500,0,500)})
 assert len(source_times)<=CONFIG['max_source_frames']
 cache=SignatureCache(assets);source_signatures=[];source_frames=[]
 if source_ref:
  path=assets.registry.root/'objects'/source_ref['sha256'][:2]/source_ref['sha256']
  if path.exists() and path.stat().st_size:
   for t,frame in frames_at(path,source_times):
    source_frames.append(t);source_signatures.append(dict(cache.get(source_ref['sha256'],t,REGIONS['canvas'],frame.copy()),timestamp_ms=t))
 rows=[];ref_frames=0;stage_counts=Counter();local_ms=0
 for t,frame in frames_at(assets.path(media),times):
  ref_frames+=1;anchor=anchored.get(t);expected=anchor[0] if anchor else None;near=sorted([s for s in source_signatures if expected is not None and abs(s['timestamp_ms']-expected)<=CONFIG['source_radius_ms']],key=lambda s:abs(s['timestamp_ms']-expected))[:3]
  boxes=dict(REGIONS);l=next((r for r in layout if r['start_ms']<=t<r['end_ms']),{})
  names=['top','bottom'] if l.get('layout_state')=='TOP_BOTTOM_SPLIT' else ['left','right'] if l.get('layout_state')=='LEFT_RIGHT_SPLIT' else []
  if len(l.get('panels',[]))==len(names)==2:
   for name,panel in zip(names,l['panels']):
    b=panel.get('bbox')
    if isinstance(b,dict):boxes[name]=[b[k] for k in ('x','y','width','height')]
  for name,box in boxes.items():
   h,w=frame.shape[:2];x,y,bw,bh=box;crop=frame[round(y*h):min(h,max(round(y*h)+1,round((y+bh)*h))),round(x*w):min(w,max(round(x*w)+1,round((x+bw)*w)))];signature=cache.get(media['sha256'],t,box,crop)
   before=time.perf_counter();decision=match_region(signature,near,features=cache.features,appearance=cache.appearance);local_ms+=(time.perf_counter()-before)*1000;stage_counts[decision['stage']]+=1
   rows.append({'timestamp_ms':t,'panel_id':name,'bbox':box,**decision,'expected_source_ms':expected,'alignment_offset_ms':decision['source_timestamp_ms']-expected if decision['source_timestamp_ms'] is not None else None,
    'alignment_id':anchor[1]['id'] if anchor else None,'anchor_confidence':anchor[1].get('confidence') if anchor else None,'independent_temporal_anchor':anchor[2] if anchor else False,
    'trusted_alignment':bool(anchor and entry['source_verified'] and anchor[1].get('confidence',0)>=.8),'source_match_confidence':entry.get('source_match_confidence'),
    'evidence_refs':[f'media:sha256:{media["sha256"]}',f'frame:{t}',*([f'cached_alignment:sha256:{entry["alignment_ref"]["sha256"]}'] if entry.get('alignment_ref') else [])]})
 # Positive visual identity may corroborate a probable global candidate; negatives need independent timing too.
 positive=any(r['decision']=='SOURCE_MATCH' for r in rows)
 for r in rows:
  if positive and r['independent_temporal_anchor']:r['trusted_alignment']=True
 tracks={name:temporal_tracks([r for r in rows if r['panel_id']==name],total) for name in REGIONS}
 value={'schema_version':VERSION,'experimental':True,'stage_key':key,'reference_id':result['reference_id'],'source_id':entry.get('source_id'),'source_media_sha256':source_ref['sha256'] if source_ref else None,
  'source_alignment_ref':entry.get('alignment_ref'),'source_match_ref':entry.get('source_match_ref'),'source_match_verdict_unchanged':entry.get('source_match_verdict'),'regional_samples':rows,'regional_tracks':tracks,
  'visual_provenance_track':canonical_track(tracks,layout,total),'caption_motion_audio_source_operations_unchanged':True,'semantic_broll_inferred':False,
  'sampling':{'reference_frames':ref_frames,'source_frames':len(source_frames),'reference_samples_with_alignment':len(anchored),'source_window_radius_ms':CONFIG['source_radius_ms'],'decoded_width':320},
  'cascade':dict(stage_counts),'signature_cache':dict(cache.stats),'human_labels_used':False}
 ref=persist_knowledge(assets,media_hash=media['sha256'],kind='temporal_fusion',version=VERSION,value=value,input_sha256=key);atomic_json(index,ref)
 return value,{'cache_hit':False,'wall_ms':(time.perf_counter()-started)*1000,'local_comparison_ms':local_ms,'decoded_reference_frames':ref_frames,'decoded_source_frames':len(source_frames),'payload_bytes':assets.path(ref).stat().st_size,'signature_cache':dict(cache.stats)}
