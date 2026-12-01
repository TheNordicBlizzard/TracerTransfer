"""Secret-free status that ordinary users may read, for the startup notice.

The folder is created by Enable-Notice.ps1 only. Without it nothing is written.
"""
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile

from common.notice import Probe
from updates import VERSION

# Only SYSTEM or Administrators: the owner Enable-Notice.ps1 sets. Ordinary users can
# create folders in ProgramData, and writing into one of theirs would follow their links.
TRUSTED_OWNERS = ('S-1-5-18', 'S-1-5-32-544')


def folder_owner(path):
    """Owner SID of a file system object."""
    advapi = ctypes.WinDLL('advapi32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    advapi.GetNamedSecurityInfoW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD,
        ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p)]
    advapi.GetNamedSecurityInfoW.restype = wintypes.DWORD
    advapi.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
    owner, descriptor, text = ctypes.c_void_p(), ctypes.c_void_p(), wintypes.LPWSTR()
    error = advapi.GetNamedSecurityInfoW(str(path), 1, 1, ctypes.byref(owner), None, None, None,
                                         ctypes.byref(descriptor))  # SE_FILE_OBJECT, OWNER
    if error:
        raise ctypes.WinError(error)
    try:
        if not advapi.ConvertSidToStringSidW(owner, ctypes.byref(text)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            return text.value
        finally:
            kernel.LocalFree(text)
    finally:
        kernel.LocalFree(descriptor)


def status_path(data_dir):
    base = Path(data_dir).parent
    return base.parent / (base.name + '-Status') / 'status.json'


def _is_link(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


def publish(data_dir, state):
    try:
        target = status_path(data_dir)
        folder = target.parent
        if (not folder.is_dir() or _is_link(folder) or _is_link(target)
                or folder_owner(folder) not in TRUSTED_OWNERS):
            return
        # Random name created exclusively: a planted file or link is never opened.
        handle, name = tempfile.mkstemp(prefix='status-', suffix='.tmp', dir=folder)
        try:
            with os.fdopen(handle, 'w', encoding='utf-8') as stream:
                json.dump({'state': state, 'at': datetime.now(timezone.utc).isoformat(), 'version': VERSION}, stream)
            os.replace(name, target)
        finally:
            Path(name).unlink(missing_ok=True)
    except Exception:
        pass  # Informational only; delivery never depends on it.


def delivery_probe(path, started_at, now):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        at = datetime.fromisoformat(data['at'])
        age = (now - at).total_seconds()
        return Probe(connected=data['state'] == 'ok' and at >= started_at and -5 <= age <= 60)
    except (OSError, ValueError, TypeError, KeyError):
        return Probe(connected=False)
