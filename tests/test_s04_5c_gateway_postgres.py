"""Managed PostgreSQL and loopback-only synthetic HTTP, with spawned senders."""

import asyncio
import json
import multiprocessing
from contextlib import asynccontextmanager
from dataclasses import replace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from backend.app.identity.crypto import digest
from backend.app.main import create_app
from backend.app.model_adapters.operations import Operation
from backend.app.model_registry.egress import EgressConnector
from backend.app.model_registry.gateway import (AdminSession, GatewayDenied, ModelGateway, Probe, Reconciliation,
                                               VerifiedTermination)
from backend.app.model_registry.resolution import RevisionRef
from backend.app.model_registry.local_recovery import LocalRecovery
from test_account_entry_postgres import ordinary, sign_in
from test_binding_resolution_postgres import registered
from test_identity_postgres import COOKIE, ORIGIN, client, initialized, pytestmark, sql, target, wait_blocked
from test_model_capacity_pools_postgres import create as pool, save as save_pool
from test_model_endpoints_postgres import SENTINEL, keys, save as save_endpoint

WAIT = 12
CTX = multiprocessing.get_context('spawn')
CHAT = json.dumps({'object': 'chat.completion', 'choices': [{'index': 0, 'finish_reason': 'stop',
                  'message': {'role': 'assistant', 'content': 'private-synthetic-provider-result'}}]}).encode()
MODELS = b'{"object":"list","data":[{"id":"private-synthetic-provider-result"}]}'
PARTIAL = (b'data: {"object":"chat.completion.chunk","choices":[{"index":0,"finish_reason":null,'
           b'"delta":{"content":"partial"}}]}\n\n')


def _worker(settings, directory, ring, session, operation, mode, pipe, resume, recovery_path):
    async def perform():
        from backend.app.identity.service import Lifetimes
        from backend.app.identity.transport import BrowserPolicy

        async def park():
            pipe.send(('parked', None))
            if not await asyncio.to_thread(resume.wait, WAIT):
                raise AssertionError('fixture worker not resumed')

        class Connector(EgressConnector):
            def attempt(self, *args, before_send, **kwargs):
                async def fence(*values):
                    if mode in {'before-fence', 'ordered-revocation'}:
                        await park()
                    allowed = await before_send(*values)
                    if allowed and mode in {'after-fence', 'ordered-revocation'}:
                        if mode == 'ordered-revocation':
                            resume.clear()
                        await park()
                    return allowed
                return super().attempt(*args, before_send=fence, **kwargs)

        class Gateway(ModelGateway):
            async def _receipt(self, *args, terminal):
                if mode == 'before-receipt':
                    await park()
                return await super()._receipt(*args, terminal=terminal)

        app = create_app(settings_loader=lambda: settings, credential_loader=lambda: ring,
                         identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), directory, Lifetimes()))
        async with app.router.lifespan_context(app):
            gateway = Gateway(app.state.identity.entry, ring, connector=Connector(),
                              local_recovery=LocalRecovery(recovery_path) if recovery_path else None)
            try:
                if mode == 'local-cancel':
                    task = asyncio.create_task(gateway.run(operation, session))
                    assert await asyncio.to_thread(resume.wait, WAIT)
                    task.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await task
                    pipe.send(('cancelled', None))
                    return
                result = await (gateway.status(operation, session) if mode == 'status' else gateway.run(operation, session))
                pipe.send(('result', result))
            except GatewayDenied as exc:
                pipe.send(('denied', str(exc)))

    try:
        asyncio.run(perform())
    finally:
        pipe.close()


class Sender:
    def __init__(self, fixture, operation, mode, session):
        r, w = CTX.Pipe(duplex=False)
        self.pipe, self.resume = r, CTX.Event()
        self.process = CTX.Process(target=_worker, args=(*fixture.target[:2], fixture.ring, session or fixture.session,
                                                        operation, mode, w, self.resume, fixture.recovery_path))
        self.process.start()
        w.close()

    async def event(self, expected):
        assert await asyncio.to_thread(self.pipe.poll, WAIT), 'worker message timed out'
        message, data = self.pipe.recv()
        assert message == expected
        return data

    async def stop(self, *, crash=False):
        if crash and self.process.is_alive():
            self.process.kill()
        await asyncio.to_thread(self.process.join, WAIT)
        assert not self.process.is_alive()
        assert self.process.exitcode == (-9 if crash else 0)


