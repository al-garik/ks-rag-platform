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
from model_wire_fixtures import answer, observed
from model_registry_fixtures import RegistryFixture
from test_s04_r1_migration import predecessor_config, rollback_conversion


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
async def rig(target, tmp_path, port, *, capped=True, enabled=True, contract=None, rate=None, retries=0):
    predecessor = predecessor_config(tmp_path / 'predecessor')
    await migrate.upgrade(target[0], predecessor)
    ring = keys(tmp_path)
    settings = dict(settings_loader=lambda: target[0], credential_loader=lambda: ring,
                    identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), target[1], Lifetimes()))
    legacy = create_app(**settings, config_loader=lambda: predecessor)
    staged = migration_config()
    async with legacy.router.lifespan_context(legacy), client(legacy) as browser:
        service = legacy.state.identity.service
        await initialized(service, browser)
        actor, csrf = await sign_in(browser)
        seeded = RegistryFixture(service, browser, csrf, port)
        direct_tei = contract is not None and contract[1].startswith('tei-')
        anthropic = contract is not None and contract[1] == 'anthropic-messages'
        azure = contract is not None and contract[1].startswith('azure-openai-')
        gemini = contract is not None and contract[1].startswith('gemini-')
        auth = 'anthropic_key' if anthropic else 'azure_key' if azure else 'gemini_key' if gemini else None
        provider_auth = {'auth': auth} if auth else {}
        prefix = ('/openai/deployments/fixture-model' if azure else '/v1beta' if gemini else
                  '/v2' if contract and contract[1] == 'cohere-v2-rerank' else '/v1')
        endpoint = await seeded.endpoint('direct' if direct_tei else 'keyed', native=direct_tei,
                                         cap=1, queue_ms=2000, transport_ms=1800, rate_per_minute=rate, retries=retries,
                                         api_path=prefix, approval=not (azure or gemini), **provider_auth)
        if contract:
            selected = await seeded.bind(endpoint, 'fixture-model', contract=contract)
        else:
            selected = await seeded.bind(endpoint, 'fixture-chat')
        if enabled:
            await sql(service, VERIFY, {'b': selected['binding'].id})
            await sql(service, 'UPDATE model_binding SET enabled=true WHERE id=:b', {'b': selected['binding'].id})
        cookie_state = tuple(browser.cookies.jar)
    await migrate.upgrade(target[0], staged)
    app = create_app(**settings)
    async with app.router.lifespan_context(app), client(app) as browser:
        for cookie in cookie_state:
            browser.cookies.jar.set_cookie(cookie)
        service = app.state.identity.service
        if azure or gemini:
            await sql(service, '''INSERT INTO model_connection_policy (endpoint_id,policy_id,base_url,trust,auth,forwarding,networks)
                SELECT endpoint_id,gen_random_uuid(),config->>'base_url','local',config->>'auth','local-only',ARRAY['127.0.0.1/32']::cidr[]
                FROM model_endpoint_revision WHERE endpoint_id=:endpoint''', {'endpoint': endpoint.id})
        if not capped:
            await sql(service, 'UPDATE model_endpoint_revision SET concurrency_cap=NULL WHERE endpoint_id=:endpoint',
                      {'endpoint': endpoint.id})
        assert (await browser.get('/api/readyz')).status_code == 200
        yield app.state.identity.model_gateway, service, browser, AdminSession(key(browser), csrf), ModelSelection(**selected)


async def native_chat(gateway, session, choice, **kwargs):
    async with gateway.bind_user(session.digest, choice.binding.id).chat_turn() as turn:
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
            async with gateway.bind_user(session.digest, choice.binding.id).chat_turn() as turn:
                params = dict(model=turn.model, messages=[{'role': 'user', 'content': 'Fixture'}], max_tokens=8)
                await turn.client.chat.completions.create(**params)
                with pytest.raises(AdapterError, match=Failure.ATTEMPT_USED):
                    await turn.client.chat.completions.create(**params)
            assert len(wire) == 2
            with pytest.raises(GatewayDenied):
                await native_chat(gateway, AdminSession(b'0' * 32, ''), choice)
            assert len(wire) == 2

    asyncio.run(run())


@pytest.mark.parametrize('change', ['logout', 'added-cap', 'stale-lease', 'lost-ack', 'credential-revoked', 'stale-schema',
                                    'binding-block', 'endpoint-revision', 'trust-revoked', 'approval-policy', 'pool-disabled'])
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
                original_authority = gateway._execution_authority
                calls = 0

                @asynccontextmanager
                async def unavailable(*args, **kwargs):
                    nonlocal calls
                    calls += 1
                    number = calls
                    async with original_authority(*args, **kwargs) as checked:
                        yield checked
                    if number == 3:
                        from backend.app.identity.crypto import Unavailable
                        raise Unavailable

                monkeypatch.setattr(gateway, '_execution_authority', unavailable)
            if change == 'pool-disabled':
                from test_model_capacity_pools_postgres import create as create_pool
                pool = await create_pool(browser, session.csrf, name='Current route pool', enabled=True)
                await sql(service, 'UPDATE model_endpoint_revision SET pool_id=:pool', {'pool': pool})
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
                elif change == 'binding-block':
                    await sql(service, 'UPDATE model_binding SET hard_blocked=true')
                elif change == 'endpoint-revision':
                    await sql(service, "UPDATE model_endpoint_revision SET config=jsonb_set(config,'{name}','\"changed\"')")
                elif change == 'trust-revoked':
                    await sql(service, 'UPDATE model_endpoint SET trust_revoked=true')
                elif change == 'approval-policy':
                    await sql(service, "UPDATE model_connection_policy SET networks=ARRAY['127.0.0.2/32']::cidr[]")
                elif change == 'pool-disabled':
                    await sql(service, 'UPDATE model_capacity_pool SET enabled=false WHERE id=:pool', {'pool': pool})
                elif change == 'stale-schema':
                    await sql(service, "UPDATE alembic_version SET version_num='s045d_resource_capacity'")
            finally:
                resume.set()
            with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED) as captured:
                await pending
            assert captured.value.__cause__ is captured.value.__context__ is None
            assert not wire and await tickets(service) == 0

    asyncio.run(run())


