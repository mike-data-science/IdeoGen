"""Text-only regressions for context loss, misleading titles and failed judgment."""
import copy
import json

import pytest

from ideogen_pipeline.candidates.clip_plan import (
    apply_plans, candidate_pool, ensure_headlines, evaluate_selection, _validate_headline_support,
)
from ideogen_pipeline.candidates.selection import build_selection
from test_clip_plan_v2 import fixture
from test_clip_selection_v2 import _story_fixture


class FailingClient:
    model = backend = 'offline-fixture'

    def generate_json(self, *args):
        raise TimeoutError('simulated provider timeout')

    def generation_metadata(self):
        return {}


def test_provider_timeout_preserves_scored_seed_and_fallback_exactly():
    selection, story, _ = fixture()
    c = selection['candidates'][0]
    c.update(start_ms=30000, end_ms=40000, start=30, end=40,
             semantic_unit_ids=['u3'], hook_unit_id=None, setup_context_unit_ids=[])
    selection['portfolio'] = [copy.deepcopy(c)]
    before = copy.deepcopy(selection)
    evaluate_selection(selection, story, FailingClient())
    assert selection['candidates'] == before['candidates']
    assert selection['portfolio'] == before['portfolio']
    assert 'TimeoutError' in selection['ranking_diagnostics']['batches'][0]['error']


def test_valid_boundary_can_use_surrounding_context_without_mutating_seed():
    selection, story, plan = fixture()
    c = selection['candidates'][0]
    c.update(start_ms=30000, start=30, semantic_unit_ids=['u3'],
             hook_unit_id=None, setup_context_unit_ids=[])
    before = copy.deepcopy(c)
    pool = candidate_pool(selection, story)
    plan.update(variant='conservative', retained_unit_ids=['u0', 'u3'], optional_removal_candidates=[])
    apply_plans(selection, story, {'plans': [plan]}, {}, pool)
    assert selection['clip_plan_validation']['accepted'] == 1
    assert selection['portfolio'][0]['start'] == 0
    assert selection['candidates'][0] == before


def test_neighboring_story_beats_are_context_not_mandatory_extra_payoffs():
    selection, story, _ = fixture()
    c = selection['candidates'][0]
    c.update(start_ms=30000, start=30, semantic_unit_ids=['u3'], hook_unit_id=None,
             setup_context_unit_ids=[], duration_contract={'min_duration_ms':10000, 'max_duration_ms':40000})
    pool = candidate_pool(selection, story)
    rows = {u['id']:u for u in pool[0]['units']}
    assert rows['u3']['protected']
    assert not rows['u0']['protected']  # unrelated opening hook isn't part of this seed
    assert ['u3'] in [option['unit_ids'] for option in pool[0]['boundary_options']]


@pytest.mark.parametrize('missing', ['unknown-unit', 'u-next'])
def test_missing_or_cross_story_setup_is_not_silently_certified(missing):
    story = _story_fixture()
    story['payoff_relationships'][0]['setup_unit_ids'].append(missing)
    result = build_selection(story_semantics=story, source_editing={}, clip_length={'min_seconds':1})
    assert not any('u-answer' in c['semantic_unit_ids'] for c in result['portfolio'])
    rejected = [c for c in result['rejected_high_ranking'] if c['rejection_reason']=='missing_required_context']
    assert rejected
    assert all(missing in c['completeness']['missing_context_unit_ids'] for c in rejected)
    assert result['selection_counts']['context_removed'] > 0


@pytest.mark.parametrize(('source', 'headline'), [
    ('Growth was 5 percent.', 'Growth reached 5 million dollars'),
    ('Growth was 5 percent.', 'Growth reached 5 dollars'),
    ('They raised 5 dollars.', 'They achieved 5 percent growth'),
    ('It took 5 months.', 'The project took 5 days'),
    ('The balance was -5 dollars.', 'The balance reached 5 dollars'),
    ('The balance was -$5.', 'The balance reached $5 today'),
    ('Growth was 5 percentage points.', 'Growth reached 5 percent'),
    ('The business did not fail.', 'Why the business failed today'),
    ("We never used debt.", 'How we used debt to grow'),
])
def test_headline_rejects_changed_units_signs_and_dropped_negation(source, headline):
    with pytest.raises(ValueError):
        _validate_headline_support(headline, source, [{'transcript': source}])