class Provider:
    def __init__(self):
        self.tasks = []
        self.chat_requests = []
        self.trace = []
        self.releases = {}
        self.started = asyncio.Queue()

    def accept(self, reader, writer):
        self.tasks.append(asyncio.create_task(self.handle(reader, writer)))

    async def handle(self, reader, writer):
        try:
            try:
                header = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), WAIT)
            except asyncio.IncompleteReadError as exc:
                assert not exc.partial  # no partial HTTP from a pre-send refusal
                return
            first, *lines = header.decode('ascii').strip().split('\r\n')
            method, path, version = first.split()
            assert version == 'HTTP/1.1'
            headers = {name.lower(): value for name, value in (line.split(': ', 1) for line in lines)}
            body = await reader.readexactly(int(headers['content-length']))
            route = path.split('/')[1]
            if method == 'GET':
                assert not body
                if path == f'/{route}/info':
                    model = 'tei-info'
                else:
                    assert path == f'/{route}/v1/models'
                    model = 'model-list'
            else:
                assert method == 'POST'
                data = json.loads(body)
                if path == f'/{route}/v1/chat/completions':
                    model = data['model']
                    self.chat_requests.append(data)
                    assert 1 <= data['max_completion_tokens'] <= 512
                elif path == f'/{route}/v1/embeddings':
                    assert data['encoding_format'] == 'float' and len(data['input']) == 1
                    model = 'dense-embedding'
                elif path == f'/{route}/embed_sparse':
                    assert data['truncate'] is False and len(data['inputs']) == 1
                    model = 'sparse-embedding'
                else:
                    assert path == f'/{route}/rerank' and len(data['texts']) == 2
                    assert set(data) == {'query', 'texts', 'truncate', 'return_text', 'raw_scores'}
                    model = 'native-rerank'
            assert headers.get('authorization') == ('Bearer ' + SENTINEL if route == 'keyed' else None)
            # Independently map physical resources by observed route and model, never by DB keys.
            shared = 'A' if model.startswith('A') else 'B' if model.startswith('B') else 'other'
            label = (route, model, shared)
            serial = len(self.releases)
            self.releases[serial] = asyncio.Future()
            self.trace.append(('start', serial, label))
            self.started.put_nowait((serial, label))
            if model == 'broken-stream':
                writer.write(b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: '
                             + str(len(PARTIAL)).encode() + b'\r\n\r\n' + PARTIAL)
                await writer.drain()
                writer.close()
            if model == 'accepted':
                writer.write(b'HTTP/1.1 202 Accepted\r\nContent-Type: application/json\r\nContent-Length: '
                             + str(len(CHAT)).encode() + b'\r\n\r\n' + CHAT)
                await writer.drain()
            response = await self.releases[serial]
            self.trace.append(('end', serial, label))
            if response and model not in {'broken-stream', 'accepted'}:
                body = response if isinstance(response, bytes) else MODELS if method == 'GET' else CHAT.replace(b'private-synthetic-provider-result', b' ') if model == 'blank-answer' else CHAT
                declared = len(body) if response != 'oversize' else 5 * 1024 * 1024
                writer.write(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: '
                             + str(declared).encode() + b'\r\n\r\n' + body)
                await writer.drain()
            if not writer.is_closing():
                # Every admitted TCP stream may carry only one request.
                assert await asyncio.wait_for(reader.read(1), WAIT) == b''
        finally:
            writer.close()
            await writer.wait_closed()

    async def observe(self, route, model):
        serial, label = await asyncio.wait_for(self.started.get(), WAIT)
        assert label[:2] == (route, model)
        return serial

    def end(self, serial, response=True):
        self.releases[serial].set_result(response)

    def peak(self, predicate=lambda _: True):
        active = maximum = 0
        for stage, _, label in self.trace:
            if predicate(label):
                active += 1 if stage == 'start' else -1
                maximum = max(maximum, active)
        return maximum

    @property
    def sends(self):
        return [label[:2] for stage, _, label in self.trace if stage == 'start']


