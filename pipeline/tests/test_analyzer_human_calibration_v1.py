from copy import deepcopy
import json
from pathlib import Path
import pytest
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
from ideogen_pipeline.dataset_factory.calibration_contracts import CalibrationBaseline
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.calibration import (predictions,submit_review,validated_view,precision_report,profile,instructions,report,digest,baseline_result)

@pytest.fixture
def registry(tmp_path):return DatasetRegistry(tmp_path/'registry')
def frozen(registry,ref='reference_a',population='DoubleCoverage',zone='near_end'):
    p={'event_id':'caption_1','start_ms':0,'end_ms':1000,'role':'CAPTIONS','zone':zone,'confidence':.95}
    result={'reference_id':ref,'duration_ms':10000,'dna':{'trust':{},'eligibility':{},'source_alignment':{}},
      'timeline':{'tracks':{'scene':[],'layout':[]}},'operations':{'operations':[],'source_pair_verified':False},
      'motion':{'observations':[]},'broll':{'observations':[]},'text':{'observations':[p]},'graphics':{'observations':[]},
      'audio':{'music_regions':[],'sfx_events':[]},'attention':{'caption_changes_per_10s':1}}
    return save(registry,result,population)
def save(registry,result,population='DoubleCoverage'):
    a=Assets(registry);refs={k:a.json(result[k],'test') for k in ('dna','timeline','operations')};refs['result']=a.json(result,'test')
    media={'uri':'artifact:sha256:'+'a'*64,'sha256':'a'*64,'kind':'media','object_uri':None}
    b=CalibrationBaseline('baseline_'+result['reference_id'],result['reference_id'],population,result['reference_id'],10000,refs,media)
    registry.append('calibration_baselines',b);return b.to_dict(),result

def review(registry,b,r,verdict='CORRECT',**kwargs):
    return submit_review(registry,b,predictions(r)[0]['observation_id'],human_verdict=verdict,reviewer=kwargs.pop('reviewer','test human'),**kwargs)

def test_prediction_immutable_and_append_only(registry):
    b,r=frozen(registry);original=deepcopy(r);path=registry.root/'objects'/b['artifacts']['result']['sha256'][:2]/b['artifacts']['result']['sha256'];before=path.read_bytes()
    review(registry,b,r,'INCORRECT',corrected_label='HEADLINE');review(registry,b,r,'CORRECT')
    assert len(registry.read('observation_reviews'))==2 and r==original and path.read_bytes()==before
    assert len(validated_view(b,r,registry.read('observation_reviews'))['confirmed_observations'])==1

def test_wrong_partial_unverifiable_and_unreviewed_excluded(registry):
    for i,state in enumerate(['INCORRECT','PARTIAL','UNVERIFIABLE']):
        b,r=frozen(registry,f'ref_{i}');review(registry,b,r,state)
        v=validated_view(b,r,registry.read('observation_reviews'));assert not v['confirmed_observations'] and v['held_observations'][0]['state']==state
    b,r=frozen(registry,'unreviewed');assert not validated_view(b,r,[])['confirmed_observations']

def test_precision_denominator_and_no_fake_recall(registry):
    for i,state in enumerate(['CORRECT','PARTIAL','INCORRECT','UNVERIFIABLE']):
        b,r=frozen(registry,f'ref_{i}');review(registry,b,r,state)
    precision,fp=precision_report(registry.read('observation_reviews'));p=precision['modalities']['Caption/Text']
    assert p['precision']==pytest.approx(1/3) and p['verifiable']==3 and p['unverifiable']==1
    assert p['confidence_buckets']['HIGH']['precision']==pytest.approx(1/3)
    assert precision['recall_available'] is False and 'recall' not in p and fp['causes']=={'other':1}

def test_profile_ignores_unreviewed(registry):
    b,r=frozen(registry);p=profile('DoubleCoverage',[b],{b['baseline_id']:r},[])
    assert p['rules']==[] and p['status']=='INSUFFICIENT_EVIDENCE' and p['median_reviewed_clip_duration_s'] is None

