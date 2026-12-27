"""Confined native Anthropic Messages over the injected managed async client."""

from dataclasses import dataclass

import anthropic
from anthropic._streaming import SSEDecoder
from pydantic import ValidationError

from .native_stream import NativeStream
from .wire import AdapterError, EVENT_BYTES, EVENT_COUNT, Failure, decode_json


_FIELDS = frozenset({'model', 'messages', 'max_tokens', 'stream', 'output_config', 'system',
                     'stop_sequences', 'temperature', 'thinking', 'tool_choice', 'tools', 'top_k', 'top_p'})
_ROLES = frozenset({'user', 'assistant'})
_STOPS = frozenset({'end_turn', 'stop_sequence', 'max_tokens', 'tool_use', 'refusal', 'model_context_window_exceeded'})


def require(value, code=Failure.INVALID_REQUEST):
    if not value:
        raise AdapterError(code)


def validate_request(body, *, pin, stream):
    data = decode_json(body)
    require(type(data) is dict and data.keys() <= _FIELDS)
    require(data.get('model') == pin.provider_model_id, Failure.EGRESS_DENIED)
    require(data.get('stream', False) is stream)
    bound = data.get('max_tokens')
    require(type(bound) is int and 1 <= bound <= pin.settings.max_output_tokens)
    tools = data.get('tools', [])
    require(type(tools) is list and (not tools or pin.settings.tool_calls))
    for tool in tools:
        require(type(tool) is dict and tool.get('type', 'custom') == 'custom' and 'input_schema' in tool)
    if 'tool_choice' in data:
        require(pin.settings.tool_calls and type(data['tool_choice']) is dict)
    messages = data.get('messages')
    require(type(messages) is list and messages)
    for message in messages:
        require(type(message) is dict and message.get('role') in _ROLES)
        content = message.get('content')
        require(type(content) in (str, list))
        if type(content) is list:
            for block in content:
                _content(block, pin.settings, tool_result=False)


def _content(block, settings, *, tool_result):
    require(type(block) is dict)
    kind = block.get('type')
    if kind == 'image':
        source = block.get('source')
        require(settings.vision and type(source) is dict and source.keys() == {'type', 'media_type', 'data'}
                and source['type'] == 'base64' and source['media_type'] in ('image/jpeg', 'image/png', 'image/webp', 'image/gif')
                and type(source['data']) is str and source['data'])
    elif kind == 'tool_result':
        require(settings.tool_calls and not tool_result)
        content = block.get('content', '')
        require(type(content) in (str, list))
        if type(content) is list:
            for part in content:
                _content(part, settings, tool_result=True)
    elif kind == 'tool_use':
        require(settings.tool_calls and not tool_result and type(block.get('input')) is dict)
    else:
        require(kind == 'text' or (not tool_result and kind in ('thinking', 'redacted_thinking')))


def validate_response(body):
    data = decode_json(body)
    require(type(data) is dict and data.get('type') == 'message' and data.get('role') == 'assistant'
            and data.get('error') is None and data.get('stop_reason') in _STOPS
            and type(data.get('content')) is list, Failure.PROTOCOL)
    tools = set()
    for block in data['content']:
        require(type(block) is dict, Failure.PROTOCOL)
        kind = block.get('type')
        require(kind in ('text', 'thinking', 'redacted_thinking', 'tool_use'), Failure.PROTOCOL)
        if kind == 'tool_use':
            identity = block.get('id')
            require(type(identity) is str and identity and identity not in tools and type(block.get('name')) is str
                    and block['name'] and type(block.get('input')) is dict, Failure.PROTOCOL)
            tools.add(identity)
    require(bool(tools) == (data['stop_reason'] == 'tool_use'), Failure.PROTOCOL)