@pytest.mark.parametrize(('source', 'headline'), [
    ('They raised 5 million dollars.', 'They raised $5m in funding'),
    ('They grew by five percent.', 'Growth reached 5% this year'),
    ('It took five months.', 'The project took 5 months'),
    ('They never used debt.', 'They grew without using debt'),
    ('The balance was -5 dollars.', 'Balance remained at $-5 today'),
    ('The balance was -$5.', 'Balance remained at $-5 today'),
])
def test_headline_accepts_matching_units_and_equivalent_negation(source, headline):
    _validate_headline_support(headline, source, [{'transcript': source}])


def test_malformed_plan_does_not_discard_other_valid_plans():
    selection, story, plan = fixture()
    malformed = dict(plan, hook_text=17)
    apply_plans(selection, story, {'plans': [None, malformed, plan]}, {}, candidate_pool(selection, story))
    assert selection['clip_plan_validation']['accepted'] == 1
    assert len(selection['clip_plan_validation']['rejected']) == 2


@pytest.mark.parametrize('response', [None, [], {'plans': None}, {'plans': 'invalid'}])
def test_invalid_provider_shape_falls_back_without_crashing(response):
    selection, story, _ = fixture()
    before = copy.deepcopy(selection['portfolio'])
    class Client(FailingClient):
        def generate_json(self, *args):
            return response
    evaluate_selection(selection, story, Client())
    assert selection['portfolio'] == before
    assert selection['ranking_diagnostics']['batches'][0]['error'].startswith('ValueError:')


def test_bad_entries_do_not_erase_a_valid_provider_plan():
    selection, story, plan = fixture()
    class Client(FailingClient):
        def generate_json(self, prompt, schema):
            supplied = json.loads(prompt.split('CACHED CANDIDATES:\n')[1])[0]
            return {'plans': [None, {**plan, 'boundary_option_id':supplied['boundary_options'][-1]['id']}]}
    evaluate_selection(selection, story, Client())
    assert selection['clip_plan_validation']['accepted'] == 1
    assert selection['ranking_diagnostics']['batches'][0]['invalid_plan_entries'] == 1


def test_refinement_and_its_long_source_seed_count_as_one_moment():
    selection, story, plan = fixture()
    c = selection['candidates'][0]
    story['semantic_units'] += [dict(semantic_unit_id=f'u{i}', start_ms=i*10000, end_ms=(i+1)*10000,
                                     transcript='Additional neutral explanation for this story.', primary_story_role='explanation') for i in range(4,8)]
    story['story_segments'][0]['semantic_unit_ids'] = [f'u{i}' for i in range(8)]
    c.update(end_ms=80000, end=80, semantic_unit_ids=[f'u{i}' for i in range(8)],
             hook_unit_id=None, setup_context_unit_ids=[], payoff_reveal_unit_ids=[])
    # The explicit source seed has no selected hook/payoff role protection.
    story['semantic_units'][0]['primary_story_role'] = 'explanation'
    story['semantic_units'][3]['primary_story_role'] = 'explanation'
    selection.update(portfolio=[copy.deepcopy(c)], target_clip_count=2)
    plan.update(variant='conservative', retained_unit_ids=['u3','u4'], optional_removal_candidates=[])
    apply_plans(selection, story, {'plans':[plan]}, {}, candidate_pool(selection, story))
    assert selection['clip_plan_validation']['accepted'] == 1
    assert len(selection['portfolio']) == 1
    assert selection['portfolio'][0]['end']-selection['portfolio'][0]['start'] == 20
    assert selection['count_outcome']['duplicate_skips'] == 1


def test_fallback_title_prefers_recorded_hook_over_setup_preamble():
    selection, story, _ = fixture()
    c = selection['portfolio'][0]
    c['hook_unit_id'] = 'u3'
    ensure_headlines(selection, story)
    assert c['clip_plan']['hook_source_basis'] == 'The business ran out of cash.'
    assert c['hook_basis_unit_ids'] == ['u3']


def test_fallback_title_never_uses_hook_outside_selected_source():
    selection, story, _ = fixture()
    c = selection['portfolio'][0]
    c.update(start=10, start_ms=10000, semantic_unit_ids=['u1','u2','u3'], hook_unit_id='u0')
    ensure_headlines(selection, story)
    assert c['hook_basis_unit_ids'] == ['u1']
