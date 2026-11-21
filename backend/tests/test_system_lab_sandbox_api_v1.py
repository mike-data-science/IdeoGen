from fastapi.testclient import TestClient
from backend import system_lab_sandbox_api as api
from ideogen_pipeline.system_lab_sandbox.runner import run_experiment
from pipeline.tests.test_system_lab_sandbox_v1 import spec


def test_read_only_catalog_and_real_execution_truth():
    client=TestClient(api.app)
    c=client.get('/api/system-lab/sandbox-v1/catalog').json()
    assert len(c['research_candidates'])>=20
    r=client.get('/api/system-lab/sandbox-v1/execution/reference_534fd99cbeda52').json()
    assert r['state']=='RECORDED_MANIFEST'
    assert all(v['status']!='EXECUTED' for v in r['stages'].values())
    c=client.get('/api/system-lab/sandbox-v1/execution/20261013-091529-77877a').json()
    assert c['stages']['render']['status']=='EXECUTED'
    assert client.get('/api/system-lab/sandbox-v1/execution/not_recorded').json()['state']=='UNKNOWN'


def test_api_allows_only_isolated_runs(tmp_path,monkeypatch):
    monkeypatch.setattr(api,'run_experiment',lambda s:run_experiment(s,execution_root=tmp_path/'system_lab_experiments'))
    monkeypatch.setattr(api,'resolve_run',lambda rid:tmp_path/'system_lab_experiments'/rid)
    client=TestClient(api.app)
    response=client.post('/api/system-lab/sandbox-v1/runs',json=spec())
    assert response.status_code==201,response.text
    body=response.json();assert body['manifest']['exit_status']=='COMPLETED'
    assert body['outputs']['baseline']==body['outputs']['candidate']
    blocked=client.post('/api/system-lab/sandbox-v1/runs',json=spec(),headers={'origin':'https://untrusted.example'})
    assert blocked.status_code==403
    s=spec();s['output_directory']='../../data'
    assert client.post('/api/system-lab/sandbox-v1/runs',json=s).status_code==422
    folder=tmp_path/'system_lab_experiments'/body['manifest']['run_id']
    p=folder/'work/outputs.json';p.chmod(0o644);p.write_text('{}')
    assert client.get('/api/system-lab/sandbox-v1/runs/'+body['manifest']['run_id']).status_code==409
