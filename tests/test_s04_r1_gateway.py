"""Existing app/Gateway, real isolated PostgreSQL and bounded loopback providers."""

import asyncio
import json
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import text

from backend.app import migrate
from backend.app.identity.service import Lifetimes
from backend.app.identity.transport import BrowserPolicy
from backend.app.main import create_app
from backend.app.model_adapters import AdapterError, Failure
from backend.app.model_registry.gateway import AdminSession, GatewayDenied, ModelSelection
from backend.app.model_registry.managed_transport import ManagedTransport
from backend.app.schema import migration_config
from test_account_entry_postgres import key, sign_in
from test_binding_resolution_postgres import VERIFY
from test_identity_postgres import ORIGIN, client, initialized, post, pytestmark, sql, target  # noqa: F401
from test_model_bindings_postgres import DENSE, SPARSE
from test_model_endpoints_postgres import SENTINEL, keys
from test_s04_5a_egress import answer, observed
from test_s04_5c_gateway_postgres import Fixture
from test_s04_r1_migration import staged_config


@pytest.fixture(autouse=True)
def confine_network(target, monkeypatch):
    original = asyncio.SelectorEventLoop.sock_connect

    async def connect(loop, sock, address):
        assert address[0] == '127.0.0.1' or address == (target[0].host, 5432)
        await original(loop, sock, address)

    monkeypatch.setattr(asyncio.SelectorEventLoop, 'sock_connect', connect)


async def response(writer, payload, *, media=b'application/json'):
    data = json.dumps(payload).encode() if not isinstance(payload, bytes) else payload
    writer.write(answer(data, media=media))
    await writer.drain()


def chat_reply(text='ok'):
    return {'object': 'chat.completion', 'id': 'fixture-chat', 'created': 0, 'model': 'fixture-chat',
            'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': text}, 'finish_reason': 'stop'}]}


def frame(delta, *, finish=None):
    body = {'id': 'fixture-chat', 'object': 'chat.completion.chunk', 'created': 0, 'model': 'fixture-chat',
            'choices': [{'index': 0, 'delta': delta, 'finish_reason': finish}]}
    return b'data: ' + json.dumps(body).encode() + b'\n\n'


@asynccontextmanager
async def rig(target, tmp_path, port, *, capped=True, enabled=True, contract=None):
    await migrate.upgrade(target[0], migration_config())
    ring = keys(tmp_path)
    settings = dict(settings_loader=lambda: target[0], credential_loader=lambda: ring,
                    identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), target[1], Lifetimes()))
    legacy = create_app(**settings)
    staged = staged_config(tmp_path / 'staged')
    async with legacy.router.lifespan_context(legacy), client(legacy) as browser:
        service = legacy.state.identity.service
        await initialized(service, browser)
        actor, csrf = await sign_in(browser)
        seeded = Fixture(target, service, browser, legacy, actor, csrf, ring, None, port)
        direct_tei = contract is not None and contract[1].startswith('tei-')
        endpoint = await seeded.endpoint('direct' if direct_tei else 'keyed', native=direct_tei,
                                         cap=1, queue_ms=2000, transport_ms=1800)
        if contract:
            selected = await seeded.bind(endpoint, 'fixture-model', contract=contract)
        else:
            selected = await seeded.bind(endpoint, 'fixture-chat')
        if enabled:
            await sql(service, VERIFY, {'b': selected['binding'].id})
            await sql(service, 'UPDATE model_binding SET enabled=true WHERE id=:b', {'b': selected['binding'].id})
        cookie_state = tuple(browser.cookies.jar)
    await migrate.upgrade(target[0], staged)
    app = create_app(**settings, config_loader=lambda: staged)
    async with app.router.lifespan_context(app), client(app) as browser:
        for cookie in cookie_state:
            browser.cookies.jar.set_cookie(cookie)
        service = app.state.identity.service
        if not capped:
            await sql(service, 'UPDATE model_endpoint_revision SET concurrency_cap=NULL WHERE endpoint_id=:endpoint',
                      {'endpoint': endpoint.id})
        assert (await browser.get('/api/readyz')).status_code == 200
        yield app.state.identity.model_gateway, service, browser, AdminSession(key(browser), csrf), ModelSelection(**selected)


