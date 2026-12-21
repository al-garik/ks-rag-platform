"""One-shot HTTP framing over an already approved, injected transport.

This is not egress authorization. The connector owns destination binding,
real deadlines, physical dispatch, and safe connection and cancellation policy.
"""

import json
import re
from contextlib import asynccontextmanager
from enum import StrEnum
from typing import Any, Literal

import httpx
from anyio import CancelScope
from pydantic import SecretStr


class Failure(StrEnum):
    UNSUPPORTED = "unsupported"
    INVALID_REQUEST = "invalid_request"
    ATTEMPT_USED = "attempt_used"
    TRANSPORT = "transport"
    EGRESS_DENIED = "egress_denied"
    EGRESS_TLS = "egress_tls"
    TIMEOUT = "timeout"
    AUTH = "provider_auth"
    RATE_LIMITED = "provider_rate_limited"
    HTTP_STATUS = "provider_http_status"
    OUTPUT_LIMIT = "provider_output_limit"
    FILTERED = "provider_filtered"
    PROTOCOL = "provider_protocol"
    RESPONSE_LIMIT = "response_limit"
    STREAM_ERROR = "provider_stream_error"
    INCOMPLETE_STREAM = "incomplete_stream"


class AdapterError(Exception):
    def __init__(self, code: Failure):
        self.code = code
        super().__init__(code.value)


REQUEST_BYTES = 1024 * 1024
BODY_BYTES = 4 * 1024 * 1024
STREAM_BYTES = 1024 * 1024
EVENT_BYTES = 64 * 1024
EVENT_COUNT = 8192
_RELATIVE_PATH = re.compile(r"[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*")


AuthMode = Literal["bearer", "anthropic_key", "none"]


class ApprovedAttempt:
    """Server-owned capability for one operation/path; never comes from request data.

    One call to the injected transport is the handoff counted here. The injected
    transport must not retry or reroute internally; S04.5a/b prove that separately.
    """

    def __init__(self, transport: httpx.AsyncBaseTransport, *, base_url: str,
                 path: str, auth: AuthMode, secret: SecretStr | None, method: str = "POST"):
        url = None
        try:
            url = httpx.URL(base_url)
        except (httpx.InvalidURL, ValueError):
            pass
        if (url is None or url.scheme not in {"http", "https"} or not url.host or url.userinfo
                or url.query or url.fragment or not _RELATIVE_PATH.fullmatch(path) or method not in {"GET", "POST"}):
            raise AdapterError(Failure.INVALID_REQUEST)
        self._transport = transport
        self._url = url.copy_with(raw_path=url.raw_path.rstrip(b"/") + b"/" + path.encode("ascii"))
        self._path = path
        self._method = method
        self._auth = auth
        self._secret = secret
        self._used = False

    @asynccontextmanager
    async def response(self, *, path: str, auth_modes: tuple[AuthMode, ...], payload: dict | None = None,
                       anthropic_version: bool = False, stream: bool = False):
        if self._used:
            raise AdapterError(Failure.ATTEMPT_USED)
        if self._path != path or (payload is None) != (self._method == "GET"):
            raise AdapterError(Failure.INVALID_REQUEST)
        headers = {"Content-Type": "application/json", "Accept-Encoding": "identity",
                   "Accept": "text/event-stream" if stream else "application/json"}
        auth = self._auth
        if auth not in auth_modes:
            raise AdapterError(Failure.UNSUPPORTED)
        if anthropic_version:
            headers["anthropic-version"] = "2023-06-01"
        if auth == "none":
            if self._secret is not None:
                raise AdapterError(Failure.INVALID_REQUEST)
        else:
            key = self._secret.get_secret_value() if self._secret is not None else ""
            if not key or any(not 33 <= ord(c) <= 126 for c in key):
                raise AdapterError(Failure.INVALID_REQUEST)
            if auth == "bearer":
                headers["Authorization"] = f"Bearer {key}"
            elif auth == "anthropic_key":
                headers["x-api-key"] = key
            else:
                raise AdapterError(Failure.UNSUPPORTED)
        content = None
        try:
            content = (b"" if payload is None else
                       json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode())
        except (ValueError, RecursionError):
            pass
        if content is None or len(content) > REQUEST_BYTES:
            raise AdapterError(Failure.INVALID_REQUEST)
        request = httpx.Request(self._method, self._url, headers=headers, content=content)
        self._used = True  # Before any await; cancel/failure does not grant another handoff.
        response = await _handoff(self._transport, request)
        try:
            # These synchronous dialects specify a 200 response. In particular,
            # a 202 with a well-formed body does not establish termination.
            if response.status_code != 200:
                code = {401: Failure.AUTH, 403: Failure.AUTH,
                        429: Failure.RATE_LIMITED}.get(response.status_code, Failure.HTTP_STATUS)
                raise AdapterError(code)
            media = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            if (media != headers["Accept"]
                    or response.headers.get("content-encoding", "identity").strip().lower() != "identity"):
                raise AdapterError(Failure.PROTOCOL)
            yield response
        finally:
            # Cleanup on local cancellation is not confirmed provider termination.
            with CancelScope(shield=True):
                await _close(response)


