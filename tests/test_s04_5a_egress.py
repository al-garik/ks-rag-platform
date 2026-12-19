"""Synthetic wire proof; globally classified traffic requires the isolated namespace."""

import asyncio
import ipaddress as ip
import logging
import os
import socket
import ssl
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.x509.oid import NameOID
from pydantic import SecretStr

from backend.app.model_adapters import AdapterError, Failure, invoke, stream_chat
from backend.app.model_adapters.adapters import ANTHROPIC_CHAT, COHERE_RERANK, OPENAI_CHAT, OPENAI_DENSE, TEI_SPARSE
from backend.app.model_adapters.wire import BODY_BYTES, STREAM_BYTES, EVENT_BYTES
from backend.app.model_registry import egress
from backend.app.model_registry.custody import CredentialRef
from backend.app.model_registry.egress import Audience, AudienceCredential, EgressApproval, EgressConnector, Forwarding, Traffic
from backend.app.model_registry.endpoints import EndpointConfig
from backend.app.model_registry.resolution import AdapterRef, BindingPin, ChatSettings, RevisionRef
from test_s04_1b_adapters import CHAT, DENSE, RERANK, SPARSE, chat_reply, stream_frames

LOCAL = '127.0.0.1'
LAN = '10.77.0.2'
EXTERNAL = '93.184.216.34'  # Only assigned/routed inside a loopback-only namespace.
HOST = 'fixture.invalid'
ALABEL = 'xn--fa-hia.invalid'
KEY = 'synthetic-egress-token'


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def isolated():
    if os.environ.get('S045A_LOOPBACK_NAMESPACE') != '1':
        pytest.skip('requires isolated loopback namespace; see execution record')
    assert socket.if_nameindex() == [(1, 'lo')]
    for address in (EXTERNAL, LAN):
        with socket.socket() as sock:
            sock.bind((address, 0))


@pytest.fixture(autouse=True)
def safe_dials(monkeypatch, request):
    """Record real TCP connections, reject any attempt to leave fixture addresses."""
    addresses = {LOCAL, '127.0.0.2', '::1'}
    if 'isolated' in request.fixturenames:
        request.getfixturevalue('isolated')
        addresses.update((LAN, EXTERNAL))
    original = asyncio.SelectorEventLoop.sock_connect
    report = []

    async def connect(loop, sock, address):
        assert address[0] in addresses
        report.append(('dial', address[0], address[1]))
        await original(loop, sock, address)
        report.append(('connected', address[0], address[1]))

    monkeypatch.setattr(asyncio.SelectorEventLoop, 'sock_connect', connect)
    return report


@pytest.fixture
def pki(tmp_path):
    ca_key, key = ed25519.Ed25519PrivateKey.generate(), ed25519.Ed25519PrivateKey.generate()
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'synthetic fixture issuer')])
    now = datetime.now(timezone.utc)

    def builder(subject, public_key, ca):
        return (x509.CertificateBuilder().subject_name(subject).issuer_name(name).public_key(public_key)
                .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1))
                .not_valid_after(now + timedelta(days=1)).add_extension(x509.BasicConstraints(ca=ca, path_length=None), True))

    ca = builder(name, ca_key.public_key(), True).sign(ca_key, None)
    leaf = (builder(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, HOST)]), key.public_key(), False)
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(HOST), x509.DNSName(ALABEL), x509.IPAddress(ip.ip_address(LOCAL))]), False)
            .sign(ca_key, None))
    ca_path, leaf_path, key_path = (tmp_path / name for name in ('ca.pem', 'leaf.pem', 'key.pem'))
    ca_path.write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    leaf_path.write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    fd = os.open(key_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'wb') as file:
        file.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                     serialization.NoEncryption()))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(leaf_path, key_path)
    return context, ca_path


def dns(monkeypatch, *results):
    calls = []

    def lookup(host, port, **kwargs):
        calls.append((host, port))
        index = min(len(calls) - 1, len(results) - 1)
        rows = []
        for host in results[index]:
            v6 = ':' in host
            rows.append((socket.AF_INET6 if v6 else socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP,
                         '', (host, port, 0, 0) if v6 else (host, port)))
        return rows

    monkeypatch.setattr(socket, 'getaddrinfo', lookup)
    return calls


