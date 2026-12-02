"""Isolated FastAPI/router tests: no full backend, network or media stack."""
import threading

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import campaign_discovery_api as api


class Store:
    def __init__(self):
        self.started=threading.Event()
        self.finish=threading.Event()
        self.value={'enabled':False,'interval_hours':8,'sources':['https://contentrewards.com/c/discover']}
        self.calls=[]

    def settings(self): return dict(self.value)
    def status(self): return {'next_due':None,'last_run':None}
    def configure(self,body):
        if body.get('invalid'): raise ValueError('Invalid settings')
        self.value.update(body)
        return self.settings()
    def list_campaigns(self): return [{'id':'one','rules_status':'access_required'}]
    def history(self,cid): return []
    def is_due(self): return True
    def run_once(self,**kwargs):
        self.calls.append(kwargs)
        self.started.set()
        self.finish.wait(3)


def test_api_uses_background_job_and_rejects_overlapping_refresh(monkeypatch):
    store=Store()
    runtime=api.DiscoveryRuntime(store)
    monkeypatch.setattr(api,'get_runtime',lambda:runtime)
    app=FastAPI(); app.include_router(api.router)
    with TestClient(app) as client:
        status=client.get('/api/campaign-discovery/status').json()
        assert status['worker_running'] is False
        assert client.get('/api/campaign-discovery/campaigns').json()['items'][0]['rules_status']=='access_required'
        assert client.post('/api/campaign-discovery/run').status_code==202
        assert store.started.wait(1)
        assert client.post('/api/campaign-discovery/run').status_code==409
        assert client.get('/api/campaign-discovery/status').json()['running'] is True
        assert client.put('/api/campaign-discovery/settings',json={'invalid':True}).status_code==400
        assert client.put('/api/campaign-discovery/settings',json={'enabled':True}).json()['enabled'] is True
        # Saving the preference alone never launches an automatic laptop worker.
        assert client.get('/api/campaign-discovery/status').json()['worker_running'] is False
        store.finish.set()


def test_failed_collection_releases_the_run_claim():
    store=Store()
    finished=threading.Event()
    def fail(**kwargs):
        finished.set()
        raise RuntimeError('simulated failure')
    store.run_once=fail
    runtime=api.DiscoveryRuntime(store)
    assert runtime.start_run()
    assert finished.wait(1)
    # Synchronize on the actual worker lock instead of a timed sleep.
    assert runtime._run_lock.acquire(timeout=1)
    runtime._run_lock.release()
    assert not runtime.status()['running']
    assert runtime.status()['runtime_error']


def test_vm_scheduler_runs_due_checks_without_forcing_backoff_bypass():
    store=Store()
    store.value['enabled']=True
    runtime=api.DiscoveryRuntime(store,automatic=True)
    try:
        runtime.start()
        assert store.started.wait(1)
        assert runtime.status()['worker_running']
        assert store.calls==[{'trigger':'scheduled','force':False}]
    finally:
        runtime.stop()
        store.finish.set()


def test_real_store_payload_is_projected_for_campaign_page(tmp_path,monkeypatch):
    from ideogen_pipeline.campaigns.discovery import CampaignDiscoveryStore,FetchResult
    listing='https://contentrewards.com/c/discover'
    detail='https://contentrewards.com/c/campaigns/fixture-campaign'
    def fetch(url):
        if url.endswith('robots.txt'):return FetchResult(url,404)
        return FetchResult(url,200,f'<a href="{detail}">Campaign</a>' if url==listing else '<h1>Campaign fixture</h1><h2>Requirements</h2><p>Include attribution.</p>')
    store=CampaignDiscoveryStore(tmp_path/'campaigns.db',fetch)
    store.run_once()
    runtime=api.DiscoveryRuntime(store)
    monkeypatch.setattr(api,'get_runtime',lambda:runtime)
    app=FastAPI();app.include_router(api.router)
    with TestClient(app) as client:
        item=client.get('/api/campaign-discovery/campaigns').json()['items'][0]
        assert item['id']==item['campaign_id']
        assert item['rules_text']=='Include attribution.'
        revision=client.get(f"/api/campaign-discovery/campaigns/{item['id']}/history").json()['items'][0]
        assert revision['rules_text']=='Include attribution.'
        assert revision['extracted_at']==revision['observed_at']
