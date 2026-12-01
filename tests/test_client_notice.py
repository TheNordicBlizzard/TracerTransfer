from dataclasses import replace

import pytest

from client.state import Config, protect_token, save_config
from client.status import Status
from common.notice import Probe


class Service:
    """Real marker logic over the real ConfigurationService; HKCU is replaced."""

    def __new__(cls, tmp_path):
        from client.config_ui import ConfigurationService
        return ConfigurationService(tmp_path)


@pytest.fixture
def registry(monkeypatch):
    import client.config_ui as module
    calls = []
    monkeypatch.setattr(module, 'set_startup', lambda data_dir, enabled: calls.append(enabled))
    return calls


def test_startup_enabled_once_and_user_choice_respected(tmp_path, registry):
    from client.config_ui import ensure_default_startup
    service = Service(tmp_path)
    assert ensure_default_startup(service) is True
    assert registry == [True] and (tmp_path / 'startup-default.v1').is_file()
    service.startup(False)
    assert ensure_default_startup(service) is False
    assert registry == [True, False]


def test_startup_failure_is_silent_and_retried_later(tmp_path, monkeypatch):
    import client.config_ui as module
    def boom(data_dir, enabled):
        raise OSError('denied')
    monkeypatch.setattr(module, 'set_startup', boom)
    assert module.ensure_default_startup(Service(tmp_path)) is False
    assert not (tmp_path / 'startup-default.v1').exists()


class FakeAgent:
    def __init__(self, data_dir, heartbeat=None):
        self.data_dir = data_dir
        self.status = Status(last_heartbeat=heartbeat)


def activated(tmp_path, **changes):
    config = Config(server_url='https://test', protected_token=protect_token('s'), device_id='d',
                    installation_id='i', activation_id='a', role='sender')
    save_config(tmp_path, replace(config, **changes))


@pytest.mark.parametrize('heartbeat,connected', [(None, False), (956.0, True), (954.0, False), (1001.0, False)])
def test_probe_connection_needs_recent_heartbeat(tmp_path, heartbeat, connected):
    from client.config_ui import client_probe
    activated(tmp_path)
    assert client_probe(FakeAgent(tmp_path, heartbeat), now=1000.0) == Probe(connected=connected)


def test_probe_reports_inactive_and_paused(tmp_path):
    from client.config_ui import client_probe
    assert client_probe(FakeAgent(tmp_path), now=1000.0) == Probe(False, activated=False)
    activated(tmp_path, paused=True)
    assert client_probe(FakeAgent(tmp_path, 999.0), now=1000.0) == Probe(True, paused=True)


def test_probe_unreadable_config_is_disconnected(tmp_path):
    from client.config_ui import client_probe
    (tmp_path / 'config.json').write_text('{', encoding='utf-8')
    assert client_probe(FakeAgent(tmp_path, 999.0), now=1000.0) == Probe(connected=False)


@pytest.mark.parametrize('flags,installed,notices,defaults', [
    (['--background'], True, 1, 1),
    ([], True, 0, 1),
    (['--background'], False, 1, 0),
    (['--headless'], True, 0, 0),
    (['--once'], True, 0, 0),
])
def test_main_wires_notice_and_default_startup(tmp_path, monkeypatch, flags, installed, notices, defaults):
    import client.__main__ as entry
    import client.config_ui as module
    import common.notice_window
    import updates.runtime
    shown, enabled, scheduled = [], [], []

    class FakeRoot:
        def after(self, delay, callback):
            scheduled.append(callback)

    class FakeUI:
        def __init__(self, agent):
            self.root = FakeRoot()
        def hide(self):
            pass
        def run(self):
            for callback in scheduled:
                callback()

    class Agent:
        def __init__(self, data_dir):
            self.data_dir = data_dir
            self.stop_event = __import__('threading').Event()
        def run(self):
            pass
        def run_once(self):
            return Status()
        def close(self):
            pass

    monkeypatch.setattr(entry, 'Agent', Agent)
    monkeypatch.setattr(module, 'ClientUI', FakeUI)
    monkeypatch.setattr(module, 'ensure_default_startup', lambda service: enabled.append(service))
    synced = []
    monkeypatch.setattr(module, 'sync_startup_state', lambda service: synced.append(service))
    monkeypatch.setattr(updates.runtime, 'installed_client', lambda data_dir, once=False: installed)
    monkeypatch.setattr(common.notice_window, 'show_notice', lambda *a, **k: shown.append(k['audience']))
    monkeypatch.setattr(entry.signal, 'signal', lambda *a: None)
    assert entry.main(['--data-dir', str(tmp_path), *flags]) == 0
    assert shown == ['store'] * notices and len(enabled) == defaults == len(synced)


def test_notice_failure_does_not_break_client(tmp_path, monkeypatch):
    import client.__main__ as entry
    import common.notice_window
    def boom(*a, **k):
        raise RuntimeError('no display')
    monkeypatch.setattr(common.notice_window, 'show_notice', boom)
    entry.open_notice(object(), FakeAgent(tmp_path), str(tmp_path))


def test_explicit_choice_before_the_default_is_kept(tmp_path, registry):
    """E.g. the default failed once and the user then turned startup off."""
    from client.config_ui import ensure_default_startup
    service = Service(tmp_path)
    service.startup(False)
    assert ensure_default_startup(service) is False
    assert registry == [False]


def test_interactive_install_records_the_choice_and_silent_update_does_not():
    from pathlib import Path
    recipe = (Path(__file__).resolve().parents[1] / 'packaging/client.iss').read_text(encoding='utf-8')
    code = recipe.split('[Code]', 1)[1]
    assert 'procedure CurStepChanged(CurStep: TSetupStep);' in code
    assert 'if (CurStep = ssPostInstall) and not WizardSilent then' in code
    assert "startup-default.v1" in code


@pytest.mark.parametrize('registered,saved', [(True, False), (False, True)])
def test_screen_follows_the_real_startup_entry(tmp_path, monkeypatch, registered, saved):
    """The installer writes the Run value without touching config.json."""
    import client.config_ui as module
    from client.state import read_config
    save_config(tmp_path, Config(startup_enabled=saved))
    monkeypatch.setattr(module, 'startup_registered', lambda data_dir: registered)
    module.sync_startup_state(Service(tmp_path))
    assert read_config(tmp_path).startup_enabled is registered
    assert not (tmp_path / 'startup-default.v1').exists()


def test_unknown_startup_entry_leaves_config_alone(tmp_path, monkeypatch):
    import client.config_ui as module
    monkeypatch.setattr(module, 'startup_registered', lambda data_dir: None)
    module.sync_startup_state(Service(tmp_path))
    assert not (tmp_path / 'config.json').exists()


def test_startup_label_matches_what_set_startup_writes(tmp_path):
    from client.config_ui import startup_label, startup_registered
    assert startup_label(tmp_path).startswith('TracerTransfer-') and len(startup_label(tmp_path)) == 31
    assert startup_registered(tmp_path) is False  # Read only; this folder has no entry.
