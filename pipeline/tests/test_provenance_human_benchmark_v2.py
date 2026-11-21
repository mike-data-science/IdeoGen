"""Evaluation-only regression tests; no detector/model/media execution."""
import copy
import json
from pathlib import Path
import pytest
from ideogen_pipeline.regional_ground_truth import benchmark_v2 as b

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'artifacts/regional_visual_provenance_v2'


def row(human='EXACT_SOURCE', machine='UNKNOWN', region='top', confidence='HIGH'):
    return {'item_id':'test','asset':'asset','timestamp_ms':1000,'target_region':{'name':region,'bbox':[0,0,1,.5]},
            'human':{'provenance':human,'confidence':confidence,'composition':'FULL_FRAME','composition_already_in_original':'UNKNOWN'},
            'machine':{'state':'RECORDED','provenance_prediction':machine,'provenance_confidence':None,'composition_prediction':None,'composition_source_native_prediction':None}}


def test_all_eighty_labels_and_hashes():
    data = b.verify_snapshot(OUT)
    assert len(data['records']) == 80
    assert len({r['item_id'] for r in data['records']}) == 80
    assert {r['raw_final_review']['reviewer']['id'] for r in data['records']} == {'Mike'}
    assert all(r['raw_final_review']['completed'] for r in data['records'])


def test_duplicate_items_rejected():
    with pytest.raises(ValueError, match='Duplicate'):
        b.unique_by([{'id':'a'},{'id':'a'}], 'id')


def test_machine_cannot_accept_review_fields():
    item={'item_id':'x','edited_media_id':'a','edited_timestamp_ms':1000,'region':{'name':'top','bbox':[0,0,1,.5]},'e2_query_id':None,'machine':{},'source_media_hash':None}
    a=b.reconstruct_machine([item], {'events':{'C':[]}}, {})
    assert a['C']['x']['state']=='NOT_RECORDED'
    for key in ['human','ground_truth','labels','blind_review','assisted_review']:
        with pytest.raises(ValueError, match='label'):
            b.reconstruct_machine([{**item,key:{'pixel_provenance':'INSERTED'}}], {'events':{'C':[]}}, {})
    assert a==b.reconstruct_machine([item], {'events':{'C':[]}}, {})


def test_metrics_unknown_missing_and_source_family_separate():
    rows=[row('EXACT_SOURCE','TRANSFORMED_SOURCE'),row('INSERTED','EXACT_SOURCE'),row('UNKNOWN','UNKNOWN'),row('EXACT_SOURCE','UNKNOWN'),row('INSERTED','UNKNOWN')]
    rows.append(row()); rows[-1]['machine']['state']='NOT_RECORDED'
    m=b.metric(rows,'provenance')
    assert m['available_predictions']==5 and m['missing_predictions']==1
    assert m['strict_agreement_including_unknown']['numerator']==1
    assert m['known_truth_agreement']['denominator']==4
    assert m['source_correspondence']['precision']['value']==.5
    assert m['source_correspondence']['recall']['value']==.5
    assert m['safety']['safe_abstention']==2
    assert m['safety']['source_label_abstention']==1
    assert m['safety']['false_source_attribution']==1
    assert m['confusion_matrix']['UNKNOWN']['UNKNOWN']==1


def test_confidence_not_invented_and_low_confidence_retained():
    rows=[row(confidence='LOW'),row()]
    assert b.metric(rows,'provenance')['total_items']==2
    buckets=b.calibration(rows)
    assert buckets['missing_probability_count']==2
    assert all(bucket['count']==0 for bucket in buckets['buckets'])
    assert buckets['calibration_status']=='NOT_MEASURABLE'


def test_composition_not_filtered_by_provenance():
    r=row('UNKNOWN','UNKNOWN',confidence='LOW')
    r['human']['composition']='SPLIT_SCREEN';r['machine']['composition_prediction']='SPLIT_SCREEN'
    assert b.metric([r],'composition')['known_truth_agreement']['value']==1
    assert b.metric([r],'composition_already_in_original')['available_predictions']==0


def test_region_grouping_and_unknown_not_negative_truth():
    rows=[row('UNKNOWN','EXACT_SOURCE'),row('EXACT_SOURCE','EXACT_SOURCE',region='canvas')]
    assert set(b.group_metrics(rows,lambda r:r['target_region']['name']))=={'top','canvas'}
    m=b.metric(rows,'provenance')
    assert m['source_correspondence']['precision']['denominator']==1
    assert m['safety']['unverifiable_prediction']==1


def test_hash_mismatch_detected(tmp_path):
    import shutil
    shutil.copytree(OUT,tmp_path/'snapshot')
    path=tmp_path/'snapshot/human_ground_truth_v1.json';path.chmod(0o644);path.write_text('{}')
    with pytest.raises(ValueError,match='hash'):
        b.verify_snapshot(tmp_path/'snapshot')


