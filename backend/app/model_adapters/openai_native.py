"""OpenAI-compatible Chat Completions and embeddings, using native SDK values.

This driver does not choose routes, obtain credentials, coordinate capacity or
manage tools. The gateway supplies a confined one-operation HTTP client.
"""

import asyncio
import re
import base64
import binascii
from dataclasses import dataclass
from types import SimpleNamespace

from pydantic import ValidationError

from .native_stream import NativeStream
from .wire import AdapterError, EVENT_BYTES, EVENT_COUNT, Failure, decode_json


# Allow SDK-native generation knobs without accepting extension fields such
# as provider routing, remote search, uploads, or fallback via extra_body.
_CHAT_FIELDS = frozenset({'model', 'messages', 'max_tokens', 'max_completion_tokens', 'stream', 'stream_options',
                          'tools', 'tool_choice', 'parallel_tool_calls', 'response_format', 'n', 'stop',
                          'temperature', 'top_p', 'presence_penalty', 'frequency_penalty', 'seed', 'logit_bias',
                          'logprobs', 'top_logprobs', 'reasoning_effort', 'verbosity', 'prediction', 'store', 'modalities'})
_FINISH = frozenset({'stop', 'length', 'tool_calls', 'content_filter'})


def _require(condition, code=Failure.INVALID_REQUEST):
    if condition is not True:
        raise AdapterError(code)


def _inline_image(value):
    _require(type(value) is dict and type(value.get('url')) is str)
    media, separator, encoded = value['url'].partition(',')
    _require(bool(separator) and media in ('data:image/png;base64', 'data:image/jpeg;base64'))
    valid = False
    try:
        valid = bool(base64.b64decode(encoded, validate=True))
    except (ValueError, binascii.Error):
        pass
    _require(valid)


def chat_request(body, *, model, settings, stream):
    data = decode_json(body)
    _require(type(data) is dict and data.keys() <= _CHAT_FIELDS)
    _require(data.get('store', False) is False and data.get('modalities') in (None, ['text']))
    _require(data.get('model') == model, Failure.EGRESS_DENIED)
    _require(data.get('stream', False) is stream and type(data.get('n', 1)) is int and data.get('n', 1) == 1)
    bounds = [data[k] for k in ('max_tokens', 'max_completion_tokens') if k in data]
    _require(len(bounds) == 1 and type(bounds[0]) is int and 1 <= bounds[0] <= settings.max_output_tokens)
    tools = data.get('tools', [])
    _require(type(tools) is list)
    _require(not (tools or data.get('tool_choice') not in (None, 'none')) or settings.tool_calls)
    for tool in tools:
        _require(type(tool) is dict and tool.get('type') == 'function' and type(tool.get('function')) is dict)
    messages = data.get('messages')
    _require(type(messages) is list and bool(messages))
    for message in messages:
        _require(type(message) is dict and message.get('role') in ('system', 'developer', 'user', 'assistant', 'tool'))
        _require(not (message.get('role') == 'tool' or message.get('tool_calls')) or settings.tool_calls)
        content = message.get('content')
        _require(content is None or type(content) in (str, list))
        if type(content) is list:
            for part in content:
                _require(type(part) is dict)
                if part.get('type') == 'image_url':
                    _require(settings.vision and message['role'] == 'user')
                    _inline_image(part.get('image_url'))
                else:
                    _require(part.get('type') == 'text' and type(part.get('text')) is str)


def dense_request(body, *, model, settings):
    data = decode_json(body)
    _require(type(data) is dict and set(data) <= {'model', 'input', 'encoding_format', 'dimensions'})
    _require(data.get('model') == model, Failure.EGRESS_DENIED)
    inputs = data.get('input')
    _require(type(inputs) is list and 1 <= len(inputs) <= 32 and all(type(value) is str and value for value in inputs))
    _require(data.get('encoding_format') == 'float')
    expected = settings.space.dimension if settings.send_dimensions else None
    _require(data.get('dimensions') == expected)


# The manifest version proves one explicit Azure API version. New API
# versions are separate provider contracts, never an ambient query override.
AZURE_API_VERSION = '2024-10-21'


def azure_query(pin):
    deployment = pin.provider_model_id
    if (re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', deployment) is None
            or not pin.connection.base_url.endswith('/openai/deployments/' + deployment)):
        raise AdapterError(Failure.UNSUPPORTED)
    return 'api-version=' + AZURE_API_VERSION


