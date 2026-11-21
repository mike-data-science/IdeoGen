from copy import deepcopy
from dataclasses import replace
import numpy as np
import pytest
from ideogen_pipeline.reverse_edit.signatures import AssetSignature
from ideogen_pipeline.video_intelligence.automated import asr_retrieval as retrieval
from ideogen_pipeline.video_intelligence.automated.matching_v2 import source_match_v2,verify_candidate,window_evidence

def signature(id,text,offset=0):
    words=[{'token':t,'start_ms':offset+i*500,'end_ms':offset+(i+1)*500} for i,t in enumerate(text.split())]
    return AssetSignature(id,max(10000,offset+len(words)*500),transcript_words=words)
TEXT='ric flair believes wilt chamberlain scored one hundred points during professional basketball and nobody could stop his incredible athletic performance'

def test_exact_transcript_retrieves_window():
    short=signature('short',TEXT);source=signature('source',TEXT,600000);other=signature('wrong','football teams coaches games discussion television listeners opinions sports interview')
    ranked,_=retrieval.TranscriptIndex([source,other]).retrieve(short)
    assert ranked[0]['source_id']=='source' and ranked[0]['windows'][0]['start_ms']>=597000
    assert ranked[0]['windows'][0]['end_ms']<620000

def test_minor_asr_errors_still_retrieve():
    short=signature('short',TEXT.replace('chamberlain','chamberlin').replace('professional','profesional'))
    ranked,_=retrieval.TranscriptIndex([signature('source',TEXT,50000)]).retrieve(short)
    assert ranked and ranked[0]['source_id']=='source'

def test_filler_does_not_dominate_generic_wrong_source_rejected():
    text='you know what i mean um uh you know what i mean okay yeah'
    ranked,_=retrieval.TranscriptIndex([signature('wrong',text)]).retrieve(signature('short',text))
    assert ranked==[]

def test_numbers_and_rare_phrases():
    short=signature('short','we reached 300 million visits selling dog photographs profit became extraordinary')
    right=signature('right','we reached three hundred million visits selling dog photographs profit became extraordinary',50000)
    wrong=signature('wrong','we reached many visits people talking friends thing knew everything')
    ranked,_=retrieval.TranscriptIndex([wrong,right]).retrieve(short)
    assert ranked[0]['source_id']=='right' and ranked[0]['text_score']>.9

def test_three_distant_spans_and_reordering_same_source():
    a='microsoft acquired github paying seven billion dollars';b='profitable business generated recurring customer revenue';c='investors rejected funding until founders demonstrated sustainable margins'
    source=signature('source',a);source.transcript_words+=signature('b',b,180000).transcript_words+signature('c',c,400000).transcript_words;source.duration_ms=450000
    short=signature('short',c+' '+a+' '+b);ranked,_=retrieval.TranscriptIndex([source]).retrieve(short)
    assert len(ranked[0]['windows'])==3 and ranked[0]['text_score']>.95

def test_text_only_cannot_be_exact():
    result,_=source_match_v2(signature('short',TEXT),[signature('source',TEXT)],catalog_complete=True)
    assert result['verdict']!='EXACT_SOURCE' and result['similarity_evidence']['audio_coverage']==0

