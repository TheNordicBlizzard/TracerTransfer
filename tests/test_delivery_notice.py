from datetime import datetime, timedelta, timezone
import json
import os

import pytest

from common.notice import Probe
from tests.test_client import tk_root  # noqa: F401  (one Tk interpreter per test process)
from tests.test_delivery_agent import FakeBackend, environment, make_agent  # noqa: F401

NOW = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
STARTED = NOW - timedelta(minutes=5)


@pytest.fixture(autouse=True)
def trusted_folder(monkeypatch, request):
    """Test folders belong to the test user; Enable-Notice makes Administrators the owner."""
    if 'real_sid' not in request.node.name:
        import delivery.public_status as module
        monkeypatch.setattr(module, 'folder_owner', lambda path: 'S-1-5-32-544', raising=False)


def test_status_folder_is_inside_the_protected_base(tmp_path):
    """Directly in ProgramData any user could create or swap it; inside the base they cannot."""
    from delivery.public_status import status_path
    base = tmp_path / 'TracerTransfer-Delivery'
    assert status_path(base / 'data') == base / 'public' / 'status.json'


def test_publish_never_creates_the_folder(tmp_path):
    from delivery.public_status import publish
    publish(tmp_path / 'base' / 'data', 'ok')
    assert not list(tmp_path.iterdir())


def test_publish_writes_only_state_time_and_version(tmp_path):
    from delivery.public_status import publish
    from updates import VERSION
    (tmp_path / 'base' / 'public').mkdir(parents=True)
    publish(tmp_path / 'base' / 'data', 'ok')
    data = json.loads((tmp_path / 'base' / 'public' / 'status.json').read_text(encoding='utf-8'))
    assert set(data) == {'state', 'at', 'version'}
    assert data['state'] == 'ok' and data['version'] == VERSION
    assert datetime.fromisoformat(data['at']).tzinfo is not None


def test_publish_swallows_write_errors(tmp_path, monkeypatch):
    import delivery.public_status as module
    (tmp_path / 'base' / 'public').mkdir(parents=True)
    def boom(*a, **k):
        raise PermissionError('denied')
    monkeypatch.setattr(module.os, 'replace', boom)
    module.publish(tmp_path / 'base' / 'data', 'ok')


def entry(state='ok', age=0):
    return json.dumps({'state': state, 'at': (NOW - timedelta(seconds=age)).isoformat(), 'version': 'x'})


@pytest.mark.parametrize('content', [
    None, '{', '[]', '{"state":"ok"}', '{"state":"ok","at":"ontem"}',
    '{"state":"ok","at":"2026-12-01T12:00:00"}', entry('error'), entry(age=61),
    entry(age=-60), entry(age=301)])
def test_probe_does_not_claim_connection(tmp_path, content):
    from delivery.public_status import delivery_probe
    path = tmp_path / 'status.json'
    if content is not None:
        path.write_text(content, encoding='utf-8')
    assert delivery_probe(path, STARTED, NOW) == Probe(connected=False)


def test_probe_ignores_success_from_before_the_notice(tmp_path):
    from delivery.public_status import delivery_probe
    path = tmp_path / 'status.json'
    path.write_text(entry(age=10), encoding='utf-8')
    assert delivery_probe(path, NOW - timedelta(seconds=5), NOW) == Probe(connected=False)
    assert delivery_probe(path, STARTED, NOW) == Probe(connected=True)


def public_state(data):
    from delivery.public_status import status_path
    return json.loads(status_path(data).read_text(encoding='utf-8'))['state']


def test_successful_cycle_publishes_ok(environment):
    from delivery.public_status import status_path
    data, output = environment
    status_path(data).parent.mkdir()
    agent = make_agent(environment, FakeBackend())
    try:
        agent.run_once()
        assert public_state(data) == 'ok'
    finally:
        agent.close()


def test_delivery_works_without_the_public_folder(environment):
    from delivery.public_status import status_path
    data, output = environment
    backend = FakeBackend()
    agent = make_agent(environment, backend)
    try:
        assert agent.run_once() == 1
        assert (output / 'job.oma').read_bytes() == backend.body
        assert not status_path(data).parent.exists()
    finally:
        agent.close()


def test_failed_cycle_publishes_error(tmp_path):
    from delivery.__main__ import main
    from delivery.public_status import status_path
    data, output = tmp_path / 'base' / 'data', tmp_path / 'output'
    data.mkdir(parents=True)
    output.mkdir()
    status_path(data).parent.mkdir()
    # No identity: the first cycle fails before any network access.
    assert main(['--data-dir', str(data), '--output-dir', str(output), '--once']) == 1
    assert public_state(data) == 'error'


