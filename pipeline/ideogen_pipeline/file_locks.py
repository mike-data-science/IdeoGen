"""Advisory locks that live for the lifetime of a regular open file handle."""

from __future__ import annotations

import os
from typing import IO

if os.name == "nt":
    import ctypes
    import errno
    import msvcrt
    from ctypes import wintypes

    class _Overlapped(ctypes.Structure):
        _fields_ = [
            ("internal", ctypes.c_size_t),
            ("internal_high", ctypes.c_size_t),
            ("offset", wintypes.DWORD),
            ("offset_high", wintypes.DWORD),
            ("event", wintypes.HANDLE),
        ]

    _kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    _lock_file = _kernel.LockFileEx
    _lock_file.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                           wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(_Overlapped)]
    _lock_file.restype = wintypes.BOOL
    _unlock_file = _kernel.UnlockFileEx
    _unlock_file.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                             wintypes.DWORD, ctypes.POINTER(_Overlapped)]
    _unlock_file.restype = wintypes.BOOL

    _FAIL_IMMEDIATELY = 0x1
    _EXCLUSIVE_LOCK = 0x2
    _LOCK_VIOLATION = 33

    # Windows enforces byte locks on I/O. A byte beyond the data lets
    # existing readers continue to read a ledger while writers coordinate.
    _ADVISORY_OFFSET = 1 << 62

    def _region(first_byte: bool) -> _Overlapped:
        offset = 0 if first_byte else _ADVISORY_OFFSET
        return _Overlapped(offset=offset & 0xFFFFFFFF, offset_high=offset >> 32)
else:
    import fcntl


def acquire_file_lock(stream: IO, *, shared: bool = False, blocking: bool = True,
                      first_byte: bool = False) -> None:
    """Lock until release or close. Nonblocking contention raises BlockingIOError.

    first_byte retains compatibility with older Windows clip-edit lockfiles.
    """
    if os.name == "nt":
        region = _region(first_byte)
        flags = (0 if shared else _EXCLUSIVE_LOCK) | (0 if blocking else _FAIL_IMMEDIATELY)
        if not _lock_file(msvcrt.get_osfhandle(stream.fileno()), flags, 0, 1, 0, ctypes.byref(region)):
            error = ctypes.get_last_error()
            if not blocking and error == _LOCK_VIOLATION:
                raise BlockingIOError(errno.EAGAIN, "File lock is already held")
            raise ctypes.WinError(error)
    else:
        mode = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
        fcntl.flock(stream, mode | (0 if blocking else fcntl.LOCK_NB))


def release_file_lock(stream: IO, *, first_byte: bool = False) -> None:
    """Release the same region acquired on this open file handle."""
    if os.name == "nt":
        region = _region(first_byte)
        if not _unlock_file(msvcrt.get_osfhandle(stream.fileno()), 0, 1, 0, ctypes.byref(region)):
            raise ctypes.WinError(ctypes.get_last_error())
    else:
        fcntl.flock(stream, fcntl.LOCK_UN)
