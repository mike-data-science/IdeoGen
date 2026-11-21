import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from backend.graphic_boundary_truth_api import app


@pytest.fixture
def client(tmp_path):
    with patch.dict('os.environ',{'IDEOGEN_GRAPHIC_TRUTH_ROOT':str(tmp_path/'private')}):
        yield TestClient(app)


API='/api/system-lab/graphic-boundary-truth-v1'
ITEM='brett_lovable_r0c0'


def submit(client,action,revision,payload):
    return client.post(f'{API}/items/{ITEM}/reviews',json={'reviewer':'Fixture reviewer','action':action,'revision':revision,'payload':payload})


def test_machine_answers_and_masks_hidden_until_final_save(client):
    root=Path(__file__).resolve().parents[2];manifest=json.loads((root/'artifacts/graphic_boundary_truth_v1/review_manifest.json').read_text())
    mask=manifest['items'][0]['machine']['masks']['current']['asset_id']
    detail=client.get(f'{API}/items/{ITEM}?reviewer=Fixture%20reviewer').json()
    assert 'machine' not in detail and 'control_role' not in detail
    assert client.get(f'{API}/items/{ITEM}/assets/{mask}?reviewer=Fixture%20reviewer').status_code==403
    assert submit(client,'SEMANTIC',0,{'semantic_class':'PERSON','machine':{}}).status_code==422
    assert submit(client,'SEMANTIC',0,{'semantic_class':'PERSON'}).status_code==201
    assert 'machine' not in client.get(f'{API}/items/{ITEM}?reviewer=Fixture%20reviewer').json()
    assert client.get(f'{API}/items/{ITEM}/assets/{mask}?reviewer=Fixture%20reviewer').status_code==403
    payload={'mask_decision':'DO_NOT_MASK','boundary_type':'semantic_only','temporal_identity':'UNKNOWN','screen_locked':'UNKNOWN','confidence':'HIGH'}
    assert submit(client,'COMPLETE',1,payload).status_code==201
    assert 'machine' in client.get(f'{API}/items/{ITEM}?reviewer=Fixture%20reviewer').json()
    assert client.get(f'{API}/items/{ITEM}/assets/{mask}?reviewer=Fixture%20reviewer').status_code==200


def test_queue_progress_skip_and_context_are_real(client):
    before=client.get(API+'/queue?reviewer=Fixture%20reviewer').json()
    assert before['total']==49 and before['completed']==0
    assert sum(i['split']=='HOLDOUT' for i in before['items'])==36
    assert submit(client,'SKIP',0,{}).status_code==201
    after=client.get(API+'/queue?reviewer=Fixture%20reviewer').json()
    assert after['skipped']==1 and after['completed']==0
    item=client.get(f'{API}/items/{ITEM}?reviewer=Fixture%20reviewer').json()
    assert [f['delta_ms'] for f in item['frames']]==[-500,-250,0,250,500]
    assert all(f['image_id'] for f in item['frames'])


def test_cross_origin_write_and_path_traversal_denied(client):
    result=client.post(f'{API}/items/{ITEM}/reviews',headers={'Origin':'https://unrelated.example'},json={'reviewer':'X','action':'SKIP','revision':0,'payload':{}})
    assert result.status_code==403
    assert client.get(f'{API}/items/{ITEM}/assets/not-pinned').status_code==403