def test_audio_corroborates_without_lowering_gates():
    short=signature('short',TEXT);source=signature('source',TEXT)
    rng=np.random.default_rng(93);frames=rng.normal(size=(short.duration_ms//250,24));frames/=np.linalg.norm(frames,axis=1,keepdims=True)
    short.audio_frames=frames.tolist();source.audio_frames=frames.tolist()
    result,doc=source_match_v2(short,[source],catalog_complete=True)
    assert result['verdict']=='EXACT_SOURCE' and result['similarity_evidence']['audio_coverage']>=.85
    assert doc['verification_scope']['windows']

def test_incomplete_catalog_cannot_be_definitive_no_match():
    short=signature('short',TEXT)
    assert source_match_v2(short,[],catalog_complete=False)[0]['verdict']=='WAITING_FOR_SOURCE'
    assert source_match_v2(short,[],catalog_complete=True)[0]['verdict']=='NO_MATCH'

def test_negative_pair_cache_prevents_search(tmp_path,monkeypatch):
    index=retrieval.TranscriptIndex([signature('source','unrelated scientists study planetary systems lunar eclipses')]);short=signature('short',TEXT)
    ranked,timing=index.retrieve(short,cache=tmp_path);assert ranked==[] and timing['retrieval_cache_misses']==1
    monkeypatch.setattr(retrieval,'pair_windows',lambda *args:pytest.fail('duplicate search'))
    ranked,timing=index.retrieve(short,cache=tmp_path);assert ranked==[] and timing['retrieval_cache_hits']==1

def test_existing_exact_immutable():
    old={'verdict':'EXACT_SOURCE','source_id':'preserve','confidence':.99};doc={'analysis_id':'old'};before=deepcopy(old)
    result,returned=source_match_v2(signature('short',TEXT),[],existing_result=old,existing_document=doc)
    assert result==old==before and returned==doc and result is not old

def test_audio_and_visual_not_run_for_obvious_text_failure(monkeypatch):
    import ideogen_pipeline.video_intelligence.automated.matching_v2 as matching
    monkeypatch.setattr(matching,'window_evidence',lambda *a,**k:pytest.fail('unnecessary audio/visual'))
    short=signature('short',TEXT);source=signature('source','unrelated source words explain different business problem')
    doc=verify_candidate(short=short,source=source,search_windows=[{'start_ms':0,'end_ms':source.duration_ms}])
    assert doc['verification_timing_v2']['cascade_stopped'] is True

def test_window_audio_retains_global_source_time():
    short=signature('short',TEXT);source=signature('source',TEXT,60000)
    rng=np.random.default_rng(7);frames=rng.normal(size=(short.duration_ms//250,20));frames/=np.linalg.norm(frames,axis=1,keepdims=True)
    short.audio_frames=frames.tolist();source.audio_frames=[[0.]*20]*240+frames.tolist()
    rows=window_evidence(short,source,[{'start_ms':60000,'end_ms':source.duration_ms}])
    assert rows and rows[0]['source_start_ms']==60000

def test_number_normalization_preserves_separate_numbers_and_negation():
    words=signature('s','not profitable 17 18 twenty one').transcript_words
    assert [w['token'] for w in retrieval.normalized(words)]==['not','profitable','17','18','21']

def test_production_exact_guard_does_not_read_or_replace_evidence(tmp_path,monkeypatch):
    from ideogen_pipeline.video_intelligence.automated.engine import CollectionEngine
    from ideogen_pipeline.video_intelligence.automated.store import CollectionStore
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
    store=CollectionStore(tmp_path/'jobs.db');cid=store.create({'name':'test','inputs':[{'kind':'url','role':'reference','value':'https://youtube.com/watch?v=test'}]})['collection_id']
    engine=CollectionEngine(store,DatasetRegistry(tmp_path/'registry'))
    row={'item_id':'ref','role':'reference','state':'COMPLETE','match':{'verdict':'EXACT_SOURCE','source_id':'source'},'artifact_refs':{'source_match':{'sha256':'a'*64}},'matched_source_id':'source'}
    before=deepcopy(row);store.save_item(cid,row)
    monkeypatch.setattr(engine.assets,'read',lambda *a:pytest.fail('Existing EXACT must not reverify'))
    engine._match(cid,row)
    saved=store.items(cid)[0];saved.pop('updated_at');assert saved==before

def test_bounded_audio_does_not_disable_vocal_only_safety():
    short=signature('short',TEXT);source=signature('source',TEXT,60000)
    rng=np.random.default_rng(12);frames=rng.normal(size=(short.duration_ms//250,20));frames/=np.linalg.norm(frames,axis=1,keepdims=True)
    short.vocal_frames=frames.tolist();source.vocal_frames=[[0.]*20]*240+frames.tolist()
    rows=window_evidence(short,source,[{'start_ms':60000,'end_ms':source.duration_ms}],vocal=True)
    assert rows and all({e['kind'] for e in r['evidence']}=={'vocal_audio_match'} for r in rows)

def test_benchmark_application_refuses_active_collection(tmp_path,monkeypatch):
    import json
    import benchmark_source_matching_v2 as benchmark
    from ideogen_pipeline.video_intelligence.automated.engine import CollectionEngine
    from ideogen_pipeline.video_intelligence.automated.store import CollectionStore
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
    store=CollectionStore(tmp_path/'jobs.db');cid=store.create({'name':'test','inputs':[{'kind':'url','role':'reference','value':'https://youtube.com/watch?v=test'}]})['collection_id']
    store.update(cid,status='RUNNING',current_stage='asr');engine=CollectionEngine(store,DatasetRegistry(tmp_path/'registry'))
    baseline={'collection':{'collection_id':cid},'items':[]};(tmp_path/'baseline.json').write_text(json.dumps(baseline));monkeypatch.setattr(benchmark,'OUT',tmp_path)
    before=store.path.read_bytes();report={'complete':True,'verifier_version':benchmark.matcher_version(),'baseline_sha256':sha256_file(tmp_path/'baseline.json')}
    with pytest.raises(ValueError,match='quiescent'):benchmark.apply_completed_run(baseline,report,engine)
    assert store.path.read_bytes()==before

def test_brief_conflicting_audio_cannot_hide_strong_ordered_asr(monkeypatch):
    import ideogen_pipeline.video_intelligence.automated.matching_v2 as matching
    short=signature('short',TEXT);source=signature('source',TEXT,60000)
    wrong={'final_start_ms':1500,'final_end_ms':2000,'source_start_ms':10000,'source_end_ms':10500,'confidence':.88,
           'evidence':[{'kind':'audio_spectral_match','matched_frames':2,'mean_cosine':.99}]}
    monkeypatch.setattr(matching,'window_evidence',lambda *a,**k:[] if k.get('vocal') or k.get('visual') else [deepcopy(wrong)])
    result,doc=matching.source_match_v2(short,[source],catalog_complete=True)
    assert result['verdict']=='PROBABLE_SOURCE'
    assert result['similarity_evidence']['transcript_coverage']>.9
    assert result['similarity_evidence']['audio_coverage']==0
    assert doc['verification_scope']['conflicted_audio_spans']

def test_brief_audio_anchor_cannot_count_as_full_independent_audio(monkeypatch):
    import ideogen_pipeline.video_intelligence.automated.matching_v2 as matching
    short=signature('short',TEXT);source=signature('source',TEXT)
    anchor={'final_start_ms':0,'final_end_ms':500,'source_start_ms':0,'source_end_ms':500,'confidence':.88,
            'evidence':[{'kind':'audio_spectral_match','matched_frames':2,'mean_cosine':.99}]}
    monkeypatch.setattr(matching,'window_evidence',lambda *a,**k:[] if k.get('vocal') or k.get('visual') else [deepcopy(anchor)])
    result,doc=matching.source_match_v2(short,[source],catalog_complete=True)
    assert result['verdict']=='PROBABLE_SOURCE'
    assert result['similarity_evidence']['audio_coverage']==pytest.approx(500/short.duration_ms)
    assert result['similarity_evidence']['transcript_coverage']>.9

def test_high_matched_word_coverage_does_not_stop_audio_on_timing_drift(monkeypatch):
    import ideogen_pipeline.video_intelligence.automated.matching_v2 as matching
    short=signature('short',TEXT);source=signature('source',TEXT)
    row={'final_start_ms':0,'final_end_ms':1000,'source_start_ms':0,'source_end_ms':1000,'confidence':.78,'ambiguous':False,
         'evidence':[{'kind':'asr_local_alignment','matched_words':15,'strong_anchors':5,'source_word_range':[0,14]}]}
    monkeypatch.setattr(matching,'transcript_matches',lambda *a:([deepcopy(row)],{'matched_word_count':15,'short_word_count':len(short.transcript_words),'strong_anchor_count':5}))
    calls=[]
    def audio(*args,**kwargs):calls.append(kwargs);return []
    monkeypatch.setattr(matching,'window_evidence',audio)
    doc=matching.verify_candidate(short=short,source=source,search_windows=[{'start_ms':0,'end_ms':source.duration_ms}])
    assert calls and doc['verification_timing_v2']['cascade_stopped'] is False

def test_equal_source_support_is_ambiguous_and_fine_work_is_top_three():
    short=signature('short',TEXT);sources=[signature(f's{i}',TEXT) for i in range(6)]
    result,_=source_match_v2(short,sources,catalog_complete=True)
    assert result['verdict']=='AMBIGUOUS' and result['source_id'] is None
    assert result['timing']['candidate_count']==3 and result['timing']['alignment_count']==3
    with pytest.raises(ValueError):source_match_v2(short,sources,top_k=4)

def test_changed_source_timestamps_invalidate_retrieval_pair_cache(tmp_path):
    short=signature('short',TEXT);a=signature('source',TEXT,100000)
    first,_=retrieval.TranscriptIndex([a]).retrieve(short,cache=tmp_path)
    b=signature('source',TEXT,500000);second,t= retrieval.TranscriptIndex([b]).retrieve(short,cache=tmp_path)
    assert t['retrieval_cache_misses']==1 and second[0]['windows'][0]['start_ms']>first[0]['windows'][0]['start_ms']
