from fastapi.testclient import TestClient
import backend.visual_retrieval_benchmark_api as api

URL='/api/system-lab/visual-retrieval-v1/sscd-baseline'


def test_sscd_read_only_and_truth_hidden():
    client=TestClient(api.app);r=client.get(URL)
    assert r.status_code==200,r.text
    data=r.json()
    assert len(data['queries'])==80
    assert 'truth' not in data and 'comparison' not in data and 'branding' not in data
    assert client.post(URL).status_code==405


def test_truth_refuses_unsealed_evaluation(monkeypatch,tmp_path):
    # A real protocol alone cannot authorize answer access.
    import shutil
    for name in ['protocol.json','source_pool.json','query_manifest.json','model_manifest.json']:
        shutil.copyfile(api.SSCD/name,tmp_path/name)
    monkeypatch.setattr(api,'SSCD',tmp_path)
    assert TestClient(api.app).get(URL+'?include_truth=true').status_code==409


def test_unregistered_preview_is_not_decoded():
    assert TestClient(api.app).get('/api/system-lab/visual-retrieval-v1/sscd-frames/not-registered').status_code==404


def test_evaluated_truth_requires_explicit_request():
    if not (api.SSCD/'sealed_evaluation.json').exists():
        import pytest
        pytest.skip('Real run not yet evaluated')
    client=TestClient(api.app)
    assert 'truth' not in client.get(URL).json()
    value=client.get(URL+'?include_truth=true').json()
    assert value['evaluation_available'] and len(value['truth'])==80
    assert sum(t['split']=='HOLDOUT' for t in value['truth'])==31
    q=value['modes']['NO_PRIOR']['rows'][0]['ranked_sources'][0]
    h=value['modes']['NO_PRIOR']['previews'][q['candidate_source_id']+'@'+str(q['candidate_timestamp_ms'])]['sha256']
    image=client.get('/api/system-lab/visual-retrieval-v1/sscd-frames/'+h)
    assert image.status_code==200 and image.headers['content-type']=='image/png'
