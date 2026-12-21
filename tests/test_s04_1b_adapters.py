"""Synthetic wire conformance. All I/O ends at the injected transport."""

import asyncio
import base64
import json
import socket
from dataclasses import replace

import httpx
import pytest
from anyio import create_task_group
from pydantic import SecretStr, ValidationError

from backend.app.model_adapters import AdapterError, ApprovedAttempt, Failure, invoke, require_support, stream_chat
from backend.app.model_adapters.adapters import ANTHROPIC_CHAT, COHERE_RERANK, MANIFESTS, OPENAI_CHAT, OPENAI_DENSE, TEI_RERANK, TEI_SPARSE
from backend.app.model_adapters.operations import (
    AssistantMessage, Candidate, ChatComplete, ChatRequest, ChatResult, DenseRequest, DenseResult, DenseSpace, DenseSpaceSettings,
    InlineImage, ObjectShape, Operation, RankedCandidate, RerankRequest, RerankResult, SparseRequest, SparseResult,
    SparseSpace, SparseSpaceSettings, SparseWeight, TextDelta, Tool, ToolCall, ToolResult, UserMessage,
)
from backend.app.model_adapters.wire import BODY_BYTES, EVENT_BYTES, EVENT_COUNT, STREAM_BYTES


BASE = "https://adapter-fixture.invalid:8443/tenant/v1/"
SECRET = SecretStr("synthetic-wire-key")
SHAPE = ObjectShape(fields=(("label", "string"), ("count", "integer")))
SCHEMA = {"type": "object", "properties": {"label": {"type": "string"}, "count": {"type": "integer"}},
          "required": ["label", "count"], "additionalProperties": False}
TOOL = Tool(name="count_items", description="Synthetic tool. Never executed.", arguments=SHAPE)
CALL = ToolCall(id="call_a", name="count_items", arguments={"label": "яблоко", "count": 2})
PNG64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
CHAT = ChatRequest(model="chat-fixture", messages=(UserMessage(text="Здравствуйте"),), max_output_tokens=16, system="system")
DENSE = DenseRequest(model="dense-fixture", texts=("one", "two"), input_kind="document",
                     space=DenseSpace(model_revision="dense-r1", preprocessing="p1", dimension=2,
                                      metric="cosine", normalization="unit", query_prefix="q: ", document_prefix="d: "))
SPARSE = SparseRequest(texts=("one", "two"), input_kind="query",
                       space=SparseSpace(model_revision="sparse-r1", encoding="tokenizer-r1/float", preprocessing="p1",
                                         vocabulary_size=50, query_prompt="query", document_prompt="passage"))
RERANK = RerankRequest(model="rerank-fixture", query="one", candidates=(Candidate(id="first", text="same"),
                       Candidate(id="second", text="same"), Candidate(id="third", text="other")),
                       top_n=2, max_tokens_per_doc=120)


@pytest.mark.parametrize('request_type,saved,settings_type', (
    (DenseRequest, DENSE, DenseSpaceSettings), (SparseRequest, SPARSE, SparseSpaceSettings),
))
def test_configuration_settings_cannot_be_used_as_executable_embedding_space(request_type, saved, settings_type):
    settings = saved.space.model_dump(exclude={'model_revision'})
    draft = settings_type.model_validate(settings)
    request = saved.model_dump()
    for value in (settings, draft):
        with pytest.raises(ValidationError):
            request_type.model_validate({**request, 'space': value})


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("a synthetic wire test attempted real network I/O")

    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "connect_ex", forbidden)
    monkeypatch.setattr(socket.socket, "sendto", forbidden)


class Body(httpx.AsyncByteStream):
    def __init__(self, chunks, *, block=False, error=None):
        self.chunks, self.block, self.error = chunks, block, error
        self.started = asyncio.Event()
        self.cancelled = False
        self.closed = False
        self.read_count = 0

    async def __aiter__(self):
        for chunk in self.chunks:
            self.read_count += 1
            yield chunk
        self.started.set()
        if self.block:
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                self.cancelled = True
                raise
        if self.error:
            raise self.error

    async def aclose(self):
        await asyncio.sleep(0)  # Prove cleanup survives a cancellation checkpoint.
        self.closed = True


