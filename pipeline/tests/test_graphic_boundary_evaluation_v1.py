"""Synthetic contracts only; these tests never open the real human ledger."""
import json
from pathlib import Path
import pytest
import numpy as np

from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import (
    binary_scores, policy_decision, pixel_summary, footprint_analysis, check_coverage,
    validate_snapshot, dry_run, POLICIES,
)


def test_unknown_is_not_negative_truth_and_abstention_is_explicit():
    scores=binary_scores([(True,True),(False,True),(True,None),(None,True)])
    assert scores['TP']==1 and scores['FP']==1 and scores['FN']==1
    assert scores['truth_unknown']==1 and scores['abstentions']==1
    assert scores['precision']==.5 and scores['recall']==.5


def test_full_holdout_required_controls_can_be_skipped():
    items=[{'candidate_id':'a','split':'HOLDOUT'},{'candidate_id':'b','split':'DEVELOPMENT_CONTROL'}]
    with pytest.raises(ValueError,match='holdout'):check_coverage(items,[])
    assert check_coverage(items,[{'candidate_id':'a','state':'COMPLETE'}])['holdout_complete']==1
    with pytest.raises(ValueError,match='Duplicate'):check_coverage(items,[{'candidate_id':'a','state':'COMPLETE'}]*2)


def test_unfrozen_truth_is_rejected(tmp_path):
    with pytest.raises(ValueError,match='explicitly frozen'):validate_snapshot(tmp_path/'truth.json',tmp_path)


def test_semantic_only_cannot_produce_iou_and_quality_groups_stay_separate():
    rows=[{'truth_quality':'semantic_only','iou':None},
          {'truth_quality':'exact_polygon','iou':.5,'graphic_pixels_masked':2,'overreach_pixels':1,'underreach_pixels':1},
          {'truth_quality':'approximate_polygon','iou':.2,'graphic_pixels_masked':1,'overreach_pixels':2,'underreach_pixels':2}]
    result=pixel_summary(rows)
    assert result['exact_polygon']['compatible_items']==1
    assert result['approximate_polygon']['compatible_items']==1
    assert result['exact_polygon']['iou']==.5 and result['approximate_polygon']['iou']==.2
    assert pixel_summary(rows[:1])['exact_polygon']['iou'] is None


def test_development_controls_cannot_promote():
    result=policy_decision({'DEVELOPMENT_CONTROL':{'perfect':True}},[])
    assert result['decision']=='INSUFFICIENT_EVIDENCE'
    assert result['retrieval_next']['permitted'] is False


def test_descriptor_center_outside_can_still_overlap():
    mask=np.zeros((512,512),bool);mask[200:301,200:301]=True
    groups={p:{'points':np.array([[250.,250.],[195.,250.],[400.,400.]]),'size':np.array([10.,20.,10.]),
               'angle':np.zeros(3),'octave':np.zeros(3),'descriptors':np.zeros((3,32),np.uint8)} for p in POLICIES}
    out=footprint_analysis(groups,mask,np.ones_like(mask),True)
    assert out['current']['center_inside_graphic']==1
    assert out['current']['center_outside_but_footprint_overlaps_graphic']==1
    assert out['current']['fully_outside_graphic']==1
    assert out['current']['descriptor_removed_by_mask']==0


def test_dry_run_cannot_write_real_results(tmp_path):
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import OUTPUT
    with pytest.raises(ValueError,match='real evaluation'):dry_run(OUTPUT)
    result=dry_run(tmp_path/'synthetic')
    assert result['data_kind']=='SYNTHETIC TEST DATA'
    assert result['status']=='NOT REAL BENCHMARK RESULTS'
    assert (tmp_path/'synthetic/evaluation.json').is_file()


def test_policy_metrics_and_gate_are_deterministic():
    values=[(True,True),(False,None),(None,None)]
    assert binary_scores(values)==binary_scores(values)
    assert policy_decision({},[])==policy_decision({},[])


def test_real_evaluation_refuses_incomplete_even_if_partial_freeze_exists(tmp_path):
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_fixture_v1 import fixture
    store,snapshot=fixture(tmp_path/'partial',complete=False)
    with pytest.raises(ValueError,match='holdout'):validate_snapshot(snapshot,store.root)


def test_prediction_mismatch_checked_before_truth_access(tmp_path):
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_fixture_v1 import fixture
    from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import file_hash
    fixture(tmp_path/'sealed')
    root=tmp_path/'sealed';snapshot=root/'freeze/truth.json'
    # Both are corrupt: prediction failure must be reported before attempting JSON truth access.
    (root/'current.png').write_bytes(b'changed')
    snapshot.chmod(0o644);snapshot.write_text('NOT JSON')
    with pytest.raises(ValueError,match='prediction/input changed'):validate_snapshot(snapshot,root/'private')


def test_ledger_changed_after_freeze_refuses_evaluation(tmp_path):
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_fixture_v1 import fixture
    fixture(tmp_path/'sealed');root=tmp_path/'sealed'
    with (root/'private/reviews.jsonl').open('a') as stream:stream.write('\n')
    with pytest.raises(ValueError,match='changed after freeze'):validate_snapshot(root/'freeze/truth.json',root/'private')


