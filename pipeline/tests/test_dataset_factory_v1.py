"""Focused Dataset Factory contract, registry and legacy-artifact checks."""

import json
from pathlib import Path

import pytest

from ideogen_pipeline.dataset_factory.contracts import (
    ArtifactRef, AudioDNA, CaptionDNA, EditOperation, HumanEditLog, HumanLabel,
    HumanOperation, MultimodalEvent, PerformanceRecord, Preference, ShortRecord,
    SourceAlignment, SourceRecord, StoryDNA, TrainingExample, VisualDNA,
)
from ideogen_pipeline.dataset_factory.importers import (
    build_example_from_artifacts, reverse_edit_to_alignment, timeline_to_alignment,
    timeline_to_edit_dna, review_packet_to_labels,
)
from ideogen_pipeline.dataset_factory.registry import (DatasetRegistry, artifact_ref,
                                                          deterministic_split, verify_local_artifact)


def _records(tmp_path: Path):
    source_file=tmp_path/'source.mp4';source_file.write_bytes(b'source')
    short_file=tmp_path/'short.mp4';short_file.write_bytes(b'short')
    source=SourceRecord('source_record_v1','source_1',artifact_ref(source_file,'source_video'),30,30,[1920,1080],
                        'en',None,{},'2026-01-01T00:00:00Z')
    short=ShortRecord('short_record_v1','short_1','source_1',artifact_ref(short_file,'short_video'),5,
                      'human',None,None,None,None,'ingested_unanalyzed','2026-01-01T00:00:00Z')
    return source,short


def _timeline():
    return {'schema_version':'1.0','duration_ms':4000,
            'edit_decisions':{'retained_ranges_ms':[[1000,3000],[4000,6000]],
                              'removed_ranges':[{'start':3,'end':4}]},
            'tracks':{'video':[{'camera':{'mapped_segments':[]}}],
                      'captions':[{'style':{'position':{'x':.5,'y':.8},'words_per_phrase':4},'words':[]}],
                      'audio':[{}]}}


def test_schema_and_hash_validation(tmp_path):
    source,_=_records(tmp_path)
    assert SourceRecord.from_dict(source.to_dict()).to_dict()==source.to_dict()
    with pytest.raises(ValueError): ArtifactRef('artifact:sha256:bad','bad','video')
    with pytest.raises(ValueError): SourceRecord('wrong','x',source.media,1,None,None,None,None,{},'now')


def test_jsonl_roundtrip_and_duplicate_detection(tmp_path):
    registry=DatasetRegistry(tmp_path/'registry');source,short=_records(tmp_path)
    registry.append('sources',source);registry.append('shorts',short)
    assert json.loads(registry.path('sources').read_text())==source.to_dict()
    assert registry.read('shorts')[0]==short.to_dict()
    with pytest.raises(ValueError,match='duplicate'): registry.append('shorts',short)


def test_hash_verification_and_snapshot_inventory(tmp_path):
    registry=DatasetRegistry(tmp_path/'registry');source,short=_records(tmp_path)
    registry.append('sources',source);registry.append('shorts',short)
    assert verify_local_artifact(source.media,tmp_path/'source.mp4')
    manifest=registry.snapshot_manifest()
    assert source.media.sha256 in manifest['artifact_sha256']
    assert manifest['collections']['sources_v1.jsonl']['records']==1
    assert manifest['backup_status']=='local_only_not_durable'
    registry.register_local_asset(source.media,tmp_path/'source.mp4')
    assert registry.resolve_local_asset(source.media)==(tmp_path/'source.mp4').resolve()
    assert 'local_cache_index_v1.jsonl' not in registry.snapshot_manifest()['collections']
    (tmp_path/'source.mp4').write_bytes(b'changed')
    with pytest.raises(ValueError,match='hash mismatch'): verify_local_artifact(source.media,tmp_path/'source.mp4')
    with pytest.raises(FileNotFoundError): registry.resolve_local_asset(source.media)


def test_source_short_reference_guard(tmp_path):
    registry=DatasetRegistry(tmp_path/'registry');_,short=_records(tmp_path)
    with pytest.raises(ValueError,match='missing source'): registry.append('shorts',short)


def test_example_roundtrip(tmp_path):
    source,short=_records(tmp_path)
    example=TrainingExample('training_example_v1','ex','source_1','short_1','story_1',
        SourceAlignment(),StoryDNA(),[],VisualDNA(),AudioDNA(),CaptionDNA(),
        [MultimodalEvent(1.0,None,['jump_cut'],[],[],{'visual':.8})],[],[],{}, {},'now')
    assert TrainingExample.from_dict(example.to_dict()).to_dict()==example.to_dict()
    registry=DatasetRegistry(tmp_path/'registry');registry.append('sources',source);registry.append('shorts',short)
    registry.append('examples',example)
    assert registry.summary()['training_examples']==1


def test_preference_validation(tmp_path):
    with pytest.raises(ValueError): Preference('preference_v1','p','a','a','A>B',[],[],'now',{})
    with pytest.raises(ValueError): Preference('preference_v1','p','a','b','winner',[],[],'now',{})
    row=Preference('preference_v1','p','a','b','A>B',['better_framing'],['evidence'],'now',{})
    assert Preference.from_dict(row.to_dict()).outcome=='A>B'


