"""Frozen-catalog semantics, conservative pixel support and fixed-budget extraction."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

from ideogen_pipeline.visual_provenance import graphic_boundary_validation_v1 as b
from ideogen_pipeline.visual_provenance import pre_extraction_mask_v1 as p
from ideogen_pipeline.reverse_edit.visual_alignment import describe_frame
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import binary_metrics

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'artifacts/graphic_boundary_validation_v1'
CONFIG=json.loads((OUT/'preregistered_policy.json').read_text())


def measurements(**overrides):
    value={'independent_frames':4,'temporal_span_ms':360000,'context_groups':3,
        'position_std':0.,'scale_cv':0.,'rotation_std_degrees':0.,
        'refined_mask_pixels':100,'refined_bbox_ratio':.1,'changed_rings':3,
        'ring_core_change_ratio':10.,'disagreeing_ring_models':2,
        'ring_models':3,'agreeing_ring_models':0,'source_assets':1}
    return {**value,**overrides}


def test_recurrence_and_static_appearance_do_not_prove_overlay():
    state=b.classify(measurements(changed_rings=0,disagreeing_ring_models=0),CONFIG)
    assert state['semantic_state']=='UNKNOWN'
    assert b.classify(measurements(independent_frames=1),CONFIG)['semantic_state']=='UNKNOWN'


def test_scene_locked_object_is_not_maskable():
    result=b.classify(measurements(position_std=.04,scale_cv=.1,ring_models=3,
                                  agreeing_ring_models=3,disagreeing_ring_models=0),CONFIG)
    assert result['lock_state']=='SCENE_LOCKED'
    assert result['semantic_state']=='CONFIRMED_SCENE_CONTENT'


def test_screen_locked_multisignal_layer_can_be_confirmed():
    result=b.classify(measurements(),CONFIG)
    assert result['semantic_state']=='CONFIRMED_GRAPHIC_OVERLAY'
    assert b.classify(measurements(disagreeing_ring_models=0),CONFIG)['semantic_state']=='UNKNOWN'


def test_unknown_mask_never_becomes_active():
    support=np.ones((40,60),bool)
    assert not b.active_mask(support,'UNKNOWN').any()
    assert not b.active_mask(support,'CONFIRMED_SCENE_CONTENT').any()
    assert b.active_mask(support,'CONFIRMED_GRAPHIC_OVERLAY').all()


def test_refinement_never_extends_outside_validated_support():
    rng=np.random.default_rng(8);image=rng.integers(0,256,(50,60,3),dtype=np.uint8)
    frames=np.stack([image,image,image]);bbox=[.2,.2,.5,.5]
    support,diagnostic=b.pixel_support(frames,bbox,CONFIG)
    assert np.all(~support|diagnostic['stable_pixel_mask'])
    assert not support[:10].any() and not support[:,42:].any()


def test_pixel_preview_changes_only_masked_pixels_and_preserves_input():
    image=np.random.default_rng(3).integers(1,255,(100,120,3),dtype=np.uint8)
    original=image.copy();mask=np.zeros((100,120),bool);mask[20:40,30:50]=True
    result=p.preview(image,mask)
    assert np.array_equal(image,original)
    assert np.array_equal(result[~mask],original[~mask]) and not result[mask].any()


def test_empty_mask_matches_existing_features_and_budget():
    image=cv2.GaussianBlur(np.random.default_rng(6).integers(0,256,(384,512,3),dtype=np.uint8),(3,3),0)
    original=describe_frame(image);feature,diagnostic=p.describe(image,np.zeros(image.shape[:2],bool))
    assert np.array_equal(feature.points,original.points)
    assert np.array_equal(feature.descriptors,original.descriptors)
    assert diagnostic['feature_budget']==900 and len(feature.points)<=900


def test_masked_detection_is_deterministic_without_painting_edges():
    image=np.random.default_rng(9).integers(0,256,(384,512,3),dtype=np.uint8)
    mask=np.zeros(image.shape[:2],bool);mask[20:120,350:480]=True;before=image.copy()
    first,d=p.describe(image,mask);second,_=p.describe(image,mask)
    assert np.array_equal(first.points,second.points)
    assert np.array_equal(first.descriptors,second.descriptors)
    assert np.array_equal(image,before)
    assert d['feature_budget']==900 and len(first.points)<=900


def test_mixed_is_not_binary_source_truth():
    result=binary_metrics([{'human':{'provenance':'MIXED_SOURCE_AND_INSERT'},'accepted':True},
                           {'human':{'provenance':'UNKNOWN'},'accepted':False}])
    assert result['TP']==result['FP']==0 and result['mixed_correspondence_claims']==1


def test_human_files_unavailable_to_worker(tmp_path):
    program="""
