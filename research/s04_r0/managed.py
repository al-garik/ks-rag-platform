"""Synthetic reference consumers for the diagnostic, not a plugin SDK or runtime path."""

from contextlib import aclosing, asynccontextmanager
from typing import Literal

from pydantic import BaseModel

from research.s04_r0.live import MESSAGES, require, sdk


class Answer(BaseModel):
    code: Literal['RINGS-207']


def lookup(planet: Literal['Saturn']) -> str:
    """Return the reference code for the planet."""
    require(planet == 'Saturn', 'unexpected-tool-argument')
    return 'RINGS-207'


PROMPT = 'Use the lookup tool exactly once with planet Saturn, then return its exact code.'


class Managed:
    def __init__(self, runner, row, pin, maintained):
        self.runner, self.row, self.pin, self.maintained = runner, row, pin, maintained
        self.sends = self.authorized = 0
        self.status = []
        self.phase = []
        self.admissions = 0

    @asynccontextmanager
    async def turn(self, *, stream=False, allowed=True):
        # Caller supply is only an extra negative fixture, never sufficient for permission.
        require(allowed, 'reference-caller-denied')
        async with self.runner.gate:
            self.admissions += 1
            metrics = {}
            async with self.runner.attempt(self.row, self.pin, stream=stream, maintained=self.maintained, metrics=metrics) as (_, bridge, credential):
                try:
                    async with sdk(bridge, credential, self.pin) as client:
                        yield client
                finally:
                    self.sends += bridge.calls
                    self.authorized += metrics.get('authorized', 0)
                    self.status.append(bridge.status)
                    self.phase.append(getattr(bridge.base, 'phase', 'legacy'))
        require(self.runner.gate.borrowed_tokens == 0, 'admission-not-released')

    def held(self):
        require(self.runner.gate.borrowed_tokens == 1, 'stream-not-admitted')

    def released(self):
        require(self.runner.gate.borrowed_tokens == 0, 'tool-executed-under-model-admission')


async def direct(managed):
    try:
        async with managed.turn(allowed=False):
            raise AssertionError('denial-entered-scope')
    except Exception as exc:
        from research.s04_r0.live import DiagnosticBlocked
        require(type(exc) is DiagnosticBlocked and managed.sends == 0 and managed.admissions == 0, 'denial-reached-admission-or-egress')
    async with managed.turn() as client:
        result = await client.chat.completions.create(model=managed.pin.provider_model_id, messages=MESSAGES,
                                                       max_completion_tokens=1024)
    require('saturn' in (result.choices[0].message.content or '').lower(), 'unexpected-direct-content')
    async with managed.turn() as client:
        result = await client.chat.completions.parse(model=managed.pin.provider_model_id,
            messages=[{'role': 'user', 'content': 'Return code RINGS-207 using the requested schema.'}],
            response_format=Answer, max_completion_tokens=1024)
    require(isinstance(result.choices[0].message.parsed, Answer), 'missing-structured-result')
    return {'native_typed_result': True, 'negative_admission': True, 'structured_output': True}


def lc_model(managed, client):
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=managed.pin.provider_model_id, max_tokens=1024, max_retries=0,
                      use_responses_api=False, root_async_client=client, async_client=client.chat.completions,
                      root_client=object(), client=object())


