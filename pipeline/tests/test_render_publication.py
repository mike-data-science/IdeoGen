from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import pytest
from ideogen_pipeline.edits.render_publication import new_render_paths,publish_render_entry
from ideogen_pipeline.edits import render_publication as publication


def prepared(tmp_path,envelope=True):
    clips=tmp_path/'clips';clips.mkdir()
    (clips/'old.mp4').write_bytes(b'old media sentinel, never decoded')
    data={'outputs':[{'clip':0,'path':str(clips/'old.mp4'),'edited':False},{'clip':1,'future':'preserved'}], 'future_manifest_field':42}
    manifest={'stage':'render','schema_version':7,'data':data} if envelope else data
    (tmp_path/'render.json').write_text(json.dumps(manifest))
    return manifest


def entry(tmp_path,index=0):
    paths=new_render_paths(tmp_path,index)
    for path in paths.values(): path.write_bytes(b'metadata-test sentinel')
    return {'clip':index,'path':str(paths['out_path']),'ass':str(paths['ass_path']),
        'edit_timeline':str(paths['timeline_path']),'duration':10,'edited':True}


@pytest.mark.parametrize('envelope',[True,False])
def test_publication_switches_only_manifest_after_validated_generation(tmp_path,envelope):
    original=prepared(tmp_path,envelope); new=entry(tmp_path)
    publish_render_entry(tmp_path,new)
    document=json.loads((tmp_path/'render.json').read_text())
    data=document['data'] if envelope else document
    assert data['outputs'][0]==new
    assert data['outputs'][1]['future']=='preserved'
    assert data['future_manifest_field']==42
    assert (tmp_path/'clips'/'old.mp4').read_bytes()==b'old media sentinel, never decoded'


def test_failed_atomic_replace_keeps_previous_media_and_manifest(tmp_path,monkeypatch):
    prepared(tmp_path); before=(tmp_path/'render.json').read_bytes(); new=entry(tmp_path)
    def fail(*args): raise OSError('simulated filesystem failure')
    monkeypatch.setattr(publication.os,'replace',fail)
    with pytest.raises(OSError): publish_render_entry(tmp_path,new)
    assert (tmp_path/'render.json').read_bytes()==before
    assert (tmp_path/'clips'/'old.mp4').is_file()
    assert Path(new['path']).is_file()
    assert not list(tmp_path.glob('.render.*.tmp'))


def test_empty_or_outside_artifact_is_never_published(tmp_path):
    prepared(tmp_path); before=(tmp_path/'render.json').read_bytes(); new=entry(tmp_path)
    Path(new['path']).write_bytes(b'')
    with pytest.raises(ValueError): publish_render_entry(tmp_path,new)
    external=tmp_path/'source.mp4';external.write_bytes(b'source sentinel')
    new['path']=str(external)
    with pytest.raises(ValueError): publish_render_entry(tmp_path,new)
    assert (tmp_path/'render.json').read_bytes()==before


@pytest.mark.parametrize('document',['{broken',json.dumps({'data':{'outputs':[{'clip':0},{'clip':0}]}}),json.dumps([])])
def test_corrupt_or_ambiguous_manifest_is_preserved(tmp_path,document):
    prepared(tmp_path); (tmp_path/'render.json').write_text(document); new=entry(tmp_path)
    with pytest.raises(ValueError): publish_render_entry(tmp_path,new)
    assert (tmp_path/'render.json').read_text()==document


def test_distinct_generation_names_and_concurrent_clip_updates(tmp_path):
    prepared(tmp_path); zero=entry(tmp_path,0); one=entry(tmp_path,1)
    assert zero['path']!=one['path']
    assert new_render_paths(tmp_path,0)['out_path']!=Path(zero['path'])
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda value:publish_render_entry(tmp_path,value),[zero,one]))
    outputs=json.loads((tmp_path/'render.json').read_text())['data']['outputs']
    assert outputs==[zero,one]
