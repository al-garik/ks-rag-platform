"""Loopback-only transport decision experiment using the existing synthetic TLS fixture."""

import asyncio

import httpcore
import httpx
import pytest

from backend.app.model_registry import egress
from research.s04_r0.transport import MaintainedTransport
from test_s04_5a_egress import LOCAL, HOST, answer, dns, observed, pki, record, safe_dials  # noqa: F401


def approved(port, ca, *, final, host=HOST, ms=1500, stream=False):
    pin, approval, credential = record(port, host=host, auth='bearer', ms=ms)

    async def allow(*_):
        return True

    attempt = egress.EgressConnector(ca_file=ca).attempt(pin, approval=approval, credential=credential,
        traffic=egress.Traffic.SYNTHETIC, authorize=allow, before_send=final)
    return MaintainedTransport(attempt._transport, stream=stream)


def request(transport, *, model='synthetic', target=None):
    return httpx.Request('POST', target or transport.policy._url, json={'model': model},
                         headers={'Host': 'ignored.invalid', 'x-extra': 'not-forwarded'})


def test_exact_tls_target_pinned_peer_and_first_write_revocation(monkeypatch, pki):
    queried = dns(monkeypatch, (LOCAL,))
    context, ca = pki
    names = []
    context.set_servername_callback(lambda _, name, __: names.append(name))

    async def run():
        checks = []

        async def fence(*args):
            checks.append(str(args[-1]))
            assert len(names) == len(checks)  # TLS finished before every final decision
            return len(checks) == 1

        async with observed(tls=context, answer=answer()) as (port, wire):
            transport = approved(port, ca, final=fence)
            with pytest.raises(egress.AdapterError, match='egress_denied'):
                await transport.handle_async_request(request(transport, model='other'))
            assert not queried
            transport = approved(port, ca, final=fence)
            response = await transport.handle_async_request(request(transport))
            try:
                assert await response.aread() == b'{}'
                with pytest.raises(egress.AdapterError):
                    await transport.handle_async_request(request(transport))
            finally:
                await response.aclose()
            assert queried == [(HOST, port)]
            assert checks == [LOCAL]
            assert names == [HOST]
            assert len(wire) == 1 and wire[0][1][b'host'] == f'{HOST}:{port}'.encode()
            assert b'x-extra' not in wire[0][1]
            denied = approved(port, ca, final=fence)
            with pytest.raises(egress.AdapterError, match='egress_denied'):
                await denied.handle_async_request(request(denied))
            assert checks == [LOCAL, LOCAL] and len(wire) == 1  # no denied HTTP request reached the server
            bad_name = approved(port, ca, final=fence, host='wrong.invalid')
            with pytest.raises(httpcore.ConnectError):
                await bad_name.handle_async_request(request(bad_name))
            assert len(wire) == 1 and checks == [LOCAL, LOCAL]

    asyncio.run(run())


def test_idle_stream_closes_at_deadline(monkeypatch, pki):
    dns(monkeypatch, (LOCAL,))
    context, ca = pki

    async def run():
        finished = asyncio.Event()

        async def hang(reader, writer):
            writer.write(b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: 100\r\n\r\npartial')
            await writer.drain()
            try:
                assert await reader.read() == b''
            finally:
                finished.set()

        async def allow(*_):
            return True

        async with observed(tls=context, behavior=hang) as (port, wire):
            transport = approved(port, ca, final=allow, ms=350, stream=True)
            response = await transport.handle_async_request(request(transport))
            try:
                assert not finished.is_set()
                await asyncio.wait_for(finished.wait(), 1)
                with pytest.raises((TimeoutError, egress.AdapterError)):
                    await response.aread()
                assert len(wire) == 1
            finally:
                await response.aclose()

    asyncio.run(run())
