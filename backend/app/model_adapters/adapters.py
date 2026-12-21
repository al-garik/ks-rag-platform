"""Versioned provider dialects behind core operation values and one approved attempt."""

import base64
import json
import math
from contextlib import aclosing, asynccontextmanager
from dataclasses import dataclass

from pydantic import ValidationError

from .operations import (
    AssistantMessage, ChatComplete, ChatRequest, ChatResult, DenseRequest, DenseResult,
    Operation, RankedCandidate, RerankRequest, RerankResult, SparseRequest, SparseResult,
    SparseWeight, TextDelta, ToolCall, ToolResult, UserMessage,
)
from .wire import AdapterError, ApprovedAttempt, AuthMode, Failure, decode_json, events, read_json


@dataclass(frozen=True, slots=True)
class AdapterManifest:
    id: str
    version: int
    operation: Operation | str
    path: str  # Relative to the approved base prefix (including any provider version prefix).
    auth_modes: tuple[AuthMode, ...]
    parameters: tuple[str, ...]
    features: frozenset[str] = frozenset()


_CHAT_FEATURES = frozenset({"system_text", "tool_calls", "tool_result_text", "inline_image",
                            "structured_scalar_object", "text_stream"})
_CHAT_PARAMETERS = ("model", "messages", "system", "max_output_tokens", "tools", "structured")
OPENAI_CHAT = AdapterManifest("openai-compatible-chat-completions", 1, Operation.CHAT,
                              "chat/completions", ("bearer", "none"), _CHAT_PARAMETERS, _CHAT_FEATURES)
ANTHROPIC_CHAT = AdapterManifest("anthropic-messages", 1, Operation.CHAT,
                                 "messages", ("anthropic_key", "none"), _CHAT_PARAMETERS, _CHAT_FEATURES)
OPENAI_DENSE = AdapterManifest("openai-compatible-embeddings", 1, Operation.DENSE, "embeddings", ("bearer", "none"),
                               ("model", "space", "input_kind", "texts", "send_dimensions"))
TEI_SPARSE = AdapterManifest("tei-embed-sparse", 1, Operation.SPARSE, "embed_sparse", ("none",),
                             ("space", "input_kind", "texts"))
COHERE_RERANK = AdapterManifest("cohere-v2-rerank", 1, Operation.RERANK, "rerank", ("bearer", "none"),
                                 ("model", "query", "candidates", "top_n", "max_tokens_per_doc"))
TEI_RERANK = AdapterManifest("tei-native-rerank", 1, Operation.RERANK, "rerank", ("none",),
                            ("query", "candidates", "top_n"))
LITELLM_RERANK = AdapterManifest("litellm-rerank", 1, Operation.RERANK, "rerank", ("bearer",),
                                 ("model", "query", "candidates", "top_n", "max_tokens_per_doc"))
MANIFESTS = (OPENAI_CHAT, ANTHROPIC_CHAT, OPENAI_DENSE, TEI_SPARSE, COHERE_RERANK, TEI_RERANK, LITELLM_RERANK)

# Endpoint-only protocol, deliberately not a model binding manifest.
OPENAI_MODEL_LIST = AdapterManifest("openai-compatible-model-list", 1, "openai-model-list",
                                    "models", ("bearer", "none"), ())

TEI_INFO = AdapterManifest("tei-info", 1, "tei-info", "info", ("none",), ())
CONTROL_MANIFESTS = (OPENAI_MODEL_LIST, TEI_INFO)


@dataclass(frozen=True, slots=True)
class TeiInfo:
    model_id: str
    model_revision: str | None
    operation: Operation | None
    max_input_length: int | None