async def native_chat(gateway, session, choice, **kwargs):
    async with gateway.openai_chat_turn(session, choice) as turn:
        return await turn.client.chat.completions.create(model=turn.model, max_completion_tokens=16,
            messages=[{'role': 'user', 'content': 'Fixture prompt'}], **kwargs)


async def tickets(service):
    return (await sql(service, 'SELECT count(*) FROM model_capacity_ticket'))[0][0]


def test_native_sdk_custody_single_dispatch_and_uncapped_fast_path(target, tmp_path, monkeypatch):
    async def provider(_, writer):
        await response(writer, chat_reply())

    async def run():
        from backend.app.model_registry import capacity

        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, capped=False) as (
                gateway, service, browser, session, choice):
            async def no_arbitration(*args):
                raise AssertionError('uncapped call attempted arbitration')

            monkeypatch.setattr(capacity, 'fence_transaction', no_arbitration)
            result = await native_chat(gateway, session, choice)
            assert result.choices[0].message.content == 'ok'
            assert wire[0][1][b'authorization'] == ('Bearer ' + SENTINEL).encode()
            assert await tickets(service) == 0
            async with gateway.openai_chat_turn(session, choice) as turn:
                params = dict(model=turn.model, messages=[{'role': 'user', 'content': 'Fixture'}], max_tokens=8)
                await turn.client.chat.completions.create(**params)
                with pytest.raises(AdapterError, match=Failure.ATTEMPT_USED):
                    await turn.client.chat.completions.create(**params)
            assert len(wire) == 2
            with pytest.raises(GatewayDenied):
                await native_chat(gateway, AdminSession(session.digest, 'not-a-token'), choice)
            assert len(wire) == 2

    asyncio.run(run())


@pytest.mark.parametrize('change', ['logout', 'added-cap', 'stale-lease', 'lost-ack', 'credential-revoked', 'stale-schema'])
def test_final_fence_blocks_new_policy_or_unacknowledged_send(target, tmp_path, monkeypatch, change):
    async def run():
        connected, resume = asyncio.Event(), asyncio.Event()
        original = ManagedTransport._connect

        async def hold(self, origin):
            wire = await original(self, origin)
            connected.set()
            await resume.wait()
            return wire

        monkeypatch.setattr(ManagedTransport, '_connect', hold)
        async with observed(answer=answer(b'{}')) as (port, wire), rig(target, tmp_path, port,
                capped=change != 'added-cap') as (gateway, service, browser, session, choice):
            if change == 'lost-ack':
                original_admin = gateway._admin
                calls = 0

                @asynccontextmanager
                async def unavailable(*args, **kwargs):
                    nonlocal calls
                    calls += 1
                    number = calls
                    async with original_admin(*args, **kwargs) as checked:
                        yield checked
                    if number == 3:
                        from backend.app.identity.crypto import Unavailable
                        raise Unavailable

                monkeypatch.setattr(gateway, '_admin', unavailable)
            pending = asyncio.create_task(native_chat(gateway, session, choice))
            await asyncio.wait_for(connected.wait(), 2)
            try:
                assert await tickets(service) == (0 if change == 'added-cap' else 1)
                if change == 'logout':
                    assert (await post(browser, '/logout', {}, csrf=session.csrf)).status_code == 204
                elif change == 'added-cap':
                    await sql(service, 'UPDATE model_endpoint_revision SET concurrency_cap=1')
                elif change == 'stale-lease':
                    await sql(service, "UPDATE model_capacity_ticket SET dispatch_until=clock_timestamp() - interval '10 ms'")
                elif change == 'credential-revoked':
                    await sql(service, "UPDATE model_endpoint_credential SET state='revoked'")
                elif change == 'stale-schema':
                    await sql(service, "UPDATE alembic_version SET version_num='s045d_resource_capacity'")
            finally:
                resume.set()
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED) as captured:
                await pending
            assert captured.value.__cause__ is captured.value.__context__ is None
            assert not wire and await tickets(service) == 0

    asyncio.run(run())


