"""Metadata-only relocation tests; sentinel files contain no media."""
from copy import deepcopy
import json
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from ideogen_pipeline.artifact_paths import local_broll_artifacts, overlay_artifact, project_artifact, relocate_render_outputs, source_artifact
from ideogen_pipeline.cached_source import SOURCE_STAGES, cached_prior, read_cached_source, seed_cached_source


def artifact(root, name):
    path=root/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text('metadata sentinel')
    return path.resolve()


@pytest.mark.parametrize('saved',[
    '/old/vm/jobs/old-id/clips/clip_00.mp4',
    r'C:\Users\Old\.ideogen\jobs\old-id\clips\clip_00.mp4',
    r'\\old-server\share\jobs\old-id\clips\clip_00.mp4',
])
def test_foreign_paths_find_local_clip_without_probing_old_location(tmp_path, monkeypatch, saved):
    local=artifact(tmp_path,'clips/clip_00.mp4')
    original=Path.resolve
    def local_resolve(path,*args,**kwargs):
        assert path.is_relative_to(tmp_path),f'External path was probed: {path}'
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'resolve',local_resolve)
    assert project_artifact(tmp_path,saved,preferred_directory='clips')==local


def test_job_suffix_preserves_nested_layout_and_not_an_unrelated_same_name(tmp_path):
    wanted=artifact(tmp_path,'clips/generation-a/clip.mp4')
    artifact(tmp_path,'clips/clip.mp4')
    saved=f'/old/root/{tmp_path.name}/clips/generation-a/clip.mp4'
    assert project_artifact(tmp_path,saved,preferred_directory='clips')==wanted
    wanted.unlink()
    assert project_artifact(tmp_path,saved,preferred_directory='clips') is None


def test_explicit_relative_path_is_not_replaced_with_a_different_basename(tmp_path):
    artifact(tmp_path,'clip.mp4')
    artifact(tmp_path,'clips/clip.mp4')
    assert project_artifact(tmp_path,'clips/missing-generation/clip.mp4',preferred_directory='clips') is None


@pytest.mark.parametrize('saved', [
    '/old/storage/jobs/old-job/overlays/run-a/visual.png',
    r'C:\Old\jobs\old-job\overlays\run-a\visual.png',
    r'\\old-vm\share\jobs\old-job\overlays\run-a\visual.png',
])
def test_renamed_project_preserves_the_overlay_directory_suffix(tmp_path, saved):
    artifact(tmp_path, 'overlays/visual.png')
    artifact(tmp_path, 'visual.png')
    wanted = artifact(tmp_path, 'overlays/run-a/visual.png')
    assert overlay_artifact(tmp_path, saved) == wanted
    wanted.unlink()
    assert overlay_artifact(tmp_path, saved) is None
    assert overlay_artifact(tmp_path, saved, imported=True, external_root=tmp_path) is None


def test_explicit_local_image_import_is_root_scoped_for_the_web(tmp_path):
    job = tmp_path / 'job'
    job.mkdir()
    home = tmp_path / 'home'
    staged = artifact(home, 'uploads/source.png')
    external = artifact(tmp_path, 'outside/source.png')
    assert overlay_artifact(job, str(staged), imported=True, external_root=home) == staged
    assert overlay_artifact(job, str(external), imported=True, external_root=home) is None
    assert overlay_artifact(job, str(external), imported=True) == external
    assert overlay_artifact(job, str(external)) is None


def test_broll_relocation_preserves_tags_and_keeps_missing_assets_out_of_the_planner(tmp_path):
    copied = artifact(tmp_path, 'creative_assets/broll/visual.mp4')
    reference = r'C:\old\jobs\other\creative_assets\broll\visual.mp4'
    records = [
        {'asset': reference, 'kind': 'video', 'tags': ['castle'], 'provenance': {'source': 'local'}},
        {'asset': 'creative_assets/broll/missing.mp4', 'kind': 'video'},
    ]
    before = deepcopy(records)
    assert local_broll_artifacts(tmp_path, records) == [{**records[0], 'asset': str(copied)}]
    assert records == before


@pytest.mark.parametrize('saved',[None,True,{},'', '../outside.mp4','clips/../../outside.mp4',
                                   r'clips\..\outside.mp4','https://host/clip.mp4','clip\x00.mp4'.replace('\\x00','\x00'), 'x'*4097])
def test_invalid_reference_does_not_fall_back_to_a_local_file(tmp_path,saved):
    artifact(tmp_path,'outside.mp4')
    assert project_artifact(tmp_path,saved,preferred_directory='clips') is None


def test_existing_external_file_never_wins_over_restored_local_copy(tmp_path):
    external=artifact(tmp_path/'old','clip.mp4')
    current=tmp_path/'restored';current.mkdir()
    local=artifact(current,'clips/clip.mp4')
    assert project_artifact(current,str(external),preferred_directory='clips')==local
    local.unlink()
    assert project_artifact(current,str(external),preferred_directory='clips') is None