@asynccontextmanager
async def observed(*, address=LOCAL, tls=None, answer=None, behavior=None):
    received, tasks = [], set()

    async def session(reader, writer):
        tasks.add(asyncio.current_task())
        try:
            raw = await reader.readuntil(b'\r\n\r\n')
            line, *headers = raw[:-4].split(b'\r\n')
            headers = dict((k.lower(), v.strip()) for k, v in (row.split(b':', 1) for row in headers))
            body = await reader.readexactly(int(headers[b'content-length']))
            received.append((line, headers, body))
            if behavior:
                await behavior(reader, writer)
            elif answer is not None:
                writer.write(answer)
                await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.transport.abort()
            tasks.discard(asyncio.current_task())

    async with await asyncio.start_server(session, address, 0, ssl=tls) as server:
        try:
            yield server.sockets[0].getsockname()[1], received
        finally:
            if tasks:
                pending = tuple(tasks)
                for task in pending:
                    task.cancel()
                for result in await asyncio.gather(*pending, return_exceptions=True):
                    if isinstance(result, Exception):
                        raise result


def answer(data=b'{}', *, status=b'200 OK', media=b'application/json', extras=b''):
    return (b'HTTP/1.1 ' + status + b'\r\nContent-Type: ' + media + b'\r\nContent-Length: '
            + str(len(data)).encode() + b'\r\n' + extras + b'\r\n' + data)


def record(port, *, host=HOST, scheme='https', trust='local', manifest=OPENAI_CHAT,
           auth='none', ms=1500, networks=(LOCAL,)):
    ref = RevisionRef(id=uuid4(), version=1)
    config = EndpointConfig('synthetic', f'{scheme}://{host}:{port}/team/v1', trust, auth, 100, ms, None, 3)
    credential = CredentialRef(ref.id, 7) if auth != 'none' else None
    pin = BindingPin(binding=RevisionRef(id=uuid4(), version=1), model=RevisionRef(id=uuid4(), version=1),
                     endpoint=ref, pool_ids=(), credential=credential,
                     adapter=AdapterRef(id=manifest.id, version=manifest.version, path=manifest.path),
                     operation=manifest.operation, connection=config, provider_model_id='synthetic',
                     model_revision=None, settings=ChatSettings(max_output_tokens=16))
    audience = Audience(ref, config.base_url, trust, auth)
    policy = EgressApproval(audience, tuple(ip.ip_network(n) for n in networks),
                            Forwarding.LOCAL_ONLY if trust == 'local' else Forwarding.EXTERNAL)
    key = AudienceCredential(audience, credential, SecretStr(KEY)) if credential else None
    return pin, policy, key


async def allowed(*_):
    return True


def attempt(connector, route, *, authorize=allowed, traffic=Traffic.SYNTHETIC):
    pin, approval, credential = route
    return connector.attempt(pin, approval=approval, credential=credential, traffic=traffic, authorize=authorize)


