"""Bounded process-local admission for manual clip renders on the VM."""
from dataclasses import dataclass
import os
import threading
import uuid


@dataclass(frozen=True)
class RenderClaim:
    accepted: bool
    reason: str
    token: str | None = None


class ClipRenderJobs:
    def __init__(self,max_active=1):
        if isinstance(max_active,bool) or not isinstance(max_active,int) or not 1<=max_active<=4:
            raise ValueError('max_active must be an integer from 1 to 4')
        self.max_active=max_active
        self._lock = threading.Lock()
        self._active: dict[str,str] = {}

    @classmethod
    def from_environment(cls):
        try:
            limit=int(os.environ.get('IDEOGEN_MAX_CONCURRENT_CLIP_RENDERS','1'))
            if not 1<=limit<=4: limit=1
        except ValueError:
            limit=1
        return cls(limit)

    def claim_lease(self,job_id):
        if not isinstance(job_id,str) or not job_id.strip() or len(job_id)>256:
            raise ValueError('A bounded, nonempty project identifier is required')
        with self._lock:
            if job_id in self._active:
                return RenderClaim(False,'project_busy')
            if len(self._active)>=self.max_active:
                return RenderClaim(False,'capacity')
            token=uuid.uuid4().hex
            self._active[job_id]=token
            return RenderClaim(True,'accepted',token)

    def claim(self, job_id: str) -> bool:
        return self.claim_lease(job_id).accepted

    def release(self, job_id: str, token: str | None = None) -> None:
        with self._lock:
            if token is None or self._active.get(job_id)==token:
                self._active.pop(job_id,None)