async def inspect_tei(attempt: ApprovedAttempt) -> TeiInfo:
    async with attempt.response(path=TEI_INFO.path, auth_modes=TEI_INFO.auth_modes) as response:
        data = _object(await read_json(response))
    model = data.get('model_id')
    _expect(type(model) is str and 0 < len(model) <= 256)
    revision = data.get('model_sha')
    cap = data.get('max_input_length')
    kind = _object(data.get('model_type'))
    _expect(len(kind) == 1)
    operation = None
    if 'embedding' in kind:
        pooling = _object(kind['embedding']).get('pooling')
        if pooling == 'splade':
            operation = Operation.SPARSE
        elif pooling in ('cls', 'mean', 'last-token'):
            operation = Operation.DENSE
    elif 'reranker' in kind:
        _object(kind['reranker'])
        operation = Operation.RERANK
    return TeiInfo(model, revision if type(revision) is str and 0 < len(revision) <= 256 else None,
                   operation, cap if type(cap) is int and 0 < cap <= 2**31 - 1 else None)


async def verify_model_list(attempt: ApprovedAttempt) -> tuple[str, ...]:
    async with attempt.response(path=OPENAI_MODEL_LIST.path, auth_modes=OPENAI_MODEL_LIST.auth_modes) as response:
        data = _object(await read_json(response))
    _expect(data.get("object") == "list")
    identifiers = []
    for item in _array(data.get("data"), 4096):
        identity = _object(item).get("id")
        _expect(type(identity) is str and 0 < len(identity) <= 256)
        identifiers.append(identity)
    return tuple(identifiers)


def require_support(manifest: AdapterManifest, operation: Operation, features: frozenset[str] = frozenset()):
    if (manifest not in MANIFESTS or manifest.operation != operation or features - manifest.features
            or ("text_stream" in features and features - {"text_stream", "system_text"})
            or ("structured_scalar_object" in features and features & {"tool_calls", "tool_result_text"})):
        raise AdapterError(Failure.UNSUPPORTED)


OperationRequest = ChatRequest | DenseRequest | SparseRequest | RerankRequest
OperationResult = ChatResult | DenseResult | SparseResult | RerankResult
_REQUESTS = {Operation.CHAT: ChatRequest, Operation.DENSE: DenseRequest,
             Operation.SPARSE: SparseRequest, Operation.RERANK: RerankRequest}


def _check_request(manifest, request):
    operation = getattr(request, "operation", None)
    require_support(manifest, operation)
    if type(request) is not _REQUESTS[manifest.operation]:
        raise AdapterError(Failure.INVALID_REQUEST)


async def invoke(manifest: AdapterManifest, request: OperationRequest, attempt: ApprovedAttempt) -> OperationResult:
    _check_request(manifest, request)
    if manifest.operation == Operation.CHAT:
        payload = _chat_payload(manifest, request, stream=False)
    elif manifest == OPENAI_DENSE:
        space = request.space
        prefix = space.query_prefix if request.input_kind == "query" else space.document_prefix
        payload = {"input": [prefix + value for value in request.texts], "model": request.model, "encoding_format": "float"}
        if request.send_dimensions:
            payload["dimensions"] = space.dimension
    elif manifest == TEI_SPARSE:
        space = request.space
        prompt = space.query_prompt if request.input_kind == "query" else space.document_prompt
        payload = {"inputs": list(request.texts), "truncate": False}
        if prompt is not None:
            payload["prompt_name"] = prompt
    elif manifest == TEI_RERANK:
        if request.max_tokens_per_doc is not None:
            raise AdapterError(Failure.UNSUPPORTED)
        payload = {"query": request.query, "texts": [item.text for item in request.candidates],
                   "truncate": False, "return_text": False, "raw_scores": False}
    else:
        payload = {"model": request.model, "query": request.query, "top_n": request.top_n,
                   "documents": [item.text for item in request.candidates]}
        if request.max_tokens_per_doc is not None:
            payload["max_tokens_per_doc"] = request.max_tokens_per_doc
    async with attempt.response(path=manifest.path, auth_modes=manifest.auth_modes, payload=payload,
                                anthropic_version=manifest == ANTHROPIC_CHAT) as response:
        data = await read_json(response)
    if manifest.operation == Operation.CHAT:
        return _chat_result(manifest, request, data)
    if manifest == OPENAI_DENSE:
        return _dense_result(request, data)
    if manifest == TEI_SPARSE:
        return _sparse_result(request, data)
    return (_tei_rerank_result(request, data) if manifest == TEI_RERANK else
            _rerank_result(request, data, unit_interval=manifest != LITELLM_RERANK))