def test_physical_reassignment_drains_observed_current_lease(target, tmp_path):
    from test_model_capacity_pools_postgres import create as create_pool
    from test_model_endpoints_postgres import save as save_endpoint

    async def run():
        entered, finish = asyncio.Event(), asyncio.Event()

        async def provider(_, writer):
            entered.set()
            await finish.wait()
            await response(writer, chat_reply('done'))

        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port) as (
                gateway, service, browser, session, choice):
            pool = await create_pool(browser, session.csrf, name='Reassignment destination', enabled=True)
            pending = asyncio.create_task(native_chat(gateway, session, choice))
            await asyncio.wait_for(entered.wait(), 2)
            values = dict(base_url=f'http://127.0.0.1:{port}/keyed/v1', pool_id=str(pool), auth='bearer')
            try:
                blocked = await save_endpoint(browser, session.csrf, choice.endpoint.id, **values)
                assert blocked.status_code == 409 and blocked.json()['status'] == 'endpoint-capacity-occupied'
                assert await tickets(service) == 1 and len(wire) == 1
            finally:
                finish.set()
            assert (await pending).choices[0].message.content == 'done'
            assert await tickets(service) == 0
            assert (await save_endpoint(browser, session.csrf, choice.endpoint.id, **values)).status_code == 204
            assert len(wire) == 1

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
                async with gateway.bind_user(session.digest, choice.binding.id).chat_turn(stream=True) as turn:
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
            result = await gateway.bind_user(session.digest, choice.binding.id).dense(('first', 'second'))
            assert result.vectors == ((1.0, 0.0), (0.0, 1.0))
            assert len(wire) == 1 and json.loads(wire[0][2])['input'] == ['query: first', 'query: second']
            assert await tickets(service) == 0

    asyncio.run(run())



@pytest.mark.parametrize('operation', ['chat', 'stream', 'dense', 'deny-query'])
def test_azure_sdk_exact_deployment_and_version(target, tmp_path, operation, monkeypatch):
    monkeypatch.setenv('AZURE_OPENAI_ENDPOINT', 'https://unused.invalid/never')
    monkeypatch.setenv('AZURE_OPENAI_AD_TOKEN', 'synthetic-ambient-denied')
    monkeypatch.setenv('OPENAI_API_VERSION', '0000-00-00')
    stream = operation == 'stream'

    async def provider(_, writer):
        if stream:
            await response(writer, frame(delta={'content': 'fixture'}) + frame(delta={}, finish='stop') + b'data: [DONE]\n\n',
                           media=b'text/event-stream')
        elif operation == 'dense':
            await response(writer, {'object': 'list', 'model': 'fixture-model', 'data': [
                {'object': 'embedding', 'index': 0, 'embedding': [1.0, 0.0]}],
                'usage': {'prompt_tokens': 1, 'total_tokens': 1}})
        else:
            await response(writer, chat_reply('fixture'))

    async def run():
        if operation == 'dense':
            op, _, path, settings = DENSE
            contract = (op, 'azure-openai-embeddings', path, {**settings, 'space': {**settings['space'], 'dimension': 2}})
        else:
            contract = ('chat', 'azure-openai-chat-completions', 'chat/completions', {'max_output_tokens': 16})
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, contract=contract) as (
                gateway, service, _, session, choice):
            handle = gateway.bind_user(session.digest, choice.binding.id)
            if operation == 'dense':
                assert (await handle.dense(('first',))).vectors == ((1.0, 0.0),)
            else:
                async with handle.chat_turn(stream=stream) as turn:
                    kwargs = dict(model=turn.model, max_tokens=8, messages=[{'role': 'user', 'content': 'Fixture'}], stream=stream)
                    if operation == 'deny-query':
                        with pytest.raises(AdapterError, match=Failure.EGRESS_DENIED):
                            await turn.client.chat.completions.create(**kwargs, extra_query={'api-version': '2000-01-01'})
                    else:
                        result = await turn.client.chat.completions.create(**kwargs)
                    if operation == 'deny-query':
                        assert not wire
                        result = None
                    if stream:
                        async with result:
                            chunks = [event async for event in result]
                        assert chunks[0].choices[0].delta.content == 'fixture'
                    elif result is not None:
                        assert result.choices[0].message.content == 'fixture'
            if operation == 'deny-query':
                assert not wire and await tickets(service) == 0
                return
            assert len(wire) == 1 and await tickets(service) == 0
            assert wire[0][0].split(b' ')[1] == (b'/keyed/openai/deployments/fixture-model/'
                + contract[2].encode() + b'?api-version=2024-10-21')
            assert wire[0][1][b'api-key'] == SENTINEL.encode() and b'authorization' not in wire[0][1]

    asyncio.run(run())


def test_typed_splade_preserves_prompt_weights_and_keyless_scope(target, tmp_path):
    async def provider(_, writer):
        await response(writer, [[{'index': 42, 'value': .75}], [{'index': 3, 'value': .25}]])

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, enabled=True,
                contract=SPARSE) as (gateway, service, _, session, choice):
            value = await gateway.bind_user(session.digest, choice.binding.id).sparse(('first', 'second'), input_kind='document')
            assert [[(w.index, w.value) for w in vector] for vector in value.vectors] == [[(42, .75)], [(3, .25)]]
            assert len(wire) == 1 and b'authorization' not in wire[0][1]
            assert json.loads(wire[0][2]) == {'inputs': ['first', 'second'], 'truncate': False, 'prompt_name': 'Document'}
            assert await tickets(service) == 0

    asyncio.run(run())


