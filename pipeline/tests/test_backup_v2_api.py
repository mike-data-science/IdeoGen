"""Backup endpoint compatibility, approval and active-run safety without subprocesses."""
import json
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from test_backup_v2 import prepared
from test_portability_v1 import workspace
from ideogen_pipeline.dataset_factory import backup_v2 as b

@pytest.fixture
def api(prepared,monkeypatch):
    from backend import dataset_api
    service,path,_=prepared
    monkeypatch.setattr(b,'BackupService',lambda:service)
    launches=[]
    monkeypatch.setattr(service,'launch',lambda run,**kw:launches.append((run['backup_id'],kw)))
    app=FastAPI();app.include_router(dataset_api.router)
    return TestClient(app),service,path,launches


def test_no_body_legacy_action_prepares_without_upload_or_collection_writes(api):
    client,service,_,launches=api;before=(service.home/'db.sqlite3').read_bytes()
    response=client.post('/api/dataset/backup')
    assert response.status_code==202,response.text
    assert launches==[(response.json()['backup_id'],{})]
    assert (service.home/'db.sqlite3').read_bytes()==before
    assert client.get('/api/dataset/backup/status').json()['phase']=='running'


def test_upload_requires_prepared_valid_plan(api):
    client,service,path,launches=api
    assert client.post('/api/dataset/backup',json={'action':'upload'}).status_code==400
    run=service.new('local',path)
    assert client.post('/api/dataset/backup',json={'action':'upload','backup_id':run['backup_id']}).status_code==400
    service.work(run['backup_id'])
    response=client.post('/api/dataset/backup',json={'action':'upload','backup_id':run['backup_id']})
    assert response.status_code==202,response.text
    assert launches==[(run['backup_id'],{'upload':True})]
    assert client.post('/api/dataset/backup',json={'action':'upload','backup_id':run['backup_id']}).status_code==400


def test_operator_opt_in_and_restore_gate(api,monkeypatch):
    client,_,_,launches=api
    assert client.post('/api/dataset/backup/verify').status_code==409
    monkeypatch.setenv('IDEOGEN_DATASET_ALLOW_UI_BACKUP','0')
    assert client.post('/api/dataset/backup').status_code==403
    assert client.post('/api/dataset/backup/verify').status_code==403
    assert not launches


def test_connection_projection_does_not_return_credentials(api,monkeypatch):
    client,_,_,_=api
    monkeypatch.setenv('AZURE_STORAGE_CONNECTION_STRING','AccountKey=secret')
    response=client.get('/api/dataset/backup/connection')
    assert response.status_code==200 and response.json()['status']=='NOT_CONFIGURED'
    assert 'secret' not in response.text and 'AccountKey' not in response.text


def test_verify_restore_keeps_original_destination_binding(api):
    client,service,path,launches=api
    source=service.new('local',path)
    service.save(source,status='VERIFIED',manifest_path=str(path),azure_account_ref='a'*12,container_ref='original-container')
    response=client.post('/api/dataset/backup/verify')
    assert response.status_code==202,response.text
    run=service.load(response.json()['backup_id'])
    assert run['azure_account_ref']=='a'*12 and run['container_ref']=='original-container'
    assert launches[-1]==(run['backup_id'],{'verify_only':True})
