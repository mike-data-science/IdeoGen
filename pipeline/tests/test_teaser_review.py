from copy import deepcopy
from ideogen_pipeline.candidates.teaser_review import propose_teaser


def fixture():
    return {'semantic_units':[{'semantic_unit_id':'a','start_ms':0,'end_ms':2000,'transcript':'Did you lose money?','primary_story_role':'question'},
        {'semantic_unit_id':'b','start_ms':5000,'end_ms':7000,'transcript':'This was a test.','primary_story_role':'claim'}],
        'story_segments':[{'story_id':'s','semantic_unit_ids':['a','b']}]}


def test_source_quotes_preserved_but_never_auto_approved():
    story=fixture(); original=deepcopy(story)
    result=propose_teaser(story,['b','a'])
    assert result['status']=='requires_editor_review'
    assert result['automatic_apply'] is False
    assert result['fragments'][0]['source_quote']=='This was a test.'
    assert story==original


def test_cross_story_or_missing_source_rejected():
    story=fixture(); story['story_segments'][0]['semantic_unit_ids']=['a']
    assert propose_teaser(story,['a','b'])['status']=='rejected'
    assert propose_teaser(story,['unknown'])['status']=='rejected'


def test_payoff_and_incomplete_sentences_rejected():
    story=fixture(); story['semantic_units'][0]['secondary_roles']=['payoff']
    assert propose_teaser(story,['a'])['status']=='rejected'
    story=fixture(); story['semantic_units'][0]['transcript']='Because he'
    assert propose_teaser(story,['a'])['status']=='rejected'
