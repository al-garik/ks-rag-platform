"""Server-only transport. The Gateway owns durable send authority."""

import asyncio
import ipaddress as ip
import socket
import ssl
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import certifi
import h11
from urllib.parse import urlsplit

import httpx
from anyio import BrokenResourceError, EndOfStream
from anyio.abc import ByteStream
from anyio.streams.tls import TLSStream
from pydantic import SecretStr

from ..identity.crypto import Invalid
from ..model_adapters import MANIFESTS, AdapterError, ApprovedAttempt, Failure
from ..model_adapters.adapters import CONTROL_MANIFESTS
from ..model_adapters.wire import BODY_BYTES, REQUEST_BYTES, STREAM_BYTES, AuthMode
from . import custody
from .endpoints import base_prefix
from .resolution import BindingPin, ControlPlanePin, RevisionRef

Address = ip.IPv4Address | ip.IPv6Address
Network = ip.IPv4Network | ip.IPv6Network
_LOCAL = tuple(map(ip.ip_network, ('127.0.0.0/8', '10.0.0.0/8', '172.16.0.0/12',
                                   '192.168.0.0/16', '::1/128', 'fc00::/7')))
_EXTERNAL_V6 = ip.ip_network('2000::/3')
_SPECIAL_V6 = tuple(map(ip.ip_network, ('2001::/23', '2002::/16', '3fff::/20')))
_SPECIAL_V4 = tuple(map(ip.ip_network, ('192.0.0.0/24', '192.88.99.0/24')))
_MAX_ANSWERS = 32
_HEADER_BYTES = 16 * 1024
_HEADER_COUNT = 64
_READ_BYTES = 8 * 1024
_FRAMING_BYTES = 128 * 1024


class Traffic(StrEnum):
    SYNTHETIC = 'synthetic'
    PUBLIC = 'public'
    CONFIDENTIAL = 'confidential'


class Forwarding(StrEnum):
    LOCAL_ONLY = 'local-only'  # Trusted operator attestation, not a network inference.
    EXTERNAL = 'external'


@dataclass(frozen=True, slots=True)
class Audience:
    endpoint: RevisionRef
    base_url: str
    trust: str
    auth: AuthMode


@dataclass(frozen=True, slots=True)
class EgressApproval:
    """Independent, trusted operator policy; never derive from a pin or user input."""

    audience: Audience
    networks: tuple[Network, ...]
    forwarding: Forwarding


@dataclass(frozen=True, slots=True)
class AudienceCredential:
    """Provided by trusted custody code, with metadata from the credential's own record."""

    audience: Audience
    ref: custody.CredentialRef
    secret: SecretStr = field(repr=False)


# Future caller checks current actor/operation, revisions, policy and eligibility
# before DNS (no address), before connect and before HTTP handoff. This callback
# is a check, never the issuer of a new attempt.
Authorize = Callable[[BindingPin | ControlPlanePin, Traffic, EgressApproval, Address | None], Awaitable[bool]]


def _address_allowed(address: Address, approval: EgressApproval) -> bool:
    if not any(address in network for network in approval.networks):
        return False
    if approval.audience.trust == 'local':
        return any(address in network for network in _LOCAL)
    if approval.audience.trust != 'external' or not address.is_global or address.is_multicast:
        return False
    if address.version == 4:
        return not any(address in network for network in _SPECIAL_V4)
    return address in _EXTERNAL_V6 and not any(address in network for network in _SPECIAL_V6)


def literal_destination_allowed(approval: EgressApproval) -> bool:
    # DNS names still require independent resolution/address checks at send time.
    host = urlsplit(approval.audience.base_url).hostname
    try:
        address = ip.ip_address(host)
    except ValueError:
        return True
    return _address_allowed(address, approval)


