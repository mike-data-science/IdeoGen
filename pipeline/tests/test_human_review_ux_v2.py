from copy import deepcopy
from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_analyzer_human_calibration_v1 import frozen, review
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
from backend import video_intelligence_calibration_api as api


def test_teaching_projection_read_only_and_counts_all_verdicts(tmp_path, monkeypatch):
    reg = DatasetRegistry(tmp_path/'registry')
    for index in range(12):
        b, result = frozen(reg, f'reference_{index}')
        if index < 2: review(reg, b, result, 'CORRECT' if index == 0 else 'UNVERIFIABLE')
    before = {str(p): p.read_bytes() for p in reg.root.rglob('*') if p.is_file()}
    monkeypatch.setattr(api, 'registry', lambda: reg)
    app = FastAPI(); app.include_router(api.router); client = TestClient(app)
    first = client.get('/learning/calibration/teaching'); second = client.get('/learning/calibration/teaching')
    assert first.status_code == 200 and first.json() == second.json()
    queue = first.json()['queue']
    assert len(queue) == 12 and sum(r['reviewed'] for r in queue) == 2 and sum(r['confirmed'] for r in queue) == 1
    assert before == {str(p): p.read_bytes() for p in reg.root.rglob('*') if p.is_file()}
    assert reg.read('learned_styles') == []


def test_teaching_does_not_count_stale_prediction_review(tmp_path, monkeypatch):
    reg = DatasetRegistry(tmp_path/'registry'); b, result = frozen(reg)
    saved = review(reg, b, result)
    original = reg.read
    def read(collection):
        rows = deepcopy(original(collection))
        if collection == 'observation_reviews': rows[0]['prediction_sha256'] = 'f'*64
        return rows
    monkeypatch.setattr(reg, 'read', read); monkeypatch.setattr(api, 'registry', lambda: reg)
    assert api.teaching_queue()['queue'][0]['reviewed'] == 0