@pytest.mark.parametrize(('dialect', 'scores'), [
    ('tei-native-rerank', [.9, .3]), ('litellm-rerank', [8.5, -2]),
    ('cohere-v2-rerank', [.95, .15]), ('cohere-v2-rerank', [8.5, -2]),
])
def test_rerank_dialects_are_distinct_and_map_exact_candidates(target, tmp_path, dialect, scores):
    from backend.app.model_adapters.operations import Candidate

    async def provider(_, writer):
        key = 'score' if dialect == 'tei-native-rerank' else 'relevance_score'
        rows = [{'index': 1 - index, key: score} for index, score in enumerate(scores)]
        await response(writer, rows if dialect == 'tei-native-rerank' else {'results': rows})

    async def run():
        contract = ('rerank', dialect, 'rerank', {'top_n': 2})
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, enabled=True,
                contract=contract) as (gateway, service, _, session, choice):
            candidates = (Candidate(id='first', text='A bicycle has wheels.'), Candidate(id='second', text='Saturn has rings.'))
            managed = gateway.bind_user(session.digest, choice.binding.id)
            if dialect == 'cohere-v2-rerank' and scores[0] > 1:
                with pytest.raises(AdapterError, match=Failure.PROTOCOL):
                    await managed.rerank(candidates, 'What has rings?')
            else:
                value = await managed.rerank(candidates, 'What has rings?')
                assert [v.id for v in value.candidates] == ['second', 'first']
                assert [v.score for v in value.candidates] == scores
            assert await tickets(service) == 0
            assert len(wire) == 1
            request = json.loads(wire[0][2])
            assert ('texts' in request) == (dialect == 'tei-native-rerank')
            assert ('documents' in request) == (dialect != 'tei-native-rerank')
            if dialect == 'cohere-v2-rerank':
                assert wire[0][0].split(b' ')[1] == b'/keyed/v2/rerank'
                assert wire[0][1][b'authorization'] == b'Bearer ' + SENTINEL.encode()

    asyncio.run(run())


@pytest.mark.parametrize('consumer', ['langchain', 'pydantic'])
@pytest.mark.parametrize('streamed', [False, True])
def test_framework_native_tool_roundtrip_through_gate(target, tmp_path, consumer, streamed):
    # Reuse the already reviewed framework-facing consumers from R0, not its
    # connection/credential runner. This adapter exclusively enters the app Gateway.
    from types import SimpleNamespace

    pytest.importorskip('langchain_openai' if consumer == 'langchain' else 'pydantic_ai')
    from model_consumer_fixtures import langchain, pydantic_ai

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
                    async with gateway.bind_user(session.digest, choice.binding.id).chat_turn(stream=stream) as turn:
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
            async with gateway.bind_user(session.digest, choice.binding.id).chat_turn() as turn:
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
                async with gateway.bind_user(session.digest, choice.binding.id).chat_turn(stream=True) as turn:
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
            async with gateway.bind_user(session.digest, choice.binding.id).chat_turn() as turn:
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


def test_ordinary_plugin_gets_bound_client_without_admin_session_or_revisions(target, tmp_path):
    from test_account_entry_postgres import ordinary

    async def provider(_, writer):
        await response(writer, chat_reply('ordinary result'))

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port) as (
                gateway, service, admin, admin_session, selection):
            app = admin._transport.app
            async with client(app, '192.0.2.19') as guest:
                _, guest_csrf = await ordinary(app.state.identity.entry, admin, admin_session.csrf, guest)
                denied = await post(guest, '/admin/model-services/endpoints/list', {'after_id': ''}, csrf=guest_csrf)
                assert denied.status_code == 403
                bound = gateway.bind_user(key(guest), selection.binding.id)

                async def reference_plugin(managed):
                    async with managed.chat_turn() as turn:
                        message = {'role': 'user', 'content': 'Fixture ordinary invocation'}
                        result = await turn.client.chat.completions.create(model=turn.model, messages=[message], max_tokens=8)
                        return result.choices[0].message.content

                assert await reference_plugin(bound) == 'ordinary result'
                assert await post(guest, '/logout', {}, csrf=guest_csrf)
                with pytest.raises(GatewayDenied):
                    await reference_plugin(bound)
                assert len(wire) == 1 and await tickets(service) == 0

    asyncio.run(run())


def test_endpoint_rate_wait_uses_queue_without_consumer_resubmit(target, tmp_path):
    async def provider(_, writer):
        await response(writer, chat_reply('paced'))

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, capped=False, rate=60) as (
                gateway, service, _, session, choice):
            bound = gateway.bind_user(session.digest, choice.binding.id)

            async def submit():
                async with bound.chat_turn() as turn:
                    return await turn.client.chat.completions.create(model=turn.model, max_tokens=8,
                        messages=[{'role': 'user', 'content': 'Fixture'}])

            assert (await submit()).choices[0].message.content == 'paced'
            pending = asyncio.create_task(submit())
            await asyncio.sleep(.2)
            assert not pending.done() and len(wire) == 1
            assert (await asyncio.wait_for(pending, 2)).choices[0].message.content == 'paced'
            assert len(wire) == 2 and await tickets(service) == 0

    asyncio.run(run())


def test_known_unsent_retry_releases_then_admits_once(target, tmp_path, monkeypatch):
    import httpcore

    async def provider(_, writer):
        await response(writer, chat_reply('retried'))

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, retries=2) as (
                gateway, service, _, session, choice):
            original = httpcore.AnyIOBackend.connect_tcp
            leases = []
            released = []
            queue = gateway._managed_capacity
            release = queue.release_known

            async def fail_once(backend, host, port, *args, **kwargs):
                leases.append((await sql(service, 'SELECT id FROM model_capacity_ticket'))[0][0])
                if len(leases) == 1:
                    raise httpcore.ConnectError('fixture unsent')
                return await original(backend, host, port, *args, **kwargs)

            async def record_release(lease):
                assert await release(lease)
                released.append(lease.ticket)
                return True

            monkeypatch.setattr(httpcore.AnyIOBackend, 'connect_tcp', fail_once)
            monkeypatch.setattr(queue, 'release_known', record_release)
            assert (await native_chat(gateway, session, choice)).choices[0].message.content == 'retried'
            assert len(leases) == 2 and len(set(leases)) == 2 and released == leases
            assert len(wire) == 1 and await tickets(service) == 0

    asyncio.run(run())