async def _resolve(host: str, port: int) -> tuple[Address, ...]:
    try:
        return (ip.ip_address(host),)
    except ValueError:
        pass
    # Use the system resolver without asyncio's hostname/address debug logger.
    rows = await asyncio.to_thread(socket.getaddrinfo, host, port, type=socket.SOCK_STREAM,
                                   proto=socket.IPPROTO_TCP)
    if not 1 <= len(rows) <= _MAX_ANSWERS:
        raise AdapterError(Failure.EGRESS_DENIED)
    addresses = []
    for family, _, _, _, sockaddr in rows:
        if (family not in (socket.AF_INET, socket.AF_INET6) or sockaddr[1] != port
                or (family == socket.AF_INET6 and (sockaddr[2:] != (0, 0) or '%' in sockaddr[0]))):
            raise AdapterError(Failure.EGRESS_DENIED)
        addresses.append(ip.ip_address(sockaddr[0]))
    return tuple(addresses)


def forwarding_allowed(trust: str, forwarding: Forwarding, traffic: Traffic) -> bool:
    return ((trust == 'local' and forwarding is Forwarding.LOCAL_ONLY)
            or (trust == 'external' and forwarding is Forwarding.EXTERNAL and traffic is not Traffic.CONFIDENTIAL))


class EgressConnector:
    """One direct HTTP/1.1 connection per attempt. No proxy, redirects or retry."""

    def __init__(self, *, ca_file: Path | None = None):
        # Do not use create_default_context (ambient CA paths and TLS key logging).
        # A custom CA file is process-owned policy, not endpoint configuration.
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.hostname_checks_common_name = False
            context.load_verify_locations(cafile=ca_file if ca_file is not None else certifi.where())
        except (OSError, ValueError):
            context = None
        if context is None:
            raise AdapterError(Failure.EGRESS_TLS)
        self._tls = context

    def attempt(self, pin: BindingPin | ControlPlanePin, *, traffic: Traffic, approval: EgressApproval | None,
                credential: AudienceCredential | None, authorize: Authorize,
                before_send: Authorize | None = None) -> ApprovedAttempt:
        config = pin.connection
        audience = Audience(pin.endpoint, config.base_url, config.trust, config.auth)
        try:
            canonical = base_prefix(config.base_url, config.trust)
        except Invalid:
            canonical = None
        control = type(pin) is ControlPlanePin
        manifests = CONTROL_MANIFESTS if control else MANIFESTS
        method = "GET" if control else "POST"
        manifest = next((entry for entry in manifests if
                         (entry.id, entry.version, entry.path, entry.operation) ==
                         (pin.adapter.id, pin.adapter.version, pin.adapter.path, pin.operation)), None)
        if (approval is None or approval.audience != audience or not approval.networks
                or not isinstance(traffic, Traffic) or not callable(authorize)
                or (control and before_send is None)
                or (control and pin.operation == "tei-info" and config.trust != "local")
                or canonical != config.base_url or manifest is None or config.auth not in manifest.auth_modes
                or type(config.transport_ms) is not int or not 1 <= config.transport_ms <= 900_000
                or not forwarding_allowed(config.trust, approval.forwarding, traffic)):
            raise AdapterError(Failure.EGRESS_DENIED)
        if config.auth == 'none':
            if credential is not None or pin.credential is not None:
                raise AdapterError(Failure.EGRESS_DENIED)
        # base_prefix requires HTTPS for external routes. Local HTTP is an explicit
        # scheme in the independently approved audience and the exact credential audience.
        elif (credential is None or pin.credential is None or credential.audience != audience
              or credential.ref != pin.credential or credential.ref.identity != pin.endpoint.id):
            raise AdapterError(Failure.EGRESS_DENIED)
        url = httpx.URL(config.base_url + '/' + manifest.path)
        host = url.raw_host.decode('ascii')  # Do not let HTTPX decode an A-label for DNS or TLS.
        try:
            # Validate A-labels without ever using the decoded value as an identity.
            _ = url.host
        except ValueError:
            host = None
        if host is None:
            raise AdapterError(Failure.EGRESS_DENIED)
        transport = _DirectTransport(url, host, self._tls, pin, approval, traffic, method, authorize,
                                     before_send if before_send is not None else authorize)
        return ApprovedAttempt(transport, base_url=config.base_url, path=manifest.path,
                               auth=config.auth, secret=credential.secret if credential else None, method=method)


