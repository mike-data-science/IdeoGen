"""Campaign discovery API and opt-in VM scheduler; independent of media jobs."""
from __future__ import annotations

import os
import json
import threading
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix='/api/campaign-discovery', tags=['campaign-discovery'])


class DiscoveryRuntime:
    def __init__(self, store, *, automatic=False):
        self.store = store
        self.automatic = automatic
        self._stop = threading.Event()
        self._run_lock = threading.Lock()
        self._scheduler = None
        self._error = None

    def status(self):
        current=self.store.status()
        fetcher=getattr(self.store,'_fetcher',None)
        session=fetcher.status() if hasattr(fetcher,'status') else {'mode':'public','state':'not_configured'}
        return {**current, 'running':self._run_lock.locked(),
                'session':session,
                'run_in_progress':self._run_lock.locked() or bool(current.get('run_in_progress')),
                'worker_running':bool(self._scheduler and self._scheduler.is_alive()),
                'automatic_worker_enabled':self.automatic, 'runtime_error':self._error}

    def start_run(self,trigger='manual'):
        if not self._run_lock.acquire(blocking=False):
            return False
        def work():
            try:
                self._error = None
                self.store.run_once(trigger=trigger,force=trigger=='manual')
            except Exception as exc:
                self._error = f'{type(exc).__name__}: collection failed; inspect the last run.'
            finally:
                self._run_lock.release()
        try:
            threading.Thread(target=work, name='campaign-discovery-run', daemon=True).start()
        except Exception:
            self._run_lock.release()
            raise
        return True

    def start(self):
        if not self.automatic or (self._scheduler and self._scheduler.is_alive()):
            return
        self._stop.clear()
        def loop():
            while not self._stop.is_set():
                try:
                    settings = self.store.settings()
                    if settings.get('enabled') and self.store.is_due():
                        self.start_run('scheduled')
                except Exception:
                    self._error = 'Scheduler could not read collection state.'
                self._stop.wait(60)
        self._scheduler = threading.Thread(target=loop, name='campaign-discovery-scheduler', daemon=True)
        self._scheduler.start()

    def stop(self):
        self._stop.set()


_runtimes = {}
_runtimes_lock = threading.Lock()


def get_runtime():
    directory = Path(os.environ.get('IDEOGEN_HOME') or Path.home()/'.ideogen').resolve()
    with _runtimes_lock:
        if directory not in _runtimes:
            from ideogen_pipeline.campaigns.discovery import CampaignDiscoveryStore
            from ideogen_pipeline.campaigns.session import SavedSessionFetcher
            fetcher=SavedSessionFetcher(required=bool(os.environ.get('IDEOGEN_CAMPAIGN_SESSION_FILE')))
            store=CampaignDiscoveryStore(directory/'campaign_discovery.sqlite3',fetcher=fetcher)
            store.recover_interrupted_runs()
            _runtimes[directory] = DiscoveryRuntime(store,
                automatic=os.environ.get('IDEOGEN_ENABLE_CAMPAIGN_WORKER') == '1')
        return _runtimes[directory]


@router.on_event('startup')
def start_worker():
    get_runtime().start()


@router.on_event('shutdown')
def stop_workers():
    with _runtimes_lock:
        for runtime in _runtimes.values():
            runtime.stop()


@router.get('/status')
def status():
    return get_runtime().status()


@router.get('/settings')
def settings():
    runtime=get_runtime()
    return {**runtime.store.settings(),'worker_running':runtime.status()['worker_running']}


@router.put('/settings')
def configure(body: dict):
    try:
        return get_runtime().store.configure(body)
    except (TypeError,ValueError) as exc:
        raise HTTPException(400,str(exc)) from exc


@router.get('/campaigns')
def campaigns():
    result=get_runtime().store.list_campaigns()
    result=result if isinstance(result,dict) else {'items':result}
    return {**result,'items':[{**item,'id':item.get('id') or item.get('campaign_id'),
        'observed_details':json.loads(item.get('details_json') or '{}'),
        'rules_text':item.get('rules_text') or item.get('verified_rules_text'),
        'last_checked':item.get('last_checked') or item.get('last_checked_at')} for item in result.get('items',[])]}


@router.get('/campaigns/{campaign_id}/history')
def history(campaign_id: str):
    result=get_runtime().store.history(campaign_id)
    result=result if isinstance(result,dict) else {'items':result}
    return {**result,'items':[{**item,'rules_text':item.get('rules_text') or item.get('raw_quote'),
        'extracted_at':item.get('extracted_at') or item.get('observed_at')} for item in result.get('items',[])]}


@router.post('/run',status_code=202)
def run():
    if not get_runtime().start_run():
        raise HTTPException(409,'Campaign discovery is already running.')
    return {'ok':True,'status':'started'}
