"""Bulk UI orchestration must use the same authoritative per-source endpoints."""
from test_video_intelligence_source_removal_v1 import library, items, remove
from ideogen_pipeline.video_intelligence.intake import append_source, latest_sources


def test_bulk_checks_then_eligible_removal_preserves_protected_source(library):
    browser, _, intake, _ = library
    first = latest_sources(intake)[0]
    append_source(intake, {**first, 'media_sha256': 'a' * 64, 'local_media_ref': '/missing/media.mp4'}, upgrade_media=True)
    selected = items(browser)
    before = {item['identity_id']: browser.get(f"/api/video-intelligence/library/{item['identity_id']}/removal-check").json()
              for item in selected}
    eligible = [identity for identity, check in before.items() if check['removable']]
    protected = [identity for identity, check in before.items() if not check['removable']]
    assert len(eligible) == 1 and len(protected) == 1
    for identity in eligible:
        assert remove(browser, identity).status_code == 200
    assert remove(browser, protected[0]).status_code == 409
    assert [item['identity_id'] for item in items(browser)] == protected


def test_bulk_archive_remains_reversible_and_does_not_mutate_sources(library):
    browser, _, intake, _ = library
    sources = items(browser)
    contents = intake.read_bytes()
    for item in sources:
        assert browser.post(f"/api/video-intelligence/library/{item['identity_id']}/archive").status_code == 200
    assert items(browser) == []
    assert intake.read_bytes() == contents
    for item in sources:
        assert browser.post(f"/api/video-intelligence/library/{item['identity_id']}/restore").status_code == 200
    assert {item['identity_id'] for item in items(browser)} == {item['identity_id'] for item in sources}
    assert intake.read_bytes() == contents
