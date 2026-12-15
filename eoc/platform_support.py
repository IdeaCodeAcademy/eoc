"""Local OS boundaries shared by the package and the isolated release bootstrap."""

import ctypes
import importlib.util
import os
import platform
import sqlite3
import stat
import sys
from contextlib import contextmanager
from pathlib import Path, PureWindowsPath

WINDOWS = os.name == "nt"
NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
NONBLOCK = getattr(os, "O_NONBLOCK", 0)
BINARY = getattr(os, "O_BINARY", 0)


def redirected(path):
    """Reject junctions and other reparse points too, including on Python 3.11."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def windows_parts_ok(parts):
    for part in parts:
        if (not part or part in (".", "..") or part.endswith((" ", "."))
                or any(ch in '<>:"/\\|?*' or ord(ch) < 32 for ch in part)
                or PureWindowsPath(part).stem.upper().split(".")[0].rstrip() in {
                    "CON", "NUL", "PRN", "AUX", "CONIN$", "CONOUT$",
                    *(prefix + n for prefix in ("COM", "LPT") for n in "123456789¹²³")}):
            return False
    return True


def windows_local(path):
    """Check an absolute local-drive path and its parents before following it."""
    return (path.is_absolute() and len(path.drive) == 2 and path.drive[1] == ":"
            and windows_parts_ok(path.parts[1:])
            and not any(redirected(parent) for parent in (path, *path.parents)))


def git_program():
    """Use a system Git for Windows installation, never git.exe from the selected project."""
    if WINDOWS:
        for key in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
            if os.environ.get(key):
                exe = Path(os.environ[key]) / "Git/cmd/git.exe"
                if windows_local(exe) and exe.is_file():
                    return str(exe)
        raise FileNotFoundError("Git for Windows was not found under Program Files.")
    return "git"


def _windows_private(path):
    """Inspect the owner and each granted SID via Win32. Unknown ACL forms fail closed."""
    from ctypes import wintypes as wt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    api = ctypes.WinDLL("advapi32", use_last_error=True)
    ptr, out = ctypes.c_void_p, ctypes.byref
    pptr = ctypes.POINTER(ptr)
    dword = wt.DWORD
    pdword = ctypes.POINTER(dword)

    def bind(lib, name, result, *args):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = result, list(args)
        return fn

    current = bind(kernel, "GetCurrentProcess", wt.HANDLE)
    close = bind(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)
    token = bind(api, "OpenProcessToken", wt.BOOL, wt.HANDLE, dword, pptr)
    token_info = bind(api, "GetTokenInformation", wt.BOOL, wt.HANDLE, dword, ptr, dword, pdword)
    get_security = bind(api, "GetFileSecurityW", wt.BOOL, wt.LPCWSTR, dword, ptr, dword, pdword)
    owner_fn = bind(api, "GetSecurityDescriptorOwner", wt.BOOL, ptr, pptr, ptr)
    dacl_fn = bind(api, "GetSecurityDescriptorDacl", wt.BOOL, ptr, ptr, pptr, ptr)
    ace_fn = bind(api, "GetAce", wt.BOOL, ptr, dword, pptr)
    equal = bind(api, "EqualSid", wt.BOOL, ptr, ptr)
    known = bind(api, "IsWellKnownSid", wt.BOOL, ptr, ctypes.c_int)
    process_token, needed = ptr(), dword()
    if not token(current(), 8, out(process_token)):  # TOKEN_QUERY
        return False
    try:
        token_info(process_token, 1, None, 0, out(needed))  # TokenUser
        user = ctypes.create_string_buffer(needed.value)
        if not token_info(process_token, 1, user, len(user), out(needed)):
            return False
        sid = ptr.from_buffer(user).value
    finally:
        close(process_token)
    # OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION
    needed = dword()
    get_security(str(path), 5, None, 0, out(needed))
    if not 0 < needed.value <= 1024 * 1024:
        return False
    descriptor = ctypes.create_string_buffer(needed.value)
    if not get_security(str(path), 5, descriptor, len(descriptor), out(needed)):
        return False
    owner, acl, present, defaulted = ptr(), ptr(), wt.BOOL(), wt.BOOL()
    if not owner_fn(descriptor, out(owner), out(defaulted)) or not owner.value or not equal(owner, sid):
        return False
    if not dacl_fn(descriptor, out(present), out(acl), out(defaulted)) or not present.value or not acl.value:
        return False
    count = ctypes.c_ushort.from_address(acl.value + 4).value  # ACL.AceCount
    for index in range(count):
        ace = ptr()
        if not ace_fn(acl, index, out(ace)):
            return False
        kind = ctypes.c_ubyte.from_address(ace.value).value
        if kind == 1:  # ACCESS_DENIED_ACE
            continue
        if kind != 0:  # accept only the standard ACCESS_ALLOWED_ACE layout
            return False
        trustee = ace.value + 8  # ACCESS_ALLOWED_ACE.SidStart
        # LocalSystem, BuiltinAdministrators and the current account.
        if not (equal(trustee, sid) or known(trustee, 22) or known(trustee, 26)):
            return False
    return True


def private(path, info, mode=0o077, *, check_owner=True):
    """Use the original per-store POSIX mode policy or enforce an owner-only Windows DACL."""
    if WINDOWS:
        return windows_local(path) and path.resolve() == path and _windows_private(path)
    return (not check_owner or info.st_uid == os.getuid()) and not info.st_mode & mode


def open_read(path):
    """Reject redirected source paths and verify the opened file belongs to the checked path."""
    if not WINDOWS:
        return os.open(path, os.O_RDONLY | NOFOLLOW)
    if not windows_local(path) or path.resolve(strict=True) != path:
        raise OSError("Redirected source file.")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise OSError("Source must be a regular file.")
    fd = os.open(path, os.O_RDONLY | BINARY)
    try:
        after = os.fstat(fd)
        if not os.path.samestat(before, after) or not windows_local(path) or path.resolve(strict=True) != path:
            raise OSError("Source identity changed.")
        return fd
    except BaseException:
        os.close(fd)
        raise


@contextmanager
def windows_lock(root):
    """CREATE_NEW plus delete-on-close. Never unlock by deleting another process's file."""
    if not hasattr(os, "O_TEMPORARY") or not hasattr(os, "O_NOINHERIT"):
        raise OSError("Required Windows lock flags are unavailable.")
    path = root / ".eoc-lifecycle.lock"
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_TEMPORARY | os.O_NOINHERIT
    descriptor = os.open(path, flags, 0o600)
    try:
        yield
    finally:
        os.close(descriptor)