class Fixture:
    def __init__(self, target, service, browser, app, actor, csrf, ring, provider, port):
        self.target, self.service, self.browser, self.ring = target, service, browser, ring
        self.actor, self.csrf, self.provider, self.port = actor, csrf, provider, port
        self.gateway = app.state.identity.model_gateway
        self.entry = app.state.identity.entry
        self.app = app
        self.session = AdminSession(digest(browser.cookies[COOKIE], 'session'), csrf)
        self.senders = []
        self.recovery_path = None

    def start(self, operation, mode='run', session=None):
        assert sum(s.process.is_alive() for s in self.senders) < 6
        sender = Sender(self, operation, mode, session)
        self.senders.append(sender)
        return sender

    async def execute(self, operation, code, *, state='settled', mode='run'):
        sender = self.start(operation, mode)
        row = await sender.event('result')
        await sender.stop()
        assert (row.state, row.code) == (state, code)
        return row

    async def db(self, statement, params=None):
        return await sql(self.service, statement, params)

    async def approve(self, selection, *, scope='127.0.0.1/32', forwarding='local-only', url=None, recovery=False):
        await self.db('''INSERT INTO model_egress_approval
            (endpoint_id, endpoint_version, base_url, trust, auth, forwarding, networks, local_recovery_required)
            SELECT endpoint_id, version, COALESCE(:url, config->>'base_url'), config->>'trust', config->>'auth',
                   :forwarding, ARRAY[CAST(:scope AS cidr)], :recovery
            FROM model_endpoint_revision WHERE (endpoint_id,version)=(:id,:version)
            ON CONFLICT (endpoint_id,endpoint_version) DO UPDATE SET
                networks=excluded.networks, forwarding=excluded.forwarding, base_url=excluded.base_url,
                local_recovery_required=excluded.local_recovery_required''',
            dict(id=selection.id, version=selection.version, scope=scope, forwarding=forwarding, url=url, recovery=recovery))

    async def endpoint(self, route='proxy', route_pool=None, cap=8, *, approval=True, endpoint=None,
                       version=1, queue_ms=60000, transport_ms=25000, native=False, **changes):
        is_keyed = route == 'keyed'
        auth = 'bearer' if is_keyed else 'none'
        if is_keyed and endpoint is None:
            changes = {'credential_action': 'replace', 'secret': SENTINEL, **changes}
        response = await save_endpoint(self.browser, self.csrf, endpoint, str(version - 1),
                                       name='Synthetic ' + route, base_url=f'http://127.0.0.1:{self.port}/{route}' + ('' if native else '/v1'),
                                       pool_id=str(route_pool or ''), concurrency_cap=cap, queue_ms=queue_ms,
                                       transport_ms=transport_ms, auth=auth, **changes)
        assert response.status_code == (201 if endpoint is None else 204), response.status_code
        eid = UUID(response.json()['id']) if endpoint is None else endpoint
        selection = RevisionRef(id=eid, version=version)
        if approval:
            await self.approve(selection)
        return selection

    async def bind(self, endpoint, model, additional=None, **changes):
        mid, bid = await registered(self.browser, self.csrf, str(endpoint.id), additional or '', provider_model_id=model, **changes)
        return dict(endpoint=endpoint, binding=RevisionRef(id=bid, version=1),
                    model=RevisionRef(id=mid, version=1), operation=Operation(changes['contract'][0]) if 'contract' in changes else Operation.CHAT)

    async def submit(self, selection, *, opid=None, probe=Probe.BASIC):
        opid = opid or uuid4()
        result = await self.gateway.submit(opid, self.session, probe=probe, **selection)
        assert result.operation_id == opid
        return opid


