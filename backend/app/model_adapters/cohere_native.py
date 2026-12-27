"""Cohere v2 rerank over the attempt-bound HTTPX client."""

from cohere import AsyncClient
from cohere.core.api_error import ApiError

from .wire import AdapterError, Failure, decode_json


async def rerank(client, pin, payload):
    # The saved base includes /v2. The SDK supplies it on rerank. The
    # transport still requires the resulting URL to equal the pinned target.
    if pin.connection.auth != 'bearer' or not pin.connection.base_url.endswith('/v2'):
        raise AdapterError(Failure.UNSUPPORTED)
    sdk = AsyncClient(api_key='managed-transport', base_url=pin.connection.base_url[:-3],
                      httpx_client=client, max_retries=0, log_warning_experimental_features=False)
    try:
        result = await sdk.v2.with_raw_response.rerank(**payload)
    except (ApiError, ValueError, TypeError):
        pass
    else:
        # Do not validate coerced SDK values as evidence of wire correctness.
        return decode_json(result.response.content)
    raise AdapterError(Failure.PROTOCOL)
