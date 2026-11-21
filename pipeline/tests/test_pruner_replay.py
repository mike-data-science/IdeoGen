import copy
import pytest
from ideogen_pipeline.evaluation.pruner_replay import evaluate, boundary_bands, validate_truth


def fixture(keep=None, remove=None):
    edit = dict(id='e', source_group='s', scored_region_s=[0, 10],
                verified_keep_s=keep if keep is not None else [[0, 4]],
                verified_remove_s=remove if remove is not None else [[4, 10]],
                smoke_units_approx=[dict(text='A source sentence.', source_start_s=0, source_end_s=10)])
    return dict(boundary_tolerance_s=.3, edits=[edit], sources={'s': {'expected_source_sha256': 'a'*64}})


def run(fx, pred=(), entry=None, component='pruner'):
    return evaluate(lambda c,u:list(pred), fx['edits'][0], fx, entry, component, smoke=entry is None)


def replay():
    return dict(units=[dict(semantic_unit_id='u0', start_ms=0, end_ms=10000, transcript='Source.')],
                candidate={'semantic_unit_ids':['u0']}, provenance=dict(source_sha256='a'*64,
                transcript_version='v1',code_revision='test',code_content_hash='b'*64,
                settings={'policy':'test'},timing_quality='forced_alignment'))


def test_internal_boundary_and_clipping():
    fx=fixture([[-5,4]],[[4,15]])
    assert validate_truth(fx['edits'][0],.3)[1:]==([[0.,4.]],[[4.,10.]])
    assert [3.7,4.3] in boundary_bands([[0,4]],[[4,10]],.3)
    r=run(fx)
    assert r['scored_keep_s']==pytest.approx(3.4)
    assert r['scored_remove_s']==pytest.approx(5.4)
    assert r['boundary_excluded_s']==pytest.approx(1.2)
    assert sum(r[k] for k in ('scored_keep_s','scored_remove_s','unknown_s','boundary_excluded_s'))==pytest.approx(10)


def test_false_removal_without_removed_truth_and_union():
    r=run(fixture(remove=[]),[dict(source_start=1,source_end=3),dict(source_start=2,source_end=3)])
    assert r['false_removal_s']==2 and r['false_removal_rate']==pytest.approx(2/3.4)
    assert 'recall' not in r


def test_short_evidence_is_retained_but_unscorable():
    r=run(fixture([[0,.5]],[]))
    assert r['intervals_fully_erased_by_tolerance']==[[0,.5]]
    assert r['boundary_excluded_s']==.5 and r['scored_keep_s']==0


@pytest.mark.parametrize('a,b',[(2,1),(1,1),(0,float('nan')),(0,float('inf')),(False,1)])
def test_invalid_predictions_fail(a,b):
    with pytest.raises(ValueError):run(fixture(),[dict(source_start=a,source_end=b)])


@pytest.mark.parametrize('change',['empty_units','empty_membership','unknown_id','empty_hash','wrong_source','dup_ids'])
def test_invalid_replay_never_calls_pruner(change):
    fx=fixture();entry=replay()
    if change=='empty_units':entry['units']=[]
    if change=='empty_membership':entry['candidate']={'headline':'test'}
    if change=='unknown_id':entry['candidate']['semantic_unit_ids']=['missing']
    if change=='empty_hash':fx['sources']={}
    if change=='wrong_source':entry['provenance']['source_sha256']='c'*64
    if change=='dup_ids':entry['units']*=2
    def fail(*args):pytest.fail('Invalid replay reached pruner')
    with pytest.raises(ValueError):evaluate(fail,fx['edits'][0],fx,entry)


def test_review_and_source_group_exposure():
    fx=fixture();e=fx['edits'][0]
    assert run(fx,entry=replay())['replay_ready']
    assert not run(fx,entry=replay())['reviewed_evaluation']
    e.update(review={'status':'approved','reviewer':'test','date':'2026-11-09'},holdout_attested=True,piece_evidence=[])
    assert not run(fx,entry=replay())['reviewed_evaluation']
    e['piece_evidence']=[{'review_status':'approved'}]
    e['edit_files']=['edit.mp4']
    e['alignment']={'edit_file_sha256':{'edit.mp4':'c'*64}}
    assert run(fx,entry=replay())['generalization_evaluation']
    fx['edits'].append(dict(id='same-source',source_group='s',exposure=['selection_literals']))
    assert not run(fx,entry=replay(),component='selection')['generalization_evaluation']
    assert run(fx,entry=replay(),component='pruner')['generalization_evaluation']


def test_synthetic_replay_requires_explicit_opt_in():
    def forbidden(*args):
        pytest.fail('No pruner call without explicit replay mode')
    fx=fixture()
    with pytest.raises(ValueError, match='explicit'):
        evaluate(forbidden, fx['edits'][0], fx)


def test_review_requires_bound_files_and_verifies_actual_bytes(tmp_path):
    import hashlib
    fx=fixture();e=fx['edits'][0]
    e.update(review={'status':'approved','reviewer':'test','date':'2026-11-10'},
             piece_evidence=[{'review_status':'approved'}], edit_files=['edit.mp4'])
    assert not run(fx,entry=replay())['reviewed_evaluation']
    p=tmp_path/'edit.mp4';p.write_bytes(b'edited media')
    e['alignment']={'edit_file_sha256':{'edit.mp4':hashlib.sha256(p.read_bytes()).hexdigest()}}
    r=evaluate(lambda *_:[],e,fx,replay(),media_dir=tmp_path)
    assert r['reviewed_evaluation'] and r['edited_media_verified']
    p.write_bytes(b'changed')
    assert not evaluate(lambda *_:[],e,fx,replay(),media_dir=tmp_path)['reviewed_evaluation']
    p.unlink()
    assert not evaluate(lambda *_:[],e,fx,replay(),media_dir=tmp_path)['reviewed_evaluation']


def test_accounting_on_300_generated_valid_layouts():
    import random
    rnd=random.Random(7)
    for _ in range(300):
        keep=[];remove=[]
        for cell in range(-5,15):
            label=rnd.choice(['keep','remove','unknown'])
            if label=='keep':keep.append([cell,cell+1])
            elif label=='remove':remove.append([cell,cell+1])
        fx=fixture(keep,remove);fx['boundary_tolerance_s']=rnd.choice([0,.1,.3,.5,1.])
        r=run(fx)
        assert sum(r[k] for k in ('scored_keep_s','scored_remove_s','unknown_s','boundary_excluded_s'))==pytest.approx(10)
