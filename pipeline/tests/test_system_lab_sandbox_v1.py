import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import pytest
from ideogen_pipeline.system_lab_sandbox.registry import ROOT,catalog
from ideogen_pipeline.system_lab_sandbox.contracts import experiment_spec,node_contract,implementation_registry,architecture_diff,architecture_snapshot,compare_outputs,digest
from ideogen_pipeline.system_lab_sandbox.runner import run_experiment

@pytest.fixture(scope='module')
def registered():return catalog()

def spec(node='provenance_temporal',mode='CACHED_ONLY'):
    return {'schema_version':'ExperimentSpecV1','experiment_id':'test_replay','name':'Saved evidence replay','target_node':node,'baseline_implementation':node+'_v1','candidate_implementation':node+'_v1','dataset_or_runs':['e2_all'],'input_artifact_selection':'REGISTERED_PINNED_INPUTS','truth_version':json.loads((ROOT/'data/experiments/regional_visual_ground_truth_v1/ground_truth_manifest.json').read_text())['benchmark_version'] if node=='provenance_evaluator' else None,'metrics':['output_agreement'],'resource_limits':{'wall_seconds':30,'memory_mb':512,'cpu_seconds':15,'gpu':False},'seed':0,'execution_mode':mode,'output_directory':'artifacts/system_lab_experiments','created_from_system_lab':False}

def test_contract_registry_and_readiness(registered):
    assert len(registered['nodes'])>=19
    for n in registered['nodes']:assert node_contract(n)==n
    implementation_registry(registered['implementations'])
    assert {n['id'] for n in registered['nodes'] if n['readiness']=='SANDBOX_READY'}=={'provenance_temporal','provenance_evaluator'}
    sscd=next(i for i in registered['implementations'] if i['id']=='sscd_faiss_v1')
    assert (sscd['status'],sscd['availability'],sscd['benchmark_status'],sscd['executable'])==('RESEARCH_CANDIDATE','NOT_INSTALLED','NOT_TESTED',False)

@pytest.mark.parametrize('key,value',[('output_directory','/tmp/escape'),('target_node','unknown'),('input_artifact_selection','/etc/passwd'),('production_replace',True),('seed',True),('metrics',['made_up_accuracy']),('resource_limits',None)])
def test_spec_rejects_unsafe_fields(registered,key,value):
    s=spec();s[key]=value
    with pytest.raises(ValueError):experiment_spec(s,registered)

def test_snapshot_diff_changes_retrieval_not_verifier(registered):
    a,b=registered['architecture_snapshot'],registered['candidate_snapshot'];d=architecture_diff(a,b)
    assert [n['node'] for n in d['changed_nodes']]==['source_retrieval']
    assert 'geometric_verification' in d['unchanged_nodes'];assert not d['execution_claim']
    assert a==architecture_snapshot(registered['nodes'],registered['implementations'],a['edges'])
    assert b['snapshot_id']!=a['snapshot_id']

def test_unknown_metrics_are_not_synthetic_zero():
    c=compare_outputs({'x':1},{'x':1});assert c['precision']=={'state':'UNKNOWN','value':None}
    assert c['output_agreement']['value']==1 and c['decision']=='KEEP_BASELINE'
    assert compare_outputs([],['x'])['decision']=='NEEDS_MORE_DATA'

def test_actual_landlock_blocks_external_writes_network_and_subprocess(tmp_path):
    work=tmp_path/'work';work.mkdir();outside=tmp_path/'protected';outside.write_text('keep')
    code="""
import sys,socket,subprocess
from pathlib import Path
from ideogen_pipeline.system_lab_sandbox.isolation import confine
confine(Path(sys.argv[1]));Path(sys.argv[1],'allowed').write_text('yes')
for operation in [lambda:Path(sys.argv[2]).write_text('bad'),lambda:socket.socket(),lambda:subprocess.run(['/bin/true'])]:
 try:operation()
 except PermissionError:pass
 else:raise AssertionError('isolation bypass')
"""
    p=subprocess.run([sys.executable,'-B','-c',code,str(work),str(outside)],env={**os.environ,'PYTHONPATH':str(ROOT/'pipeline'),'PYTHONDONTWRITEBYTECODE':'1'},capture_output=True,text=True)
    assert p.returncode==0,p.stderr;assert outside.read_text()=='keep';assert (work/'allowed').read_text()=='yes'

