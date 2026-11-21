import asyncio
import json

import pytest

from backend import server
from ideogen_pipeline import config
from ideogen_pipeline.jobs import queue
from ideogen_pipeline.cached_source import SOURCE_STAGES


def source_fixture(tmp_path,monkeypatch):
    monkeypatch.setenv('IDEOGEN_HOME',str(tmp_path/'home'))
    job=queue.create_job('url','https://fixture/source',json.dumps(config.Settings().to_json()))
    media=job.dir/'media.mkv';media.write_bytes(b'fixture')
    audio=job.dir/'audio.wav';audio.write_bytes(b'fixture')
    docs={name:{} for name in SOURCE_STAGES|{'curves'}}
    docs['ingest']={'media_path':str(media),'audio_path':str(audio)}
    docs['source_analysis']={'story_semantics':{'semantic_units':[{'semantic_unit_id':'unit'}]}}
    for name,data in docs.items():(job.dir/f'{name}.json').write_text(json.dumps({'schema_version':1,'data':data}))
    return job


def test_repeat_generation_seeds_cache_without_downloader_or_analysis(tmp_path,monkeypatch):
    parent=source_fixture(tmp_path,monkeypatch)
    before={p.name:p.read_bytes() for p in parent.dir.iterdir() if p.is_file()}
    monkeypatch.setattr(server,'_requires_laptop_download',lambda *_:pytest.fail('Downloader consulted'))
    started=[]
    class Thread:
        def __init__(self,**kwargs):self.kwargs=kwargs
        def start(self):started.append(self.kwargs)
    monkeypatch.setattr(server.threading,'Thread',Thread)
    response=asyncio.run(server.run_job({'source':parent.source,'generation_config':{
        'layout':{'clip_style_preset_id':'ideogen_clean'},'user_overrides':{'cached_source_job_id':parent.id}}}))
    target=queue.get_job(response['job_id'])
    assert target.id!=parent.id and len(started)==1
    assert json.loads((target.dir/'cached_source_v1.json').read_text())['source_job_id']==parent.id
    assert before=={p.name:p.read_bytes() for p in parent.dir.iterdir() if p.is_file()}


def test_wrong_cached_source_rejected_before_job_creation(tmp_path,monkeypatch):
    parent=source_fixture(tmp_path,monkeypatch);before=len(queue.list_jobs())
    with pytest.raises(server.HTTPException) as error:
        asyncio.run(server.run_job({'source':'https://fixture/different','generation_config':{'user_overrides':{'cached_source_job_id':parent.id}}}))
    assert error.value.status_code==400 and len(queue.list_jobs())==before
