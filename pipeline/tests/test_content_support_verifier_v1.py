"""Isolated CPU geometry and frozen-input contract checks."""
import copy
import json
from pathlib import Path

import cv2
import numpy as np

from ideogen_pipeline.visual_provenance import content_support_verifier_v1 as c
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import measure

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'artifacts/regional_content_support_v1'
CONFIG=json.loads((OUT/'preregistered_policies.json').read_text())


def image(seed=1):
    frame=np.random.default_rng(seed).integers(0,256,(384,512,3),dtype=np.uint8)
    return cv2.GaussianBlur(frame,(3,3),0)


def test_residual_refit_is_deterministic_and_preserves_direction():
    source=image();query=cv2.resize(source[60:330,100:430],(330,270))
    evidence=measure(query,source)
    a=c.analyze_pair(evidence,query.shape,source.shape,[],CONFIG)
    assert a==c.analyze_pair(evidence,query.shape,source.shape,[],CONFIG)
    assert a['residual_inliers'] >= 16
    assert c.decisions(a,False,None,CONFIG)['residual_consistent_gate']['accepted']
    assert all(error<=4 for error,keep in zip(a['residuals_px'],a['residual_mask']) if keep)
    assert a['transform_direction']=='SOURCE_VIEW_512_TO_EDITED_TARGET_512'


def test_overlay_mask_cannot_create_correspondence():
    q,s=image(),image(9)
    a=c.analyze_pair(measure(q,s),q.shape,s.shape,[{'bbox':[0,0,1,1],'state':'KNOWN','basis':'synthetic'}],CONFIG)
    assert not c.decisions(a,False,None,CONFIG)['non_overlay_support_gate']['accepted']


def test_repeated_logo_synthetic_is_not_video_proof():
    q,s=image(),image(9)
    logo=image(10)[:100,:130]
    q[20:120,350:480]=logo;s[20:120,350:480]=logo
    a=c.analyze_pair(measure(q,s),q.shape,s.shape,
        [{'bbox':[350/512,20/384,130/512,100/384],'state':'KNOWN','basis':'synthetic-logo'}],CONFIG)
    decisions=c.decisions(a,True,None,CONFIG)
    assert a['overlay_inlier_ratio'] > .8
    assert not decisions['non_overlay_support_gate']['accepted']
    assert all(d['classification']!='WHOLE_REGION_SOURCE' for d in decisions.values())


def test_true_crop_source_still_verifies_without_claiming_all_pixels():
    source=image();query=source[30:350,50:480]
    a=c.analyze_pair(measure(query,source),query.shape,source.shape,[],CONFIG)
    d=c.decisions(a,True,None,CONFIG)
    assert d['residual_consistent_gate']['classification']=='PARTIAL_SOURCE_CORRESPONDENCE'
    assert not d['non_overlay_support_gate']['accepted']
    assert 'overlay_evidence_unavailable' in d['non_overlay_support_gate']['reasons']


def test_unrelated_frames_remain_unverified():
    a=c.analyze_pair(measure(image(),image(8)),image().shape,image().shape,[],CONFIG)
    assert not any(d['accepted'] for d in c.decisions(a,False,None,CONFIG).values())


def test_support_grid_is_geometry_not_semantic_content():
    points=np.float32([[20,20],[25,22],[450,450],[455,452]])
    grid=c.grid_support(points,(512,512,3),CONFIG)
    assert grid['supported_grid_cells']==2
    assert grid['content_support_ratio']==2/16
    assert len(grid['cells'])==16 and sum(v['inliers'] for v in grid['cells'])==4
    assert grid['support_entropy'] >= 0


def test_recomputed_mask_rejects_postfit_outliers():
    q,s=image(),image()
    a=c.analyze_pair(measure(q,s),q.shape,s.shape,[],CONFIG)
    assert len(a['opencv_inlier_mask'])==len(a['residual_mask'])==a['raw_matches']
    assert a['residual_distribution']['residual']['max'] <= CONFIG['geometry']['residual_px']


def test_temporal_flatness_does_not_prove_content():
    a=c.analyze_pair(measure(image(),image()),image().shape,image().shape,[],CONFIG)
    temporal=c.temporal_consistency(a,{-250:a,-125:a,0:a,125:a,250:a},CONFIG)
    assert temporal['coherent_samples']==5
    assert temporal['support_flatness']==1
    assert temporal['semantic_overlay_proof'] is False
    decisions=c.decisions(a,True,temporal,CONFIG)
    assert decisions['temporal_content_consistency_gate']['accepted']
    assert not decisions['combined_content_verifier']['accepted']


