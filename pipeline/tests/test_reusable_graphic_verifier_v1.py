"""CPU-only controls for independent recurrence and pre-fit exclusion."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

from ideogen_pipeline.visual_provenance import reusable_graphic_identity_v1 as g
from ideogen_pipeline.visual_provenance import masked_refit_v1 as m
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import measure

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'artifacts/reusable_graphic_identity_v1'
CONFIG = json.loads((OUT / 'preregistered_policies.json').read_text())


def supports(times=(0, 150000, 300000), assets=('a', 'a', 'a')):
    return [{'frame_id':str(i), 'media_id':a, 'timestamp_ms':t, 'context_group':i}
            for i, (t, a) in enumerate(zip(times, assets))]


def image(seed=1):
    value = np.random.default_rng(seed).integers(0, 256, (384, 512, 3), dtype=np.uint8)
    return cv2.GaussianBlur(value, (3, 3), 0)


def test_adjacent_or_compact_alone_cannot_establish_identity():
    assert g.confidence(supports((0, 500, 1000)), CONFIG) == 'INSUFFICIENT_EVIDENCE'
    assert g.confidence(supports((0,)), CONFIG) == 'INSUFFICIENT_EVIDENCE'
    assert g.confidence(supports(), CONFIG) == 'LIKELY_REUSABLE_GRAPHIC'


def test_confirmation_requires_distinct_original_assets():
    rows = supports((0, 150000, 300000, 450000), ('a', 'a', 'b', 'b'))
    assert g.confidence(rows, CONFIG) == 'CONFIRMED_REUSABLE_GRAPHIC'
    assert g.confidence([{**s, 'media_id':'a'} for s in rows], CONFIG) == 'LIKELY_REUSABLE_GRAPHIC'


def test_current_pair_cannot_confirm_its_own_mask():
    identity = {'anchor_frame_id':'0', 'supporting_frames':supports()}
    assert g.pair_confidence(identity, 'a', 0, 'edited', CONFIG) == 'INSUFFICIENT_EVIDENCE'
    assert g.pair_confidence(identity, 'a', 900000, 'edited', CONFIG) == 'LIKELY_REUSABLE_GRAPHIC'
    assert g.pair_confidence(identity, 'a', 900000, 'a', CONFIG) == 'INSUFFICIENT_EVIDENCE'


def test_unknown_graphics_remain_unmasked():
    mask = {'polygon':[[0,0],[1,0],[1,1],[0,1]], 'state':'UNKNOWN'}
    assert not g.mask_points(np.float32([[100,100]]), (512,512,3), [mask], {'CONFIRMED_REUSABLE_GRAPHIC'}).any()


def test_insufficient_remaining_matches_abstain_and_mask_cannot_make_points():
    q = np.float32([[0,0],[500,0],[500,500],[0,500]])
    result = m.refit(q, q, (512,512,3), (512,512,3), np.zeros(4, bool))
    assert not result['accepted'] and result['reason'] == 'insufficient_remaining_matches'
    assert result['remaining_matches'] == 0


def test_true_source_crop_is_deterministic_and_only_partial():
    s = image(); q = s[30:350,50:480]; e = measure(q, s)
    qp, sp = np.float32(e['query_match_points']), np.float32(e['source_match_points'])
    keep = np.ones(len(qp), bool)
    a = m.refit(qp, sp, q.shape, s.shape, keep)
    assert a == m.refit(qp, sp, q.shape, s.shape, keep)
    assert a['accepted'] == e['current_gate']['accepted'] == True
    assert a['classification'] == 'PARTIAL_SOURCE_CORRESPONDENCE'
    assert a['whole_region_provenance'] == 'UNKNOWN'


def test_shared_logo_is_suppressed_without_losing_real_crop():
    q = cv2.GaussianBlur(image(),(21,21),0)
    s = cv2.GaussianBlur(image(9),(21,21),0); logo = image(10)[:100,:130]
    q[20:120,350:480] = logo; s[20:120,350:480] = logo
    e = measure(q,s); qp,sp = np.float32(e['query_match_points']),np.float32(e['source_match_points'])
    mask = {'polygon':[[350/512,20/384],[480/512,20/384],[480/512,120/384],[350/512,120/384]],
            'state':'CONFIRMED_REUSABLE_GRAPHIC'}
    removed = g.mask_points(qp,q.shape,[mask],{'CONFIRMED_REUSABLE_GRAPHIC'}) | g.mask_points(sp,s.shape,[mask],{'CONFIRMED_REUSABLE_GRAPHIC'})
    assert removed.sum() > 16
    assert not m.refit(qp,sp,q.shape,s.shape,~removed)['accepted']


def test_unrelated_frames_never_become_source():
    q,s = image(),image(8); e = measure(q,s)
    qp,sp = np.float32(e['query_match_points']).reshape(-1,2),np.float32(e['source_match_points']).reshape(-1,2)
    assert not m.refit(qp,sp,q.shape,s.shape,np.ones(len(qp),bool))['accepted']


def test_preservation_hashes():
    audit = json.loads((OUT/'input_audit.json').read_text())
    for path, expected in audit['protected_sha256'].items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest() == expected, path


def test_worker_read_guard_denies_human_files(tmp_path):
    program = """