class MessagesTerminal:
    """Use native SSE framing and only assert essential terminal semantics."""

    def __init__(self):
        self.decoder = SSEDecoder()
        self.pending = b''
        self.bytes = self.events = 0
        self.started = self.stopped = self.complete = False
        self.finish_reason = None
        self.blocks = set()

    def _line(self, line):
        self.bytes += len(line) + 1
        require(self.bytes <= EVENT_BYTES, Failure.RESPONSE_LIMIT)
        frame = self.decoder.decode(line.decode('utf-8', errors='strict'))
        if not line:
            self.bytes = 0
        if frame is None:
            return
        self.events += 1
        require(self.events <= EVENT_COUNT, Failure.RESPONSE_LIMIT)
        data = decode_json(frame.data)
        require(type(data) is dict and data.get('type') == frame.event and not self.stopped, Failure.PROTOCOL)
        kind = frame.event
        if kind == 'error':
            raise AdapterError(Failure.STREAM_ERROR)
        if kind == 'ping':
            return
        if kind == 'message_start':
            require(not self.started and type(data.get('message')) is dict, Failure.PROTOCOL)
            self.started = True
            return
        require(self.started, Failure.PROTOCOL)
        if kind in ('content_block_start', 'content_block_delta', 'content_block_stop'):
            index = data.get('index')
            require(type(index) is int and index >= 0 and self.finish_reason is None, Failure.PROTOCOL)
            if kind == 'content_block_start':
                require(index not in self.blocks, Failure.PROTOCOL)
                self.blocks.add(index)
            else:
                require(index in self.blocks, Failure.PROTOCOL)
                if kind == 'content_block_stop':
                    self.blocks.remove(index)
        elif kind == 'message_delta':
            delta = data.get('delta')
            require(not self.blocks and type(delta) is dict, Failure.PROTOCOL)
            if delta.get('stop_reason') is not None:
                require(delta['stop_reason'] in _STOPS and self.finish_reason is None, Failure.PROTOCOL)
                self.finish_reason = delta['stop_reason']
        elif kind == 'message_stop':
            require(self.finish_reason in _STOPS and not self.blocks, Failure.INCOMPLETE_STREAM)
            self.stopped = True
        else:
            raise AdapterError(Failure.PROTOCOL)

    def feed(self, chunk):
        *lines, self.pending = (self.pending + chunk).split(b'\n')
        try:
            for line in lines:
                self._line(line.removesuffix(b'\r'))
        except UnicodeError:
            raise AdapterError(Failure.PROTOCOL) from None
        require(len(self.pending) + self.bytes <= EVENT_BYTES, Failure.RESPONSE_LIMIT)

    def finish(self):
        require(self.stopped and not self.pending and not self.bytes, Failure.INCOMPLETE_STREAM)
        self.complete = True


@dataclass(frozen=True, slots=True)
class MessagesClient:
    messages: object


_SDK_ERRORS = (anthropic.APIError, ValidationError, ValueError)


def safe_failure(error):
    return error.__cause__.code if isinstance(error.__cause__, AdapterError) else Failure.PROTOCOL


class Messages:
    """Keep the SDK result types; contain exceptions before returning to a plugin."""

    def __init__(self, native, lifetime):
        self._native = native
        self._lifetime = lifetime

    async def _invoke(self, operation, kwargs):
        self._lifetime.check()
        try:
            item = await operation(**kwargs)
        except _SDK_ERRORS as error:
            code = safe_failure(error)
        else:
            self._lifetime.check()
            if isinstance(item, anthropic.AsyncStream):
                return NativeStream(item, self._lifetime, errors=_SDK_ERRORS, failure=safe_failure)
            return item
        raise AdapterError(code)

    async def create(self, **kwargs):
        return await self._invoke(self._native.create, kwargs)

    async def parse(self, **kwargs):
        return await self._invoke(self._native.parse, kwargs)


def sdk_client(base_url, client, lifetime):
    # The saved Messages v1 base includes /v1; the official SDK adds it.
    # The transport still compares the complete request with the saved target.
    if not base_url.endswith('/v1'):
        raise AdapterError(Failure.UNSUPPORTED)
    instance = anthropic.AsyncAnthropic(base_url=base_url[:-3], api_key='managed-transport', webhook_key='', default_headers={},
                   default_query={}, max_retries=0, http_client=client)
    return MessagesClient(Messages(instance.messages, lifetime))
