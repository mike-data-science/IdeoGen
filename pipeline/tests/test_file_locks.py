import os
import subprocess
import sys
from pathlib import Path

import pytest

from ideogen_pipeline.file_locks import acquire_file_lock, release_file_lock


_CHECK_FROM_CHILD = """
import sys
from pathlib import Path
from ideogen_pipeline.file_locks import acquire_file_lock

file, parent_mode = Path(sys.argv[1]), sys.argv[2]
assert file.read_bytes() == b'ledger data'
with file.open('rb') as stream:
    if parent_mode != 'exclusive':
        acquire_file_lock(stream, shared=True, blocking=False)
    else:
        try:
            acquire_file_lock(stream, shared=True, blocking=False)
        except BlockingIOError:
            pass
        else:
            raise AssertionError('exclusive writer did not exclude readers that request a lock')

with file.open('a+') as stream:
    try:
        acquire_file_lock(stream, blocking=False)
    except BlockingIOError:
        assert parent_mode != 'released'
    else:
        assert parent_mode == 'released'
        stream.write(' plus append')
"""


@pytest.mark.parametrize("mode", ["shared", "exclusive"])
def test_file_lock_coordinates_processes_without_blocking_ordinary_reads(tmp_path, mode):
    path = tmp_path / "records.jsonl"
    path.write_bytes(b"ledger data")
    pipeline = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(pipeline), env.get("PYTHONPATH"))))

    def child(parent_mode):
        result = subprocess.run([sys.executable, "-c", _CHECK_FROM_CHILD, str(path), parent_mode],
                                env=env, capture_output=True, text=True, timeout=45)
        assert result.returncode == 0, result.stderr

    # A read lock must also work with the read-only streams used for backups.
    with path.open("rb" if mode == "shared" else "a+b") as stream:
        stream.seek(3)
        acquire_file_lock(stream, shared=mode == "shared")
        assert stream.tell() == 3
        child(mode)
        release_file_lock(stream)
        assert stream.tell() == 3
        child("released")
    assert path.read_bytes() == b"ledger data plus append"


@pytest.mark.skipif(os.name != "nt", reason="Compatibility with older Windows clip editors")
def test_clip_edit_lock_interoperates_with_legacy_windows_byte_lock(tmp_path):
    import msvcrt

    path = tmp_path / ".clip_edits.lock"
    path.write_bytes(b"0")
    with path.open("r+b") as legacy, path.open("r+b") as current:
        msvcrt.locking(legacy.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            with pytest.raises(BlockingIOError):
                acquire_file_lock(current, blocking=False, first_byte=True)
        finally:
            legacy.seek(0)
            msvcrt.locking(legacy.fileno(), msvcrt.LK_UNLCK, 1)
        acquire_file_lock(current, blocking=False, first_byte=True)
    with path.open("r+b") as reopened:
        acquire_file_lock(reopened, blocking=False, first_byte=True)
