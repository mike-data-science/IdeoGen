import copy
import json
import sqlite3
from pathlib import Path
import pytest
from backend import source_operations as ops


def row(**extra):
    return {'item_id':'s','role':'source','state':'DISCOVERED','title':'Source','artifact_refs':{},**extra}


def test_downloaded_not_indexed():
    p=ops.project(row(state='DOWNLOADED',media={'sha256':'a'*64}),{},[],availability={'media':True})
    assert p['primary_state']=='DOWNLOADED'
    assert not p['flags']['match_ready']


def test_indexed_is_not_full_analysis():
    p=ops.project(row(state='FAST_ANALYZED',analysis=True),{},[],availability={'media':True,'signature':True})
    assert p['primary_state']=='INDEXED'
    assert p['flags']['match_ready']
    assert p['stages']['analysis']['state']!='COMPLETE'


def test_explicit_analysis_ready():
    p=ops.project(row(state='COMPLETE',deep_analysis_status='available'),{},[],availability={k:True for k in ['media','signature','transcript','audio','visual_grammar','observations','source_analysis']})
    assert p['primary_state']=='READY'


def test_active_analysis_overrides_indexed():
    r=row(state='FAST_ANALYZED')
    p=ops.project(r,{'current_item_id':'s','current_stage':'source_analysis'},[],availability={'media':True,'signature':True})
    assert p['primary_state']=='ANALYZING'
    assert p['flags']['match_ready']


@pytest.mark.parametrize('progress,expected',[(.63,.63),(None,None),(42,None)])
def test_worker_download_progress(progress,expected):
    p=ops.project(row(),{},[{'item_id':'s','status':'DOWNLOADING','progress':progress}])
    assert p['primary_state']=='DOWNLOADING'
    assert p['progress']==expected


def test_local_wait_supersedes_cloud_failure():
    p=ops.project(row(state='FAILED',error={'code':'AUTH_REQUIRED','message':'private technical path'}),{},[{'item_id':'s','status':'QUEUED'}])
    assert p['primary_state']=='WAITING_FOR_WORKER'
    assert 'private technical' not in p['reason']


def test_failure_and_integrity_redaction():
    p=ops.project(row(state='FAILED',error={'phase':'fast','message':'no verified local copy /secret/path'}),{},[])
    assert p['primary_state']=='FAILED'
    assert p['flags']['integrity_issue']
    assert p['reason']=='Artifact integrity problem'
    assert '/secret/path' not in json.dumps(p)


def test_projection_deterministic_and_readonly():
    r=row();before=copy.deepcopy(r)
    assert ops.project(r,{},[])==ops.project(r,{},[])
    assert r==before


def test_readonly_database_and_summary(tmp_path):
    db=tmp_path/'db';root=tmp_path/'registry';root.mkdir()
    with sqlite3.connect(db) as con:
        con.execute('CREATE TABLE analysis_collections_v1(id TEXT,document TEXT)')
        con.execute('CREATE TABLE analysis_collection_items_v1(collection_id TEXT,item_id TEXT,document TEXT)')
        con.execute('CREATE TABLE acquisition_jobs_v2(collection_id TEXT,document TEXT)')
        con.execute('INSERT INTO analysis_collections_v1 VALUES (?,?)',('c',json.dumps({'status':'RUNNING'})))
        con.execute('INSERT INTO analysis_collection_items_v1 VALUES (?,?,?)',('c','s',json.dumps(row())))
        # Source task follows 150 unrelated tasks; it must not be truncated away.
        for i in range(150):con.execute('INSERT INTO acquisition_jobs_v2 VALUES (?,?)',('c',json.dumps({'item_id':str(i),'status':'COMPLETE'})))
        con.execute('INSERT INTO acquisition_jobs_v2 VALUES (?,?)',('c',json.dumps({'item_id':'s','status':'DOWNLOADING','progress':.5})))
    before=db.read_bytes()
    result=ops.load('c',db_path=db,root=root)
    assert result['summary']['DOWNLOADING']==1 and result['items'][0]['progress']==.5
    assert db.read_bytes()==before
    with pytest.raises(KeyError):ops.load('missing',db_path=db,root=root)


