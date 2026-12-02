from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import editorial_context_api as module


def client(tmp_path,monkeypatch):
    monkeypatch.setattr(module,'database',lambda:tmp_path/'notes.sqlite3')
    app=FastAPI(); app.include_router(module.router)
    return TestClient(app)


def test_note_roundtrip_is_creator_scoped_and_time_bounded(tmp_path,monkeypatch):
    api=client(tmp_path,monkeypatch)
    note={'text':'Alex hosts the weekly chess tournament','kind':'glossary','source_url':'manual:editor',
        'source_quote':'Alex hosts the weekly chess tournament','observed_at':100,'approved':True}
    assert api.post('/api/editorial-context/creators/alex/notes',json=note).status_code==200
    assert len(api.get('/api/editorial-context/creators/alex/notes').json()['notes'])==1
    assert api.get('/api/editorial-context/creators/other/notes').json()['notes']==[]
    query={'creator_id':'alex','transcript':'Alex talks about the chess tournament.','as_of':99}
    assert api.post('/api/editorial-context/assess',json=query).json()['notes']==[]
    query['as_of']=101
    result=api.post('/api/editorial-context/assess',json=query)
    assert result.status_code==200
    assert len(result.json()['notes'])==1
    assert result.json()['assessment']['fan_relevance']=='context_available'
    assert result.json()['provenance']['automatic_factual_banner'] is False
    note_id=api.get('/api/editorial-context/creators/alex/notes').json()['notes'][0]['id']
    assert api.post(f'/api/editorial-context/creators/other/notes/{note_id}/revoke').status_code==404
    assert api.post(f'/api/editorial-context/creators/alex/notes/{note_id}/revoke').status_code==200
    assert api.post('/api/editorial-context/assess',json=query).json()['notes']==[]
    assert len(api.get('/api/editorial-context/creators/alex/notes').json()['notes'])==1


def test_invalid_evidence_and_oversized_requests_rejected(tmp_path,monkeypatch):
    api=client(tmp_path,monkeypatch)
    note={'text':'Rumor','kind':'fact','source_url':'manual:editor','source_quote':'Rumor','observed_at':100,'approved':False}
    assert api.post('/api/editorial-context/creators/a/notes',json=note).status_code==422
    note['approved']=True;note['observed_at']=1e308
    assert api.post('/api/editorial-context/creators/a/notes',json=note).status_code==422
    assert api.post('/api/editorial-context/assess',json={'creator_id':'a','transcript':'x'*40001,'as_of':100}).status_code==422
    note['source_url']='https://example.com/context'
    note['approved']='yes'
    assert api.post('/api/editorial-context/creators/a/notes',json=note).status_code==422


def test_assessment_checks_scope_even_if_retrieval_supplies_wrong_note(tmp_path,monkeypatch):
    api=client(tmp_path,monkeypatch)
    note={'id':'injected','creator_id':'other','text':'Alex hosts chess tournaments.',
        'kind':'fact','source_url':'manual:editor','source_quote':'Alex hosts chess tournaments.',
        'observed_at':100,'expires_at':None,'approved':True}
    monkeypatch.setattr(module.editorial_context,'retrieve_context',lambda *args,**kwargs:[note])
    query={'creator_id':'alex','transcript':'Alex hosts chess tournaments.','as_of':200}
    result=api.post('/api/editorial-context/assess',json=query)
    assert result.status_code==200
    assert result.json()['assessment']['fan_relevance']=='unknown'
    note['creator_id']='alex';note['observed_at']=300
    assert api.post('/api/editorial-context/assess',json=query).json()['assessment']['fan_relevance']=='unknown'
