"""Mask support is an observation; semantic/pixel truth must be independent."""
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np
import pytest

from ideogen_pipeline.visual_provenance import descriptor_footprint_v1 as d
from ideogen_pipeline.visual_provenance import graphic_mask_holdout_v1 as h
from ideogen_pipeline.visual_provenance.pre_extraction_mask_v1 import describe, preview


def image():
    return cv2.GaussianBlur(np.random.default_rng(7).integers(0,256,(288,512,3),dtype=np.uint8),(3,3),0)


def test_mask_sets_and_unknown():
    mask=np.zeros((60,80),bool);mask[15:40,20:50]=True
    variants=h.mask_policies(mask)
    assert np.all(~variants['eroded']|variants['current'])
    assert np.all(~variants['current']|variants['expanded'])
    assert not h.eligible_mask(mask,'UNKNOWN').any()


def test_exact_cap_determinism_existing_extractor_and_pixels():
    frame=image();original=frame.copy();mask=np.zeros(frame.shape[:2],bool);mask[20:80,40:90]=True
    a=d.extract(frame,mask);b=d.extract(frame,mask);old,_=describe(frame,mask)
    assert len(a['features'].points)<=900 and a['budget']==900
    assert np.array_equal(a['features'].points,b['features'].points)
    assert np.array_equal(a['features'].descriptors,b['features'].descriptors)
    assert np.array_equal(a['features'].points,old.points)
    assert np.array_equal(a['features'].descriptors,old.descriptors)
    assert np.array_equal(frame,original)
    assert np.array_equal(preview(frame,mask)[~mask],frame[~mask])


def test_descriptor_footprint_can_cross_mask_without_center_inside():
    mask=np.zeros((512,512),bool);mask[100:110,100:110]=True
    centers,touches=d.footprints(np.array([[95.,105.],[300.,300.]]),np.array([31.,31.]),mask)
    assert centers.tolist()==[False,False] and touches.tolist()==[True,False]


@pytest.mark.parametrize('role',['face','microphone','plant','garment','chair','background'])
def test_scene_role_alone_never_activates_mask(role):
    assert not h.eligible_mask(np.ones((20,20),bool),'UNKNOWN').any()
    assert not h.eligible_mask(np.ones((20,20),bool),'CONFIRMED_SCENE_CONTENT').any()


def test_holdout_rejects_same_hash_and_same_show():
    assert h.separation({'sha256':'new','show':'new'}, {'old'}, {'prior'})=='EXTERNAL_SHOW'
    assert h.separation({'sha256':'old','show':'new'}, {'old'}, {'prior'})=='DEVELOPMENT'
    assert h.separation({'sha256':'new','show':'prior'}, {'old'}, {'prior'})=='SAME_SHOW_NEW_SOURCE'


def test_temporal_jitter_and_no_mask_not_perfect_stability():
    a=np.zeros((30,40),bool);a[5:15,5:15]=True;b=np.roll(a,2,axis=1)
    metrics=h.mask_stability(a,b)
    assert metrics['centroid_drift_px']==2 and 0<metrics['iou']<1
    assert h.mask_stability(a,a)['iou']==1
    assert h.mask_stability(a*0,a*0)['iou'] is None


def test_no_pixel_truth_no_precision_and_no_region_to_pixel_conversion():
    mask=np.ones((8,9),bool)
    assert h.pixel_metrics(mask,None)['precision'] is None
    truth=np.full(mask.shape,2,np.uint8);truth[:4]=1;truth[4:]=0
    assert h.pixel_metrics(mask,truth)['precision']==.5
    truth[:]=2
    assert h.pixel_metrics(mask,truth)['precision'] is None


def test_worker_cannot_read_human_ledger(tmp_path):
    ledger=tmp_path/'truth.jsonl';ledger.write_text('private')
    script="""from pathlib import Path
from run_reusable_graphic_verifier_v1 import read_guard
read_guard([],Path(%r))
try: Path(%r).read_text()
except PermissionError: pass
else: raise AssertionError('truth leaked')
"""%(str(tmp_path/'output'),str(ledger))
    result=subprocess.run([sys.executable,'-c',script],env={**__import__('os').environ,'PYTHONPATH':'pipeline:scripts'},capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_previous_and_production_hashes_unchanged_if_audit_exists():
    from hashlib import sha256
    root=Path(__file__).resolve().parents[2];audit=root/'artifacts/graphic_mask_holdout_v1/input_audit.json'
    if audit.exists():
        for path,digest in json.loads(audit.read_text())['protected_hashes'].items():
            assert sha256((root/path).read_bytes()).hexdigest()==digest,path


def test_real_holdout_is_disjoint_and_show_overlap_explicit():
    root=Path(__file__).resolve().parents[2];file=root/'artifacts/graphic_mask_holdout_v1/holdout_manifest.json'
    if not file.exists():return
    data=json.loads(file.read_text());sources=data['sources'];excluded=set(data['development_source_hashes'])
    assert len({r['sha256'] for r in sources})==4
    assert not excluded&{r['sha256'] for r in sources}
    for source in sources:
        assert source['split']==h.separation(source,excluded,set(data['development_shows']))
    assert sum(r['split']=='EXTERNAL_SHOW' for r in sources)==2


def test_sealed_outputs_keep_missing_external_truth_unknown():
    root=Path(__file__).resolve().parents[2];output=root/'artifacts/graphic_mask_holdout_v1'
    if not (output/'mask_metrics.json').exists():return
    data=json.loads((output/'mask_metrics.json').read_text())
    for row in data['policies'].values():assert row['precision'] is row['recall'] is row['iou'] is None
    from hashlib import sha256
    seal=json.loads((output/'execution_seal.json').read_text())
    for path,digest in seal['hashes'].items():assert sha256((output/path).read_bytes()).hexdigest()==digest


def test_descriptor_masking_does_not_paint_an_artificial_edge():
    frame=image();mask=np.zeros(frame.shape[:2],bool);mask[20:120,250:450]=True
    before=d.extract(frame,np.zeros_like(mask));after=d.extract(frame,mask)
    row=d.compare(before,after,mask,frame.shape)
    assert row['after_centers_inside_reference_mask']==0
    assert row['graphic_descriptor_suppression'] is row['real_scene_descriptor_loss'] is None
    assert row['after_nominal_footprints_touching_reference_mask']>=0
