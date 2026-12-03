"""Backend integration with the renderer replaced by a metadata fixture."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Event
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import server
from ideogen_pipeline import cli
from ideogen_pipeline.edits import store, visuals
from ideogen_pipeline.edits import render_clip as renderer
from ideogen_pipeline.edits.timeline import ClipEdit, Overlay, resolve_edit_ranges
from backend.clip_render_jobs import ClipRenderJobs


@pytest.mark.parametrize('fail', [False, True])
def test_render_exclusion_scoped_events_and_failure_cleanup(tmp_path, monkeypatch, fail):
    workers, events = [], []
    monkeypatch.setattr(server,'_clip_render_jobs',ClipRenderJobs(max_active=1))
    monkeypatch.setattr(server.queue, 'get_job', lambda job_id: SimpleNamespace(dir=tmp_path))
    monkeypatch.setattr(server, '_broadcast_sync', events.append)
    monkeypatch.setattr(server.threading.Thread, 'start', lambda thread: workers.append(thread))
    def render(job_dir, index, emit):
        emit(.5, 'metadata fixture')
        if fail:
            raise RuntimeError('simulated render failure')
        return {'clip':index}
    monkeypatch.setattr(renderer, 'render_clip_edit', render)
    result = asyncio.run(server.render_clip('test-project',0))
    assert result == {'ok':True,'job_id':'test-project','clip_index':0}
    with pytest.raises(server.HTTPException) as blocked:
        asyncio.run(server.render_clip('test-project',1))
    assert blocked.value.status_code == 409
    with pytest.raises(server.HTTPException) as full:
        asyncio.run(server.render_clip('different-project',0))
    assert full.value.status_code==429
    assert full.value.headers['Retry-After']=='3'
    workers.pop().run()
    assert len(events) == 2
    assert all(e['job_id']=='test-project' and e['clip_index']==0 for e in events)
    assert events[-1]['event']=='result' and events[-1]['ok'] is not fail
    assert asyncio.run(server.render_clip('test-project',1))['ok']
    workers.pop().run()


def test_thread_start_failure_releases_its_own_render_slot(tmp_path,monkeypatch):
    jobs=ClipRenderJobs(max_active=1)
    monkeypatch.setattr(server,'_clip_render_jobs',jobs)
    monkeypatch.setattr(server.queue,'get_job',lambda job_id:SimpleNamespace(dir=tmp_path))
    def fail(thread): raise RuntimeError('Cannot start worker')
    monkeypatch.setattr(server.threading.Thread,'start',fail)
    with pytest.raises(RuntimeError,match='Cannot start worker'):
        asyncio.run(server.render_clip('project',0))
    assert jobs.claim_lease('next-project').accepted


@pytest.mark.parametrize('entrypoint', ['backend', 'pipeline_api'])
def test_render_uses_the_confirmed_revision_after_a_later_save(tmp_path, monkeypatch, entrypoint):
    job = SimpleNamespace(id='job', dir=tmp_path)
    monkeypatch.setattr(server.queue, 'get_job', lambda _: job)
    monkeypatch.setattr(server, '_clip_render_jobs', ClipRenderJobs(max_active=1))
    (tmp_path / 'score.json').write_text(json.dumps({'data': {'clips': [{'start': 0, 'end': 10}]}}))
    store.merge_patch(tmp_path, {'0': {'start': 0, 'end': 10, 'caption_preset': 'dylan'}})
    _, old_revision = store.edit_snapshot(tmp_path, 0, {})
    store.merge_patch(tmp_path, {'0': {'caption_preset': 'documentary'}})
    _, approved_revision = store.edit_snapshot(tmp_path, 0, {})

    release, completed = Event(), Event()
    received, messages = [], []

    def render(job_dir, index, emit, *, edit_snapshot):
        assert release.wait(15), 'Fixture render timed out'
        received.append(edit_snapshot.caption_preset)
        emit(.5, 'metadata fixture')
        return {'clip': index}

    def broadcast(message):
        messages.append(message)
        if message['event'] == 'result':
            completed.set()

    monkeypatch.setattr(renderer, 'render_clip_edit', render)
    app = server.app
    if entrypoint == 'pipeline_api':
        from ideogen_pipeline import api
        app = api.app

        async def send(message):
            broadcast(message)

        monkeypatch.setattr(api.manager, 'broadcast', send)
    else:
        monkeypatch.setattr(server, '_broadcast_sync', broadcast)

    async def verify():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            path = '/api/jobs/job/clips/0/render'
            stale = await client.post(path, headers={'If-Match': old_revision})
            assert stale.status_code == 412
            assert messages == []
            accepted = await client.post(path, headers={'If-Match': approved_revision})
            assert accepted.status_code == 200
            store.merge_patch(tmp_path, {'0': {'caption_preset': 'dylan'}})
            release.set()
            assert await asyncio.to_thread(completed.wait, 15)

    try:
        asyncio.run(verify())
    finally:
        release.set()
    assert received == ['documentary']
    assert store.load(tmp_path)['0'].caption_preset == 'dylan'
    assert [message['event'] for message in messages] == ['progress', 'result']
    assert all(message['job_id'] == 'job' and message['clip_index'] == 0 for message in messages)
    assert messages[-1]['ok'] is True


def test_pause_preview_after_trim_keeps_the_selected_source_pause(tmp_path, monkeypatch):
    words = [
        {'word': 'first', 'start': 1, 'end': 2},
        {'word': 'second', 'start': 6, 'end': 7},
        {'word': 'third', 'start': 12, 'end': 13},
    ]
    stages = {
        'ingest': {'media_path': str(tmp_path / 'missing.mp4'),
                   'probe': {'duration_sec': 20, 'width': 1920, 'height': 1080}},
        'diarize': {'segments': [{'words': words}]},
        'score': {'clips': [{'start': 0, 'end': 13}]},
        'camera': {'trajectories': {'0': str(tmp_path / 'trajectory_00.json')}},
        'events': {'timeline': [], 'curves_path': str(tmp_path / 'curves.json')},
        'render': {'outputs': []},
    }
    for name, data in stages.items():
        (tmp_path / f'{name}.json').write_text(json.dumps({'data': data}), encoding='utf-8')
    (tmp_path / 'curves.json').write_text('{"grid_sec": 1, "rms": []}', encoding='utf-8')
    (tmp_path / 'trajectory_00.json').write_text('{"fps": 1, "frames": [[0, 0, 608, 1080]]}', encoding='utf-8')
    store.merge_patch(tmp_path, {'0': {'start': 0, 'end': 13, 'remove_dead_space': True, 'disabled_cuts': [1]}})
    saved = store.path_for(tmp_path).read_bytes()
    monkeypatch.setattr(server.queue, 'get_job', lambda _: SimpleNamespace(dir=tmp_path))
    client = TestClient(server.app)
    url = '/api/jobs/test-project/edit'

    context = client.post(f'{url}/context', json={'clip': 0}).json()
    assert context['edit_revision'] == store.edit_snapshot(tmp_path, 0, stages['score']['clips'][0])[1]
    assert context['edit']['kept_pauses'] == [[2.15, 5.85]]
    assert context['edit']['disabled_cuts'] == []
    assert [cut['active'] for cut in context['pause_preview']['cuts']] == [True, False, True]
    assert resolve_edit_ranges(store.load(tmp_path)['0'], words, [])[0] == [
        tuple(row) for row in context['pause_preview']['ranges']
    ]

    draft = {**context['edit'], 'start': 2.5}
    response = client.post(f'{url}/pause-preview', json=draft)
    assert response.status_code == 200
    preview = response.json()
    assert [(c['start'], c['active'], c['kept_pause_indexes']) for c in preview['cuts']] == [
        (2.65, False, [0]), (7.15, True, []),
    ]
    assert preview['ranges'] == [[2.5, 7.15], [11.85, 13]]

    # The selected pause can leave the trim without disabling a different cut.
    moved = client.post(f'{url}/pause-preview', json={**draft, 'start': 7.5}).json()
    assert [cut['active'] for cut in moved['cuts']] == [True]
    assert client.post(f'{url}/pause-preview', json={**draft, 'end': 21}).status_code == 422
    assert client.post(f'{url}/pause-preview', json={**draft, 'kept_pauses': [[6, 2]]}).status_code == 422
    assert store.path_for(tmp_path).read_bytes() == saved

    assert client.put('/api/jobs/test-project/edits', json={'0': draft}).status_code == 200
    ranges, cuts = resolve_edit_ranges(store.load(tmp_path)['0'], words, [])
    assert [list(row) for row in ranges] == preview['ranges']
    assert cuts == preview['cuts']
    reopened = client.post(f'{url}/context', json={'clip': 0}).json()
    assert reopened['edit']['start'] == 2.5
    assert reopened['trajectory']['source_start'] == 0
    assert reopened['trajectory']['source_end'] == 13

    published = tmp_path / 'published.json'
    published.write_text(json.dumps({
        'edit_decisions': {'retained_ranges_ms': [[2500, 7150], [11850, 13000]]},
        'tracks': {'video': [{'camera': {'fps': 25, 'frames': [[20, 0, 608, 1080]]}}]},
    }), encoding='utf-8')
    (tmp_path / 'render.json').write_text(json.dumps({
        'data': {'outputs': [{'clip': 0, 'edit_timeline': str(published)}]},
    }), encoding='utf-8')
    result = client.post(f'{url}/context', json={'clip': 0}).json()
    assert result['published_framing']['clock'] == 'output'
    assert result['published_framing']['frames'] == [[20, 0, 608, 1080]]


@pytest.mark.parametrize('entrypoint', ['backend', 'pipeline_api'])
def test_framing_preview_reads_saved_analysis_without_video(tmp_path, monkeypatch, entrypoint):
    def observation(time, x):
        return {'timestamp': time, 'faces': [{'confidence': .99,
                 'bbox': {'x': x, 'y': .2, 'width': .1, 'height': .3}}]}

    stages = {
        'ingest': {'media_path': str(tmp_path / 'absent.mp4'),
                   'probe': {'duration_sec': 20, 'width': 1920, 'height': 1080}},
        'camera': {'clipping_style': 'podcast_dynamic', 'camera_settings': {'speaker_change': 'pan'}},
        'source_analysis': {'raw_visual_observations': [observation(4, .12), observation(5, .12),
                                                         observation(6, .75), observation(7, .75)]},
    }
    for name, data in stages.items():
        (tmp_path / f'{name}.json').write_text(json.dumps({'data': data}), encoding='utf-8')
    export_frames = renderer._trajectory_for(
        tmp_path, 0, ClipEdit(4, 8), {'start': 4, 'end': 8}, server.config.Settings(), lambda *_: None,
    )['frames']
    def forbidden(*args, **kwargs):
        pytest.fail('Preview opened the render camera path')
    monkeypatch.setattr(renderer, '_trajectory_for', forbidden)
    monkeypatch.setattr(server.queue, 'get_job', lambda _: SimpleNamespace(dir=tmp_path))
    app = server.app
    if entrypoint == 'pipeline_api':
        from ideogen_pipeline.api import app
    client = TestClient(app)
    path = '/api/jobs/job/edit/framing-preview'
    draft = {'start': 4, 'end': 8}
    default = client.post(path, json=draft)
    assert default.status_code == 200
    pan = default.json()['trajectory']
    locked = client.post(path, json={**draft, 'camera_mode': 'locked'}).json()['trajectory']
    assert pan['clock'] == 'source' and (pan['source_start'], pan['source_end']) == (4, 8)
    assert pan['frames'] == export_frames
    assert len({tuple(frame) for frame in pan['frames']}) > 1
    assert len({tuple(frame) for frame in locked['frames']}) == 1
    assert client.post(path, json={**draft, 'end': 21}).status_code == 422
    assert not store.path_for(tmp_path).exists()


@pytest.mark.parametrize('entrypoint', ['backend', 'pipeline_api'])
def test_caption_preview_uses_retained_words_and_corrected_output_time(tmp_path, monkeypatch, entrypoint):
    published = tmp_path / 'published.json'
    timeline = {
        'edit_decisions': {'retained_ranges_ms': [[0, 2000], [5000, 8000]]},
        'tracks': {'captions': [{'style': {'display_mode': 'one-word', 'layout_positions': [
            {'start_s': 2.35, 'end_s': 2.45, 'position': {'x': .4, 'y': .53}},
        ]}}]},
    }
    published.write_text(json.dumps(timeline), encoding='utf-8')
    curves = tmp_path / 'curves.json'
    curves.write_text('{"grid_sec": 1, "rms": []}', encoding='utf-8')
    stages = {
        'ingest': {'probe': {'duration_sec': 8}},
        'diarize': {'segments': [{'words': [
            {'word': 'first', 'start': 1.7, 'end': 2},
            {'word': 'removed', 'start': 3, 'end': 3.5},
            {'word': 'last', 'start': 5.2, 'end': 5.5},
        ]}]},
        'events': {'timeline': [], 'curves_path': str(curves)},
        'score': {'clips': [{'start': 0, 'end': 8}]},
        'render': {'outputs': [{'clip': 0, 'edit_timeline': str(published)}]},
    }
    for name, data in stages.items():
        (tmp_path / f'{name}.json').write_text(json.dumps({'data': data}), encoding='utf-8')
    monkeypatch.setattr(server.queue, 'get_job', lambda _: SimpleNamespace(dir=tmp_path))
    app = server.app
    if entrypoint == 'pipeline_api':
        from ideogen_pipeline.api import app
    client = TestClient(app)
    draft = {'start': 0, 'end': 8, 'cut_policy': 'inherit', 'caption_corrections': [
        {'original': 'last', 'replacement': 'corrected', 'start': 5.2, 'end': 5.5},
    ]}
    path = '/api/jobs/job/edit/caption-preview'
    response = client.post(path, json=draft)
    assert response.status_code == 200
    cues = response.json()['cues']
    assert [cue['words'] for cue in cues] == [['first'], ['corrected'], ['corrected'], ['corrected']]
    assert cues[1]['start'] == pytest.approx(2.2)
    assert cues[1]['end'] == cues[2]['start'] == 2.35
    assert cues[2]['end'] == cues[3]['start'] == 2.45
    assert cues[2]['position'] == {'x': .4, 'y': .53}
    assert all('position' not in cue for cue in (cues[0], cues[1], cues[3]))
    timeline['tracks']['captions'] = []
    published.write_text(json.dumps(timeline), encoding='utf-8')
    assert client.post(path, json=draft).json() == {'ok': True, 'style': None, 'cues': []}
    timeline['tracks'] = {}
    published.write_text(json.dumps(timeline), encoding='utf-8')
    config = {'captions': {'preset_id': 'dylan', 'enabled': True}}
    monkeypatch.setattr(renderer.generation_config, 'get_project_config', lambda _: {
        'saved_resolved_config': config, 'resolved_config': {'captions': {'enabled': False}},
    })
    assert client.post(path, json=draft).json()['style']['preset_id'] == 'dylan'
    assert client.post(path, json={**draft, 'caption_preset': 'documentary'}).json()['style']['preset_id'] == 'documentary'
    config['captions']['enabled'] = False
    assert client.post(path, json=draft).json()['cues'] == []
    assert not store.path_for(tmp_path).exists()


@pytest.mark.parametrize('entrypoint', ['backend', 'pipeline_api'])
def test_stale_clip_editor_cannot_overwrite_a_newer_save(tmp_path, monkeypatch, entrypoint):
    monkeypatch.setattr(server.queue, 'get_job', lambda _: SimpleNamespace(dir=tmp_path))
    app = server.app
    if entrypoint == 'pipeline_api':
        from ideogen_pipeline.api import app
    client = TestClient(app)
    path = '/api/jobs/job/edits'
    draft = {'start': 0, 'end': 10, 'caption_preset': 'dylan'}
    _, initial = store.edit_snapshot(tmp_path, 0, draft)
    first = client.put(path, json={'0': draft}, headers={'If-Match': initial})
    assert first.status_code == 200
    revision = first.json()['edit_revision']
    assert revision != initial
    assert client.put(path, json={'1': {'start': 1, 'end': 3}}).status_code == 200
    refreshed = client.put(path, json={'0': {'caption_preset': 'documentary'}}, headers={'If-Match': revision})
    assert refreshed.status_code == 200
    before = store.path_for(tmp_path).read_bytes()
    stale = client.put(path, json={'0': {**draft, 'camera_mode': 'locked'}}, headers={'If-Match': revision})
    assert stale.status_code == 412
    assert store.path_for(tmp_path).read_bytes() == before
    latest, etag = store.edit_snapshot(tmp_path, 0, draft)
    assert etag == refreshed.json()['edit_revision']
    assert latest.caption_preset == 'documentary'
    assert latest.camera_mode is None

    def save_camera(mode):
        return client.put(path, json={'0': {'camera_mode': mode}}, headers={'If-Match': etag})

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(save_camera, ('locked', 'pan')))
    assert sorted(response.status_code for response in responses) == [200, 412]
    winner = next(response for response in responses if response.status_code == 200)
    assert store.edit_snapshot(tmp_path, 0, draft)[1] == winner.json()['edit_revision']


@pytest.mark.parametrize('entrypoint', ['backend', 'pipeline_api', 'cli'])
def test_visual_suggestions_follow_published_playback_for_a_variant(tmp_path, monkeypatch, capsys, entrypoint):
    words = [
        {'word': 'Opening', 'start': 101, 'end': 102},
        {'word': 'Removed', 'start': 107, 'end': 108},
        {'word': 'Payoff', 'start': 112, 'end': 113},
    ]
    published = tmp_path / 'published.json'
    published.write_text('{"edit_decisions":{"retained_ranges_ms":[[100000,105000],[110000,115000]]}}', encoding='utf-8')
    stages = {
        'score': {'clips': [{'start': 0, 'end': 5}, {'start': 100, 'end': 115}]},
        'diarize': {'segments': [{'words': words}]},
        'render': {'outputs': [{'clip': 4, 'source_clip_index': 1, 'edit_timeline': str(published)}]},
    }
    for name, data in stages.items():
        (tmp_path / f'{name}.json').write_text(json.dumps({'data': data}), encoding='utf-8')
    monkeypatch.setattr(server.queue, 'get_job', lambda _: SimpleNamespace(dir=tmp_path, settings_json='{}'))

    def plan(transcript, _mode):
        assert [(word['word'], word['start']) for word in transcript] == [('Opening', 1), ('Payoff', 7)]
        return [
            {'query': 'Payoff', 'phrase': 'Payoff', 'start': 7, 'end': 12},
            {'query': 'Outside', 'phrase': 'Outside', 'start': 10, 'end': 11},
        ]

    def fetch(query, _directory, prefer):
        assert query == 'Payoff' and prefer == 'pexels'
        image = tmp_path / 'overlays' / 'visual.jpg'
        image.parent.mkdir()
        image.write_bytes(b'image sentinel')
        return str(image), prefer

    monkeypatch.setattr(visuals, 'plan_overlays', plan)
    monkeypatch.setattr(visuals, 'fetch_image', fetch)
    if entrypoint == 'cli':
        args = SimpleNamespace(job_id='job', clip=4, edit_cmd='suggest-visuals', prefer='pexels')
        assert cli.cmd_edit(args) == 0
        result = json.loads(capsys.readouterr().out)
    else:
        app = server.app
        if entrypoint == 'pipeline_api':
            from ideogen_pipeline.api import app
        result = TestClient(app).post('/api/jobs/job/edit/suggest-visuals', json={'clip': 4}).json()
    assert result['ok'] is True
    assert [(item['start'], item['end']) for item in result['edit']['overlays']] == [(7, 10)]
    saved = store.load(tmp_path)['4'].overlays[0]
    assert saved.start == 7
    assert saved.image_path == 'overlays/visual.jpg'


@pytest.mark.parametrize('entrypoint', ['backend', 'pipeline_api'])
def test_overlay_image_follows_the_current_job_and_saved_clip(tmp_path, monkeypatch, entrypoint):
    project = tmp_path / 'relocated project'
    image = project / 'overlays' / 'batch-a' / 'Imagine #1.png'
    image.parent.mkdir(parents=True)
    image.write_bytes(b'relocated overlay')
    (project / 'overlays' / image.name).write_bytes(b'wrong same-name file')

    home = tmp_path / 'configured storage'
    staged = home / 'uploads' / 'imported.png'
    staged.parent.mkdir(parents=True)
    staged.write_bytes(b'explicit upload')
    external = tmp_path / 'outside.png'
    external.write_bytes(b'outside storage')
    (project / 'overlays' / 'metadata.json').write_text('{}', encoding='utf-8')

    identifier = 'Speech / Română #1'
    store.save(project, {'3': ClipEdit(0, 5, overlays=[
        Overlay(identifier, 'cue', image_path=r'C:\Old\jobs\old-id\overlays\batch-a\Imagine #1.png'),
        Overlay('imported', 'local upload', source='upload', image_path=str(staged)),
        Overlay('external', 'private file', source='upload', image_path=str(external)),
        Overlay('wrong-type', 'metadata', image_path='overlays/metadata.json'),
    ])})
    saved = store.path_for(project).read_bytes()
    monkeypatch.setattr(server.queue, 'get_job', lambda job_id: SimpleNamespace(dir=project) if job_id == 'job' else None)
    if entrypoint == 'pipeline_api':
        from ideogen_pipeline import api
        monkeypatch.setattr(api.config, 'home_dir', lambda: home)
        app = api.app
    else:
        monkeypatch.setattr(server, '_home', lambda: home)
        app = server.app
    client = TestClient(app)
    url = '/api/jobs/job/clips/3/overlay-image'
    image_response = client.get(url, params={'overlay_id': identifier})
    assert image_response.status_code == 200
    assert image_response.headers['content-type'] == 'image/png'
    assert image_response.content == b'relocated overlay'
    assert client.get(url, params={'overlay_id': 'imported'}).content == b'explicit upload'
    for overlay_id in ('external', 'wrong-type', '../unknown', 'missing'):
        assert client.get(url, params={'overlay_id': overlay_id}).status_code == 404
    assert client.get(url.replace('/clips/3/', '/clips/4/'), params={'overlay_id': identifier}).status_code == 404
    assert client.get(url.replace('/jobs/job/', '/jobs/other/'), params={'overlay_id': identifier}).status_code == 404
    # Undo can restore a local image to the draft before that overlay is saved again.
    draft = {'overlay_id': 'restored', 'draft_ref': 'overlays/batch-a/Imagine #1.png'}
    assert client.get(url, params=draft).content == b'relocated overlay'
    assert client.get(url, params={**draft, 'draft_ref': '../outside.png'}).status_code == 404
    assert client.get(url, params={**draft, 'draft_ref': str(external), 'imported': True}).status_code == 404
    image.unlink()
    assert client.get(url, params={'overlay_id': identifier}).status_code == 404
    assert store.path_for(project).read_bytes() == saved
