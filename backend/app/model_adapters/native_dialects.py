"""Typed native operations not supplied by the selected OpenAI SDK."""

from .adapters import COHERE_RERANK, LITELLM_RERANK, TEI_RERANK, _rerank_result, _sparse_result, _tei_rerank_result
from .operations import RerankRequest, SparseRequest
from .wire import AdapterError, Failure, decode_json


RERANK = (TEI_RERANK, LITELLM_RERANK, COHERE_RERANK)


def sparse_payload(pin, texts, input_kind):
    request = SparseRequest(space=pin.settings, input_kind=input_kind, texts=texts)
    prompt = request.space.query_prompt if input_kind == 'query' else request.space.document_prompt
    body = {'inputs': list(request.texts), 'truncate': False}
    if prompt is not None:
        body['prompt_name'] = prompt
    return request, body


def rerank_payload(pin, manifest, candidates, query, top_n):
    bound = pin.settings.top_n
    if top_n is not None and (type(top_n) is not int or not 1 <= top_n <= bound):
        raise AdapterError(Failure.INVALID_REQUEST)
    request = RerankRequest(model=pin.provider_model_id, query=query, candidates=candidates,
        top_n=min(bound if top_n is None else top_n, len(candidates)), max_tokens_per_doc=pin.settings.max_tokens_per_doc)
    values = [item.text for item in request.candidates]
    if manifest == TEI_RERANK:
        if request.max_tokens_per_doc is not None:
            raise AdapterError(Failure.UNSUPPORTED)
        body = {'query': request.query, 'texts': values, 'truncate': False, 'return_text': False, 'raw_scores': False}
    else:
        body = {'model': request.model, 'query': request.query, 'documents': values, 'top_n': request.top_n}
        if request.max_tokens_per_doc is not None:
            body['max_tokens_per_doc'] = request.max_tokens_per_doc
    return request, body


def exact_payload(body, *, expected):
    if decode_json(body) != expected:
        raise AdapterError(Failure.INVALID_REQUEST)


async def post(client, endpoint, path, body):
    response = await client.post(endpoint + '/' + path, json=body)
    if response.status_code != 200:
        code = {401: Failure.AUTH, 403: Failure.AUTH, 429: Failure.RATE_LIMITED}.get(response.status_code, Failure.HTTP_STATUS)
        raise AdapterError(code)
    return decode_json(response.content)


def sparse_result(request, data):
    return _sparse_result(request, data)


def rerank_result(request, manifest, data):
    if manifest == TEI_RERANK:
        if not isinstance(data, list) or len(request.candidates) != len(data):
            raise AdapterError(Failure.PROTOCOL)
        return _tei_rerank_result(request, data)
    return _rerank_result(request, data, unit_interval=manifest != LITELLM_RERANK)