@asynccontextmanager
async def stream_chat(manifest: AdapterManifest, request: ChatRequest, attempt: ApprovedAttempt):
    require_support(manifest, Operation.CHAT, frozenset({"text_stream"}))
    _check_request(manifest, request)
    payload = _chat_payload(manifest, request, stream=True)
    async with attempt.response(path=manifest.path, auth_modes=manifest.auth_modes, payload=payload,
                                anthropic_version=manifest == ANTHROPIC_CHAT, stream=True) as response:
        async with aclosing(events(response)) as frames, aclosing(_chat_stream(manifest, frames)) as stream:
            yield stream


def _chat_payload(manifest, request, *, stream):
    native = manifest == ANTHROPIC_CHAT
    features = {"text_stream"} if stream else set()
    if request.system is not None:
        features.add("system_text")
    if request.tools or any(isinstance(m, AssistantMessage) and m.calls for m in request.messages):
        features.add("tool_calls")
    if any(isinstance(m, ToolResult) for m in request.messages):
        features.add("tool_result_text")
    if any(isinstance(m, UserMessage) and m.image for m in request.messages):
        features.add("inline_image")
    if request.structured is not None:
        features.add("structured_scalar_object")
    require_support(manifest, Operation.CHAT, frozenset(features))
    _validate_history(request)
    messages = []
    payload = {"model": request.model, "messages": messages, "stream": stream,
               "max_tokens" if native else "max_completion_tokens": request.max_output_tokens}
    if request.system is not None:
        if native:
            payload["system"] = request.system
        else:
            messages.append({"role": "system", "content": request.system})
    for message_index, message in enumerate(request.messages):
        if isinstance(message, UserMessage):
            content = message.text
            if message.image:
                image = message.image
                b64 = base64.b64encode(image.data).decode("ascii")
                image_part = ({"type": "image", "source": {"type": "base64", "media_type": image.media_type, "data": b64}}
                              if native else {"type": "image_url", "image_url": {"url": f"data:{image.media_type};base64,{b64}"}})
                content = [{"type": "text", "text": message.text}, image_part]
            # Native tool_result blocks must be first in the following user turn.
            if native and message_index and isinstance(request.messages[message_index - 1], ToolResult):
                messages[-1]["content"].extend(content if isinstance(content, list) else [{"type": "text", "text": content}])
            else:
                messages.append({"role": "user", "content": content})
        elif isinstance(message, AssistantMessage):
            if native:
                content = [{"type": "text", "text": message.text}] if message.text is not None else []
                content.extend({"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments} for c in message.calls)
                messages.append({"role": "assistant", "content": content})
            else:
                wire = {"role": "assistant", "content": message.text}
                if message.calls:
                    wire["tool_calls"] = [{"type": "function", "id": c.id, "function": {"name": c.name,
                        "arguments": _arguments_text(c)}} for c in message.calls]
                messages.append(wire)
        elif native:
            block = {"type": "tool_result", "tool_use_id": message.call_id, "content": message.text}
            if message_index and isinstance(request.messages[message_index - 1], ToolResult):
                messages[-1]["content"].append(block)
            else:
                messages.append({"role": "user", "content": [block]})
        else:
            messages.append({"role": "tool", "tool_call_id": message.call_id, "content": message.text})
    if request.tools:
        if native:
            payload["tools"] = [{"name": t.name, "description": t.description,
                                 "input_schema": t.arguments.wire_schema()} for t in request.tools]
        else:
            payload["tools"] = [{"type": "function", "function": {"name": t.name, "description": t.description,
                                 "parameters": t.arguments.wire_schema(), "strict": True}} for t in request.tools]
    if request.structured is not None:
        schema = request.structured.wire_schema()
        if native:
            payload["output_config"] = {"format": {"type": "json_schema", "schema": schema}}
        else:
            payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "result", "strict": True, "schema": schema}}
    return payload


