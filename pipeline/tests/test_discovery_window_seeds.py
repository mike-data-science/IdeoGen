from copy import deepcopy
from ideogen_pipeline.candidates.selection import build_selection
from test_clip_selection_v2 import _story_fixture


def selection(windows=None):
    return build_selection(story_semantics=_story_fixture(),source_editing={'cuts':[],'transitions':[]},
        clip_length={'min_seconds':1,'max_seconds':90},discovery_windows=windows)


def test_local_seeds_supplement_instead_of_filtering_existing_stories():
    original=selection()
    supplemented=selection([{'id':'event1','start_ms':0,'end_ms':7000,'discovery_origin':'event_spike'}])
    assert supplemented
    # The added path participates in the same deduplication and source checks.
    assert any('event_spike' in c['discovery_origins'] for c in supplemented['candidates'])
    assert original['broad_candidate_count']<=supplemented['broad_candidate_count']
    assert any('event1' in c.get('discovery_window_ids',[]) for c in supplemented['candidates'])


def test_bad_window_is_ignored_and_inputs_preserved():
    windows=[{'start_ms':float('nan'),'end_ms':9000},{'start_ms':True,'end_ms':9000}]
    result=selection(windows)
    assert [c['candidate_id'] for c in result['candidates']]==[c['candidate_id'] for c in selection()['candidates']]
