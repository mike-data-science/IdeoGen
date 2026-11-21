import copy
import importlib.util
from pathlib import Path

import pytest

SPEC=importlib.util.spec_from_file_location('calibration',Path(__file__).parents[1]/'benchmark_source_match_calibration.py')
m=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


def evidence(temporal=.98,words=.96,audio=.94):
    return dict(alignment_coverage=temporal,transcript_coverage=words,audio_coverage=audio)


def test_trusted_pair_and_wrong_source():
    assert m.verdict(evidence())=='EXACT_SOURCE'
    assert m.verdict(evidence(.1,.1,.1))=='NO_MATCH'


def test_text_alone_never_exact():
    assert m.verdict(evidence(.99,.99,.11))=='PROBABLE_SOURCE'


def test_catalog_missing_is_not_no_match():
    assert m.catalog_state({'waiting_for_sources':True},False)=='UNRESOLVED_BECAUSE_SOURCE_MISSING'
    assert m.catalog_state({'match':{'verdict':'NO_MATCH'}},False)=='NO_MATCH_WITH_INCOMPLETE_CATALOG'
    assert m.catalog_state({'match':{'verdict':'NO_MATCH'}},True)=='NO_MATCH'


def test_missing_artifact_separate():
    assert m.catalog_state({'error':{'phase':'match','message':'no verified local copy for artifact:sha256:a'}},False)=='ARTIFACT_UNAVAILABLE'


def test_sweep_is_offline_and_preserves_input():
    rows=[{'truth':'TRUE_PAIR','features':evidence(.88,.88,.81),'retrieval_score':.8}]
    before=copy.deepcopy(rows)
    results=m.sweep(rows)
    assert len(results)==25 and rows==before
    assert any(r['metrics']['tp']==1 for r in results)
    assert m.verdict(rows[0]['features'])=='PROBABLE_SOURCE'


def test_missing_signals_abstain():
    assert m.verdict(None)=='UNEVALUATED'
    assert m.metrics([{'truth':'WRONG_SOURCE','features':None}])['unevaluated']==1


def test_ambiguity_not_exact():
    assert m.verdict(evidence(),competitor_coverage=.95)=='AMBIGUOUS'


def test_recheck_versions_deterministic():
    args=('ref','refhash','profile',{'s1':'h1','s2':'h2'})
    assert m.recheck_key(*args)==m.recheck_key('ref','refhash','profile',{'s2':'h2','s1':'h1'})
    assert m.recheck_key(*args)!=m.recheck_key('ref','refhash','profile',{'s1':'changed','s2':'h2'})


def test_production_policy_replay(monkeypatch):
    from ideogen_pipeline.video_intelligence.automated import matching
    from ideogen_pipeline.reverse_edit.signatures import AssetSignature
    short=AssetSignature(asset_id='short',duration_ms=10000)
    source=AssetSignature(asset_id='source',duration_ms=100000)
    monkeypatch.setattr(matching,'rank_candidates',lambda *a,**k:[{'source_id':'source','score':.8}])
    for e in [evidence(),evidence(.88,.88,.81),evidence(.99,.99,.11),evidence(.1,.1,.1)]:
        monkeypatch.setattr(matching,'alignment_evidence',lambda d,e=e:e)
        monkeypatch.setattr(matching,'analyze',lambda **k:{'source_resolution':{}})
        result,_=matching.source_match(short,[source])
        assert result['verdict']==m.verdict(e)


def test_no_analysis_or_writes_imported():
    source=Path(m.__file__).read_text()
    assert 'matching.analyze(' not in source
    assert 'CollectionEngine(' not in source and 'DatasetRegistry(' not in source
    assert 'source_match(' not in source


def test_probable_not_relabelled_missing_during_recheck():
    assert m.catalog_state({'source_match_pending':True,'match':{'verdict':'PROBABLE_SOURCE'}},False)=='PROBABLE_SOURCE'


def test_real_gold_cache_no_reruns_or_mutation(monkeypatch):
    from ideogen_pipeline.video_intelligence.automated import matching
    monkeypatch.setattr(matching,'analyze',lambda **k:pytest.fail('analysis rerun'))
    policy_before=m.digest(m.POLICY)
    paths=list((m.ROOT/'gold').glob('*/results/manual/*.reverse_edit_v1.json'))
    hashes={str(p):m.digest(p) for p in paths}
    rows=m.gold_rows()
    assert sum(r['truth']=='TRUE_PAIR' for r in rows)==10
    assert sum(r['truth']=='WRONG_SOURCE' for r in rows)==6
    assert all(r['prediction']=='UNEVALUATED' for r in rows if r['truth']=='WRONG_SOURCE')
    assert {str(p):m.digest(p) for p in paths}==hashes
    assert m.digest(m.POLICY)==policy_before


def test_readonly_collection_snapshot(tmp_path):
    import json
    import sqlite3
    from backend.analyzer_quality import snapshot
    path=tmp_path/'fixture.sqlite'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE analysis_collections_v1(id TEXT,document TEXT)')
        db.execute('CREATE TABLE analysis_collection_items_v1(collection_id TEXT,item_id TEXT,document TEXT)')
        db.execute('INSERT INTO analysis_collections_v1 VALUES (?,?)',('c',json.dumps({'status':'RUNNING'})))
        db.execute('INSERT INTO analysis_collection_items_v1 VALUES (?,?,?)',('c','i',json.dumps({'item_id':'i'})))
    before=path.read_bytes()
    assert snapshot('c',path)==({'status':'RUNNING'},[{'item_id':'i'}])
    assert path.read_bytes()==before


def test_pair_recheck_cache_survives_unrelated_catalog_change():
    old=m.recheck_key('r','ref','profile',{'s1':'signature+transcript'})
    assert old==m.recheck_key('r','ref','profile',{'s1':'signature+transcript'})
    assert old!=m.recheck_key('r','ref','profile',{'s1':'new-signature+transcript'})