@asynccontextmanager
async def rig(target, tmp_path):
    from backend.app import migrate
    from backend.app.identity.service import Lifetimes
    from backend.app.identity.transport import BrowserPolicy
    from backend.app.schema import migration_config

    await migrate.upgrade(target[0], migration_config())
    ring = keys(tmp_path)
    app = create_app(settings_loader=lambda: target[0], credential_loader=lambda: ring,
                     identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), target[1], Lifetimes()))
    provider = Provider()
    listener = await asyncio.start_server(provider.accept, '127.0.0.1', 0)
    async with listener, app.router.lifespan_context(app), client(app) as browser:
        service = app.state.identity.service
        await initialized(service, browser)
        actor, csrf = await sign_in(browser)
        fixture = Fixture(target, service, browser, app, actor, csrf, ring, provider, listener.sockets[0].getsockname()[1])
        try:
            yield fixture
        finally:
            for sender in fixture.senders:
                if sender.process.is_alive():
                    sender.process.kill()  # only this case's owned child
                await asyncio.to_thread(sender.process.join, WAIT)
                sender.pipe.close()
                sender.process.close()
            for serial, release in provider.releases.items():
                if not release.done():
                    provider.end(serial, False)
            await asyncio.wait_for(asyncio.gather(*provider.tasks), WAIT)


async def _verified(sender, fixture, serial):
    fixture.provider.end(serial)
    result = await sender.event('result')
    await sender.stop()
    assert result.code == 'verified' and result.state == 'settled' and result.attempt_id != result.operation_id
    return result


def test_keyed_local_durable_duplicate_and_control_plane(target, tmp_path, caplog):
    async def run():
        async with rig(target, tmp_path) as f:
            route = await pool(f.browser, f.csrf, enabled=True, concurrency_cap=1)
            ep = await f.endpoint('keyed', route)
            selection = await f.bind(ep, 'A-keyed', route)
            other = await f.endpoint('other')
            opid = await f.submit(selection)
            assert await f.submit(selection, opid=opid) == opid
            with pytest.raises(GatewayDenied, match='operation-conflict'):
                await f.submit({'endpoint': ep}, opid=opid, probe=Probe.MODEL_LIST)
            first = f.start(opid)
            serial = await f.provider.observe('keyed', 'A-keyed')
            unresolved = await f.execute(opid, None, state='unresolved')
            assert await f.db('SELECT scope FROM model_gateway_reservation ORDER BY scope') == [('endpoint',), ('pool',)]
            discovery = await f.submit({'endpoint': ep}, probe=Probe.MODEL_LIST)
            await f.execute(discovery, 'at-capacity', state='queued')
            independent = await f.submit({'endpoint': other}, probe=Probe.MODEL_LIST)
            independent_job = f.start(independent)
            independent_serial = await f.provider.observe('other', 'model-list')
            await _verified(independent_job, f, independent_serial)
            first_result = await _verified(first, f, serial)
            replay = await f.execute(opid, 'verified', mode='status')
            assert replay == first_result and replay.attempt_id == unresolved.attempt_id
            job = f.start(discovery)
            await _verified(job, f, await f.provider.observe('keyed', 'model-list'))
            retained = await f.endpoint('keyed', route, endpoint=ep.id, version=2)
            revised = f.start(await f.submit({**selection, 'endpoint': retained}))
            await _verified(revised, f, await f.provider.observe('keyed', 'A-keyed'))
            assert f.provider.sends == [('keyed', 'A-keyed'), ('other', 'model-list'),
                                        ('keyed', 'model-list'), ('keyed', 'A-keyed')]
            assert f.provider.peak() == 2
            row, = await f.db('SELECT CAST(pin AS text), code FROM model_gateway_operation WHERE id=:id', {'id': opid})
            assert SENTINEL not in row[0] and 'private-synthetic-provider-result' not in repr(row)
            assert await f.db('SELECT * FROM model_gateway_reservation') == []
    asyncio.run(run())
    assert SENTINEL not in caplog.text and 'private-synthetic-provider-result' not in caplog.text