@pytest.mark.parametrize('manifest,request_value,data,auth,result_field,expected', (
    (OPENAI_CHAT, CHAT, chat_reply(OPENAI_CHAT, 'ok').content, 'bearer', 'text', 'ok'),
    (ANTHROPIC_CHAT, CHAT, chat_reply(ANTHROPIC_CHAT, 'ok').content, 'anthropic_key', 'text', 'ok'),
    (OPENAI_DENSE, DENSE, b'{"data":[{"index":1,"embedding":[0,1]},{"index":0,"embedding":[1,0]}]}',
     'none', 'vectors', ((1., 0.), (0., 1.))),
    (TEI_SPARSE, SPARSE, b'[[],[]]', 'none', 'vectors', ((), ())),
    (COHERE_RERANK, RERANK, b'{"results":[{"index":1,"relevance_score":0.9},{"index":0,"relevance_score":0.3}]}', 'bearer',
     'candidates', ('second', 'first')),
))
def test_installed_manifests_share_connector(monkeypatch, pki, safe_dials, manifest, request_value, data, auth,
                                            result_field, expected):
    calls = dns(monkeypatch, (LOCAL,), ('127.0.0.2',))
    context, ca = pki
    names = []
    context.set_servername_callback(lambda ssl_obj, name, ctx: names.append(name))

    async def check():
        async with observed(tls=context, answer=answer(data)) as (port, wire):
            route = record(port, manifest=manifest, auth=auth)
            one = attempt(EgressConnector(ca_file=ca), route)
            result = getattr(await invoke(manifest, request_value, one), result_field)
            assert (tuple(v.id for v in result) if result_field == 'candidates' else result) == expected
            with pytest.raises(AdapterError, match=Failure.ATTEMPT_USED):
                await invoke(manifest, request_value, one)
            (line, headers, body), = wire
            assert line == f'POST /team/v1/{manifest.path} HTTP/1.1'.encode()
            assert headers[b'host'] == f'{HOST}:{port}'.encode()
            assert headers[b'connection'] == b'close'
            assert headers.get(b'authorization') == (f'Bearer {KEY}'.encode() if auth == 'bearer' else None)
            assert headers.get(b'x-api-key') == (KEY.encode() if auth == 'anthropic_key' else None)
            assert headers.get(b'anthropic-version') == (b'2023-06-01' if manifest == ANTHROPIC_CHAT else None)
            assert len(body) and calls == [(HOST, port)] and names == [HOST]
            assert safe_dials == [('dial', LOCAL, port), ('connected', LOCAL, port)]

    run(check())


def test_real_local_private_lan_and_external_classification(isolated, monkeypatch, pki, safe_dials):
    context, ca = pki

    async def check():
        for destination, trust in [(LAN, 'local'), (EXTERNAL, 'external')]:
            dns(monkeypatch, (destination,))
            async with observed(address=destination, tls=context, answer=answer(chat_reply(OPENAI_CHAT, 'ok').content)) as (port, wire):
                connector = EgressConnector(ca_file=ca)
                wrong = 'external' if trust == 'local' else 'local'
                for kind, traffic in [(wrong, Traffic.PUBLIC), ('external', Traffic.CONFIDENTIAL)]:
                    with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                        await invoke(OPENAI_CHAT, CHAT, attempt(connector, record(port, trust=kind, networks=(destination,)),
                                                              traffic=traffic))
                assert not wire
                route = record(port, trust=trust, networks=(destination,), auth='bearer')
                assert (await invoke(OPENAI_CHAT, CHAT, attempt(connector, route, traffic=Traffic.PUBLIC))).text == 'ok'
                assert len(wire) == 1
                assert [v[:2] for v in safe_dials if v[2] == port] == [('dial', destination), ('connected', destination)]

    run(check())


@pytest.mark.parametrize('manifest,auth,header,value', [
    (OPENAI_CHAT, 'bearer', b'authorization', f'Bearer {KEY}'.encode()),
    (ANTHROPIC_CHAT, 'anthropic_key', b'x-api-key', KEY.encode()),
])
def test_approved_private_lan_http_sends_exact_auth_only_to_approved_peer(
        isolated, monkeypatch, safe_dials, manifest, auth, header, value):
    async def check():
        async with observed(address=LAN, answer=answer(chat_reply(manifest, 'ok').content)) as (port, wire):
            connector = EgressConnector()
            route = record(port, scheme='http', manifest=manifest, auth=auth, networks=(LAN, EXTERNAL))
            calls = dns(monkeypatch, (LAN, EXTERNAL))
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                await invoke(manifest, CHAT, attempt(connector, route))
            assert calls == [(HOST, port)] and not safe_dials and not wire
            calls = dns(monkeypatch, (LAN,))
            assert (await invoke(manifest, CHAT, attempt(connector, route))).text == 'ok'
            (line, headers, _), = wire
            assert line == f'POST /team/v1/{manifest.path} HTTP/1.1'.encode()
            assert headers[header] == value
            assert ({b'authorization', b'x-api-key'} & headers.keys()) == {header}
            assert calls == [(HOST, port)]
            assert safe_dials == [('dial', LAN, port), ('connected', LAN, port)]

    run(check())


