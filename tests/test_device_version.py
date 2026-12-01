"""Each program reports its version in a header that old servers simply ignore."""
import sqlite3

import pytest

from tests.test_activation import PASSWORD, enroll, queued  # noqa: F401  (fixture)


def version_of(client, admin, device_id):
    listed = {d['id']: d for d in client.get('/api/devices', headers=admin).json()}
    status = {d['id']: d for d in client.get('/api/status', headers=admin).json()['devices']}
    assert listed[device_id]['version'] == status[device_id]['version']
    return listed[device_id]['version']


def contact(client, role, headers, version=None):
    sent = dict(headers)
    if version is not None:
        sent['X-Tracer-Version'] = version
    if role == 'sender':
        return client.post('/api/heartbeat', headers=sent, json={'pending': 0})
    return client.post('/api/delivery/lease', headers=sent, json={'limit': 1})


@pytest.mark.parametrize('role', ['sender', 'delivery'])
def test_version_is_recorded_and_cleared_by_an_old_program(queued, role):
    app, client, admin = queued
    device, headers = enroll(client, admin, role)
    assert version_of(client, admin, device['device_id']) is None
    assert contact(client, role, headers, '0.1.7').status_code == 200
    assert version_of(client, admin, device['device_id']) == '0.1.7'
    # A rollback to a program without the header must not keep showing stale data.
    assert contact(client, role, headers).status_code == 200
    assert version_of(client, admin, device['device_id']) is None


@pytest.mark.parametrize('role', ['sender', 'delivery'])
@pytest.mark.parametrize('value', ['abc', '1.2', '1.2.3.4', '0.1.7<x>', '', '111111.1.1', '1' * 40])
def test_invalid_version_is_ignored_and_never_refuses_the_request(queued, role, value):
    app, client, admin = queued
    device, headers = enroll(client, admin, role)
    assert contact(client, role, headers, value).status_code == 200
    assert version_of(client, admin, device['device_id']) is None


def test_existing_database_gains_the_column_and_keeps_rows(tmp_path):
    from server.database import Database
    path = tmp_path / 'tracer.sqlite3'
    old = sqlite3.connect(path)
    old.executescript('''CREATE TABLE devices(id TEXT PRIMARY KEY, name TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE,
        enabled INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, last_seen TEXT,
        pending INTEGER NOT NULL DEFAULT 0, error TEXT);
        INSERT INTO devices(id,name,token_hash,created_at) VALUES('old','Loja 01','h','2026-01-01');''')
    old.commit()
    old.close()
    with Database(tmp_path).connect() as db:
        row = db.execute('SELECT name, version FROM devices').fetchone()
    assert tuple(row) == ('Loja 01', None)


def test_operator_sees_versions_but_no_receipts(queued):
    app, client, admin = queued
    device, headers = enroll(client, admin, 'sender')
    contact(client, 'sender', headers, '0.1.7')
    created = client.post('/api/users', headers=admin,
                          json={'username': 'operator', 'password': PASSWORD, 'role': 'operator'})
    assert created.status_code == 201
    token = client.post('/api/login', json={'username': 'operator', 'password': PASSWORD}).json()['token']
    status = client.get('/api/status', headers={'Authorization': 'Bearer ' + token}).json()
    assert status['devices'][0]['version'] == '0.1.7'
    assert status['deliveries'] == []
