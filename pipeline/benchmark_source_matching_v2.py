"""Frozen completed-run benchmark. No ASR, downloads, models or collection writes."""
import argparse,json,statistics,time
from pathlib import Path
from collections import Counter
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.asr_retrieval import TranscriptIndex
from ideogen_pipeline.video_intelligence.automated.matching_v2 import source_match_v2
from ideogen_pipeline.video_intelligence.automated.alignment_cache import AlignmentCache,matcher_version
from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
from ideogen_pipeline.reverse_edit.signatures import AssetSignature
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/source_matching_v2';REG=ROOT/'data/dataset_registry/ideogen_dataset'

def apply_completed_run(baseline,report,engine):
    """Replay the frozen benchmark through normal persistence, using verified pair caches."""
    import fcntl
    cid=baseline['collection']['collection_id'];journal_path=OUT/'application.json'
    journal=json.loads(journal_path.read_text()) if journal_path.exists() else {'baseline_sha256':report['baseline_sha256'],'completed':[]}
    if not report['complete'] or report['verifier_version']!=matcher_version() or journal['baseline_sha256']!=report['baseline_sha256'] or sha256_file(OUT/'baseline.json')!=report['baseline_sha256']:
        raise ValueError('Incomplete, changed or mismatched benchmark')
    old={r['item_id']:r for r in baseline['items']}
    with (engine.work/'collection_worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        collection=engine.store.get(cid);rows=engine.store.items(cid)
        if collection['status'] in {'RUNNING','QUEUED'} or collection.get('current_stage') or any((r['state']!='COMPLETE' and r['item_id']!=journal.get('pending')) or r.get('acquisition_analysis_pending') for r in rows):
            raise ValueError('Collection must remain quiescent; no work will be interrupted')
        for row in rows:
            if row['item_id'] not in journal['completed'] and row['item_id']!=journal.get('pending') and row.get('match')!=old[row['item_id']].get('match'):
                raise ValueError('Collection evidence changed after freeze')
        engine.store.update(cid,source_matching_v2_baseline_ref=json.loads((OUT/'baseline_manifest.json').read_text())['baseline_ref'])
        for row in rows:
            if row['role']!='reference' or (row.get('match') or {}).get('verdict')=='EXACT_SOURCE' or row['item_id'] in journal['completed']:continue
            deep=old[row['item_id']].get('deep_analysis_status')
            journal['pending']=row['item_id'];atomic_json(journal_path,journal)
            if row['artifact_refs'].get('source_match')==old[row['item_id']]['artifact_refs'].get('source_match'):
                row['source_match_pending']=True
                engine._match(cid,row)
            engine._reverse(cid,row)
            for key in ('download_timestamp','duplicate_state'):
                if key in old[row['item_id']]:row[key]=old[row['item_id']][key]
            row['deep_analysis_status']=deep
            engine._save(cid,row,'COMPLETE')
            journal['completed'].append(row['item_id']);journal.pop('pending',None);atomic_json(journal_path,journal)
        after=engine.store.items(cid)
        for row in after:
            if (old[row['item_id']].get('match') or {}).get('verdict')=='EXACT_SOURCE':
                assert row==old[row['item_id']], 'Previously verified pair was changed'
        journal.update(complete=True,after=dict(Counter(r['match']['verdict'] for r in after if r['role']=='reference')))
        atomic_json(journal_path,journal)
    return journal

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--limit',type=int);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    baseline=json.loads((OUT/'baseline.json').read_text());rows=baseline['items'];assets=Assets(DatasetRegistry(REG));sources=[r for r in rows if r['role']=='source'];refs=[r for r in rows if r['role']=='reference']
    if args.apply:
        from ideogen_pipeline import config
        from ideogen_pipeline.video_intelligence.automated.engine import CollectionEngine
        from ideogen_pipeline.video_intelligence.automated.store import CollectionStore
        print(json.dumps(apply_completed_run(baseline,json.loads((OUT/'benchmark.json').read_text()),CollectionEngine(CollectionStore(config.db_path()),assets.registry))))
        return
    signatures=[AssetSignature.from_dict(assets.read(r['artifact_refs']['signature'])) for r in sources];index=TranscriptIndex(signatures);versions={r['record_id']:r['artifact_refs']['signature']['sha256'] for r in sources};version=matcher_version()
    output=[];started=time.perf_counter()
    for row in refs[:args.limit]:
        item_id=row['item_id'];file=OUT/'cases'/(item_id+'.json');old=row.get('match') or {}
        if old.get('verdict')=='EXACT_SOURCE':
            result={'item_id':item_id,'title':row['title'],'old':old['verdict'],'new':old['verdict'],'protected':True,'result':old,'wall_ms':0.,'version':version,'source_id':row.get('matched_source_id')}
        elif file.is_file() and (saved:=json.loads(file.read_text())).get('version')==version:
            output.append(saved);continue
        else:
            cache=AlignmentCache(assets,{'observations':row['artifact_refs']['observations']['sha256'],'transcript':row['artifact_refs']['transcript']['sha256'],'reference_signature':row['artifact_refs']['signature']['sha256']},source_versions=versions)
            short=AssetSignature.from_dict(assets.read(row['artifact_refs']['signature']));transcript=assets.read(row['artifact_refs']['transcript']);observations=assets.read(row['artifact_refs']['observations'])
            t=time.perf_counter()
            try:
                result,document=source_match_v2(short,signatures,short_analysis=observations,transcript_segments=transcript.get('segments',[]),alignment_cache=cache,
                    transcript_index=index,retrieval_cache=REG/'matching_retrieval_v2',catalog_complete=True)
                elapsed=(time.perf_counter()-t)*1000
                result['timing'].update(pair_cache_hits=cache.hits,pair_cache_misses=cache.misses)
                result_ref=assets.json(result,'source_match_v2');doc_ref=assets.json(document,'reverse_edit_analysis_v1')
                result={'item_id':item_id,'title':row['title'],'old':old['verdict'],'new':result['verdict'],'protected':False,'result':result,'wall_ms':elapsed,
                        'result_ref':result_ref,'document_ref':doc_ref,'source_id':result['source_id'],'version':version}
            except (ValueError,OSError,KeyError) as error:result={'item_id':item_id,'old':old.get('verdict'),'new':'FAILED','error':str(error),'version':version}
        atomic_json(file,result);output.append(result)
        print(json.dumps({'i':len(output),'item_id':item_id,'old':result['old'],'new':result['new'],'wall_ms':round(result.get('wall_ms',0),1)}),flush=True)
    measured=[r for r in output if not r.get('protected') and r['new']!='FAILED'];timings=[r['result']['timing'] for r in measured]
    old=[r['match'].get('timing',{}) for r in refs]
    transitions=Counter(r['old']+' → '+r['new'] for r in output)
    report={'schema_version':'source_matching_v2_benchmark','complete':len(output)==len(refs),'baseline_sha256':sha256_file(OUT/'baseline.json'),'verifier_version':version,
        'before':baseline['counts'],'after':dict(Counter(r['new'] for r in output)),'transitions':dict(transitions),'cases':output,
        'source_count':len(sources),'processed':len(output),'protected_exact':sum(r.get('protected',False) for r in output),
        'timing':{'measured_verification_reference_count':len(measured),'new_total_ms':sum(r.get('wall_ms',0) for r in measured),
          'invocation_wall_ms':(time.perf_counter()-started)*1000,'new_mean_candidates':statistics.mean(t['candidate_count'] for t in timings) if timings else None,
          'new_mean_alignment_attempts':statistics.mean(t['alignment_count'] for t in timings) if timings else None,
          'new_mean_pair_computations':statistics.mean(t.get('pair_cache_misses',0) for t in timings) if timings else None,
          'old_latest_recorded_total_ms':sum(t.get('retrieval_ms',0)+t.get('alignment_ms',0) for t in old),
          'old_mean_candidates':statistics.mean(t.get('candidate_count',0) for t in old),
          'old_mean_alignment_attempts':statistics.mean(t.get('alignment_count',0) for t in old),
          'stage_totals_ms':{k:sum(t.get(k,0) for t in timings) for k in ['asr_retrieval_ms','window_search_ms','fine_alignment_ms','audio_verification_ms','vocal_verification_ms','visual_verification_ms']}},
        'new_asr_calls':0,'collection_writes':0,'caveat':'Latest old per-reference timings span different historical runs. New total sums per-reference matching wall; load/preparation outside timer is separate.'}
    atomic_json(OUT/'benchmark.json',report);print(json.dumps({k:v for k,v in report.items() if k not in {'cases'}}),flush=True)
if __name__=='__main__':main()
