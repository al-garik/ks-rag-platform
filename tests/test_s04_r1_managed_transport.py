"""Deterministic loopback-only transport proof; not an application authorization test."""

import asyncio
import json
import logging
import ssl

import httpcore
import httpx
import pytest

from backend.app.model_adapters.wire import BODY_BYTES, REQUEST_BYTES, AdapterError, Failure
from backend.app.model_registry import managed_transport
from model_wire_fixtures import HOST, KEY, LOCAL, answer, dns, observed, pki, record, safe_dials  # noqa: F401


async def allow(address, *, final):
    return True


def approved(port, ca, *, scheme='https', host=HOST, fence=allow, ms=1500, stream=False, suffix='/chat/completions'):
    pin, approval, _ = record(port, host=host, scheme=scheme, auth='bearer')
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    tls.hostname_checks_common_name = False
    if ca is not None:
        tls.load_verify_locations(cafile=ca)

    def validate(body):
        if json.loads(body).get('model') != 'synthetic':
            raise AdapterError(Failure.EGRESS_DENIED)

    url = httpx.URL(pin.connection.base_url + suffix)
    transport = managed_transport.ManagedTransport(
        target=url, method='POST', tls=tls, approval=approval,
        deadline=asyncio.get_running_loop().time() + ms / 1000, fence=fence, validate=validate,
        owned_headers=((b'authorization', b'Bearer ' + KEY.encode()),), stream=stream)
    return transport, url


def request(url, model='synthetic', **kwargs):
    return httpx.Request('POST', url, json={'model': model}, **kwargs)


def test_exact_tls_target_custody_and_final_decision(monkeypatch, pki, caplog):
    dns_calls = dns(monkeypatch, (LOCAL,))
    tls, ca = pki
    names = []
    tls.set_servername_callback(lambda _, name, __: names.append(name))
    for name in ('httpcore.http11', 'httpx', 'asyncio'):
        caplog.set_level(logging.DEBUG, logger=name)

    async def run():
        decisions = []

        async def fence(address, *, final):
            if final:
                assert names == [HOST] * (len(decisions) + 1)
                decisions.append(str(address))
                return len(decisions) == 1
            return True

        async with observed(tls=tls, answer=answer(extras=b'X-Private: synthetic-wire-marker\r\n')) as (port, wire):
            bad, url = approved(port, ca, fence=fence)
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                await bad.handle_async_request(request(url, model='other'))
            assert not dns_calls
            wrong_url, _ = approved(port, ca, fence=fence)
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                await wrong_url.handle_async_request(request(url.copy_with(path='/wrong')))
            assert not dns_calls
            transport, _ = approved(port, ca, fence=fence)
            async with managed_transport.ManagedHTTPClient(transport) as client:
                response = await client.send(request(url, headers={'Host': 'ignored.invalid',
                    'authorization': 'not-owned', 'Cookie': 'not-owned', 'x-extra': 'not-owned',
                    'Accept-Encoding': 'gzip'}))
                assert response.json() == {}
                with pytest.raises(AdapterError, match=Failure.ATTEMPT_USED):
                    await client.send(request(url))
            line, headers, body = wire[0]
            assert line == b'POST /team/v1/chat/completions HTTP/1.1'
            assert headers == {b'host': f'{HOST}:{port}'.encode(), b'authorization': b'Bearer ' + KEY.encode(),
                b'connection': b'close', b'accept-encoding': b'identity', b'content-type': b'application/json',
                b'accept': b'application/json', b'content-length': str(len(body)).encode()}
            assert decisions == [LOCAL]
            denied, _ = approved(port, ca, fence=fence)
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                await denied.handle_async_request(request(url))
            assert decisions == [LOCAL, LOCAL] and len(wire) == 1
            assert not denied.started
            bad_tls, wrong = approved(port, ca, host='wrong.invalid', fence=fence)
            with pytest.raises(AdapterError, match=Failure.EGRESS_TLS):
                await bad_tls.handle_async_request(request(wrong))
            assert not bad_tls.started and len(wire) == 1

    asyncio.run(run(), debug=True)
    assert 'synthetic-wire-marker' not in caplog.text and KEY not in caplog.text
    assert not [r for r in caplog.records if r.name in ('httpx', 'httpcore.http11')]
    assert not [r for r in caplog.records if r.name == 'asyncio' and r.funcName == 'create_connection']