def sdk_client(base_url, client, *, azure=False):
    from openai import AsyncAzureOpenAI, AsyncOpenAI

    # The transport installs custody-owned auth; do not hand the secret to the
    # SDK or permit ambient identity/headers/default provider clients.
    args = {'api_version': AZURE_API_VERSION} if azure else {}
    return (AsyncAzureOpenAI if azure else AsyncOpenAI)(
        base_url=base_url, api_key='managed-transport', admin_api_key='', organization='', project='',
        webhook_secret='', default_headers={}, default_query={}, max_retries=0, http_client=client, **args)


@dataclass(frozen=True, slots=True)
class ChatClient:
    """Only the SDK's Chat resource, without unrelated networking helpers."""

    chat: object
    base_url: str = 'http://managed-model.invalid'


class ChatLifetime:
    def __init__(self, deadline, authorize):
        self.deadline, self.active = deadline, True
        self._authorize = authorize

    def close(self):
        self.active = False

    def check(self):
        if asyncio.get_running_loop().time() >= self.deadline:
            raise AdapterError(Failure.TIMEOUT)
        if not self.active:
            raise AdapterError(Failure.ATTEMPT_USED)


    async def deliver(self):
        self.check()
        await self._authorize()
        self.check()


def chat_response(body):
    value = decode_json(body)
    _require(type(value) is dict and value.get('error') is None, Failure.PROTOCOL)
    choices = value.get('choices')
    _require(type(choices) is list and len(choices) == 1, Failure.PROTOCOL)
    choice = choices[0]
    _require(type(choice) is dict and type(choice.get('index')) is int and choice['index'] == 0
             and type(choice.get('finish_reason')) is str and choice['finish_reason'] in _FINISH, Failure.PROTOCOL)
    message = choice.get('message')
    _require(type(message) is dict and message.get('role') == 'assistant', Failure.PROTOCOL)
    for key in ('content', 'refusal'):
        _require(message.get(key) is None or type(message[key]) is str, Failure.PROTOCOL)
    calls = message.get('tool_calls') or []
    _require(type(calls) is list and bool(calls) == (choice['finish_reason'] == 'tool_calls'), Failure.PROTOCOL)
    ids = set()
    for call in calls:
        _require(type(call) is dict and call.get('type') == 'function' and type(call.get('id')) is str
                 and bool(call['id']) and call['id'] not in ids, Failure.PROTOCOL)
        ids.add(call['id'])
        function = call.get('function')
        _require(type(function) is dict and type(function.get('name')) is str and bool(function['name'])
                 and type(function.get('arguments')) is str, Failure.PROTOCOL)
        _require(type(decode_json(function['arguments'])) is dict, Failure.PROTOCOL)


def chat_client(base_url, client, lifetime, *, azure=False):
    import openai

    errors = (openai.OpenAIError, ValidationError, ValueError)

    def guarded(result):
        return NativeStream(result, lifetime, errors=errors, failure=safe_failure) if isinstance(result, openai.AsyncStream) else result

    class RawResult:
        def __init__(self, native):
            self._native = native
            self.headers = native.headers

        def parse(self):
            lifetime.check()
            try:
                return guarded(self._native.parse())
            except errors as error:
                code = safe_failure(error)
            raise AdapterError(code)

    class Completions:
        def __init__(self, native, *, raw=False):
            self._native, self._raw = native, raw

        @property
        def with_raw_response(self):
            return Completions(self._native.with_raw_response, raw=True)

        async def _call(self, invoke, kwargs):
            lifetime.check()
            try:
                result = await invoke(**kwargs)
            except errors as error:
                code = safe_failure(error)
            else:
                await lifetime.deliver()
                return RawResult(result) if self._raw else guarded(result)
            raise AdapterError(code)

        async def create(self, **kwargs):
            return await self._call(self._native.create, kwargs)

        async def parse(self, **kwargs):
            return await self._call(self._native.parse, kwargs)

    native = sdk_client(base_url, client, azure=azure)
    return ChatClient(SimpleNamespace(completions=Completions(native.chat.completions)))


