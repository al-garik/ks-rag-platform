"""Pinned HTTPX transport for managed Gateway operations.

httpcore owns HTTP/1.1 framing, and AnyIO owns socket/TLS I/O. This module owns
attempt policy and lifetime, not provider payloads or database state.
"""

import asyncio
import ipaddress
import logging
import re
import ssl
from collections.abc import Awaitable, Callable
from contextlib import contextmanager, suppress
from contextvars import ContextVar

import certifi
import h11
import httpcore
import httpx

from ..model_adapters.wire import BODY_BYTES, REQUEST_BYTES, STREAM_BYTES, AdapterError, Failure
from .egress import (
    _FRAMING_BYTES, _HEADER_BYTES, _HEADER_COUNT, _READ_BYTES, _address_allowed, _resolve, Address,
    EgressApproval,
)


_private_exchange = ContextVar('model_private_http_exchange', default=False)


class _PrivateExchange(logging.Filter):
    def filter(self, record):
        return not _private_exchange.get()


# HTTPX logs request URLs, httpcore logs raw headers, and asyncio debug logs peers.
# Retain ordinary developer/other-client logs outside this managed exchange.
for _logger_name in ('httpx', 'httpx2', 'httpcore.http11', 'asyncio', 'openai._base_client', 'anthropic._base_client', 'anthropic._client'):
    logging.getLogger(_logger_name).addFilter(_PrivateExchange())
_AUTH_HEADERS = {'none': None, 'bearer': b'authorization', 'anthropic_key': b'x-api-key', 'azure_key': b'api-key', 'gemini_key': b'x-goog-api-key'}
_OWNED_VALUE = re.compile(rb'[\x20-\x7e]{1,2048}')
_CORE_ERRORS = (httpcore.NetworkError, httpcore.ProtocolError, httpcore.TimeoutException,
                httpcore.UnsupportedProtocol, httpcore.ConnectionNotAvailable)


@contextmanager
def private_provider_logs():
    token = _private_exchange.set(True)
    try:
        yield
    finally:
        _private_exchange.reset(token)


def managed_tls_context():
    # Explicit trust roots; do not read ambient CA variables or TLS keylog.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.hostname_checks_common_name = False
    context.load_verify_locations(cafile=certifi.where())
    return context


class _PinnedWire(httpcore.AsyncNetworkStream):
    def __init__(self, owner, stream, address):
        self.owner, self.stream, self.address = owner, stream, address
        self.received = 0
        self.closed = False

    async def read(self, max_bytes, timeout=None):
        self.owner.check_deadline()
        chunk = await self.stream.read(min(max_bytes, _READ_BYTES), timeout=timeout)
        self.received += len(chunk)
        if self.received > self.owner.body_limit + _FRAMING_BYTES:
            raise AdapterError(Failure.RESPONSE_LIMIT)
        return chunk

    async def write(self, buffer, timeout=None):
        if not buffer:
            return
        self.owner.check_deadline()
        if not self.owner.started:
            await self.owner._fence(self.address, final=True)
            self.owner.check_deadline()
            if self.closed or self.owner._closed:
                raise AdapterError(Failure.ATTEMPT_USED)
            self.owner.started = True
        await self.stream.write(buffer, timeout=timeout)

    async def aclose(self):
        if not self.closed:
            self.closed = True
            await self.stream.aclose()

    def get_extra_info(self, info):
        return self.stream.get_extra_info(info)