@pytest.mark.parametrize(('status', 'failure', 'retained'), [
    (b'429 Too Many Requests', Failure.RATE_LIMITED, 0),
    (b'401 Unauthorized', Failure.AUTH, 0),
    (b'422 Unprocessable Content', Failure.HTTP_STATUS, 0),
    (b'504 Gateway Timeout', Failure.HTTP_STATUS, 1),
])
def test_provider_status_is_not_replayed_and_only_rejections_release(target, tmp_path, status, failure, retained):
    async def run():
        rejected = answer(status=status, extras=b'Retry-After: 1\r\n')
        async with observed(answer=rejected) as (port, wire), rig(target, tmp_path, port, retries=3) as (
                gateway, service, _, session, choice):
            with pytest.raises(AdapterError, match=failure):
                await native_chat(gateway, session, choice)
            assert len(wire) == 1 and await tickets(service) == retained

    asyncio.run(run())


def test_known_unsent_retry_exhausts_configured_budget_without_wire_effect(target, tmp_path, monkeypatch):
    import httpcore

    async def run():
        async with observed() as (port, wire), rig(target, tmp_path, port, retries=2) as (
                gateway, service, _, session, choice):
            attempts = []

            async def no_socket(instance, host, port, *args, **kwargs):
                attempts.append((await sql(service, 'SELECT id FROM model_capacity_ticket'))[0][0])
                raise httpcore.ConnectError('synthetic known-unsent failure')

            monkeypatch.setattr(httpcore.AnyIOBackend, 'connect_tcp', no_socket)
            with pytest.raises(AdapterError, match=Failure.TRANSPORT):
                await native_chat(gateway, session, choice)
            assert len(attempts) == len(set(attempts)) == 3
            assert not wire and await tickets(service) == 0

    asyncio.run(run())


def test_sent_failure_is_not_replayed_even_with_retry_enabled(target, tmp_path):
    async def provider(_, writer):
        writer.close()  # Read the request, then disconnect with no response.
        await writer.wait_closed()

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, retries=3) as (
                gateway, _, _, session, choice):
            with pytest.raises(AdapterError, match=Failure.PROTOCOL):
                await native_chat(gateway, session, choice)
            assert len(wire) == 1

    asyncio.run(run())


@pytest.mark.parametrize('kind', ['dense', 'sparse', 'rerank'])
def test_fixed_probe_checks_disabled_saved_route_without_enabling(target, tmp_path, kind):
    if kind == 'dense':
        contract = DENSE
        payload = {'object': 'list', 'data': [{'index': 0, 'embedding': [0.1, 0.2]}]}
        expected = {'dimension': 2, 'sparse_entries': None}
    elif kind == 'sparse':
        contract = SPARSE
        payload = [[{'index': 402, 'value': .4}]]
        expected = {'dimension': None, 'sparse_entries': 1}
    else:
        contract = ('rerank', 'tei-native-rerank', 'rerank', {'top_n': 2})
        payload = [{'index': 1, 'score': .9}, {'index': 0, 'score': .4}]
        expected = {'verified': True}

    async def provider(_, writer):
        await response(writer, payload)

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, enabled=False,
                contract=contract) as (gateway, service, _, session, choice):
            assert await gateway.probe_binding(session, choice) == expected
            assert len(wire) == 1 and await tickets(service) == 0
            assert (await sql(service, 'SELECT enabled FROM model_binding'))[0] == (False,)

    asyncio.run(run())


def test_reference_batch_awaits_bounded_workers_without_resubmitting(target, tmp_path):
    from test_account_entry_postgres import ordinary

    active = peak = 0

    async def provider(_, writer):
        nonlocal active, peak
        active += 1
        peak = max(active, peak)
        await asyncio.sleep(.035)
        active -= 1
        await response(writer, chat_reply('batch'))

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port) as (
                gateway, service, administrator, session, choice):
            app = administrator._transport.app
            async with client(app, '192.0.2.19') as guest:
                await ordinary(app.state.identity.entry, administrator, session.csrf, guest)
                managed = gateway.bind_user(key(guest), choice.binding.id)
            pending = iter(range(8))
            done = {}

            async def consumer():
                for index in pending:  # pull the next input only when this worker can await it
                    async with managed.chat_turn() as turn:
                        done[index] = (await turn.client.chat.completions.create(model=turn.model, max_tokens=8,
                            messages=[{'role': 'user', 'content': f'Synthetic item {index}'}])).choices[0].message.content

            async with asyncio.TaskGroup() as group:
                for _ in range(3):
                    group.create_task(consumer())
            assert done == dict.fromkeys(range(8), 'batch')
            assert peak == 1 and len(wire) == 8 and await tickets(service) == 0

    asyncio.run(run())