class _DirectTransport(httpx.AsyncBaseTransport):
    def __init__(self, url, host, tls, pin, approval, traffic, method, authorize, before_send):
        self._url, self._host, self._tls, self._pin = url, host, tls, pin
        self._approval, self._traffic, self._authorize = approval, traffic, authorize
        self._method, self._before_send = method, before_send
        self._used = False

    async def _fence(self, address, *, final=False):
        try:
            check = self._before_send if final else self._authorize
            permitted = await check(self._pin, self._traffic, self._approval, address)
        except Exception:
            permitted = False
        if permitted is not True:
            raise AdapterError(Failure.EGRESS_DENIED)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if self._used:
            raise AdapterError(Failure.ATTEMPT_USED)
        self._used = True
        if request.method != self._method or request.url != self._url:
            raise AdapterError(Failure.EGRESS_DENIED)
        # Rebuild HTTP framing; there is no request-level proxy, Host override,
        # forwarding headers, Expect, transfer encoding, or arbitrary options.
        headers = [(b'host', self._url.netloc), (b'connection', b'close'),
                   (b'content-length', str(len(request.content)).encode('ascii'))]
        if len(request.content) > REQUEST_BYTES:
            raise AdapterError(Failure.INVALID_REQUEST)
        allowed = {b'content-type', b'accept', b'accept-encoding', b'anthropic-version',
                   {'bearer': b'authorization', 'anthropic_key': b'x-api-key', 'none': b''}[
                       self._pin.connection.auth]}
        headers.extend((name.lower(), value) for name, value in request.headers.raw if name.lower() in allowed)
        machine = h11.Connection(h11.CLIENT, max_incomplete_event_size=_HEADER_BYTES)
        message = machine.send(h11.Request(method=self._method.encode('ascii'),
                                           target=self._url.raw_path, headers=headers))
        data = machine.send(h11.Data(data=request.content)) if request.content else None
        final = machine.send(h11.EndOfMessage())
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._pin.connection.transport_ms / 1000
        sock = watchdog = None
        handed_to_stream = False
        try:
            async with asyncio.timeout_at(deadline):
                port = self._url.port or (443 if self._url.scheme == 'https' else 80)
                await self._fence(None)
                addresses = await _resolve(self._host, port)
                if not addresses or not all(_address_allowed(addr, self._approval) for addr in addresses):
                    raise AdapterError(Failure.EGRESS_DENIED)
                address = addresses[0]  # No failover or second lookup.
                await self._fence(address)
                sock = socket.socket(socket.AF_INET if address.version == 4 else socket.AF_INET6,
                                     socket.SOCK_STREAM)
                sock.setblocking(False)
                await loop.sock_connect(sock, (str(address), port))
                peer = sock.getpeername()
                if ip.ip_address(peer[0]) != address or peer[1] != port:
                    raise AdapterError(Failure.EGRESS_DENIED)
                stream = _Socket(loop, sock)
                watchdog = loop.call_at(deadline, stream.expire)
                if self._url.scheme == 'https':
                    # No asyncio SSLProtocol debug trace with hostname-rich TLS errors.
                    stream = await TLSStream.wrap(stream, hostname=self._host, ssl_context=self._tls,
                                                  standard_compatible=False)
                await self._fence(address, final=True)
                _check_deadline(deadline)
                await stream.send(message)
                if data:
                    await stream.send(data)
                if final:
                    await stream.send(final)
                limit = STREAM_BYTES if request.headers['accept'] == 'text/event-stream' else BODY_BYTES
                body = _Body(machine, stream, sock, watchdog, deadline, limit)
                response = await body.next_event()
                _check_deadline(deadline)
                if not isinstance(response, h11.Response):
                    # No 1xx, upgrades or tunnels.
                    raise AdapterError(Failure.PROTOCOL)
                headers = list(response.headers)
                if (len(headers) > _HEADER_COUNT or
                        sum(len(k) + len(v) + 4 for k, v in headers) > _HEADER_BYTES):
                    raise AdapterError(Failure.RESPONSE_LIMIT)
                if 200 <= response.status_code < 300:
                    for key, value in headers:
                        if key == b'content-length' and (len(value) > 10 or int(value) > limit):
                            raise AdapterError(Failure.RESPONSE_LIMIT)
                result = httpx.Response(response.status_code, headers=headers, stream=body,
                                        extensions={"model_deadline_check": body.check_deadline})
            handed_to_stream = True
            return result
        except TimeoutError:
            code = Failure.TIMEOUT
        except ssl.SSLError:
            code = Failure.EGRESS_TLS
        except h11.ProtocolError:
            code = Failure.PROTOCOL
        except (OSError, ValueError, BrokenResourceError, EndOfStream):
            code = Failure.TRANSPORT
        finally:
            if not handed_to_stream:
                if watchdog is not None:
                    watchdog.cancel()
                if sock is not None:
                    sock.close()
        raise AdapterError(code)