def test_physical_scene_false_mask_is_counted_and_truth_is_not_exported(tmp_path):
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_fixture_v1 import fixture
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import score,write_results
    manifest,frozen,coverage=fixture(tmp_path/'inputs')
    result=score(manifest,frozen,coverage)
    assert result['groups']['HOLDOUT']['current']['physical_scene']['false_mask_rate']==1
    assert result['groups']['HOLDOUT']['unmasked']['physical_scene']['false_mask_rate']==0
    assert result['groups']['HOLDOUT']['current']['geometry']['false_source_claims'] is None
    result.update(data_kind='SYNTHETIC TEST DATA',status='NOT REAL BENCHMARK RESULTS')
    write_results(result,tmp_path/'outputs')
    text=(tmp_path/'outputs/evaluation.json').read_text()
    assert 'private_rows' not in text and 'polygon' not in json.dumps(json.loads(text).get('per_item',[]))
    assert result['decision']['decision']=='INSUFFICIENT_EVIDENCE'


def test_frozen_policies_previous_reviews_and_production_unchanged():
    from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import ROOT,file_hash
    audit=json.loads((ROOT/'artifacts/graphic_boundary_evaluation_v1/input_audit.json').read_text())
    for path,expected in audit['protected'].items():assert file_hash(ROOT/path)==expected,path


def test_real_scoring_never_extracts_or_refits_features(tmp_path,monkeypatch):
    import cv2
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_fixture_v1 import fixture
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import score
    inputs=fixture(tmp_path/'inputs')
    def forbidden(*a,**k):raise AssertionError('No new feature extraction/fitting during evaluation')
    monkeypatch.setattr(cv2,'ORB_create',forbidden)
    monkeypatch.setattr(cv2,'estimateAffinePartial2D',forbidden)
    monkeypatch.setattr(cv2,'findHomography',forbidden)
    assert score(*inputs)['models_or_ORB_executed'] is False


def test_each_decision_branch_requires_independent_supported_truth():
    from copy import deepcopy
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import GATE
    p={'positive_families':2,'negative_families':2,
       'mask_decision':{'positive_truth':5},'physical_scene':{'eligible_items':10,'false_mask_rate':0},
       'pixels':{'exact_polygon':{'compatible_items':5,'compatible_families':2,'precision':1.,'recall':.9},'approximate_polygon':{'compatible_items':0,'compatible_families':0,'precision':None,'recall':None}},
       'temporal_identity':{'known_items':5,'value':1.},'geometry':{'source_items':10,'inserted_items':10,'false_source_claims':0,'source_recovered':10},
       'scene_descriptor_loss_fraction':.001}
    groups={'HOLDOUT':{'current':deepcopy(p),'eroded':deepcopy(p)}}
    assert policy_decision(groups,[])['decision']=='KEEP_CURRENT_EXPERIMENTAL'
    groups['HOLDOUT']['eroded']['scene_descriptor_loss_fraction']=0
    assert policy_decision(groups,[])['decision']=='PROMOTE_ERODED'
    groups['HOLDOUT']['eroded']['scene_descriptor_loss_fraction']=.001
    for pol in groups['HOLDOUT'].values():pol['geometry']['source_recovered']=8
    assert policy_decision(groups,[])['decision']=='RUN_RETRIEVAL_BENCHMARK_NEXT'
    for pol in groups['HOLDOUT'].values():pol['physical_scene']['false_mask_rate']=.1
    assert policy_decision(groups,[])['decision']=='REJECT_MASKING_APPROACH'
    for pol in groups['HOLDOUT'].values():pol['negative_families']=1
    assert policy_decision(groups,[])['decision']=='INSUFFICIENT_EVIDENCE'


def test_old_cli_also_refuses_partial_final_truth(tmp_path):
    import subprocess,sys,os
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_fixture_v1 import fixture
    store,snapshot=fixture(tmp_path/'partial',complete=False)
    result=subprocess.run([sys.executable,'scripts/evaluate_graphic_boundary_truth_v1.py','--snapshot',str(snapshot),'--output',str(tmp_path/'private-evaluation.json'),'--ledger-root',str(store.root)],capture_output=True,text=True,env={**os.environ,'PYTHONPATH':'pipeline:.'})
    assert result.returncode!=0 and 'holdout' in result.stderr
    assert not (tmp_path/'private-evaluation.json').exists()


def test_duplicate_or_unpinned_frozen_predictions_are_rejected(tmp_path):
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_fixture_v1 import fixture
    from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import file_hash
    fixture(tmp_path/'sealed');root=tmp_path/'sealed'
    seal=root/'prediction_seal.json';value=json.loads(seal.read_text());value['hashes']={}
    seal.chmod(0o644);seal.write_text(json.dumps(value))
    m=root/'review_manifest.json';manifest=json.loads(m.read_text());manifest['prediction_seal']['sha256']=file_hash(seal)
    m.chmod(0o644);m.write_text(json.dumps(manifest))
    metadata=root/'freeze/manifest.json';meta=json.loads(metadata.read_text());meta['manifest_sha256']=file_hash(m)
    metadata.chmod(0o644);metadata.write_text(json.dumps(meta))
    with pytest.raises(ValueError,match='Unpinned'):validate_snapshot(root/'freeze/truth.json',root/'private')


def test_full_policy_metrics_are_deterministic(tmp_path):
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_fixture_v1 import fixture
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import score
    inputs=fixture(tmp_path/'inputs')
    assert score(*inputs)==score(*inputs)