@pytest.mark.parametrize('outcome', ['message', 'stream', 'truncated', 'deny-remote-media'])
def test_anthropic_native_messages_preserve_types_and_bound_effects(target, tmp_path, outcome):
    import anthropic

    base = {'id': 'msg_fixture', 'type': 'message', 'role': 'assistant', 'model': 'fixture-model',
            'usage': {'input_tokens': 2, 'output_tokens': 1}, 'stop_sequence': None}
    reply = dict(base, stop_reason='end_turn', content=[{'type': 'text', 'text': 'fixture'}])

    def sse(event, **fields):
        data = json.dumps(dict(type=event, **fields)).encode()
        return b'event: ' + event.encode() + b'\ndata: ' + data + b'\n\n'

    async def provider(_, writer):
        if outcome in ('stream', 'truncated'):
            data = (sse('message_start', message=dict(base, stop_reason=None, content=[]))
                    + sse('content_block_start', index=0, content_block={'type': 'text', 'text': ''})
                    + sse('content_block_delta', index=0, delta={'type': 'text_delta', 'text': 'fixture'})
                    + sse('content_block_stop', index=0)
                    + sse('message_delta', delta={'stop_reason': 'end_turn', 'stop_sequence': None}, usage={'output_tokens': 1}))
            if outcome == 'stream':
                data += sse('message_stop')
            await response(writer, data, media=b'text/event-stream')
        else:
            await response(writer, reply)

    async def run():
        contract = ('chat', 'anthropic-messages', 'messages', {'max_output_tokens': 16, 'vision': True})
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, contract=contract) as (
                gateway, service, _, session, choice):
            managed = gateway.bind_user(session.digest, choice.binding.id)
            streaming = outcome in ('stream', 'truncated')
            async with managed.anthropic_turn(stream=streaming) as turn:
                messages = [{'role': 'user', 'content': 'Fixture'}]
                if outcome == 'deny-remote-media':
                    messages[0]['content'] = [{'type': 'image', 'source': {'type': 'url', 'url': 'https://unused.invalid/never'}}]
                    with pytest.raises(AdapterError, match=Failure.INVALID_REQUEST):
                        await turn.client.messages.create(model=turn.model, messages=messages, max_tokens=8)
                    assert not wire
                    return
                result = await turn.client.messages.create(model=turn.model, messages=messages, max_tokens=8, stream=streaming)
                if outcome == 'truncated':
                    with pytest.raises(AdapterError, match=Failure.INCOMPLETE_STREAM):
                        async with result:
                            async for _ in result:
                                pass
                elif streaming:
                    async with result:
                        events = [event async for event in result]
                    assert isinstance(events[-1], anthropic.types.MessageStopEvent)
                    assert any(event.type == 'content_block_delta' and event.delta.text == 'fixture' for event in events)
                else:
                    assert isinstance(result, anthropic.types.Message) and result.content[0].text == 'fixture'
            assert len(wire) == 1 and wire[0][1][b'x-api-key'] == SENTINEL.encode()
            assert wire[0][1][b'anthropic-version'] == b'2023-06-01' and b'authorization' not in wire[0][1]
            if outcome != 'truncated':
                assert await tickets(service) == 0

    asyncio.run(run())


@pytest.mark.parametrize('denial', ['logout', 'hard-block', 'endpoint-revoked', 'policy-removed'])
def test_openai_revocation_stops_buffered_sdk_events(target, tmp_path, denial):
    async def provider(_, writer):
        data = (frame({'role': 'assistant', 'content': 'first'}) + frame({'content': 'buffered'})
                + frame({}, finish='stop') + b'data: [DONE]\n\n')
        await response(writer, data, media=b'text/event-stream')

    async def run():
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port) as (
                gateway, service, browser, session, choice):
            async with gateway.bind_user(session.digest, choice.binding.id).chat_turn(stream=True) as turn:
                result = await turn.client.chat.completions.create(model=turn.model, max_tokens=8, stream=True,
                    messages=[{'role': 'user', 'content': 'Fixture'}])
                async with result:
                    assert (await anext(result)).choices[0].delta.content == 'first'
                    if denial == 'logout':
                        assert (await post(browser, '/logout', {}, csrf=session.csrf)).status_code == 204
                    elif denial == 'hard-block':
                        await sql(service, 'UPDATE model_binding SET hard_blocked=true')
                    elif denial == 'endpoint-revoked':
                        await sql(service, 'UPDATE model_endpoint SET trust_revoked=true')
                    else:
                        await sql(service, 'DELETE FROM model_connection_policy')
                    with pytest.raises(GatewayDenied):
                        await anext(result)
            assert len(wire) == 1

    asyncio.run(run())


def test_binding_revocation_after_send_withholds_completed_result(target, tmp_path):
    async def run():
        entered, finish = asyncio.Event(), asyncio.Event()

        async def provider(_, writer):
            entered.set()
            await finish.wait()
            await response(writer, chat_reply())

        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port) as (
                gateway, service, _, session, choice):
            pending = asyncio.create_task(native_chat(gateway, session, choice))
            await asyncio.wait_for(entered.wait(), 2)
            try:
                await sql(service, 'UPDATE model_binding SET hard_blocked=true')
            finally:
                finish.set()
            with pytest.raises(GatewayDenied):
                await pending
            assert len(wire) == 1 and await tickets(service) == 0

    asyncio.run(run())


def test_openai_extension_cannot_override_the_provider_route(target, tmp_path):
    async def run():
        async with observed(answer=answer(json.dumps(chat_reply()).encode())) as (port, wire), rig(target, tmp_path, port) as (
                gateway, service, _, session, choice):
            with pytest.raises(AdapterError, match=Failure.INVALID_REQUEST):
                await native_chat(gateway, session, choice, extra_body={'fallbacks': ['fixture-other']})
            assert not wire and await tickets(service) == 0

    asyncio.run(run())