@pytest.mark.parametrize('final', [True, False])
def test_capped_stream_terminal_keeps_capacity_and_dispatches_waiter(target, tmp_path, final):
    async def run():
        first_frame = frame({'role': 'assistant', 'content': 'partial'})
        tail = frame({}, finish='stop') + (b'data: [DONE]\n\n' if final else b'')
        tail_release, first_sent = asyncio.Event(), asyncio.Event()
        calls = 0

        async def provider(reader, writer):
            nonlocal calls
            calls += 1
            if calls == 1:
                writer.write(b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: '
                    + str(len(first_frame) + len(tail)).encode() + b'\r\n\r\n' + first_frame)
                await writer.drain()
                first_sent.set()
                await tail_release.wait()
                writer.write(tail)
                await writer.drain()
            else:
                await response(writer, chat_reply('second'))

        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port) as (
                gateway, service, _, session, choice):
            async def consume():
                async with gateway.openai_chat_turn(session, choice, stream=True) as turn:
                    stream = await turn.client.chat.completions.create(model=turn.model, max_tokens=8, stream=True,
                        messages=[{'role': 'user', 'content': 'Fixture'}])
                    async with stream:
                        return [part async for part in stream]

            active = asyncio.create_task(consume())
            await asyncio.wait_for(first_sent.wait(), 2)
            waiting = asyncio.create_task(native_chat(gateway, session, choice))
            try:
                async with asyncio.timeout(1):
                    while await tickets(service) != 2:
                        await asyncio.sleep(.01)
                assert calls == 1
            finally:
                tail_release.set()
            if final:
                parts = await active
                assert parts[0].choices[0].delta.content == 'partial'
                assert (await waiting).choices[0].message.content == 'second'
                assert await tickets(service) == 0
            else:
                with pytest.raises(AdapterError, match=Failure.INCOMPLETE_STREAM):
                    await active
                assert calls == 1  # Unknown effect still occupies its finite lease.
                waiting.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await waiting
            assert len(wire) == (2 if final else 1)

    asyncio.run(run())


def test_enabled_typed_embedding_uses_native_sdk_prefixes_and_indexes(target, tmp_path):
    async def provider(_, writer):
        await response(writer, {'object': 'list', 'model': 'fixture-model', 'data': [
            {'object': 'embedding', 'index': 1, 'embedding': [0.0, 1.0]},
            {'object': 'embedding', 'index': 0, 'embedding': [1.0, 0.0]}],
            'usage': {'prompt_tokens': 2, 'total_tokens': 2}})

    async def run():
        op, driver, path, settings = DENSE
        settings = {**settings, 'space': {**settings['space'], 'dimension': 2}}
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, enabled=True,
                contract=(op, driver, path, settings)) as (gateway, service, _, session, choice):
            result = await gateway.embed_openai(session, choice, ('first', 'second'))
            assert result.vectors == ((1.0, 0.0), (0.0, 1.0))
            assert len(wire) == 1 and json.loads(wire[0][2])['input'] == ['query: first', 'query: second']
            assert await tickets(service) == 0

    asyncio.run(run())


def test_typed_splade_preserves_prompt_weights_and_keyless_scope(target, tmp_path):
    async def provider(_, writer):
        await response(writer, [[{'index': 42, 'value': .75}], [{'index': 3, 'value': .25}]])

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, enabled=True,
                contract=SPARSE) as (gateway, service, _, session, choice):
            value = await gateway.embed_sparse(session, choice, ('first', 'second'), input_kind='document')
            assert [[(w.index, w.value) for w in vector] for vector in value.vectors] == [[(42, .75)], [(3, .25)]]
            assert len(wire) == 1 and b'authorization' not in wire[0][1]
            assert json.loads(wire[0][2]) == {'inputs': ['first', 'second'], 'truncate': False, 'prompt_name': 'Document'}
            assert await tickets(service) == 0

    asyncio.run(run())