import sys
from pathlib import Path
sys.path.insert(0,'scripts')
from run_reusable_graphic_verifier_v1 import read_guard
read_guard([],Path(sys.argv[1]))
try:
    Path('artifacts/regional_visual_provenance_v2/human_ground_truth_v1.json').read_bytes()
except PermissionError:
    pass
else:
    raise AssertionError('Human input accessible')
"""
    subprocess.run([sys.executable,'-c',program,str(tmp_path)],cwd=ROOT,check=True)


def test_discovery_requires_external_recurrence_not_the_verification_pair():
    from ideogen_pipeline.reverse_edit.visual_alignment import FrameFeatures
    logo=image(12)[:100,:130];frames=[]
    rng=np.random.default_rng(44)
    points=np.column_stack([rng.uniform(355,475,40),rng.uniform(25,115,40)+64]).astype(np.float32)
    descriptors=rng.integers(0,256,(40,32),dtype=np.uint8)
    for i in range(4):
        frame=cv2.resize(np.random.default_rng(i+20).integers(0,256,(4,4,3),dtype=np.uint8),(512,384),interpolation=cv2.INTER_NEAREST)
        frame[20:120,350:480]=logo
        frames.append({'frame_id':str(i),'media_id':'independent-source',
                       'timestamp_ms':i*180000,'image':frame,'features':FrameFeatures(0,points,descriptors)})
    identities,_=g.discover(frames,CONFIG)
    assert identities
    assert all(r['confidence_state']=='LIKELY_REUSABLE_GRAPHIC' for r in identities)
    assert all(len(r['supporting_frames'])>=3 for r in identities)
    assert g.discover(frames[:1],CONFIG)[0]==[]


def test_subtract_only_does_not_refit_a_missing_transform():
    q=np.float32([[i*20,(i%3)*80] for i in range(20)])
    result=m.refit(q,q,(512,512,3),(512,512,3),np.ones(20,bool),original_mask=[])
    assert not result['accepted'] and result['reason']=='no_baseline_transform'


def test_refit_can_recover_a_different_content_model_after_graphic_exclusion():
    rng=np.random.default_rng(55)
    source=np.r_[rng.uniform(30,100,(40,2)),rng.uniform(150,450,(30,2))].astype(np.float32)
    query=np.r_[source[:40]+[150,150],source[40:]*.9+[20,10]].astype(np.float32)
    baseline=m.refit(query,source,(512,512,3),(512,512,3),np.ones(70,bool))
    keep=np.r_[np.zeros(40,bool),np.ones(30,bool)]
    subtracted=m.refit(query,source,(512,512,3),(512,512,3),keep,
                      matrix=baseline['transform'],original_mask=baseline['opencv_mask'])
    refitted=m.refit(query,source,(512,512,3),(512,512,3),keep)
    assert not subtracted['accepted']
    assert refitted['accepted'] and refitted['inliers']==30


def test_real_sealed_pairs_reproduce_baseline_and_masks_are_independent():
    assert (OUT/'execution_seal.json').exists()
    policy=json.loads((OUT/'preregistered_policies.json').read_text())
    catalog=json.loads((OUT/'sealed_graphic_identities.json').read_text())['identities']
    identities={i['graphic_identity_id']:i for i in catalog}
    previous=ROOT/'artifacts/regional_fixed_candidate_verifier_v1'
    old={r['item_id']:r for r in json.loads((previous/'worker_results.json').read_text())['results']}
    requests={r['item_id']:r for r in json.loads((previous/'machine_inputs.json').read_text())['requests']}
    pairs=json.loads((OUT/'sealed_pair_diagnostics.json').read_text())['pairs']
    assert len(pairs)==820
    for pair in pairs:
        request=requests[pair['item_id']];attempt=old[pair['item_id']]['attempts'][pair['attempt_index']]
        assert pair['fits']['baseline_crop_strict']['accepted']==attempt['evidence']['current_gate']['accepted']
        for mask in pair['query_masks']+pair['source_masks']:
            identity=identities[mask['graphic_identity_id']]
            assert g.pair_confidence(identity,request['source_media_hash'],pair['timestamp_ms'],request['edited_media_hash'],policy)==mask['state']
        assert pair['fits']['confirmed_plus_likely_masked_refit']['remaining_matches']==len(pair['likely_match_mask'])-sum(pair['likely_match_mask'])
        assert all(fit['whole_region_provenance']=='UNKNOWN' for fit in pair['fits'].values())


def test_current_prediction_seals_and_policy_hash():
    assert (OUT/'execution_seal.json').exists()
    seal=json.loads((OUT/'execution_seal.json').read_text())
    for path,expected in seal['sha256'].items():
        assert hashlib.sha256((OUT/path).read_bytes()).hexdigest()==expected
    assert seal['sha256']['preregistered_policies.json']=='0290ca74b8469b81eb33b02d9a9b64ccd16b1b18a27893581cb73b906797a41e'


def test_read_only_projection_uses_real_hash_pinned_images():
    projection=json.loads((OUT/'system_lab_projection.json').read_text())
    assert projection['read_only'] and not projection['execution_controls']
    assert len(projection['case_panels'])==9
    for record in projection['case_panels']:
        assert hashlib.sha256((OUT/record['path']).read_bytes()).hexdigest()==record['sha256']
        assert cv2.imread(str(OUT/record['path'])) is not None
