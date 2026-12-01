import httpx
import pytest

from tests.test_client import configured


def test_contact_round_trip_and_missing_file(tmp_path):
    from client.support import load_contact, save_contact
    assert load_contact(tmp_path) == ''
    save_contact(tmp_path, '  Empresa Exemplo ')
    assert load_contact(tmp_path) == 'Empresa Exemplo'


@pytest.mark.parametrize('value', [None, 5, '', '   ', 'x'*81, 'a\nb'])
def test_invalid_contact_keeps_previous(tmp_path, value):
    from client.support import load_contact, save_contact
    save_contact(tmp_path, 'Empresa Exemplo')
    save_contact(tmp_path, value)
    assert load_contact(tmp_path) == 'Empresa Exemplo'


@pytest.mark.parametrize('content', [b'{', b'[]', b'{"contact": 5}', b'\xff\xfe'])
def test_corrupt_file_reads_as_empty(tmp_path, content):
    from client.support import load_contact
    (tmp_path / 'support.json').write_bytes(content)
    assert load_contact(tmp_path) == ''


def _heartbeat(tmp_path, response):
    from client.agent import Agent
    agent = Agent(tmp_path, transport=httpx.MockTransport(lambda request: response))
    try:
        agent.heartbeat()
        return agent.status
    finally:
        agent.close()


def test_heartbeat_stores_contact(tmp_path):
    from client.support import load_contact
    configured(tmp_path)
    status = _heartbeat(tmp_path, httpx.Response(200, json={'ok': True, 'support_contact': 'Empresa Exemplo'}))
    assert status.last_heartbeat is not None
    assert load_contact(tmp_path) == 'Empresa Exemplo'


@pytest.mark.parametrize('response', [
    httpx.Response(200, json={'ok': True}),
    httpx.Response(200, content=b'not json'),
    httpx.Response(200, json=['support_contact']),
])
def test_heartbeat_without_usable_contact_stays_healthy(tmp_path, response):
    from client.support import load_contact, save_contact
    configured(tmp_path)
    save_contact(tmp_path, 'Empresa Exemplo')
    status = _heartbeat(tmp_path, response)
    assert status.last_heartbeat is not None and status.error is None
    assert load_contact(tmp_path) == 'Empresa Exemplo'


def test_unwritable_contact_does_not_fail_heartbeat(tmp_path, monkeypatch):
    import client.support
    configured(tmp_path)
    def boom(*a, **k):
        raise PermissionError('denied')
    monkeypatch.setattr(client.support.os, 'replace', boom)
    status = _heartbeat(tmp_path, httpx.Response(200, json={'support_contact': 'Empresa Exemplo'}))
    assert status.last_heartbeat is not None and status.error is None
