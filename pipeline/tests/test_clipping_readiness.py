"""Exercise VM preflight with temporary metadata, never actual video processing."""
import json
import math

import pytest

from scripts.check_clipping_readiness import assess, finite


def write_stage(directory, name, value):
    (directory/f'{name}.json').write_text(json.dumps({'data':value}),encoding='utf-8')


@pytest.fixture
def prepared(tmp_path):
    # Sentinel bytes establish file presence only. They are never decoded.
    (tmp_path/'source.mp4').write_bytes(b'not a real video')
    write_stage(tmp_path,'ingest',{'media_path':'/old/vm/source.mp4','probe':{'duration_sec':30}})
    write_stage(tmp_path,'score',{'clips':[{'start':0,'end':20,'headline':'A complete source moment'}]})
    return tmp_path


def render_fixture(directory, ranges=None, duration=15000):
    clips=directory/'clips'; clips.mkdir(exist_ok=True)
    (clips/'clip.mp4').write_bytes(b'not a real output')
    (clips/'timeline.json').write_text(json.dumps({'duration_ms':duration,'edit_decisions':{'retained_ranges_ms':ranges if ranges is not None else [[0,5000],[10000,20000]]}}),encoding='utf-8')
    write_stage(directory,'render',{'outputs':[{'clip':0,'path':'/old/vm/clips/clip.mp4','edit_timeline':'/old/vm/clips/timeline.json','duration':15}]})


# ── Original tests (unchanged) ────────────────────────────────────────────

def test_preflight_handles_relocated_source_without_claiming_media_quality(prepared):
    before={p:p.read_bytes() for p in prepared.iterdir() if p.is_file()}
    report=assess(prepared)
    assert report['status']=='ready_for_vm_render'
    assert report['errors']==[]
    assert report['video_quality_verified'] is False and report['render_started'] is False
    assert all(p.read_bytes()==data for p,data in before.items())


def test_preflight_accepts_valid_saved_cuts_and_restored_media(prepared):
    render_fixture(prepared)
    assert assess(prepared)['status']=='ready_for_visual_review'


@pytest.mark.parametrize('ranges', [[], [[0,0]], [[5000,1000]], [[0,31000]], [['bad',1000]]])
def test_preflight_blocks_invalid_or_out_of_source_cuts(prepared,ranges):
    render_fixture(prepared,ranges)
    report=assess(prepared)
    assert report['status']=='blocked' and report['errors']


def test_preflight_blocks_saved_duration_disagreement(prepared):
    render_fixture(prepared,duration=20000)
    assert any('duration disagree' in error for error in assess(prepared)['errors'])


def test_preflight_blocks_missing_required_context_and_source(prepared):
    write_stage(prepared,'score',{'clips':[{'start':0,'end':20,'completeness':{'context_present':False}}]})
    (prepared/'source.mp4').unlink()
    report=assess(prepared)
    assert len(report['errors'])==2


def test_preflight_marks_partial_render_as_needing_vm_work(prepared):
    render_fixture(prepared)
    write_stage(prepared,'score',{'clips':[{'start':0,'end':20},{'start':20,'end':30}]})
    assert assess(prepared)['status']=='ready_for_vm_render'


def test_preflight_reports_missing_metadata_instead_of_an_empty_success(tmp_path):
    assert assess(tmp_path)['status']=='blocked'


# ── NEW: finite() cannot overflow ──────────────────────────────────────────

class TestFiniteBounds:
    """finite() must not overflow on extreme inputs."""

    def test_giant_int_does_not_overflow(self):
        assert finite(10**1000) is False

    def test_bool_rejected(self):
        assert finite(True) is False
        assert finite(False) is False

    def test_nan_rejected(self):
        assert finite(float('nan')) is False

    def test_inf_rejected(self):
        assert finite(float('inf')) is False

    def test_neg_inf_rejected(self):
        assert finite(float('-inf')) is False

    def test_none_rejected(self):
        assert finite(None) is False

    def test_string_rejected(self):
        assert finite('1.0') is False

    def test_normal_float_accepted(self):
        assert finite(10.5) is True

    def test_normal_int_accepted(self):
        assert finite(42) is True

    def test_zero_accepted(self):
        assert finite(0) is True
        assert finite(0.0) is True


