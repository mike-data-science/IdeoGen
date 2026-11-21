"""Existing Dataset ArtifactRefs plus a portable content-addressed local object cache."""
from __future__ import annotations
import json
import os
from pathlib import Path
import tempfile
from ...dataset_factory.registry import artifact_ref, sha256_file
from ...dataset_factory.contracts import ArtifactRef

class Assets:
    def __init__(self, registry):
        self.registry=registry
        self.root=registry.root/'objects'
        self.root.mkdir(parents=True,exist_ok=True)

    def put(self, path, kind):
        from .integrity import artifact_lock,check_artifact,install_verified
        path=Path(path).resolve(strict=True)
        ref=artifact_ref(path,kind)
        if path.stat().st_size==0:raise ValueError('Cannot register empty artifact')
        final=self.root/ref.sha256[:2]/ref.sha256
        with artifact_lock(self.root,ref.sha256):
            if check_artifact(ref.to_dict(),final)['status']!='VALID':
                install_verified(path,final,ref.to_dict())
            self.registry.register_local_asset(ref,final)
        return ref.to_dict()

    def json(self, value, kind):
        from .integrity import atomic_json
        fd,name=tempfile.mkstemp(suffix='.json',dir=self.root)
        os.close(fd);path=Path(name)
        try:
            atomic_json(path,value)
            return self.put(path,kind)
        finally:path.unlink(missing_ok=True)

    def integrity(self, ref, *, structured=True):
        from .integrity import check_artifact
        parsed=ArtifactRef.from_dict(ref)
        return check_artifact(ref,self.root/parsed.sha256[:2]/parsed.sha256,structured=structured)

    def recover(self, ref, candidates, *, method):
        """Restore exactly the registered hash, never substitute guessed/new evidence."""
        from .integrity import artifact_lock,check_artifact,install_verified,atomic_json
        from datetime import datetime,timezone
        parsed=ArtifactRef.from_dict(ref);target=self.root/parsed.sha256[:2]/parsed.sha256
        with artifact_lock(self.root,parsed.sha256):
            failure=check_artifact(ref,target,structured=True)
            directory=self.root.parent/'integrity_repairs'
            journal=directory/(parsed.sha256+'.json')
            if failure['status']=='VALID':
                self.registry.register_local_asset(parsed,target)
                if journal.is_file():
                    receipt=json.loads(journal.read_text())
                    if receipt.get('status')=='PREPARED':
                        receipt['status']='COMPLETED';atomic_json(journal,receipt)
                return None
            for candidate in candidates:
                if check_artifact(ref,candidate,structured=True)['status']!='VALID':continue
                receipt={'schema_version':'artifact_repair_v1','old_artifact_hash':parsed.sha256,
                    'new_artifact_hash':parsed.sha256,'failure':failure['status'],'method':method,
                    'status':'PREPARED','timestamp':datetime.now(timezone.utc).isoformat()}
                atomic_json(journal,receipt)
                quarantine=install_verified(candidate,target,ref,structured=True)
                self.registry.register_local_asset(parsed,target)
                receipt.update(status='COMPLETED',quarantine=quarantine)
                atomic_json(journal,receipt)
                return receipt
        return None

    def path(self, ref):
        return self.registry.resolve_local_asset(ArtifactRef.from_dict(ref))

    def read(self, ref):
        return json.loads(self.path(ref).read_text())

    def inventory(self):
        """Content hash inventory, independent of VM-local cache locators."""
        return [{'sha256':p.name,'bytes':p.stat().st_size,'relative_path':str(p.relative_to(self.registry.root))}
                for p in sorted(self.root.glob('*/*')) if p.is_file() and len(p.name)==64 and p.parent.name==p.name[:2]]