@pytest.mark.parametrize('scope', ['endpoint', 'route'])
def test_caps_reduce_and_drain_across_workers_and_revision(target, tmp_path, scope):
    async def run():
        async with rig(target, tmp_path) as f:
            pool_cap = 2 if scope == 'route' else 8
            route = await pool(f.browser, f.csrf, enabled=True, concurrency_cap=pool_cap)
            ep = await f.endpoint(route_pool=route, cap=2 if scope == 'endpoint' else 8)
            selected = await f.bind(ep, 'A-first')
            first = f.start(await f.submit(selected))
            first_serial = await f.provider.observe('proxy', 'A-first')
            second = f.start(await f.submit(selected))
            second_serial = await f.provider.observe('proxy', 'A-first')
            # Connection verification must inherit every applicable endpoint scope.
            over = await f.submit({'endpoint': ep}, probe=Probe.MODEL_LIST)
            assert (await f.execute(over, 'at-capacity', state='queued')).attempt_id is None
            async with f.service.engine.begin() as db:
                await db.execute(text('SELECT id FROM identity_installation FOR NO KEY UPDATE NOWAIT'))
            if scope == 'route':
                response = await save_pool(f.browser, f.csrf, pool=route, enabled=True, concurrency_cap=1)
                assert response.status_code == 204
            # New endpoint revision, exact new approval, same physical scopes.
            ep = await f.endpoint(route_pool=route, endpoint=ep.id, version=2, cap=1 if scope == 'endpoint' else 8)
            candidate = {**selected, 'endpoint': ep}
            after = await f.submit(candidate)
            await f.execute(after, 'at-capacity', state='queued')
            await _verified(first, f, first_serial)
            await f.execute(after, 'at-capacity', state='queued')
            assert f.provider.sends == [('proxy', 'A-first')] * 2
            await _verified(second, f, second_serial)
            replacement = f.start(after)
            await _verified(replacement, f, await f.provider.observe('proxy', 'A-first'))
            await f.execute(over, 'binding-changed')
            assert f.provider.peak() == 2 and f.provider.sends == [('proxy', 'A-first')] * 3
    asyncio.run(run())


def test_distinct_binding_pools_and_cross_route_alias(target, tmp_path):
    async def run():
        async with rig(target, tmp_path) as f:
            route = await pool(f.browser, f.csrf, name='Synthetic proxy', enabled=True, concurrency_cap=3)
            a = await pool(f.browser, f.csrf, name='Synthetic A', enabled=True, concurrency_cap=1)
            b = await pool(f.browser, f.csrf, name='Synthetic B', enabled=True, concurrency_cap=2)
            ep = await f.endpoint(route_pool=route)
            alternate = await f.endpoint('alternate', route_pool=a)
            first = await f.bind(ep, 'A-proxy', a)
            other = await f.bind(ep, 'B-proxy', b)
            alias = await f.bind(alternate, 'A-alias', a)
            first_job = f.start(await f.submit(first))
            first_wire = await f.provider.observe('proxy', 'A-proxy')
            alias_op = await f.submit(alias)
            await f.execute(alias_op, 'at-capacity', state='queued')
            b_jobs = []
            for _ in range(2):
                job = f.start(await f.submit(other))
                b_jobs.append((job, await f.provider.observe('proxy', 'B-proxy')))
            await _verified(first_job, f, first_wire)
            await f.execute(await f.submit(other), 'at-capacity', state='queued')  # only B is full
            alias_job = f.start(alias_op)
            await _verified(alias_job, f, await f.provider.observe('alternate', 'A-alias'))
            for job, serial in b_jobs:
                await _verified(job, f, serial)
            assert f.provider.peak(lambda item: item[0] == 'proxy') == 3
            assert f.provider.peak(lambda item: item[2] == 'A') == 1
            assert f.provider.peak(lambda item: item[2] == 'B') == 2
            assert len(f.provider.sends) == 4
    asyncio.run(run())