def test_notice_mode_touches_nothing_private(tmp_path, monkeypatch):
    import delivery.__main__ as module
    import delivery.agent
    import delivery.notice
    for target, name in [(module, 'State'), (module, 'DeliveryAgent'), (module, 'real_directory'),
                         (delivery.agent, 'http_client')]:
        monkeypatch.setattr(target, name, lambda *a, **k: pytest.fail('private access from notice mode'))
    seen = []
    monkeypatch.setattr(delivery.notice, 'run_notice', lambda data_dir: seen.append(data_dir) or 0)
    data = tmp_path / 'absent' / 'data'
    assert module.main(['--notice', '--data-dir', str(data)]) == 0
    assert seen == [str(data)] and not data.exists()


def test_notice_window_runs_until_closed_and_is_single_per_session(tmp_path, monkeypatch, tk_root):
    import tkinter
    import delivery.notice as module
    shown = []
    monkeypatch.setattr(tkinter, 'Tk', lambda: tkinter.Toplevel(tk_root))
    def fake_show(root, probe_fn, *, audience, on_close, uptime_fn, **k):
        shown.append((audience, probe_fn(), uptime_fn() > 0))
        root.after(50, on_close)
    monkeypatch.setattr(module, 'show_notice', fake_show)
    assert module.run_notice(tmp_path / 'base' / 'data') == 0
    assert shown == [('lab', Probe(connected=False), True)]
    held = module._claim_session()
    try:
        assert module.run_notice(tmp_path / 'base' / 'data') == 0
        assert len(shown) == 1
    finally:
        module._release(held)


def test_publish_refuses_a_folder_an_ordinary_user_created(tmp_path, monkeypatch):
    """ProgramData lets users create folders: never write into one they prepared."""
    import delivery.public_status as module
    folder = tmp_path / 'base' / 'public'
    folder.mkdir(parents=True)
    monkeypatch.setattr(module, 'folder_owner', lambda path: 'S-1-5-21-1-2-3-1001')
    module.publish(tmp_path / 'base' / 'data', 'ok')
    assert not list(folder.iterdir())


def test_publish_refuses_when_owner_cannot_be_read(tmp_path, monkeypatch):
    import delivery.public_status as module
    folder = tmp_path / 'base' / 'public'
    folder.mkdir(parents=True)
    def boom(path):
        raise OSError('denied')
    monkeypatch.setattr(module, 'folder_owner', boom)
    module.publish(tmp_path / 'base' / 'data', 'ok')
    assert not list(folder.iterdir())


def test_publish_never_writes_through_a_planted_temp_file(tmp_path):
    from delivery.public_status import publish
    folder = tmp_path / 'base' / 'public'
    folder.mkdir(parents=True)
    victim = tmp_path / 'victim.txt'
    victim.write_text('keep', encoding='utf-8')
    os.link(victim, folder / 'status.tmp')  # A predictable temp name would truncate the victim.
    publish(tmp_path / 'base' / 'data', 'ok')
    assert victim.read_text(encoding='utf-8') == 'keep'
    assert (folder / 'status.json').is_file()
    assert sorted(p.name for p in folder.iterdir()) == ['status.json', 'status.tmp']


def test_folder_owner_reports_the_real_sid(tmp_path):
    from delivery.public_status import folder_owner
    assert folder_owner(tmp_path).startswith('S-1-5-')


def test_clock_set_back_after_logon_does_not_hide_a_healthy_service(tmp_path):
    """NTP may move the clock back right after boot."""
    from delivery.notice import clock_safe_probe
    path = tmp_path / 'status.json'
    wall, ticks = [NOW], [100.0]
    probe = clock_safe_probe(path, wall=lambda: wall[0], ticks=lambda: ticks[0])
    wall[0], ticks[0] = NOW - timedelta(hours=1), 130.0
    path.write_text(json.dumps({'state': 'ok', 'at': (wall[0] - timedelta(seconds=2)).isoformat()}), encoding='utf-8')
    assert probe() == Probe(connected=True)


def test_clock_safe_probe_still_ignores_success_from_before_the_notice(tmp_path):
    from delivery.notice import clock_safe_probe
    path = tmp_path / 'status.json'
    path.write_text(entry(age=10), encoding='utf-8')
    probe = clock_safe_probe(path, wall=lambda: NOW, ticks=lambda: 100.0)
    assert probe() == Probe(connected=False)


@pytest.mark.parametrize('script', ['Enable-Notice.ps1', 'Uninstall-Delivery.ps1'])
def test_scripts_use_the_status_folder_the_service_writes(script):
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / 'deploy/windows-delivery' / script).read_text(encoding='utf-8')
    assert "\\public'" in text or '\\public"' in text
    assert '"$b-Status"' not in text and "+'-Status'" not in text
