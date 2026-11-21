import copy
import hashlib
import json
from pathlib import Path
import pytest
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.integrity import check_artifact,atomic_json
from ideogen_pipeline.video_intelligence.automated.scheduling import choose_stage
from ideogen_pipeline.video_intelligence.automated.alignment_cache import AlignmentCache
from ideogen_pipeline.video_intelligence.automated.store import CollectionStore
from ideogen_pipeline.video_intelligence.automated.engine import CollectionEngine
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,artifact_ref
from ideogen_pipeline.reverse_edit.signatures import AssetSignature

@pytest.fixture
def assets(tmp_path):return Assets(DatasetRegistry(tmp_path/'registry'))

def row(id,role='reference',**kw):
    return {'item_id':id,'role':role,'state':'DOWNLOADED','media':{'fixture':True},'artifact_refs':{},**kw}


def test_dependency_and_source_demand():
    a,b=row('a','source',record_id='s1'),row('b','source',record_id='s2')
    refs=[row('r')]
    assert choose_stage(refs+[a,b],coarse_candidates={'r1':['s2'],'r2':['s2']})['item_id']=='b'


def test_fairness_persisted_after_restart(tmp_path):
    store=CollectionStore(tmp_path/'db')
    cid=store.create({'name':'Test','inputs':[{'kind':'url','role':'reference','value':'https://youtube.com/watch?v=test'}]})['collection_id']
    store.update(cid,scheduling_cursor=3)
    items=[row('source','source'),row('ref')]
    restored=CollectionStore(tmp_path/'db')
    assert choose_stage(items,cursor=restored.get(cid)['scheduling_cursor'])['item_id']=='ref'
    assert choose_stage(items,cursor=0)['item_id']=='source'


def test_enrichment_ages_in():
    jobs=[row('new','source',scheduled_at='2026-10-15'),row('old',analysis=True,match={'verdict':'NO_MATCH'})]
    assert choose_stage(jobs,cursor=11)['item_id']=='old'


def test_zero_hash_parse_and_missing(assets,tmp_path):
    p=tmp_path/'input';p.write_text('valid')
    ref=artifact_ref(p,'json').to_dict()
    assert check_artifact(ref,p,structured=True)['status']=='PARSE_FAILED'
    p.write_bytes(b'');assert check_artifact(ref,p)['status']=='ZERO_BYTE'
    p.write_text('changed');assert check_artifact(ref,p)['status']=='HASH_MISMATCH'
    p.unlink();assert check_artifact(ref,p)['status']=='MISSING'


def test_immutable_object_independent_of_input(assets,tmp_path):
    p=tmp_path/'input';p.write_text('{"a":1}')
    ref=assets.put(p,'json');p.write_bytes(b'')
    assert assets.integrity(ref)['status']=='VALID'
    assert assets.read(ref)=={'a':1}


def test_exact_repair_and_valid_untouched(assets,tmp_path):
    ref=assets.json({'a':1},'json');path=assets.path(ref)
    good=tmp_path/'good';good.write_bytes(path.read_bytes())
    timestamp=path.stat().st_mtime_ns
    assert assets.recover(ref,[good],method='fixture') is None
    assert path.stat().st_mtime_ns==timestamp
    path.write_bytes(b'')
    receipt=assets.recover(ref,[good],method='fixture')
    assert receipt['failure']=='ZERO_BYTE'
    assert receipt['old_artifact_hash']==receipt['new_artifact_hash']
    assert Path(receipt['quarantine']).read_bytes()==b''
    assert assets.read(ref)=={'a':1}


def test_unverified_repair_refused(assets,tmp_path):
    ref=assets.json({'a':1},'json');assets.path(ref).write_bytes(b'')
    other=tmp_path/'other';other.write_text('{"a":2}')
    assert assets.recover(ref,[other],method='bad') is None
    assert assets.integrity(ref)['status']=='ZERO_BYTE'


def test_atomic_failure_preserves_previous(tmp_path,monkeypatch):
    from ideogen_pipeline.video_intelligence.automated import integrity
    p=tmp_path/'file';atomic_json(p,{'old':1})
    monkeypatch.setattr(integrity.os,'replace',lambda *a:(_ for _ in ()).throw(OSError('fixture crash')))
    with pytest.raises(OSError):atomic_json(p,{'new':2})
    assert json.loads(p.read_text())=={'old':1}