@pytest.mark.parametrize('feature', ['tool-roundtrip', 'structured', 'inline-image', 'deny-remote-tool'])
def test_anthropic_native_feature_contract(target, tmp_path, feature):
    import anthropic
    from pydantic import BaseModel

    class Report(BaseModel):
        answer: str

    reply = {'id': 'msg_fixture', 'type': 'message', 'role': 'assistant', 'model': 'fixture-model',
             'usage': {'input_tokens': 2, 'output_tokens': 1}, 'stop_sequence': None, 'stop_reason': 'end_turn',
             'content': [{'type': 'text', 'text': '{"answer":"Saturn"}'}]}
    tool = {'name': 'lookup', 'input_schema': {'type': 'object', 'properties': {'target': {'type': 'string'}},
                                               'required': ['target']}}

    async def run():
        async def provider(_, writer):
            body = json.loads(wire[-1][2])
            if feature == 'tool-roundtrip':
                assert body['tools'][0]['name'] == 'lookup'
                if len(body['messages']) == 1:
                    await response(writer, dict(reply, stop_reason='tool_use', content=[
                        {'type': 'tool_use', 'id': 'tool_fixture', 'name': 'lookup', 'input': {'target': 'Saturn'}}]))
                    return
                assert body['messages'][-1]['content'][0]['tool_use_id'] == 'tool_fixture'
            if feature == 'structured':
                assert body['output_config']['format']['type'] == 'json_schema'
            if feature == 'inline-image':
                assert body['messages'][0]['content'][0]['source']['type'] == 'base64'
            await response(writer, reply)

        contract = ('chat', 'anthropic-messages', 'messages',
                    {'max_output_tokens': 16, 'vision': True, 'tool_calls': True})
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, contract=contract) as (
                gateway, service, _, session, choice):
            handle = gateway.bind_user(session.digest, choice.binding.id)
            messages = [{'role': 'user', 'content': 'Fixture'}]
            if feature == 'inline-image':
                messages[0]['content'] = [{'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png',
                    'data': 'iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAAJklEQVR4nO3NsQkAAAjAsP7/tF7hIASyp5pjAoFAIBAIBAKB4EmwOkv8Lm7+zY4AAAAASUVORK5CYII='}}]
            async with handle.anthropic_turn() as turn:
                assert not hasattr(turn.client.messages, 'count_tokens')
                assert not hasattr(turn.client, 'files')
                params = dict(model=turn.model, messages=messages, max_tokens=16)
                if feature == 'deny-remote-tool':
                    with pytest.raises(AdapterError, match=Failure.INVALID_REQUEST):
                        await turn.client.messages.create(**params, tools=[{'type': 'web_search_20250305', 'name': 'web_search'}])
                elif feature == 'structured':
                    result = await turn.client.messages.parse(**params, output_format=Report)
                    assert result.parsed_output == Report(answer='Saturn')
                else:
                    result = await turn.client.messages.create(**params, **({'tools': [tool]} if feature == 'tool-roundtrip' else {}))
                    assert isinstance(result, anthropic.types.Message)
            if feature == 'tool-roundtrip':
                observed_call = result.content[0]
                assert observed_call.type == 'tool_use' and observed_call.input == {'target': 'Saturn'}
                messages += [{'role': 'assistant', 'content': [observed_call.model_dump()]}, {'role': 'user', 'content': [
                    {'type': 'tool_result', 'tool_use_id': observed_call.id, 'content': 'Saturn'}]}]
                async with handle.anthropic_turn() as turn:
                    result = await turn.client.messages.create(model=turn.model, messages=messages, max_tokens=16, tools=[tool])
                    assert result.stop_reason == 'end_turn'
            assert len(wire) == {'deny-remote-tool': 0, 'tool-roundtrip': 2}.get(feature, 1)
            assert await tickets(service) == 0

    asyncio.run(run())



def test_superseded_verification_routes_do_not_execute_on_r1(target, tmp_path):
    async def run():
        async with observed() as (port, wire), rig(target, tmp_path, port) as (gateway, service, browser, session, _):
            for action in ('read', 'prepare', 'test', 'reconcile', 'activate', 'development-plan'):
                reply = await post(browser, '/admin/model-services/verification/' + action, {}, csrf=session.csrf)
                assert (reply.status_code, reply.json()) == (410, {'command': 'retired-in-r1'})
            assert not wire
            assert await sql(service, 'SELECT count(*) FROM model_gateway_operation') == [(0,)]
            assert await tickets(service) == 0

    asyncio.run(run())