# ── NEW: JSON size limit ──────────────────────────────────────────────────

class TestJSONSizeLimit:
    def test_oversized_json_blocked(self, tmp_path):
        """JSON files exceeding 8 MB must produce a blocked report, not crash."""
        (tmp_path / 'source.mp4').write_bytes(b'not a real video')
        # Create an oversized ingest.json
        big_data = {'data': {'media_path': 'x', 'probe': {'duration_sec': 30}, 'padding': 'x' * (9 * 1024 * 1024)}}
        (tmp_path / 'ingest.json').write_text(json.dumps(big_data), encoding='utf-8')
        write_stage(tmp_path, 'score', {'clips': [{'start': 0, 'end': 20}]})
        report = assess(tmp_path)
        assert report['status'] == 'blocked'
        assert any('byte limit' in e or 'could not complete' in e.lower() for e in report['errors'])


# ── NEW: strict dict validation ───────────────────────────────────────────

class TestStrictDictValidation:
    def test_array_root_blocked(self, tmp_path):
        """Stage files with array root (not dict) must be blocked."""
        (tmp_path / 'source.mp4').write_bytes(b'not a real video')
        (tmp_path / 'ingest.json').write_text('[1,2,3]', encoding='utf-8')
        write_stage(tmp_path, 'score', {'clips': [{'start': 0, 'end': 20}]})
        report = assess(tmp_path)
        assert report['status'] == 'blocked'

    def test_string_root_blocked(self, tmp_path):
        (tmp_path / 'source.mp4').write_bytes(b'not a real video')
        (tmp_path / 'ingest.json').write_text('"just a string"', encoding='utf-8')
        write_stage(tmp_path, 'score', {'clips': [{'start': 0, 'end': 20}]})
        report = assess(tmp_path)
        assert report['status'] == 'blocked'

    def test_data_field_non_dict_blocked(self, tmp_path):
        (tmp_path / 'source.mp4').write_bytes(b'not a real video')
        (tmp_path / 'ingest.json').write_text(json.dumps({'data': [1, 2, 3]}), encoding='utf-8')
        write_stage(tmp_path, 'score', {'clips': [{'start': 0, 'end': 20}]})
        report = assess(tmp_path)
        assert report['status'] == 'blocked'


# ── NEW: malformed fields return structured blocked report ─────────────────

class TestMalformedFieldsBlocked:
    def test_malformed_clips_returns_structured_report(self, prepared):
        """Malformed clip data returns a structured report, not uncaught exception."""
        write_stage(prepared, 'score', {'clips': 'not a list'})
        report = assess(prepared)
        assert report['status'] == 'blocked'
        assert isinstance(report['errors'], list)
        assert isinstance(report['warnings'], list)
        assert 'schema_version' in report

    def test_nan_in_clip_bounds_blocked(self, prepared):
        write_stage(prepared, 'score', {'clips': [{'start': float('nan'), 'end': 20}]})
        report = assess(prepared)
        assert report['status'] == 'blocked'
        assert any('bounds' in e.lower() or 'invalid' in e.lower() for e in report['errors'])


# ── NEW: chapter_map validation ────────────────────────────────────────────

