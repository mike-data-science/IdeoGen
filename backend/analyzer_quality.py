"""Read-only Analyzer diagnostics. Never resolve/register artifacts or run analysis."""
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import sqlite3
from ideogen_pipeline import config

OUTCOMES=('EXACT','PROBABLE','AMBIGUOUS','NO_MATCH','WAITING_FOR_SOURCE','INSUFFICIENT_TRANSCRIPT','INSUFFICIENT_AUDIO','ALIGNMENT_FAILED','OTHER')
MODALITIES=('Transcript','Speakers','Audio','Scenes','Visual','Text/OCR','Motion','B-roll','Story','Source match','Reverse engineering')
STATES=('COMPLETE','PARTIAL','UNKNOWN','NOT_AVAILABLE','FAILED','WAITING')
STAGES=('references','transcript','candidates','aligned','probable','exact')
# Mirrors source_match_v1's recorded gates; diagnostic only, never used to select/promote records.
GATES={'alignment_coverage':.9,'transcript_coverage':.85,'audio_coverage':.85}


def registry_root():
    return Path(os.environ.get('IDEOGEN_DATASET_REGISTRY',str(Path(__file__).resolve().parents[1]/'data/dataset_registry/ideogen_dataset')))


def snapshot(cid,db_path=None):
    path=Path(db_path or config.db_path())
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('PRAGMA query_only=ON');db.execute('BEGIN')
        row=db.execute('SELECT document FROM analysis_collections_v1 WHERE id=?',(cid,)).fetchone()
        if not row:raise KeyError(cid)
        rows=[json.loads(r[0]) for r in db.execute('SELECT document FROM analysis_collection_items_v1 WHERE collection_id=? ORDER BY item_id',(cid,))]
        collection=json.loads(row[0])
    return collection,rows


def read_jsonl(path):
    if not path.is_file():return None
    result=[]
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            try:
                value=json.loads(line)
                if isinstance(value,dict):result.append(value)
            except ValueError:continue  # An append in progress is not a complete evidence record.
    return result


def artifact(ref,root):
    sha=(ref or {}).get('sha256')
    if not isinstance(sha,str) or not re.fullmatch('[a-f0-9]{64}',sha):return {}
    try:
        value=json.loads((Path(root)/'objects'/sha[:2]/sha).read_text())
        return value if isinstance(value,dict) else {}
    except (OSError,ValueError):return {}


def coverage(row):
    recorded=row.get('coverage') or (row.get('analysis') or {}).get('coverage') or {}
    refs=row.get('artifact_refs') or {};error=row.get('error') or {};result={}
    keys={'Transcript':('transcript','transcript'),'Speakers':('speakers','diarize'),'Audio':('audio','audio'),
          'Scenes':('scene','visual_grammar'),'Visual':('visual','visual_grammar'),'Text/OCR':('text','observations'),
          'Motion':('motion','visual_grammar'),'B-roll':('broll','visual_grammar'),'Story':('story','observations')}
    for name,(key,ref) in keys.items():
        fact=recorded.get(key+'_coverage') or {};status=fact.get('status')
        if name=='Transcript' and row.get('speech_status')=='UNAVAILABLE':state='NOT_AVAILABLE'
        elif status in {'FAILED','NOT_AVAILABLE','UNAVAILABLE'}:state='NOT_AVAILABLE' if status=='UNAVAILABLE' else status
        elif status=='AVAILABLE':state='COMPLETE'
        elif status=='PARTIAL':state='PARTIAL'
        elif status=='UNKNOWN':state='UNKNOWN'
        elif refs.get(ref) or name=='Transcript' and refs.get('asr'):state='PARTIAL'
        elif row.get('analysis') or row.get('state') in {'FAILED','COMPLETE'}:state='UNKNOWN'
        else:state='WAITING'
        result[name]={'state':state,'basis':fact.get('basis') or ('Recorded analysis availability; accuracy is not asserted' if status else 'Artifact presence only; detailed completeness not inspected'),
                      'observed_ratio':fact.get('ratio') if status in {'AVAILABLE','PARTIAL'} else None}
    match=row.get('match') or {}
    result['Source match']={'state':'NOT_AVAILABLE' if row['role']=='source' else 'WAITING' if row.get('waiting_for_sources') or not match else 'COMPLETE' if match.get('verdict')=='EXACT_SOURCE' else 'PARTIAL',
                            'basis':'Verified pair vs assessed/unresolved source relationship','observed_ratio':None}
    reverse=bool(refs.get('reverse_edit') or refs.get('reverse_alignment'))
    result['Reverse engineering']={'state':'NOT_AVAILABLE' if row['role']=='source' else 'FAILED' if error.get('phase')=='reverse' else 'COMPLETE' if reverse and match.get('verdict')=='EXACT_SOURCE' else 'PARTIAL' if reverse else 'WAITING' if not row.get('analysis') else 'UNKNOWN',
                                   'basis':'Final-only reconstruction does not prove source edit decisions','observed_ratio':None}
    phase_modalities={'asr':['Transcript'],'diarize':['Speakers'],'events':['Audio'],'match':['Source match']}
    for name in phase_modalities.get(error.get('phase'),[]):
        if result[name]['state'] not in {'COMPLETE','PARTIAL'}:result[name]['state']='FAILED'
    return result