def test_pair_cache_persistent_and_versioned(assets):
    short=AssetSignature('short',1000);source=AssetSignature('source',10000)
    calls=[]
    def compute(**kwargs):calls.append(1);return {'alignment':[],'source_resolution':{}}
    args=dict(short=short,source=source)
    cache=AlignmentCache(assets,{'transcript':'one'});original=cache(compute,**args)
    original['mutated']=True
    again=AlignmentCache(assets,{'transcript':'one'})
    assert 'mutated' not in again(compute,**args)
    assert len(calls)==1 and again.hits==1
    AlignmentCache(assets,{'transcript':'two'})(compute,**args)
    assert len(calls)==2


def fixture_engine(assets,tmp_path):
    engine=CollectionEngine(CollectionStore(tmp_path/'db'),assets.registry)
    cid=engine.store.create({'name':'Test','inputs':[{'kind':'url','role':'reference','value':'https://youtube.com/watch?v=test'}],'policy':{'download_policy':'cached_only'}})['collection_id']
    return engine,cid


def test_repair_requeues_match_only(assets,tmp_path):
    engine,cid=fixture_engine(assets,tmp_path)
    ref=assets.json({'evidence':1},'json');good=tmp_path/'good';good.write_bytes(assets.path(ref).read_bytes())
    assets.path(ref).write_bytes(b'')
    # Register an independent exact-byte recovery location.
    assets.registry.register_local_asset(__import__('ideogen_pipeline.dataset_factory.contracts',fromlist=['ArtifactRef']).ArtifactRef.from_dict(ref),good)
    item=row('ref',state='FAILED',analysis=True,match={'verdict':'NO_MATCH'},error={'phase':'match','message':'no verified local copy'},artifact_refs={k:ref for k in ['signature','transcript','observations']})
    engine.store.save_item(cid,item);engine._repair_artifacts(cid)
    repaired=engine.store.items(cid)[0]
    assert repaired['analysis'] is True and repaired['source_match_pending']
    assert repaired['state']=='FAST_ANALYZED' and repaired['error'] is None
    assert choose_stage([repaired])['phase']=='match'


def test_source_recheck_only_changed_shortlist(assets,tmp_path,monkeypatch):
    from ideogen_pipeline.video_intelligence.automated.asr_retrieval import TranscriptIndex
    engine,cid=fixture_engine(assets,tmp_path)
    source=row('source','source',record_id='s',analysis=True,artifact_refs={'signature':assets.json(AssetSignature('s',10000).to_dict(),'signature')})
    old=[{'source_id':'s','score':.9}]
    ref=row('ref',analysis=True,match={'verdict':'NO_MATCH'},artifact_refs={'signature':assets.json(AssetSignature('r',1000).to_dict(),'signature'),'source_match':assets.json({'candidates':old},'match')})
    for r in [source,ref]:engine.store.save_item(cid,r)
    monkeypatch.setattr(TranscriptIndex,'retrieve',lambda *a,**k:(copy.deepcopy(old),{}))
    assert engine._queue_source_rematches(cid)==[]
    saved=engine.store.items(cid)[0]
    engine.store.update(cid,name='Still running')
    assert engine._queue_source_rematches(cid)==[]
    old.append({'source_id':'new','score':.8})
    source2=copy.deepcopy(source);source2['item_id']='source2';source2['record_id']='new';source2['artifact_refs']['signature']=assets.json(AssetSignature('new',10000).to_dict(),'signature')
    engine.store.save_item(cid,source2)
    assert engine._queue_source_rematches(cid)==['ref']


def test_single_step_preserves_other_work(assets,tmp_path,monkeypatch):
    engine,cid=fixture_engine(assets,tmp_path)
    for item in [row('s','source'),row('r')]:engine.store.save_item(cid,item)
    calls=[]
    def fast(cid,item):calls.append(item['item_id']);engine._save(cid,item,'FAST_ANALYZED',analysis={'ready':True})
    monkeypatch.setattr(engine,'_fast',fast)
    engine.run(cid,item_ids=['s'],max_steps=1)
    assert calls==['s']
    assert engine.store.get(cid)['status']=='RUNNING'
    assert next(r for r in engine.store.items(cid) if r['item_id']=='r')['state']=='DOWNLOADED'


def test_matching_gates_unchanged():
    source=Path(__file__).parents[1]/'ideogen_pipeline/video_intelligence/automated/matching.py'
    assert "evidence['alignment_coverage']>=.9 and evidence['transcript_coverage']>=.85 and evidence['audio_coverage']>=.85" in source.read_text()


def test_completed_analysis_not_rescheduled():
    assert choose_stage([row('done',state='COMPLETE',analysis=True)]) is None


