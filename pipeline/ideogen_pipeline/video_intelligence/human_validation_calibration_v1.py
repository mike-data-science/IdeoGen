"""Read-only evaluation of saved judgments. No recall, detector execution or label writes."""
from collections import Counter,defaultdict
from statistics import median,mean
from .calibration import digest,latest_reviews

GROUPS=('Layout','Captions','Text / graphics','Motion','B-roll / inserted visuals','Source edits','Audio','Editorial beats')
EXPECTED_LABELS={'Layout':('FULL_FRAME','TOP_BOTTOM_SPLIT','LEFT_RIGHT_SPLIT','UNKNOWN_LAYOUT'),
 'Captions':('CAPTION','CAPTIONS','TEXT_OWNERSHIP_UNKNOWN'),
 'Text / graphics':('HEADLINE','WATERMARK','LOGO_TEXT','LOWER_THIRD','END_CARD','EMBEDDED_SOURCE_TEXT'),
 'Motion':('CUT','ZOOM_IN','ZOOM_OUT','PUNCH_IN','PUNCH_OUT','PAN_LEFT','PAN_RIGHT','CAMERA_SHAKE','UNKNOWN_MOTION'),
 'B-roll / inserted visuals':('INSERTED_VISUAL_CANDIDATE','INSERTED_VIDEO','INSERTED_IMAGE','SOURCE_NATIVE','UNKNOWN_PROVENANCE'),
 'Source edits':('KEEP_SOURCE','REMOVE_SOURCE','MOVE_SOURCE'),
 'Audio':('MUSIC_BED','MUSIC_STING','IMPACT_HIT','RISER','WHOOSH','CLICK','OTHER_SFX')}


def normalize_reviews(baselines,reviews):
 baselines={b['baseline_id']:b for b in baselines};latest=latest_reviews(reviews);out=[]
 for r in reviews:
  if r['baseline_id'] not in baselines:continue
  b=baselines[r['baseline_id']];p=r['prediction'];mod=r['modality'];label=p.get('layout_state') or p.get('classification') or p.get('role') or p.get('type') or p.get('layout') or mod
  group={'Layout':'Layout','B-roll':'B-roll / inserted visuals','Music':'Audio','SFX':'Audio','Motion':'Motion','Editorial beats':'Editorial beats','Source/Edit operations':'Source edits'}.get(mod,'Captions' if p.get('role') in {'CAPTION','CAPTIONS','TEXT_OWNERSHIP_UNKNOWN'} else 'Text / graphics')
  if mod=='Motion' and str(p.get('type','')).startswith('TEXT_'):group='Text / graphics'
  sha=digest(p);out.append({'review_id':r['review_id'],'reference_id':r['reference_id'],'title':b['title'],'population':b['population'],
   'observation_id':r['observation_id'],'stored_modality':mod,'modality':group,'predicted_label':label,'start_ms':p.get('start_ms'),'end_ms':p.get('end_ms'),
   'confidence':r['prediction_confidence'],'human_verdict':r['human_verdict'],'corrected_label':r.get('corrected_label'),
   'corrected_start_ms':r.get('corrected_start_ms'),'corrected_end_ms':r.get('corrected_end_ms'),'notes':r.get('notes',''),
   'reviewer':r['reviewer'],'reviewed_at':r['reviewed_at'],'prediction_sha256':r['prediction_sha256'],'prediction_hash_valid':sha==r['prediction_sha256'],
   'event_identity':p.get('event_id') or p.get('region_id') or p.get('id'),
   'projection':'canonical_v1' if r['observation_id'].startswith('canonical_v1:') else 'canonical_v1_1' if r['observation_id'].startswith('canonical_v1_1:') else 'raw_or_legacy',
   'detector_schema':p.get('schema_version'),'detector_version':p.get('calibration_version'),'evidence_refs':p.get('evidence_refs',[]),
   'prediction':p,'latest':latest[(r['baseline_id'],r['observation_id'])]['review_id']==r['review_id']})
 return out


def measure(rows):
 c=Counter(r['human_verdict'] for r in rows);n=c['CORRECT']+c['PARTIAL']+c['INCORRECT']
 return {'reviewed_count':len(rows),'correct':c['CORRECT'],'partial':c['PARTIAL'],'wrong':c['INCORRECT'],'cannot_verify':c['UNVERIFIABLE'],
  'verifiable':n,'precision_like_correctness':c['CORRECT']/n if n else None}


def metrics(rows):
 rows=[r for r in rows if r['latest'] and r['prediction_hash_valid']]
 result={}
 for name in GROUPS:
  group=[r for r in rows if r['modality']==name];canonical=[r for r in group if r['projection']=='canonical_v1']
  by_label={label:measure([r for r in group if r['predicted_label']==label]) for label in sorted({r['predicted_label'] for r in group}|set(EXPECTED_LABELS.get(name,())))}
  result[name]={**measure(group),'canonical_only':measure(canonical),'labels':by_label,
   'dimensions_not_independently_labeled':'Aggregate verdicts do not independently verify every geometry/style or compound-event subdimension'}
 return {'modalities':result,'overall':measure(rows),'canonical_only':measure([r for r in rows if r['projection']=='canonical_v1']),
  'recall':None,'recall_available':False,'definition':'CORRECT / (CORRECT + PARTIAL + INCORRECT); cannot verify excluded; raw and canonical metrics reported separately',
  'scope':'Reviewed positive predictions, not detection recall or exhaustive ground truth'}