class _PolicyHTTP11(httpcore.AsyncHTTP11Connection):
    MAX_INCOMPLETE_EVENT_SIZE = _HEADER_BYTES

    async def _receive_event(self, timeout=None):
        # httpcore 1.0.9 consumes informational events and trailers in its
        # higher-level methods. Apply policy at this one pinned extension seam,
        # without parsing HTTP a second time or supplying a framing codec.
        event = await super()._receive_event(timeout=timeout)
        if isinstance(event, h11.InformationalResponse):
            raise AdapterError(Failure.PROTOCOL)
        if isinstance(event, h11.Response):
            wire = self._network_stream
            header_bytes = wire.received - len(self._h11_state.trailing_data[0])
            if header_bytes > _HEADER_BYTES or len(event.headers) > _HEADER_COUNT:
                raise AdapterError(Failure.RESPONSE_LIMIT)
            headers = dict(event.headers)
            encodings = [value.lower() for key, value in event.headers if key == b'content-encoding']
            if encodings not in ([], [b'identity']):
                raise AdapterError(Failure.PROTOCOL)
            if b'content-length' in headers:
                if b'transfer-encoding' in headers:
                    raise AdapterError(Failure.PROTOCOL)
                length = headers[b'content-length']
                if len(length) > 10 or int(length) > wire.owner.body_limit:
                    raise AdapterError(Failure.RESPONSE_LIMIT)
        if isinstance(event, h11.EndOfMessage) and (event.headers or self._h11_state.trailing_data[0]):
            raise AdapterError(Failure.PROTOCOL)
        return event


class _Body(httpx.AsyncByteStream):
    def __init__(self, response, owner):
        self.response, self.owner = response, owner
        self.source = response.aiter_stream().__aiter__()
        self.remaining = owner.body_limit

    async def __aiter__(self):
        while True:
            # Time limits and the logging context must not span a yield into a
            # framework/consumer. SDK draining uses the same body cursor.
            self.owner.check_readable()
            try:
                with private_provider_logs():
                    async with asyncio.timeout_at(self.owner.deadline):
                        data = await anext(self.source)
            except StopAsyncIteration:
                self.owner.check_readable()
                if self.owner._terminal is not None:
                    self.owner._terminal.finish()
                self.owner.body_complete = True
                return
            except (TimeoutError, AdapterError, *_CORE_ERRORS) as error:
                code = _failure(error)
            except asyncio.CancelledError:
                await self.aclose()
                raise
            else:
                self.owner.check_readable()
                self.remaining -= len(data)
                if self.remaining >= 0:
                    if self.owner._terminal is not None:
                        self.owner._terminal.feed(data)
                    yield data
                    continue
                code = Failure.RESPONSE_LIMIT
            await self.aclose()
            raise AdapterError(code)

    async def aclose(self):
        await self.owner.aclose()


def _failure(error):
    if isinstance(error, AdapterError):
        return error.code
    if isinstance(error, (TimeoutError, httpcore.TimeoutException)):
        return Failure.TIMEOUT
    if isinstance(error, (httpcore.ProtocolError, httpcore.UnsupportedProtocol)):
        return Failure.PROTOCOL
    return Failure.TRANSPORT


class _UnsentConnect(Exception):
    pass