@pytest.mark.parametrize('node',['provenance_temporal','provenance_evaluator'])
def test_safe_cached_replay_and_immutable_artifact_hashes(tmp_path,node,monkeypatch):
    if node=='provenance_evaluator':
        # This case tests unreviewed replay, independently of live human progress.
        ledger=(ROOT/'data/experiments/regional_visual_ground_truth_v1/reviews.jsonl').resolve()
        original=Path.read_bytes
        monkeypatch.setattr(Path,'read_bytes',lambda path:b'' if path.resolve()==ledger else original(path))
    m=run_experiment(spec(node),execution_root=tmp_path/'system_lab_experiments')
    assert m['exit_status']=='COMPLETED',m['errors']
    assert m['comparison']['output_agreement']['value']==1
    assert m['decision']=='KEEP_BASELINE';assert m['device']=='CPU';assert m['vram_bytes'] is None
    folder=tmp_path/'system_lab_experiments'/m['run_id']
    for r in m['output_artifacts']:assert hashlib.sha256((folder/r['path']).read_bytes()).hexdigest()==r['sha256']
    assert folder.stat().st_mode&0o222==0
    assert (folder/'manifest.json').stat().st_mode&0o222==0
    second=run_experiment(spec(node),execution_root=tmp_path/'system_lab_experiments')
    assert second['run_id']!=m['run_id']
    assert second['node_contract_sha256']==m['node_contract_sha256']
    assert second['pinned_input_sha256']==m['pinned_input_sha256']
    if node=='provenance_evaluator':
        assert next(a for a in m['input_artifacts'] if a['path'].endswith('/reviews.jsonl'))['sha256']==hashlib.sha256(b'').hexdigest()
        for method in m['comparison']['quality_metrics'].values():assert method['precision']['value'] is None

def test_candidate_preparation_never_executes_or_downloads(tmp_path):
    s=spec('source_retrieval','DRY_RUN');s['candidate_implementation']='sscd_faiss_v1';s['metrics']=['top_1_recall']
    m=run_experiment(s,execution_root=tmp_path/'system_lab_experiments')
    assert m['exit_status']=='PREPARED';assert m['comparison']['output_agreement']['value'] is None
    assert m['device'] is None and m['isolation'] is None
    s['execution_mode']='LOCAL_EXECUTION'
    with pytest.raises(ValueError,match='NOT_REPLAYABLE'):run_experiment(s,execution_root=tmp_path/'system_lab_experiments')

def test_experiment_namespace_cannot_be_symlink(tmp_path):
    (tmp_path/'outside').mkdir();(tmp_path/'system_lab_experiments').symlink_to(tmp_path/'outside',target_is_directory=True)
    with pytest.raises(ValueError,match='symlink'):run_experiment(spec(),execution_root=tmp_path/'system_lab_experiments')

def test_node_contract_rejects_missing_boundary(registered):
    n=copy.deepcopy(registered['nodes'][0]);n['input_contract']=[]
    with pytest.raises(ValueError,match='boundary'):node_contract(n)


def test_unsupported_isolation_fails_closed(monkeypatch,tmp_path):
    from ideogen_pipeline.system_lab_sandbox import isolation
    monkeypatch.setattr(isolation.platform,'system',lambda:'unsupported')
    with pytest.raises(RuntimeError,match='unavailable'):isolation.confine(tmp_path)


def test_worker_failure_is_saved_not_reported_as_completed(monkeypatch,tmp_path):
    import ideogen_pipeline.system_lab_sandbox.runner as runner
    monkeypatch.setattr(runner.subprocess,'run',lambda *a,**k:subprocess.CompletedProcess([],2,b'',b'Permission denied: attempted external write'))
    m=runner.run_experiment(spec(),execution_root=tmp_path/'system_lab_experiments')
    assert m['exit_status']=='FAILED' and m['decision']=='FAILED'
    assert m['comparison'] is None and 'Permission denied' in m['errors'][0]
    from ideogen_pipeline.run_evidence_manifest import validate_manifest
    folder=tmp_path/'system_lab_experiments'/m['run_id']
    validate_manifest(json.loads((folder/'run_evidence_manifest.json').read_text()))
    assert (folder/'manifest.json').is_file()


def test_source_bytes_are_pinned_in_manifest(tmp_path):
    m=run_experiment(spec(),execution_root=tmp_path/'system_lab_experiments')
    assert m['implementation_source_closure']
    for row in m['implementation_source_closure']:
        assert hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest()==row['sha256']
    assert m['manifest_sha256']==digest({k:v for k,v in m.items() if k!='manifest_sha256'})


def test_stale_service_cannot_claim_new_source_bytes(monkeypatch,tmp_path):
    import ideogen_pipeline.system_lab_sandbox.runner as runner
    monkeypatch.setattr(runner,'LOADED_SOURCE_HASHES',{str(Path(runner.__file__)):'0'*64})
    with pytest.raises(ValueError,match='restart the service'):runner.run_experiment(spec(),execution_root=tmp_path/'system_lab_experiments')
    assert not (tmp_path/'system_lab_experiments').exists()
