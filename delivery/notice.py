"""`--notice`: runs in the logged-on user's session and only reads the public status."""
import ctypes
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
import time

from common.notice_window import keep_foreground, show_notice
from delivery.public_status import delivery_probe, status_path


def _kernel():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.GetTickCount64.restype = ctypes.c_ulonglong
    return kernel


def _claim_session():
    """Mutex handle, or None when this Windows session already shows a notice."""
    kernel = _kernel()
    handle = kernel.CreateMutexW(None, False, 'Local\\TracerTransfer-Notice')
    if not handle:
        return None
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        kernel.CloseHandle(handle)
        return None
    return handle


def _release(handle):
    if handle:
        _kernel().CloseHandle(handle)


def _uptime():
    return _kernel().GetTickCount64() / 1000


def clock_safe_probe(path, *, wall=lambda: datetime.now(timezone.utc), ticks=time.monotonic):
    """The notice start follows clock corrections: it is always `elapsed` before now."""
    first = ticks()

    def probe():
        now = wall()
        return delivery_probe(path, now - timedelta(seconds=ticks() - first), now)

    return probe


def run_notice(data_dir):
    handle = _claim_session()
    if handle is None:
        return 0
    try:
        import tkinter as tk
        probe = clock_safe_probe(status_path(data_dir))
        with keep_foreground():  # Covers the hidden root as well as the notice.
            root = tk.Tk()
            root.withdraw()
            show_notice(root, probe, audience='lab', on_close=root.quit, uptime_fn=_uptime)
            root.update()
        root.mainloop()
        root.destroy()
        return 0
    finally:
        _release(handle)
