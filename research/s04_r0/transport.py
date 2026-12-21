"""Evaluate maintained httpcore framing under the existing R0 diagnostic's exact policy.

This borrows the legacy connector's validated attempt inputs; no application imports it.
"""

import asyncio
import ipaddress
import json
from contextlib import suppress

import httpcore
import httpx

from backend.app.model_registry import egress


class _FirstWrite(httpcore.AsyncNetworkStream):
    def __init__(self, wire, backend):
        self.wire, self.backend = wire, backend

    async def read(self, *args, **kwargs):
        self.backend.check_time()
        return await self.wire.read(*args, **kwargs)

    async def write(self, *args, **kwargs):
        if not self.backend.sent:
            self.backend.owner.phase = 'authorizing-write'
            await self.backend.policy._fence(self.backend.address, final=True)
            self.backend.check_time()
            self.backend.sent = True
            self.backend.owner.phase = 'sending'
        self.backend.check_time()
        return await self.wire.write(*args, **kwargs)

    async def aclose(self):
        await self.wire.aclose()

    async def start_tls(self, ssl_context, server_hostname=None, timeout=None):
        if server_hostname != self.backend.policy._host:
            raise egress.AdapterError(egress.Failure.EGRESS_DENIED)
        self.wire = await self.wire.start_tls(ssl_context, server_hostname, timeout)
        return self

    def get_extra_info(self, info):
        return self.wire.get_extra_info(info)


class _Pin(httpcore.AsyncNetworkBackend):
    def __init__(self, policy, deadline, owner):
        self.policy, self.deadline, self.owner = policy, deadline, owner
        self.address = self.stream = None
        self.sent = False

    def check_time(self):
        if asyncio.get_running_loop().time() >= self.deadline:
            raise egress.AdapterError(egress.Failure.TIMEOUT)

    async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        url = self.policy._url
        if self.address is not None or host != self.policy._host or port != (url.port or (443 if url.scheme == 'https' else 80)):
            raise egress.AdapterError(egress.Failure.EGRESS_DENIED)
        self.owner.phase = 'authorizing-connect'
        await self.policy._fence(None)
        addresses = await egress._resolve(host, port)
        if not addresses or not all(egress._address_allowed(address, self.policy._approval) for address in addresses):
            raise egress.AdapterError(egress.Failure.EGRESS_DENIED)
        self.address = addresses[0]
        # Early current-policy check before dial; final check after TLS immediately before first HTTP write.
        await self.policy._fence(self.address)
        self.check_time()
        self.owner.phase = 'dialing'
        wire = await httpcore.AnyIOBackend().connect_tcp(str(self.address), port, timeout=timeout)
        self.stream = _FirstWrite(wire, self)
        peer = wire.get_extra_info('server_addr')
        if not peer or ipaddress.ip_address(peer[0]) != self.address or peer[1] != port:
            raise egress.AdapterError(egress.Failure.EGRESS_DENIED)
        self.owner.phase = 'connected'
        return self.stream

    async def abort(self):
        if self.stream:
            with suppress(Exception):
                await self.stream.aclose()


class _Body(httpx.AsyncByteStream):
    def __init__(self, response, owner, budget):
        self.response, self.owner, self.budget = response, owner, budget
        self.source = response.aiter_stream().__aiter__()

    async def __aiter__(self):
        while True:
            # Never keep a task-bound cancel scope open across a yield to an SDK/framework.
            async with asyncio.timeout_at(self.owner.backend.deadline):
                try:
                    data = await anext(self.source)
                except StopAsyncIteration:
                    self.owner.backend.check_time()
                    return
                self.owner.backend.check_time()
                self.budget -= len(data)
                if self.budget < 0:
                    raise egress.AdapterError(egress.Failure.RESPONSE_LIMIT)
            yield data

    async def aclose(self):
        try:
            await self.response.aclose()
        finally:
            await self.owner.aclose()


class MaintainedTransport(httpx.AsyncBaseTransport):
    def __init__(self, policy, *, stream=False):
        self.policy = policy
        self.stream = stream
        self.backend = self.pool = self.watchdog = self.abort_task = None
        self.used = False
        self.phase = 'created'

    async def handle_async_request(self, request):
        if self.used or request.url != self.policy._url or request.method != self.policy._method:
            raise egress.AdapterError(egress.Failure.EGRESS_DENIED)
        self.used = True
        if len(request.content) > egress.REQUEST_BYTES:
            raise egress.AdapterError(egress.Failure.INVALID_REQUEST)
        if request.method == 'POST':
            payload = json.loads(request.content)
            if ('model' in payload and payload['model'] != self.policy._pin.provider_model_id
                    or self.policy._pin.operation == 'chat' and payload.get('model') != self.policy._pin.provider_model_id):
                raise egress.AdapterError(egress.Failure.EGRESS_DENIED)
        auth = {'bearer': b'authorization', 'anthropic_key': b'x-api-key', 'none': b''}[self.policy._pin.connection.auth]
        safe = {b'content-type', b'accept', b'anthropic-version', auth}
        allowed = [(k.lower(), v) for k, v in request.headers.raw if k.lower() in safe]
        # httpcore constructs protocol frames; exact canonical authority remains independent of the pinned dial IP.
        headers = [(b'host', request.url.netloc), (b'connection', b'close'), (b'accept-encoding', b'identity'),
                   (b'content-length', str(len(request.content)).encode()), *allowed]
        if self.stream:
            headers = [(k, v) for k, v in headers if k != b'accept'] + [(b'accept', b'text/event-stream')]
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.policy._pin.connection.transport_ms / 1000
        self.backend = _Pin(self.policy, deadline, self)
        self.pool = httpcore.AsyncConnectionPool(ssl_context=self.policy._tls, network_backend=self.backend, retries=0,
                                                max_connections=1, max_keepalive_connections=0, http2=False)

        def expire():
            self.abort_task = loop.create_task(self.backend.abort())

        self.watchdog = loop.call_at(deadline, expire)
        try:
            async with asyncio.timeout_at(deadline):
                response = await self.pool.handle_async_request(httpcore.Request(request.method, str(request.url),
                                                                                  headers=headers, content=request.content))
                self.phase = 'headers'
                self.backend.check_time()
                budget = egress.STREAM_BYTES if self.stream else egress.BODY_BYTES
                if (len(response.headers) > egress._HEADER_COUNT or
                        sum(len(k) + len(v) + 4 for k, v in response.headers) > egress._HEADER_BYTES):
                    raise egress.AdapterError(egress.Failure.RESPONSE_LIMIT)
                for key, value in response.headers:
                    if key.lower() == b'content-encoding' and value.lower() != b'identity':
                        raise egress.AdapterError(egress.Failure.PROTOCOL)
                    if (key.lower() == b'content-length' and 200 <= response.status < 300 and
                            (not value.isdigit() or len(value) > 10 or int(value) > budget)):
                        raise egress.AdapterError(egress.Failure.RESPONSE_LIMIT)
            return httpx.Response(response.status, headers=response.headers,
                stream=_Body(response, self, budget),
                extensions={'model_deadline_check': self.backend.check_time})
        except BaseException:
            await self.aclose()
            raise

    async def aclose(self):
        if self.watchdog:
            self.watchdog.cancel()
        if self.pool:
            await self.pool.aclose()
        if self.abort_task:
            await self.abort_task
        if self.backend:
            await self.backend.abort()