async def langchain(managed, streaming):
    from langchain_core.messages import HumanMessage, ToolMessage, message_chunk_to_message
    from langchain_core.tools import tool

    function = tool(lookup)
    messages = [HumanMessage(content=PROMPT)]
    events = 0
    async with managed.turn(stream=streaming) as client:
        model = lc_model(managed, client).bind_tools([function], tool_choice='lookup')
        if streaming:
            whole = None
            async with aclosing(model.astream(messages)) as stream:
                async for part in stream:
                    managed.held()
                    events += len(part.tool_call_chunks)
                    whole = part if whole is None else whole + part
            require(whole is not None and events > 0, 'missing-tool-stream-events')
            assistant = message_chunk_to_message(whole)
        else:
            assistant = await model.ainvoke(messages)
    require(len(assistant.tool_calls) == 1 and not assistant.invalid_tool_calls, 'unexpected-langchain-tools')
    call = assistant.tool_calls[0]
    require(call['name'] == 'lookup' and bool(call['id']), 'unexpected-langchain-tool-identity')
    managed.released()
    result = await function.ainvoke(call)
    require(isinstance(result, ToolMessage) and result.tool_call_id == call['id'], 'unexpected-langchain-tool-result')
    async with managed.turn() as client:
        answer = await lc_model(managed, client).with_structured_output(Answer, method='json_schema').ainvoke(
            [*messages, assistant, result])
    require(isinstance(answer, Answer), 'missing-langchain-structured-output')
    return {'linked_tool_result': True, 'structured_output': True, 'tool_deltas': events}


async def pydantic_ai(managed, streaming):
    from pydantic_ai import Agent, AgentRunResultEvent, NativeOutput, Tool, UsageLimits
    from pydantic_ai.messages import FunctionToolCallEvent, FunctionToolResultEvent, PartDeltaEvent, PartStartEvent, ToolCallPart, ToolCallPartDelta
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.profiles.openai import OpenAIModelProfile
    from pydantic_ai.providers.openai import OpenAIProvider

    class ManagedModel(OpenAIChatModel):
        # Only the two framework lifecycle methods get admissions; native model handles all codecs.
        async def request(self, *args, **kwargs):
            async with managed.turn() as sdk_client:
                return await native(sdk_client).request(*args, **kwargs)

        @asynccontextmanager
        async def request_stream(self, *args, **kwargs):
            async with managed.turn(stream=True) as sdk_client:
                async with native(sdk_client).request_stream(*args, **kwargs) as result:
                    yield result

    def native(client, cls=OpenAIChatModel):
        return cls(managed.pin.provider_model_id, provider=OpenAIProvider(openai_client=client),
                   profile=OpenAIModelProfile(supports_json_schema_output=True))

    # Model metadata is pinned and available before a turn; an injected offline client cannot send.
    import httpx
    import openai

    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: (_ for _ in ()).throw(
            AssertionError('metadata-client-network-disabled'))), trust_env=False) as http:
        model = native(openai.AsyncOpenAI(base_url='http://metadata.invalid', api_key='no-key',
                                         http_client=http, max_retries=0), ManagedModel)
        executed = []

        def lookup_tool(planet: Literal['Saturn']) -> str:
            """Look up Saturn's reference code; use before completing the response."""
            managed.released()
            executed.append(planet)
            return lookup(planet)

        async def until_executed(_, definition):
            return None if executed else definition

        agent = Agent(model, tools=[Tool(lookup_tool, prepare=until_executed)], output_type=NativeOutput(Answer), retries=0,
                      model_settings=lambda _: {'max_tokens': 1024, 'tool_choice': 'auto' if executed else 'required'},
                      instructions='Look up the code with the lookup_tool before returning an answer.')
        limit = UsageLimits(request_limit=2, tool_calls_limit=1)
        events, requested, observed = 0, None, None
        if streaming:
            answer = None
            async with agent.run_stream_events(PROMPT, usage_limits=limit) as stream:
                async for event in stream:
                    if (isinstance(event, PartStartEvent) and isinstance(event.part, ToolCallPart)
                            or isinstance(event, PartDeltaEvent) and isinstance(event.delta, ToolCallPartDelta)):
                        managed.held()
                        events += 1
                    if isinstance(event, FunctionToolCallEvent):
                        requested = event.part.tool_call_id
                    elif isinstance(event, FunctionToolResultEvent):
                        observed = event.tool_call_id
                    elif isinstance(event, AgentRunResultEvent):
                        answer = event.result.output
            require(events > 0 and bool(requested) and observed == requested, 'missing-pydantic-stream-tool-events')
        else:
            answer = (await agent.run(PROMPT, usage_limits=limit)).output
    require(isinstance(answer, Answer) and executed == ['Saturn'], 'unexpected-pydantic-output')
    return {'linked_tool_result': True, 'structured_output': True, 'tool_events': events}