@pytest.mark.parametrize('dialect', ['tei-native-rerank', 'litellm-rerank', 'cohere-v2-rerank'])
def test_rerank_dialects_are_distinct_and_map_exact_candidates(target, tmp_path, dialect):
    from backend.app.model_adapters.operations import Candidate

    async def provider(_, writer):
        if dialect == 'tei-native-rerank':
            payload = [{'index': 1, 'score': .9}, {'index': 0, 'score': .3}]
        else:
            payload = {'results': [{'index': 1, 'relevance_score': 8.5}, {'index': 0, 'relevance_score': -2}]}
        await response(writer, payload)

    async def run():
        contract = ('rerank', dialect, 'rerank', {'top_n': 2})
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, enabled=True,
                contract=contract) as (gateway, service, _, session, choice):
            candidates = (Candidate(id='first', text='A bicycle has wheels.'), Candidate(id='second', text='Saturn has rings.'))
            if dialect == 'cohere-v2-rerank':
                with pytest.raises(AdapterError, match=Failure.PROTOCOL):
                    await gateway.rerank(session, choice, candidates, 'What has rings?')
            else:
                value = await gateway.rerank(session, choice, candidates, 'What has rings?')
                assert [v.id for v in value.candidates] == ['second', 'first']
                assert [v.score for v in value.candidates] == ([.9, .3] if dialect == 'tei-native-rerank' else [8.5, -2])
                assert await tickets(service) == 0
            assert len(wire) == 1
            request = json.loads(wire[0][2])
            assert ('texts' in request) == (dialect == 'tei-native-rerank')
            assert ('documents' in request) == (dialect != 'tei-native-rerank')

    asyncio.run(run())


@pytest.mark.parametrize('consumer', ['langchain', 'pydantic'])
@pytest.mark.parametrize('streamed', [False, True])
def test_framework_native_tool_roundtrip_through_gate(target, tmp_path, consumer, streamed):
    # Reuse the already reviewed framework-facing consumers from R0, not its
    # connection/credential runner. This adapter exclusively enters the app Gateway.
    from types import SimpleNamespace

    pytest.importorskip('langchain_openai' if consumer == 'langchain' else 'pydantic_ai')
    from research.s04_r0.managed import langchain, pydantic_ai

    async def run():
        count = 0
        seen_result = []
        tool_name = 'lookup' if consumer == 'langchain' else 'lookup_tool'
        call = {'id': 'fixture-tool-1', 'type': 'function',
                'function': {'name': tool_name, 'arguments': '{"planet":"Saturn"}'}}

        async def provider(_, writer):
            nonlocal count
            count += 1
            if count == 1:
                if streamed:
                    frames = (frame({'role': 'assistant', 'tool_calls': [{'index': 0, 'id': call['id'], 'type': 'function',
                        'function': {'name': tool_name, 'arguments': '{"planet"'}}]})
                        + frame({'tool_calls': [{'index': 0, 'function': {'arguments': ':"Saturn"}'}}]})
                        + frame({}, finish='tool_calls') + b'data: [DONE]\n\n')
                    await response(writer, frames, media=b'text/event-stream')
                else:
                    result = chat_reply()
                    result['choices'][0].update(finish_reason='tool_calls', message={'role': 'assistant', 'content': None, 'tool_calls': [call]})
                    await response(writer, result)
            elif count == 2:
                request = json.loads(wire[-1][2])
                seen_result.extend(m for m in request['messages'] if m.get('role') == 'tool')
                answer_body = json.dumps({'code': 'RINGS-207'})
                if request.get('stream'):
                    frames = frame({'role': 'assistant', 'content': answer_body}) + frame({}, finish='stop') + b'data: [DONE]\n\n'
                    await response(writer, frames, media=b'text/event-stream')
                else:
                    await response(writer, chat_reply(answer_body))

        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port) as (
                gateway, service, _, session, choice):
            class ManagedReference:
                pin = SimpleNamespace(provider_model_id='fixture-chat')
                occupancy = False
                turns = 0

                @asynccontextmanager
                async def turn(self, *, stream=False):
                    async with gateway.openai_chat_turn(session, choice, stream=stream) as turn:
                        assert await tickets(service) == 1
                        self.occupancy = True
                        self.turns += 1
                        try:
                            yield turn.client
                        finally:
                            self.occupancy = False
                    assert await tickets(service) == 0

                def held(self):
                    assert self.occupancy

                def released(self):
                    assert not self.occupancy

            managed = ManagedReference()
            result = await (langchain if consumer == 'langchain' else pydantic_ai)(managed, streamed)
            assert result['linked_tool_result'] is True and result['structured_output'] is True
            assert len(wire) == managed.turns == 2
            assert len(seen_result) == 1 and seen_result[0]['tool_call_id'] == call['id']

    asyncio.run(run())


