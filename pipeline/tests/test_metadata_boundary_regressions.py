"""Independent acceptance checks for Carbon's metadata/context hardening."""
from copy import deepcopy
import pytest
from ideogen_pipeline.editorial_context import assess_audience_context
from ideogen_pipeline.candidates.chapter_map import build_chapter_map


def note():
    return {'id':'one','creator_id':'alice','kind':'fact','text':'Alice hosts chess tournaments.',
        'source_quote':'Alice hosts chess tournaments.','source_url':'manual:editor',
        'approved':True,'observed_at':100,'expires_at':None}


def test_context_notes_need_explicit_creator_and_time_scope():
    row=note(); original=deepcopy(row)
    assert assess_audience_context('Alice hosts chess tournaments.',[row])['fan_relevance']=='unknown'
    assert assess_audience_context('Alice hosts chess tournaments.',[row],creator_id='alice',as_of=101)['fan_relevance']=='context_available'
    assert row==original


@pytest.mark.parametrize('updates',[{'creator_id':'bob'},{'observed_at':102},{'expires_at':100.5},{'approved':False}])
def test_unretrieved_notes_cannot_bypass_scope_checks(updates):
    row={**note(),**updates}
    result=assess_audience_context('Alice hosts chess tournaments.',[row],creator_id='alice',as_of=101)
    assert result['fan_relevance']=='unknown'


@pytest.mark.parametrize('value',[1e308,10**1000])
def test_unrepresentable_source_duration_never_overflows_or_fabricates_coverage(value):
    data=build_chapter_map(duration_sec=value,transcript_segments=[{'start':0,'end':5,'text':'Hello.'}])
    assert data['chapters']==[]
    assert data['event_windows']==[]


def test_reversed_source_rows_are_not_converted_into_spikes():
    data=build_chapter_map(duration_sec=60,
        transcript_segments=[{'start':20,'end':10,'text':'No way! This is shocking!'}],
        audio_events=[{'start':40,'end':30,'type':'laughter','confidence':1}])
    assert data['event_windows']==[]
    assert data['coverage']['chapter_coverage_ratio']==1


def test_huge_row_timestamps_are_ignored_without_affecting_valid_coverage():
    data=build_chapter_map(duration_sec=60,
        transcript_segments=[{'start':1e308,'end':1e308,'text':'No way!'}],
        audio_events=[{'start_ms':10**1000,'end_ms':10**1000,'type':'laughter'}])
    assert data['event_windows']==[]
    assert data['coverage']['chapter_coverage_ratio']==1


def test_invalid_one_sided_timestamps_do_not_become_point_events():
    data=build_chapter_map(duration_sec=60,transcript_segments=[],
        audio_events=[{'start':1e308,'end':5,'type':'laughter'},{'start':True,'end':7,'type':'laughter'}])
    assert data['event_windows']==[]


@pytest.mark.parametrize('value',[1e308,10**1000])
def test_extreme_note_times_are_ignored_instead_of_overflowing(value):
    row={**note(),'observed_at':value}
    result=assess_audience_context('Alice hosts chess tournaments.',[row],creator_id='alice',as_of=101)
    assert result['fan_relevance']=='unknown'


def test_controls_are_outside_event_windows_and_bad_limits_are_bounded():
    data=build_chapter_map(duration_sec=600,transcript_segments=[],
        audio_events=[{'start':100,'end':102,'type':'laughter'}],
        max_chapters=float('nan'),max_event_windows=10**1000,max_control_windows=float('inf'),chapter_window_sec=1e308)
    assert len(data['chapters'])<=120 and len(data['event_windows'])<=40 and len(data['control_windows'])<=12
    for control in data['control_windows']:
        for event in data['event_windows']:
            assert min(control['end_ms'],event['end_ms'])<=max(control['start_ms'],event['start_ms'])