class Wire:
    def __init__(self, manifest, *replies, base=BASE, path=None, secret=SECRET, auth=None):
        self.handoffs = []
        self.replies = iter(replies)
        self.manifest = manifest
        self.base = base
        self.path = path or manifest.path
        self.auth = auth if auth is not None else manifest.auth_modes[0]
        self.secret = None if auth is None and manifest == TEI_SPARSE else secret

    async def observe(self, request):
        self.handoffs.append(request)
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        if callable(reply):
            return await reply()
        return reply

    def attempt(self):
        return ApprovedAttempt(httpx.MockTransport(self.observe), base_url=self.base, path=self.path,
                               auth=self.auth, secret=self.secret)

    def check(self, index, path, payload, *, streaming=False):
        r = self.handoffs[index]
        assert r.method == "POST"
        assert str(r.url) == BASE + path
        assert json.loads(r.content) == payload
        assert r.headers["content-length"] == str(len(r.content))
        headers = dict(r.headers)
        del headers["content-length"]
        expected = {"host": "adapter-fixture.invalid:8443", "content-type": "application/json", "accept-encoding": "identity",
                    "accept": "text/event-stream" if streaming else "application/json"}
        if self.manifest == ANTHROPIC_CHAT:
            expected["anthropic-version"] = "2023-06-01"
        if self.auth == "anthropic_key":
            expected["x-api-key"] = "synthetic-wire-key"
        elif self.auth == "bearer":
            expected["authorization"] = "Bearer synthetic-wire-key"
        assert headers == expected


def run(coro):
    return asyncio.run(coro)


def reply(data):
    return httpx.Response(200, json=data)


def chat_reply(manifest, text=None, *, tools=False, finish=None):
    if manifest == OPENAI_CHAT:
        message = {"role": "assistant", "content": text}
        if tools:
            message["tool_calls"] = [{"id": "call_a", "type": "function", "function": {"name": "count_items",
                                     "arguments": '{"label":"яблоко","count":2}'}}]
        return reply({"id": "c", "model": "chat-fixture", "object": "chat.completion", "choices": [
            {"index": 0, "finish_reason": finish or ("tool_calls" if tools else "stop"), "message": message}]})
    content = [] if text is None else [{"type": "text", "text": text}]
    if tools:
        content.append({"type": "tool_use", "id": "call_a", "name": "count_items",
                        "input": {"label": "яблоко", "count": 2}})
    return reply({"id": "m", "role": "assistant", "type": "message", "model": "chat-fixture", "content": content,
                  "stop_reason": finish or ("tool_use" if tools else "end_turn")})


def chat_body(manifest, messages, *, stream=False):
    if manifest == OPENAI_CHAT:
        return {"model": "chat-fixture", "max_completion_tokens": 16, "stream": stream,
                "messages": [{"role": "system", "content": "system"}, *messages]}
    return {"model": "chat-fixture", "max_tokens": 16, "system": "system", "stream": stream, "messages": messages}


@pytest.mark.parametrize("manifest,path", [(OPENAI_CHAT, "chat/completions"), (ANTHROPIC_CHAT, "messages")])
def test_chat_tool_call_result_roundtrip(manifest, path):
    wire = Wire(manifest, chat_reply(manifest, tools=True), chat_reply(manifest, "Готово"))
    req = CHAT.model_copy(update={"tools": (TOOL,)})
    first = run(invoke(manifest, req, wire.attempt()))
    assert first == ChatResult(text="", finish="tool_calls", calls=(CALL,))
    req = req.model_copy(update={"messages": (*CHAT.messages, AssistantMessage(calls=first.calls),
                  ToolResult(call_id=first.calls[0].id, text="2 counted"), UserMessage(text="Now answer"))})
    assert run(invoke(manifest, req, wire.attempt())) == ChatResult(text="Готово", finish="stop")
    user = {"role": "user", "content": "Здравствуйте"}
    if manifest == OPENAI_CHAT:
        tools = [{"type": "function", "function": {"name": "count_items", "description": TOOL.description,
                                                   "strict": True, "parameters": SCHEMA}}]
        roundtrip = [{"role": "assistant", "content": None, "tool_calls": [{"id": "call_a", "type": "function",
                       "function": {"name": "count_items", "arguments": '{"label":"яблоко","count":2}'}}]},
                     {"role": "tool", "tool_call_id": "call_a", "content": "2 counted"},
                     {"role": "user", "content": "Now answer"}]
    else:
        tools = [{"name": "count_items", "description": TOOL.description, "input_schema": SCHEMA}]
        roundtrip = [{"role": "assistant", "content": [{"type": "tool_use", "id": "call_a", "name": "count_items",
                                                       "input": {"label": "яблоко", "count": 2}}]},
                     {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "call_a", "content": "2 counted"},
                                                    {"type": "text", "text": "Now answer"}]}]
    assert len(wire.handoffs) == 2
    wire.check(0, path, chat_body(manifest, [user]) | {"tools": tools})
    wire.check(1, path, chat_body(manifest, [user, *roundtrip]) | {"tools": tools})