class TestChapterMapValidation:
    """Validate optional clipping_evidence.chapter_map intervals."""

    def test_valid_chapter_map_accepted(self, prepared):
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': {
                'chapter_map': [
                    {'id': 'ch1', 'start': 0, 'end': 10},
                    {'id': 'ch2', 'start': 10, 'end': 25},
                ],
            },
        })
        report = assess(prepared)
        assert report['status'] == 'ready_for_vm_render'

    def test_overlapping_chapters_blocked(self, prepared):
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': {
                'chapter_map': [
                    {'id': 'ch1', 'start': 0, 'end': 15},
                    {'id': 'ch2', 'start': 10, 'end': 25},  # overlaps ch1
                ],
            },
        })
        report = assess(prepared)
        assert report['status'] == 'blocked'
        assert any('overlap' in e.lower() for e in report['errors'])

    def test_duplicate_chapter_ids_blocked(self, prepared):
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': {
                'chapter_map': [
                    {'id': 'ch1', 'start': 0, 'end': 10},
                    {'id': 'ch1', 'start': 10, 'end': 20},  # duplicate id
                ],
            },
        })
        report = assess(prepared)
        assert report['status'] == 'blocked'
        assert any('duplicate' in e.lower() for e in report['errors'])

    def test_chapter_exceeds_source_duration_blocked(self, prepared):
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': {
                'chapter_map': [
                    {'id': 'ch1', 'start': 0, 'end': 100},  # source is 30s
                ],
            },
        })
        report = assess(prepared)
        assert report['status'] == 'blocked'
        assert any('exceed' in e.lower() for e in report['errors'])

    def test_invalid_chapter_interval_blocked(self, prepared):
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': {
                'chapter_map': [
                    {'id': 'ch1', 'start': 15, 'end': 5},  # end < start
                ],
            },
        })
        report = assess(prepared)
        assert report['status'] == 'blocked'

    def test_non_finite_chapter_interval_blocked(self, prepared):
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': {
                'chapter_map': [
                    {'id': 'ch1', 'start': float('nan'), 'end': 10},
                ],
            },
        })
        report = assess(prepared)
        assert report['status'] == 'blocked'

    def test_empty_chapter_map_blocked(self, prepared):
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': {
                'chapter_map': [],
            },
        })
        report = assess(prepared)
        assert report['status'] == 'blocked'

    def test_chapter_map_not_list_blocked(self, prepared):
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': {
                'chapter_map': 'not a list',
            },
        })
        report = assess(prepared)
        assert report['status'] == 'blocked'

    def test_low_coverage_warning(self, prepared):
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': {
                'chapter_map': [
                    {'id': 'ch1', 'start': 0, 'end': 5},  # 5/30 = 16.7%
                ],
            },
        })
        report = assess(prepared)
        assert any('covers only' in w.lower() for w in report['warnings'])

    def test_missing_chapter_map_is_warning_only(self, prepared):
        """Missing legacy maps are warnings only."""
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': {},  # no chapter_map key
        })
        report = assess(prepared)
        # No errors from missing chapter_map -- it's optional
        assert report['status'] == 'ready_for_vm_render'

    def test_malformed_clipping_evidence_blocked(self, prepared):
        """Non-dict clipping_evidence is an error."""
        write_stage(prepared, 'score', {
            'clips': [{'start': 0, 'end': 20}],
            'clipping_evidence': 'bad',
        })
        report = assess(prepared)
        assert report['status'] == 'blocked'
        assert any('clipping_evidence' in e for e in report['errors'])


# ── NEW: read-only behavior ───────────────────────────────────────────────

class TestReadOnly:
    def test_no_files_modified(self, prepared):
        """assess() must not modify any files in the job directory."""
        before = {}
        for p in prepared.rglob('*'):
            if p.is_file():
                before[p] = p.read_bytes()
        assess(prepared)
        for p, data in before.items():
            assert p.read_bytes() == data, f'{p} was modified'

    def test_no_new_files_created(self, prepared):
        before = set(p for p in prepared.rglob('*') if p.is_file())
        assess(prepared)
        after = set(p for p in prepared.rglob('*') if p.is_file())
        assert after == before


# ── NEW: CLI compatibility ────────────────────────────────────────────────

class TestCLICompat:
    def test_report_has_expected_fields(self, prepared):
        report = assess(prepared)
        assert 'schema_version' in report
        assert 'scope' in report
        assert 'job_dir' in report
        assert 'status' in report
        assert 'errors' in report
        assert 'warnings' in report
        assert 'clips' in report
        assert 'video_quality_verified' in report
        assert 'render_started' in report

    def test_status_is_known_value(self, prepared):
        report = assess(prepared)
        assert report['status'] in ('blocked', 'ready_for_vm_render', 'ready_for_visual_review')
