from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import json
import threading

import pytest

from ideogen_pipeline.edits import store
from ideogen_pipeline.edits.caption_corrections import apply_corrections,validate_corrections
from ideogen_pipeline.edits.timeline import ClipEdit,Overlay,TimeRemap,resolve_edit_ranges
from ideogen_pipeline.captions.ass import Word,build_ass


def correction(**changes):
    return {'start':15.,'end':15.5,'original':'Micheal','replacement':'Michael',**changes}


def test_correction_survives_save_and_time_remapping_without_retranscription(tmp_path):
    words=[{'word':'Before','start':10.,'end':10.5,'speaker':'speaker-1'},
           {'word':'Micheal','start':15.,'end':15.5,'speaker':'speaker-1'}]
    original=deepcopy(words)
    store.merge_patch(tmp_path,{'0':{'start':10.,'end':20.,'caption_corrections':[correction()]}})
    edit=store.load(tmp_path)['0']
    corrected,audit=apply_corrections(words,edit.caption_corrections)
    remapped=TimeRemap([(10,12),(14,20)]).remap_words(corrected)
    assert remapped[1]['word']=='Michael' and remapped[1]['start']==3
    assert remapped[1]['speaker']=='speaker-1'
    assert words==original and not audit['original_asr_modified']
    assert len(audit['applied'])==1 and not audit['unapplied']
    document=build_ass([Word(w['word'],w['start'],w['end']) for w in remapped],[])
    assert 'MICHAEL' in document and 'MICHEAL' not in document


def test_stale_or_ambiguous_source_anchor_never_changes_another_word():
    words=[{'word':'Micheal','start':20.,'end':20.5}]
    result,audit=apply_corrections(words,[correction()])
    assert result==words and audit['unapplied']==[correction()]
    words=[{'word':'Micheal','start':15.,'end':15.5}]*2
    result,audit=apply_corrections(words,[correction()])
    assert result==words and not audit['applied']


@pytest.mark.parametrize('changes',[{'start':float('nan')},{'end':float('inf')},{'start':True},{'end':14},
                                     {'replacement':''},{'replacement':'a\nb'},{'replacement':'x'*81},{'original':None}])
def test_invalid_word_corrections_are_rejected(changes):
    with pytest.raises(ValueError):validate_corrections([correction(**changes)])


def test_unknown_fields_and_other_clips_survive_partial_patch(tmp_path):
    store.merge_patch(tmp_path,{'0':{'start':0,'end':30,'future_field':{'keep':True}},'1':{'start':30,'end':50}})
    store.merge_patch(tmp_path,{'0':{'caption_corrections':[correction()]}})
    saved=json.loads(store.path_for(tmp_path).read_text(encoding='utf-8'))
    assert saved['0']['future_field']=={'keep':True}
    assert saved['1']=={'start':30,'end':50}
    assert saved['0']['caption_corrections']==[correction()]


def test_concurrent_patch_writers_preserve_every_clip(tmp_path):
    barrier=threading.Barrier(8)
    def save(index):
        barrier.wait()
        store.merge_patch(tmp_path,{str(index):{'start':index*10,'end':index*10+5}})
    with ThreadPoolExecutor(max_workers=8) as pool:list(pool.map(save,range(8)))
    assert len(store.load(tmp_path))==8
    assert not list(tmp_path.glob('*.tmp'))


def test_corrupt_edit_file_is_never_replaced_with_empty_state(tmp_path):
    path=store.path_for(tmp_path);path.write_bytes(b'{incomplete json')
    with pytest.raises(store.EditStateError):store.merge_patch(tmp_path,{'0':{'start':0,'end':10}})
    assert path.read_bytes()==b'{incomplete json'


def test_failed_atomic_replace_keeps_previous_edits(tmp_path,monkeypatch):
    store.merge_patch(tmp_path,{'0':{'start':0,'end':20}})
    before=store.path_for(tmp_path).read_bytes()
    def fail(*args):raise OSError('simulated storage failure')
    monkeypatch.setattr(store.os,'replace',fail)
    with pytest.raises(OSError):store.merge_patch(tmp_path,{'0':{'end':21}})
    assert store.path_for(tmp_path).read_bytes()==before
    assert not list(tmp_path.glob('*.tmp'))


def test_overlay_suggestions_preserve_caption_fixes_and_existing_fields(tmp_path):
    store.merge_patch(tmp_path,{'0':{'start':0,'end':30,'caption_corrections':[correction()],'future_field':'keep'}})
    updated=store.add_overlays(tmp_path,0,ClipEdit(0,30),[Overlay('one','test'),Overlay('one','duplicate')])
    assert len(updated.overlays)==1 and updated.caption_corrections==[correction()]
    assert json.loads(store.path_for(tmp_path).read_text())['0']['future_field']=='keep'


def test_invalid_patch_leaves_entire_existing_snapshot_unchanged(tmp_path):
    store.merge_patch(tmp_path,{'0':{'start':0,'end':30}})
    before=store.path_for(tmp_path).read_bytes()
    with pytest.raises(ValueError):store.merge_patch(tmp_path,{'0':{'end':40},'1':{'start':10,'end':2}})
    assert store.path_for(tmp_path).read_bytes()==before


def test_caption_only_edits_preserve_generated_multi_span_cut_plan(tmp_path):
    edit=ClipEdit(10,30,caption_corrections=[correction()],retained_ranges=[[10,12],[14,25]])
    store.merge_patch(tmp_path,{'0':edit.to_json()})
    reloaded=store.load(tmp_path)['0']
    ranges,cuts=resolve_edit_ranges(reloaded,[],[])
    assert ranges==[(10,12),(14,25)] and cuts==[]
    store.merge_patch(tmp_path,{'0':{'caption_preset':'classic'}})
    assert resolve_edit_ranges(store.load(tmp_path)['0'],[],[])[0]==ranges
    # Explicit changes from an older client clear inherited source cuts too.
    store.merge_patch(tmp_path,{'0':{'end':28}})
    assert store.load(tmp_path)['0'].cut_policy=='manual'
    assert resolve_edit_ranges(store.load(tmp_path)['0'],[],[])[0]==[(10,28)]


def test_new_clip_inherits_rendered_ranges_but_legacy_manual_edits_do_not():
    saved=[[10000,12000],[14000,25000]]
    assert resolve_edit_ranges(ClipEdit(10,30),[],[],saved)[0]==[(10,12),(14,25)]
    legacy=ClipEdit.from_json({'start':10,'end':30,'remove_dead_space':False})
    assert resolve_edit_ranges(legacy,[],[],saved)[0]==[(10,30)]


@pytest.mark.parametrize('ranges',[[[0,20],[10,25]],[[10,40]],[[12,10]],[[float('nan'),20]]])
def test_invalid_inherited_ranges_are_held_instead_of_silently_recut(ranges):
    with pytest.raises(ValueError):resolve_edit_ranges(ClipEdit(10,30,retained_ranges=ranges),[],[])


def test_empty_or_invalid_saved_mapping_is_not_replaced_with_a_continuous_cut():
    for ranges in ([],[[True,20000]],'invalid'):
        with pytest.raises(ValueError):resolve_edit_ranges(ClipEdit(0,30),[],[],ranges)