def test_human_edit_operations_and_performance(tmp_path):
    source,_=_records(tmp_path);ref=source.media
    operation=HumanOperation('change_crop',[1,2],[0,1],{'x':.5},{'x':.7},['better_framing'])
    row=HumanEditLog('human_edit_log_v1','edit_1','short_1',ref,[operation],ref,'now',{})
    assert HumanEditLog.from_dict(row.to_dict()).to_dict()==row.to_dict()
    with pytest.raises(ValueError): HumanOperation('invent_new_media',None,None,{}, {})
    stats=PerformanceRecord('performance_record_v1','perf_1','short_1','shorts','now',None,None,
                            100,10,2,None,None,None,None,None,None,{})
    assert PerformanceRecord.from_dict(stats.to_dict()).views==100


def test_deterministic_source_level_split_and_dynamic_count():
    assert deterministic_split('source_1','story_A')==deterministic_split('source_1','story_B')
    assert all(deterministic_split('source_1',f'story_{i}') in {'train','validation','test'} for i in range(30))
    assert deterministic_split('source_1','story_A')==deterministic_split('source_1','story_A')


def test_reverse_edit_candidate_gap_never_verified_without_overlay():
    reverse={'schema_version':'reverse_edit_analysis_v1','analysis_id':'a1',
             'alignment':[{'id':'keep_1','source_start_ms':1000,'source_end_ms':2000,
                           'final_start_ms':0,'final_end_ms':1000,'decision':'KEEP','confidence':.8}],
             'removed_ranges':[{'id':'gap_1','source_start_ms':2000,'source_end_ms':3000,'confidence':.7}]}
    raw=reverse_edit_to_alignment(reverse)
    assert raw.gaps[0].classification=='candidate_gap'
    overlay={'schema_version':'reverse_edit_validated_gaps_v1','analysis_id':'a1',
             'validated_gaps':[{'candidate_gap_id':'gap_1','status':'transcript_conflicted_gap','confidence':.8}]}
    assert reverse_edit_to_alignment(reverse,overlay).gaps[0].classification=='transcript_conflicted_gap'
    overlay['validated_gaps'][0]['status']='verified_removed_gap'
    assert reverse_edit_to_alignment(reverse,overlay).gaps[0].classification=='verified_removed_gap'
    overlay['analysis_id']='other'
    with pytest.raises(ValueError): reverse_edit_to_alignment(reverse,overlay)


def test_timeline_mapping_is_distinct_from_reverse_edit():
    alignment=timeline_to_alignment(_timeline())
    assert alignment.status=='known_generation' and alignment.method=='edit_timeline_source_mapping'
    assert alignment.gaps==[] and len(alignment.aligned_spans)==2
    ops=timeline_to_edit_dna(_timeline())
    assert [item.operation for item in ops]==['KEEP','KEEP','REMOVE']


def test_old_artifact_build_example_and_pending_packet(tmp_path):
    registry=DatasetRegistry(tmp_path/'registry');source,short=_records(tmp_path)
    registry.append('sources',source);registry.append('shorts',short)
    timeline=tmp_path/'timeline.json';timeline.write_text(json.dumps(_timeline()))
    example=build_example_from_artifacts(registry=registry,source_id='source_1',short_id='short_1',
                                         timeline_path=timeline)
    assert example.source_alignment.status=='known_generation'
    assert registry.summary()['aligned_examples']==1
    assert review_packet_to_labels({'review_status':'pending_review'},None)==[]


def test_reverse_edit_example_import_only_promotes_validated_gap(tmp_path):
    registry=DatasetRegistry(tmp_path/'registry');source,short=_records(tmp_path)
    registry.append('sources',source);registry.append('shorts',short)
    reverse={'schema_version':'reverse_edit_analysis_v1','analysis_id':'a1',
             'alignment':[{'id':'k1','source_start_ms':1000,'source_end_ms':2000,
                           'final_start_ms':0,'final_end_ms':1000,'decision':'KEEP','confidence':.8}],
             'removed_ranges':[{'id':'g1','source_start_ms':2000,'source_end_ms':3000,'confidence':.7}]}
    validated={'schema_version':'reverse_edit_validated_gaps_v1','analysis_id':'a1',
               'validated_gaps':[{'candidate_gap_id':'g1','status':'transcript_conflicted_gap','confidence':.8}]}
    reverse_path=tmp_path/'reverse.json';reverse_path.write_text(json.dumps(reverse))
    validated_path=tmp_path/'validated.json';validated_path.write_text(json.dumps(validated))
    example=build_example_from_artifacts(registry=registry,source_id='source_1',short_id='short_1',
                                         reverse_edit_path=reverse_path,validated_gaps_path=validated_path)
    assert example.source_alignment.method=='reverse_edit'
    assert [x.operation for x in example.edit_dna]==['KEEP','UNKNOWN']


def test_no_fixed_portfolio_size_or_media_bytes(tmp_path):
    registry=DatasetRegistry(tmp_path/'registry');source,short=_records(tmp_path)
    registry.append('sources',source);registry.append('shorts',short)
    serialized=registry.path('sources').read_text()+registry.path('shorts').read_text()
    assert 'exactly 12' not in serialized and 'short.mp4' not in serialized
    assert 'artifact:sha256:' in serialized