def outcome(row,sources_ready):
    match=row.get('match') or {};verdict=match.get('verdict');timing=match.get('timing') or {};error=row.get('error') or {}
    if verdict in {'EXACT_SOURCE','PROBABLE_SOURCE','AMBIGUOUS'}:return {'EXACT_SOURCE':'EXACT','PROBABLE_SOURCE':'PROBABLE','AMBIGUOUS':'AMBIGUOUS'}[verdict]
    if error.get('phase')=='match':return 'ALIGNMENT_FAILED'
    if verdict=='WAITING_FOR_SOURCE' or row.get('waiting_for_sources') or row.get('source_match_pending') or sources_ready==0 and bool(match):return 'WAITING_FOR_SOURCE'
    cov=coverage(row)
    if cov['Transcript']['state'] in {'NOT_AVAILABLE','FAILED'}:return 'INSUFFICIENT_TRANSCRIPT'
    if cov['Audio']['state'] in {'NOT_AVAILABLE','FAILED'}:return 'INSUFFICIENT_AUDIO'
    if verdict=='NO_MATCH' and match.get('schema_version')=='source_match_v2':return 'NO_MATCH'
    if error.get('phase')=='match' or verdict=='NO_MATCH' and timing.get('alignment_count',0)>0:return 'ALIGNMENT_FAILED'
    return 'NO_MATCH' if verdict=='NO_MATCH' else 'OTHER'


def transcript_ready(row):return coverage(row)['Transcript']['state'] in {'COMPLETE','PARTIAL'}
def fine_attempted(row):return ((row.get('match') or {}).get('timing') or {}).get('alignment_count',0)>0

def in_stage(row,stage):
    match=row.get('match') or {};timing=match.get('timing') or {}
    return {'references':True,'transcript':transcript_ready(row),'candidates':timing.get('candidate_count',0)>0,
            'aligned':fine_attempted(row),'probable':match.get('verdict')=='PROBABLE_SOURCE','exact':match.get('verdict')=='EXACT_SOURCE'}[stage]