async def main(case, maintained):
    import json
    import os
    import time
    from research.s04_r0 import live
    from scripts import dev

    clean = dev.postgres_environment(False, dev.managed_postgres(dev.DEV_PROJECT))
    os.environ.clear()
    os.environ.update(clean, LANGCHAIN_TRACING_V2='false', LANGSMITH_TRACING='false', LANGSMITH_TRACING_V2='false',
                      OTEL_SDK_DISABLED='true')
    os.environ.update(dev.preview_custody_environment())
    engine = live.load_managed_postgres().engine(pool_size=1)
    failures = 0
    try:
        rows, fingerprint = await live.saved(engine)
        live.compare_or_freeze(fingerprint, False)
        runner = live.ProbeRunner(engine, live.custody.OperatorKeys.from_environment())
        checks = {
            'direct': direct, 'langchain': lambda m: langchain(m, False), 'langchain-stream': lambda m: langchain(m, True),
            'pydantic': lambda m: pydantic_ai(m, False), 'pydantic-stream': lambda m: pydantic_ai(m, True),
        }
        for name, consumer in checks.items():
            if case not in ('all', name):
                continue
            row = rows['LiteLLM chat']
            model = Managed(runner, row, live.pin_for(row, live.EXPECTED['LiteLLM chat']), maintained)
            t = time.monotonic()
            try:
                observed = await consumer(model)
                require(model.sends == model.admissions == model.authorized == 2, 'unexpected-turn-count')
                result = {'outcome': 'OBSERVED', **observed}
            except Exception as exc:
                failures += 1
                from traceback import extract_tb
                result = {'outcome': 'FAILED', 'code': live.safe_failure(exc),
                          'frames': [(frame.name, frame.lineno) for frame in extract_tb(exc.__traceback__)[-5:]]}
            print(json.dumps({'consumer': name, **result, 'attempts': model.sends, 'authorized': model.authorized,
                              'http': model.status, 'phase': model.phase, 'admissions': model.admissions,
                              'seconds': round(time.monotonic() - t, 2)}), flush=True)
        if case in ('all', 'tei'):
            for name in ('TEI dense', 'TEI SPLADE', 'TEI rerank'):
                manifest = live.a.TEI_RERANK if name == 'TEI rerank' else live.EXPECTED[name]
                pin = live.pin_for(rows[name], live.EXPECTED[name]).model_copy(update={'adapter': live.adapter_ref(manifest)})
                try:
                    async with runner.attempt(rows[name], pin, maintained=True) as (attempt, bridge, credential):
                        body = {'TEI dense': live.dense, 'TEI SPLADE': live.sparse, 'TEI rerank': live.rerank(manifest)}[name]
                        observation = await body(attempt, bridge, credential, pin, runner.gate)
                    result = {'outcome': 'OBSERVED', **observation}
                except Exception as exc:
                    failures += 1
                    result = {'outcome': 'FAILED', 'code': live.safe_failure(exc)}
                print(json.dumps({'consumer': name, **result}), flush=True)
    finally:
        await engine.dispose()
    return bool(failures)


if __name__ == '__main__':
    import argparse
    import asyncio
    import fcntl
    import logging
    import os
    from research.s04_r0.live import safe_failure
    from scripts import dev

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--send', action='store_true', required=True)
    parser.add_argument('--case', choices=['all', 'direct', 'langchain', 'langchain-stream', 'pydantic', 'pydantic-stream', 'tei'], default='all')
    parser.add_argument('--original-connector-control', action='store_true', help='Explicit A/B control on the original R0 egress connector')
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        fd = os.open(dev.RUNTIME / 's04-r0-live.lock', os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
        with os.fdopen(fd, 'rb'):
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            raise SystemExit(asyncio.run(main(args.case, not args.original_connector_control)))
    except (Exception, KeyboardInterrupt) as exc:
        print('BLOCKED:', safe_failure(exc), flush=True)
        raise SystemExit(1) from None
