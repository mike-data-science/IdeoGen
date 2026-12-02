import json
import os
import time
from urllib.request import Request

import pytest

from ideogen_pipeline.campaigns import session
from ideogen_pipeline.campaigns.discovery import FetchResult


def cookie(**changes):
    return {'name':'site_session','value':'SECRET_TEST_VALUE','domain':'contentrewards.com','path':'/','expires':time.time()+3600,'httpOnly':True,'secure':True,**changes}


def write_state(tmp_path,cookies):
    path=tmp_path/'campaign-session.json'
    path.write_text(json.dumps({'cookies':cookies,'origins':[]}),encoding='utf-8')
    path.chmod(0o600)
    return path


def test_cookie_scope_and_expiration_never_send_account_tokens_to_other_hosts():
    jar,count,expired=session.cookie_jar_from_state({'cookies':[cookie(),cookie(name='bad',domain='.com'),cookie(name='old',expires=0)]})
    assert count==1 and expired==1
    allowed=Request('https://contentrewards.com/c/discover');jar.add_cookie_header(allowed)
    assert allowed.get_header('Cookie')=='site_session=SECRET_TEST_VALUE'
    for url in ('https://evil.example/','https://whop.com/','https://www.contentrewards.com/','http://contentrewards.com/'):
        req=Request(url);jar.add_cookie_header(req)
        assert req.get_header('Cookie') is None


def test_session_status_does_not_expose_cookie_values_or_file_contents(tmp_path):
    path=write_state(tmp_path,[cookie()])
    fetch=session.SavedSessionFetcher(path,required=True)
    status=fetch.status()
    assert status['state']=='available_unverified'
    assert status['account_access_verified'] is False
    assert 'SECRET_TEST_VALUE' not in json.dumps(status)
    assert str(path) not in json.dumps(status)


def test_expired_or_missing_configured_session_fails_closed_without_network(tmp_path,monkeypatch):
    def unexpected(*args):pytest.fail('Invalid configured session made a network request')
    monkeypatch.setattr(session,'default_fetcher',unexpected)
    path=write_state(tmp_path,[cookie(expires=time.time()-100)])
    fetch=session.SavedSessionFetcher(path,required=True)
    assert fetch.status()['state']=='expired'
    assert fetch('https://contentrewards.com/c/discover').status_code==401
    path.unlink()
    assert fetch.status()['state']=='missing'
    assert fetch('https://contentrewards.com/c/discover').status_code==401


def test_missing_optional_session_uses_public_reader(tmp_path,monkeypatch):
    called=[]
    monkeypatch.setattr(session,'default_fetcher',lambda url:called.append(url) or FetchResult(url,200,'public'))
    fetch=session.SavedSessionFetcher(tmp_path/'missing.json')
    assert fetch('https://contentrewards.com/c/discover').body=='public'
    assert len(called)==1
    with pytest.raises(ValueError):fetch('https://evil.example/')


def test_cookie_session_marks_login_redirect_as_needing_reauthentication(tmp_path,monkeypatch):
    path=write_state(tmp_path,[cookie()])
    monkeypatch.setattr(session,'fetch_with_opener',lambda url,opener:FetchResult(url,200,final_url='https://contentrewards.com/login'))
    fetch=session.SavedSessionFetcher(path)
    fetch('https://contentrewards.com/c/discover')
    assert fetch.status()['last_issue']=='reauth_required'
    # Replacing the captured state is picked up without rebuilding the runtime.
    path.write_text(path.read_text()+' ',encoding='utf-8')
    assert fetch.status()['last_issue'] is None


def test_session_under_repo_or_unsafe_permissions_is_rejected(tmp_path,monkeypatch):
    path=write_state(tmp_path,[cookie()])
    monkeypatch.setattr(session,'REPO_ROOT',tmp_path)
    assert session.SavedSessionFetcher(path).status()['state']=='invalid'
    if os.name!='nt':
        monkeypatch.setattr(session,'REPO_ROOT',tmp_path/'not-the-parent')
        path.chmod(0o644)
        assert session.SavedSessionFetcher(path).status()['state']=='invalid'


def test_browser_only_tokens_are_not_guessed_as_api_auth(tmp_path):
    path=write_state(tmp_path,[])
    fetch=session.SavedSessionFetcher(path)
    assert fetch.status()['state']=='browser_storage_only'
    assert fetch('https://contentrewards.com/c/discover').status_code==401