def summary(collection,rows,*,labels=(),performance=()):
    references=[r for r in rows if r['role']=='reference'];sources=[r for r in rows if r['role']=='source']
    ready=sum(bool(r.get('artifact_refs',{}).get('signature')) and r['state']!='FAILED' and r.get('identity_state')!='conflict' for r in sources)
    checked=[r for r in references if r.get('match') or (r.get('error') or {}).get('phase')=='match']
    states=Counter(outcome(r,ready) for r in checked)
    matrix={name:{state:0 for state in STATES} for name in MODALITIES}
    for row in rows:
        for name,fact in coverage(row).items():matrix[name][fact['state']]+=1
    cover={name:{'counts':counts,'recorded_items':counts['COMPLETE']+counts['PARTIAL'],
                 'eligible_items':len(references) if name in {'Source match','Reverse engineering'} else len(rows),
                 'recorded_percent':round(100*(counts['COMPLETE']+counts['PARTIAL'])/(len(references) if name in {'Source match','Reverse engineering'} else len(rows)),1) if rows and (references or name not in {'Source match','Reverse engineering'}) and (counts['COMPLETE']+counts['PARTIAL']>0 or counts['UNKNOWN']+counts['WAITING']==0) else None}
           for name,counts in matrix.items()}
    ids={r.get('record_id') for r in references if r.get('record_id')}
    eligibility={op:sum((r.get('eligibility') or {}).get(op,{}).get('eligible') is True for r in references)
                 for op in ('presentation_reference','motion_reference','broll_reference')}
    eligibility.update(verified_pairs=states['EXACT'],human_reviewed=None if labels is None else len({r.get('short_id') for r in labels if r.get('short_id') in ids}),
                       performance_snapshots=None if performance is None else sum(r.get('short_id') in ids for r in performance),
                       eligibility_unknown=sum(not r.get('eligibility') for r in references))
    blockers=[]
    for count,text in [(len(sources)-ready,'full sources are not indexed'),(states['WAITING_FOR_SOURCE'],'checked references await sources or a newer catalog check'),
                       (len(references)-len(checked),'references have not been checked for a source'),
                       (cover['Visual']['counts']['UNKNOWN']+cover['Visual']['counts']['PARTIAL'],'videos have unknown or partial visual coverage'),
                       (states['ALIGNMENT_FAILED'],'references lack accepted fine alignment or had a matching-stage failure'),
                       (sum((r.get('match') or {}).get('verdict')=='PROBABLE_SOURCE' for r in references),'probable pairs have not passed exact-source gates')]:
        if count:blockers.append({'count':count,'label':text})
    return {'schema_version':'analyzer_quality_v1','as_of':datetime.now(timezone.utc).isoformat(),'collection_status':collection['status'],
            'total_videos':len(rows),'total_references':len(references),'checked_references':len(checked),'unchecked_references':len(references)-len(checked),
            'source_catalog':{'total':len(sources),'indexed':ready,'downloaded':sum(bool(r.get('media')) for r in sources)},
            'outcomes':{s:states[s] for s in OUTCOMES},'funnel':[{'id':stage,'count':sum(in_stage(r,stage) for r in references)} for stage in STAGES],
            'coverage':cover,'learning':eligibility,'bottlenecks':blockers[:6],
            'coverage_basis':'Percentage of videos with recorded complete OR partial evidence; not accuracy, event frequency or a quality score. Unknown stays separate.',
            'funnel_basis':'Aligned means fine alignment attempted. Probable and exact are separate outcomes, not sequential subsets.'}


def load_summary(cid,db_path=None,root=None):
    col,rows=snapshot(cid,db_path);root=Path(root or registry_root())
    return summary(col,rows,labels=read_jsonl(root/'human_labels_v1.jsonl'),performance=read_jsonl(root/'performance_v1.jsonl'))


def reference_view(row,ready):
    return {'item_id':row['item_id'],'role':row['role'],'state':row['state'],'title':row.get('title'),'thumbnail':row.get('thumbnail'),'duration_s':row.get('duration_s'),
            'diagnostic':outcome(row,ready),'checked':bool(row.get('match')),'verdict':(row.get('match') or {}).get('verdict'),
            'alignment_coverage':(row.get('match') or {}).get('alignment_coverage'),'transcript_ready':transcript_ready(row)}


def reference_list(cid,*,stage='references',diagnostic=None,offset=0,limit=12):
    if stage not in STAGES or diagnostic not in (None,*OUTCOMES) or offset<0 or not 1<=limit<=50:raise ValueError('Invalid diagnostic filter')
    col,rows=snapshot(cid);ready=sum(r['role']=='source' and bool(r.get('artifact_refs',{}).get('signature')) and r['state']!='FAILED' for r in rows)
    refs=[r for r in rows if r['role']=='reference' and in_stage(r,stage) and (not diagnostic or outcome(r,ready)==diagnostic)]
    refs.sort(key=lambda r:(-((r.get('match') or {}).get('alignment_coverage') or 0),r['item_id']))
    return {'items':[reference_view(r,ready) for r in refs[offset:offset+limit]],'total':len(refs),'offset':offset}


def numeric(value):return value if type(value) in (float,int) and math.isfinite(value) else None


