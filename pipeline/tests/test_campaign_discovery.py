from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import pytest

from ideogen_pipeline.campaigns.discovery import (
    CampaignDiscoveryStore,
    FetchResult,
    validate_url,
)

DISCOVER_URL = "https://contentrewards.com/c/discover"
CAMP_A = "https://contentrewards.com/c/campaigns/aaa-111"
CAMP_B = "https://contentrewards.com/discover/bbb-222"
CAMP_C = "https://contentrewards.com/c/campaigns/ccc-333"


def _make_fetcher(pages: dict[str, FetchResult]):
    def _fetch(url: str) -> FetchResult:
        if url in pages:
            return pages[url]
        return FetchResult(url=url, status_code=404, error="http_404")

    return _fetch


def test_validate_url_security():
    assert validate_url("https://contentrewards.com/c/discover") == DISCOVER_URL
    assert validate_url("https://www.whop.com/c/campaigns/abc") == "https://www.whop.com/c/campaigns/abc"
    for bad in [
        "http://contentrewards.com/c/discover",
        "https://user:pass@contentrewards.com/c/discover",
        "https://contentrewards.com:8443/c/discover",
        "https://127.0.0.1/c/discover",
        "https://evil.example.com/c/discover",
        "https://sub.contentrewards.com/c/discover",
    ]:
        with pytest.raises(ValueError):
            validate_url(bad)


def test_discovery_dedup_rules_gates_and_history(tmp_path: Path):
    pages = {
        DISCOVER_URL: FetchResult(
            url=DISCOVER_URL,
            status_code=200,
            body=(
                '<a href="/c/campaigns/aaa-111">A</a>'
                '<a href="/c/campaigns/aaa-111?ref=dup">A dup</a>'
                '<a href="/discover/bbb-222">B</a>'
                '<a href="/c/campaigns/ccc-333">C</a>'
                '<a href="https://evil.example.com/c/campaigns/zzz">Evil</a>'
            ),
        ),
        CAMP_A: FetchResult(
            url=CAMP_A,
            status_code=200,
            body=(
                "<html><body><h1>Clip Campaign A</h1><p>Public intro.</p>"
                "<h2>Content requirements</h2><p>Include #brand and 30s min.</p></body></html>"
            ),
        ),
        CAMP_B: FetchResult(
            url=CAMP_B,
            status_code=200,
            body=(
                "<html><body><h1>Gated Campaign B</h1><p>Great payouts.</p>"
                "<h2>Requirements</h2><p>Visible once you join</p></body></html>"
            ),
        ),
        CAMP_C: FetchResult(
            url=CAMP_C,
            status_code=200,
            body="<html><body><h1>Summary Only C</h1><p>Just a public description.</p></body></html>",
        ),
    }

    db_path = tmp_path / "campaigns.sqlite3"
    store = CampaignDiscoveryStore(db_path=db_path, fetcher=_make_fetcher(pages))

    run1 = store.run_once(trigger="manual", force=True)
    assert run1["status"] == "ok"
    assert run1["links_discovered"] == 3
    assert run1["campaigns_new"] == 3
    assert run1["rules_revisions_added"] == 1
    assert run1["access_required_count"] == 1

    listed = store.list_campaigns()
    assert listed["total"] == 3
    by_url = {item["source_url"]: item for item in listed["items"]}

    assert by_url[CAMP_A]["rules_status"] == "verified"
    assert by_url[CAMP_A]["verified_rules_text"] == "Include #brand and 30s min."
    expected_sha = hashlib.sha256("Include #brand and 30s min.".encode("utf-8")).hexdigest()
    assert by_url[CAMP_A]["verified_rules_sha256"] == expected_sha

    assert by_url[CAMP_B]["rules_status"] == "access_required"
    assert by_url[CAMP_B]["verified_rules_text"] is None

    assert by_url[CAMP_C]["rules_status"] == "summary_only"
    assert by_url[CAMP_C]["verified_rules_text"] is None

    # Second run with identical content appends NO duplicate revision
    run2 = store.run_once(trigger="manual", force=True)
    assert run2["rules_revisions_added"] == 0
    hist_a = store.history(by_url[CAMP_A]["campaign_id"])
    assert len(hist_a["items"]) == 1
    assert hist_a["items"][0]["raw_quote"] == "Include #brand and 30s min."
    assert hist_a["items"][0]["rules_sha256"] == expected_sha

    # Third run: CAMP_A rules change, CAMP_C absent from discovery (must NOT be closed)
    pages[DISCOVER_URL] = FetchResult(
        url=DISCOVER_URL,
        status_code=200,
        body='<a href="/c/campaigns/aaa-111">A</a>',
    )
    pages[CAMP_A] = FetchResult(
        url=CAMP_A,
        status_code=200,
        body=(
            "<html><body><h1>Clip Campaign A</h1>"
            "<h2>Content requirements</h2><p>Include #brand and 45s min.</p></body></html>"
        ),
    )
    run3 = store.run_once(trigger="manual", force=True)
    assert run3["rules_revisions_added"] == 1
    assert len(store.history(by_url[CAMP_A]["campaign_id"])["items"]) == 2
    after_c = {item["source_url"]: item for item in store.list_campaigns()["items"]}[CAMP_C]
    assert after_c["status"] == "active"