@pytest.mark.parametrize('change, code', [
    ('session', 'forbidden'), ('binding', 'binding-hard-blocked'), ('endpoint', 'binding-changed'),
    ('trust', 'endpoint-trust-revoked'), ('credential', 'credential-unavailable'),
    ('approval', 'egress_denied'), ('pool', 'applicable-pool-unavailable'),
    ('cancel', 'cancelled-before-send'), ('expiry', 'queue-expired'),
])
def test_current_authority_changes_at_final_fence(target, tmp_path, change, code):
    async def run():
        async with rig(target, tmp_path) as f:
            from test_account_entry_postgres import end
            route = await pool(f.browser, f.csrf, enabled=True, concurrency_cap=2)
            ep = await f.endpoint('keyed', route)
            selection = await f.bind(ep, 'A-keyed')
            operation = await f.submit(selection)
            sender = f.start(operation, 'before-fence')
            await sender.event('parked')
            if change == 'session':
                await end(f.browser, f.csrf)
                with pytest.raises(GatewayDenied, match='forbidden'):
                    await f.gateway.status(operation, f.session)
            if change == 'binding':
                await f.db('UPDATE model_binding SET hard_blocked=true WHERE id=:id', {'id': selection['binding'].id})
            if change == 'endpoint':
                await f.endpoint('keyed', route, endpoint=ep.id, version=2)
            if change == 'trust':
                await f.db('UPDATE model_endpoint SET trust_revoked=true WHERE id=:id', {'id': ep.id})
            if change == 'credential':
                await f.db("UPDATE model_endpoint_credential SET state='revoked' WHERE endpoint_id=:id", {'id': ep.id})
            if change == 'approval':
                await f.approve(ep, scope='10.1.1.0/24')
            if change == 'pool':
                assert (await save_pool(f.browser, f.csrf, pool=route, enabled=False)).status_code == 204
            if change == 'cancel':
                assert (await f.gateway.cancel(operation, f.session)).code == code
            if change == 'expiry':
                await f.db("UPDATE model_gateway_operation SET expires_at=clock_timestamp() WHERE id=:id", {'id': operation})
            sender.resume.set()
            result = await sender.event('denied' if change == 'session' else 'result')
            await sender.stop()
            assert (result if change == 'session' else result.code) == code
            assert not f.provider.sends and await f.db('SELECT * FROM model_gateway_reservation') == []
    asyncio.run(run())


@pytest.mark.parametrize('cause, code', [
    ('after-fence', None), ('before-receipt', None), ('local-cancel', None),
    ('timeout', 'timeout'), ('stream', 'incomplete_stream'), ('oversize', 'response_limit'),
    ('accepted', 'provider_http_status'),
])
def test_uncertain_sends_retain_capacity_across_restart_and_exact_reset(target, tmp_path, cause, code):
    async def run():
        async with rig(target, tmp_path) as f:
            timeout = 900 if cause == 'timeout' else 25000
            ep = await f.endpoint(cap=1, transport_ms=timeout)
            model = {'stream': 'broken-stream', 'accepted': 'accepted'}.get(cause, 'A-fault')
            opid = await f.submit(await f.bind(ep, model), probe=Probe.STREAM if cause == 'stream' else Probe.BASIC)
            competing = await f.submit({'endpoint': ep}, probe=Probe.MODEL_LIST)
            sender = f.start(opid, cause)
            serial = None
            if cause == 'after-fence':
                await sender.event('parked')
            else:
                serial = await f.provider.observe('proxy', model)
                if cause == 'before-receipt':
                    f.provider.end(serial)
                    await sender.event('parked')
                if cause == 'oversize':
                    f.provider.end(serial, 'oversize')

            sender_quiesced = provider_quiesced = False
            evidence_id = uuid4()
            wrong_evidence = False

            async def verify(target):
                nonlocal sender_quiesced, provider_quiesced
                if not sender_quiesced or not provider_quiesced:
                    return None
                if wrong_evidence:
                    target = replace(target, attempt_id=uuid4())
                kind = Reconciliation.RESET if cause == 'after-fence' else Reconciliation.TERMINATION
                return VerifiedTermination(target, evidence_id, kind)

            operator = ModelGateway(f.entry, f.ring, termination_verifier=verify)
            unresolved = await f.gateway.status(opid, f.session)
            assert unresolved.state == 'unresolved'
            attempt = unresolved.attempt_id
            assert (await f.gateway.cancel(opid, f.session)).cancel_requested
            if cause in {'after-fence', 'before-receipt'}:
                provider_quiesced = True  # provider stopped (or no handoff), but sender is still live
                assert not await operator.reconcile(opid, attempt, f.session)
                await sender.stop(crash=True)
                provider_quiesced = False  # independently re-confirm after the exact sender stops
            elif cause == 'local-cancel':
                sender.resume.set()
                await sender.event('cancelled')
                await sender.stop()
            else:
                result = await sender.event('result')
                await sender.stop()
                assert result.state == 'unresolved' and result.code == code
            sender_quiesced = not sender.process.is_alive()
            await f.execute(opid, code, state='unresolved')
            await f.execute(competing, 'at-capacity', state='queued')
            assert not await f.gateway.reconcile(opid, attempt, f.session)  # no deployment verifier configured
            assert not await operator.reconcile(opid, attempt, f.session)  # no provider evidence yet
            if serial is not None and not f.provider.releases[serial].done():
                f.provider.end(serial, False)
            if serial is not None:
                async with asyncio.timeout(WAIT):
                    while not any(stage == 'end' and pos == serial for stage, pos, _ in f.provider.trace):
                        await asyncio.sleep(.01)
            provider_quiesced = True
            wrong_evidence = True
            assert not await operator.reconcile(opid, attempt, f.session)
            wrong_evidence = False
            assert await operator.reconcile(opid, attempt, f.session)
            assert not await operator.reconcile(opid, attempt, f.session)
            audit, = await f.db('SELECT attempt_id, operator_id, evidence_id, resolution FROM model_gateway_reconciliation')
            assert tuple(audit) == (attempt, f.actor, evidence_id,
                                    'operator-reset' if cause == 'after-fence' else 'confirmed-termination')
            competitor = f.start(competing)
            await _verified(competitor, f, await f.provider.observe('proxy', 'model-list'))
            assert f.provider.sends == ([] if serial is None else [('proxy', model)]) + [('proxy', 'model-list')]
            assert f.provider.peak() == 1
    asyncio.run(run())


