"""CPU-only isolated verifier checks; no review writes or production gate changes."""
import copy
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from ideogen_pipeline.visual_provenance import fixed_candidate_verifier_v1 as v

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'artifacts/regional_fixed_candidate_verifier_v1'
POLICIES = json.loads((OUT / 'preregistered_policies.json').read_text())['policies']


def textured(seed=1):
    image = np.random.default_rng(seed).integers(0, 256, (384, 512, 3), dtype=np.uint8)
    return cv2.GaussianBlur(image, (3, 3), 0)


def test_exact_scaled_crop_and_overlay():
    source = textured()
    for query in [source, cv2.resize(source[80:330, 100:420], (384, 300))]:
        result = v.measure(query, source)
        assert result['inliers'] >= 24
        assert v.decide(result, POLICIES['current_strict_gate'])['accepted']
    overlay = source.copy()
    cv2.putText(overlay, 'CAPTION', (40, 350), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 3)
    assert v.decide(v.measure(overlay, source), POLICIES['current_strict_gate'])['accepted']


def test_unrelated_and_textureless_abstain_not_inserted():
    for query in [textured(9), np.zeros((384, 512, 3), np.uint8)]:
        measured = v.measure(query, textured())
        for policy in POLICIES.values():
            result = v.decide(measured, policy)
            assert result['classification'] == 'UNKNOWN'
            assert not result['accepted']


def test_native_split_is_correspondence_not_broll_or_layout():
    split = textured()
    split[192:] = textured(5)[192:]
    measured = v.measure(split, split)
    assert v.decide(measured, POLICIES['current_strict_gate'])['classification'] == 'SOURCE_CORRESPONDENCE'
    assert 'composition_source_native' not in measured


def test_partial_match_does_not_claim_whole_region_identity():
    result = v.decide(v.measure(textured(), textured()), POLICIES['current_strict_gate'])
    assert result['whole_region_provenance'] == 'UNKNOWN'
    assert result['confidence'] is None


def test_original_gate_is_unchanged_and_reused():
    from ideogen_pipeline.reverse_edit.visual_alignment import describe_frame
    from ideogen_pipeline.visual_provenance.local_verify import tentative, verify
    q, s = textured(), textured()
    a, b = describe_frame(q), describe_frame(s)
    actual = verify(a, b, tentative(a, b), q.shape)
    measured = v.measure(q, s)
    assert measured['current_gate'] == actual
    assert v.decide(measured, POLICIES['current_strict_gate'])['accepted'] == actual['accepted']


def test_deterministic_geometry_and_specific_rejections():
    a = v.measure(textured(), textured())
    assert a == v.measure(textured(), textured())
    b = copy.deepcopy(a)
    b['inlier_ratio'] = .2
    assert 'low_inlier_ratio' in v.decide(b, POLICIES['absolute_inlier_plus_geometry_gate'])['rejection_reasons']
    b = copy.deepcopy(a)
    b['query_grid_cells'] = 1
    assert 'poor_spatial_coverage' in v.decide(b, POLICIES['spatially_distributed_inliers_gate'])['rejection_reasons']


def test_machine_input_candidates_do_not_depend_on_human_confirmation():
    item = {'item_id':'x', 'edited_media_id':'a', 'edited_timestamp_ms':1000,
            'edited_media_hash':'e', 'source_media_hash':'s', 'edited_path':'edited', 'source_path':'source',
            'region':{'name':'top','bbox':[0,0,1,.5]},
            'machine':{'candidate_ms':1234,'prior_ms':1235,'methods':{'C_no_prior_orb_ransac':{'source_ms':1300}}}}
    requests, excluded = v.prepare_requests([item], 6)
    assert not excluded
    assert [c['timestamp_ms'] for c in requests[0]['candidates']] == [1234,1235,1300]
    assert 'human' not in json.dumps(requests)
    for key in ['human','normalized','assisted_review','ground_truth']:
        with pytest.raises(ValueError, match='label'):
            v.prepare_requests([{**item,key:{}}], 6)
    no_candidate = copy.deepcopy(item); no_candidate['machine'] = {}
    assert v.prepare_requests([no_candidate], 6)[1][0]['reason'] == 'no_source_candidate'


@pytest.mark.parametrize('bbox', [[0,0,0,.5],[-.1,0,1,1],[0,0,2,1],[0,0,1]])
def test_invalid_region_rejected(bbox):
    with pytest.raises(ValueError):
        v.validate_bbox(bbox)


def test_binary_metrics_preserve_abstention_and_mixed():
    rows = [{'human':{'provenance':label}, 'accepted':accepted} for label,accepted in [
        ('EXACT_SOURCE',True),('TRANSFORMED_SOURCE',False),('INSERTED',True),
        ('INSERTED',False),('UNKNOWN',True),('MIXED_SOURCE_AND_INSERT',True)]]
    m = v.binary_metrics(rows)
    assert (m['TP'],m['FP'],m['TN'],m['FN']) == (1,1,0,1)
    assert m['precision']['value'] == .5 and m['recall']['value'] == .5
    assert m['negative_abstentions'] == 1 and m['specificity']['value'] is None
    assert m['mixed_correspondence_claims'] == 1 and m['unverifiable_claims'] == 1


def test_real_frozen_manifest_input_smoke():
    original = json.loads((ROOT / 'artifacts/regional_visual_provenance_v2/frozen_sources/ground_truth_manifest.json').read_text())
    a, excluded = v.prepare_requests(original['items'], 6)
    assert len(a) + len(excluded) == 80
    assert len({r['item_id'] for r in a}) == len(a)
    assert all(len(r['candidates']) <= 6 for r in a)
    assert any(r['edited_media_id'] == 'reference_534fd99cbeda52' for r in a)