def _check_deadline(deadline):
    if asyncio.get_running_loop().time() >= deadline:
        raise AdapterError(Failure.TIMEOUT)


class _Socket(ByteStream):
    """The already connected numeric socket; TLS cannot issue extra connects."""

    def __init__(self, loop, sock):
        self.loop, self.sock = loop, sock
        self._active = False

    def expire(self):
        if not self._active:
            self.sock.close()
            return
        # When the loop still owns selector callbacks for this descriptor,
        # wake pending I/O without releasing the fd for reuse before cleanup.
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    async def receive(self, max_bytes=_READ_BYTES):
        self._active = True
        try:
            data = await self.loop.sock_recv(self.sock, min(max_bytes, _READ_BYTES))
        finally:
            self._active = False
        if not data:
            raise EndOfStream
        return data

    async def send(self, item):
        self._active = True
        try:
            await self.loop.sock_sendall(self.sock, item)
        finally:
            self._active = False

    async def send_eof(self):
        self.sock.shutdown(socket.SHUT_WR)

    async def aclose(self):
        self.sock.close()


class _Body(httpx.AsyncByteStream):
    def __init__(self, machine, stream, sock, watchdog, deadline, limit):
        self._machine, self._stream, self._sock = machine, stream, sock
        self._watchdog, self._deadline, self._limit = watchdog, deadline, limit
        self._wire_left = limit + _FRAMING_BYTES

    def check_deadline(self):
        _check_deadline(self._deadline)

    async def next_event(self):
        while (event := self._machine.next_event()) is h11.NEED_DATA:
            try:
                chunk = await self._stream.receive(_READ_BYTES)
            except EndOfStream:
                chunk = b''
            self._wire_left -= len(chunk)
            if self._wire_left < 0:
                raise AdapterError(Failure.RESPONSE_LIMIT)
            self._machine.receive_data(chunk)
        return event

    async def __aiter__(self):
        remaining = self._limit
        try:
            while True:
                self.check_deadline()
                async with asyncio.timeout_at(self._deadline):
                    event = await self.next_event()
                self.check_deadline()
                if isinstance(event, h11.EndOfMessage) and not event.headers:
                    return
                if not isinstance(event, h11.Data):
                    raise AdapterError(Failure.PROTOCOL)
                remaining -= len(event.data)
                if remaining < 0:
                    raise AdapterError(Failure.RESPONSE_LIMIT)
                yield bytes(event.data)
        except TimeoutError:
            code = Failure.TIMEOUT
        except h11.ProtocolError:
            code = Failure.PROTOCOL
        except (OSError, BrokenResourceError):
            code = Failure.TRANSPORT
        raise AdapterError(code)

    async def aclose(self):
        self._watchdog.cancel()
        self._sock.close()  # Local close is never a provider termination receipt.