@pytest.mark.parametrize("manifest,path", [(OPENAI_CHAT, "chat/completions"), (ANTHROPIC_CHAT, "messages")])
def test_inline_vision_and_structured_schema(manifest, path):
    structured = '{"label":"pixel","count":1}'
    wire = Wire(manifest, chat_reply(manifest, structured), chat_reply(manifest, '{"label":"pixel","count":true}'))
    message = UserMessage(text="Count the pixels", image=InlineImage(media_type="image/png", data=base64.b64decode(PNG64)))
    req = CHAT.model_copy(update={"messages": (message,), "structured": SHAPE})
    assert run(invoke(manifest, req, wire.attempt())) == ChatResult(text=structured, finish="stop",
                                                                  structured={"label": "pixel", "count": 1})
    if manifest == OPENAI_CHAT:
        image = {"type": "image_url", "image_url": {"url": "data:image/png;base64," + PNG64}}
        option = {"response_format": {"type": "json_schema", "json_schema": {"name": "result", "strict": True, "schema": SCHEMA}}}
    else:
        image = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": PNG64}}
        option = {"output_config": {"format": {"type": "json_schema", "schema": SCHEMA}}}
    wire.check(0, path, chat_body(manifest, [{"role": "user", "content": [{"type": "text", "text": "Count the pixels"}, image]}]) | option)
    with pytest.raises(AdapterError, match="provider_protocol"):
        run(invoke(manifest, req, wire.attempt()))
    assert len(wire.handoffs) == 2


@pytest.mark.parametrize("kind,prefix,send_dimensions", [("document", "d: ", False), ("query", "q: ", True)])
def test_dense_reorders_by_index_and_keeps_space(kind, prefix, send_dimensions):
    wire = Wire(OPENAI_DENSE, reply({"data": [{"index": 1, "embedding": [0, 1]}, {"index": 0, "embedding": [1, 0]}]}))
    request = DENSE.model_copy(update={"input_kind": kind, "send_dimensions": send_dimensions})
    assert run(invoke(OPENAI_DENSE, request, wire.attempt())) == DenseResult(space=DENSE.space, vectors=((1., 0.), (0., 1.)))
    wire.check(0, "embeddings", {"input": [prefix + "one", prefix + "two"], "model": "dense-fixture",
                               "encoding_format": "float"} | ({"dimensions": 2} if send_dimensions else {}))
    assert len(wire.handoffs) == 1


@pytest.mark.parametrize("kind,prompt", [("document", "passage"), ("query", "query")])
def test_sparse_weights_canonical_order_and_prompt(kind, prompt):
    wire = Wire(TEI_SPARSE, reply([[{"index": 9, "value": .2}, {"index": 2, "value": 2}], []]))
    request = SPARSE.model_copy(update={"input_kind": kind})
    assert run(invoke(TEI_SPARSE, request, wire.attempt())) == SparseResult(space=SPARSE.space, vectors=(
        (SparseWeight(index=2, value=2.), SparseWeight(index=9, value=.2)), ()))
    wire.check(0, "embed_sparse", {"inputs": ["one", "two"], "prompt_name": prompt, "truncate": False})
    assert len(wire.handoffs) == 1


def test_rerank_maps_indexes_to_identity_not_duplicate_text():
    wire = Wire(COHERE_RERANK, reply({"results": [{"index": 1, "relevance_score": .9}, {"index": 0, "relevance_score": .3}]}))
    assert run(invoke(COHERE_RERANK, RERANK, wire.attempt())) == RerankResult(candidates=(
        RankedCandidate(id="second", score=.9), RankedCandidate(id="first", score=.3)))
    wire.check(0, "rerank", {"model": "rerank-fixture", "query": "one", "top_n": 2,
                            "documents": ["same", "same", "other"], "max_tokens_per_doc": 120})
    assert len(wire.handoffs) == 1


