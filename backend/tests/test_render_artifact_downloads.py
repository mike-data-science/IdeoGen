"""Route integration with metadata sentinels; never process video."""
import asyncio
import json
from types import SimpleNamespace

import pytest

from backend import server


@pytest.fixture
def restored(tmp_path,monkeypatch):
    job=tmp_path/'jobs'/'restored';clips=job/'clips';clips.mkdir(parents=True)
    for name in ('clip.mp4','clip.ass','clip.json','thumb.png'):
        (clips/name).write_text('metadata sentinel')
    output={'clip':0,'path':r'C:\old\jobs\old-id\clips\clip.mp4',
            'edit_timeline':'/old/jobs/old-id/clips/clip.json',
            'ass':'/old/clips/clip.ass','thumbnail_path':'/old/clips/thumb.png','duration':10}
    (job/'render.json').write_text(json.dumps({'data':{'outputs':[output]}}))
    monkeypatch.setattr(server.queue,'get_job',lambda *_:SimpleNamespace(dir=job,source="fixture",source_provenance_json=None))
    monkeypatch.setattr(server,'_home',lambda:tmp_path)
    return job,clips


def test_downloads_use_restored_paths_and_leave_manifest_intact(restored):
    job,clips=restored
    before=(job/'render.json').read_bytes()
    video=asyncio.run(server.download_clip('restored',0))
    data=server.download_edit_data('restored',0)
    assert str(video.path)==str((clips/'clip.mp4').resolve())
    assert str(data.path)==str((clips/'clip.json').resolve())
    projected=server._read_stage(job,'render')['outputs'][0]
    assert projected['ass']==str((clips/'clip.ass').resolve())
    assert projected['thumbnail_path']==str((clips/'thumb.png').resolve())
    assert (job/'render.json').read_bytes()==before


def test_preview_receives_local_clip_and_only_returns_redirect(restored,monkeypatch):
    _,clips=restored
    from ideogen_pipeline.render import preview
    def ensure(source,duration):
        assert source==(clips/'clip.mp4').resolve()
        assert duration==10
        return (clips/'clip.mp4').resolve()
    monkeypatch.setattr(preview,'ensure_preview',ensure)
    result=server.preview_clip('restored',0)
    assert result.headers['location']=='/media/jobs/restored/clips/clip.mp4'
    assert result.headers['cache-control']=='no-store'


def test_missing_restored_artifacts_give_404(restored):
    _,clips=restored
    (clips/'clip.mp4').unlink();(clips/'clip.json').unlink()
    with pytest.raises(server.HTTPException) as video:
        asyncio.run(server.download_clip('restored',0))
    with pytest.raises(server.HTTPException) as data:
        server.download_edit_data('restored',0)
    assert video.value.status_code==data.value.status_code==404


def test_job_results_expose_playable_urls_for_restored_project(restored):
    job,_ = restored
    local_name = 'Sursă #1.mkv'
    (job/local_name).write_bytes(b'metadata sentinel')
    ingest = {'data': {'media_path': local_name}}
    checkpoint = job/'ingest.json'
    checkpoint.write_text(json.dumps(ingest), encoding='utf-8')
    before = checkpoint.read_bytes()

    results = server.job_results('restored')
    assert results['ingest']['media_url'] == '/media/jobs/restored/Surs%C4%83%20%231.mkv'
    output = results['render']['outputs'][0]
    assert output['media_url'] == '/media/jobs/restored/clips/clip.mp4'
    assert output['thumbnail_url'] == '/media/jobs/restored/clips/thumb.png'
    assert checkpoint.read_bytes() == before
