import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import Store, canonical, validate_boundary, pixel_scores, freeze


@pytest.fixture
def store(tmp_path):
    manifest={'version':'graphic_boundary_human_truth_v1','prediction_sealed_at':'2020-01-01T00:00:00+00:00','items':[{'candidate_id':'one','source_family':'fixture','split':'HOLDOUT','frame_id':'frame:1000','timestamp_ms':1000,'bbox':[.1,.1,.7,.7],'title':'Object in highlighted region','shape':[100,100,3],'frames':[],'machine':{'semantic':'UNKNOWN','secret_score':.99}}]}
    p=tmp_path/'manifest.json';p.write_text(json.dumps(manifest));return Store(p,tmp_path/'private')


def test_blind_save_has_no_machine_and_is_immutable(store):
    assert 'machine' not in store.public('one','Mike')
    row=store.submit('one','Mike','SEMANTIC',0,{'semantic_class':'CANNOT_TELL'})
    assert 'machine' not in row and 'secret_score' not in canonical(row)
    assert row['blind_phase']['semantic_class']=='CANNOT_TELL'
    with pytest.raises(ValueError):store.submit('one','Mike','SEMANTIC',1,{'semantic_class':'GRAPHIC'})
    with pytest.raises(ValueError):store.submit('one','Mike','COMPLETE',1,{'semantic_class':'GRAPHIC'})


def test_complete_resume_unknown_high_and_no_auto_mask(store):
    store.submit('one','Mike','SEMANTIC',0,{'semantic_class':'GRAPHIC'})
    assert store.public('one','Mike')['review']['mask_decision'] is None
    row=store.submit('one','Mike','COMPLETE',1,{'mask_decision':'UNKNOWN','boundary_type':'unknown','temporal_identity':'UNKNOWN','screen_locked':'UNKNOWN','temporal_flags':['uncertain'],'confidence':'HIGH'})
    assert row['confidence']=='HIGH' and row['mask_decision']=='UNKNOWN'
    fresh=Store(store.manifest_path,store.root)
    assert fresh.queue('Mike')['completed']==1
    assert fresh.public('one','Mike')['machine']['semantic']=='UNKNOWN'


def test_skip_persists_without_becoming_truth(store):
    row=store.submit('one','Mike','SKIP',0,{})
    assert row['state']=='SKIPPED' and row['semantic_class'] is None
    assert Store(store.manifest_path,store.root).queue('Mike')['completed']==0
    store.submit('one','Mike','SEMANTIC',1,{'semantic_class':'PHYSICAL_OBJECT'})


def test_revision_conflict_and_private_root(store):
    store.submit('one','Mike','SEMANTIC',0,{'semantic_class':'PERSON'})
    with pytest.raises(ValueError,match='another tab'):store.submit('one','Mike','SKIP',0,{})
    assert store.root.name=='private'


def test_polygon_validation_and_deterministic_serialization():
    b={'boundary_type':'approximate_polygon','polygon':[[.2,.2],[.7,.2],[.7,.7],[.2,.7]],'outside_polygon':'UNKNOWN'}
    assert canonical(validate_boundary(b,[0,0,1,1]))==canonical(validate_boundary(dict(reversed(list(b.items()))),[0,0,1,1]))
    with pytest.raises(ValueError):validate_boundary({**b,'polygon':[[0,0],[1,1]]},[0,0,1,1])
    with pytest.raises(ValueError):validate_boundary({**b,'polygon':[[0,0],[1,1],[0,1],[1,0]]},[0,0,1,1])


def test_semantic_box_and_unknown_are_not_pixel_truth():
    mask=np.ones((100,100),bool)
    for kind in ['semantic_only','box_only','unknown']:
        result=pixel_scores(mask,{'boundary_type':kind,'bbox':[0,0,1,1],'outside_polygon':'SCENE_CHECKED'},[0,0,1,1])
        assert result['iou'] is result['precision'] is result['recall'] is None


def test_conservative_polygon_does_not_invent_scene_outside():
    truth={'boundary_type':'approximate_polygon','polygon':[[.2,.2],[.6,.2],[.6,.6],[.2,.6]],'outside_polygon':'UNKNOWN'}
    assert pixel_scores(np.ones((100,100),bool),truth,[0,0,1,1])['precision'] is None
    scores=pixel_scores(np.ones((100,100),bool),{**truth,'outside_polygon':'SCENE_CHECKED'},[0,0,1,1])
    assert 0<scores['precision']<1 and scores['truth_quality']=='approximate_polygon'


def test_freeze_requires_completion_and_is_explicit(store):
    with pytest.raises(ValueError):freeze(store,'Mike',store.root/'freeze')
    assert not (store.root/'freeze').exists()