def test_restart_before_send_and_result_authorization(target, tmp_path):
    async def run():
        async with rig(target, tmp_path) as f, client(f.app, '192.0.2.12') as guest:
            ep = await f.endpoint()
            opid = await f.submit(await f.bind(ep, 'A-restart'))
            sender = f.start(opid, 'before-fence')
            await sender.event('parked')
            await sender.stop(crash=True)
            assert not f.provider.sends and await f.db('SELECT * FROM model_gateway_reservation') == []
            restarted = f.start(opid)
            result = await _verified(restarted, f, await f.provider.observe('proxy', 'A-restart'))
            _, guest_csrf = await ordinary(f.entry, f.browser, f.csrf, guest)
            guest_session = AdminSession(digest(guest.cookies[COOKIE], 'session'), guest_csrf)
            with pytest.raises(GatewayDenied, match='forbidden'):
                await f.gateway.status(opid, guest_session)
            from test_account_entry_postgres import end
            from test_admin_teams_postgres import invited_admin
            async with client(f.app, '192.0.2.13') as other:
                _, other_csrf = await invited_admin(f.browser, f.csrf, other, f.entry)
                other_session = AdminSession(digest(other.cookies[COOKIE], 'session'), other_csrf)
                with pytest.raises(GatewayDenied, match='operation-unavailable'):
                    await f.gateway.status(opid, other_session)
            await end(f.browser, f.csrf)
            with pytest.raises(GatewayDenied, match='forbidden'):
                await f.gateway.status(opid, f.session)
            _, csrf = await sign_in(f.browser)
            assert await f.gateway.status(opid, AdminSession(digest(f.browser.cookies[COOKIE], 'session'), csrf)) == result
    asyncio.run(run())


def test_egress_pin_and_exact_denials(target, tmp_path):
    async def run():
        async with rig(target, tmp_path) as f:
            ep = await f.endpoint('keyed', approval=False)
            selection = await f.bind(ep, 'A-keyed')
            with pytest.raises(GatewayDenied, match='egress_denied'):
                await f.submit(selection)
            await f.approve(ep, url='http://127.0.0.1/wrong-audience')
            with pytest.raises(GatewayDenied, match='egress_denied'):
                await f.submit(selection)
            await f.approve(ep, scope='10.1.1.0/24')
            await f.execute(await f.submit(selection), 'egress_denied')
            await f.approve(ep, forwarding='external')
            await f.execute(await f.submit(selection), 'forwarding-policy-incompatible')
            await f.approve(ep)
            pending = await f.submit(selection)
            # Even replacing with an equivalent-looking approval is a new revision.
            await f.approve(ep)
            await f.execute(pending, 'egress_denied')
            assert not f.provider.tasks and not f.provider.sends
    asyncio.run(run())