@pytest.mark.parametrize('bad', ['127.0.0.2', '169.254.169.254', '0.0.0.0', '100.64.0.1', '224.0.0.1',
                                 '::ffff:127.0.0.1', 'fe80::1', '8.8.8.8'])
def test_mixed_dns_answers_fail_without_tcp(monkeypatch, safe_dials, bad):
    calls = dns(monkeypatch, (LOCAL, bad))

    async def check():
        async with observed() as (port, wire):
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                await invoke(OPENAI_CHAT, CHAT, attempt(EgressConnector(), record(port, scheme='http')))
            assert calls == [(HOST, port)] and not safe_dials and not wire

    run(check())


def test_failed_first_approved_address_never_falls_back(monkeypatch, safe_dials):
    calls = dns(monkeypatch, ('127.0.0.2', LOCAL))

    async def check():
        # Bind the same port on .2, but don't listen; fixture owns the closed destination.
        async with observed() as (port, wire):
            with socket.socket() as refuser:
                refuser.bind(('127.0.0.2', port))
                with pytest.raises(AdapterError, match=Failure.TRANSPORT):
                    await invoke(OPENAI_CHAT, CHAT, attempt(EgressConnector(),
                                 record(port, scheme='http', networks=('127.0.0.0/8',))))
            assert not wire and calls == [(HOST, port)] and safe_dials == [('dial', '127.0.0.2', port)]

    run(check())


def test_audience_policy_pin_and_fence_denials(monkeypatch, pki, safe_dials):
    calls = dns(monkeypatch, (LOCAL,))
    context, ca = pki

    async def check():
        async with observed(tls=context) as (port, wire):
            connector = EgressConnector(ca_file=ca)
            pin, policy, key = record(port, auth='bearer')
            checks = [
                (pin, None, key), (pin, policy, None),
                (pin, replace(policy, forwarding=Forwarding.EXTERNAL), key),
                (pin, policy, replace(key, ref=replace(key.ref, version=6))),
                (pin, policy, replace(key, ref=replace(key.ref, identity=uuid4()))),
                (pin, policy, replace(key, audience=replace(key.audience, base_url=pin.connection.base_url + '/other'))),
                (pin, policy, replace(key, audience=replace(key.audience, auth='anthropic_key'))),
                (pin, policy, replace(key, audience=replace(key.audience, trust='external'))),
                (pin, policy, replace(key, audience=replace(key.audience, endpoint=pin.endpoint.model_copy(update={'version': 2})))),
                (pin.model_copy(update={'operation': OPENAI_DENSE.operation}), policy, key),
                (pin.model_copy(update={'endpoint': pin.endpoint.model_copy(update={'version': 2})}), policy, key),
                (pin, policy, replace(key, audience=replace(key.audience,
                     base_url=pin.connection.base_url.replace('https://', 'http://', 1)))),
                record(port, auth='bearer', scheme='http', trust='external'),
            ]
            keyless, none_policy, _ = record(port)
            checks.append((keyless, none_policy, key))
            for route in checks:
                with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                    attempt(connector, route)
            seen = []

            async def no(*_):
                return False

            async def stale(pin_at_fence, traffic, approval, address):
                seen.append((pin_at_fence, traffic, approval, address))
                return len(seen) < 3

            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                await invoke(OPENAI_CHAT, CHAT, attempt(connector, (pin, policy, key), authorize=no))
            assert not calls and not safe_dials and not wire
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                await invoke(OPENAI_CHAT, CHAT, attempt(connector, (pin, policy, key), authorize=stale))
            assert seen == ([(pin, Traffic.SYNTHETIC, policy, None)]
                            + [(pin, Traffic.SYNTHETIC, policy, ip.ip_address(LOCAL))] * 2)
            assert safe_dials == [('dial', LOCAL, port), ('connected', LOCAL, port)] and not wire

    run(check())