def runner():
    import importlib.util
    spec = importlib.util.spec_from_file_location('fixed_experiment_runner', ROOT/'scripts/run_fixed_candidate_verifier_v1.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_worker_can_run_without_reading_any_human_or_evaluation_file(tmp_path, monkeypatch):
    cli = runner()
    inputs = {'requests':[],'excluded':[]}
    policies = {'policies':POLICIES}
    cli.save(tmp_path/'machine_inputs.json', inputs)
    cli.save(tmp_path/'preregistered_policies.json', policies)
    cli.save(tmp_path/'experiment_manifest.json', {
        'input_sha256':cli.sha(tmp_path/'machine_inputs.json'),
        'preregistration_sha256':cli.sha(tmp_path/'preregistered_policies.json'),
        'code_sha256':{}})
    original = cli.read
    def restricted(path):
        assert path.parent == tmp_path
        assert path.name in {'machine_inputs.json','preregistered_policies.json','experiment_manifest.json'}
        return original(path)
    monkeypatch.setattr(cli, 'read', restricted)
    cli.run(tmp_path)
    assert original(tmp_path/'worker_results.json')['human_labels_read'] is False
    assert (tmp_path/'execution_seal.json').is_file()
    with pytest.raises(ValueError, match='already sealed'):
        cli.run(tmp_path)


def test_immutable_output_rejects_overwrite(tmp_path):
    cli = runner()
    cli.save(tmp_path/'value.json', {'x':1})
    cli.save(tmp_path/'value.json', {'x':1})
    with pytest.raises(ValueError, match='Immutable'):
        cli.save(tmp_path/'value.json', {'x':2})


def test_missing_media_is_recorded_not_a_crash(tmp_path):
    cli = runner()
    inputs = {'requests':[{'item_id':'missing','edited_path':str(tmp_path/'absent'),
        'edited_media_hash':'a','edited_timestamp_ms':1000}], 'excluded':[]}
    cli.save(tmp_path/'machine_inputs.json',inputs)
    cli.save(tmp_path/'preregistered_policies.json',{'policies':POLICIES})
    cli.save(tmp_path/'experiment_manifest.json',{
        'input_sha256':cli.sha(tmp_path/'machine_inputs.json'),
        'preregistration_sha256':cli.sha(tmp_path/'preregistered_policies.json'),'code_sha256':{}})
    cli.run(tmp_path)
    assert cli.read(tmp_path/'worker_results.json')['results'][0]['error']=='edited_frame_unavailable'


def test_sealed_real_execution_and_frozen_truth_still_match():
    cli = runner()
    protected = cli.protected(OUT)
    assert not protected['changed']
    manifest = cli.read(OUT/'experiment_manifest.json')
    seal = cli.read(OUT/'execution_seal.json')
    assert cli.sha(OUT/'worker_results.json') == seal['worker_sha256']
    assert cli.sha(OUT/'preregistered_policies.json') == manifest['preregistration_sha256']
    assert cli.sha(OUT/'machine_inputs.json') == manifest['input_sha256']
    for relative, digest in manifest['code_sha256'].items():
        assert cli.sha(ROOT/relative) == digest
    snapshot = cli.read(ROOT/'artifacts/regional_visual_provenance_v2/human_ground_truth_v1.json')
    labels = {r['item_id']:r['normalized'] for r in snapshot['records']}
    rows = cli.read(OUT/'per_item_results.json')
    for row in rows:
        truth = labels[row['item_id']]
        assert row['human']['provenance'] == truth['provenance']
        assert row['human']['composition'] == truth['composition']
        assert row['human']['confidence'] == truth['provenance_confidence']
        assert row['whole_region_provenance'] == 'UNKNOWN'
    inputs = cli.read(OUT/'machine_inputs.json')
    assert len(inputs['requests']) == 75 and len(inputs['excluded']) == 5
    assert len(rows) == 75*4
    for file in ['frame_cache_manifest.json','feature_cache_manifest.json']:
        for record in cli.read(OUT/file).values():
            assert cli.sha(OUT/record['path']) == record['sha256']


def test_saved_system_lab_projection_cannot_execute_or_invent_frames():
    cli = runner()
    projection = cli.read(OUT/'system_lab_projection.json')
    assert projection['read_only'] and projection['execution_enabled'] is False
    for case in projection['cases']:
        assert case['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE','INSERTED'}
        for record in case['images'].values():
            assert cli.sha(OUT/record['path']) == record['sha256']


def test_confirmed_time_control_is_only_a_subset_of_sealed_decisions():
    cli = runner()
    control = cli.read(OUT/'confirmed_candidate_only_evaluation.json')['policies']
    raw = {r['item_id']:r for r in cli.read(OUT/'worker_results.json')['results']}
    inputs = {r['item_id']:r for r in cli.read(OUT/'machine_inputs.json')['requests']}
    for policy, group in control.items():
        assert len(group['items']) == 22
        for row in group['items']:
            assert row['confirmed_ms'] in {c['timestamp_ms'] for c in inputs[row['item_id']]['candidates']}
            attempts = [a for a in raw[row['item_id']]['attempts'] if a['timestamp_ms']==row['confirmed_ms'] and policy in a['decisions']]
            assert row['accepted'] == any(a['decisions'][policy]['accepted'] for a in attempts)
    for case in cli.read(OUT/'cases/diagnostic_index.json')['examples']:
        assert cli.sha(OUT/case['image']['path']) == case['image']['sha256']