class ManagedTransport(httpx.AsyncBaseTransport):
    """One exact, approved HTTP request. Created only by the managed boundary.

    Caller supplies an already resolved canonical target, TLS policy, credential
    headers from server custody and current-policy fences. The selected driver
    supplies the request validator; it does not select a destination or retry.
    """

    def __init__(self, *, target: httpx.URL, method: str, tls: ssl.SSLContext, approval: EgressApproval,
                 deadline: float, fence: Callable[..., Awaitable[bool]], validate: Callable[[bytes], None],
                 owned_headers: tuple[tuple[bytes, bytes], ...] = (), stream: bool = False, terminal=None,
                 retry_unsent: Callable[[], Awaitable[bool]] | None = None):
        base = httpx.URL(approval.audience.base_url)
        if (target.scheme != base.scheme or target.netloc != base.netloc or target.userinfo or target.fragment
                or not target.raw_path.startswith(base.raw_path.rstrip(b'/') + b'/')
                or target.scheme not in ('http', 'https') or method not in ('GET', 'POST')
                or (approval.audience.trust != 'local' and target.scheme != 'https')):
            raise AdapterError(Failure.EGRESS_DENIED)
        auth = approval.audience.auth
        if auth not in _AUTH_HEADERS:
            raise AdapterError(Failure.EGRESS_DENIED)
        auth_header = _AUTH_HEADERS[auth]
        permitted = {auth_header, b'anthropic-version'} if auth == 'anthropic_key' else {auth_header}
        names = {name for name, _ in owned_headers}
        if (len(names) != len(owned_headers) or not names <= permitted or
                (auth_header is not None and auth_header not in names) or
                any(_OWNED_VALUE.fullmatch(value) is None for _, value in owned_headers)):
            raise AdapterError(Failure.EGRESS_DENIED)
        self._target, self._method, self._tls, self._approval = target, method, tls, approval
        self._authorize, self._validate, self._owned_headers = fence, validate, owned_headers
        self.deadline = deadline
        self.body_limit = STREAM_BYTES if stream else BODY_BYTES
        self._media = b'text/event-stream' if stream else b'application/json'
        self._terminal = terminal
        self._retry_unsent = retry_unsent
        self.body_complete = False
        self.status = None
        self._wire = self._watchdog = self._response = self._closer = None
        self._used = self.started = self._closed = False

    @property
    def known_terminal(self):
        # An explicit rejection does not need remote-recovery grace. A proxy
        # timeout or server error may hide continuing upstream work.
        return (self.status == 200 and self.body_complete
                or self.status in {400, 401, 403, 404, 405, 413, 415, 422, 429})

    def check_deadline(self):
        if asyncio.get_running_loop().time() >= self.deadline:
            raise AdapterError(Failure.TIMEOUT)

    def check_readable(self):
        self.check_deadline()
        if self._closed:
            raise AdapterError(Failure.ATTEMPT_USED)

    async def _fence(self, address: Address | None, *, final=False):
        try:
            permitted = await self._authorize(address, final=final)
        except Exception:
            permitted = False
        if permitted is not True:
            raise AdapterError(Failure.EGRESS_DENIED)

    async def _connect(self, origin):
        host, port = origin.host.decode('ascii'), origin.port
        await self._fence(None)
        addresses = await _resolve(host, port)
        if not addresses or not all(_address_allowed(addr, self._approval) for addr in addresses):
            raise AdapterError(Failure.EGRESS_DENIED)
        address = addresses[0]
        await self._fence(address)
        self.check_deadline()
        try:
            stream = await httpcore.AnyIOBackend().connect_tcp(str(address), port)
        except (httpcore.ConnectError, httpcore.ConnectTimeout):
            # No socket was acquired. TLS/peer/policy errors and failures
            # during or after the first write are not retryable here.
            raise _UnsentConnect from None
        self._wire = _PinnedWire(self, stream, address)
        if self._closed:
            await self._wire.aclose()
            raise AdapterError(Failure.ATTEMPT_USED)
        peer = stream.get_extra_info('server_addr')
        if not peer or ipaddress.ip_address(peer[0]) != address or peer[1] != port:
            raise AdapterError(Failure.EGRESS_DENIED)
        if origin.scheme == b'https':
            if not self._tls.check_hostname or self._tls.verify_mode != ssl.CERT_REQUIRED or self._tls.keylog_filename:
                raise AdapterError(Failure.EGRESS_TLS)
            negotiated = None
            try:
                negotiated = await stream.start_tls(self._tls, host)
            except httpcore.ConnectError:
                pass
            if negotiated is None:
                raise AdapterError(Failure.EGRESS_TLS)
            self._wire.stream = negotiated
        self.check_deadline()
        if self._closed:
            raise AdapterError(Failure.ATTEMPT_USED)
        return self._wire

    async def handle_async_request(self, request):
        if self._used or self._closed:
            raise AdapterError(Failure.ATTEMPT_USED)
        self._used = True
        if request.method != self._method or request.url != self._target:
            raise AdapterError(Failure.EGRESS_DENIED)
        body = None
        try:
            body = request.content
        except httpx.RequestNotRead:
            pass
        if body is None or len(body) > REQUEST_BYTES or (request.method == 'GET' and body):
            raise AdapterError(Failure.INVALID_REQUEST)
        invalid = False
        try:
            self._validate(body)
        except (ValueError, TypeError, RecursionError):
            invalid = True
        if invalid:
            raise AdapterError(Failure.INVALID_REQUEST)
        # SDK/default/request-supplied headers and extensions are never sent.
        headers = [(b'host', self._target.netloc), (b'connection', b'close'),
                   (b'accept-encoding', b'identity'), (b'content-type', b'application/json'),
                   (b'accept', self._media), (b'content-length', str(len(body)).encode('ascii')),
                   *self._owned_headers]
        core_url = httpcore.URL(scheme=self._target.raw_scheme, host=self._target.raw_host,
                                port=self._target.port, target=self._target.raw_path)
        core_request = httpcore.Request(self._method, core_url, headers=headers, content=body)
        loop = asyncio.get_running_loop()
        try:
            with private_provider_logs():
                async with asyncio.timeout_at(self.deadline):
                    self.check_deadline()
                    while True:
                        try:
                            wire = await self._connect(core_request.url.origin)
                        except _UnsentConnect:
                            if self._retry_unsent is not None and await self._retry_unsent():
                                continue
                            raise AdapterError(Failure.TRANSPORT) from None
                        break
                    conn = _PolicyHTTP11(core_request.url.origin, wire)
                    self._response = await conn.handle_async_request(core_request)
                    self.status = self._response.status
                    if self.status != 200:
                        self._terminal = None  # HTTP errors are not provider SSE success.
                    self.check_deadline()
                    if 200 <= self._response.status < 300:
                        if self._response.status != 200:
                            raise AdapterError(Failure.HTTP_STATUS)
                        media = [value.split(b';', 1)[0].strip().lower() for key, value in self._response.headers
                                 if key.lower() == b'content-type']
                        if media != [self._media]:
                            raise AdapterError(Failure.PROTOCOL)
            self._watchdog = loop.call_at(self.deadline, self._start_close)
            return httpx.Response(self._response.status, headers=self._response.headers,
                                  stream=_Body(self._response, self),
                                  extensions={'model_deadline_check': self.check_deadline})
        except (TimeoutError, OSError, ValueError, AdapterError, *_CORE_ERRORS) as error:
            code = _failure(error)
        except BaseException:
            await self.aclose()
            raise
        await self.aclose()
        raise AdapterError(code)

    def _start_close(self):
        if self._closer is None:
            self._closed = True
            self._closer = asyncio.create_task(self._close())
        return self._closer

    async def _close(self):
        if self._watchdog is not None:
            self._watchdog.cancel()
        # Close the socket first so an idle consumer or blocked read cannot
        # extend the absolute deadline. There is no pooled connection to keep.
        with private_provider_logs(), suppress(TimeoutError, httpcore.NetworkError, OSError):
            async with asyncio.timeout(1):
                if self._wire is not None:
                    await self._wire.aclose()
                if self._response is not None:
                    await self._response.aclose()

    async def aclose(self):
        await asyncio.shield(self._start_close())


class ManagedHTTPClient(httpx.AsyncClient):
    """SDK injection seam with safe HTTPX defaults and request-log containment."""

    def __init__(self, transport: ManagedTransport, *, check_status=False, response_validator=None, authorize_response=None):
        super().__init__(transport=transport, trust_env=False, follow_redirects=False, timeout=None)
        self.deadline = transport.deadline
        self._check_status = check_status
        self._response_validator = response_validator
        self._authorize_response = authorize_response

    async def send(self, request, *, stream=False, auth=None, follow_redirects=False):
        # Never pass client/per-call credentials or a redirect decision through.
        # The transport constructs wire headers from trusted custody instead.
        with private_provider_logs():
            response = await super().send(request, stream=stream, auth=None, follow_redirects=False)
            if self._check_status and response.status_code != 200:
                await response.aclose()
                code = {401: Failure.AUTH, 403: Failure.AUTH, 429: Failure.RATE_LIMITED}.get(
                    response.status_code, Failure.HTTP_STATUS)
                raise AdapterError(code)
            if self._response_validator is not None:
                self._response_validator(await response.aread())
            if self._authorize_response is not None:
                await self._authorize_response()
            return response