@pytest.mark.parametrize('hostname,trust_issuer', [('wrong.invalid', True), (HOST, False)])
def test_tls_denial_never_sends_http(monkeypatch, pki, safe_dials, hostname, trust_issuer):
    dns(monkeypatch, (LOCAL,))
    context, ca = pki
    monkeypatch.setenv('SSL_CERT_FILE', str(ca))  # Not an implicit trust grant.

    async def check():
        async with observed(tls=context) as (port, wire):
            with pytest.raises(AdapterError, match=Failure.EGRESS_TLS) as denied:
                await invoke(OPENAI_CHAT, CHAT, attempt(EgressConnector(ca_file=ca if trust_issuer else None),
                             record(port, host=hostname, auth='bearer')))
            assert denied.value.__context__ is None and not wire
            assert safe_dials == [('dial', LOCAL, port), ('connected', LOCAL, port)]

    run(check())


@pytest.mark.parametrize('scheme', ['http', 'https'])
def test_redirect_and_ambient_proxy_never_reach_sink(monkeypatch, pki, safe_dials, caplog, tmp_path, scheme):
    calls = dns(monkeypatch, (LOCAL,))
    context, ca = pki
    caplog.set_level(logging.DEBUG)
    keylog = tmp_path / 'unused-tls-keylog'
    monkeypatch.setenv('SSLKEYLOGFILE', str(keylog))

    async def check():
        async with observed() as (sink_port, sink):
            for name in ('http_proxy', 'https_proxy', 'all_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY'):
                monkeypatch.setenv(name, f'http://{LOCAL}:{sink_port}')
            monkeypatch.setenv('NO_PROXY', '')
            redirect = f'Location: http://{LOCAL}:{sink_port}/redirect\r\n'.encode()
            async with observed(tls=context if scheme == 'https' else None, answer=answer(b'remote-diagnostic-marker', status=b'307 Temporary Redirect',
                                                           extras=redirect)) as (port, wire):
                with pytest.raises(AdapterError, match=Failure.HTTP_STATUS) as denied:
                    await invoke(OPENAI_CHAT, CHAT, attempt(EgressConnector(ca_file=ca),
                                                               record(port, auth='bearer', scheme=scheme)))
                assert str(denied.value) == Failure.HTTP_STATUS and denied.value.__context__ is None
                assert calls == [(HOST, port)] and len(wire) == 1 and not sink
                assert safe_dials == [('dial', LOCAL, port), ('connected', LOCAL, port)]
                assert not {'forwarded', 'x-forwarded-for', 'proxy-authorization'} & {k.decode() for k in wire[0][1]}

    run(check())
    assert not keylog.exists()
    assert not any(x in caplog.text for x in (HOST, KEY, 'remote-diagnostic-marker', 'Здравствуйте'))


def test_numeric_loopback_sse_success_without_dns(monkeypatch, safe_dials):
    calls = dns(monkeypatch, ())

    async def check():
        async with observed(answer=answer(b''.join(stream_frames(OPENAI_CHAT)), media=b'text/event-stream')) as (port, wire):
            route = record(port, host=LOCAL, scheme='http')
            async with stream_chat(OPENAI_CHAT, CHAT, attempt(EgressConnector(), route, traffic=Traffic.CONFIDENTIAL)) as events:
                values = [event async for event in events]
            assert [v.text for v in values[:-1]] == ['Привет', '!']
            assert values[-1].result.finish == 'stop'
            assert len(wire) == 1 and not calls and safe_dials == [('dial', LOCAL, port), ('connected', LOCAL, port)]

    run(check())


