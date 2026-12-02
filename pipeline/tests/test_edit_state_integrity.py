"""Invalid editor payloads cannot change previously saved work. No media I/O."""
import json

import pytest

from ideogen_pipeline.edits import store
from ideogen_pipeline.edits.timeline import ClipEdit, Overlay, validate_retained_ranges


@pytest.mark.parametrize('patch', [
    {'start': 10**400}, {'end': 10**400}, {'start': '0'},
    {'end': 366*86400+1}, {'remove_dead_space': 'false'},
    {'remove_dead_space': 1}, {'disabled_cuts': '12'},
    {'disabled_cuts': [True]}, {'disabled_cuts': [-1]},
    {'disabled_cuts': [[0]]}, {'disabled_cuts': [10**400]},
    {'kept_pauses': [[1, 1]]}, {'kept_pauses': [[0, 10**400]]}, {'kept_pauses': [[False, 1]]},
    {'camera_mode': []}, {'camera_mode': 'unknown'}, {'caption_preset': {}},
    {'cut_policy': []}, {'overlays': None}, {'overlays': [False]},
    {'overlays': [{'id': 'a', 'query': '', 'x': float('nan')}]},
    {'overlays': [{'id': 'a', 'query': '', 'scale': 0}]},
    {'overlays': [{'id': 'a', 'query': '', 'y': 2}]},
    {'overlays': [{'id': 'a', 'query': '', 'end': 10**400}]},
    {'overlays': [{'id': 'a', 'query': '', 'start': 2, 'end': 1}]},
    {'overlays': [{'id': 'a', 'query': '', 'animation': []}]},
    {'overlays': [{'id': 'a', 'query': None}]},
    {'overlays': [{'id': 'a', 'query': ''}]*2},
    {'retained_ranges': [[0, 10**400]]},
    {'future': float('inf')},
])
def test_bad_payload_preserves_all_saved_clips(tmp_path, patch):
    store.merge_patch(tmp_path, {'0': {'start': 0, 'end': 20}, '1': {'start': 30, 'end': 40}})
    path = store.path_for(tmp_path)
    before = path.read_bytes()
    with pytest.raises(ValueError):
        store.merge_patch(tmp_path, {'1': {'end': 45}, '0': patch})
    assert path.read_bytes() == before
    assert not list(tmp_path.glob('.clip_edits.*.tmp'))


@pytest.mark.parametrize('raw', [
    b'{"0":{"start":0,"end":20,"future":NaN}}',
    b'{"0":{"start":0,"end":20,"future":1e999}}',
    b'{"0":{"start":0,"end":20,"end":30}}',
    b'{"0":{"start":0,"end":20},"0":{"start":5,"end":10}}',
    b'{"01":{"start":0,"end":20}}',
    b'{"100001":{"start":0,"end":20}}',
])
def test_ambiguous_or_nonfinite_saved_json_is_preserved(tmp_path, raw):
    store.path_for(tmp_path).write_bytes(raw)
    with pytest.raises(store.EditStateError):
        store.merge_patch(tmp_path, {'0': {'start': 0, 'end': 25}})
    assert store.path_for(tmp_path).read_bytes() == raw


def test_bounded_read_and_write_agree(tmp_path, monkeypatch):
    store.merge_patch(tmp_path, {'0': {'start': 0, 'end': 20}})
    before = store.path_for(tmp_path).read_bytes()
    monkeypatch.setattr(store, 'MAX_EDIT_BYTES', len(before) + 20)
    with pytest.raises(ValueError, match='metadata limit'):
        store.merge_patch(tmp_path, {'0': {'future': 'x'*200}})
    assert store.path_for(tmp_path).read_bytes() == before
    monkeypatch.setattr(store, 'MAX_EDIT_BYTES', len(before) - 1)
    with pytest.raises(store.EditStateError):
        store.load(tmp_path)
    assert store.path_for(tmp_path).read_bytes() == before


def test_invalid_legacy_settings_give_recoverable_error(tmp_path):
    raw = b'{"0":{"start":0,"end":20,"remove_dead_space":"false"}}'
    store.path_for(tmp_path).write_bytes(raw)
    with pytest.raises(store.EditStateError):
        store.load(tmp_path)
    assert store.path_for(tmp_path).read_bytes() == raw


def test_long_index_and_huge_range_are_validation_errors(tmp_path):
    with pytest.raises(ValueError):
        store.merge_patch(tmp_path, {'1'*5000: {'start': 0, 'end': 20}})
    with pytest.raises(ValueError):
        validate_retained_ranges([[0, 10**400]], 0, 20)


def test_valid_edit_roundtrip_preserves_controls_and_future_fields(tmp_path):
    edit = ClipEdit(0, 20, remove_dead_space=False, disabled_cuts=[0, 2],
                    camera_mode='locked', overlays=[Overlay('one', 'a landscape')],
                    retained_ranges=[[0, 5], [10, 20]])
    store.merge_patch(tmp_path, {'0': {**edit.to_json(), 'future': {'label': 'Română 🎬'}}})
    assert store.load(tmp_path)['0'].to_json() == edit.to_json()
    assert json.loads(store.path_for(tmp_path).read_text(encoding='utf-8'))['0']['future']['label'] == 'Română 🎬'


def test_suggestions_cannot_attach_to_a_trim_changed_while_planning(tmp_path):
    captured = ClipEdit(0, 20, cut_policy='manual')
    store.save(tmp_path, {'0': captured})
    store.merge_patch(tmp_path, {'0': {'start': 5}})
    before = store.path_for(tmp_path).read_bytes()
    with pytest.raises(ValueError, match='timing or transcript changed'):
        store.add_overlays(tmp_path, 0, captured, [Overlay('planned', 'old word cue')], verify_timing=True)
    assert store.path_for(tmp_path).read_bytes() == before
