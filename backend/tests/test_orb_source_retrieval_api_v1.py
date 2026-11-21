from fastapi.testclient import TestClient
from backend.visual_retrieval_benchmark_api import app
API='/api/system-lab/visual-retrieval-v1'

def test_orb_projection_is_read_only_and_default_hides_truth():
 response=TestClient(app).get(API+'/orb-baseline');assert response.status_code==200,response.text
 data=response.json();assert data['source_pool_count']==10 and len(data['queries'])==80
 assert 'truth' not in data and data['retrieval_results_are_provenance_claims'] is False
 assert TestClient(app).post(API+'/orb-baseline').status_code==405

def test_truth_cannot_be_loaded_before_valid_evaluation(monkeypatch):
 import backend.visual_retrieval_benchmark_api as api
 monkeypatch.setattr(api,'orb_bundle',lambda:{'evaluation_available':False})
 assert TestClient(app).get(API+'/orb-baseline?include_truth=true').status_code==409

def test_evaluated_truth_and_real_inspection_require_explicit_request():
 client=TestClient(app);default=client.get(API+'/orb-baseline').json()
 assert default['evaluation_available'] and 'inspection_case' not in default
 value=client.get(API+'/orb-baseline?include_truth=true').json()
 assert len(value['truth'])==80 and sum(t['split']=='HOLDOUT' for t in value['truth'])==31
 assert value['inspection_case']['supported_class']=='REUSABLE_ARTWORK_CORRESPONDENCE'
 image=client.get(value['inspection_case']['image_url'])
 assert image.status_code==200 and image.headers['content-type']=='image/png'
