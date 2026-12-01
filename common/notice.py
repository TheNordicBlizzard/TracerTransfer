"""What the startup notice says. Pure rules: no I/O and no UI."""
from dataclasses import dataclass

CONNECT_TIMEOUT = 60
SUCCESS_CLOSE_SECONDS = 8
# The delivery service uses delayed auto start: early after boot it is not up yet.
LAB_BOOT_GRACE = 240

RUNNING = 'TracerTransfer em execução'


@dataclass(frozen=True)
class Probe:
    connected: bool
    activated: bool = True
    paused: bool = False


@dataclass(frozen=True)
class View:
    kind: str
    title: str
    detail: str
    auto_close: bool = False


def _who_to_call(audience, contact):
    if audience == 'lab':
        return 'Entre em contato com o pessoal da T.I.'
    return f'Entre em contato com a {contact or "empresa responsável"}.'


def view(probe, elapsed, *, audience, contact='', uptime=None):
    if not probe.activated:
        return View('inactive', RUNNING, 'Computador não ativado. ' + _who_to_call(audience, contact))
    if probe.connected and probe.paused:
        return View('paused', RUNNING, 'Conectado ao servidor. Os envios estão pausados.')
    if probe.connected:
        return View('connected', RUNNING, 'Conectado ao servidor.', True)
    booting = audience == 'lab' and uptime is not None and uptime < LAB_BOOT_GRACE
    if elapsed < CONNECT_TIMEOUT or booting:
        return View('connecting', RUNNING, 'Conectando ao servidor…')
    title = ('TracerTransfer sem conexão ou com falha na entrega' if audience == 'lab'
             else 'TracerTransfer sem conexão')
    return View('failed', title, _who_to_call(audience, contact))