def test_frozen_installation_probe_exercises_six_saved_bindings_without_session(target, tmp_path, monkeypatch):
    from backend.app.model_registry.deployment_check import DeploymentCheckDenied, FrozenPreview
    from backend.app.model_registry.r1_frozen_inventory import check_predecessor

    async def run():
        async def provider(_, writer):
            path = wire[-1][0].split(b' ')[1]
            if path.endswith(b'/chat/completions'):
                reply = chat_reply('Saturn')
            elif path.endswith(b'/embeddings'):
                reply = {'object': 'list', 'data': [{'index': 0, 'embedding': [0.1, 0.2]}]}
            elif path.endswith(b'/embed_sparse'):
                reply = [[{'index': 42, 'value': .5}]]
            elif path.startswith(b'/tei-rerank/'):
                reply = [{'index': 1, 'score': .9}, {'index': 0, 'score': .1}]
            else:
                assert path == b'/keyed/v1/rerank'
                reply = {'results': [{'index': 1, 'relevance_score': 8.5}, {'index': 0, 'relevance_score': -2}]}
            await response(writer, reply)

        async with observed(behavior=provider) as (port, wire):
            predecessor = predecessor_config(tmp_path / 'predecessor')
            await migrate.upgrade(target[0], predecessor)
            ring = keys(tmp_path)
            settings = dict(settings_loader=lambda: target[0], credential_loader=lambda: ring,
                            identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), target[1], Lifetimes()))
            legacy = create_app(**settings, config_loader=lambda: predecessor)
            contract = ('rerank', 'cohere-v2-rerank', 'rerank', {'top_n': 2})
            async with legacy.router.lifespan_context(legacy), client(legacy) as browser:
                service = legacy.state.identity.service
                await initialized(service, browser)
                actor, csrf = await sign_in(browser)
                fixture = RegistryFixture(service, browser, csrf, port)
                proxy = await fixture.endpoint('keyed')
                await fixture.bind(proxy, 'Chat')
                await fixture.bind(proxy, 'Dense', contract=DENSE)
                await fixture.bind(proxy, 'Rank', contract=contract)
                for name, binding in [('tei-dense', DENSE), ('tei-splade', SPARSE), ('tei-rerank', contract)]:
                    endpoint = await fixture.endpoint(name, native=name != 'tei-dense')
                    await fixture.bind(endpoint, name, contract=binding)
                async with service.db() as db:
                    fingerprint = await db.run_sync(check_predecessor)
                installation = (await sql(service, 'SELECT id FROM identity_installation'))[0][0]
                snapshot_query = 'SELECT array_agg(to_jsonb(br) ORDER BY br.id,br.version) FROM model_binding_revision br'
                original_revisions = await sql(service, snapshot_query)
                original_heads = await sql(service, 'SELECT id,version,enabled FROM model_binding ORDER BY id')
            staged = migration_config()
            staged.attributes['r1_preview_fingerprint'] = '0' * 64
            with pytest.raises(DeploymentCheckDenied, match='preview-inventory-changed'):
                await migrate.upgrade(target[0], staged)
            staged.attributes['r1_preview_fingerprint'] = fingerprint
            with monkeypatch.context() as fault:
                rollback_conversion(fault)
                with pytest.raises(RuntimeError, match='fixture rollback after conversion'):
                    await migrate.upgrade(target[0], staged, managed_preview=True)
            async with legacy.router.lifespan_context(legacy):
                service = legacy.state.identity.service
                assert await sql(service, 'SELECT version_num FROM alembic_version') == [('s045d_resource_capacity',)]
                assert await sql(service, snapshot_query) == original_revisions
                assert await sql(service, 'SELECT id,version,enabled FROM model_binding ORDER BY id') == original_heads
            assert not wire
            staged.attributes['r1_preview_fingerprint'] = fingerprint
            await migrate.upgrade(target[0], staged)
            app = create_app(**settings)
            async with app.router.lifespan_context(app):
                gateway = app.state.identity.model_gateway
                with pytest.raises(DeploymentCheckDenied, match='preview-inventory-changed'):
                    assert not [item async for item in gateway.verify_frozen_preview(FrozenPreview(installation, '0' * 64))]
                assert not wire
                proof = FrozenPreview(installation, fingerprint)
                results = {role: result async for role, result in gateway.verify_frozen_preview(proof)}
                assert results == {'LiteLLM chat': {'verified': True}, 'LiteLLM dense': {'dimension': 2, 'sparse_entries': None},
                    'LiteLLM rerank': {'verified': True}, 'TEI dense': {'dimension': 2, 'sparse_entries': None},
                    'TEI SPLADE': {'dimension': None, 'sparse_entries': 1}, 'TEI rerank': {'verified': True}}
                assert len(wire) == 6 and await tickets(app.state.identity.service) == 0
                service = app.state.identity.service
                rows = await sql(service, '''SELECT br.adapter_id, b.enabled, old.adapter_id, old.settings=br.settings,
                        old.endpoint_id=br.endpoint_id, old.pool_id IS NOT DISTINCT FROM br.pool_id,
                        old.actor_id=br.actor_id, old.operation=br.operation,
                        old.legacy_deployment_id IS NOT DISTINCT FROM br.legacy_deployment_id
                    FROM model_binding b JOIN model_binding_revision br USING(id,version)
                    JOIN model_binding_revision old ON (old.id,old.version)=(br.id,br.r1_dialect_from_version)
                    ORDER BY br.adapter_id''')
                assert [tuple(row) for row in rows] == [
                    ('litellm-rerank', False, 'cohere-v2-rerank', True, True, True, True, True, True),
                    ('tei-native-rerank', False, 'cohere-v2-rerank', True, True, True, True, True, True),
                ]

    asyncio.run(run())


@pytest.mark.parametrize('operation', ['structured', 'stream', 'truncated', 'dense', 'tools', 'remote-media', 'local-tool'])
def test_gemini_sdk_managed_wire_and_native_shapes(target, tmp_path, operation, monkeypatch):

    from google.genai import types

    monkeypatch.setenv('GOOGLE_GENAI_USE_ENTERPRISE', 'true')
    monkeypatch.setenv('GEMINI_API_KEY', 'ambient-not-on-wire')
    stream = operation in ('stream', 'truncated')

    def reply(part, *, finish='STOP'):
        candidate = {'index': 0, 'content': {'role': 'model', 'parts': [part]}}
        if finish:
            candidate['finishReason'] = finish
        return {'candidates': [candidate]}

    calls = 0

    async def provider(_, writer):
        nonlocal calls
        calls += 1
        if operation == 'dense':
            value = {'embeddings': [{'values': [1, 0]}, {'values': [0, 1]}]}
        elif operation == 'tools' and calls == 1:
            value = reply({'functionCall': {'id': 'tool-one', 'name': 'lookup', 'args': {'item': 'Saturn'}}})
        elif operation == 'structured':
            value = reply({'text': '{"answer":"Saturn"}'})
        else:
            value = reply({'text': 'Saturn'}, finish=None if operation == 'truncated' else 'STOP')
        if stream:
            await response(writer, b'data: ' + json.dumps(value).encode() + b'\n\n', media=b'text/event-stream')
        else:
            await response(writer, value)

    async def run():
        if operation == 'dense':
            op, _, _, settings = DENSE
            contract = (op, 'gemini-batch-embed-contents', 'batchEmbedContents',
                        {**settings, 'send_dimensions': True, 'space': {**settings['space'], 'dimension': 2}})
        else:
            contract = ('chat', 'gemini-generate-content', 'generateContent',
                        {'max_output_tokens': 16, 'tool_calls': True, 'vision': True})
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, contract=contract) as (
                gateway, service, _, session, choice):
            handle = gateway.bind_user(session.digest, choice.binding.id)
            if operation == 'dense':
                assert (await handle.dense(('first', 'second'))).vectors == ((1.0, 0.0), (0.0, 1.0))
                assert json.loads(wire[0][2])['requests'][0]['content']['parts'] == [{'text': 'query: first'}]
            else:
                config = types.GenerateContentConfig(max_output_tokens=8)
                content = 'Fixture prompt'
                if operation == 'structured':
                    config.response_mime_type = 'application/json'
                    config.response_json_schema = {'type': 'object', 'properties': {'answer': {'type': 'string'}}}
                    content = [types.Part.from_text(text='Identify the fixture.'),
                               types.Part.from_bytes(data=b'fixture-image', mime_type='image/png')]
                if operation == 'remote-media':
                    content = types.Part.from_uri(file_uri='https://unused.invalid/never', mime_type='image/png')
                if operation == 'local-tool':
                    def never() -> str:
                        raise AssertionError('SDK executed a local tool')
                    config.tools = [never]
                if operation == 'tools':
                    config.tools = [types.Tool(function_declarations=[types.FunctionDeclaration(name='lookup')])]
                async with handle.gemini_turn(stream=stream) as turn:
                    if operation in ('remote-media', 'local-tool'):
                        with pytest.raises(AdapterError, match=Failure.INVALID_REQUEST):
                            await turn.generate_content(contents=content, config=config)
                    elif stream:
                        async with await turn.generate_content_stream(contents=content, config=config) as events:
                            first = await anext(events)
                            assert isinstance(first, types.GenerateContentResponse) and first.text == 'Saturn'
                            if operation == 'truncated':
                                with pytest.raises(AdapterError, match=Failure.INCOMPLETE_STREAM):
                                    await anext(events)
                            else:
                                assert await anext(events, None) is None
                    else:
                        result = await turn.generate_content(contents=content, config=config)
                        assert isinstance(result, types.GenerateContentResponse)
                        if operation == 'structured':
                            assert result.parsed == {'answer': 'Saturn'}
                        else:
                            call = result.function_calls[0]
                            assert call.name == 'lookup' and call.id == 'tool-one' and call.args == {'item': 'Saturn'}
                if operation == 'tools':
                    history = [types.Content(role='user', parts=[types.Part(text=content)]), result.candidates[0].content,
                               types.Content(role='user', parts=[types.Part(function_response=types.FunctionResponse(
                                   id=call.id, name=call.name, response={'output': 'Saturn'}))])]
                    async with handle.gemini_turn() as turn:
                        assert (await turn.generate_content(contents=history, config=config)).text == 'Saturn'
            assert await tickets(service) == 0
            assert len(wire) == (0 if operation in ('remote-media', 'local-tool') else 2 if operation == 'tools' else 1)
            suffix = (b'batchEmbedContents' if operation == 'dense' else
                      b'streamGenerateContent?alt=sse' if stream else b'generateContent')
            for first, headers, _ in wire:
                assert first.split(b' ')[1] == b'/keyed/v1beta/models/fixture-model:' + suffix
                assert headers[b'x-goog-api-key'] == SENTINEL.encode() and b'authorization' not in headers

    asyncio.run(run())


