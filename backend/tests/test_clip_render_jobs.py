"""No FastAPI/model imports: exercise actual concurrent project exclusion."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from backend.clip_render_jobs import ClipRenderJobs


def test_only_one_concurrent_render_can_claim_a_project():
    jobs = ClipRenderJobs(max_active=2)
    barrier = Barrier(8)
    def claim(_):
        barrier.wait()
        return jobs.claim('project-a')
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(claim, range(8))) == 1
    assert jobs.claim('project-b')
    jobs.release('project-a')
    assert jobs.claim('project-a')
    jobs.release('project-a')
    jobs.release('project-a')  # failure cleanup is idempotent
    assert jobs.claim('project-a')