import sys
from pathlib import Path
sys.path.insert(0,'scripts')
from run_reusable_graphic_verifier_v1 import read_guard
read_guard([],Path(sys.argv[1]))
try:Path('artifacts/regional_visual_provenance_v2/human_ground_truth_v1.json').read_bytes()
except PermissionError:pass
else:raise AssertionError('Human labels accessible')
"""
    subprocess.run([sys.executable,'-c',program,str(tmp_path)],cwd=ROOT,check=True)


def test_protected_reviews_catalog_prior_runs_and_production_unchanged():
    for path,digest in json.loads((OUT/'input_audit.json').read_text())['protected_sha256'].items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path


def synthetic_frames(screen_locked):
    from ideogen_pipeline.visual_provenance import reusable_graphic_identity_v1 as g
    base=cv2.GaussianBlur(np.random.default_rng(22).integers(0,256,(384,512,3),dtype=np.uint8),(3,3),0)
    logo=np.random.default_rng(30).integers(0,256,(100,130,3),dtype=np.uint8)
    logo=cv2.GaussianBlur(logo,(3,3),0);base[20:120,350:480]=logo
    frames={};bbox=[350/512,20/384,130/512,100/384];support=[]
    for i,dx in enumerate([0,-30,-60,-90]):
        frame=cv2.warpAffine(base,np.float32([[1,0,dx],[0,1,0]]),(512,384),borderMode=cv2.BORDER_REFLECT)
        if screen_locked:frame[20:120,350:480]=logo
        feature=describe_frame(frame);frame_id=str(i)
        frames[frame_id]={'image':frame,'features':feature,'media_id':'synthetic','timestamp_ms':i*180000}
        support.append({'frame_id':frame_id,'media_id':'synthetic','timestamp_ms':i*180000,'context_group':i})
    feature=frames['0']['features'];indices=np.where(g.within(g.normalized(feature.points,base.shape),bbox))[0]
    template=g.subset(feature,indices)
    identity={'graphic_identity_id':'synthetic-control','anchor_frame_id':'0','bbox':bbox,
        'template_shape':list(base.shape),'template_points':template.points.tolist(),
        'template_descriptors':template.descriptors.tolist(),'supporting_frames':support}
    recurrence=json.loads((ROOT/'artifacts/reusable_graphic_identity_v1/preregistered_policies.json').read_text())
    return b.measure_identity(identity,frames,CONFIG,recurrence)


def test_actual_screen_locked_synthetic_logo_has_multisignal_evidence():
    measurements,decision,refined=synthetic_frames(True)
    assert decision['semantic_state']=='CONFIRMED_GRAPHIC_OVERLAY',measurements
    assert refined.any() and measurements['disagreeing_ring_models']>=1


def test_actual_translating_scene_patch_follows_scene_not_screen():
    measurements,decision,refined=synthetic_frames(False)
    assert decision['semantic_state']=='CONFIRMED_SCENE_CONTENT',measurements
    assert not b.active_mask(refined,decision['semantic_state']).any()


def test_projected_mask_is_restricted_to_localized_validated_polygon():
    support=np.ones((100,100),bool)
    projected=b.project(support,(100,100,3),(100,100,3),np.float32([[1,0,0],[0,1,0]]),[[.2,.2],[.4,.2],[.4,.4],[.2,.4]])
    assert projected.any() and not projected[:20].any() and not projected[41:].any()
    assert not projected[:,:20].any() and not projected[:,41:].any()


def test_exclusion_cannot_manufacture_source_support():
    from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import measure
    q=np.random.default_rng(91).integers(0,256,(384,512,3),dtype=np.uint8)
    s=np.random.default_rng(92).integers(0,256,(384,512,3),dtype=np.uint8)
    qf,_=p.describe(q,np.ones(q.shape[:2],bool));sf,_=p.describe(s,np.ones(s.shape[:2],bool))
    assert len(qf.points)==len(sf.points)==0
    assert not measure(q,s,qf,sf)['current_gate']['accepted']
    qf,_=p.describe(q,np.zeros(q.shape[:2],bool));sf,_=p.describe(s,np.zeros(s.shape[:2],bool))
    assert not measure(q,s,qf,sf)['current_gate']['accepted']


def test_real_seals_policy_catalog_and_unknown_masks():
    from datetime import datetime
    semantic=json.loads((OUT/'semantic_seal.json').read_text());execution=json.loads((OUT/'execution_seal.json').read_text())
    assert datetime.fromisoformat(semantic['sealed_at'])<datetime.fromisoformat(execution['sealed_at'])
    for seal in [semantic,execution]:
        for path,digest in seal['sha256'].items():
            assert hashlib.sha256((OUT/path).read_bytes()).hexdigest()==digest
    assert execution['sha256']['preregistered_policy.json']=='f5f605e3ea3723bf9febd5e571874a08b768237f7c40193712107485db47cb8c'
    decisions=json.loads((OUT/'sealed_semantic_decisions.json').read_text())
    audit=json.loads((OUT/'input_audit.json').read_text())
    assert [r['graphic_identity_id'] for r in decisions['decisions']]==audit['catalog_ids']
    assert len(decisions['decisions'])==7
    for record in json.loads((OUT/'sealed_masks.json').read_text())['masks']:
        active=cv2.imread(str(OUT/record['active_path']),0)>0;candidate=cv2.imread(str(OUT/record['candidate_path']),0)>0
        assert np.all(~active|candidate)
        if record['semantic_state']!='CONFIRMED_GRAPHIC_OVERLAY' or record['negative_control']:
            assert not active.any() and not record['eligible_for_masking']


def test_plant_and_proposed_real_controls_are_not_graphics():
    decisions=json.loads((OUT/'sealed_semantic_decisions.json').read_text())
    plant=next(r for r in decisions['decisions'] if r['graphic_identity_id']=='graphic_957ad1ec872db584d8f2')
    assert plant['semantic_state']!='CONFIRMED_GRAPHIC_OVERLAY'
    assert len(decisions['controls'])==6
    assert all(r['semantic_state']!='CONFIRMED_GRAPHIC_OVERLAY' for r in decisions['controls'])


def test_real_masked_geometry_is_fresh_and_fixed_budget():
    import sys
    sys.path.insert(0,str(ROOT/'scripts'))
    from run_fixed_candidate_verifier_v1 import read
    from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import measure
    from ideogen_pipeline.visual_provenance.fingerprint import crop
    from ideogen_pipeline.reverse_edit.visual_alignment import FrameFeatures
    views={r['view_id']:r for r in read(OUT/'feature_allocation.json')['views']}
    pairs=read(OUT/'sealed_pair_diagnostics.json')['pairs']
    assert len(pairs)==820 and all(r['geometry_recomputed_from_scratch'] for r in pairs)
    assert all(v['feature_budget']==900 and v['before']['keypoints']<=900 and v['after']['keypoints']<=900 for v in views.values())
    pair=next(r for r in pairs if views[r['source_view_id']]['masked_pixels'])
    oldroot=ROOT/'artifacts/regional_fixed_candidate_verifier_v1'
    frames=read(oldroot/'frame_cache_manifest.json');features=read(oldroot/'feature_cache_manifest.json')
    request=next(r for r in read(oldroot/'machine_inputs.json')['requests'] if r['item_id']==pair['item_id'])
    images=[];packed=[]
    for role,bbox in [('query',request['region']['bbox']),('source',pair['source_bbox'])]:
        frame=crop(cv2.imread(str(oldroot/frames[pair[role+'_frame_key']]['path'])),bbox);images.append(frame)
        view=views[pair[role+'_view_id']]
        path=OUT/view['feature_path'] if view.get('feature_path') else oldroot/features[view['frame_view_key']]['path']
        with np.load(path,allow_pickle=False) as data:packed.append(FrameFeatures(0,data['points'],data['descriptors']))
    fresh=measure(images[0],images[1],packed[0],packed[1])
    assert fresh==pair['new_evidence']


def test_read_only_projection_uses_real_panels():
    projection=json.loads((OUT/'system_lab_projection.json').read_text())
    assert projection['read_only'] and not projection['execution_controls'] and not projection['illustrations']
    for panel in projection['case_panels']:
        assert hashlib.sha256((OUT/panel['path']).read_bytes()).hexdigest()==panel['sha256']
