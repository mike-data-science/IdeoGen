"""Hash-verified local artifacts and atomic, independent storage writes."""
from contextlib import contextmanager
from datetime import datetime, timezone
from ideogen_pipeline.file_locks import acquire_file_lock
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from ...dataset_factory.contracts import ArtifactRef
from ...dataset_factory.registry import sha256_file


def check_artifact(ref, path, *, structured=False):
    ref=ArtifactRef.from_dict(ref);path=Path(path)
    result={'schema_version':'artifact_integrity_v1','sha256':ref.sha256,'status':'UNKNOWN'}
    try:
        if not path.is_file():return {**result,'status':'MISSING'}
        size=path.stat().st_size
        if not size:return {**result,'status':'ZERO_BYTE','size':0}
        actual=sha256_file(path)
        if actual!=ref.sha256:return {**result,'status':'HASH_MISMATCH','actual_sha256':actual,'size':size}
        if structured:
            try:
                json.loads(path.read_bytes())
            except (ValueError,UnicodeError):return {**result,'status':'PARSE_FAILED','size':size}
        return {**result,'status':'VALID','size':size}
    except OSError as error:return {**result,'status':'UNKNOWN','error':type(error).__name__}


def fsync_directory(path):
    # Windows cannot open directories through the CRT. The file is flushed
    # before the atomic replacement on both platforms.
    if os.name == "nt":
        return
    fd=os.open(path,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)


def atomic_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    encoded=json.dumps(value,sort_keys=True,allow_nan=False,ensure_ascii=False).encode()
    json.loads(encoded)
    fd,name=tempfile.mkstemp(dir=path.parent,prefix='.'+path.name+'.',suffix='.tmp')
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(encoded);stream.flush();os.fsync(stream.fileno())
        os.replace(name,path);fsync_directory(path.parent)
    finally:Path(name).unlink(missing_ok=True)


@contextmanager
def artifact_lock(root,sha):
    directory=Path(root)/'.locks';directory.mkdir(exist_ok=True,parents=True)
    with (directory/sha).open('a') as stream:
        acquire_file_lock(stream)
        yield


def install_verified(source,target,ref,*,structured=False):
    """Caller holds the per-hash lock. Copy, never hard-link mutable inputs."""
    source,target=Path(source),Path(target)
    if check_artifact(ref,source,structured=structured)['status']!='VALID':raise ValueError('Unverified recovery input')
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=target.parent,prefix='.'+target.name+'.',suffix='.tmp')
    try:
        with os.fdopen(fd,'wb') as output,source.open('rb') as incoming:
            shutil.copyfileobj(incoming,output,4*1024*1024);output.flush();os.fsync(output.fileno())
        if check_artifact(ref,name,structured=structured)['status']!='VALID':raise ValueError('Artifact changed while copying')
        quarantine=None
        if target.exists():
            # Preserve the old inode without exposing a missing canonical object to readers.
            quarantine=target.parent.parent.parent/'quarantine'/target.name
            quarantine.mkdir(parents=True,exist_ok=True)
            backup=quarantine/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'.corrupt')
            shutil.copyfile(target,backup)
            with backup.open('rb') as stream:os.fsync(stream.fileno())
            fsync_directory(quarantine)
        os.replace(name,target);fsync_directory(target.parent)
        return str(backup) if quarantine else None
    finally:Path(name).unlink(missing_ok=True)