def test_worker_cannot_read_new_ledger(tmp_path):
    ledger=tmp_path/'human_reviews'/'reviews.jsonl';ledger.parent.mkdir();ledger.write_text('private')
    program="""from pathlib import Path
from run_reusable_graphic_verifier_v1 import read_guard
read_guard([],Path(%r))
try:Path(%r).read_text()
except PermissionError:pass
else:raise AssertionError('Human ledger leaked')
"""%(str(tmp_path/'worker'),str(ledger))
    result=subprocess.run([sys.executable,'-c',program],env={**__import__('os').environ,'PYTHONPATH':'pipeline:scripts'},capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_frozen_evaluation_uses_only_compatible_truth(store):
    import cv2
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
    from evaluate_graphic_boundary_truth_v1 import evaluate
    mask=store.root.parent/'mask.png';cv2.imwrite(str(mask),np.ones((100,100),np.uint8)*255)
    manifest=store.manifest;manifest['assets']={'mask':{'path':str(mask)}}
    manifest['items'][0]['machine']={'semantic':'CONFIRMED_GRAPHIC_OVERLAY','masks':{p:{'asset_id':'mask'} for p in ['current','eroded','expanded']},'orb':None}
    store.manifest_path.write_text(json.dumps(manifest))
    store=Store(store.manifest_path,store.root)
    store.submit('one','Mike','SEMANTIC',0,{'semantic_class':'GRAPHIC'})
    payload={'mask_decision':'MASK','boundary_type':'approximate_polygon','boundary_action':'REDRAW','polygon':[[.2,.2],[.6,.2],[.6,.6],[.2,.6]],'outside_polygon':'SCENE_CHECKED','temporal_identity':'SAME','screen_locked':'YES','confidence':'HIGH'}
    store.submit('one','Mike','COMPLETE',1,payload)
    freeze(store,'Mike',store.root/'freeze')
    result=evaluate(store.root/'freeze/truth.json')
    values=result['groups']['HOLDOUT']['policies']['current']['pixel_quality_groups']
    assert values['exact_polygon']['compatible_items']==0
    assert values['approximate_polygon']['compatible_items']==1
    assert 0<values['approximate_polygon']['iou']<1
    assert result['models_or_ORB_executed'] is False


def test_frozen_inputs_and_previous_reviews_unchanged():
    root=Path(__file__).resolve().parents[2];audit=json.loads((root/'artifacts/graphic_boundary_truth_v1/input_audit.json').read_text())
    from hashlib import sha256
    for path,digest in audit['protected'].items():assert sha256((root/path).read_bytes()).hexdigest()==digest,path


def test_saving_never_extracts_features_or_runs_evaluation(store,monkeypatch):
    import cv2
    monkeypatch.setattr(cv2,'ORB_create',lambda *a,**k: (_ for _ in ()).throw(AssertionError('ORB called on human save')))
    store.submit('one','Mike','SEMANTIC',0,{'semantic_class':'CANNOT_TELL'})
    store.submit('one','Mike','COMPLETE',1,{'mask_decision':'UNKNOWN','boundary_type':'unknown','temporal_identity':'UNKNOWN','screen_locked':'UNKNOWN','confidence':'HIGH'})
    assert not (store.root/'freezes').exists()


def test_manifest_contains_all_frozen_proposals_and_negative_controls():
    root=Path(__file__).resolve().parents[2]
    manifest=json.loads((root/'artifacts/graphic_boundary_truth_v1/review_manifest.json').read_text())
    old=json.loads((root/'artifacts/graphic_mask_holdout_truth_v1/review_items.json').read_text())['items']
    items=manifest['items'];hold={i['candidate_id']:i for i in items if i['split']=='HOLDOUT'}
    assert len(items)==49 and len(hold)==36
    for item in old:assert hold[item['item_id']]['frame_id']==item['frame_id'] and hold[item['item_id']]['bbox']==item['bbox']
    roles={i['control_role'] for i in items if i['split']=='DEVELOPMENT_CONTROL'}
    assert {'face','microphone','plant','garment','chair','background'}<=roles


def test_final_truth_seals_before_reveal_and_preserves_history(store):
    first=store.submit('one','Mike','SEMANTIC',0,{'semantic_class':'PERSON'})
    payload={'mask_decision':'DO_NOT_MASK','boundary_type':'semantic_only','temporal_identity':'SAME','screen_locked':'NO','confidence':'HIGH'}
    second=store.submit('one','Mike','COMPLETE',1,payload)
    with pytest.raises(ValueError,match='sealed before machine'):store.submit('one','Mike','COMPLETE',2,{**payload,'confidence':'MEDIUM'})
    assert store.rows()[0]==first and store.rows()[1]==second
    assert len(store.rows())==2 and second['blind_phase']==first['blind_phase'] and second['previous_review_id']==first['review_id']


def test_proposal_is_never_implicitly_accepted_as_a_boundary(store):
    store.submit('one','Mike','SEMANTIC',0,{'semantic_class':'GRAPHIC'})
    payload={'mask_decision':'MASK','boundary_type':'box_only','bbox':[.1,.1,.7,.7],'temporal_identity':'UNKNOWN','screen_locked':'UNKNOWN','confidence':'HIGH'}
    with pytest.raises(ValueError,match='Explicitly accept'):store.submit('one','Mike','COMPLETE',1,payload)
    assert store.submit('one','Mike','COMPLETE',1,{**payload,'boundary_action':'ACCEPT'})['boundary']['boundary_type']=='box_only'
