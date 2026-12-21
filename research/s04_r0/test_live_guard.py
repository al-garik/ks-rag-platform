"""Synthetic checks for the retained diagnostic, not egress or live capacity acceptance."""

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from research.s04_r0 import live


def test_frozen_inventory_is_read_only_when_comparing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(live.dev, 'RUNTIME', tmp_path)
    observed = '0' * 64
    changed = '1' * 64
    with pytest.raises(FileNotFoundError):
        live.compare_or_freeze(observed, False)
    live.compare_or_freeze(observed, True)
    assert json.loads(capsys.readouterr().out) == {'inventory': 'pinned-locally', 'sent': 0}
    live.compare_or_freeze(observed, False)
    with pytest.raises(live.DiagnosticBlocked, match='saved-inventory-changed'):
        live.compare_or_freeze(changed, False)
    with pytest.raises(FileExistsError):
        live.compare_or_freeze(changed, True)
    live.compare_or_freeze(observed, False)


@pytest.mark.parametrize('auth', ['none', 'bearer'])
def test_bridge_drops_sdk_auth_and_emits_only_expected_auth_once(auth):
    observed = []
    selected = SimpleNamespace(secret=SecretStr('synthetic-selected')) if auth == 'bearer' else None

    def reply(request):
        observed.append(request.headers.get('authorization'))
        return httpx.Response(200, json={'fixture': True})

    async def run():
        bridge = live.SdkTransport(httpx.MockTransport(reply), credential=selected)
        for attempt in range(2):
            request = httpx.Request('POST', 'http://fixture.invalid', headers={
                'Authorization': 'Bearer unexpected-synthetic-default', 'Accept-Encoding': 'identity'})
            if attempt == 0:
                assert (await bridge.handle_async_request(request)).status_code == 200
            else:
                with pytest.raises(live.DiagnosticBlocked, match='unexpected-second-transport-request'):
                    await bridge.handle_async_request(request)
        assert observed == (['Bearer synthetic-selected'] if selected else [None])
    asyncio.run(run())


def test_bridge_rejects_encoded_bodies_before_sdk_consumption():
    async def run():
        bridge = live.SdkTransport(httpx.MockTransport(lambda _: httpx.Response(200, headers={'content-encoding': 'br'})),
                                  credential=None)
        with pytest.raises(live.DiagnosticBlocked, match='unsupported-content-encoding'):
            await bridge.handle_async_request(httpx.Request('POST', 'http://fixture.invalid', headers={'Accept-Encoding': 'identity'}))
    asyncio.run(run())