def test_contradictions_not_universal(registry):
    baselines=[];results={}
    for i,zone in enumerate(['near_end']*3+['center']*2):
        b,r=frozen(registry,f'ref_{i}',zone=zone);review(registry,b,r);baselines.append(b);results[b['baseline_id']]=r
    p=profile('DoubleCoverage',baselines,results,registry.read('observation_reviews'))
    rule=next(r for r in p['rules'] if r['value']=='near_end');assert rule['classification']=='CONTRADICTED' and rule['support_count']==3 and rule['contradiction_count']==2
    assert all(i['kind']=='UNKNOWN' for i in instructions(p)['instructions'])

def test_deterministic_support_and_population_separation(registry):
    for i in range(5):
        b,r=frozen(registry,f'ref_{i}');review(registry,b,r)
    b,r=frozen(registry,'anton',population='Anton');review(registry,b,r)
    a=report(registry);assert a==report(registry)
    dc=next(p for p in a['profiles'] if p['population']=='DoubleCoverage');gold=next(p for p in a['profiles'] if p['population']=='Anton')
    assert dc['rules'][0]['sample_count']==5 and gold['rules'][0]['classification']=='STORY_SPECIFIC'
    assert instructions(dc)['instructions'][0]['kind']=='PREFERENCE'
    assert all(not r['universal_rule'] for r in a['cross_reference_patterns']['patterns'])

def test_story_specific_not_promoted(registry):
    b,r=frozen(registry);review(registry,b,r);p=profile('DoubleCoverage',[b],{b['baseline_id']:r},registry.read('observation_reviews'))
    assert p['rules'][0]['classification']=='STORY_SPECIFIC' and instructions(p)['instructions'][0]['value'] is None
    assert instructions(p)['execution_enabled'] is False

def test_review_hash_and_time_validation(registry):
    b,r=frozen(registry)
    with pytest.raises(ValueError):review(registry,b,r,'PARTIAL',corrected_start_ms=9000,corrected_end_ms=12000)
    with pytest.raises(ValueError):review(registry,b,r,'CORRECT',corrected_label='HEADLINE')
    with pytest.raises(ValueError):review(registry,b,r,reviewer='')

def test_registry_rejects_forged_prediction(registry):
    from ideogen_pipeline.dataset_factory.calibration_contracts import MultimodalObservationReviewV1
    b,r=frozen(registry);row=review(registry,b,r);row['review_id']='forged';row['prediction']['role']='HEADLINE'
    with pytest.raises(ValueError):registry.append('observation_reviews',MultimodalObservationReviewV1.from_dict(row))

def test_validated_source_fact_not_rejected_backdoor(registry):
    b,r=frozen(registry);r['operations']={'source_pair_verified':True,'operations':[{'event_id':'remove','type':'REMOVE_SOURCE','start_ms':1000,'end_ms':1000,'source_span':{'start_ms':5000,'end_ms':6000},'verification_state':'VERIFIED'}]}
    r['reference_id']='paired';b,r=save(registry,r)
    assert len(validated_view(b,r,[])['high_trust_source_facts'])==1
    submit_review(registry,b,'Source/Edit operations:remove',human_verdict='INCORRECT',reviewer='test human')
    assert validated_view(b,r,registry.read('observation_reviews'))['high_trust_source_facts']==[]

def test_corrupt_frozen_artifact_rejected(registry):
    b,r=frozen(registry);sha=b['artifacts']['timeline']['sha256'];(registry.root/'objects'/sha[:2]/sha).write_text('{}')
    with pytest.raises(ValueError):baseline_result(registry,b)

def test_portable_manifest_includes_reviews_profiles_baselines(registry):
    b,r=frozen(registry);review(registry,b,r);m=registry.snapshot_manifest()
    assert 'multimodal_observation_reviews_v1.jsonl' in m['collections']
    assert set(ref['sha256'] for ref in b['artifacts'].values())<=set(m['artifact_sha256'])
    fresh=DatasetRegistry(registry.root);assert fresh.read('observation_reviews')==registry.read('observation_reviews')

def test_no_create_or_source_matching_imports():
    import ideogen_pipeline.video_intelligence.calibration as module
    text=Path(module.__file__).read_text()
    assert 'editor_brain' not in text and 'SourceAnalysisStage' not in text and 'match_sources(' not in text

