from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import pytest
from backend.clip_render_jobs import ClipRenderJobs


def test_global_limit_is_atomic_across_different_projects():
    jobs=ClipRenderJobs(max_active=2); gate=Barrier(8)
    def claim(index):
        gate.wait()
        return jobs.claim_lease(f'project-{index}')
    with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(claim,range(8)))
    assert sum(result.accepted for result in results)==2
    assert sum(result.reason=='capacity' for result in results)==6


def test_stale_worker_cleanup_cannot_release_new_render_lease():
    jobs=ClipRenderJobs()
    first=jobs.claim_lease('a')
    assert jobs.claim_lease('a').reason=='project_busy'
    assert jobs.claim_lease('b').reason=='capacity'
    jobs.release('a',first.token)
    second=jobs.claim_lease('a')
    jobs.release('a',first.token)
    assert jobs.claim_lease('b').reason=='capacity'
    jobs.release('a',second.token)
    assert jobs.claim_lease('b').accepted


@pytest.mark.parametrize('value',[0,5,True,'2',None])
def test_invalid_limits_are_rejected(value):
    with pytest.raises(ValueError): ClipRenderJobs(value)


@pytest.mark.parametrize('value',['0','-1','garbage','10000','1.5'])
def test_bad_environment_uses_conservative_default(monkeypatch,value):
    monkeypatch.setenv('IDEOGEN_MAX_CONCURRENT_CLIP_RENDERS',value)
    assert ClipRenderJobs.from_environment().max_active==1


def test_configured_capacity_and_release_of_unknown_owner(monkeypatch):
    monkeypatch.setenv('IDEOGEN_MAX_CONCURRENT_CLIP_RENDERS','3')
    jobs=ClipRenderJobs.from_environment()
    assert jobs.max_active==3
    leases=[jobs.claim_lease(str(index)) for index in range(3)]
    jobs.release('0','not-the-owner')
    assert not jobs.claim('fourth')
    jobs.release('0',leases[0].token)
    assert jobs.claim('fourth')
