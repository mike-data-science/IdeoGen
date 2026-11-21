"""Linux write confinement for closed replay adapters. Unsupported hosts fail closed."""
import ctypes
import errno
import os
import platform


def confine(work):
    if platform.system()!='Linux' or platform.machine() not in {'x86_64','aarch64'}:
        raise RuntimeError('Landlock/seccomp replay isolation unavailable on this host')
    libc=ctypes.CDLL(None,use_errno=True)
    abi=libc.syscall(444,0,0,1)
    if abi<3:raise RuntimeError('Landlock ABI >=3 is required; execution refused')
    writes=2|16|32|64|128|256|512|1024|2048|4096|8192|16384
    class Ruleset(ctypes.Structure):_fields_=[('handled_access_fs',ctypes.c_uint64)]
    class PathRule(ctypes.Structure):
        _pack_=1
        _fields_=[('allowed_access',ctypes.c_uint64),('parent_fd',ctypes.c_int)]
    rules=Ruleset(writes);fd=libc.syscall(444,ctypes.byref(rules),ctypes.sizeof(rules),0)
    if fd<0:raise OSError(ctypes.get_errno(),'Landlock ruleset refused')
    parent=os.open(work,os.O_PATH|os.O_CLOEXEC)
    try:
        rule=PathRule(writes,parent)
        if libc.syscall(445,fd,1,ctypes.byref(rule),0)<0:raise OSError(ctypes.get_errno(),'Landlock path rule refused')
        if libc.prctl(38,1,0,0,0)<0 or libc.syscall(446,fd,0)<0:raise OSError(ctypes.get_errno(),'Landlock enforcement refused')
    finally:os.close(parent);os.close(fd)
    try:sec=ctypes.CDLL('libseccomp.so.2',use_errno=True)
    except OSError as e:raise RuntimeError('seccomp unavailable; replay refused') from e
    sec.seccomp_init.argtypes=[ctypes.c_uint32];sec.seccomp_init.restype=ctypes.c_void_p
    sec.seccomp_syscall_resolve_name.argtypes=[ctypes.c_char_p];sec.seccomp_syscall_resolve_name.restype=ctypes.c_int
    sec.seccomp_rule_add.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint]
    sec.seccomp_load.argtypes=[ctypes.c_void_p];sec.seccomp_release.argtypes=[ctypes.c_void_p]
    context=sec.seccomp_init(0x7fff0000)
    if not context:raise RuntimeError('seccomp initialization refused')
    try:
        for name in ['socket','socketpair','connect','bind','listen','accept','accept4','execve','execveat','fork','vfork','clone','clone3','ptrace','mount','umount2','io_uring_setup']:
            call=sec.seccomp_syscall_resolve_name(name.encode())
            if call>=0 and sec.seccomp_rule_add(context,0x00050000|errno.EPERM,call,0)<0:
                raise RuntimeError('seccomp syscall rule refused: '+name)
        if sec.seccomp_load(context)<0:raise RuntimeError('seccomp enforcement refused')
    finally:sec.seccomp_release(context)
    return {'filesystem':'Landlock ABI '+str(abi),'network':'DENIED_BY_SECCOMP','subprocess':'DENIED_BY_SECCOMP','write_root':str(work)}