def test_preserve_verified_rules_on_gate_and_failed_fetch(tmp_path: Path):
    pages = {
        DISCOVER_URL: FetchResult(url=DISCOVER_URL, status_code=200, body='<a href="/c/campaigns/aaa-111">A</a>'),
        CAMP_A: FetchResult(
            url=CAMP_A,
            status_code=200,
            body="<h1>A</h1><h2>Requirements</h2><p>Exact rule text.</p>",
        ),
    }
    store = CampaignDiscoveryStore(db_path=tmp_path / "preserve.sqlite3", fetcher=_make_fetcher(pages))
    store.run_once(force=True)

    # Now detail page becomes gated ("Join to unlock")
    pages[CAMP_A] = FetchResult(
        url=CAMP_A,
        status_code=200,
        body="<h1>A</h1><h2>Requirements</h2><p>Join to unlock</p>",
    )
    store.run_once(force=True)
    rec = store.list_campaigns()["items"][0]
    assert rec["rules_status"] == "access_required"
    assert rec["verified_rules_text"] == "Exact rule text."

    # Now detail page fails with HTTP 500
    pages[CAMP_A] = FetchResult(url=CAMP_A, status_code=500, error="http_500")
    run_fail = store.run_once(force=True)
    assert run_fail["failed_fetches"] == 1
    rec2 = store.list_campaigns()["items"][0]
    assert rec2["verified_rules_text"] == "Exact rule text."
    assert rec2["last_fetch_status"] == 500


def test_persisted_due_state_and_retry_after_backoff(tmp_path: Path):
    db_path = tmp_path / "due.sqlite3"
    pages = {
        DISCOVER_URL: FetchResult(
            url=DISCOVER_URL,
            status_code=429,
            headers={"Retry-After": "120"},
            error="http_429",
        )
    }
    store = CampaignDiscoveryStore(db_path=db_path, fetcher=_make_fetcher(pages))
    assert store.settings()["enabled"] is False
    assert store.is_due() is False

    store.configure({"enabled": True, "interval_hours": 8})
    assert store.is_due() is True

    run = store.run_once(trigger="scheduled", force=False)
    assert run["status"] == "blocked"
    assert run["retry_after_seconds"] == 120

    # Re-open store from disk to verify persisted next_due_at / backoff
    reopened = CampaignDiscoveryStore(db_path=db_path, fetcher=_make_fetcher(pages))
    status = reopened.status()
    assert status["enabled"] is True
    assert status["run_in_progress"] is False
    assert status["next_due_at"] is not None
    assert reopened.is_due() is False
    future = datetime.now(timezone.utc) + timedelta(hours=9)
    assert reopened.is_due(now=future) is True