def detect():
    system = platform.system()
    arch = platform.machine().lower()
    wsl = system == "Linux" and "microsoft" in platform.release().lower()
    return {"system": system, "machine": arch, "python": platform.python_version(),
            "implementation": platform.python_implementation(), "sqlite": sqlite3.sqlite_version,
            "wsl": wsl, "docker_marker": system == "Linux" and Path("/.dockerenv").is_file(),
            "launcher": "bin/eoc.cmd" if WINDOWS else "bin/eoc",
            "interpreter": "Scripts/python.exe" if WINDOWS else "bin/python",
            "lock": "exclusive-delete-on-close" if WINDOWS else "flock" if os.name == "posix" else "unavailable",
            "shell": "PowerShell" if WINDOWS else "POSIX",
            "emulation": "UNVERIFIED"}


def run(args):
    data = detect()
    if args.action == "detect":
        return {"status": "OBSERVED", **data}
    if args.action != "doctor":
        raise ValueError("Use platform detect or doctor.")
    checks = {"host_python": sys.version_info >= (3, 11),
              "venv": importlib.util.find_spec("venv") is not None,
              "ensurepip": importlib.util.find_spec("ensurepip") is not None,
              "lifecycle_lock": (hasattr(os, "O_TEMPORARY") and hasattr(os, "O_NOINHERIT")) if WINDOWS
              else os.name == "posix" and importlib.util.find_spec("fcntl") is not None,
              "sqlite": sqlite3.threadsafety > 0}
    return {"status": "PASS" if all(checks.values()) else "BLOCKED", **data, "checks": checks,
            "scope": "Host prerequisites only. Runtime, package activation and platform validation require separate probes.",
            "native_windows_qualification": "NOT_RUN", "production": "BLOCKED"}