def boundaries(rows):
 result={}
 for name in GROUPS:
  corrected=[r for r in rows if r['latest'] and r['prediction_hash_valid'] and r['modality']==name and r['corrected_start_ms'] is not None]
  values=[]
  for r in corrected:
   start=r['corrected_start_ms']-r['start_ms'];end=r['corrected_end_ms']-r['end_ms']
   values.append({'review_id':r['review_id'],'reference_id':r['reference_id'],'start_correction_ms':start,'end_correction_ms':end,
    'mean_absolute_boundary_error_ms':(abs(start)+abs(end))/2,
    'interpretation':'Track extent/coverage correction, not measured detector latency' if name=='Captions' else 'Reference-specific corrected boundary'})
  result[name]={'count':len(values),'reference_count':len({r['reference_id'] for r in corrected}),
   'median_start_correction_ms':median([r['start_correction_ms'] for r in values]) if values else None,
   'median_end_correction_ms':median([r['end_correction_ms'] for r in values]) if values else None,
   'mean_absolute_boundary_error_ms':mean(r['mean_absolute_boundary_error_ms'] for r in values) if values else None,'examples':values,
   'global_offset_accepted':False,'reason':'Mixed signs/semantics, overlapping corrections and small reference count; no universal timing offset justified'}
 return result


def error_patterns(rows):
 patterns=defaultdict(list)
 for r in rows:
  if not r['latest'] or r['human_verdict'] not in {'PARTIAL','INCORRECT','UNVERIFIABLE'}:continue
  label=(r['corrected_label'] or '').lower();text=label+' '+r['notes'].lower();mod=r['modality'];p=r['prediction']
  tags=[]
  if mod=='Layout':
   if r['corrected_start_ms'] is not None:tags.append('layout_boundary_error')
   if 'split' in text or p.get('layout_state') in {'TOP_BOTTOM_SPLIT','LEFT_RIGHT_SPLIT'}:tags.append('layout_structure_or_persistence')
   if 'end screen' in text:tags.append('terminal_layout_unknown')
  if mod=='B-roll / inserted visuals':
   if label in {'original source','source video'}:tags.append('source_native_visual_candidate')
   if r['corrected_start_ms'] is not None:tags.append('visual_boundary_or_fragmentation')
   if 'transition cut' in label:tags.append('transition_mistaken_for_visual_region')
  if mod=='Captions':
   if any(x in text for x in ('center','bottom','bellow','button')) or label in {'end','other'}:tags.append('caption_placement_or_ownership')
   if r['corrected_start_ms'] is not None:tags.append('caption_continuity_extent')
  if mod=='Text / graphics' and p.get('role')=='HEADLINE':tags.append('headline_purpose_or_presence')
  if mod=='Audio' and r['human_verdict']=='INCORRECT':tags.append('sfx_false_positive')
  if mod=='Source edits':tags.append('source_edit_dispute_or_visual_narrative_confusion')
  if mod=='Motion':tags.append('motion_direction_or_unresolved_class')
  if not tags:tags=['unresolved_or_partial_observation']
  for tag in tags:patterns[tag].append(r)
 root={'layout_boundary_error':'Fused envelope boundaries exceed supported structure; corrected ranges differ by reference',
 'layout_structure_or_persistence':'Panel geometry/seams do not reliably establish true panel content or all layout transitions',
 'source_native_visual_candidate':'Appearance changes alone cannot establish inserted origin',
 'visual_boundary_or_fragmentation':'Local samples fragment or truncate coherent sequences',
 'caption_placement_or_ownership':'Cached text geometry may describe footage/branding rather than the creator caption lane',
 'caption_continuity_extent':'Sparse OCR tracks miss full caption-system extent; missing samples are not absent captions',
 'headline_purpose_or_presence':'Prominent text/OCR confidence does not establish hook purpose or editorial ownership',
 'sfx_false_positive':'Transient class evidence is not reliable enough to force a click/whoosh subtype',
 'source_edit_dispute_or_visual_narrative_confusion':'Narrative selection and displayed pixels differ; disputed facts must not reappear through an older projection'}
 return {key:{'examples':len(group),'reference_count':len({r['reference_id'] for r in group}),
  'human_verdict_counts':dict(Counter(r['human_verdict'] for r in group)),
  'references':sorted({r['reference_id'] for r in group}),'review_ids':[r['review_id'] for r in group],'root_cause':root.get(key,'Insufficient saved evidence for a general detector fix'),
  'safe_from_cached_evidence':key in {'source_native_visual_candidate','caption_placement_or_ownership','source_edit_dispute_or_visual_narrative_confusion'},
  'risk':'Direct human constraints are local; general detector changes require independent validation'} for key,group in patterns.items()}
