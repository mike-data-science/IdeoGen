import copy

import pytest

from ideogen_pipeline.edit_integrity import assess_retained_support
from ideogen_pipeline.evaluation.review_pairs import assess_editing_pair
from ideogen_pipeline.retention_semantic_decision import evaluate, SemanticResponseError
from test_retention_edit_production_v1 import segments


def test_new_join_cannot_delete_condition_before_because():
    segs = segments('We have a choice.', 'If the supplier stops delivering we need another source.',
                    'Because we need supplies to keep running.')
    check = assess_retained_support({}, [[0, 5], [10, 15]], segs, {})
    assert not check['approved']
    assert {x['kind'] for x in check['issues']} == {'new_join_requires_causal_review', 'qualification_or_condition_removed'}


@pytest.mark.parametrize('field', ['hook_basis_unit_ids', 'payoff_reveal_unit_ids'])
def test_protected_source_basis_survives_every_variant(field):
    semantic = {'semantic_units': [{'semantic_unit_id': 'claim', 'start_ms': 5000, 'end_ms': 10000}]}
    segs = segments('A story begins.', 'Revenue declined this month.', 'It eventually recovered.')
    assert not assess_retained_support({field: ['claim']}, [[0, 5], [10, 15]], segs, semantic)['approved']
    assert assess_retained_support({field: ['claim']}, [[0, 15]], segs, semantic)['approved']
    thesis = {'basis_unit_id': 'claim', 'spine_unit_ids': ['claim']}
    assert not assess_retained_support({'editorial_thesis': thesis}, [[0, 5], [10, 15]], segs, semantic)['approved']


def test_bounded_class_map_retry_and_abstention():
    segs = segments('We built a company with three locations.',
                    'Customers bought our products for several years.', 'The business finally became profitable last month.')
    class Client:
        model = backend = 'test'
        calls = 0
        fail_twice = False
        def generate_json(self, prompt, schema):
            self.calls += 1
            if self.calls == 2:
                assert 'Correct the rejected class map' in prompt
            category = 'reaction' if self.calls == 1 or self.fail_twice else 'required_core'
            return {'opening_unit_id': 'u0', 'payoff_unit_id': 'u2',
                    'unit_classes': {f'u{i}': category for i in range(3)}, 'removals': [], 'dependencies': []}
    candidate = {'candidate_id': 'c', 'start': 0, 'end': 15}
    client = Client()
    response = evaluate([candidate], segs, client)['c']
    assert client.calls == 2 and response['provenance']['model_calls'] == 2
    client = Client();client.fail_twice = True
    with pytest.raises(SemanticResponseError) as error:
        evaluate([candidate], segs, client)
    assert len(error.value.attempts) == 2 and client.calls == 2


def test_review_requires_same_inputs_an_active_thesis_and_changed_edit():
    a = {'source_sha256': 'source', 'candidate_input_hash': 'candidate', 'word_transcript_hash': 'words',
         'retained_spans': [[0, 15]], 'media_sha256': 'video'}
    b = {**a, 'validated_thesis': True, 'retention_thesis_map': {'spine': ['u0']}}
    assert not assess_editing_pair(a, b)['eligible']
    b.update(retained_spans=[[0, 5], [10, 15]], media_sha256='edited-video')
    assert assess_editing_pair(a, b)['eligible']
    b['word_transcript_hash'] = 'different-words'
    assert not assess_editing_pair(a, b)['eligible']


def test_reviewer_archive_rejects_identical_media(tmp_path):
    from ideogen_pipeline.evaluation.review_pairs import write_review_pair
    a = {'source_sha256':'source', 'candidate_input_hash':'same', 'word_transcript_hash':'words', 'retained_spans':[[0, 15]]}
    b = {**a, 'retained_spans':[[0, 5], [10, 15]], 'validated_thesis':True, 'retention_thesis_map':{'u1':['s1']}}
    first, second, archive = tmp_path/'a.mp4', tmp_path/'b.mp4', tmp_path/'review.zip'
    first.write_bytes(b'identical rendered media')
    second.write_bytes(first.read_bytes())
    with pytest.raises(ValueError, match='byte_identical_media'):
        write_review_pair(a, b, first, second, archive)
    assert not archive.exists()


def test_selection_batches_reach_candidates_beyond_first_request():
    from test_clip_plan_v2 import fixture
    from ideogen_pipeline.candidates.clip_plan import evaluate_selection
    selection, story, _ = fixture()
    original = selection['candidates'][0]
    original_units = story['semantic_units']
    selection['candidates'] = []
    story['semantic_units'] = []
    story['story_segments'] = []
    for i in range(20):
        units = [{**u, 'semantic_unit_id': f'{i}-{u["semantic_unit_id"]}',
                  'start_ms': u['start_ms'] + i * 50000, 'end_ms': u['end_ms'] + i * 50000} for u in original_units]
        c = copy.deepcopy(original)
        c.update(candidate_id=f'c{i}', story_id=f's{i}', semantic_unit_ids=[u['semantic_unit_id'] for u in units],
                 start=i * 50, end=i * 50 + 40, start_ms=i*50000, end_ms=i*50000+40000,
                 hook_unit_id=None, setup_context_unit_ids=[], payoff_reveal_unit_ids=[])
        selection['candidates'].append(c)
        story['semantic_units'].extend(units)
        story['story_segments'].append({'story_id': c['story_id'], 'semantic_unit_ids': c['semantic_unit_ids']})
    class Client:
        model = backend = 'test'
        seen = []
        def generate_json(self, prompt, schema):
            ids = schema['properties']['plans']['items']['properties']['candidate_id']['enum']
            self.seen.extend(ids)
            return {'plans': []}
        def generation_metadata(self): return {'generation_options': {'num_predict': 4096}}
    client = Client()
    evaluate_selection(selection, story, client)
    assert set(client.seen) == {f'c{i}' for i in range(20)}
    assert selection['ranking_diagnostics']['llm_calls'] > 1
    assert len(selection['portfolio_trace']) == 20


def test_model_sees_the_role_protections_that_boundary_validation_enforces():
    from test_clip_plan_v2 import fixture
    from ideogen_pipeline.candidates.clip_plan import candidate_pool
    selection, story, _ = fixture()
    c = selection['candidates'][0]
    c.update(hook_unit_id=None, setup_context_unit_ids=[], payoff_reveal_unit_ids=[])
    rows = {u['id']:u for u in candidate_pool(selection, story)[0]['units']}
    assert rows['u0']['protected'] and rows['u3']['protected']
