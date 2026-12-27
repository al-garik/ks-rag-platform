"""Synthetic native framework references over ordinary managed turns."""

from contextlib import aclosing, asynccontextmanager
from typing import Literal

from pydantic import BaseModel


def require(condition, reason):
    assert condition, reason


class Answer(BaseModel):
    code: Literal['RINGS-207']


def lookup(planet: Literal['Saturn']) -> str:
    """Return the reference code for the planet."""
    require(planet == 'Saturn', 'unexpected-tool-argument')
    return 'RINGS-207'


PROMPT = 'Use the lookup tool exactly once with planet Saturn, then return its exact code.'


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
