"""Gemini Developer API over the attempt-bound HTTPX client; no SDK tool execution."""

import re
from contextlib import contextmanager

import httpx
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from .adapters import _dense_result
from .wire import AdapterError, EVENT_COUNT, Failure, decode_json


@contextmanager
def sdk_errors():
    try:
        yield
    except (errors.APIError, ValidationError, ValueError):
        pass
    else:
        return
    raise AdapterError(Failure.PROTOCOL)


def require(value, code=Failure.INVALID_REQUEST):
    if not value:
        raise AdapterError(code)


def target(pin, *, stream):
    model = pin.provider_model_id.removeprefix('models/')
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', model) is not None, Failure.UNSUPPORTED)
    require(pin.connection.base_url.endswith('/v1beta'), Failure.UNSUPPORTED)
    action = 'batchEmbedContents' if pin.adapter.path == 'batchEmbedContents' else (
        'streamGenerateContent?alt=sse' if stream else 'generateContent')
    return f'models/{model}:{action}'


def validate_chat(body, *, pin):
    doc = decode_json(body)
    # These are the only top-level effects the native GenerateContent route
    # needs. In particular cached content and continuation are not allowed.
    require(type(doc) is dict and doc.keys() <= {'contents', 'tools', 'toolConfig', 'systemInstruction',
                                              'generationConfig', 'safetySettings'})
    config = doc.get('generationConfig')
    require(type(config) is dict)
    tokens = config.get('maxOutputTokens')
    require(type(tokens) is int and 1 <= tokens <= pin.settings.max_output_tokens)
    require(config.get('candidateCount', 1) == 1 and config.get('responseModalities') in (None, ['TEXT']))
    tools = doc.get('tools', [])
    require(type(tools) is list and (not (tools or doc.get('toolConfig')) or pin.settings.tool_calls))
    require(all(type(tool) is dict and tool.keys() == {'functionDeclarations'} for tool in tools))
    contents = doc.get('contents')
    require(type(contents) is list and contents)
    for content in [*contents, *([doc['systemInstruction']] if 'systemInstruction' in doc else [])]:
        require(type(content) is dict and type(content.get('parts')) is list)
        for part in content['parts']:
            require(type(part) is dict and part.keys() <= {'text', 'inlineData', 'functionCall', 'functionResponse',
                                                         'thought', 'thoughtSignature', 'mediaResolution'})
            if 'inlineData' in part:
                image = part['inlineData']
                require(pin.settings.vision and type(image) is dict and image.keys() == {'mime_type', 'data'}
                        and image.get('mime_type') in ('image/png', 'image/jpeg', 'image/webp', 'image/gif')
                        and type(image.get('data')) is str and image['data'])
            if 'functionResponse' in part:
                response = part['functionResponse']
                require(pin.settings.tool_calls and type(response) is dict and response.keys() <= {'id', 'name', 'response'})
            if 'functionCall' in part:
                require(pin.settings.tool_calls)


@contextmanager
def models(base_url, client):
    # The SDK requires a sync client at construction even when only async
    # models are used. Give that client a transport incapable of networking.
    def no_sync(_):
        raise AdapterError(Failure.EGRESS_DENIED)

    with httpx.Client(transport=httpx.MockTransport(no_sync), trust_env=False) as sync:
        with genai.Client(enterprise=False, api_key='managed-transport', http_options=types.HttpOptions(
                base_url=base_url, base_url_resource_scope=types.ResourceScope.COLLECTION,
                httpx_client=sync, httpx_async_client=client,
                retry_options=types.HttpRetryOptions(attempts=1))) as sdk:
            yield sdk.aio.models


def _config(config):
    if config is None:
        config = types.GenerateContentConfig()
    elif type(config) is dict:
        config = types.GenerateContentConfig.model_validate(config)
    require(type(config) is types.GenerateContentConfig and config.http_options is None)
    # Reject callables/MCP sessions before the SDK can inspect or execute them.
    for tool in config.tools or ():
        require(type(tool) is types.Tool and set(tool.model_dump(exclude_none=True)) == {'function_declarations'})
    return config.model_copy(update={'automatic_function_calling': types.AutomaticFunctionCallingConfig(disable=True),
                                     'automatic_continuation': False})


def _terminal(result):
    candidates = result.candidates or ()
    require(len(candidates) <= 1, Failure.PROTOCOL)
    feedback = result.prompt_feedback
    if feedback and feedback.block_reason and not candidates:
        return True
    if not candidates or candidates[0].finish_reason in (None, types.FinishReason.FINISH_REASON_UNSPECIFIED):
        return False
    require(candidates[0].finish_reason != types.FinishReason.CONTINUATION, Failure.INCOMPLETE_STREAM)
    return True


class Chat:
    def __init__(self, models, lifetime, *, model, stream):
        self._models, self._lifetime, self.model, self._stream = models, lifetime, model, stream

    async def generate_content(self, *, contents, config=None):
        self._lifetime.check()
        require(not self._stream)
        with sdk_errors():
            result = await self._models.generate_content(model=self.model, contents=contents, config=_config(config))
        require(_terminal(result), Failure.PROTOCOL)
        await self._lifetime.deliver()
        return result

    async def generate_content_stream(self, *, contents, config=None):
        self._lifetime.check()
        require(self._stream)
        with sdk_errors():
            stream = await self._models.generate_content_stream(model=self.model, contents=contents, config=_config(config))

        return _GeminiStream(stream, self._lifetime)


class _GeminiStream:
    def __init__(self, stream, lifetime):
        self._stream, self._lifetime = stream, lifetime
        self._count = 0
        self._terminal = self._closed = False

    def __aiter__(self):
        return self

    async def __aenter__(self):
        self._lifetime.check()
        require(not self._closed, Failure.ATTEMPT_USED)
        return self

    async def __aexit__(self, *exc):
        await self.aclose()

    async def aclose(self):
        if not self._closed:
            self._closed = True
            await self._stream.aclose()

    async def __anext__(self):
        self._lifetime.check()
        if self._closed:
            raise StopAsyncIteration
        with sdk_errors():
            item = await anext(self._stream, None)
        if item is None:
            await self.aclose()
            require(self._terminal, Failure.INCOMPLETE_STREAM)
            raise StopAsyncIteration
        self._count += 1
        require(self._count <= EVENT_COUNT, Failure.RESPONSE_LIMIT)
        require(not (self._terminal and item.candidates), Failure.PROTOCOL)
        self._terminal = self._terminal or _terminal(item)
        await self._lifetime.deliver()
        return item


def dense_payload(pin, request):
    model = 'models/' + pin.provider_model_id.removeprefix('models/')
    prefix = request.space.query_prefix if request.input_kind == 'query' else request.space.document_prefix
    texts = [prefix + text for text in request.texts]
    dimensions = {'outputDimensionality': request.space.dimension} if request.send_dimensions else {}
    body = {'requests': [{'model': model, 'content': {'role': 'user', 'parts': [{'text': value}]}, **dimensions}
                         for value in texts]}
    return texts, body


async def embed(client, pin, request):
    texts, _ = dense_payload(pin, request)
    config = types.EmbedContentConfig(output_dimensionality=request.space.dimension if request.send_dimensions else None)
    with models(pin.connection.base_url, client) as sdk, sdk_errors():
        result = await sdk.embed_content(model=pin.provider_model_id, contents=texts, config=config)
    return _dense_result(request, {'data': [{'index': i, 'embedding': row.values}
                                            for i, row in enumerate(result.embeddings or ())]})
