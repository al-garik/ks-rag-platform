"""Guard delivery of native SDK events, including events buffered by a decoder."""

from .wire import AdapterError


class NativeStream:
    def __init__(self, stream, lifetime, *, errors, failure):
        self._native = stream
        self._events = aiter(stream)
        self._lifetime = lifetime
        self._errors = errors
        self._failure = failure

    def __aiter__(self):
        return self

    async def __anext__(self):
        self._lifetime.check()
        try:
            event = await anext(self._events)
        except self._errors as error:
            code = self._failure(error)
        else:
            await self._lifetime.deliver()
            return event
        raise AdapterError(code)

    async def __aenter__(self):
        self._lifetime.check()
        await self._native.__aenter__()
        return self

    async def __aexit__(self, *exc):
        return await self._native.__aexit__(*exc)

    async def close(self):
        await self._native.close()

    async def aclose(self):
        await self._native.aclose()
