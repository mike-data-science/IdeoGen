"""Bounded follow-up preprocessing checks; no human truth drives image generation."""
import importlib.util
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT=Path(__file__).resolve().parents[2]


def cli(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT/'scripts'))
    spec=importlib.util.spec_from_file_location('native_roi_cli',ROOT/'scripts/run_native_roi_verifier_v1.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_native_crop_precedes_resize_and_invalid_box_rejected(monkeypatch):
    module=cli(monkeypatch)
    assert module.crop_filter([.5,0,.5,1],1920,1080).startswith('crop=960:1080:960:0:exact=1,scale=')
    with pytest.raises(ValueError):module.crop_filter([0,0,0,1],1920,1080)


def test_native_roi_bounded_decode_preserves_shape(tmp_path,monkeypatch):
    module=cli(monkeypatch)
    image=np.random.default_rng(11).integers(0,256,(768,1024,3),dtype=np.uint8)
    path=tmp_path/'image.png';cv2.imwrite(str(path),image)
    result=module.native_decode(str(path),0,[.5,0,.5,1],1024,768)
    assert result.shape==(512,342,3)


def test_resolution_audit_does_not_claim_measured_improvement(monkeypatch):
    module=cli(monkeypatch)
    audit=module.read(ROOT/'artifacts/regional_content_support_v1/solution_resolution_audit.json')
    assert audit['new_predictions'] is False and audit['new_frame_decodes']==0
    assert len(audit['pairs'])==820 and audit['metadata_probes']==13
    assert audit['source_pairs_with_headroom']==280
    assert audit['query_pairs_with_headroom']==450
    for pair in audit['pairs']:
        assert pair['source']['native_crop_before_512_headroom']>=1
        assert pair['query']['native_crop_before_512_headroom']>=1


def test_real_seal_preserves_inputs_and_rejects_unsafe_candidates(monkeypatch):
    module=cli(monkeypatch);out=ROOT/'artifacts/regional_native_roi_verifier_v1'
    module.protect(out);pred=module.read(out/'sealed_predictions.json')
    assert module.sha(ROOT/'scripts/run_native_roi_verifier_v1.py')==pred['code_sha256']
    assert module.sha(out/'pair_results.json')==pred['pair_results_sha256']
    assert module.sha(out/'preregistered_policies.json')==pred['policy_sha256']
    assert len(pred['predictions'])==75 and len(module.read(out/'pair_results.json'))==820
    for image in module.read(out/'native_frame_manifest.json').values():
        assert module.sha(out/image['path'])==image['sha256']
    assert module.read(out/'architecture_decision.json')['decision']=='REJECT_ALL_NATIVE_ROI_REPLACEMENTS'
    semantics=module.read(out/'worker_input_semantics.json')
    assert semantics['label_records_parsed_for_generation']==0
    assert semantics['human_file_bytes_hashed_for_integrity'] is True
