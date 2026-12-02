"""Provenance integrity tests for teaser_review: malformed input, duplicate IDs,
string quotes, bounded fields, parent bounds, overlaps, flags, safety defaults."""
from copy import deepcopy

import pytest

from ideogen_pipeline.candidates.teaser_review import propose_teaser


def fixture():
    """Minimal valid fixture with two units in one story."""
    return {
        'semantic_units': [
            {
                'semantic_unit_id': 'a',
                'start_ms': 0,
                'end_ms': 2000,
                'transcript': 'Did you lose money?',
                'primary_story_role': 'question',
                'speaker_ids': ['s1'],
            },
            {
                'semantic_unit_id': 'b',
                'start_ms': 5000,
                'end_ms': 7000,
                'transcript': 'This was a test.',
                'primary_story_role': 'claim',
                'speaker_ids': ['s1'],
            },
        ],
        'story_segments': [{'story_id': 's', 'semantic_unit_ids': ['a', 'b']}],
    }


# ── Malformed root/collections/selected ───────────────────────────────────

class TestMalformedInput:
    """Malformed root/collections/selected fields must return rejected, not crash."""

    @pytest.mark.parametrize('payload', [
        None,
        42,
        'not a dict',
        [],
        True,
    ])
    def test_non_dict_root_rejected(self, payload):
        result = propose_teaser(payload, ['a'])
        assert result['status'] == 'rejected'
        assert result['automatic_apply'] is False
        assert result['semantic_safety'] == 'not_verified'

    def test_missing_semantic_units(self):
        result = propose_teaser({}, ['a'])
        assert result['status'] == 'rejected'

    def test_semantic_units_not_list(self):
        result = propose_teaser({'semantic_units': 'bad', 'story_segments': []}, ['a'])
        assert result['status'] == 'rejected'

    def test_semantic_units_none(self):
        result = propose_teaser({'semantic_units': None, 'story_segments': []}, ['a'])
        assert result['status'] == 'rejected'

    def test_story_segments_not_list(self):
        result = propose_teaser({'semantic_units': [], 'story_segments': 'bad'}, ['a'])
        assert result['status'] == 'rejected'

    @pytest.mark.parametrize('ids', [
        [],            # empty
        ['a', 'b', 'c'],  # too many
        [123],         # not strings
        ['a', 'a'],    # duplicates
        'a',           # not a list
        None,
    ])
    def test_invalid_unit_ids_rejected(self, ids):
        result = propose_teaser(fixture(), ids)
        assert result['status'] == 'rejected'

    def test_non_dict_unit_in_list_skipped(self):
        """Non-dict entries in semantic_units are skipped, not crash."""
        source = fixture()
        source['semantic_units'].append('garbage')
        result = propose_teaser(source, ['a'])
        assert result['status'] in ('rejected', 'requires_editor_review')


# ── Duplicate source IDs ──────────────────────────────────────────────────

class TestDuplicateSourceIDs:
    """Duplicate selected source IDs are ambiguous, never silently overwrite."""

    def test_duplicate_unit_id_in_source(self):
        source = fixture()
        source['semantic_units'].append(deepcopy(source['semantic_units'][0]))
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'
        assert 'Duplicate' in result.get('reason', '') or 'ambiguous' in result.get('reason', '').lower()


# ── Source quotes ─────────────────────────────────────────────────────────

class TestSourceQuotes:
    """Source quotes must be actual strings preserved exactly."""

    def test_quote_preserved_exactly(self):
        result = propose_teaser(fixture(), ['a'])
        assert result['status'] == 'requires_editor_review'
        assert result['fragments'][0]['source_quote'] == 'Did you lose money?'

    def test_non_string_transcript_rejected(self):
        source = fixture()
        source['semantic_units'][0]['transcript'] = {'text': 'Fake.'}
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'
        assert 'string' in result.get('reason', '').lower()

    def test_int_transcript_rejected(self):
        source = fixture()
        source['semantic_units'][0]['transcript'] = 42
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'

    def test_list_transcript_rejected(self):
        source = fixture()
        source['semantic_units'][0]['transcript'] = ['text']
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'

    def test_none_transcript_rejected(self):
        source = fixture()
        source['semantic_units'][0]['transcript'] = None
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'

    def test_unicode_quote_preserved(self):
        source = fixture()
        source['semantic_units'][0]['transcript'] = 'Ça fait mal?'
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'requires_editor_review'
        assert result['fragments'][0]['source_quote'] == 'Ça fait mal?'


# ── Bounded IDs/timestamps/roles/speakers ─────────────────────────────────

class TestBoundedFields:
    """Validate bounded IDs, timestamps, roles, speakers."""

    @pytest.mark.parametrize('start,end', [
        (True, 2000),
        (0, True),
        ('0', 2000),
        (None, 2000),
        (float('nan'), 2000),
        (float('inf'), 2000),
        (-1, 2000),
    ])
    def test_invalid_timestamps_rejected(self, start, end):
        source = fixture()
        source['semantic_units'][0]['start_ms'] = start
        source['semantic_units'][0]['end_ms'] = end
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'

    def test_start_exceeds_end_rejected(self):
        source = fixture()
        source['semantic_units'][0]['start_ms'] = 3000
        source['semantic_units'][0]['end_ms'] = 1000
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'

    def test_valid_int_timestamps_accepted(self):
        result = propose_teaser(fixture(), ['a'])
        assert result['status'] == 'requires_editor_review'

    def test_non_string_role_rejected(self):
        source = fixture()
        source['semantic_units'][0]['primary_story_role'] = 123
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'

    def test_bad_secondary_roles_rejected(self):
        source = fixture()
        source['semantic_units'][0]['secondary_roles'] = [123]
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'

    def test_non_string_speaker_ids_rejected(self):
        source = fixture()
        source['semantic_units'][0]['speaker_ids'] = [123]
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'


