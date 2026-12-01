import pytest

from tests.test_client import tk_root  # noqa: F401  (shared Tk interpreter)

RUNNING = 'TracerTransfer em execução'


def expect(result, kind, title, detail, auto_close=False):
    assert (result.kind, result.title, result.detail, result.auto_close) == (kind, title, detail, auto_close)


@pytest.mark.parametrize('elapsed,kind', [(0, 'connecting'), (59.9, 'connecting'), (60, 'failed')])
def test_failure_only_after_connect_timeout(elapsed, kind):
    from common.notice import Probe, view
    assert view(Probe(connected=False), elapsed, audience='store').kind == kind


def test_connected_is_the_only_auto_closing_view():
    from common.notice import Probe, view
    expect(view(Probe(True), 1, audience='store'), 'connected', RUNNING, 'Conectado ao servidor.', True)
    expect(view(Probe(False), 1, audience='store'), 'connecting', RUNNING, 'Conectando ao servidor…')
    expect(view(Probe(True, paused=True), 1, audience='store'), 'paused', RUNNING,
           'Conectado ao servidor. Os envios estão pausados.')


def test_paused_without_connection_follows_connection_rule():
    from common.notice import Probe, view
    assert view(Probe(False, paused=True), 61, audience='store').kind == 'failed'


def test_store_failure_and_inactive_name_the_contact():
    from common.notice import Probe, view
    expect(view(Probe(False), 60, audience='store', contact='Empresa Exemplo'), 'failed',
           'TracerTransfer sem conexão', 'Entre em contato com a Empresa Exemplo.')
    expect(view(Probe(False), 60, audience='store'), 'failed',
           'TracerTransfer sem conexão', 'Entre em contato com a empresa responsável.')
    expect(view(Probe(False, activated=False), 0, audience='store', contact='Empresa Exemplo'), 'inactive',
           RUNNING, 'Computador não ativado. Entre em contato com a Empresa Exemplo.')


@pytest.mark.parametrize('elapsed,uptime,kind', [
    (60, 100, 'connecting'), (60, 239, 'connecting'), (60, 240, 'failed'),
    (30, 5000, 'connecting'), (60, None, 'failed')])
def test_lab_waits_for_delayed_service_after_boot(elapsed, uptime, kind):
    from common.notice import Probe, view
    assert view(Probe(False), elapsed, audience='lab', uptime=uptime).kind == kind


def test_lab_failure_text_and_store_ignores_uptime():
    from common.notice import Probe, view
    expect(view(Probe(False), 300, audience='lab', contact='ignorado', uptime=300), 'failed',
           'TracerTransfer sem conexão ou com falha na entrega', 'Entre em contato com o pessoal da T.I.')
    assert view(Probe(False), 60, audience='store', uptime=1).kind == 'failed'


def test_window_keeps_failure_then_closes_after_recovery(tk_root):
    from common.notice import Probe
    from common.notice_window import show_notice
    now, probe, closed = [0.0], [Probe(False)], []
    notice = show_notice(tk_root, lambda: probe[0], audience='store', clock=lambda: now[0],
                         on_close=lambda: closed.append(True))
    try:
        now[0] = 600
        notice.tick()
        assert notice.current.kind == 'failed' and not closed and notice.window.winfo_exists()
        probe[0] = Probe(True)
        now[0] = 601
        notice.tick()
        assert notice.current.kind == 'connected'
        probe[0] = Probe(False)
        now[0] = 608.9
        notice.tick()
        assert not closed and notice.current.kind == 'connected'
        now[0] = 609
        notice.tick()
        notice.tick()
        assert closed == [True]
    finally:
        notice.close()
    assert closed == [True]


def test_window_treats_broken_probe_as_disconnected_and_closes_by_button(tk_root):
    from common.notice_window import show_notice
    closed = []

    def broken():
        raise OSError('x')

    notice = show_notice(tk_root, broken, audience='store', clock=lambda: 0.0,
                         contact_fn=broken, on_close=lambda: closed.append(True))
    try:
        tk_root.update()
        assert notice.current.kind == 'connecting'
        notice.close_button.invoke()
        assert closed == [True]
    finally:
        notice.close()


class FakeUser32:
    def __init__(self, foreground, owners):
        self.foreground, self.owners, self.restored = foreground, owners, []

    def GetForegroundWindow(self):
        return self.foreground

    def owner(self, handle):
        return self.owners.get(handle, 0)

    def SetForegroundWindow(self, handle):
        self.restored.append(handle)


@pytest.mark.parametrize('after,restored', [(222, [111]), (111, []), (333, [])])
def test_foreground_is_returned_only_when_this_process_took_it(after, restored):
    import os
    from common.notice_window import keep_foreground
    fake = FakeUser32(111, {222: os.getpid(), 333: os.getpid() + 1})
    with keep_foreground(fake, fake.owner):
        fake.foreground = after
    assert fake.restored == restored