def test_cloud_download_is_indeterminate():
    p=ops.project(row(),{'current_item_id':'s','current_stage':'downloading'},[])
    assert p['primary_state']=='DOWNLOADING' and p['progress'] is None
    assert p['reason']=='Downloading'


def test_expired_download_waits_for_worker():
    p=ops.project(row(),{'observed_at_epoch':100},[{'item_id':'s','status':'DOWNLOADING','lease_until':50,'progress':.5}])
    assert p['primary_state']=='WAITING_FOR_WORKER' and p['progress'] is None


def test_optional_integrity_issue_does_not_hide_valid_index():
    p=ops.project(row(state='COMPLETE'),{},[],availability={'media':True,'signature':True,'integrity_issue':True})
    assert p['primary_state']=='INDEXED' and p['flags']['integrity_issue']


def test_missing_modalities_remain_unknown_when_evidence_partial():
    p=ops.project(row(coverage={'audio_coverage':{'status':'PARTIAL'}}),{},[],availability={'audio':True})
    assert p['flags']['audio_ready'] is None
    assert p['modality_stages']['audio']=='UNKNOWN'


def test_active_modalities_are_not_invented():
    p=ops.project(row(),{'current_item_id':'s','current_stage':'visual_observations'},[],availability={'transcript':True})
    assert p['modality_stages']['visual']=='RUNNING'
    assert p['modality_stages']['story']=='WAITING'


def test_read_projection_never_imports_mutating_pipeline():
    text=Path(ops.__file__).read_text()
    for forbidden in ['CollectionEngine(', 'DatasetRegistry(', 'source_match(', 'prepare_asset(', 'UPDATE ', 'INSERT ']:assert forbidden not in text
    assert "?mode=ro" in text and 'query_only=ON' in text


def test_thumbnail_uses_safe_public_schemes_only():
    assert ops.project(row(thumbnail='javascript:bad'),{},[])['thumbnail'] is None
    assert ops.project(row(thumbnail='https://example.com/thumb.jpg'),{},[])['thumbnail']=='https://example.com/thumb.jpg'


def test_explicit_queue_and_indexing_states():
    assert ops.project(row(),{},[])['primary_state']=='DISCOVERED'
    assert ops.project(row(state='QUEUED'),{},[])['primary_state']=='QUEUED'
    p=ops.project(row(),{'current_item_id':'s','current_stage':'source_index'},[],availability={'media':True})
    assert p['primary_state']=='INDEXING' and p['reason']=='Indexing source'


def test_failed_laptop_task_overrides_stale_cloud_pending():
    r=row(state='FAILED',error={'code':'LOCAL_WORKER_PENDING','message':'queued locally'})
    p=ops.project(r,{'observed_at_epoch':100},[{'item_id':'s','status':'FAILED','lease_until':50}])
    assert p['primary_state']=='FAILED' and p['reason']=='Laptop acquisition failed'


def test_completed_audio_events_checkpoint_is_ready():
    p=ops.project(row(state='TRANSCRIBED'),{},[],availability={'media':True,'asr':True,'events':True})
    assert p['flags']['audio_ready'] is True
    assert p['modality_stages']['audio']=='COMPLETE'
    assert not p['flags']['match_ready']


def test_latched_activity_does_not_hide_failed_source():
    p=ops.project(row(state='FAILED',error={'phase':'fast','message':'failed'}),{'current_item_id':'s','current_stage':'asr'},[],availability={'media':True})
    assert p['primary_state']=='FAILED' and p['reason']=='Analysis failed'
    assert 'RUNNING' not in p['modality_stages'].values()
