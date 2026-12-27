"""Shared managed provider resource bounds and sanitized errors."""

import json
from enum import StrEnum
from typing import Any, Literal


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


AuthMode = Literal["bearer", "anthropic_key", "azure_key", "gemini_key", "none"]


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
