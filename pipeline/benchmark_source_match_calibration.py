"""Offline cached-evidence benchmark. Never opens a writable registry or invokes analysis."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

from ideogen_pipeline.reverse_edit.discovery import rank_candidates
from ideogen_pipeline.reverse_edit.signatures import AssetSignature
from ideogen_pipeline.video_intelligence.automated.matching import alignment_evidence

ROOT=Path(__file__).resolve().parents[1]
POLICY=ROOT/'pipeline/ideogen_pipeline/video_intelligence/automated/matching.py'


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verdict(features, temporal=.9, audio=.85, *, retrieval_score=1, competitor_coverage=None):
    """Gate-only replay; missing fine evidence abstains, never becomes a negative."""
    if retrieval_score<.28:return 'NO_MATCH'
    if not features:return 'UNEVALUATED'
    t=features.get('alignment_coverage')
    if t is None:return 'UNEVALUATED'
    if t<.5:return 'NO_MATCH'
    if competitor_coverage is not None and competitor_coverage>=.5 and abs(t-competitor_coverage)<.1:return 'AMBIGUOUS'
    if any(features.get(k) is None for k in ('transcript_coverage','audio_coverage')):return 'UNEVALUATED'
    return 'EXACT_SOURCE' if t>=temporal and features['transcript_coverage']>=.85 and features['audio_coverage']>=audio else 'PROBABLE_SOURCE'


def metrics(rows,temporal=.9,audio=.85):
    counts=Counter();states=Counter()
    for row in rows:
        if row['truth'] not in {'TRUE_PAIR','WRONG_SOURCE'}:continue
        state=verdict(row.get('features'),temporal,audio,retrieval_score=row.get('retrieval_score',1))
        states[state]+=1
        if state=='UNEVALUATED':counts['unevaluated']+=1;continue
        positive=row['truth']=='TRUE_PAIR';predicted=state=='EXACT_SOURCE'
        counts['tp' if positive and predicted else 'fn' if positive else 'fp' if predicted else 'tn']+=1
    tp,fp,tn,fn=[counts[k] for k in ('tp','fp','tn','fn')]
    precision=tp/(tp+fp) if tp+fp else None;recall=tp/(tp+fn) if tp+fn else None
    return {**{k:counts[k] for k in ('tp','fp','tn','fn','unevaluated')},'precision':precision,'recall':recall,
            'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,'verdicts':{state:states[state] for state in ('EXACT_SOURCE','PROBABLE_SOURCE','AMBIGUOUS','NO_MATCH','UNEVALUATED')},
            'scope':'pair gates on available cached evidence; not end-to-end retrieval/ambiguity precision',
            'negative_coverage_warning':counts['unevaluated']>0,
            'validated_precision':precision if tn+fp else None,
            'false_positive_rate':fp/(tn+fp) if tn+fp else None}


def sweep(rows):
    return [{'temporal':t,'audio':a,'word':.85,'metrics':metrics(rows,t,a)}
            for t in (.80,.85,.88,.90,.92) for a in (.70,.75,.80,.85,.90)]


def catalog_state(row,complete):
    error=row.get('error') or {}
    if error.get('phase')=='match' and 'no verified local copy' in str(error):return 'ARTIFACT_UNAVAILABLE'
    state=(row.get('match') or {}).get('verdict','UNCHECKED')
    if state in {'EXACT_SOURCE','PROBABLE_SOURCE','AMBIGUOUS'}:return state
    if row.get('waiting_for_sources') or row.get('source_match_pending'):return 'UNRESOLVED_BECAUSE_SOURCE_MISSING'
    return 'NO_MATCH_WITH_INCOMPLETE_CATALOG' if state=='NO_MATCH' and not complete else state


def recheck_key(reference_id,reference_hash,profile_hash,source_versions):
    return hashlib.sha256(json.dumps([reference_id,reference_hash,profile_hash,sorted(source_versions.items())],sort_keys=True).encode()).hexdigest()


def load_signature(path,identity):
    data=read(path)['signature'];data['asset_id']=identity
    return AssetSignature.from_dict(data)


def gold_rows():
    manifest=read(ROOT/'artifacts/automated_analyzer_v1/gold_import_manifest.json')['items'][:3]
    sources=[load_signature(r['source_signature'],r['creator']) for r in manifest]
    rows=[]
    for r,source in zip(manifest,sources):
        directory=ROOT/'gold'/r['creator']/'results'
        signatures={Path(d['input_fingerprint']['media']['path']).name:p
                    for p in sorted((directory/'reverse_edit/signatures').glob('short_*.json'))
                    if (d:=read(p)).get('input_fingerprint',{}).get('media',{}).get('path')}
        for alignment in sorted((directory/'manual').glob('*.reverse_edit_v1.json')):
            doc=read(alignment)
            if doc.get('source_resolution',{}).get('status')!='exact_source':continue
            media=alignment.name.replace('.reverse_edit_v1.json','.mp4')
            if media not in signatures:continue
            short=load_signature(signatures[media],r['creator']+'/'+media)
            ranked=rank_candidates(short,sources,limit=3)
            candidate=next(c for c in ranked if c['source_id']==source.asset_id)
            f=alignment_evidence(doc);spans=f.pop('retained_spans')
            rows.append({'pair_id':short.asset_id+'::'+source.asset_id,'truth':'TRUE_PAIR',
                'label_basis':'Curated manual exact-source Gold; explicit source binding, not a human-reviewed matcher verdict',
                'source_id':source.asset_id,'reference_id':short.asset_id,'retrieval_score':candidate['score'],
                'source_candidate_rank':ranked.index(candidate)+1,'retrieval_evidence':candidate['evidence'],
                'features':f,'duration_relation':{'short_ms':short.duration_ms,'source_ms':source.duration_ms},
                'audio_evidence_kinds':sorted({e['kind'] for s in spans for e in s.get('evidence',[]) if 'audio' in e.get('kind','')}),
                'gap_consistency':doc.get('diagnostics',{}),'alignment_artifact':str(alignment.relative_to(ROOT)),
                'alignment_sha256':digest(alignment),
                'cached_inputs':{'reference_signature':str(signatures[media].relative_to(ROOT)),
                    'reference_signature_sha256':digest(signatures[media]),
                    'source_signature':r['source_signature'],'source_signature_sha256':digest(r['source_signature'])},
                'prediction':verdict(f,retrieval_score=candidate['score']),
                'ambiguity':'UNKNOWN: competing fine alignments not cached'})
            if alignment==Path(r['reverse_alignment']):
                for c in ranked:
                    if c['source_id']==source.asset_id:continue
                    rows.append({'pair_id':short.asset_id+'::'+c['source_id'],'truth':'WRONG_SOURCE',
                        'label_basis':'Different curated source recording from distinct Gold creator; not a same-creator negative',
                        'negative_kind':'cross_recording_with_coarse_audio_overlap','retrieval_score':c['score'],
                        'retrieval_evidence':c['evidence'],'source_candidate_rank':ranked.index(c)+1,'features':None,
                        'prediction':verdict(None,retrieval_score=c['score']),
                        'warning':'No cached wrong-source fine alignment; must not fabricate zero coverage'})
    return rows


def object_json(ref,registry):
    sha=(ref or {}).get('sha256','')
    if len(sha)!=64 or any(c not in '0123456789abcdef' for c in sha):return {}
    path=registry/'objects'/sha[:2]/sha
    if not path.is_file() or digest(path)!=sha:return {}
    return read(path)


def collection_snapshot():
    sys.path.insert(0,str(ROOT))
    from backend.analyzer_quality import snapshot,registry_root,summary
    cid='analysis_collection_928f7302bcae4be9'
    collection,items=snapshot(cid)
    registry=registry_root();report=summary(collection,items)
    sources=[r for r in items if r['role']=='source']
    ready=sum(bool(r.get('artifact_refs',{}).get('signature')) and r['state']!='FAILED' and r.get('identity_state')!='conflict' for r in sources)
    refs=[r for r in items if r['role']=='reference']
    records=[]
    for row in refs:
        result=object_json(row.get('artifact_refs',{}).get('source_match'),registry) or row.get('match') or {}
        e=result.get('similarity_evidence') or {}
        records.append({'item_id':row['item_id'],'title':row.get('title') or row.get('metadata',{}).get('title'),
            'state':catalog_state(row,ready==len(sources)),'verdict':result.get('verdict'),
            'source_id':result.get('source_id'),'features':{k:e.get(k) for k in ('alignment_coverage','transcript_coverage','audio_coverage','visual_coverage')},
            'candidates':result.get('candidates',[]),'timing':result.get('timing'),
            'error':row.get('error'),'truth':'UNLABELED'})
    prior=read(ROOT/'artifacts/analyzer_quality_match_diagnostics_v1/read_snapshot.json')
    audit=[]
    index=registry/'local_cache_index_v1.jsonl'
    locators=[]
    for line in index.read_text().splitlines():
        try:locators.append(json.loads(line))
        except ValueError:pass
    for row in prior['items']:
        error=row.get('error') or {}
        if error.get('phase')!='match' or 'no verified local copy' not in str(error):continue
        sha=row['artifact_refs']['signature']['sha256'];path=registry/'objects'/sha[:2]/sha
        locations=[r for r in locators if r.get('uri')=='artifact:sha256:'+sha]
        audit.append({'item_id':row['item_id'],'sha256':sha,'error':error,'current_object_exists':path.is_file(),'current_object_bytes':path.stat().st_size if path.is_file() else None,
            'current_object_sha_matches':digest(path)==sha if path.is_file() else False,
            'cache_locators':[{'path':r['local_path'],'exists':Path(r['local_path']).is_file()} for r in locations],
            'classification':'REGISTERED_OBJECT_HASH_MISMATCH' if path.is_file() and digest(path)!=sha else 'LOCAL_ARTIFACT_AVAILABILITY_FAILURE',
            'root_cause_limit':('Registered canonical object currently fails SHA verification; the modifying process is unknown. This is not an alignment failure.' if path.is_file() and digest(path)!=sha else 'Historical verified-local-copy failure; current filesystem state cannot establish the historical writer or timing.')})
    return {'captured_at':datetime.now(timezone.utc).isoformat(),'collection_id':cid,'collection_status':collection['status'],
        'sources':len(sources),'indexed_sources':ready,'references':len(refs),'diagnostics':report,
        'catalog_outcomes':dict(Counter(r['state'] for r in records)),
        'missing_source_impact':{'known_actual_missing_count':None,'pipeline_deferred_count':sum(r['state']=='UNRESOLVED_BECAUSE_SOURCE_MISSING' for r in records),
            'no_match_under_incomplete_catalog':sum(r['state']=='NO_MATCH_WITH_INCOMPLETE_CATALOG' for r in records),
            'warning':'Deferred flags imply incomplete readiness, not proof of which actual source is missing; true missing-source count cannot be inferred from unmatched results.'},
        'references_detail':records,'artifact_failures':audit,
        'original_observed_snapshot':{'path':'artifacts/analyzer_quality_match_diagnostics_v1/read_snapshot.json',
            'sha256':digest(ROOT/'artifacts/analyzer_quality_match_diagnostics_v1/read_snapshot.json'),
            'collection_updated_at':prior['collection'].get('updated_at')}}


def main():
    before=digest(POLICY);rows=gold_rows();live=collection_snapshot()
    frozen=read(ROOT/'artifacts/analyzer_quality_match_diagnostics_v1/read_snapshot.json')
    registry=ROOT/'data/dataset_registry/ideogen_dataset'
    cases=[]
    for item_id in ('collection_item_21df6e7b44772e','collection_item_3e4bc91da4c472'):
        row=next(r for r in frozen['items'] if r['item_id']==item_id)
        result=object_json(row['artifact_refs'].get('source_match'),registry)
        features=result.get('similarity_evidence') or {}
        cases.append({'item_id':item_id,'truth':'UNLABELED','snapshot':'previous frozen diagnostics','features':features,
            'current_pair_gate':verdict(features),'relaxed_088_080_pair_gate':verdict(features,.88,.80),
            'competitor_fine_alignments':'UNKNOWN; relaxing gates is not proof of identity',
            'promoting_sweep_cells':[{'temporal':t,'audio':a} for t in (.8,.85,.88,.9,.92) for a in (.7,.75,.8,.85,.9) if verdict(features,t,a)=='EXACT_SOURCE']})
    assert digest(POLICY)==before
    output=ROOT/'artifacts/source_match_calibration_v1';output.mkdir(parents=True,exist_ok=True)
    payloads={'benchmark':{'schema_version':'source_match_calibration_v1','production_policy_sha256':before,
        'production_unchanged':True,'rows':rows,'metrics':metrics(rows),
        'recheck_plan':{'implemented_in_production':False,
            'triggers':['new indexed source','changed source transcript/signature/version hash'],
            'eligible_states':['WAITING_FOR_SOURCE','NO_MATCH_WITH_INCOMPLETE_CATALOG'],
            'retrieval_limit':3,'fine_alignment_cache_key':['reference artifact hash','source artifact hashes','matcher version hash'],
            'scheduler':'Coalesce catalog changes; single bounded existing matching queue; skip unchanged pair keys, including cached negative results',
            'existing_behavior':'engine._queue_source_rematches already skips unchanged catalog revisions, but reruns the shortlist when catalog revision changes'},
        'label_counts':dict(Counter(r['truth'] for r in rows)),
        'limitations':['Gate-only cached replay, not end-to-end validation','No cached fine alignment for six wrong-source pairs',
            'No independently labeled same-creator wrong-source or topic-matched fine-aligned negatives available',
            'Production temporal/audio evidence is not statistically independent; audio hash similarity is not fine audio coverage']},
        'threshold_sweep':{'offline_only':True,'production_policy_sha256':before,'rows':sweep(rows),
            'recommendation':'CALIBRATE_LATER','safety_conclusion':'INSUFFICIENT_EVIDENCE for lowering exact gates: hard-negative fine alignments absent'},
        'hard_cases':{'cases':cases,'artifact_failures':live['artifact_failures']},'doublecoverage_snapshot':live}
    for name,payload in payloads.items():
        (output/(name+'.json')).write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'metrics':metrics(rows),'labels':payloads['benchmark']['label_counts'],
        'catalog_outcomes':live['catalog_outcomes'],'indexed_sources':live['indexed_sources'],'artifact_failures':live['artifact_failures']},indent=2))


if __name__=='__main__':main()
