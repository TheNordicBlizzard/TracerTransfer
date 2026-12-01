import json

import httpx

from tests.test_client import configured
from tests.test_delivery_agent import FakeBackend, environment, make_agent  # noqa: F401
from updates import VERSION


def test_client_heartbeat_sends_version_in_a_header_only(tmp_path):
    from client.agent import Agent
    configured(tmp_path)
    seen = []

    def handler(request):
        seen.append((request.headers.get('X-Tracer-Version'), json.loads(request.content)))
        return httpx.Response(200, json={'ok': True})

    agent = Agent(tmp_path, transport=httpx.MockTransport(handler))
    try:
        agent.heartbeat()
    finally:
        agent.close()
    assert [version for version, _ in seen] == [VERSION]
    # The body must not change: old servers reject unknown fields.
    assert set(seen[0][1]) == {'pending', 'error'}


def test_delivery_lease_sends_version_in_a_header_only(environment):
    backend = FakeBackend()
    backend.offer = False
    seen = []

    def handler(request):
        seen.append((request.headers.get('X-Tracer-Version'), json.loads(request.content)))
        return backend.handle(request)

    from delivery.agent import DeliveryAgent
    agent = DeliveryAgent(*environment, transport=httpx.MockTransport(handler))
    try:
        agent.run_once()
    finally:
        agent.close()
    assert seen == [(VERSION, {'limit': 1})]
