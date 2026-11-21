from fastapi.testclient import TestClient
from backend.visual_retrieval_benchmark_api import app

API='/api/system-lab/visual-retrieval-v1'


def test_foundation_has_recorded_queries_and_no_fake_results():
    client=TestClient(app);response=client.get(API+'/foundation')
    assert response.status_code==200,response.text
    value=response.json()
    assert value['status']=='Benchmark foundation ready'
    assert value['metric_results'] is None and value['eligible_metric_queries']==0
    assert len(value['queries'])==80 and value['dataset_summary']['holdout_query_count']==0
    assert all(q['retrieval_candidates'] is None for q in value['queries'])
    assert all(m['executable'] is False and m['measurements'] is None for m in value['methods'])
    image=client.get(value['queries'][0]['image_url'])
    assert image.status_code==200 and image.headers['content-type']=='image/jpeg'
    assert client.get(API+'/frames/not-recorded').status_code==404
    assert client.post(API+'/foundation').status_code==405