@pytest.mark.parametrize('operation', ['ollama-chat', 'ollama-dense', 'compatible-models', 'tei-info',
                                       'qwen-reasoning', 'deepseek-reasoning-stream'])
def test_compatible_provider_metadata_and_reasoning_are_not_rewritten(target, tmp_path, operation):
    from backend.app.model_adapters.operations import Operation

    async def provider(_, writer):
        if operation == 'tei-info':
            await response(writer, {'model_id': 'fixture-model', 'model_sha': 'exact-revision', 'max_input_length': 1024,
                                    'model_type': {'embedding': {'pooling': 'splade'}}})
        elif operation == 'compatible-models':
            await response(writer, {'object': 'list', 'data': [{'id': 'fixture-chat', 'object': 'model',
                                    'created': 0, 'owned_by': 'fixture'}], 'has_more': True})
        elif operation == 'ollama-dense':
            await response(writer, {'object': 'list', 'model': 'fixture-model', 'data': [
                {'object': 'embedding', 'index': 0, 'embedding': [1.0, 0.0]}],
                'usage': {'prompt_tokens': 1, 'total_tokens': 1}})
        elif operation == 'deepseek-reasoning-stream':
            await response(writer, frame(delta={'role': 'assistant', 'reasoning_content': 'private-reason'})
                           + frame(delta={'content': 'answer'}) + frame(delta={}, finish='stop') + b'data: [DONE]\n\n',
                           media=b'text/event-stream')
        else:
            data = chat_reply('answer')
            if operation == 'qwen-reasoning':
                data['choices'][0]['message']['reasoning_content'] = 'private-reason'
            await response(writer, data)

    async def run():
        contract = None
        if operation == 'tei-info':
            contract = SPARSE
        elif operation == 'ollama-dense':
            op, driver, path, settings = DENSE
            contract = (op, driver, path, {**settings, 'space': {**settings['space'], 'dimension': 2}})
        async with observed(behavior=provider) as (port, wire), rig(target, tmp_path, port, contract=contract) as (
                gateway, service, _, session, choice):
            handle = gateway.bind_user(session.digest, choice.binding.id)
            if operation == 'tei-info':
                info = await handle.tei_info(Operation.SPARSE)
                assert info.operation == Operation.SPARSE and info.model_revision == 'exact-revision'
                assert wire[0][0] == b'GET /direct/info HTTP/1.1' and b'authorization' not in wire[0][1]
            elif operation == 'compatible-models':
                page = await handle.compatible_models()
                assert tuple(result.id for result in page) == ('fixture-chat',)
                assert wire[0][0] == b'GET /keyed/v1/models HTTP/1.1'
            elif operation == 'ollama-dense':
                assert (await handle.dense(('first',))).vectors == ((1.0, 0.0),)
                assert wire[0][0] == b'POST /keyed/v1/embeddings HTTP/1.1'
            else:
                stream = operation == 'deepseek-reasoning-stream'
                async with handle.chat_turn(stream=stream) as turn:
                    result = await turn.client.chat.completions.create(model=turn.model, max_tokens=8, stream=stream,
                        messages=[{'role': 'user', 'content': 'Fixture'}])
                    if stream:
                        async with result:
                            chunks = [event async for event in result]
                        assert chunks[0].choices[0].delta.model_extra['reasoning_content'] == 'private-reason'
                        assert chunks[0].choices[0].delta.content is None
                        assert chunks[1].choices[0].delta.content == 'answer'
                    else:
                        msg = result.choices[0].message
                        assert msg.content == 'answer'
                        if operation == 'qwen-reasoning':
                            assert msg.model_extra['reasoning_content'] == 'private-reason'
                assert wire[0][0] == b'POST /keyed/v1/chat/completions HTTP/1.1'
            assert len(wire) == 1 and await tickets(service) == 0

    asyncio.run(run())