def test_disallowed_dns_answers_and_peer_are_denied(monkeypatch):
    dns_calls = dns(monkeypatch, (LOCAL, '127.0.0.2'), (LOCAL,))
    real_connect = httpcore.AnyIOBackend.connect_tcp

    class WrongPeer(httpcore.AsyncNetworkStream):
        def __init__(self, base):
            self.base = base

        def get_extra_info(self, info):
            addr = self.base.get_extra_info(info)
            return ('127.0.0.2', addr[1]) if info == 'server_addr' else addr

        async def aclose(self):
            await self.base.aclose()

    async def connect(*args):
        return WrongPeer(await real_connect(*args))

    monkeypatch.setattr(httpcore.AnyIOBackend, 'connect_tcp', connect)

    async def run():
        async with observed(answer=answer()) as (port, wire):
            for _ in range(2):
                transport, url = approved(port, None, scheme='http')
                with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                    await transport.handle_async_request(request(url))
                assert not transport.started
            assert not wire
            assert dns_calls == [(HOST, port), (HOST, port)]

    asyncio.run(run())


@pytest.mark.parametrize(('payload', 'failure'), [
    (b'HTTP/1.1 100 Continue\r\n\r\n' + answer(), Failure.PROTOCOL),
    (answer(status=b'101 Switching Protocols', extras=b'Upgrade: fixture\r\n'), Failure.PROTOCOL),
    (answer(extras=b'Content-Encoding: gzip\r\n'), Failure.PROTOCOL),
    (answer(extras=b'Transfer-Encoding: chunked\r\n'), Failure.PROTOCOL),
    (answer(extras=b'X-Filler: ' + b'x' * (16 * 1024) + b'\r\n'), Failure.RESPONSE_LIMIT),
    (answer(extras=b'X-Filler: x\r\n' * 64), Failure.RESPONSE_LIMIT),
    (b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: '
     + str(BODY_BYTES + 1).encode() + b'\r\n\r\n', Failure.RESPONSE_LIMIT),
    (b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 3\r\n\r\n{}', Failure.PROTOCOL),
    (b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n'
     b'2\r\n{}\r\n0\r\nX-Final: fixture\r\n\r\n', Failure.PROTOCOL),
    (answer(status=b'202 Accepted'), Failure.HTTP_STATUS),
])
def test_rejects_out_of_contract_response(monkeypatch, payload, failure):
    dns(monkeypatch, (LOCAL,))

    async def run():
        async with observed(answer=payload) as (port, wire):
            transport, url = approved(port, None, scheme='http')
            async with managed_transport.ManagedHTTPClient(transport) as client:
                with pytest.raises(AdapterError, match=failure) as raised:
                    await client.send(request(url))
                assert str(raised.value) == failure
                assert raised.value.__context__ is raised.value.__cause__ is None
            assert len(wire) == 1

    asyncio.run(run())


def test_redirect_cannot_dial_second_target_or_retry(monkeypatch, safe_dials):
    dns(monkeypatch, (LOCAL,))

    async def run():
        async with observed(answer=answer(status=b'307 Temporary Redirect', extras=b'Location: /other\r\n')) as (port, wire):
            transport, url = approved(port, None, scheme='http')
            async with managed_transport.ManagedHTTPClient(transport) as client:
                assert (await client.send(request(url), follow_redirects=True)).status_code == 307
                with pytest.raises(AdapterError, match=Failure.ATTEMPT_USED):
                    await client.send(request(url))
            assert len(wire) == 1 and len(safe_dials) == 2

    asyncio.run(run())


def test_expired_or_oversize_starts_do_not_dial(monkeypatch):
    calls = dns(monkeypatch, (LOCAL,))

    async def run():
        transport, url = approved(1, None, scheme='http', ms=-1)
        with pytest.raises(AdapterError, match=Failure.TIMEOUT):
            await transport.handle_async_request(request(url))
        transport, url = approved(1, None, scheme='http')
        with pytest.raises(AdapterError, match=Failure.INVALID_REQUEST):
            await transport.handle_async_request(httpx.Request('POST', url, content=b'x' * (REQUEST_BYTES + 1)))
        assert not calls

    asyncio.run(run())


@pytest.mark.parametrize('when', ['before-write', 'after-write', 'abandoned'])
def test_cancellation_and_idle_abandonment_close_socket(monkeypatch, when):
    dns(monkeypatch, (LOCAL,))

    async def run():
        waiting = asyncio.Event()
        eof = asyncio.Event()

        async def fence(address, *, final):
            if final and when == 'before-write':
                waiting.set()
                await asyncio.Future()
            return True

        async def hang(reader, writer):
            writer.write(b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: 100\r\n\r\npartial')
            await writer.drain()
            assert await reader.read() == b''
            eof.set()

        async with observed(behavior=hang) as (port, wire):
            transport, url = approved(port, None, scheme='http', stream=True, fence=fence,
                                      ms=250 if when == 'abandoned' else 1500)
            pending = asyncio.create_task(transport.handle_async_request(request(url)))
            if when == 'before-write':
                await asyncio.wait_for(waiting.wait(), 1)
                pending.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await pending
                assert not transport.started and not wire
            else:
                response = await pending
                if when == 'after-write':
                    reader = response.stream.__aiter__()
                    assert await anext(reader) == b'partial'
                    blocked = asyncio.create_task(anext(reader))
                    await asyncio.sleep(0)
                    blocked.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await blocked
                await asyncio.wait_for(eof.wait(), 1)
                if when == 'abandoned':
                    with pytest.raises(AdapterError, match=Failure.TIMEOUT):
                        await response.aread()
                assert transport.started and len(wire) == 1
            await transport.aclose()

    asyncio.run(run())


def test_first_write_denial_sends_zero_plaintext_bytes_after_tls(monkeypatch, pki):
    dns(monkeypatch, (LOCAL,))
    tls, ca = pki

    async def run():
        received = bytearray()
        connected, disconnected, denied = asyncio.Event(), asyncio.Event(), asyncio.Event()

        class Server(asyncio.Protocol):
            def connection_made(self, transport):
                connected.set()

            def data_received(self, data):
                received.extend(data)

            def connection_lost(self, exc):
                disconnected.set()

        async def fence(address, *, final):
            if final:
                await asyncio.wait_for(connected.wait(), 1)
                denied.set()
                return False
            return True

        async with await asyncio.get_running_loop().create_server(Server, LOCAL, 0, ssl=tls) as listener:
            port = listener.sockets[0].getsockname()[1]
            transport, url = approved(port, ca, fence=fence)
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                await transport.handle_async_request(request(url))
            assert denied.is_set() and not transport.started
            await asyncio.wait_for(disconnected.wait(), 1)
            assert received == b''

    asyncio.run(run())


@pytest.mark.parametrize('chunks', [b'81\r\n' + b'x' * 129 + b'\r\n', b'1\r\nx\r\n' * 48])
def test_actual_body_and_framing_budgets_are_bounded(monkeypatch, chunks):
    dns(monkeypatch, (LOCAL,))
    monkeypatch.setattr(managed_transport, 'BODY_BYTES', 128)
    monkeypatch.setattr(managed_transport, '_FRAMING_BYTES', 120)

    async def run():
        payload = (b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n'
                   + chunks + b'0\r\n\r\n')
        async with observed(answer=payload) as (port, wire):
            transport, url = approved(port, None, scheme='http')
            with pytest.raises(AdapterError, match=Failure.RESPONSE_LIMIT):
                async with managed_transport.ManagedHTTPClient(transport) as client:
                    await client.send(request(url))
            assert len(wire) == 1

    asyncio.run(run())


def test_exact_approved_raw_path_and_query(monkeypatch):
    dns(monkeypatch, (LOCAL,))

    async def run():
        async with observed(answer=answer()) as (port, wire):
            transport, url = approved(port, None, scheme='http', suffix='/chat/completions;v=1?api-version=fixture%2F1')
            async with managed_transport.ManagedHTTPClient(transport) as client:
                assert (await client.send(request(url))).status_code == 200
            assert wire[0][0] == b'POST /team/v1/chat/completions;v=1?api-version=fixture%2F1 HTTP/1.1'

    asyncio.run(run())


def test_close_stops_buffered_delivery(monkeypatch):
    dns(monkeypatch, (LOCAL,))

    async def run():
        payload = (b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\n\r\n'
                   b'3\r\none\r\n3\r\ntwo\r\n0\r\n\r\n')
        async with observed(answer=payload) as (port, wire):
            transport, url = approved(port, None, scheme='http', stream=True)
            async with managed_transport.ManagedHTTPClient(transport) as client:
                response = await client.send(request(url), stream=True)
                reader = response.aiter_raw()
                assert await anext(reader) == b'one'
                await response.aclose()
                with pytest.raises(AdapterError, match=Failure.ATTEMPT_USED):
                    await anext(reader)
            assert len(wire) == 1

    asyncio.run(run())


@pytest.mark.parametrize('stall,started', [('dns', False), ('tls', False), ('headers', True), ('body', True)])
def test_absolute_deadline_from_dns_through_slow_body(monkeypatch, pki, stall, started):
    calls = dns(monkeypatch, (LOCAL,))
    _, ca = pki

    async def run():
        closed = asyncio.Event()
        accepted = asyncio.Event()

        async def stall_dns(*args):
            await asyncio.Future()

        async def tls_peer(reader, writer):
            accepted.set()
            try:
                await reader.read()
            finally:
                writer.transport.abort()
                closed.set()

        async def provider(reader, writer):
            try:
                if stall == 'body':
                    writer.write(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100\r\n\r\n')
                    await writer.drain()
                while True:
                    try:
                        if await asyncio.wait_for(reader.read(1), 0.02) == b'':
                            break
                    except TimeoutError:
                        if stall == 'body':
                            writer.write(b' ')
                            await writer.drain()
            finally:
                closed.set()

        async def send(port, scheme):
            transport, url = approved(port, ca, scheme=scheme, ms=220)
            async with managed_transport.ManagedHTTPClient(transport) as client:
                with pytest.raises(AdapterError, match=Failure.TIMEOUT) as raised:
                    await asyncio.wait_for(client.send(request(url)), 1.5)
                assert raised.value.__context__ is raised.value.__cause__ is None
            assert transport.started is started

        if stall == 'dns':
            monkeypatch.setattr(managed_transport, '_resolve', stall_dns)
            await send(1, 'http')
            assert not calls
        elif stall == 'tls':
            async with await asyncio.start_server(tls_peer, LOCAL, 0) as listener:
                await send(listener.sockets[0].getsockname()[1], 'https')
                assert accepted.is_set()
                await asyncio.wait_for(closed.wait(), 1)
        else:
            async with observed(behavior=provider) as (port, wire):
                await send(port, 'http')
                assert len(wire) == 1
                await asyncio.wait_for(closed.wait(), 1)

    asyncio.run(run())


def test_tls_does_not_use_ambient_trust_or_keylog(monkeypatch, pki, tmp_path):
    dns(monkeypatch, (LOCAL,))
    tls, ca = pki
    names = []
    tls.set_servername_callback(lambda _, name, __: names.append(name))
    keylog = tmp_path / 'unused-fixture-must-not-be-written'
    monkeypatch.setenv('SSL_CERT_FILE', str(ca))
    monkeypatch.setenv('SSLKEYLOGFILE', str(keylog))

    async def run():
        async with observed(tls=tls, answer=answer()) as (port, wire):
            untrusted, url = approved(port, None, host='xn--fa-hia.invalid')
            with pytest.raises(AdapterError, match=Failure.EGRESS_TLS) as raised:
                await untrusted.handle_async_request(request(url))
            assert raised.value.__context__ is raised.value.__cause__ is None
            assert not untrusted.started and not wire
            trusted, url = approved(port, ca, host='xn--fa-hia.invalid')
            async with managed_transport.ManagedHTTPClient(trusted) as client:
                assert (await client.send(request(url))).status_code == 200
            assert names == ['xn--fa-hia.invalid'] * 2
            assert wire[0][1][b'host'] == f'xn--fa-hia.invalid:{port}'.encode()
            assert not keylog.exists()

    asyncio.run(run())
