import json
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from backend.graphic_boundary_truth_api import app
from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_fixture_v1 import fixture
from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import evaluate

API='/api/system-lab/graphic-boundary-truth-v1/evaluation'


def test_waiting_page_has_counts_but_no_metrics(tmp_path):
    with patch.dict('os.environ',{'IDEOGEN_GRAPHIC_TRUTH_ROOT':str(tmp_path/'empty'),'IDEOGEN_GRAPHIC_EVALUATION_ROOT':str(tmp_path/'no-results')}):
        response=TestClient(app).get(API+'/status?reviewer=Mike')
        assert response.status_code==200
        body=response.json()
        assert body['status']=='WAITING_FOR_HUMAN_REVIEW'
        assert body['progress']=={'completed':0,'total':49,'holdout_complete':0,'holdout_required':36}
        assert body['evaluation'] is None
        assert TestClient(app).get(API+'/items/brett_lovable_r0c0').status_code==409
        assert not (tmp_path/'empty').exists()


def test_result_page_reads_only_sealed_frozen_result_and_rejects_stale_ledger(tmp_path):
    fixture(tmp_path/'synthetic-input')
    root=tmp_path/'synthetic-input';out=tmp_path/'synthetic-output'
    evaluate(root/'freeze/truth.json',root/'private',out)
    env={'IDEOGEN_GRAPHIC_TRUTH_ROOT':str(root/'private'),
         'IDEOGEN_GRAPHIC_TRUTH_MANIFEST':str(root/'review_manifest.json'),
         'IDEOGEN_GRAPHIC_EVALUATION_ROOT':str(out)}
    with patch.dict('os.environ',env):
        client=TestClient(app)
        status=client.get(API+'/status?reviewer=Synthetic%20reviewer')
        assert status.status_code==200,status.text
        assert status.json()['status']=='EVALUATED'
        assert client.get(API+'/items/synthetic_0?reviewer=Synthetic%20reviewer').json()['review']['boundary']['polygon']
        assert client.post(API+'/status').status_code==405
        with (root/'private/reviews.jsonl').open('a') as stream:stream.write('\n')
        assert client.get(API+'/status?reviewer=Synthetic%20reviewer').status_code==409