def test_disabled_binding_is_only_reachable_through_fixed_admin_probe(target, tmp_path):
    from backend.app.model_registry.resolution import Rejection, ResolutionRejected

    async def provider(_, writer):
        await response(writer, chat_reply('Saturn'))

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, enabled=False) as (
                gateway, service, _, session, choice):
            with pytest.raises(ResolutionRejected, match=Rejection.DISABLED):
                await native_chat(gateway, session, choice)
            assert not wire and await tickets(service) == 0
            assert await gateway.probe_openai_chat(session, choice) is True
            assert len(wire) == 1
            assert json.loads(wire[0][2])['messages'] == [
                {'role': 'user', 'content': 'This is a connection check. Reply with the word Saturn.'}]

    asyncio.run(run())


@pytest.mark.parametrize('status', [b'429 Too Many Requests', b'200 OK'])
def test_native_helper_cannot_observe_raw_provider_error_even_inside_turn(target, tmp_path, status):
    async def run():
        payload = b'{"choices":[],"error":{"message":"synthetic-private-diagnostic"}}'
        async with observed(answer=answer(payload, status=status)) as (port, wire), rig(target, tmp_path, port) as (
                gateway, _, _, session, choice):
            async with gateway.openai_chat_turn(session, choice) as turn:
                with pytest.raises(AdapterError, match=Failure.PROTOCOL if status.startswith(b'200') else Failure.RATE_LIMITED) as err:
                    await turn.client.chat.completions.create(model=turn.model, max_tokens=8,
                        messages=[{'role': 'user', 'content': 'Fixture'}])
                assert err.value.__context__ is err.value.__cause__ is None
                assert 'synthetic-private-diagnostic' not in str(err.value)
            assert len(wire) == 1  # SDK never retries a typed error.

    asyncio.run(run())


@pytest.mark.parametrize('stop', ['early-exit', 'cancellation', 'deadline'])
def test_native_stream_cannot_yield_buffered_events_after_turn_terminal(target, tmp_path, stop):
    async def run():
        data = (frame({'role': 'assistant', 'content': 'first'}) + frame({'content': 'buffered'})
                + frame({}, finish='stop') + b'data: [DONE]\n\n')
        async with observed(answer=answer(data, media=b'text/event-stream')) as (port, wire), rig(target, tmp_path, port) as (
                gateway, _, _, session, choice):
            ready = asyncio.Future()

            async def consumer():
                async with gateway.openai_chat_turn(session, choice, stream=True) as turn:
                    stream = await turn.client.chat.completions.create(model=turn.model, max_tokens=8, stream=True,
                        messages=[{'role': 'user', 'content': 'Fixture'}])
                    chunk = await anext(stream)
                    assert chunk.choices[0].delta.content == 'first'
                    ready.set_result(stream)
                    if stop != 'early-exit':
                        await asyncio.Future()

            task = asyncio.create_task(consumer())
            stream = await asyncio.wait_for(ready, 2)
            if stop == 'early-exit':
                await task
            if stop == 'cancellation':
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            if stop == 'deadline':
                with pytest.raises(AdapterError, match=Failure.TIMEOUT):
                    await task
            with pytest.raises((AdapterError, StopAsyncIteration)):
                await anext(stream)
            await stream.aclose()
            assert len(wire) == 1

    asyncio.run(run())