def test_render_projection_is_private_and_keeps_metadata_without_rewriting_manifest(tmp_path):
    local=artifact(tmp_path,'clips/clip_00.mp4')
    data={'outputs':[{'clip':0,'path':'/old/clips/clip_00.mp4','ass':'/old/missing.ass','future':{'keep':True}}],'future':123}
    before=deepcopy(data)
    projected=relocate_render_outputs(tmp_path,data)
    assert projected['outputs'][0]['path']==str(local)
    assert projected['outputs'][0]['ass']=='/old/missing.ass'
    assert projected['future']==123
    assert data==before


def test_symlink_outside_project_is_rejected(tmp_path):
    external=artifact(tmp_path/'outside','clip.mp4')
    project=tmp_path/'project';project.mkdir()
    try:
        (project/'clip.mp4').symlink_to(external)
    except (OSError,NotImplementedError):
        pytest.skip('Symlink creation is unavailable without Windows developer mode')
    assert project_artifact(project,'clip.mp4') is None


def test_relative_ingest_path_is_resolved_against_job_even_with_same_file_in_cwd(tmp_path, monkeypatch):
    workdir = tmp_path / 'workdir'
    artifact(workdir, 'media.mkv')
    job = tmp_path / 'jobs' / 'recording'
    expected = artifact(job, 'media.mkv')
    monkeypatch.chdir(workdir)
    assert source_artifact(job, 'media.mkv') == expected
    assert source_artifact(job, r'C:\old\jobs\recording\media.mkv') == expected


def test_external_import_can_be_used_by_pipeline_but_public_lookup_is_root_scoped(tmp_path):
    job = tmp_path / 'storage' / 'jobs' / 'recording'
    job.mkdir(parents=True)
    imported = artifact(tmp_path / 'imports', 'source.mp4')
    shared = artifact(job.parent / 'cached', 'media.mkv')
    assert source_artifact(job, str(imported)) == imported
    assert source_artifact(job, str(imported), external_root=job.parent.parent) is None
    assert source_artifact(job, str(shared), external_root=job.parent.parent) == shared


def test_restored_cached_source_resolves_local_files_without_rewriting_checkpoints(tmp_path):
    parent = tmp_path / 'parent'
    media = artifact(parent, 'Sursă.mp4')
    audio = artifact(parent, 'audio.wav')
    data = dict.fromkeys(SOURCE_STAGES | {'curves'}, {})
    data['ingest'] = {'media_path': '/old/jobs/parent/Sursă.mp4', 'audio_path': '/old/jobs/parent/audio.wav'}
    data['source_analysis'] = {'story_semantics': {'semantic_units': [{'semantic_unit_id': 'u'}]}}
    for stage, body in data.items():
        (parent / f'{stage}.json').write_text(json.dumps({'data': body}, ensure_ascii=False), encoding='utf-8')
    job = SimpleNamespace(id='parent', dir=parent, source='fixture', source_provenance_json=None)
    checkpoint = parent / 'ingest.json'
    before = checkpoint.read_bytes()
    documents = read_cached_source(job, job.source)
    assert documents['ingest']['data']['media_path'] == str(media)
    assert checkpoint.read_bytes() == before

    child = tmp_path / 'child'
    child.mkdir()
    seed_cached_source(SimpleNamespace(dir=child), job, documents)
    media.rename(child / media.name)
    audio.rename(child / audio.name)
    child_checkpoint = child / 'ingest.json'
    before = child_checkpoint.read_bytes()
    assert cached_prior(child)['ingest']['audio_path'] == str((child / audio.name).resolve())
    assert child_checkpoint.read_bytes() == before
    child_checkpoint.write_bytes(before + b' ')
    with pytest.raises(ValueError, match='Cached evidence changed'):
        cached_prior(child)


def test_render_stage_recognizes_restored_outputs_but_requires_the_exact_generation(tmp_path):
    from ideogen_pipeline.candidates.selection import candidate_signature
    from ideogen_pipeline.render.stage import RenderStage

    artifact(tmp_path, 'clips/clip_00.mp4')
    artifact(tmp_path, 'clips/clip_00.json')
    ctx = SimpleNamespace(job_dir=tmp_path, prior={}, generation_config={},
                          settings=SimpleNamespace(caption_preset='dylan', caption_color='white'))
    manifest = {
        'input_candidate_signature': candidate_signature([]),
        'input_execution_signature': candidate_signature([]),
        'generation_config_hash': hashlib.sha256(b'{}').hexdigest(),
        'caption_preset': 'dylan',
        'caption_color': 'white',
        'outputs': [{'path': '/old/clips/clip_00.mp4', 'edit_timeline': '/old/clips/clip_00.json'}],
    }
    assert RenderStage().artifacts_ok(ctx, manifest)
    manifest['outputs'][0]['edit_timeline'] = 'clips/missing-generation/clip_00.json'
    assert not RenderStage().artifacts_ok(ctx, manifest)