def event(data, name=None):
    return (f"event: {name}\r\n".encode() if name else b"") + b"data: " + json.dumps(data, ensure_ascii=False).encode() + b"\r\n\r\n"


def chunk(delta, finish=None):
    return event({"object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]})


def native(name, **data):
    return event({"type": name, **data}, name)


def stream_frames(manifest):
    if manifest == OPENAI_CHAT:
        return [chunk({"role": "assistant", "refusal": None}), chunk({"content": "Привет"}), chunk({"content": "!"}),
                chunk({}, "stop"), b"data: [DONE]\n\n"]
    return [native("message_start", message={"role": "assistant", "content": [], "stop_reason": None}),
            native("ping"), native("content_block_start", index=0, content_block={"type": "text", "text": "Привет"}),
            native("content_block_delta", index=0, delta={"type": "text_delta", "text": "!"}),
            native("content_block_stop", index=0), native("message_delta", delta={"stop_reason": "end_turn"}), native("message_stop")]


def sse(body):
    return httpx.Response(200, headers={"Content-Type": "text/event-stream; charset=utf-8"}, stream=body)


async def consume(manifest, wire, request=CHAT, out=None):
    if out is None:
        out = []
    async with stream_chat(manifest, request, wire.attempt()) as stream:
        async for message in stream:
            out.append(message)
    return out


@pytest.mark.parametrize("manifest,path", [(OPENAI_CHAT, "chat/completions"), (ANTHROPIC_CHAT, "messages")])
@pytest.mark.parametrize("ending", ["terminal", "eof", "error"])
def test_stream_terminal_error_or_truncation(manifest, path, ending):
    frames = stream_frames(manifest)
    if ending == "error":
        frames[-1] = event({"error": {"message": "synthetic-wire-key"}}) if manifest == OPENAI_CHAT else native(
            "error", error={"type": "overloaded_error", "message": "synthetic-wire-key"})
    elif ending == "eof":
        frames.pop()
    raw = b": heartbeat\n\n" + b"".join(frames)
    body = Body([raw[i:i+7] for i in range(0, len(raw), 7)])  # Split lines and multibyte text.
    wire = Wire(manifest, sse(body))
    out = []
    expected = [TextDelta(text="Привет"), TextDelta(text="!")]
    if ending == "terminal":
        assert run(consume(manifest, wire, out=out)) == [*expected, ChatComplete(result=ChatResult(text="Привет!", finish="stop"))]
    else:
        code = Failure.INCOMPLETE_STREAM if ending == "eof" else Failure.STREAM_ERROR
        with pytest.raises(AdapterError) as caught:
            run(consume(manifest, wire, out=out))
        assert caught.value.code == code and "synthetic-wire-key" not in str(caught.value)
        assert out == expected
    assert body.closed and len(wire.handoffs) == 1
    wire.check(0, path, chat_body(manifest, [{"role": "user", "content": "Здравствуйте"}], stream=True), streaming=True)


@pytest.mark.parametrize("manifest", [OPENAI_CHAT, ANTHROPIC_CHAT])
@pytest.mark.parametrize("mode", ["early_exit", "task_cancel", "scope_cancel"])
def test_close_stream_after_consumer_exit_or_cancellation(manifest, mode):
    body = Body(stream_frames(manifest)[:-3], block=True)
    wire = Wire(manifest, sse(body))

    async def check():
        if mode == "early_exit":
            async with stream_chat(manifest, CHAT, wire.attempt()) as stream:
                assert await anext(stream) == TextDelta(text="Привет")
        elif mode == "scope_cancel":
            async with create_task_group() as tasks:
                tasks.start_soon(consume, manifest, wire)
                await body.started.wait()
                tasks.cancel_scope.cancel()
        else:
            task = asyncio.create_task(consume(manifest, wire))
            await body.started.wait()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert body.cancelled == (mode != "early_exit")
        assert body.closed and len(wire.handoffs) == 1
    async def bounded():
        async with asyncio.timeout(2):
            await check()
    run(bounded())


@pytest.mark.parametrize("manifest,req", [(OPENAI_CHAT, CHAT), (ANTHROPIC_CHAT, CHAT), (OPENAI_DENSE, DENSE),
                                         (TEI_SPARSE, SPARSE), (COHERE_RERANK, RERANK)])
def test_cancel_before_headers_and_concurrent_reuse(manifest, req):
    async def check():
        ready = asyncio.Event()
        cancelled = False

        async def blocked():
            nonlocal cancelled
            ready.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                cancelled = True
                raise
        wire = Wire(manifest, blocked)
        attempt = wire.attempt()
        task = asyncio.create_task(invoke(manifest, req, attempt))
        await ready.wait()
        with pytest.raises(AdapterError, match="attempt_used"):
            await invoke(manifest, req, attempt)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(AdapterError, match="attempt_used"):
            await invoke(manifest, req, attempt)
        assert cancelled and len(wire.handoffs) == 1
    async def bounded():
        async with asyncio.timeout(2):
            await check()
    run(bounded())


@pytest.mark.parametrize("status,code", [(307, Failure.HTTP_STATUS), (401, Failure.AUTH), (429, Failure.RATE_LIMITED),
                                        (503, Failure.HTTP_STATUS)])
def test_no_redirect_retry_or_error_body_read(status, code):
    body = Body([b"synthetic-wire-key"])
    wire = Wire(OPENAI_CHAT, httpx.Response(status, headers={"Location": "https://redirect.invalid/"}, stream=body))
    attempt = wire.attempt()
    with pytest.raises(AdapterError) as caught:
        run(invoke(OPENAI_CHAT, CHAT, attempt))
    assert caught.value.code == code and body.closed and body.read_count == 0
    with pytest.raises(AdapterError, match="attempt_used"):
        run(invoke(OPENAI_CHAT, CHAT, attempt))
    assert len(wire.handoffs) == 1


@pytest.mark.parametrize("error,code", [(httpx.ConnectError("fake-private-url"), Failure.TRANSPORT),
                                        (httpx.ReadTimeout("synthetic-wire-key"), Failure.TIMEOUT)])
@pytest.mark.parametrize("after_headers", [False, True])
def test_transport_errors_are_redacted_and_not_retried(error, code, after_headers):
    body = Body([], error=error)
    wire = Wire(OPENAI_CHAT, httpx.Response(200, headers={"content-type": "application/json"}, stream=body) if after_headers else error)
    with pytest.raises(AdapterError) as caught:
        run(invoke(OPENAI_CHAT, CHAT, wire.attempt()))
    assert caught.value.code == code and caught.value.__context__ is None and caught.value.__cause__ is None
    assert len(wire.handoffs) == 1 and body.closed == after_headers


@pytest.mark.parametrize("manifest,req,data", [
    (OPENAI_DENSE, DENSE, {"data": [{"index": 1, "embedding": [1, 0]}, {"index": 1, "embedding": [0, 1]}]}),
    (OPENAI_DENSE, DENSE, {"data": [{"index": 0, "embedding": [1]}, {"index": 1, "embedding": [0, 1]}]}),
    (OPENAI_DENSE, DENSE, {"data": [{"index": 0, "embedding": [True, 0]}, {"index": 1, "embedding": [0, 1]}]}),
    (OPENAI_DENSE, DENSE, {"data": [{"index": 0, "embedding": [2, 0]}, {"index": 1, "embedding": [0, 1]}]}),
    (TEI_SPARSE, SPARSE, [[{"index": 9, "value": .2}, {"index": 9, "value": 2}], []]),
    (TEI_SPARSE, SPARSE, [[{"index": 50, "value": .2}], []]),
    (TEI_SPARSE, SPARSE, [[{"index": -1, "value": .2}], []]),
    (TEI_SPARSE, SPARSE, [[]]),
    # Not the pinned TEI wire dialect: router/src/http/types.rs declares Vec<Vec<SparseValue>>.
    (TEI_SPARSE, SPARSE, [{"indices": [2, 9], "values": [2.0, 0.2]}, {"indices": [], "values": []}]),
    (COHERE_RERANK, RERANK, {"results": [{"index": 1, "relevance_score": .1}, {"index": 0, "relevance_score": .3}]}),
    (COHERE_RERANK, RERANK, {"results": [{"index": 1, "relevance_score": .9}, {"index": 1, "relevance_score": .3}]}),
    (COHERE_RERANK, RERANK, {"results": [{"index": 3, "relevance_score": .9}, {"index": 1, "relevance_score": .3}]}),
    (COHERE_RERANK, RERANK, {"results": [{"index": 1, "relevance_score": 1.1}, {"index": 0, "relevance_score": .3}]}),
])
def test_reject_invalid_vector_and_rank_shapes(manifest, req, data):
    wire = Wire(manifest, reply(data))
    with pytest.raises(AdapterError, match="provider_protocol"):
        run(invoke(manifest, req, wire.attempt()))
    assert len(wire.handoffs) == 1


@pytest.mark.parametrize("data", [b"{", b'{"data":[],"data":[]}', b"[" * 4000, b"\xff", b"NaN",
                                  b'[[{"index":3,"value":1e500}],[]]', b'[[{"index":3,"value":' + b"9" * 400 + b'}],[]]'])
def test_reject_malformed_json_or_nonfinite_wire_values(data):
    wire = Wire(TEI_SPARSE, httpx.Response(200, headers={"Content-Type": "application/json"}, content=data))
    with pytest.raises(AdapterError, match="provider_protocol"):
        run(invoke(TEI_SPARSE, SPARSE, wire.attempt()))
    assert len(wire.handoffs) == 1


@pytest.mark.parametrize("streaming,chunks", [(False, [b" " * BODY_BYTES, b"x"]),
    (True, [b"data: " + b"x" * EVENT_BYTES]), (True, [b":\n\n" * (STREAM_BYTES // 3), b"xxxx"]),
    (True, [event({"type": "ping"}, "ping")] * (EVENT_COUNT + 1))])
def test_body_event_byte_and_event_count_limits(streaming, chunks):
    body = Body(chunks)
    wire = Wire(ANTHROPIC_CHAT, sse(body) if streaming else httpx.Response(200, headers={"Content-Type": "application/json"}, stream=body))
    with pytest.raises(AdapterError, match="response_limit"):
        run(consume(ANTHROPIC_CHAT, wire) if streaming else invoke(ANTHROPIC_CHAT, CHAT, wire.attempt()))
    assert body.closed and len(wire.handoffs) == 1


@pytest.mark.parametrize("headers", [{"content-type": "text/plain"}, {"content-type": "application/json", "content-encoding": "gzip"}])
def test_reject_unexpected_media_or_content_encoding(headers):
    body = Body([b"synthetic-wire-key"])
    wire = Wire(OPENAI_CHAT, httpx.Response(200, headers=headers, stream=body))
    with pytest.raises(AdapterError, match="provider_protocol"):
        run(invoke(OPENAI_CHAT, CHAT, wire.attempt()))
    assert body.closed and body.read_count == 0 and len(wire.handoffs) == 1


def test_manifest_and_unsupported_or_unapproved_inputs_never_send():
    assert [(m.id, m.version, m.operation, m.path, m.auth_modes) for m in MANIFESTS] == [
        ("openai-compatible-chat-completions", 1, Operation.CHAT, "chat/completions", ("bearer", "none")),
        ("anthropic-messages", 1, Operation.CHAT, "messages", ("anthropic_key", "none")),
        ("openai-compatible-embeddings", 1, Operation.DENSE, "embeddings", ("bearer", "none")),
        ("tei-embed-sparse", 1, Operation.SPARSE, "embed_sparse", ("none",)),
        ("cohere-v2-rerank", 1, Operation.RERANK, "rerank", ("bearer", "none")),
        ("tei-native-rerank", 1, Operation.RERANK, "rerank", ("none",)),
        ("litellm-rerank", 1, Operation.RERANK, "rerank", ("bearer",)),
    ]
    requests = (ChatRequest, ChatRequest, DenseRequest, SparseRequest, RerankRequest, RerankRequest, RerankRequest)
    for manifest, model in zip(MANIFESTS, requests, strict=True):
        unsupported = {'model', 'max_tokens_per_doc'} if manifest == TEI_RERANK else set()
        assert set(manifest.parameters) == set(model.model_fields) - {'operation'} - unsupported
    for feature in ("reasoning", "tool_result_image", "remote_image", "discover", "token_count", "tool_stream"):
        with pytest.raises(AdapterError, match="unsupported"):
            require_support(OPENAI_CHAT, Operation.CHAT, frozenset({feature}))
    for manifest, request in [(OPENAI_CHAT, DENSE), (replace(OPENAI_CHAT, version=2), CHAT)]:
        wire = Wire(manifest)
        with pytest.raises(AdapterError, match="unsupported"):
            run(invoke(manifest, request, wire.attempt()))
        assert wire.handoffs == []
    wire = Wire(OPENAI_DENSE)
    with pytest.raises(AdapterError, match="unsupported"):
        run(consume(OPENAI_DENSE, wire, DENSE))
    assert wire.handoffs == []
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ChatRequest(**CHAT.model_dump(), temperature=.3)
    for secret in (None, SecretStr("header\r\ninjection")):
        wire = Wire(OPENAI_CHAT, secret=secret)
        with pytest.raises(AdapterError, match="invalid_request"):
            run(invoke(OPENAI_CHAT, CHAT, wire.attempt()))
        assert wire.handoffs == []
    wire = Wire(OPENAI_CHAT, path="embeddings")
    with pytest.raises(AdapterError, match="invalid_request"):
        run(invoke(OPENAI_CHAT, CHAT, wire.attempt()))
    assert wire.handoffs == []


@pytest.mark.parametrize("manifest", [OPENAI_CHAT, ANTHROPIC_CHAT])
def test_no_silent_drops_on_unproved_chat_feature_combinations_or_bad_tool_ids(manifest):
    wire = Wire(manifest)
    tool_req = CHAT.model_copy(update={"tools": (TOOL,)})
    with pytest.raises(AdapterError, match="unsupported"):
        require_support(manifest, Operation.CHAT, frozenset({"text_stream", "tool_calls"}))
    with pytest.raises(AdapterError, match="unsupported"):
        run(consume(manifest, wire, tool_req))
    with pytest.raises(AdapterError, match="unsupported"):
        run(invoke(manifest, tool_req.model_copy(update={"structured": SHAPE}), wire.attempt()))
    bad = tool_req.model_copy(update={"messages": (*CHAT.messages, AssistantMessage(calls=(CALL,)),
                                        ToolResult(call_id="unknown", text="2"))})
    with pytest.raises(AdapterError, match="invalid_request"):
        run(invoke(manifest, bad, wire.attempt()))
    assert wire.handoffs == []


def test_no_ambient_proxy_auth_headers_or_network(monkeypatch):
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "OPENAI_BASE_URL", "ANTHROPIC_BASE_URL",
                 "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_CUSTOM_HEADERS", "ANTHROPIC_CUSTOM_HEADERS",
                 "LANGSMITH_TRACING", "OTEL_EXPORTER_OTLP_ENDPOINT"):
        monkeypatch.setenv(name, "http://ambient.fixture.invalid:9876")
    for manifest, path in [(OPENAI_CHAT, "chat/completions"), (ANTHROPIC_CHAT, "messages")]:
        wire = Wire(manifest, chat_reply(manifest, "fixture"))
        assert run(invoke(manifest, CHAT, wire.attempt())).text == "fixture"
        wire.check(0, path, chat_body(manifest, [{"role": "user", "content": "Здравствуйте"}]))
        assert len(wire.handoffs) == 1


@pytest.mark.parametrize("base,path", [("https://fixture.invalid:bad/", "chat/completions"),
    ("https://name:synthetic-url-secret@fixture.invalid/", "chat/completions"),
    ("https://fixture.invalid/?query=synthetic-url-secret", "chat/completions"), (BASE, "../messages"),
    (BASE, "chat/сообщения"), (BASE, "chat/%2fcompletions")])
def test_invalid_destination_configuration_is_redacted_before_send(base, path):
    wire = Wire(OPENAI_CHAT, base=base, path=path)
    with pytest.raises(AdapterError, match="^invalid_request$") as caught:
        wire.attempt()
    assert caught.value.__context__ is None and wire.handoffs == []


def test_oversized_request_rejected_without_transport():
    wire = Wire(OPENAI_DENSE)
    # Each document is individually within limits, but UTF-8 bytes exceed the wire cap.
    oversized = DENSE.model_copy(update={"texts": ("я" * 32768,) * 32})
    with pytest.raises(AdapterError, match="invalid_request"):
        run(invoke(OPENAI_DENSE, oversized, wire.attempt()))
    assert wire.handoffs == []


@pytest.mark.parametrize("manifest,request_value,data,path,expected", [
    (OPENAI_CHAT, CHAT, None, "chat/completions", chat_body(OPENAI_CHAT, [{"role": "user", "content": "Здравствуйте"}])),
    (ANTHROPIC_CHAT, CHAT, None, "messages", chat_body(ANTHROPIC_CHAT, [{"role": "user", "content": "Здравствуйте"}])),
    (OPENAI_DENSE, DENSE, {"data": [{"index": 0, "embedding": [1, 0]}, {"index": 1, "embedding": [0, 1]}]},
     "embeddings", {"input": ["d: one", "d: two"], "model": "dense-fixture", "encoding_format": "float"}),
    (COHERE_RERANK, RERANK, {"results": [{"index": 1, "relevance_score": .9}, {"index": 0, "relevance_score": .3}]},
     "rerank", {"model": "rerank-fixture", "query": "one", "top_n": 2, "documents": ["same", "same", "other"],
                "max_tokens_per_doc": 120}),
])
def test_explicit_no_auth_compatible_lan_dialects(manifest, request_value, data, path, expected, monkeypatch):
    # Compatible existing proxy/direct routes, not a live service or a LiteLLM installation.
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-ambient-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic-ambient-key")
    response = chat_reply(manifest, "fixture") if data is None else reply(data)
    wire = Wire(manifest, response, auth="none", secret=None)
    run(invoke(manifest, request_value, wire.attempt()))
    wire.check(0, path, expected)
    assert len(wire.handoffs) == 1


@pytest.mark.parametrize("manifest,req,auth,secret,code", [
    (OPENAI_CHAT, CHAT, "none", SECRET, Failure.INVALID_REQUEST),
    (OPENAI_CHAT, CHAT, "bearer", None, Failure.INVALID_REQUEST),
    (OPENAI_CHAT, CHAT, "anthropic_key", SECRET, Failure.UNSUPPORTED),
    (ANTHROPIC_CHAT, CHAT, "bearer", SECRET, Failure.UNSUPPORTED),
    (TEI_SPARSE, SPARSE, "bearer", SECRET, Failure.UNSUPPORTED),
])
def test_auth_mode_and_key_mismatch_never_sends(manifest, req, auth, secret, code):
    wire = Wire(manifest, auth=auth, secret=secret)
    with pytest.raises(AdapterError) as caught:
        run(invoke(manifest, req, wire.attempt()))
    assert caught.value.code == code and wire.handoffs == []


def test_no_auth_is_not_fallback_after_provider_auth_failure():
    wire = Wire(OPENAI_CHAT, httpx.Response(401))
    with pytest.raises(AdapterError, match="provider_auth"):
        run(invoke(OPENAI_CHAT, CHAT, wire.attempt()))
    assert len(wire.handoffs) == 1
    assert wire.handoffs[0].headers["authorization"] == "Bearer synthetic-wire-key"


@pytest.mark.parametrize("manifest", [OPENAI_CHAT, ANTHROPIC_CHAT])
def test_no_auth_stream_has_no_credential_headers(manifest):
    body = Body(stream_frames(manifest))
    wire = Wire(manifest, sse(body), auth="none", secret=None)
    assert run(consume(manifest, wire))[-1] == ChatComplete(result=ChatResult(text="Привет!", finish="stop"))
    wire.check(0, manifest.path, chat_body(manifest, [{"role": "user", "content": "Здравствуйте"}], stream=True), streaming=True)
    assert len(wire.handoffs) == 1 and body.closed


@pytest.mark.parametrize('bad', [
    [{'index': 0, 'score': .9}, {'index': 0, 'score': .8}, {'index': 2, 'score': .2}],
    [{'index': 0, 'score': .2}, {'index': 1, 'score': .8}, {'index': 2, 'score': .2}],
    [{'index': 0, 'score': True}, {'index': 1, 'score': .8}, {'index': 2, 'score': .2}],
    {'results': [{'index': 0, 'relevance_score': .8}]},
])
def test_native_tei_rejects_wrong_dialect_duplicate_indexes_and_bad_order(bad):
    wire = Wire(TEI_RERANK, reply(bad), auth='none', secret=None)
    request = RERANK.model_copy(update={'max_tokens_per_doc': None})
    with pytest.raises(AdapterError, match='provider_protocol'):
        run(invoke(TEI_RERANK, request, wire.attempt()))
    assert len(wire.handoffs) == 1
    unsupported = Wire(TEI_RERANK, auth='none', secret=None)
    with pytest.raises(AdapterError, match='unsupported'):
        run(invoke(TEI_RERANK, RERANK, unsupported.attempt()))
    assert not unsupported.handoffs