def test_registry_capacity_edit_notifies_at_commit_and_dispatches_without_release(target, tmp_path):
    from backend.app.model_registry import capacity

    async def run():
        started = asyncio.Event()
        unblock = asyncio.Event()
        calls = 0

        async def provider(_, writer):
            nonlocal calls
            calls += 1
            if calls == 1:
                started.set()
                await unblock.wait()
                await response(writer, chat_reply('first'))
            else:
                await response(writer, chat_reply('second'))

        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port) as (
                gateway, service, _, session, choice):
            first = asyncio.create_task(native_chat(gateway, session, choice))
            await asyncio.wait_for(started.wait(), 2)
            second = asyncio.create_task(native_chat(gateway, session, choice))
            try:
                async with asyncio.timeout(1):
                    while await tickets(service) != 2:
                        await asyncio.sleep(.01)
                notified = asyncio.Event()

                def wake(*args):
                    notified.set()

                async with service.engine.connect() as dedicated:
                    driver = (await dedicated.get_raw_connection()).driver_connection
                    await driver.add_listener(capacity._CHANNEL, wake)
                    try:
                        async with service.engine.begin() as writer:
                            await writer.execute(text('UPDATE model_endpoint_revision SET concurrency_cap=2'))
                            assert not notified.is_set() and calls == 1
                        await asyncio.wait_for(notified.wait(), 1)
                    finally:
                        await driver.remove_listener(capacity._CHANNEL, wake)
                assert (await second).choices[0].message.content == 'second'
                assert calls == 2 and not first.done()
            finally:
                unblock.set()
                await first
            assert len(wire) == 2

    asyncio.run(run())


@pytest.mark.parametrize('finish,expected', [('length', Failure.OUTPUT_LIMIT), ('content_filter', Failure.FILTERED)])
def test_native_structured_parse_errors_cannot_expose_the_completion(target, tmp_path, finish, expected):
    from pydantic import BaseModel

    class Output(BaseModel):
        code: str

    async def provider(_, writer):
        fixture = chat_reply('synthetic-private-diagnostic')
        fixture['choices'][0]['finish_reason'] = finish
        await response(writer, fixture)

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port) as (
                gateway, _, _, session, choice):
            async with gateway.openai_chat_turn(session, choice) as turn:
                with pytest.raises(AdapterError, match=expected) as got:
                    await turn.client.chat.completions.parse(model=turn.model, max_tokens=8, response_format=Output,
                        messages=[{'role': 'user', 'content': 'Fixture'}])
                assert got.value.__context__ is got.value.__cause__ is None
                assert not hasattr(got.value, 'completion') and 'synthetic-private-diagnostic' not in str(got.value)
            assert len(wire) == 1

    asyncio.run(run())


@pytest.mark.parametrize('contradiction', ['error-and-choices', 'stop-with-tools', 'bad-tool-arguments'])
def test_contradictory_chat_success_is_never_delivered(target, tmp_path, contradiction):
    async def provider(_, writer):
        payload = chat_reply()
        if contradiction == 'error-and-choices':
            payload['error'] = {'message': 'synthetic-private-diagnostic'}
        else:
            payload['choices'][0]['message']['tool_calls'] = [{'id': 'fixture-tool-1', 'type': 'function',
                'function': {'name': 'lookup', 'arguments': '{}' if contradiction == 'stop-with-tools' else '{incomplete'}}]
            if contradiction == 'bad-tool-arguments':
                payload['choices'][0]['finish_reason'] = 'tool_calls'
        await response(writer, payload)

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port) as (
                gateway, _, _, session, choice):
            with pytest.raises(AdapterError, match=Failure.PROTOCOL):
                await native_chat(gateway, session, choice)
            assert len(wire) == 1

    asyncio.run(run())
