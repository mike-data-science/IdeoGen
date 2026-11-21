"""Cached end-to-end collection/import validation. Writes only an isolated artifact registry."""
import json
from pathlib import Path
from benchmark_reference_video import load_case,CASES,ROOT
from ideogen_pipeline import config
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.video_intelligence.automated.store import CollectionStore
from ideogen_pipeline.video_intelligence.automated.engine import CollectionEngine
from ideogen_pipeline.video_intelligence.automated.adapters import PublicPlatformAdapter
from ideogen_pipeline.video_intelligence.automated.migration import import_cached_pair
from ideogen_pipeline.video_intelligence.automated.matching import source_match
from ideogen_pipeline.reverse_edit.signatures import AssetSignature

OUTPUT=ROOT/'artifacts/automated_analyzer_v1'

def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    real=ROOT/'data/dataset_registry/ideogen_dataset'
    protected={p:sha256_file(p) for p in real.glob('*.jsonl')}
    store=CollectionStore(OUTPUT/'jobs.db');registry=DatasetRegistry(OUTPUT/'registry')
    engine=CollectionEngine(store,registry)
    collection=store.create({'name':'Cached Anton / Boxer / Lacy + final-only acceptance',
        'inputs':[{'kind':'hashtag','role':'reference','value':'#cached-fixture'}],
        'policy':{'download_policy':'cached_only'}})
    cid=collection['collection_id'];manifest=[];results=[]
    for case in CASES:
        name,short,reverse,observations,binding,source,validated,paths=load_case(case)
        original=json.loads((ROOT/'gold'/case[1]/'results'/case[2]/(case[3]+'.reverse_edit_v1.json')).read_text())
        prep=original['preparation']
        media=Path(prep['short_signature_artifact']); env=json.loads(media.read_text()); ref_media=env['input_fingerprint']['media']['path']
        row={'name':case[1]+' / '+case[3],'creator':case[1],'origin':'human' if case[2]=='manual' else case[2],
             'reference_media':ref_media,'reference_sha256':sha256_file(ref_media),
             'reference_signature':str(media),'reference_asr':prep.get('short_asr_artifact'),
             'reverse_alignment':str(ROOT/'gold'/case[1]/'results'/case[2]/(case[3]+'.reverse_edit_v1.json')),
             'observations':prep['short_observations_artifact'],
             'visual_grammar':str(ROOT/'artifacts/reference_visual_grammar_v1'/f'{name}.visual_grammar_v1.json')}
        if source:
            source_env=json.loads(Path(prep['source_signature_artifact']).read_text())
            row.update(source_media=source_env['input_fingerprint']['media']['path'],source_sha256=source['media']['sha256'],
                       source_signature=prep['source_signature_artifact'],source_asr=prep['source_asr_artifact'],
                       validated_gaps=str(ROOT/'gold'/case[1]/'results/validated_gaps'/(case[3]+'.reverse_edit_validated_v1.json')))
        manifest.append(row);results.append(import_cached_pair(engine,cid,row))
    (OUTPUT/'gold_import_manifest.json').write_text(json.dumps({'schema_version':'cached_reference_import_v1','items':manifest},indent=2)+'\n')
    engine.run(cid)
    catalog=PublicPlatformAdapter(config.db_path())
    from ideogen_pipeline.creator_sources import read_catalog
    creators=read_catalog(config.db_path())
    target=[r for r in creators if 'double coverage' in str(r.get('display_name') or '').lower() or
             'doublecoverage' in str(r.get('handle') or '').lower()]
    assert len(target)==1,'Configure a unique cached Double Coverage social catalog'
    from ideogen_pipeline.video_intelligence.automated.adapters import item_metadata
    video=next(v for v in target[0]['videos'] if v.get('external_video_id')=='fqU6gqTvQQs')
    row=item_metadata({**video,'creator':target[0]['display_name']},'reference',
        {'platform':'youtube','method':'cached_acceptance','creator_catalog_id':video['id']})
    row['artifact_refs']['metadata']=engine.assets.json(row.pop('raw_metadata'),'platform_metadata_v1')
    row['cache']=catalog.cached_item(row)
    assert row['cache'],'Expected the already cached Double Coverage reference'
    jobdir=Path(row['cache']['job_dir'])
    job_hashes={p:sha256_file(p) for p in jobdir.glob('*.json')}
    store.save_item(cid,row)
    store.command(cid,'resume');engine.run(cid)
    cached_double=next(r for r in store.items(cid) if r['item_id']==row['item_id'])
    assert cached_double['state']=='COMPLETE'
    assert all(sha256_file(p)==digest for p,digest in job_hashes.items())
    restarted=CollectionEngine(CollectionStore(OUTPUT/'jobs.db'),DatasetRegistry(OUTPUT/'registry'))
    items=restarted.store.items(cid)
    fresh_matching=[]
    sources=[AssetSignature.from_dict(engine.assets.read(r['artifact_refs']['signature'])) for r in items if r['role']=='source']
    for ref in [r for r in items if r['role']=='reference']:
        # Actual cached signatures → retrieval → existing alignment, with no declared source supplied.
        import time
        start=time.perf_counter()
        match,_=source_match(AssetSignature.from_dict(engine.assets.read(ref['artifact_refs']['signature'])),sources,
            short_analysis=engine.assets.read(ref['artifact_refs']['observations']),
            transcript_segments=engine.assets.read(ref['artifact_refs']['transcript']).get('segments',[]))
        fresh_matching.append({'title':ref['title'],'verdict':match['verdict'],'coverage':match['alignment_coverage'],
            'source_id':match['source_id'],'runtime_ms':round((time.perf_counter()-start)*1000,2)})
    target_inputs=[{'kind':'hashtag','role':'reference','value':'#doublecoverage'}]
    if len(target)==1:
        target_inputs += [{'kind':'creator','role':'reference','value':target[0]['canonical_channel_url']}]
    double=store.create({'name':'Double Coverage dry-run',
        'inputs':target_inputs,
        'policy':{'download_policy':'cached_only'}})
    (ROOT/'examples/doublecoverage_collection_v1.json').write_text(json.dumps({'schema_version':'analysis_collection_v1','name':'Double Coverage public research',
        'inputs':target_inputs+[{'kind':'youtube_channel','role':'source','value':'${DOUBLE_COVERAGE_SOURCE_CHANNEL_URL}'}],'policy':{'analysis_profile':'automated_analyzer_v1','download_policy':'public_only','max_items':50}},indent=2)+'\n')
    dryengine=CollectionEngine(store,registry,catalog);dryengine.discover(double['collection_id'])
    dry=dryengine.dry_run(double['collection_id'])
    dry.update(social_catalog_display_name=target[0]['display_name'],social_youtube_channel_url=target[0]['canonical_channel_url'],
        full_source_channel_status='CONFIGURATION_REQUIRED',full_source_channel_env='DOUBLE_COVERAGE_SOURCE_CHANNEL_URL',
        warning='The cached DoubleCoverageCity Shorts account is not asserted to be the full-source podcast channel.',
        external_metadata_fetches=0,mass_downloads=0)
    (OUTPUT/'doublecoverage_dry_run.json').write_text(json.dumps(dry,indent=2)+'\n')
    result={'schema_version':'automated_analyzer_acceptance_v1','collection_id':cid,
        'report':restarted.store.report(cid),'items':items,'gold_imports':results,'fresh_matching':fresh_matching,
        'restart_verified':len(items)==8,'real_dataset_unchanged':all(sha256_file(p)==h for p,h in protected.items()),
        'real_dataset_sha256':{str(p):h for p,h in protected.items()},'model_calls':0,'source_analysis_runs':0,'asr_runs':0,
        'mass_downloads':0,'doublecoverage_dry_run':dry,
        'doublecoverage_cached_item':{'item_id':cached_double['item_id'],'job_id':row['cache']['job_id'],
            'match':cached_double['match'],'stage_runs':0,'real_job_unchanged':True,
            'real_job_sha256':{str(p):h for p,h in job_hashes.items()}},'dataset_summary':registry.summary()}
    assert result['real_dataset_unchanged'] and result['restart_verified']
    (OUTPUT/'acceptance.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['collection_id','gold_imports','fresh_matching','restart_verified','real_dataset_unchanged']},indent=2))

if __name__=='__main__':
    from unittest.mock import patch
    with patch('ideogen_pipeline.jobs.queue.run_stages',side_effect=AssertionError('Cached benchmark must not run model stages')):
        main()