def test_concurrent_duplicate_and_occupied_physical_reassignment(target, tmp_path):
    async def run():
        async with rig(target, tmp_path) as f:
            route = await pool(f.browser, f.csrf, name='Synthetic route', enabled=True)
            ep = await f.endpoint()
            selection = await f.bind(ep, 'A-race')
            opid = await f.submit(selection)
            first, second = [f.start(opid, 'before-fence') for _ in range(2)]
            await asyncio.gather(first.event('parked'), second.event('parked'))
            first.resume.set()
            second.resume.set()
            wire = await f.provider.observe('proxy', 'A-race')
            # Exactly one process is rejected while the provider remains busy.
            async with asyncio.timeout(WAIT):
                while not (first.pipe.poll() or second.pipe.poll()):
                    await asyncio.sleep(.01)
            loser, winner = (first, second) if first.pipe.poll() else (second, first)
            seen = await loser.event('result')
            await loser.stop()
            assert seen.state == 'unresolved'
            blocked = await save_endpoint(f.browser, f.csrf, ep.id, pool_id=str(route),
                                          base_url=f'http://127.0.0.1:{f.port}/proxy/v1')
            assert blocked.status_code == 409 and blocked.json()['status'] == 'endpoint-capacity-occupied'
            assert (await _verified(winner, f, wire)).attempt_id == seen.attempt_id
            assert f.provider.sends == [('proxy', 'A-race')]
            await f.endpoint(route_pool=route, endpoint=ep.id, version=2)
    asyncio.run(run())


@pytest.mark.parametrize('mutation', ['expiry', 'trust', 'endpoint-revision', 'binding-revision', 'model-revision'])
def test_reservation_write_lock_orders_expiry_and_policy(target, tmp_path, mutation):
    expires = mutation == 'expiry'

    async def run():
        async with rig(target, tmp_path) as f:
            ep = await f.endpoint()
            selection = await f.bind(ep, 'A-lock')
            opid = await f.submit(selection)
            stale = await f.submit(selection)
            sender = f.start(opid, 'before-fence' if expires else 'ordered-revocation')
            await sender.event('parked')
            async with f.service.engine.begin() as hold:
                await hold.execute(text('LOCK TABLE model_gateway_reservation IN SHARE MODE'))
                if expires:
                    await f.db("""UPDATE model_gateway_operation SET expires_at=clock_timestamp()+interval '400ms'
                                  WHERE id=:id""", {'id': opid})
                sender.resume.set()
                await wait_blocked(f.service)  # reservation INSERT, after initial expiry/policy reads
                if expires:
                    async with asyncio.timeout(1):
                        while not (await f.db('''SELECT expires_at<=clock_timestamp() FROM model_gateway_operation
                                                  WHERE id=:id''', {'id': opid}))[0][0]:
                            await asyncio.sleep(.01)
                else:
                    statement, resource = {
                        'trust': ('UPDATE model_endpoint SET trust_revoked=true WHERE id=:id', ep.id),
                        'endpoint-revision': ("UPDATE model_endpoint_revision SET config=jsonb_set(config, '{queue_ms}', '55000') WHERE endpoint_id=:id", ep.id),
                        'binding-revision': ("UPDATE model_binding_revision SET settings=jsonb_set(settings, '{max_output_tokens}', '256') WHERE id=:id", selection['binding'].id),
                        'model-revision': ("UPDATE model_registration_revision SET provider_model_id='A-changed' WHERE id=:id", selection['model'].id),
                    }[mutation]
                    revocation = asyncio.create_task(f.db(statement, {'id': resource}))
                    async with asyncio.timeout(.6):
                        while (await f.db('''SELECT count(*) FROM pg_stat_activity WHERE datname=current_database()
                                              AND cardinality(pg_blocking_pids(pid))>0'''))[0][0] < 2:
                            await asyncio.sleep(.01)
            if expires:
                row = await sender.event('result')
                await sender.stop()
                assert row.code == 'queue-expired' and row.attempt_id is None and not f.provider.sends
            else:
                await sender.event('parked')
                await revocation
                assert not f.provider.sends  # grant won but HTTP is deliberately parked
                sender.resume.set()
                await _verified(sender, f, await f.provider.observe('proxy', 'A-lock'))
                await f.execute(stale, 'endpoint-trust-revoked' if mutation == 'trust' else 'binding-changed')
                assert f.provider.sends == [('proxy', 'A-lock')]
            assert not await f.db('SELECT * FROM model_gateway_reservation')
    asyncio.run(run())