def test_saved_event_identity_must_match_region():
    item={'item_id':'x','edited_media_id':'a','edited_timestamp_ms':1000,'region':{'name':'top','bbox':[0,0,1,.5]},'e2_query_id':'q','machine':{},'source_media_hash':None}
    event={'query_id':'q','edited_media_id':'a','edited_timestamp_ms':1000,'region':{'name':'bottom','bbox':[0,.5,1,.5]}}
    with pytest.raises(ValueError,match='target'):
        b.reconstruct_machine([item],{'events':{'C':[event]}},{})


def test_read_only_system_lab_projection():
    r=row();r.update(query_image_hash='abc',preview_frames=[],split={'subset':'holdout','source_group':'g'},machine_methods={})
    p=b.system_lab_projection([r])
    assert p['read_only'] and p['inference_allowed'] is False
    assert p['items'][0]['machine']['provenance_prediction']=='UNKNOWN'
    assert p['items'][0]['target_region']==r['target_region']


def test_machine_projection_has_no_file_access(monkeypatch):
    item={'item_id':'x','edited_media_id':'a','edited_timestamp_ms':1000,'region':{'name':'top','bbox':[0,0,1,.5]},'e2_query_id':None,'machine':{},'source_media_hash':None}
    def forbidden(*args,**kwargs):
        raise AssertionError('Machine reconstruction attempted filesystem access')
    monkeypatch.setattr('builtins.open',forbidden)
    monkeypatch.setattr(Path,'open',forbidden)
    assert b.reconstruct_machine([item],{'events':{'C':[]}},{})['C']['x']['provenance_prediction'] is None


def test_source_native_is_not_inferred_from_panels():
    item={'item_id':'x','edited_media_id':'a','edited_timestamp_ms':1000,'region':{'name':'top','bbox':[0,0,1,.5]},'e2_query_id':None,'machine':{},'source_media_hash':None}
    context={'a':{'canonical_editing_timeline_v1':{'layout_track':[{'start_ms':0,'end_ms':2000,'layout_state':'TOP_BOTTOM_SPLIT'}]}}}
    m=b.reconstruct_machine([item],{'events':{'C':[]}},context)['C']['x']
    assert m['composition_prediction']=='SPLIT_SCREEN'
    assert m['composition_source_native_prediction'] is None
    assert m['provenance_prediction'] is None


def test_unknown_alignment_not_positive_audio_source_evidence():
    data=json.loads((OUT/'per_item_results.json').read_text())
    candidate=next(r for r in data if r['human']['provenance']=='INSERTED')
    candidate=copy.deepcopy(candidate)
    candidate['machine']['audio_or_asr_evidence']=[{'decision':'UNKNOWN','source_start_ms':None}]
    analysis=b.failure_analysis([candidate])
    assert next(c for c in analysis['clusters'] if c['id']=='speech_alignment_with_inserted_picture')['count']==0


def test_reproduction_needs_only_frozen_artifacts(monkeypatch):
    original=Path.open
    def frozen_only(path,*args,**kwargs):
        if not path.resolve().is_relative_to(OUT.resolve()):
            raise AssertionError('Attempt to read outside frozen benchmark: '+str(path))
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',frozen_only)
    result=b.run(OUT)
    assert result['human_count']==80 and result['inference_executed'] is False


def test_grouped_holdout_isolation_and_no_label_promotions():
    split=json.loads((OUT/'frozen_sources/holdout_split.json').read_text())['items']
    groups={name:{v['source_group'] for v in split.values() if v['subset']==name} for name in ['calibration','holdout']}
    assert not groups['calibration'] & groups['holdout']
    assert len(split)==80
    data=b.verify_snapshot(OUT)
    for r in data['records']:
        final=r['raw_final_review']['assisted_review'];normalized=r['normalized']
        assert normalized['provenance']==final['pixel_provenance']
        assert normalized['composition']==final['composition']['value']
        assert normalized['composition_already_in_original']==final['composition']['source_native']


def test_saved_pair_index_matches_frozen_machine_evidence():
    index=json.loads((OUT/'system_lab_artifact_index.json').read_text())
    rows={r['item_id']:r for r in json.loads((OUT/'per_item_results.json').read_text())}
    assert index['read_only'] and index['write_endpoints']==[]
    for entry in index['source_pairs']:
        row=rows[entry['item_id']]; machine=row['machine_methods'][entry['method']]
        for kind,image in entry['previews'].items():
            assert len(image['sha256'])==64 and image['state']=='SAVED_E2_IMAGE'
            assert image['timestamp_ms']==(row['timestamp_ms'] if kind=='edited_image' else machine['source_timestamp'])
            assert not Path(image['path']).is_absolute() and '..' not in Path(image['path']).parts
