import copy
import subprocess
import wave

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from ideogen_pipeline.evaluation.equivalent_media import verify, anchors
from ideogen_pipeline.evaluation.pruner_replay import replay_inputs
from test_pruner_replay import replay


@pytest.fixture
def reference(tmp_path):
    rng=np.random.default_rng(43)
    signal=sosfilt(butter(4,[150,2200],btype='band',fs=8000,output='sos'),rng.normal(size=40*8000))
    signal=(signal/np.max(np.abs(signal))*.7*32767).astype('<i2')
    path=tmp_path/'reference.wav'
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(signal.tobytes())
    return path


@pytest.mark.parametrize('kind,expected',[('reencode','equivalent'),('trim','not_equivalent'),('drift','not_equivalent')])
def test_actual_audio_reencode_trim_and_tempo_drift(reference,tmp_path,kind,expected):
    target=tmp_path/(kind+'.mkv')
    args=['ffmpeg','-nostdin','-v','error','-i',str(reference)]
    if kind=='trim':args+=['-ss','0.4']
    if kind=='drift':args+=['-af','atempo=1.004']
    subprocess.run(args+['-c:a','flac',str(target)],check=True,capture_output=True,timeout=30)
    result=verify(reference,target)
    assert result['status']==expected
    assert result['review']['status']=='pending'
    assert result['assurance']=='sampled_audio_only'
    if kind=='drift':
        assert abs(result['reference_duration_s']-result['candidate_duration_s'])<.25
        assert result['drift_s']>.03


def equivalent():
    v=dict(status='equivalent',reference_sha256='a'*64,candidate_sha256='c'*64,
           reference_duration_s=40.,candidate_duration_s=40.,
           anchors=[dict(t_ref_s=i*5,offset_s=0.,ncc=.99) for i in range(6)])
    return dict(sha256='c'*64,verification=v,review=dict(status='approved',reviewer='human',date='2026-11-10'))


def test_bound_equivalent_copy_requires_reference_time_basis():
    entry=replay();entry['provenance'].update(source_sha256='c'*64,source_time_basis='reference')
    replay_inputs(entry,'a'*64,[equivalent()])
    del entry['provenance']['source_time_basis']
    with pytest.raises(ValueError):replay_inputs(entry,'a'*64,[equivalent()])


@pytest.mark.parametrize('change',['candidate_hash','reference_hash','reviewer','date','approval','status','metrics','short_anchors','candidate_payload'])
def test_unsafe_equivalence_rejected(change):
    entry=replay();entry['provenance'].update(source_sha256='c'*64,source_time_basis='reference');eq=equivalent()
    if change=='candidate_hash':eq['verification']['candidate_sha256']='d'*64
    if change=='reference_hash':eq['verification']['reference_sha256']='d'*64
    if change=='reviewer':eq['review']['reviewer']=None
    if change=='date':eq['review']['date']=None
    if change=='approval':eq['review']['status']='pending'
    if change=='status':eq['verification']['status']='not_equivalent'
    if change=='metrics':eq['verification']['anchors'][0]['offset_s']=.4
    if change=='short_anchors':eq['verification']['anchors']=[]
    if change=='candidate_payload':entry['candidate']['source_sha256']='a'*64
    with pytest.raises(ValueError):replay_inputs(entry,'a'*64,[eq])


def test_silent_anchors_do_not_supply_timeline_evidence():
    result=anchors(np.zeros(80000),np.zeros(80000))
    assert all(r['offset_s'] is None and r['ncc']==0 for r in result)