async def _handoff(transport, request):
    try:
        return await transport.handle_async_request(request)
    except httpx.TimeoutException:
        code = Failure.TIMEOUT
    except (httpx.RequestError, OSError):
        code = Failure.TRANSPORT
    raise AdapterError(code)


async def _close(response):
    try:
        await response.aclose()
    except (httpx.RequestError, OSError):
        # Closing local resources is best-effort; do not mask cancellation or a
        # known terminal/protocol outcome with ancillary close diagnostics.
        pass


async def _chunks(response, limit):
    if response.is_stream_consumed:
        # HTTPX in-memory responses (e.g. MockTransport with json=).
        chunks = _buffered(response)
    else:
        chunks = response.aiter_raw()
    total = 0
    try:
        async for chunk in chunks:
            total += len(chunk)
            if total > limit:
                raise AdapterError(Failure.RESPONSE_LIMIT)
            yield chunk
        return
    except httpx.TimeoutException:
        code = Failure.TIMEOUT
    except (httpx.RequestError, OSError):
        code = Failure.TRANSPORT
    raise AdapterError(code)


async def _buffered(response):
    yield response.content


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def _bad_constant(_):
    raise ValueError("not a JSON number")


def decode_json(data: bytes | str) -> Any:
    try:
        if isinstance(data, bytes):
            data = data.decode("utf-8")
        return json.loads(data, object_pairs_hook=_unique_object, parse_constant=_bad_constant)
    except (ValueError, RecursionError):
        pass
    raise AdapterError(Failure.PROTOCOL)


async def read_json(response):
    data = bytearray()
    async for chunk in _chunks(response, BODY_BYTES):
        data.extend(chunk)
    return decode_json(bytes(data))


async def events(response):
    """Bounded SSE with LF/CRLF, comments and multiline data; no reconnects."""
    line = bytearray()
    fields: list[bytes] = []
    size = count = 0
    name: bytes | None = None
    check = response.extensions.get("model_deadline_check")
    async for chunk in _chunks(response, STREAM_BYTES):
        start = 0
        while start < len(chunk):
            if check is not None:
                check()
            end = chunk.find(b"\n", start)
            stop = len(chunk) if end < 0 else end
            if size + len(line) + stop - start > EVENT_BYTES:
                raise AdapterError(Failure.RESPONSE_LIMIT)
            line.extend(chunk[start:stop])
            if end < 0:
                break
            start = end + 1
            raw = bytes(line).removesuffix(b"\r")
            line.clear()
            if not raw:
                if fields:
                    count += 1
                    if count > EVENT_COUNT:
                        raise AdapterError(Failure.RESPONSE_LIMIT)
                    yield name, b"\n".join(fields)
                fields.clear()
                name = None
                size = 0
            else:
                size += len(raw) + 1
                key, _, value = raw.partition(b":")
                value = value.removeprefix(b" ")
                if key == b"data":
                    fields.append(value)
                elif key == b"event":
                    name = value