def test_api_review_and_read_only_get(registry,monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend import video_intelligence_calibration_api as api
    monkeypatch.setattr(api,'registry',lambda:registry);b,r=frozen(registry)
    app=FastAPI();app.include_router(api.router);client=TestClient(app)
    before={p.name:p.read_bytes() for p in registry.root.glob('*.jsonl')}
    detail=client.get('/learning/calibration/references/reference_a');assert detail.status_code==200
    blueprint=detail.json()['style_blueprint']
    assert blueprint['caption']['state']=='UNREVIEWED' and blueprint['execution_enabled'] is False
    assert before=={p.name:p.read_bytes() for p in registry.root.glob('*.jsonl')}
    obs=detail.json()['observations'][0];body={k:obs[k] for k in ['observation_id','prediction_sha256']};body.update(baseline_id=b['baseline_id'],human_verdict='CORRECT',reviewer='human')
    assert client.post('/learning/calibration/references/reference_a/reviews',json=body).status_code==201
    confirmed=client.get('/learning/calibration/references/reference_a').json()['style_blueprint']
    assert confirmed['caption']['state']=='HUMAN_CONFIRMED' and confirmed['caption']['review_id']
    body['prediction_sha256']='b'*64;assert client.post('/learning/calibration/references/reference_a/reviews',json=body).status_code==422

def test_freeze_reuses_artifacts_and_is_idempotent(registry,tmp_path):
    from pipeline.benchmark_analyzer_human_calibration_v1 import freeze
    from ideogen_pipeline.dataset_factory.registry import sha256_file
    b,r=frozen(registry);r['provenance']={'media_sha256':'a'*64,'input_refs':{}}
    inputs=tmp_path/'frozen';inputs.mkdir()
    for key,suffix in [('dna','reference_dna_v2'),('timeline','multimodal_editing_timeline_v2'),('operations','observed_edit_operations_v1'),('result','result')]:
        (inputs/f'anton.{suffix}.json').write_text(json.dumps(r if key=='result' else r[key]))
    (inputs/'benchmark.json').write_text(json.dumps({'cases':[{'case':'anton','item_id':'anton','title':'Anton'}]}));(inputs/'selected_items_snapshot.json').write_text('[]')
    before={p.name:sha256_file(p) for p in inputs.iterdir()};first=freeze(registry,inputs);second=freeze(registry,inputs)
    assert first==second and before=={p.name:sha256_file(p) for p in inputs.iterdir()}
    assert first['analyzer_reruns']==0 and not registry.read('observation_reviews')

def test_profiles_persist_and_restart_without_external_analysis(registry):
    from ideogen_pipeline.video_intelligence.calibration import persist_profiles
    for i in range(3):
        b,r=frozen(registry,f'ref_{i}');review(registry,b,r)
    projection=report(registry);persist_profiles(registry,projection['profiles'],review_ids=projection['review_snapshot_ids'])
    first=registry.read('editing_profiles');persist_profiles(registry,projection['profiles'],review_ids=projection['review_snapshot_ids'])
    assert registry.read('editing_profiles')==first
    restored=DatasetRegistry(registry.root);assert report(restored)['profiles']==projection['profiles']
    assert set(first[0]['review_ids'])==set(projection['review_snapshot_ids'])

def test_rejected_source_fact_is_not_explained(registry):
    from ideogen_pipeline.video_intelligence.calibration import reconstruction
    b,r=frozen(registry);r['reference_id']='sourcepair';r['operations']={'source_pair_verified':True,'operations':[{'event_id':'remove','type':'REMOVE_SOURCE','start_ms':1000,'end_ms':1000,'source_span':{'start_ms':2000,'end_ms':3000},'verification_state':'VERIFIED'}]};b,r=save(registry,r)
    submit_review(registry,b,'Source/Edit operations:remove',human_verdict='INCORRECT',reviewer='human')
    assert reconstruction(b,r,registry.read('observation_reviews'))['dimensions']['removed_source_spans']=='INCORRECT'

def test_incomplete_modality_review_does_not_publish_cadence(registry):
    baselines=[];results={}
    for i in range(3):
        b,r=frozen(registry,f'ref_{i}');r['reference_id']=f'expanded_{i}';second=deepcopy(r['text']['observations'][0]);second['event_id']='caption_2';second['start_ms']=1000;second['end_ms']=2000;r['text']['observations'].append(second)
        b,r=save(registry,r);baselines.append(b);results[b['baseline_id']]=r;review(registry,b,r)
    p=profile('DoubleCoverage',baselines,results,registry.read('observation_reviews'))
    assert next(r for r in p['qualified_metrics'] if r['field']=='caption_changes_per_10s')['value'] is None