def test_atomic_object_replacement_not_partial(assets,tmp_path,monkeypatch):
    from ideogen_pipeline.video_intelligence.automated import integrity
    ref=assets.json({'evidence':1},'json');target=assets.path(ref)
    source=tmp_path/'copy';source.write_bytes(target.read_bytes());target.write_bytes(b'')
    replace=integrity.os.replace
    def inspect(src,dst):
        assert Path(src).read_bytes()==source.read_bytes()
        assert target.read_bytes()==b''
        replace(src,dst)
    monkeypatch.setattr(integrity.os,'replace',inspect)
    with integrity.artifact_lock(assets.root,ref['sha256']):integrity.install_verified(source,target,ref,structured=True)
    assert assets.read(ref)=={'evidence':1}


def test_cache_publish_unique_and_durable(tmp_path):
    from ideogen_pipeline.reverse_edit.preparation import _cache_temp,_publish_cache
    destination=tmp_path/'signature.json'
    one=_cache_temp(destination,{'signature':1});two=_cache_temp(destination,{'signature':2})
    assert one!=two
    _publish_cache(one,destination)
    with pytest.raises(FileExistsError):_publish_cache(two,destination)
    one.unlink();two.unlink()
    assert json.loads(destination.read_text())=={'signature':1}


def test_repair_journal_completes_after_interruption(assets,tmp_path):
    from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
    ref=assets.json({'a':1},'json')
    journal=assets.root.parent/'integrity_repairs'/(ref['sha256']+'.json')
    atomic_json(journal,{'status':'PREPARED','old_artifact_hash':ref['sha256']})
    assert assets.recover(ref,[],method='resume') is None
    assert json.loads(journal.read_text())['status']=='COMPLETED'


def test_unchanged_pair_cache_survives_new_source(assets):
    kwargs=dict(short=AssetSignature('r',1000),source=AssetSignature('s',10000))
    calls=[]
    def compute(**kw):calls.append(1);return {'alignment':[]}
    AlignmentCache(assets,{},source_versions={'s':'sha'})(compute,**kwargs)
    AlignmentCache(assets,{},source_versions={'s':'sha','new':'other'})(compute,**kwargs)
    assert len(calls)==1
    AlignmentCache(assets,{},source_versions={'s':'updated'})(compute,**kwargs)
    assert len(calls)==2


def test_artifact_repair_preserves_dataset_records(assets,tmp_path):
    records=assets.registry.root/'human_labels_v1.jsonl'
    records.write_text('{"fixture":"existing human evidence"}\n')
    before=records.read_bytes()
    ref=assets.json({'a':1},'json');copy=tmp_path/'verified';copy.write_bytes(assets.path(ref).read_bytes())
    assets.path(ref).write_bytes(b'')
    assets.recover(ref,[copy],method='fixture')
    assert records.read_bytes()==before


def test_compact_pipeline_ui_only():
    app=Path(__file__).resolve().parents[2]/'app/src/components'
    text=(app/'VideoIntelligenceCollections.tsx').read_text()
    assert 'Pipeline bottleneck: Full sources' in text
    assert 'Data integrity ·' in text
    assert 'Prioritizing source analysis' in text
    assert 'integrity_summary' in text


def test_worker_completes_incrementally_without_analysis_reruns(assets,tmp_path,monkeypatch):
    from ideogen_pipeline.video_intelligence.automated.cli import work
    engine,cid=fixture_engine(assets,tmp_path)
    engine.store.update(cid,status='RUNNING')
    for item in [row('source','source'),row('ref')]:engine.store.save_item(cid,item)
    calls=[]
    def fast(cid,item):
        calls.append(('fast',item['item_id']))
        engine._save(cid,item,'FAST_ANALYZED',analysis=True)
    def match(cid,item):
        calls.append(('match',item['item_id']))
        engine._save(cid,item,'MATCHED',match={'verdict':'NO_MATCH'})
    def deep(cid,item):engine._save(cid,item,'DEEP_ANALYZED',deep_analysis_status='not_requested')
    def reverse(cid,item):engine._save(cid,item,'REVERSE_ENGINEERED',reference_dna={'fixture':True})
    for name,fn in [('fast',fast),('match',match),('deep',deep),('reverse',reverse)]:monkeypatch.setattr(engine,'_'+name,fn)
    original=engine.run;steps=[]
    def run(*a,**kw):
        steps.append(1)
        assert len(steps)<15,'Unexpected scheduler loop'
        return original(*a,**kw)
    monkeypatch.setattr(engine,'run',run)
    work(engine,{cid})
    assert calls.count(('fast','source'))==1 and calls.count(('fast','ref'))==1
    assert calls.index(('fast','source'))<calls.index(('match','ref'))
    assert all(r['state']=='COMPLETE' for r in engine.store.items(cid))
    assert engine.store.get(cid)['status']=='COMPLETE'
