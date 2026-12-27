"""Versioned provider dialects behind core operation values and one approved attempt."""

import math
from dataclasses import dataclass

from pydantic import ValidationError

from .operations import (
    DenseResult, Operation, RankedCandidate, RerankResult, SparseResult, SparseWeight,
)
from .wire import AdapterError, AuthMode, Failure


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
AZURE_CHAT = AdapterManifest("azure-openai-chat-completions", 1, Operation.CHAT,
                             OPENAI_CHAT.path, ("azure_key",), _CHAT_PARAMETERS, _CHAT_FEATURES)
AZURE_DENSE = AdapterManifest("azure-openai-embeddings", 1, Operation.DENSE,
                              OPENAI_DENSE.path, ("azure_key",), OPENAI_DENSE.parameters)
TEI_SPARSE = AdapterManifest("tei-embed-sparse", 1, Operation.SPARSE, "embed_sparse", ("none",),
                             ("space", "input_kind", "texts"))
COHERE_RERANK = AdapterManifest("cohere-v2-rerank", 1, Operation.RERANK, "rerank", ("bearer", "none"),
                                 ("model", "query", "candidates", "top_n", "max_tokens_per_doc"))
TEI_RERANK = AdapterManifest("tei-native-rerank", 1, Operation.RERANK, "rerank", ("none",),
                            ("query", "candidates", "top_n"))
LITELLM_RERANK = AdapterManifest("litellm-rerank", 1, Operation.RERANK, "rerank", ("bearer",),
                                 ("model", "query", "candidates", "top_n", "max_tokens_per_doc"))
GEMINI_CHAT = AdapterManifest("gemini-generate-content", 1, Operation.CHAT,
                              "generateContent", ("gemini_key",), _CHAT_PARAMETERS, _CHAT_FEATURES)
GEMINI_DENSE = AdapterManifest("gemini-batch-embed-contents", 1, Operation.DENSE,
                               "batchEmbedContents", ("gemini_key",), OPENAI_DENSE.parameters)
MANIFESTS = (GEMINI_CHAT, GEMINI_DENSE, OPENAI_CHAT, ANTHROPIC_CHAT, OPENAI_DENSE, TEI_SPARSE, COHERE_RERANK, TEI_RERANK,
             LITELLM_RERANK, AZURE_CHAT, AZURE_DENSE)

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


def tei_info(data) -> TeiInfo:
    data = _object(data)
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


def _number(value):
    if type(value) in (float, int):
        try:
            if math.isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise AdapterError(Failure.PROTOCOL)


def embedding_shape(manifest, data):
    """Describe one observed result without asserting representation compatibility."""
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
