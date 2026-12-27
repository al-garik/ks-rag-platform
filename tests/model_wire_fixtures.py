"""Loopback provider and test PKI fixtures for the maintained transport."""

import asyncio
import ipaddress as ip
import os
import socket
import ssl
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.x509.oid import NameOID
from pydantic import SecretStr

from backend.app.model_adapters.adapters import OPENAI_CHAT
from backend.app.model_registry.custody import CredentialRef
from backend.app.model_registry.egress import Audience, AudienceCredential, EgressApproval, Forwarding
from backend.app.model_registry.endpoints import EndpointConfig
from backend.app.model_registry.resolution import AdapterRef, BindingPin, ChatSettings, RevisionRef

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