def reference_detail(cid,item_id):
    _,rows=snapshot(cid);row=next((r for r in rows if r['item_id']==item_id and r['role']=='reference'),None)
    if not row:raise KeyError(item_id)
    ready=sum(r['role']=='source' and bool(r.get('artifact_refs',{}).get('signature')) and r['state']!='FAILED' for r in rows)
    refs=row.get('artifact_refs') or {};recorded=artifact(refs.get('source_match'),registry_root());match=recorded or row.get('match') or {}
    candidates=match.get('candidates') or [];selected=next((r for r in candidates if r.get('source_id')==match.get('source_id')),None) or (candidates[0] if candidates else {})
    parent=next((r for r in rows if r['role']=='source' and r.get('record_id')==selected.get('source_id') and selected.get('source_id')),None)
    evidence=match.get('similarity_evidence') or {};retrieval={r.get('kind'):r.get('value') for r in selected.get('evidence',[])}
    measurements={'text':numeric(retrieval.get('asr_weighted_overlap',retrieval.get('transcript_trigrams'))),'word':numeric(evidence.get('transcript_coverage')),
                  'audio':numeric(evidence.get('audio_coverage')),'visual':numeric(evidence.get('visual_coverage'))}
    missed=[{'metric':key,'value':numeric(evidence.get(key)),'required':minimum} for key,minimum in GATES.items() if numeric(evidence.get(key)) is None or evidence[key]<minimum]
    state=outcome(row,ready);failure=row.get('error') or {}
    reasons={'EXACT':'The matcher recorded verified source identity after its independent alignment gates.',
             'PROBABLE':'A temporal source relationship was found, but not every exact-source gate passed.',
             'AMBIGUOUS':'More than one aligned source was viable; the matcher could not safely select one.',
             'WAITING_FOR_SOURCE':'The last check had no indexed source catalog, or a recheck against newer sources is pending.',
             'INSUFFICIENT_TRANSCRIPT':'Recorded speech/transcript evidence is unavailable or failed.',
             'INSUFFICIENT_AUDIO':'Recorded audio evidence is unavailable or failed.',
             'ALIGNMENT_FAILED':'Fine alignment was attempted, but no candidate with accepted temporal coverage was retained, or matching failed.',
             'NO_MATCH':'The recorded retrieval/alignment did not establish a usable source match.',
             'OTHER':'Source matching has not run yet, or the stored failure lacks a finer classification.'}
    if failure.get('phase')=='match':
        reasons['ALIGNMENT_FAILED']='The matching stage failed while reading an existing artifact.' if 'no verified local copy' in failure.get('message','') else 'The existing matching stage recorded a failure; no alignment was rerun.'
    calibration=state=='PROBABLE' and all(numeric(evidence.get(k)) is not None and evidence[k]>=minimum-.05 for k,minimum in GATES.items())
    if match.get('schema_version')=='source_match_v2':
        reasons['NO_MATCH']='No credible ASR window was retrieved in the indexed catalog; the original episode may be outside this configured catalog.' if not candidates else 'ASR found a candidate window, but bounded verification did not meet the unchanged acceptance gates.'
    return {**reference_view(row,ready),'source':{'title':parent.get('title'),'item_id':parent['item_id']} if parent else None,
            'reason':reasons[state],'measurements':measurements,'measurement_basis':{'text':'Weighted timed-word overlap in bounded ASR retrieval' if match.get('schema_version')=='source_match_v2' else 'Transcript trigram overlap in retrieval','word':'Aligned duration supported by ASR word alignment','audio':'Measured cached audio interval support' if match.get('schema_version')=='source_match_v2' else 'Aligned duration supported by audio evidence','visual':'Retained duration with visual corroboration; zero is no corroboration, not absence of visuals'},
            'asr_retrieval':{'method':'ASR_FIRST','windows':selected.get('windows',[]),'source_id':selected.get('source_id')} if match.get('schema_version')=='source_match_v2' else None,
            'retrieval_audio_overlap':numeric(retrieval.get('audio_fingerprint')),'missed_exact_gates':missed if state=='PROBABLE' else [],
            'calibration_status':'CALIBRATION_CANDIDATE' if calibration else None,'calibration_note':'Inspect timing/coverage and audio fingerprints before any threshold experiment; incomplete source catalog remains a confounder.' if calibration else None,
            'timing':match.get('timing') or {},'coverage':coverage(row),'source_catalog_indexed':ready,
            'limitations':['No per-source losing fine-alignment scores are retained by source_match_v1.','Visual zero does not distinguish missing detection from unsuccessful visual corroboration.'],
            'evidence_ref':refs.get('source_match')}