class ChatTerminal:
    """Use the pinned SDK's SSE reader and check its dialect's terminal contract.

    No transformation or replay: original bytes still go to the SDK. Marker
    checks supplement native result assembly; they don't execute tools.
    """

    def __init__(self):
        from openai._streaming import SSEDecoder, _SSELineDecoder

        self._decoder, self._lines = SSEDecoder(), _SSELineDecoder()
        self._finish = None
        self._done = False
        self._count = 0
        self._event_bytes = 0
        self._tools = {}
        self.complete = False

    def _frame(self, frame):
        self._count += 1
        _require(self._count <= EVENT_COUNT and len(frame.data.encode()) <= EVENT_BYTES, Failure.RESPONSE_LIMIT)
        _require(not self._done and frame.event in (None, '', 'message'), Failure.PROTOCOL)
        if frame.data == '[DONE]':
            _require(self._finish is not None, Failure.INCOMPLETE_STREAM)
            _require(not self._tools or self._finish == 'tool_calls', Failure.PROTOCOL)
            if self._finish == 'tool_calls':
                _require(bool(self._tools), Failure.INCOMPLETE_STREAM)
                for identity, name, arguments in self._tools.values():
                    _require(bool(identity and name and arguments), Failure.INCOMPLETE_STREAM)
                    _require(type(decode_json(''.join(arguments))) is dict, Failure.PROTOCOL)
            self._done = True
            return
        value = decode_json(frame.data)
        _require(type(value) is dict, Failure.PROTOCOL)
        if value.get('error') is not None:
            raise AdapterError(Failure.STREAM_ERROR)
        choices = value.get('choices')
        _require(type(choices) is list and len(choices) <= 1, Failure.PROTOCOL)
        if not choices:  # Provider-native usage/metadata frames are not text.
            return
        choice = choices[0]
        _require(type(choice) is dict and choice.get('index') == 0 and self._finish is None, Failure.PROTOCOL)
        delta = choice.get('delta')
        _require(type(delta) is dict, Failure.PROTOCOL)
        calls = delta.get('tool_calls')
        _require(calls is None or type(calls) is list, Failure.PROTOCOL)
        for tool in calls or ():
            _require(type(tool) is dict and type(tool.get('index')) is int and tool['index'] >= 0, Failure.PROTOCOL)
            identity, name, arguments = self._tools.setdefault(tool['index'], ([], [], []))
            function = tool.get('function') or {}
            _require(type(function) is dict, Failure.PROTOCOL)
            for fragment, collected in ((tool.get('id'), identity), (function.get('name'), name), (function.get('arguments'), arguments)):
                if fragment is not None:
                    _require(type(fragment) is str, Failure.PROTOCOL)
                    collected.append(fragment)
        if choice.get('finish_reason') is not None:
            _require(type(choice['finish_reason']) is str and choice['finish_reason'] in _FINISH, Failure.PROTOCOL)
            self._finish = choice['finish_reason']

    def feed(self, chunk):
        # The transport bounds total bytes. Reuse SDK line and frame decoding;
        # cap individual events before the SDK assembles native deltas.
        self._event_bytes += len(chunk)
        lines = self._lines.feed(chunk)
        for line in lines:
            if line == b'':
                self._event_bytes = 0
            _require(len(line) <= EVENT_BYTES, Failure.RESPONSE_LIMIT)
            for frame in self._decoder._decode_lines([line]):
                self._frame(frame)
        _require(self._event_bytes <= EVENT_BYTES, Failure.RESPONSE_LIMIT)

    def finish(self):
        for frame in self._decoder._decode_lines(self._lines.finish()):
            self._frame(frame)
        _require(self._done, Failure.INCOMPLETE_STREAM)
        self.complete = True


def safe_failure(error):
    """Return a bounded code without leaking an SDK request or provider body."""
    import openai

    if isinstance(error.__cause__, AdapterError):
        return error.__cause__.code
    if isinstance(error, openai.LengthFinishReasonError):
        return Failure.OUTPUT_LIMIT
    if isinstance(error, openai.ContentFilterFinishReasonError):
        return Failure.FILTERED
    if isinstance(error, (TimeoutError, openai.APITimeoutError)):
        return Failure.TIMEOUT
    if isinstance(error, openai.APIStatusError):
        return {401: Failure.AUTH, 403: Failure.AUTH, 429: Failure.RATE_LIMITED}.get(error.status_code, Failure.HTTP_STATUS)
    if isinstance(error, openai.APIConnectionError):
        return Failure.TRANSPORT
    return Failure.PROTOCOL
