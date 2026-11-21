import shutil
import pytest
from fastapi.testclient import TestClient
import backend.visual_retrieval_benchmark_api as api

URL='/api/system-lab/visual-retrieval-v1/temporal-localization'


def test_projection_is_get_only_and_hides_individual_truth():
    client=TestClient(api.app);r=client.get(URL)
    assert r.status_code==200,r.text
    value=r.json();assert len(value['queries'])==80
    assert 'truth' not in value and 'failure_cases' not in value
    assert 'point_rows' not in str(value.get('metrics'))
    assert 'rows' not in str(value.get('geometry'))
    assert client.post(URL).status_code==405


def test_unsealed_truth_refused(monkeypatch,tmp_path):
    for n in ['protocol.json','query_manifest.json']:shutil.copyfile(api.TEMPORAL/n,tmp_path/n)
    monkeypatch.setattr(api,'TEMPORAL',tmp_path)
    assert TestClient(api.app).get(URL+'?include_truth=true').status_code==409


def test_unknown_image_never_decodes_media():
    assert TestClient(api.app).get('/api/system-lab/visual-retrieval-v1/temporal-frames/not-recorded').status_code==404


def test_evaluated_reveal_and_real_preview():
    if not (api.TEMPORAL/'sealed_evaluation.json').exists():pytest.skip('Truth not joined yet')
    client=TestClient(api.app);value=client.get(URL+'?include_truth=true').json()
    assert len(value['truth'])==80 and sum(t['split']=='HOLDOUT' for t in value['truth'])==31
    image=next(iter(value['previews'].values()))['sha256']
    r=client.get('/api/system-lab/visual-retrieval-v1/temporal-frames/'+image)
    assert r.status_code==200 and r.headers['content-type']=='image/png'
