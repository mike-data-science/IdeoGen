"""Independent acceptance cases for the Opus editorial fixes."""
from copy import deepcopy
import pytest
from ideogen_pipeline.edits.caption_corrections import anchor,apply_corrections,validate_corrections
from ideogen_pipeline.candidates.teaser_review import propose_teaser


def correction(**fields):
    return {'start':1.,'end':1.5,'original':'Micheal','replacement':'Michael',**fields}


def test_caption_anchor_matches_javascript_exact_half_rounding():
    assert anchor(.0078125,.015625,'word')[0]==.007813


@pytest.mark.parametrize('value',[10**1000,1e308,True,None,'1'])
def test_invalid_caption_times_raise_valueerror_not_overflow(value):
    with pytest.raises(ValueError): validate_corrections([correction(start=value)])


def test_source_rows_are_not_modified_and_stale_originals_do_not_match():
    words=[{'word':'Micheal','start':1.,'end':1.5,'speaker':'a'}]
    original=deepcopy(words)
    output,audit=apply_corrections(words,[correction(original='micheal')])
    assert output==words==original and not audit['applied']
    assert output[0] is not words[0]


def story():
    return {'semantic_units':[{'semantic_unit_id':'u','start_ms':0,'end_ms':1000,'transcript':'A valid question?','primary_story_role':'question'}],
        'story_segments':[{'story_id':'s','semantic_unit_ids':['u']}]}


@pytest.mark.parametrize('payload',[None,[],{'semantic_units':None},{'semantic_units':[{'semantic_unit_id':[]}]}])
def test_malformed_teaser_metadata_is_rejected_without_crash(payload):
    result=propose_teaser(payload,['u'])
    assert result['status']=='rejected' and result['automatic_apply'] is False


def test_duplicate_selected_source_id_is_ambiguous_even_if_text_matches():
    source=story();source['semantic_units'].append(deepcopy(source['semantic_units'][0]))
    assert propose_teaser(source,['u'])['status']=='rejected'


def test_unit_cannot_escape_parent_story_bounds():
    source=story();source['story_segments'][0].update(start_ms=500,end_ms=2000)
    assert propose_teaser(source,['u'])['status']=='rejected'


def test_quote_is_not_fabricated_from_non_text_source():
    source=story();source['semantic_units'][0]['transcript']={'text':'Fake.'}
    assert propose_teaser(source,['u'])['status']=='rejected'


@pytest.mark.parametrize('word',[{'word':[],'start':1.,'end':2.},{'word':'x','start':True,'end':2.},{'word':'x','start':'1','end':2.}])
def test_malformed_asr_source_fields_raise_clear_valueerror(word):
    with pytest.raises(ValueError): apply_corrections([word],[])


def test_caption_timestamp_limit_matches_source_map_contract():
    assert validate_corrections([correction(start=604801,end=604802)])


@pytest.mark.parametrize('replacement',['line\u2028break','line\u2029break','bad\ud800'])
def test_hidden_linebreaks_and_surrogates_are_not_caption_text(replacement):
    with pytest.raises(ValueError): validate_corrections([correction(replacement=replacement)])


def test_teaser_large_integer_time_is_rejected_without_overflow():
    source=story();source['semantic_units'][0]['end_ms']=10**1000
    assert propose_teaser(source,['u'])['status']=='rejected'


@pytest.mark.parametrize('parent',[{'start_ms':1000,'end_ms':0},{'start_ms':'bad','end_ms':2000},{'start_ms':0}])
def test_present_but_invalid_parent_bounds_are_not_treated_as_legacy(parent):
    source=story();source['story_segments'][0].update(parent)
    assert propose_teaser(source,['u'])['status']=='rejected'


def test_valid_source_quote_is_preserved_exactly():
    source=story();source['semantic_units'][0]['transcript']='  A valid question?  '
    result=propose_teaser(source,['u'])
    assert result['status']=='requires_editor_review'
    assert result['fragments'][0]['source_quote']=='  A valid question?  '