@pytest.mark.parametrize('stall', ['dns', 'tls', 'headers', 'drip'])
def test_single_deadline_spans_wire_and_dns(monkeypatch, safe_dials, stall):
    context = None
    calls = dns(monkeypatch, (LOCAL,))
    if stall == 'dns':
        async def hold(*args, **kwargs):
            calls.append('held')
            await asyncio.Event().wait()
        monkeypatch.setattr(egress, '_resolve', hold)

    async def check():
        closed = asyncio.Event()
        if stall == 'tls':
            async def no_handshake(reader, writer):
                await reader.read()
                closed.set()
                writer.transport.abort()
            listener = await asyncio.start_server(no_handshake, LOCAL, 0)
        else:
            async def behavior(reader, writer):
                if stall == 'drip':
                    writer.write(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100\r\n\r\n')
                    for i in range(10):
                        writer.write(b' ')
                        await writer.drain()
                        await asyncio.sleep(.035)
                await reader.read()
                closed.set()
            listener = None
        if listener is not None:
            async with listener:
                port = listener.sockets[0].getsockname()[1]
                route = record(port, ms=150)
                with pytest.raises(AdapterError, match=Failure.TIMEOUT):
                    await asyncio.wait_for(invoke(OPENAI_CHAT, CHAT, attempt(EgressConnector(), route)), timeout=2)
                await asyncio.wait_for(closed.wait(), timeout=1)
                assert safe_dials == [('dial', LOCAL, port), ('connected', LOCAL, port)]
        else:
            async with observed(tls=context, behavior=behavior) as (port, wire):
                route = record(port, ms=150, scheme='http')
                with pytest.raises(AdapterError, match=Failure.TIMEOUT):
                    await asyncio.wait_for(invoke(OPENAI_CHAT, CHAT, attempt(EgressConnector(), route)), timeout=2)
                assert len(wire) == (0 if stall == 'dns' else 1)
                assert len(safe_dials) == (0 if stall == 'dns' else 2)
                if stall == 'headers':
                    await asyncio.wait_for(closed.wait(), timeout=1)
        assert len(calls) == 1

    run(check())


@pytest.mark.parametrize('mode', ['idle', 'cancel'])
def test_stream_idle_deadline_and_cancel_close_socket(safe_dials, mode):
    async def check():
        closed = asyncio.Event()

        async def behavior(reader, writer):
            headers = b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\r\n'
            writer.write(headers + b''.join(stream_frames(OPENAI_CHAT)[:3 if mode == 'idle' else 2]))
            await writer.drain()
            assert await reader.read() == b''
            closed.set()

        async with observed(behavior=behavior) as (port, wire):
            route = record(port, host=LOCAL, scheme='http', ms=250 if mode == 'idle' else 3000)
            entered = asyncio.Event()

            async def consume():
                async with stream_chat(OPENAI_CHAT, CHAT, attempt(EgressConnector(), route)) as events:
                    assert (await anext(events)).text == 'Привет'
                    entered.set()
                    if mode == 'idle':
                        # Wait for the wire to close without advancing the iterator.
                        await asyncio.wait_for(closed.wait(), timeout=1)
                        with pytest.raises(AdapterError, match=Failure.TIMEOUT):
                            await anext(events)
                    else:
                        await anext(events)

            task = asyncio.create_task(consume())
            await asyncio.wait_for(entered.wait(), timeout=1)
            if mode == 'cancel':
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            else:
                await task
            await asyncio.wait_for(closed.wait(), timeout=1)
            assert len(wire) == 1 and safe_dials == [('dial', LOCAL, port), ('connected', LOCAL, port)]

    run(check())


@pytest.mark.parametrize('case,code', [('headers', Failure.RESPONSE_LIMIT), ('declared', Failure.RESPONSE_LIMIT),
                                        ('chunked', Failure.RESPONSE_LIMIT), ('framing', Failure.RESPONSE_LIMIT),
                                        ('sse', Failure.RESPONSE_LIMIT),
                                        ('event', Failure.RESPONSE_LIMIT), ('compression', Failure.PROTOCOL)])
def test_response_limits_and_no_decompression(safe_dials, case, code):
    async def check():
        stream = case in ('sse', 'event')
        media = b'text/event-stream' if stream else b'application/json'
        if case == 'headers':
            raw = answer(extras=b'X-Fixture: item\r\n' * 70)
        elif case == 'declared':
            raw = b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n' % (BODY_BYTES + 1)
        elif case == 'compression':
            raw = answer(b'non-compressed fixture', extras=b'Content-Encoding: gzip\r\n')
        elif case == 'event':
            raw = answer(b'data: ' + b'x' * EVENT_BYTES, media=media)
        elif case == 'framing':
            raw = (b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n'
                   + (b'1;fixture=' + b'x' * 8192 + b'\r\n \r\n') * 550 + b'0\r\n\r\n')
        else:
            data = (b':\n\n' * (STREAM_BYTES // 3 + 1)) if stream else b' ' * (BODY_BYTES + 1)
            raw = (b'HTTP/1.1 200 OK\r\nContent-Type: ' + media + b'\r\nTransfer-Encoding: chunked\r\n\r\n'
                   + b'%x\r\n' % len(data) + data + b'\r\n0\r\n\r\n')
        async with observed(answer=raw) as (port, wire):
            route = record(port, host=LOCAL, scheme='http', ms=4000)
            one = attempt(EgressConnector(), route)
            with pytest.raises(AdapterError, match=code) as failure:
                if stream:
                    async with stream_chat(OPENAI_CHAT, CHAT, one) as events:
                        _ = [event async for event in events]
                else:
                    await invoke(OPENAI_CHAT, CHAT, one)
            assert failure.value.__context__ is None
            assert len(wire) == 1 and safe_dials == [('dial', LOCAL, port), ('connected', LOCAL, port)]

    run(check())


def test_approved_ascii_hostname_is_dns_sni_and_host_identity(monkeypatch, pki, safe_dials):
    calls = dns(monkeypatch, (LOCAL,))
    context, ca = pki
    names = []
    context.set_servername_callback(lambda ssl_obj, name, ctx: names.append(name))

    async def check():
        async with observed(tls=context, answer=answer(chat_reply(OPENAI_CHAT, 'ok').content)) as (port, wire):
            connector = EgressConnector(ca_file=ca)
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                attempt(connector, record(port, host='xn--abc.invalid', auth='bearer'))
            assert not calls and not safe_dials and not wire
            route = record(port, host=ALABEL, auth='bearer')
            assert (await invoke(OPENAI_CHAT, CHAT, attempt(connector, route))).text == 'ok'
            assert calls == [(ALABEL, port)] and names == [ALABEL]
            assert len(wire) == 1 and wire[0][1][b'host'] == f'{ALABEL}:{port}'.encode()
            assert safe_dials == [('dial', LOCAL, port), ('connected', LOCAL, port)]

    run(check())


def test_real_resolver_and_tls_failure_do_not_log_endpoint_in_asyncio_debug(monkeypatch, pki, caplog, safe_dials):
    context, ca = pki
    native = socket.getaddrinfo
    calls = []

    def system_resolver(host, port, **kwargs):
        assert host == 'localhost'
        calls.append(host)
        return native(host, port, family=socket.AF_INET, **kwargs)

    monkeypatch.setattr(socket, 'getaddrinfo', system_resolver)
    caplog.set_level(logging.DEBUG)

    async def check():
        async with observed(tls=context) as (port, wire):
            route = record(port, host='localhost', auth='bearer')
            with pytest.raises(AdapterError, match=Failure.EGRESS_TLS) as denied:
                await invoke(OPENAI_CHAT, CHAT, attempt(EgressConnector(ca_file=ca), route))
            assert not wire and calls == ['localhost']
            assert denied.value.__context__ is None
            assert safe_dials == [('dial', LOCAL, port), ('connected', LOCAL, port)]

    asyncio.run(check(), debug=True)
    # The observer also runs in this loop; its server startup/accept logs are not connector diagnostics.
    client_log = '\n'.join(r.getMessage() for r in caplog.records
                           if r.funcName not in {'_start_serving', '_accept_connection', 'start_server'})
    assert not any(x in client_log for x in ('localhost', HOST, LOCAL, KEY, 'Здравствуйте', 'CertificateError'))


@pytest.mark.parametrize('bad,trust', [(LOCAL, 'external'), (LAN, 'external'), ('169.254.169.254', 'local'),
                                      ('100.64.0.1', 'local'), ('0.0.0.0', 'local'), ('224.0.0.1', 'external'),
                                      ('::ffff:127.0.0.1', 'local'), ('::ffff:93.184.216.34', 'external'),
                                      ('fe80::1', 'local'), ('192.88.99.1', 'external'), ('2002::1', 'external'),
                                      ('93.184.216.34', 'local')])
def test_network_approval_cannot_override_address_class(monkeypatch, safe_dials, bad, trust):
    calls = dns(monkeypatch, (bad,))

    async def check():
        async with observed() as (port, wire):
            route = record(port, trust=trust, networks=(bad,))
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                await invoke(OPENAI_CHAT, CHAT, attempt(EgressConnector(), route))
            assert calls == [(HOST, port)] and not safe_dials and not wire

    run(check())
