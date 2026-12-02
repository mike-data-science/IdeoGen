"""Optional private Playwright-cookie session for the read-only HTTP collector.

No passwords, account creation, campaign enrollment or authentication bypass.
Browser-only tokens are not translated into guessed authorization headers.
"""
from __future__ import annotations

from http.cookiejar import Cookie,CookieJar,DefaultCookiePolicy
from dataclasses import replace
import json
import math
import os
from pathlib import Path
import stat
import time
from urllib import parse,request

from .discovery import ALLOWED_HOSTS,FetchResult,_SafeRedirectHandler,default_fetcher,fetch_with_opener,validate_url

REPO_ROOT=Path(__file__).resolve().parents[3]


def session_path():
    explicit=os.environ.get('IDEOGEN_CAMPAIGN_SESSION_FILE')
    base=Path(os.environ.get('IDEOGEN_HOME') or Path.home()/'.ideogen')
    return Path(explicit) if explicit else base/'private'/'campaign-session.json'


def read_private_state(path):
    path=Path(path).resolve()
    if path.is_relative_to(REPO_ROOT):
        raise ValueError('Session state must be outside the repository')
    if path.stat().st_size>2_097_152:
        raise ValueError('Session state is too large')
    if os.name!='nt' and stat.S_IMODE(path.stat().st_mode)&0o077:
        raise ValueError('Session state needs owner-only permissions')
    value=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value,dict) or not isinstance(value.get('cookies'),list):
        raise ValueError('Invalid browser session state')
    return value


def cookie_jar_from_state(state,now=None):
    now=time.time() if now is None else now
    jar=CookieJar(DefaultCookiePolicy(strict_ns_domain=DefaultCookiePolicy.DomainStrict))
    accepted=expired=0
    for row in state['cookies']:
        if not isinstance(row,dict):raise ValueError('Invalid cookie entry')
        domain=row.get('domain','')
        if not isinstance(domain,str) or domain.lstrip('.').lower() not in ALLOWED_HOSTS:
            continue
        name,value=row.get('name'),row.get('value')
        path=row.get('path','/')
        expires=row.get('expires',-1)
        if not isinstance(name,str) or not name or not isinstance(value,str) or any(c in name+value for c in '\r\n'):
            raise ValueError('Invalid cookie fields')
        if not isinstance(path,str) or not path.startswith('/') or not isinstance(expires,(int,float)) or isinstance(expires,bool) or not math.isfinite(expires):
            raise ValueError('Invalid cookie scope')
        if expires>=0 and expires<=now:
            expired+=1;continue
        jar.set_cookie(Cookie(version=0,name=name,value=value,port=None,port_specified=False,
            domain=domain,domain_specified=domain.startswith('.'),domain_initial_dot=domain.startswith('.'),
            path=path,path_specified=True,secure=True,expires=int(expires) if expires>0 else None,
            discard=expires<=0,comment=None,comment_url=None,rest={'HttpOnly':bool(row.get('httpOnly'))},rfc2109=False))
        accepted+=1
    return jar,accepted,expired


class SavedSessionFetcher:
    def __init__(self,path=None,*,required=False):
        self.path=Path(path) if path is not None else session_path()
        self.required=required
        self._stamp=None
        self._opener=None
        self._state='not_configured'
        self._last_issue=None
        self._cookie_count=0

    def _load(self):
        try:
            info=self.path.stat()
            stamp=(info.st_mtime_ns,info.st_size)
        except FileNotFoundError:
            self._opener=None;self._stamp=None
            self._state='missing' if self.required else 'not_configured'
            return
        except OSError:
            self._state='invalid';self._opener=None;return
        if stamp==self._stamp and self._opener:
            # A loaded cookie jar still enforces cookie expiration at send time.
            active=[cookie for cookie in self._opener._campaign_cookie_jar if not cookie.is_expired()]
            if not active:self._state='expired';self._opener=None
            return
        try:
            state=read_private_state(self.path)
            jar,count,expired=cookie_jar_from_state(state)
            self._cookie_count=count
            if not count:
                self._state='expired' if expired else 'browser_storage_only'
                self._opener=None;return
            opener=request.build_opener(_SafeRedirectHandler(),request.HTTPCookieProcessor(jar))
            opener._campaign_cookie_jar=jar
            self._opener=opener;self._stamp=stamp
            self._state='available_unverified';self._last_issue=None
        except (OSError,ValueError,TypeError,KeyError):
            self._state='invalid';self._opener=None

    def status(self):
        self._load()
        return {'mode':'public' if self._state=='not_configured' else 'saved_session',
                'state':self._state,'cookie_count':self._cookie_count,
                'last_issue':self._last_issue,'account_access_verified':False,
                'browser_storage_supported':False}

    def __call__(self,url):
        validate_url(url)
        # robots.txt never depends on a logged-in account or session health.
        if parse.urlsplit(url).path=='/robots.txt':return default_fetcher(url)
        self._load()
        if self._state=='not_configured':return default_fetcher(url)
        if self._opener is None:
            return FetchResult(url,401,error='session_unavailable_reauthenticate')
        result=fetch_with_opener(url,self._opener)
        final_path=parse.urlsplit(result.final_url or url).path.casefold().split('/')
        if result.status_code==401 or any(part in {'login','signin','sign-in','auth'} for part in final_path):
            self._last_issue='reauth_required'
        elif result.status_code==403:
            self._last_issue='access_denied'
        return replace(result,access_mode='saved_session')
