"""A second copy explains itself instead of showing an unhandled exception."""
import ctypes
from ctypes import wintypes
import hashlib
from pathlib import Path

import pytest

from client import __main__ as entry
from client.instance import AlreadyRunning, SingleInstance


class SecurityAttributes(ctypes.Structure):
    _fields_ = [('length', wintypes.DWORD), ('descriptor', ctypes.c_void_p), ('inherit', wintypes.BOOL)]


def foreign_mutex(data_dir):
    """Real mutex that only SYSTEM may open, as seen from a copy without the owner's privileges."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    advapi = ctypes.WinDLL('advapi32', use_last_error=True)
    descriptor = ctypes.c_void_p()
    assert advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW('D:P(A;;GA;;;SY)', 1, ctypes.byref(descriptor), None)
    attributes = SecurityAttributes(ctypes.sizeof(SecurityAttributes), descriptor, False)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    name = 'Global\\TracerTransfer-' + hashlib.sha256(str(Path(data_dir).resolve()).casefold().encode('utf-8')).hexdigest()
    handle = kernel.CreateMutexW(ctypes.byref(attributes), False, name)
    assert handle
    return lambda: kernel.CloseHandle(handle)


@pytest.fixture(params=['same', 'elevated'])
def occupied(request, tmp_path):
    if request.param == 'same':
        with SingleInstance(tmp_path):
            yield tmp_path
    else:
        close = foreign_mutex(tmp_path)
        yield tmp_path
        close()


@pytest.fixture
def warnings(monkeypatch):
    shown = []
    monkeypatch.setattr(entry, 'warn_already_open', lambda: shown.append(True))
    monkeypatch.setattr(entry, 'Agent', lambda *a: pytest.fail('the second copy must not touch the queue'))
    return shown


def test_second_copy_warns_and_leaves(occupied, warnings):
    with pytest.raises(AlreadyRunning):
        SingleInstance(occupied)
    assert entry.main(['--data-dir', str(occupied)]) == 1
    assert warnings == [True]


def test_windows_login_is_silent(occupied, warnings):
    assert entry.main(['--background', '--data-dir', str(occupied)]) == 1
    assert warnings == []


@pytest.mark.parametrize('flag', ['--headless', '--once'])
def test_console_modes_report_without_a_window(occupied, warnings, capsys, flag):
    assert entry.main([flag, '--data-dir', str(occupied)]) == 1
    assert warnings == [] and 'já está em execução' in capsys.readouterr().err


def test_released_after_the_first_copy_closes(tmp_path):
    with SingleInstance(tmp_path):
        pass
    with SingleInstance(tmp_path):
        pass
