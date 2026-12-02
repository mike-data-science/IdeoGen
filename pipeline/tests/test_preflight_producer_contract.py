"""Validate preflight against actual source-map producer output, not invented schemas."""
from copy import deepcopy
import json
from ideogen_pipeline.candidates.chapter_map import build_chapter_map
from scripts.check_clipping_readiness import assess


def setup(directory):
    (directory/'source.mp4').write_bytes(b'presence sentinel, not media')
    ingest={'media_path':str(directory/'source.mp4'),'probe':{'duration_sec':30}}
    score={'clips':[{'start':0,'end':20,'headline':'A source moment'}]}
    for name,data in [('ingest',ingest),('score',score)]:
        (directory/f'{name}.json').write_text(json.dumps({'data':data}),encoding='utf-8')
    return build_chapter_map(duration_sec=30,transcript_segments=[])


def write_map(directory,map_data):
    (directory/'clipping_evidence.json').write_text(json.dumps({'data':{'chapter_map':map_data}}),encoding='utf-8')


def test_actual_map_schema_is_accepted_and_read_only(tmp_path):
    write_map(tmp_path,setup(tmp_path))
    before={path.name:path.read_bytes() for path in tmp_path.iterdir()}
    report=assess(tmp_path)
    assert report['errors']==[]
    assert report['status']=='ready_for_vm_render'
    assert {path.name:path.read_bytes() for path in tmp_path.iterdir()}==before


def test_out_of_bounds_present_map_is_blocked(tmp_path):
    data=setup(tmp_path);data['chapters'][0]['end_ms']=40000
    write_map(tmp_path,data)
    assert assess(tmp_path)['status']=='blocked'


def test_controls_must_not_overlap_event_windows(tmp_path):
    data=setup(tmp_path)
    data['event_windows']=[{'id':'event','start_ms':1000,'end_ms':3000}]
    data['control_windows']=[{'id':'control','start_ms':2000,'end_ms':4000}]
    write_map(tmp_path,data)
    assert assess(tmp_path)['status']=='blocked'


def test_nonfinite_unused_metadata_is_not_silently_accepted(tmp_path):
    setup(tmp_path)
    path=tmp_path/'ingest.json'
    value=json.loads(path.read_text());value['data']['unused_field']=float('nan')
    path.write_text(json.dumps(value))
    assert assess(tmp_path)['status']=='blocked'
