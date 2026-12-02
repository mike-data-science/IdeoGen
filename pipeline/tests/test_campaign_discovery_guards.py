from concurrent.futures import ThreadPoolExecutor
import threading
import json

import pytest

from ideogen_pipeline.campaigns.discovery import CampaignDiscoveryStore, FetchResult
from test_campaign_discovery import DISCOVER_URL, CAMP_A, _make_fetcher


def pages():
    return {DISCOVER_URL:FetchResult(DISCOVER_URL,200,f'<a href="{CAMP_A}">Campaign</a>'),
            CAMP_A:FetchResult(CAMP_A,200,'<h1>Source</h1><h2>Requirements</h2><p>Keep the attribution.</p>')}


@pytest.mark.parametrize('status',[403,429,500])
def test_inaccessible_robots_never_falls_back_to_permission(tmp_path,status):
    calls=[]
    def fetch(url):
        calls.append(url)
        return FetchResult(url,status,headers={'Retry-After':'120'})
    store=CampaignDiscoveryStore(tmp_path/'state.db',fetch)
    result=store.run_once()
    assert result['status']=='blocked'
    assert calls==['https://contentrewards.com/robots.txt']
    assert store.run_once(force=True)['reason']=='source_backoff'
    assert len(calls)==1


def test_new_and_stale_campaigns_rotate_through_bounded_detail_budget(tmp_path):
    urls=[f'https://contentrewards.com/c/campaigns/case-{i}' for i in range(25)]
    data={DISCOVER_URL:FetchResult(DISCOVER_URL,200,''.join(f'<a href="{url}">Campaign</a>' for url in urls))}
    data.update({url:FetchResult(url,200,f'<h1>Campaign {i}</h1><h2>Requirements</h2><p>Attribution required.</p>') for i,url in enumerate(urls)})
    store=CampaignDiscoveryStore(tmp_path/'state.db',_make_fetcher(data))
    assert store.run_once()['details_fetched']==20
    assert store.list_campaigns()['total']==25
    assert len([c for c in store.list_campaigns()['items'] if c['rules_status']=='pending'])==5
    assert store.run_once()['details_fetched']==20
    assert store.list_campaigns()['total']==25


def test_old_and_current_urls_are_one_durable_campaign(tmp_path):
    data=pages()
    old=CAMP_A.replace('/c/campaigns/','/discover/')
    data[old]=FetchResult(old,200,data[CAMP_A].body)
    data[DISCOVER_URL]=FetchResult(DISCOVER_URL,200,f'<a href="{old}">Old</a><a href="{CAMP_A}">Current</a>')
    store=CampaignDiscoveryStore(tmp_path/'state.db',_make_fetcher(data))
    assert store.run_once()['details_fetched']==1
    assert store.list_campaigns()['total']==1
    data[DISCOVER_URL]=FetchResult(DISCOVER_URL,200,f'<a href="{CAMP_A}">Current</a>')
    assert store.run_once()['rules_revisions_added']==0
    assert store.list_campaigns()['total']==1


def test_direct_campaign_source_is_collected_without_discovery_links(tmp_path):
    store=CampaignDiscoveryStore(tmp_path/'state.db',_make_fetcher(pages()))
    store.configure({'sources':[CAMP_A]})
    assert store.run_once()['campaigns_new']==1


def test_exception_schedules_retry_and_releases_both_run_states(tmp_path):
    def fail(url): raise RuntimeError('synthetic network exception')
    store=CampaignDiscoveryStore(tmp_path/'state.db',fail)
    store.configure({'enabled':True})
    with pytest.raises(RuntimeError):store.run_once()
    status=store.status()
    assert not status['run_in_progress'] and not status['is_due']
    assert status['last_run']['status']=='error'


def test_explicit_gate_outside_heading_cannot_certify_public_summary_as_rules(tmp_path):
    data=pages()
    data[CAMP_A]=FetchResult(CAMP_A,200,'<h1>Source</h1><h2>Requirements</h2><p>Public teaser.</p><h2>Access</h2><p>Visible once you join</p>')
    store=CampaignDiscoveryStore(tmp_path/'state.db',_make_fetcher(data))
    store.run_once()
    assert store.list_campaigns()['items'][0]['rules_status']=='access_required'
    assert store.history(store.list_campaigns()['items'][0]['campaign_id'])['items']==[]


def test_persisted_claim_prevents_second_store_instance_from_overlapping(tmp_path):
    entered,release=threading.Event(),threading.Event()
    fetcher=_make_fetcher(pages())
    def fetch(url):
        if url==DISCOVER_URL:
            entered.set();release.wait(3)
        return fetcher(url)
    first=CampaignDiscoveryStore(tmp_path/'state.db',fetch)
    second=CampaignDiscoveryStore(tmp_path/'state.db',fetch)
    with ThreadPoolExecutor(max_workers=1) as pool:
        running=pool.submit(first.run_once)
        try:
            assert entered.wait(1)
            assert second.run_once()['reason']=='run_in_progress'
        finally: release.set()
        assert running.result(timeout=3)['status']=='ok'


def test_startup_recovery_marks_interruption_and_keeps_rules(tmp_path):
    store=CampaignDiscoveryStore(tmp_path/'state.db',_make_fetcher(pages()))
    store.run_once()
    before=store.list_campaigns()
    with store._connect() as conn:
        conn.execute("UPDATE runs SET status='running'")
        conn.execute('UPDATE settings SET run_in_progress=1')
    reopened=CampaignDiscoveryStore(tmp_path/'state.db',_make_fetcher(pages()))
    reopened.recover_interrupted_runs()
    assert reopened.status()['last_run']['status']=='interrupted'
    assert not reopened.status()['run_in_progress']
    assert reopened.list_campaigns()==before


def test_dynamic_listing_without_links_is_partial_not_empty_success(tmp_path):
    store=CampaignDiscoveryStore(tmp_path/'state.db',_make_fetcher({DISCOVER_URL:FetchResult(DISCOVER_URL,200,'<html>Loading campaigns...</html>')}))
    result=store.run_once()
    assert result['status']=='partial' and result['links_discovered']==0
    assert 'accessible HTML' in result['error']


def test_page_sections_preserve_observed_budget_without_collecting_script_tokens(tmp_path):
    data=pages()
    data[CAMP_A]=FetchResult(CAMP_A,200,'<p>Account navigation</p><h1>Campaign</h1><p>Public description.</p><script>SECRET_COOKIE_TOKEN</script><h2>Budget</h2><p>$500 remaining.</p><h2>Requirements</h2><p>Include attribution.</p>',access_mode='saved_session')
    store=CampaignDiscoveryStore(tmp_path/'state.db',_make_fetcher(data))
    store.run_once()
    item=store.list_campaigns()['items'][0]
    detail=json.loads(item['details_json'])
    assert detail['sections']['budget']=='$500 remaining.'
    assert item['summary']=='Public description.'
    assert item['last_access_mode']=='saved_session'
    assert 'SECRET_COOKIE_TOKEN' not in item['details_json']
    assert 'Account navigation' not in item['details_json']
