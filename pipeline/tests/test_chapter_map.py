from copy import deepcopy
import pytest
from ideogen_pipeline.candidates.chapter_map import build_chapter_map


def test_full_coverage_and_soft_boundaries_with_local_spike():
    segments=[{'start':0,'end':10,'text':'A quiet introduction.'},{'start':119,'end':121,'text':'No way! That was unexpected!'}]
    original=deepcopy(segments)
    data=build_chapter_map(duration_sec=600,transcript_segments=segments,audio_events=[{'start':120,'end':121,'type':'laughter','confidence':.9}])
    assert data['is_hard_filter'] is False
    assert data['coverage']['chapter_coverage_ratio']==1
    assert any(w['start_ms']<=120000<w['end_ms'] for w in data['event_windows'])
    assert data['control_windows']
    assert segments==original
    assert data==build_chapter_map(duration_sec=600,transcript_segments=segments,audio_events=[{'start':120,'end':121,'type':'laughter','confidence':.9}])


def test_semantic_chapters_do_not_hide_unmapped_source_regions():
    story={'story_segments':[{'story_id':'one','start_ms':100000,'end_ms':160000,'topic_summary':'One topic'}]}
    data=build_chapter_map(duration_sec=600,transcript_segments=[],story_semantics=story)
    assert data['coverage']['chapter_coverage_ratio']==1
    assert min(c['start_ms'] for c in data['chapters'])==0
    assert max(c['end_ms'] for c in data['chapters'])==600000


@pytest.mark.parametrize('duration',[0,-1,float('nan'),float('inf')])
def test_bad_duration_has_no_out_of_bounds_windows(duration):
    data=build_chapter_map(duration_sec=duration,transcript_segments=[])
    assert data['chapters']==[]
    assert data['event_windows']==[]


def test_malformed_segments_and_huge_source_stay_bounded():
    data=build_chapter_map(duration_sec=1000000,transcript_segments=[None,{'start':'bad','end':True},
        {'start':-5,'end':10,'text':'Intro'},{'start_ms':50000,'end_ms':60000,'text':'Explicit milliseconds'}],
        audio_events=[None,{'start':float('nan'),'end':5}])
    assert len(data['chapters'])<=120
    assert len(data['event_windows'])<=40
    assert len(data['control_windows'])<=12
    for kind in ['chapters','event_windows','control_windows']:
        assert all(0<=w['start_ms']<w['end_ms']<=1000000000 for w in data[kind])
