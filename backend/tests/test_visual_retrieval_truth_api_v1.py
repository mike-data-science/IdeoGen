from fastapi.testclient import TestClient
from backend.visual_retrieval_benchmark_api import app

API='/api/system-lab/visual-retrieval-v1/truth'


def test_read_only_projection_hides_every_holdout_answer():
    client=TestClient(app);response=client.get(API)
    assert response.status_code==200,response.text
    value=response.json();assert len(value['queries'])==80
    held=[q for q in value['queries'] if q['split']=='HOLDOUT']
    assert len(held)==31 and all(q['state']=='HOLDOUT TRUTH SEALED' for q in held)
    hidden={'truth_level','source_video_id','exact_source_timestamp_ms','region_relation','eligible_metrics','leakage_inspector','approximate_alignment'}
    assert all(not hidden&set(q) for q in held)
    assert any(q.get('truth_level')=='T4_FRAME_OR_REGION_EXACT' for q in value['queries'])
    assert value['retrieval_executed'] is False
    assert client.post(API).status_code==405


def test_invalid_or_missing_seal_is_not_silently_displayed(monkeypatch):
    import ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 as bridge
    def broken():raise ValueError('tampered seal')
    monkeypatch.setattr(bridge,'projection',broken)
    response=TestClient(app).get(API)
    assert response.status_code==409 and 'tampered seal' in response.json()['detail']
