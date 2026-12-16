"""A repeated filename asks at the store; a confirmed replacement never overwrites the lab file."""
from datetime import datetime, timedelta, timezone
import hashlib
import os
import sqlite3

import httpx
import pytest

from client.agent import Agent
from delivery import agent as delivery_module
from server.database import Database
from tests.test_activation import queued, enroll
from tests.test_client import configured, tk_root
from tests.test_delivery import ack, lease, put
from tests.test_delivery_agent import FakeBackend, environment, make_agent


class Store:
    """Client agent with a fake server in direct mode; readings are written to the source folder."""
    def __init__(self, tmp_path, ask=True):
        self.source, self.now, self.uploads, self.online = configured(tmp_path), 100., [], True
        self.tmp_path, self.ask = tmp_path, ask
        self.open()

    def open(self):
        self.agent = Agent(self.tmp_path, transport=httpx.MockTransport(self.handle), clock=lambda: self.now)
        self.agent.ask_replace = self.ask

    def handle(self, request):
        if request.method != 'PUT':
            return httpx.Response(200, json={'ok': True})
        if not self.online:
            return httpx.Response(503)
        body = request.read()
        self.uploads.append((body, request.headers.get('X-Tracer-Replace')))
        return httpx.Response(200, json={'sha256': hashlib.sha256(body).hexdigest(), 'duplicate': False, 'name': 'x'})

    def read(self, body, name='600001.oma'):
        (self.source / name).write_bytes(body)
        os.utime(self.source / name, (self.now - 50, self.now - 50))
        self.cycle(2)

    def cycle(self, times=1):
        for _ in range(times):
            self.now += 5000  # Past any retry delay.
            self.status = self.agent.run_once()

    def answer(self, replace):
        item, = self.agent.confirmations
        self.agent.decide(item['path'], item['sha'], replace)
        self.cycle()


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path)
    yield store
    store.agent.close()


def test_first_reading_and_other_names_are_sent_without_asking(store):
    store.read(b'one')
    store.read(b'two', '600002.oma')
    assert store.uploads == [(b'one', None), (b'two', None)]
    assert store.agent.confirmations == ()


def test_repeated_name_waits_for_the_answer_and_yes_sends_marked(store):
    store.read(b'one')
    store.read(b'two', '600001.OMA')
    assert [body for body, _ in store.uploads] == [b'one']
    assert store.status.to_confirm == 1
    item, = store.agent.confirmations
    assert item['delivered'] and item['previous_at']
    store.cycle(3)
    assert len(store.uploads) == 1
    store.answer(True)
    assert store.uploads[1:] == [(b'two', '1')]
    assert store.status.to_confirm == store.status.pending == 0


def test_no_discards_without_sending_or_counting(store):
    store.read(b'one')
    store.read(b'two')
    store.answer(False)
    store.cycle(3)
    assert len(store.uploads) == 1
    assert store.agent.confirmations == () and store.status.pending == 0
    assert not list(store.agent.spool.iterdir())
    assert (store.source / '600001.oma').read_bytes() == b'two'
    store.read(b'two')  # Saved again after a refusal: asks again.
    assert store.status.to_confirm == 1


def test_question_survives_restart(store):
    store.read(b'one')
    store.read(b'two')
    store.agent.close()
    store.open()
    store.cycle()
    assert store.status.to_confirm == 1
    store.answer(True)
    assert store.uploads[-1] == (b'two', '1')


def test_only_the_newest_unanswered_reading_is_offered(store):
    store.read(b'one')
    store.read(b'two')
    old, = store.agent.confirmations
    store.read(b'three')
    new, = store.agent.confirmations
    assert new['sha'] != old['sha']
    store.agent.decide(old['path'], old['sha'], True)  # Answer to a question that is gone.
    store.cycle()
    assert len(store.uploads) == 1
    store.answer(True)
    assert store.uploads[1:] == [(b'three', '1')]


def test_yes_drops_an_earlier_reading_that_never_left(store):
    store.online = False
    store.read(b'one')
    store.read(b'two')
    assert not store.agent.confirmations[0]['delivered']
    store.online = True
    store.agent.decide(store.agent.confirmations[0]['path'], store.agent.confirmations[0]['sha'], True)
    store.agent._apply_decisions()
    store.cycle()
    assert store.uploads == [(b'two', '1')]


def test_headless_client_keeps_sending(tmp_path):
    store = Store(tmp_path, ask=False)
    try:
        store.read(b'one')
        store.read(b'two')
        assert store.uploads == [(b'one', None), (b'two', None)]
    finally:
        store.agent.close()


# ---------------------------------------------------------------- server
def test_server_carries_the_confirmation_to_the_lease(queued):
    _, c, admin = queued
    _, sender = enroll(c, admin)
    _, delivery = enroll(c, admin, 'delivery')
    put(c, sender, 'a.oma', b'one')
    first, = lease(c, delivery)
    assert 'replace' not in first
    ack(c, delivery, first)
    assert put(c, sender | {'X-Tracer-Replace': '1'}, 'a.oma', b'two').status_code == 202
    second, = lease(c, delivery)
    assert second['replace'] is True
    put(c, sender, 'b.oma', b'other')  # A waiting replacement holds only its own name.
    other, = lease(c, delivery)
    assert other['name'] == 'b.oma'
    assert [r['replace_confirmed'] for r in c.get('/api/deliveries', headers=admin).json()] == [0, 1, 0]