def test_frozen_reviews_prior_experiment_and_production_unchanged():
    import hashlib
    audit=json.loads((OUT/'input_audit.json').read_text())
    for path,digest in audit['protected_sha256'].items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest


def test_unknown_not_negative_and_mixed_not_whole():
    q=image();a=c.analyze_pair(measure(q,q),q.shape,q.shape,[],CONFIG)
    for decision in c.decisions(a,True,None,CONFIG).values():
        assert decision['classification'] in {'PARTIAL_SOURCE_CORRESPONDENCE','NO_VERIFIED_SOURCE','UNKNOWN'}
        assert decision['whole_region_provenance']=='UNKNOWN'


def cli_module(monkeypatch):
    import importlib.util
    monkeypatch.syspath_prepend(str(ROOT/'scripts'))
    spec=importlib.util.spec_from_file_location('content_experiment_cli',ROOT/'scripts/run_content_support_verifier_v1.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_worker_never_reads_human_files_and_refuses_overwrite(tmp_path,monkeypatch):
    cli=cli_module(monkeypatch);previous=tmp_path/'previous';previous.mkdir()
    cli.save(previous/'worker_results.json',{'results':[]})
    cli.save(previous/'execution_seal.json',{'worker_sha256':cli.sha(previous/'worker_results.json')})
    cli.save(previous/'frame_cache_manifest.json',{});cli.save(previous/'feature_cache_manifest.json',{})
    cli.save(tmp_path/'machine_inputs.json',{'previous_root':str(previous),'requests':[]})
    cli.save(tmp_path/'preregistered_policies.json',CONFIG)
    cli.save(tmp_path/'experiment_manifest.json',{'pinned_inputs':{},'execution_code':{},'fixed_pairs':0})
    read=cli.read
    allowed={'worker_results.json','execution_seal.json','frame_cache_manifest.json','feature_cache_manifest.json',
        'machine_inputs.json','preregistered_policies.json','experiment_manifest.json'}
    def restricted(path):
        assert path.name in allowed
        assert path.is_relative_to(tmp_path)
        return read(path)
    monkeypatch.setattr(cli,'read',restricted);cli.run(tmp_path)
    assert read(tmp_path/'sealed_predictions.json')['worker_human_label_reads']==0
    import pytest
    with pytest.raises(ValueError,match='already sealed'):cli.run(tmp_path)


def test_empty_decoded_neighbor_is_missing_evidence_not_a_crash(tmp_path,monkeypatch):
    cli=cli_module(monkeypatch);previous=tmp_path/'previous';previous.mkdir();frame=image()
    cv2.imwrite(str(previous/'query.png'),frame);cv2.imwrite(str(previous/'source.png'),frame)
    qkey,skey='query:1000','source:1000';media=tmp_path/'media';media.write_bytes(b'not decoded in this test')
    from ideogen_pipeline.reverse_edit.visual_alignment import describe_frame
    f=describe_frame(frame);np.savez(previous/'query.npz',points=f.points,descriptors=f.descriptors)
    evidence=measure(frame,frame)
    cli.save(previous/'worker_results.json',{'results':[{'item_id':'x','attempts':[
        {'query_frame_key':qkey,'source_frame_key':skey,'source_bbox':[0,0,1,1],
         'source_view':'canvas','timestamp_ms':1000,'evidence':evidence}],
        'selected_attempt':{'crop_coverage_aware_gate':0}}]})
    cli.save(previous/'execution_seal.json',{'worker_sha256':cli.sha(previous/'worker_results.json')})
    cli.save(previous/'frame_cache_manifest.json',{
        qkey:{'path':'query.png','media_sha256_recorded':'query'},
        skey:{'path':'source.png','media_sha256_recorded':'source','source_file_identity':cli.file_version(media)}})
    cli.save(previous/'feature_cache_manifest.json',{
        qkey+':target:[0, 0, 1, 1]':{'path':'query.npz','sha256':cli.sha(previous/'query.npz')}})
    cli.save(tmp_path/'machine_inputs.json',{'previous_root':str(previous),'requests':[
        {'item_id':'x','region':{'bbox':[0,0,1,1]},'source_media_hash':'source','source_path':str(media),'recorded_overlay_boxes':[]}]})
    cli.save(tmp_path/'preregistered_policies.json',CONFIG)
    cli.save(tmp_path/'experiment_manifest.json',{'pinned_inputs':{},'execution_code':{},'fixed_pairs':1})
    def empty(*args):raise cv2.error('empty FFmpeg image')
    monkeypatch.setattr(cli,'decode',empty);cli.run(tmp_path)
    assert len(cli.read(tmp_path/'neighbor_failures.json'))==4
    assert cli.read(tmp_path/'runtime.json')['neighbor_comparisons']==0
    decisions=cli.read(tmp_path/'sealed_predictions.json')['predictions'][0]['selected']
    assert decisions['baseline_crop_strict']['accepted']
    assert not decisions['temporal_content_consistency_gate']['accepted']


def test_compact_correspondence_is_suspicion_not_semantic_logo_truth():
    rng=np.random.default_rng(40)
    src=rng.uniform(90,170,(100,2)).astype(np.float32);query=src+310
    evidence={'ratio_test_matches':100,'source_match_points':src.tolist(),'query_match_points':query.tolist()}
    a=c.analyze_pair(evidence,(512,512,3),(512,512,3),[],CONFIG)
    assert a['overlay_support']=='SUSPECTED'
    assert a['non_overlay_inliers']==0
    assert not c.decisions(a,False,None,CONFIG)['non_overlay_support_gate']['accepted']
    assert all('NOT semantic' in box['basis'] for box in a['overlay_boxes'])


def test_all_sealed_pairs_and_residual_masks_match_fixed_inputs():
    old=json.loads((ROOT/'artifacts/regional_fixed_candidate_verifier_v1/worker_results.json').read_text())['results']
    pairs=json.loads((OUT/'pair_diagnostics.json').read_text());assert len(pairs)==820
    prior={(r['item_id'],i):a for r in old for i,a in enumerate(r['attempts'])}
    for pair in pairs:
        before=prior[(pair['item_id'],pair['previous_attempt_index'])]
        assert all(pair[k]==before[k] for k in ['timestamp_ms','source_view','source_bbox','query_frame_key','source_frame_key'])
        center=pair['center']
        assert all(error is not None and error<=4 for error,keep in zip(center['residuals_px'],center['residual_mask']) if keep)
        assert all(not outside or inside for inside,outside in zip(center['residual_mask'],center['non_overlay_mask']))
        d=pair['decisions']
        assert not d['non_overlay_support_gate']['accepted'] or d['residual_consistent_gate']['accepted']
        assert not d['distributed_content_support_gate']['accepted'] or d['non_overlay_support_gate']['accepted']
        assert not d['combined_content_verifier']['accepted'] or (d['distributed_content_support_gate']['accepted'] and d['temporal_content_consistency_gate']['accepted'])


def test_real_results_unknown_truth_and_projection_stay_explicit():
    import hashlib
    snapshot=json.loads((ROOT/'artifacts/regional_visual_provenance_v2/human_ground_truth_v1.json').read_text())
    assert len(snapshot['records'])==80
    assert len({r['item_id'] for r in snapshot['records']})==80
    evaluation=json.loads((OUT/'evaluation.json').read_text())
    assert evaluation['unknown_truth']==0 and len(evaluation['excluded'])==5
    projection=json.loads((OUT/'system_lab_projection.json').read_text())
    assert projection['read_only'] and not projection['execution_enabled'] and not projection['whole_region_claims_enabled']
    for example in projection['examples']:
        for record in example['images'].values():
            assert hashlib.sha256((OUT/record['path']).read_bytes()).hexdigest()==record['sha256']


def test_solution_accounting_does_not_claim_a_new_detector_gain():
    d=json.loads((OUT/'solution_diagnostics.json').read_text())
    assert d['new_predictions'] is False
    assert d['mask_loss_accounting']=={'mask_evidence_missing':9,'known_or_suspected_mask_filtering':2}
    assert d['new_residual_accepted_pairs']==7 and d['new_residual_accepted_targets']==0
    mark=next(x for x in d['logo_raw_match_accounting'] if x['name']=='mark_logo_150')
    assert mark['raw_unmasked_correspondences']==2 and mark['refit_upper_bound_below_16']
