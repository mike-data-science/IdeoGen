"""Evaluator-only bridge. Candidates cannot import truth through the foundation store."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from .retrieval_benchmark_v1 import digest, sha
from .retrieval_foundation_store_v1 import ROOT, OUT as FOUNDATION, validate
from .retrieval_truth_v1 import LEVELS, METRICS, VERSION, build_truth, public_row, validate_truth

OUT=ROOT/'artifacts/visual_retrieval_truth_v1'
PRIVATE=ROOT/'data/experiments/visual_retrieval_truth_v1'
HUMAN=ROOT/'artifacts/regional_visual_provenance_v2'


def read(path):return json.loads(Path(path).read_text())


def reference(path):
    path=Path(path)
    return {'path':str(path.relative_to(ROOT)),'sha256':sha(path)}


def alignment_at(context,timestamp):
    rows=context.get('frozen_reverse_alignment',{}).get('alignment',[])
    hits=[r for r in rows if r.get('decision') in {'KEEP','MOVE'} and
          isinstance(r.get('source_start_ms'),int) and isinstance(r.get('source_end_ms'),int) and
          r['source_end_ms']>r['source_start_ms'] and r['final_start_ms']<=timestamp<r['final_end_ms']]
    if len(hits)!=1:return None
    r=hits[0]
    return {k:r.get(k) for k in ['id','decision','source_start_ms','source_end_ms','final_start_ms','final_end_ms','confidence','evidence']}


def audit():
    """Read only frozen compatible final reviews; never the graphic-boundary live ledger."""
    from ..regional_ground_truth.benchmark_v2 import verify_snapshot
    validate(FOUNDATION)
    snapshot=verify_snapshot(HUMAN)
    human_manifest=read(HUMAN/'human_ground_truth_manifest.json')
    frozen=HUMAN/'frozen_sources'
    queries=read(FOUNDATION/'query_manifest.json')['queries']
    dataset=read(FOUNDATION/'dataset_manifest.json')
    samples={s['sample_id']:s for s in dataset['samples']}
    items={r['item_id']:r for r in read(frozen/'ground_truth_manifest.json')['items']}
    labels={r['item_id']:r for r in snapshot['records']}
    split=read(frozen/'holdout_split.json')
    contexts=read(frozen/'machine_contexts.json');context_pin=read(HUMAN/'machine_context_manifest.json')
    if sha(frozen/'machine_contexts.json')!=context_pin['context_sha256']:raise ValueError('Machine context hash mismatch')
    for ref in context_pin['source_files']:
        if sha(Path(ref['path']))!=ref['sha256']:raise ValueError('Pinned source context changed: '+ref['path'])
    ids={q['query_id'] for q in queries}
    if len(ids)!=80 or ids!=set(labels) or ids!=set(items) or ids!=set(split['items']):raise ValueError('Expected the same 80 unique frozen queries/reviews/split assignments')
    gold_path=ROOT/'artifacts/migration_readiness_v1/gold_manifest.json'
    gold_files=read(gold_path)['files']
    gold_media={f['sha256']:f for f in gold_files if f.get('sha256') and '/manual/' in f['relative_path'] and f['relative_path'].endswith('.mp4')}
    lacy_path=ROOT/'gold/Lacyv1/results/source_compatibility_v1.json'
    lacy=read(lacy_path);lacy_rows={r['short_id']:r for r in lacy['shorts']}
    source_refs=[reference(FOUNDATION/n) for n in ['retrieval_protocol_v1.json','dataset_manifest.json','query_manifest.json']]
    source_refs += [reference(HUMAN/n) for n in ['human_ground_truth_manifest.json','human_ground_truth_v1.json','machine_context_manifest.json']]
    source_refs += [reference(frozen/n) for n in ['ground_truth_manifest.json','holdout_split.json','machine_contexts.json']]
    source_refs += [reference(gold_path),reference(lacy_path)]
    source_refs += [reference(Path(r['path'])) for r in context_pin['source_files']]
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    records=[];family_groups={}
    for q in queries:
        item=items[q['query_id']];record=labels[q['query_id']];raw=record['raw_final_review'];sample=samples[q['sample_id']]
        final=raw['assisted_review'] if raw['machine_evidence_revealed'] else raw['blind_review']
        target=final['target'];group=split['items'][q['query_id']]
        if (sample['media_sha256_recorded']!=item['edited_media_hash'] or sample['asset_id']!=item['edited_media_id'] or
            q['query_timestamp_ms']!=item['edited_timestamp_ms'] or q['query_region']!={'type':target['scope'],'bbox':target['bbox']} or
            raw['provenance']['edited_media_hash']!=item['edited_media_hash']):raise ValueError('Query/review identity or target mismatch')
        subset='HOLDOUT' if group['subset']=='holdout' else 'DEVELOPMENT'
        family_groups.setdefault(group['source_group'],set()).add(subset)
        source=item.get('source_media_hash')
        if source and source not in {s['sha256_recorded'] for s in dataset['sources']}:raise ValueError('Source outside pinned pool')
        gold=gold_media.get(item['edited_media_hash']);excluded=False
        if gold:
            p=ROOT/gold['relative_path']
            if not p.is_file() or p.stat().st_size!=gold['size_bytes']:raise ValueError('Gold cached media identity metadata changed')
            excluded='/Lacyv1/' in gold['relative_path'] and lacy_rows[p.stem]['classification']=='unrelated_source'
        alignment=alignment_at(contexts.get(item['edited_media_id'],{}),item['edited_timestamp_ms'])
        candidate_refs=[reference(frozen/'ground_truth_manifest.json'),reference(frozen/'machine_contexts.json')]
        truth_refs=[reference(HUMAN/'human_ground_truth_v1.json')]
        if alignment:truth_refs.append(reference(frozen/'machine_contexts.json'))
        evidence={'frozen_human':raw['completed'],'legacy_semantics':final.get('legacy_semantics',True),
            'source_hash':source,'human_source_hash':final.get('candidate_source_identity'),
            'label':final['pixel_provenance'],'human_time_result':final['candidate_source_time_result'],
            'raw_time_correct':raw['source_timestamp']['correct'],'candidate_ms':item['machine'].get('candidate_ms'),
            'raw_candidate_ms':raw['source_timestamp'].get('candidate_ms'),'confidence':final['provenance_confidence'],
            'gold_excluded':excluded,'alignment':alignment,'verified_source_window':None,
            'candidate_artifacts':candidate_refs,'truth_artifacts':truth_refs,
            'review_freeze_id':human_manifest['snapshot_sha256'],'code_version':head}
        t=build_truth({'query_id':q['query_id'],'edited_media_id':item['edited_media_id'],'edited_timestamp_ms':item['edited_timestamp_ms'],
                       'edited_region':q['query_region'],'split':subset},evidence)
        records.append(t)
    if any(len(s)>1 for s in family_groups.values()):raise ValueError('Source family crosses bridge holdout boundary')
    summary={'query_count':len(records),'truth_levels':{k:sum(r['truth_level']==k for r in records) for k in LEVELS},
        'eligible_metrics':{k:sum(r['eligible_metrics'][k] for r in records) for k in METRICS},
        'split_counts':dict(Counter(r['split'] for r in records)),
        'eligibility_by_split':{s:{m:sum(r['split']==s and r['eligible_metrics'][m] for r in records) for m in METRICS} for s in ['DEVELOPMENT','HOLDOUT']},
        'compatibility_counts':dict(Counter(r['compatibility'] for r in records)),
        'leakage_flags':{f:sum(f in r['leakage_flags'] for r in records) for f in ['INDEPENDENT','SHARED_SIGNAL','SELF_REFERENTIAL','UNKNOWN']},
        'retrieval_executed':False,'fresh_independent_holdout':False,
        'limitations':['Original E3 source-family holdout restored for display. All 80 pilot targets have historical E2/review/diagnostic exposure; this is not a fresh untouched holdout.',
            'Source membership for MIXED refers only to a known component; never whole-target correspondence.',
            'Confirmed times are machine-assisted human nominal points. Decoded PTS, time tolerance and independently bounded source intervals remain UNKNOWN.',
            'No live graphic-boundary truth was read; that truth concerns graphic semantics, not source time.']}
    matrix=[]
    for family in ['Antonv1','Boxerv1','Lacyv1']:
        files=[f for f in gold_files if f['relative_path'].startswith('gold/'+family+'/manual/') and f['relative_path'].endswith('.mp4')]
        saved=list((ROOT/'gold'/family/'results/manual').glob('*.reverse_edit_v1.json'))
        source_refs += [reference(p) for p in saved]
        alignment_rows=[a for p in saved for a in read(p).get('alignment',[])]
        matrix.append({'dataset':family,'manual_clip_count':len(files),'queries':sum('/'+family+'/' in gold_media.get(items[r['query_id']]['edited_media_hash'],{}).get('relative_path','') for r in records),
            'saved_reverse_edit_count':len(saved),'derived_keep_move_span_count':sum(a.get('decision') in {'KEEP','MOVE'} for a in alignment_rows),
            'source_identity_basis':'Previously recorded full SHA-256 from migration manifest; existing file size checked. Generic manual_short IDs never determine family.',
            'alignment_basis':'Saved ASR/audio KEEP/MOVE spans are derived, not independent visual-window truth.',
            'excluded_clips':[r['short_id'] for r in lacy['shorts'] if r['classification']=='unrelated_source'] if family=='Lacyv1' else [],
            'human_corrections_independently_validated':False})
    return {'schema_version':VERSION,'records':records,'summary':summary,'gold_compatibility':matrix,
            'source_refs':source_refs,'foundation_protocol_sha256':read(FOUNDATION/'retrieval_protocol_v1.json')['protocol_sha256'],
            'source_review_freeze_id':human_manifest['snapshot_sha256'],'git_HEAD':head,
            'holdout_rule':split['assignment'],'policy':'Human labels are evaluation evidence and must not be used as detector input.'}


def write_new(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    with path.open('xb') as stream:stream.write(raw)
    path.chmod(0o444)


def freeze(output=OUT,private=PRIVATE):
    output=Path(output);private=Path(private)
    if (output/'truth_manifest.json').exists() or private.exists():raise ValueError('Freeze already exists; never overwrite it')
    result=audit()
    if not private.resolve().is_relative_to(PRIVATE):raise ValueError('Private truth must stay in the ignored evaluator namespace')
    code=[reference(Path(__file__)),reference(Path(__file__).with_name('retrieval_truth_v1.py'))]
    payload={**result,'generated_at':datetime.now(timezone.utc).isoformat(),'state':'FROZEN'}
    payload['snapshot_sha256']=digest(payload)
    write_new(private/'truth_snapshot.json',payload)
    public={'schema_version':VERSION,'state':'FROZEN','snapshot_sha256':payload['snapshot_sha256'],
        'private_snapshot':reference(private/'truth_snapshot.json'),'source_refs':result['source_refs'],'code_refs':code,
        'foundation_protocol_sha256':result['foundation_protocol_sha256'],'git_HEAD':result['git_HEAD'],
        'source_review_freeze_id':result['source_review_freeze_id'],'generated_at':payload['generated_at'],
        'policy':result['policy'],'records':[public_row(r) for r in result['records']]}
    public['manifest_sha256']=digest(public)
    write_new(output/'truth_manifest.json',public)
    write_new(output/'eligibility_summary.json',result['summary'])
    write_new(output/'dataset_summary.json',{'gold':result['gold_compatibility'],'limitations':result['summary']['limitations']})
    for name,fields in [('compatibility_matrix.json',['compatibility','truth_level']),
                        ('source_relation_matrix.json',['region_relation','source_video_id']),
                        ('leakage_audit.json',['leakage_flags','leakage_inspector'])]:
        rows=[public_row(r) if r['split']=='HOLDOUT' else {'query_id':r['query_id'],'split':r['split'],**{k:r[k] for k in fields}} for r in result['records']]
        write_new(output/name,{'records':rows,'rule':'Holdout answers are sealed; aggregate counts do not expose per-query truth.'})
    return result['summary']


def load(output=OUT):
    output=Path(output);manifest=read(output/'truth_manifest.json')
    if manifest.get('state')!='FROZEN' or digest({k:v for k,v in manifest.items() if k!='manifest_sha256'})!=manifest['manifest_sha256']:raise ValueError('Truth manifest seal mismatch')
    for ref in [manifest['private_snapshot'],*manifest['source_refs'],*manifest['code_refs']]:
        p=(ROOT/ref['path']).resolve()
        if not p.is_relative_to(ROOT) or sha(p)!=ref['sha256']:raise ValueError('Pinned truth input/code changed: '+ref['path'])
    payload=read(ROOT/manifest['private_snapshot']['path'])
    if digest({k:v for k,v in payload.items() if k!='snapshot_sha256'})!=manifest['snapshot_sha256']:raise ValueError('Private truth snapshot seal mismatch')
    for r in payload['records']:validate_truth(r)
    if [public_row(r) for r in payload['records']]!=manifest['records']:raise ValueError('Public/private truth records differ')
    return payload


def projection():
    payload=load();queries=read(FOUNDATION/'query_manifest.json')['queries'];samples=read(FOUNDATION/'dataset_manifest.json')['samples']
    qmap={q['query_id']:q for q in queries};titles={s['sample_id']:s['title'] for s in samples}
    return {'state':'FROZEN','summary':payload['summary'],'snapshot_sha256':payload['snapshot_sha256'],
        'gold_compatibility':payload['gold_compatibility'],'retrieval_executed':False,
        'queries':[{**public_row(r,True),'title':titles[r['query_id']],'image_url':qmap[r['query_id']]['image_url']} for r in payload['records']]}