def test_existing_server_database_gains_the_column(tmp_path):
    Database(tmp_path)
    with sqlite3.connect(tmp_path / 'tracer.sqlite3') as c:
        c.execute('ALTER TABLE deliveries DROP COLUMN replace_confirmed')
        c.execute("INSERT INTO deliveries(id,device_id,name,sha256,size,received_at) VALUES('i','d','n','s',1,'t')")
    c.close()
    with Database(tmp_path).connect() as c:
        assert c.execute('SELECT replace_confirmed FROM deliveries').fetchone()[0] == 0


# ---------------------------------------------------------------- laboratory
def offer(backend, n):
    backend.item['lease_token'] = f'lease-{n}'
    backend.item['lease_until'] = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    backend.offer = True


def test_replacement_waits_for_the_consumer_and_never_overwrites(environment):
    _, output = environment
    (output / 'job.oma').write_bytes(b'first reading')
    backend = FakeBackend(b'second reading')
    backend.item['replace'] = True
    agent = make_agent(environment, backend)
    try:
        for n in range(3):
            offer(backend, n)
            agent.run_once()
            assert (output / 'job.oma').read_bytes() == b'first reading'
        assert backend.acks == [] and backend.downloads == 0
        agent.close()
        agent = make_agent(environment, backend)  # The wait survives a restart.
        (output / 'job.oma').rename(output.parent / 'consumed.oma')
        offer(backend, 9)
        agent.run_once()
        assert (output / 'job.oma').read_bytes() == b'second reading'
        assert (output.parent / 'consumed.oma').read_bytes() == b'first reading'
        assert [a['result'] for a in backend.acks] == ['delivered']
    finally:
        agent.close()


def test_replacement_becomes_a_conflict_after_the_deadline(environment, monkeypatch):
    _, output = environment
    (output / 'job.oma').write_bytes(b'first reading')
    backend = FakeBackend(b'second reading')
    backend.item['replace'] = True
    agent = make_agent(environment, backend)
    try:
        agent.run_once()
        assert backend.acks == []
        monkeypatch.setattr(delivery_module, 'REPLACE_WAIT_SECONDS', 0)
        offer(backend, 1)
        agent.run_once()
        assert [a['result'] for a in backend.acks] == ['conflict']
        assert (output / 'job.oma').read_bytes() == b'first reading'
    finally:
        agent.close()


def test_name_taken_during_the_download_also_waits(environment):
    _, output = environment
    backend = FakeBackend(b'second reading')
    backend.item['replace'] = True
    original = backend.handle
    def handle(request):
        if '/files/' in request.url.path:
            (output / 'job.oma').write_bytes(b'appeared meanwhile')
        return original(request)
    backend.handle = handle
    agent = make_agent(environment, backend)
    try:
        agent.run_once()
        assert backend.acks == [] and not list(agent.staging.iterdir())
        assert agent.state.get(backend.item['id'])['phase'] == 'leased'
        assert (output / 'job.oma').read_bytes() == b'appeared meanwhile'
    finally:
        agent.close()


# ---------------------------------------------------------------- window
class FakeAgent:
    def __init__(self):
        self.confirmations, self.answers = (), []

    def decide(self, *answer):
        self.answers.append(answer)


def question(sha, delivered=True, at=1_790_000_000):
    return {'path': 'p', 'sha': sha, 'name': '600001.oma', 'delivered': delivered, 'previous_at': at}


def test_window_asks_once_postpones_and_follows_the_newest_reading(tk_root):
    from client.replace_window import REMIND_SECONDS, ReplacePrompts
    agent, now = FakeAgent(), [1000.]
    prompts = ReplacePrompts(tk_root, agent, clock=lambda: now[0])
    prompts.update()
    assert prompts.window is None
    agent.confirmations = (question('a'),)
    prompts.update()
    shown = prompts.window
    assert '600001.oma' in shown.texts['title'] and 'entregue ao laboratório' in shown.texts['detail']
    tk_root.update()
    assert shown.window.winfo_viewable() and shown.window.attributes('-topmost')
    prompts.update()
    assert prompts.window is shown
    prompts._postpone()
    prompts.update()
    assert prompts.window is None and agent.answers == []
    now[0] += REMIND_SECONDS
    prompts.update()
    agent.confirmations = (question('b', delivered=False, at=None),)
    prompts.update()
    assert prompts.current == ('p', 'b') and 'a caminho' in prompts.window.texts['detail']
    prompts.window.replace_button.invoke()
    prompts.update()  # Agent has not applied it yet: do not ask twice.
    assert prompts.window is None and agent.answers == [('p', 'b', True)]
    agent.confirmations = (question('c'),)
    prompts.update()
    prompts.window.keep_button.invoke()
    assert agent.answers[-1] == ('p', 'c', False)
    prompts.close()