# ── Unambiguous source story ──────────────────────────────────────────────

class TestUnambiguousStory:
    def test_no_matching_story_rejected(self):
        source = fixture()
        source['story_segments'] = []
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'
        assert 'unambiguous' in result.get('reason', '').lower()

    def test_multiple_matching_stories_rejected(self):
        source = fixture()
        source['story_segments'].append({'story_id': 's2', 'semantic_unit_ids': ['a', 'b']})
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'


# ── Parent time bounds ────────────────────────────────────────────────────

class TestParentTimeBounds:
    """When parent bounds exist, fragments must fit inside."""

    def test_fragment_before_parent_start_rejected(self):
        source = fixture()
        source['story_segments'][0].update(start_ms=500, end_ms=10000)
        result = propose_teaser(source, ['a'])  # a starts at 0, parent starts at 500
        assert result['status'] == 'rejected'
        assert 'outside' in result.get('reason', '').lower() or 'bounds' in result.get('reason', '').lower()

    def test_fragment_after_parent_end_rejected(self):
        source = fixture()
        source['story_segments'][0].update(start_ms=0, end_ms=1500)
        result = propose_teaser(source, ['a'])  # a ends at 2000, parent ends at 1500
        assert result['status'] == 'rejected'

    def test_fragment_inside_parent_accepted(self):
        source = fixture()
        source['story_segments'][0].update(start_ms=0, end_ms=10000)
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'requires_editor_review'

    def test_missing_parent_bounds_gives_uncertainty(self):
        """Old fixtures without bounds remain review-only with an uncertainty flag."""
        source = fixture()
        # No start_ms/end_ms on segment
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'requires_editor_review'
        assert result.get('uncertainty') == 'parent_bounds_missing'


# ── Overlapping and payoff/reveal ─────────────────────────────────────────

class TestOverlapAndPayoff:
    def test_overlapping_fragments_rejected(self):
        source = fixture()
        source['semantic_units'][1]['start_ms'] = 1000  # overlaps with a ending at 2000
        result = propose_teaser(source, ['a', 'b'])
        assert result['status'] == 'rejected'
        assert 'overlap' in result.get('reason', '').lower()

    @pytest.mark.parametrize('role', ['payoff', 'conclusion', 'reveal'])
    def test_payoff_reveal_rejected(self, role):
        source = fixture()
        source['semantic_units'][0]['primary_story_role'] = role
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'

    def test_payoff_in_secondary_roles_rejected(self):
        source = fixture()
        source['semantic_units'][0]['secondary_roles'] = ['payoff']
        result = propose_teaser(source, ['a'])
        assert result['status'] == 'rejected'


# ── Flags: reordered, nonadjacent, multiple speakers ──────────────────────

class TestFlags:
    def test_reordered_fragments_flagged(self):
        source = fixture()
        # Select b first (later unit), then a (earlier unit)
        result = propose_teaser(source, ['b', 'a'])
        assert result['status'] == 'requires_editor_review'
        assert 'reordered' in result.get('flags', [])

    def test_nonadjacent_fragments_flagged(self):
        source = fixture()
        # Add a unit between a and b
        source['semantic_units'].append({
            'semantic_unit_id': 'mid',
            'start_ms': 2500,
            'end_ms': 4000,
            'transcript': 'Middle bit.',
            'primary_story_role': 'statement',
            'speaker_ids': ['s1'],
        })
        source['story_segments'][0]['semantic_unit_ids'] = ['a', 'mid', 'b']
        result = propose_teaser(source, ['a', 'b'])
        assert result['status'] == 'requires_editor_review'
        assert 'nonadjacent' in result.get('flags', [])

    def test_multiple_speakers_flagged(self):
        source = fixture()
        source['semantic_units'][0]['speaker_ids'] = ['s1']
        source['semantic_units'][1]['speaker_ids'] = ['s2']
        result = propose_teaser(source, ['a', 'b'])
        assert result['status'] == 'requires_editor_review'
        assert 'multiple_speakers' in result.get('flags', [])

    def test_single_unit_no_reorder_flag(self):
        result = propose_teaser(fixture(), ['a'])
        assert 'reordered' not in result.get('flags', [])


# ── Safety defaults ───────────────────────────────────────────────────────

class TestSafetyDefaults:
    """Always automatic_apply false, semantic_safety not_verified."""

    def test_accepted_result_has_safety_defaults(self):
        result = propose_teaser(fixture(), ['a'])
        assert result['automatic_apply'] is False
        assert result['semantic_safety'] == 'not_verified'

    def test_rejected_result_has_safety_defaults(self):
        result = propose_teaser(None, ['a'])
        assert result['automatic_apply'] is False
        assert result['semantic_safety'] == 'not_verified'

    def test_nonmutation_of_input(self):
        source = fixture()
        original = deepcopy(source)
        propose_teaser(source, ['a', 'b'])
        assert source == original