def _arguments_text(call):
    try:
        return json.dumps(call.arguments, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (ValueError, RecursionError):
        pass
    raise AdapterError(Failure.INVALID_REQUEST)


def _validate_history(request):
    tools = {t.name: t.arguments for t in request.tools}
    if len(tools) != len(request.tools) or not isinstance(request.messages[0], UserMessage):
        raise AdapterError(Failure.INVALID_REQUEST)
    pending = set()
    seen = set()
    for m in request.messages:
        if isinstance(m, ToolResult):
            if m.call_id not in pending:
                raise AdapterError(Failure.INVALID_REQUEST)
            pending.remove(m.call_id)
        elif pending:
            raise AdapterError(Failure.INVALID_REQUEST)
        elif isinstance(m, AssistantMessage):
            for call in m.calls:
                if call.id in seen or call.name not in tools or not tools[call.name].accepts(call.arguments):
                    raise AdapterError(Failure.INVALID_REQUEST)
                pending.add(call.id)
                seen.add(call.id)
    if pending or isinstance(request.messages[-1], AssistantMessage):
        raise AdapterError(Failure.INVALID_REQUEST)


def _expect(condition):
    if not condition:
        raise AdapterError(Failure.PROTOCOL)


def _object(value):
    _expect(type(value) is dict)
    return value


def _array(value, maximum):
    _expect(type(value) is list and len(value) <= maximum)
    return value


def _index(value, count):
    _expect(type(value) is int and 0 <= value < count)
    return value


def _text(value):
    _expect(type(value) is str)
    # Reject isolated surrogate code points even if JSON escaped them.
    _expect(not any(0xD800 <= ord(c) <= 0xDFFF for c in value))
    return value


def _number(value):
    if type(value) in (float, int):
        try:
            if math.isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise AdapterError(Failure.PROTOCOL)


async def inspect_embedding(manifest, attempt, *, model, query_prefix='', dimensions=None, query_prompt=None):
    """One query-side sample. Return shape only, never a reusable vector space."""
    sample = 'Synthetic verification sample about Saturn.'
    if manifest == OPENAI_DENSE:
        payload = {'input': [query_prefix + sample], 'model': model, 'encoding_format': 'float'}
        if dimensions is not None:
            payload['dimensions'] = dimensions
    elif manifest == TEI_SPARSE:
        payload = {'inputs': [sample], 'truncate': False}
        if query_prompt is not None:
            payload['prompt_name'] = query_prompt
    else:
        raise AdapterError(Failure.UNSUPPORTED)
    async with attempt.response(path=manifest.path, auth_modes=manifest.auth_modes, payload=payload) as response:
        data = await read_json(response)
    if manifest == OPENAI_DENSE:
        rows = _array(_object(data).get('data'), 1)
        _expect(len(rows) == 1)
        row = _object(rows[0])
        _index(row.get('index'), 1)
        vector = _array(row.get('embedding'), 8192)
        _expect(len(vector) > 0)
        for number in vector:
            _number(number)
        return {'dimension': len(vector), 'sparse_entries': None}
    rows = _array(data, 1)
    _expect(len(rows) == 1)
    seen = set()
    for value in _array(rows[0], 8192):
        weight = _object(value)
        index = _index(weight.get('index'), 2**32)
        _expect(index not in seen)
        seen.add(index)
        _number(weight.get('value'))
    return {'dimension': None, 'sparse_entries': len(seen)}


def _dense_result(request, data):
    rows = _array(_object(data).get("data"), len(request.texts))
    _expect(len(rows) == len(request.texts))
    ordered = {}
    for row in rows:
        row = _object(row)
        index = _index(row.get("index"), len(rows))
        _expect(index not in ordered)
        vector = _array(row.get("embedding"), request.space.dimension)
        _expect(len(vector) == request.space.dimension)
        ordered[index] = tuple(_number(n) for n in vector)
        if request.space.normalization == "unit":
            _expect(math.isclose(math.hypot(*ordered[index]), 1.0, rel_tol=1e-4))
    return DenseResult(space=request.space, vectors=tuple(ordered[i] for i in range(len(rows))))


def _sparse_result(request, data):
    # TEI EmbedSparseResponse(Vec<Vec<SparseValue>>), not parallel arrays.
    rows = _array(data, len(request.texts))
    _expect(len(rows) == len(request.texts))
    vectors = []
    for row in rows:
        weights = {}
        for entry in _array(row, 8192):
            entry = _object(entry)
            index = _index(entry.get("index"), request.space.vocabulary_size)
            _expect(index not in weights)
            weights[index] = _number(entry.get("value"))
        vectors.append(tuple(SparseWeight(index=i, value=weights[i]) for i in sorted(weights)))
    return SparseResult(space=request.space, vectors=tuple(vectors))


def _tei_rerank_result(request, data):
    rows = _array(data, len(request.candidates))
    _expect(len(rows) == len(request.candidates))
    seen = set()
    results = []
    for value in rows:
        row = _object(value)
        index = _index(row.get('index'), len(rows))
        score = _number(row.get('score'))
        _expect(index not in seen and (not results or results[-1].score >= score))
        seen.add(index)
        results.append(RankedCandidate(id=request.candidates[index].id, score=score))
    return RerankResult(candidates=tuple(results[:request.top_n]))


def _rerank_result(request, data, *, unit_interval=True):
    rows = _array(_object(data).get("results"), request.top_n)
    _expect(len(rows) == request.top_n)
    results = []
    seen = set()
    for row in rows:
        row = _object(row)
        index = _index(row.get("index"), len(request.candidates))
        score = _number(row.get("relevance_score"))
        _expect((not unit_interval or 0 <= score <= 1) and index not in seen and (not results or results[-1].score >= score))
        seen.add(index)
        results.append(RankedCandidate(id=request.candidates[index].id, score=score))
    return RerankResult(candidates=tuple(results))


_OAI_FINISH = {"stop": "stop", "length": "length", "tool_calls": "tool_calls", "content_filter": "filtered"}
_ANT_FINISH = {"end_turn": "stop", "stop_sequence": "stop", "max_tokens": "length", "tool_use": "tool_calls",
               "refusal": "filtered"}


def _finish(mapping, raw):
    _expect(isinstance(raw, str) and raw in mapping)
    return mapping[raw]


def _tool_call(id_, name, arguments):
    arguments = _object(arguments)
    for key, value in arguments.items():
        _text(key)
        if isinstance(value, str):
            _text(value)
    try:
        return ToolCall(id=id_, name=name, arguments=arguments)
    except ValidationError:
        pass
    raise AdapterError(Failure.PROTOCOL)


def _openai_choice(data):
    choices = _array(_object(data).get("choices"), 1)
    _expect(len(choices) == 1)
    choice = _object(choices[0])
    _index(choice.get("index"), 1)
    return choice


def _chat_result(manifest, request, data):
    calls = []
    texts = []
    if manifest == OPENAI_CHAT:
        choice = _openai_choice(data)
        finish = _finish(_OAI_FINISH, choice.get("finish_reason"))
        message = _object(choice.get("message"))
        _expect(message.get("role") == "assistant")
        if message.get("refusal") is not None:
            _text(message["refusal"])
            _expect(finish in {"stop", "filtered"})
            finish = "filtered"
        if message.get("content") is not None:
            texts.append(_text(message["content"]))
        wire_calls = message.get("tool_calls")
        for call in _array([] if wire_calls is None else wire_calls, 16):
            call = _object(call)
            function = _object(call.get("function"))
            _expect(call.get("type") == "function")
            calls.append(_tool_call(call.get("id"), function.get("name"), decode_json(_text(function.get("arguments")))))
    else:
        data = _object(data)
        _expect(data.get("type") == "message" and data.get("role") == "assistant")
        finish = _finish(_ANT_FINISH, data.get("stop_reason"))
        for block in _array(data.get("content"), 32):
            block = _object(block)
            if block.get("type") == "text":
                texts.append(_text(block.get("text")))
            elif block.get("type") == "tool_use":
                calls.append(_tool_call(block.get("id"), block.get("name"), block.get("input")))
            else:
                raise AdapterError(Failure.PROTOCOL)
    text = "".join(texts)
    tools = {t.name: t.arguments for t in request.tools}
    historic_ids = {c.id for m in request.messages if isinstance(m, AssistantMessage) for c in m.calls}
    _expect(bool(calls) == (finish == "tool_calls") and (finish != "stop" or bool(texts)))
    for call in calls:
        _expect(call.id not in historic_ids and call.name in tools and tools[call.name].accepts(call.arguments))
        historic_ids.add(call.id)
    structured = None
    if request.structured is not None and finish == "stop":
        structured = _object(decode_json(text))
        _expect(request.structured.accepts(structured))
        for value in structured.values():
            if isinstance(value, str):
                _text(value)
    return ChatResult(text=text, calls=tuple(calls), finish=finish, structured=structured)


async def _chat_stream(manifest, frames):
    parts = []
    finish = None
    started = False
    block = None
    next_block = 0
    async for event, raw in frames:
        delta = ""
        if manifest == OPENAI_CHAT:
            if raw == b"[DONE]" and event in {None, b"message"}:
                if finish is None:
                    raise AdapterError(Failure.INCOMPLETE_STREAM)
                break
            if event == b"error":
                raise AdapterError(Failure.STREAM_ERROR)
            data = _object(decode_json(raw))
            if "error" in data:
                raise AdapterError(Failure.STREAM_ERROR)
            _expect(event in {None, b"message"} and data.get("object") == "chat.completion.chunk" and finish is None)
            choice = _openai_choice(data)
            piece = _object(choice.get("delta"))
            _expect(not piece.keys() - {"role", "content", "refusal", "tool_calls", "function_call"}
                    and piece.get("role") in (None, "assistant")
                    and all(piece.get(k) is None for k in ("refusal", "tool_calls", "function_call")))
            if piece.get("content") is not None:
                delta = _text(piece["content"])
            if choice.get("finish_reason") is not None:
                finish = _finish(_OAI_FINISH, choice["finish_reason"])
                _expect(finish != "tool_calls")
        else:
            data = _object(decode_json(raw))
            kind = data.get("type")
            _expect(type(kind) is str and kind.isascii() and event == kind.encode("ascii"))
            if kind == "error":
                raise AdapterError(Failure.STREAM_ERROR)
            if kind == "ping":
                continue
            if kind == "message_stop":
                if finish is None or block is not None:
                    raise AdapterError(Failure.INCOMPLETE_STREAM)
                break
            if kind == "message_start":
                _expect(not started)
                msg = _object(data.get("message"))
                _expect(msg.get("role") == "assistant" and msg.get("content") == [] and msg.get("stop_reason") is None)
                started = True
            elif kind == "content_block_start":
                _expect(started and finish is None and block is None)
                content = _object(data.get("content_block"))
                _expect(content.get("type") == "text" and type(data.get("index")) is int and data["index"] == next_block)
                block = next_block
                next_block += 1
                delta = _text(content.get("text"))
            elif kind in {"content_block_delta", "content_block_stop"}:
                _expect(block is not None and type(data.get("index")) is int and data["index"] == block)
                if kind == "content_block_delta":
                    content = _object(data.get("delta"))
                    _expect(content.get("type") == "text_delta")
                    delta = _text(content.get("text"))
                else:
                    block = None
            elif kind == "message_delta":
                _expect(started and block is None and finish is None)
                finish = _finish(_ANT_FINISH, _object(data.get("delta")).get("stop_reason"))
                _expect(finish != "tool_calls")
            else:
                raise AdapterError(Failure.PROTOCOL)
        if delta:
            parts.append(delta)
            yield TextDelta(text=delta)
    else:
        raise AdapterError(Failure.INCOMPLETE_STREAM)
    yield ChatComplete(result=ChatResult(text="".join(parts), finish=finish))
