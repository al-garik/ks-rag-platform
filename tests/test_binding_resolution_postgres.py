"""S04.4 committed PostgreSQL resolution, without any provider or preview I/O."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from backend.app import migrate
from backend.app.identity.crypto import digest
from backend.app.model_adapters.operations import Operation
from backend.app.model_registry.resolution import AdminCandidate, BindingPin, BindingResolver, Rejection, ResolutionRejected, RevisionRef
from backend.app.schema import migration_config
from test_account_entry_postgres import ordinary, sign_in
from test_identity_postgres import COOKIE, PREFIX, client, initialized, ORIGIN, pytestmark, rig, sql, target
from test_model_bindings_postgres import (DENSE, MODEL, RERANK, SPARSE, create, endpoint, forbid_provider_io,
                                          items, post, registration)
from test_model_capacity_pools_postgres import create as create_pool, save as save_pool
from test_model_endpoints_postgres import SENTINEL, keys, save as save_endpoint


async def registered(browser, csrf, e, pool='', **values):
    m = await create(browser, csrf, 'register', registration(e, str(pool), **values))
    row, = await items(browser, csrf, f'models/{m}/bindings')
    return UUID(m), UUID(row['id'])


def admin(browser, csrf, model, endpoint_id, *, version=1, model_version=1, endpoint_version=1):
    return AdminCandidate(version, RevisionRef(id=UUID(str(model)), version=model_version),
                          RevisionRef(id=UUID(str(endpoint_id)), version=endpoint_version),
                          digest(browser.cookies[COOKIE], 'session'), csrf)


async def reject(resolver, bid, expected, *, operation=Operation.CHAT, **options):
    with pytest.raises(ResolutionRejected) as caught:
        await resolver.resolve(bid, operation, **options)
    assert caught.value.reason is expected
    assert str(caught.value) == expected.value


VERIFY = '''INSERT INTO model_operation_verification
    (binding_id, binding_version, model_id, model_version, endpoint_id, endpoint_version)
    SELECT b.id, b.version, m.id, m.version, e.id, e.version
    FROM model_binding b JOIN model_binding_revision r USING (id, version)
    JOIN model_registration m ON m.id=b.model_id JOIN model_endpoint e ON e.id=r.endpoint_id
    WHERE b.id=:b'''


def test_contracts_and_shared_alias_capacity(target):
    async def run():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            _, csrf = await sign_in(browser)
            resolver = BindingResolver(app.state.identity.entry)
            with forbid_provider_io():
                route = await create_pool(browser, csrf, name='Synthetic route', enabled=True)
                pool_a = await create_pool(browser, csrf, name='Synthetic A', enabled=True)
                pool_b = await create_pool(browser, csrf, name='Synthetic B', enabled=True)
                proxy = await endpoint(browser, csrf, pool_id=str(route))
                # Identical base URL deliberately does not imply shared endpoint capacity.
                alias_route = await endpoint(browser, csrf, pool_id=str(pool_a), name='Synthetic alias route')
                mid, a = await registered(browser, csrf, proxy, pool_a)
                mb, b = await registered(browser, csrf, proxy, pool_b)
                mx, alias = await registered(browser, csrf, alias_route, pool_a, provider_model_id='Alias/Exact')
                md, dense = await registered(browser, csrf, proxy, contract=DENSE)
                ms, sparse = await registered(browser, csrf, proxy, contract=SPARSE)
                mr, rerank = await registered(browser, csrf, proxy, contract=RERANK)
                pa, pb, px = [await resolver.resolve(bid, Operation.CHAT, candidate=admin(browser, csrf, mid, eid))
                              for mid, bid, eid in ((mid, a, proxy), (mb, b, proxy), (mx, alias, alias_route))]
                candidate = admin(browser, csrf, mid, proxy)
                assert pa.binding.id == a and pa.model.id == mid and pa.binding.version == pa.model.version == 1
                assert pa.provider_model_id == 'Proxy/Chat-Exact:Q4' and pa.connection.base_url.endswith('/tenant/api/v1')
                assert (pa.adapter.version, pa.adapter.path, pa.credential) == (1, 'chat/completions', None)
                assert pa.endpoint.id == pb.endpoint.id == UUID(proxy) and px.endpoint.id == UUID(alias_route) != pa.endpoint.id
                assert pa.connection.base_url == px.connection.base_url
                assert (pa.pool_ids, pb.pool_ids, px.pool_ids) == ((route, pool_a), (route, pool_b), (pool_a,))
                assert px.provider_model_id == 'Alias/Exact'
                for op, bid, model in ((Operation.DENSE, dense, md), (Operation.SPARSE, sparse, ms), (Operation.RERANK, rerank, mr)):
                    pin = await resolver.resolve(bid, op, candidate=admin(browser, csrf, model, proxy))
                    assert pin.operation is op and pin.pool_ids == (route,) and pin.endpoint.id == pa.endpoint.id
                    assert BindingPin.model_validate_json(pin.model_dump_json()) == pin
                    if op == Operation.DENSE:
                        assert pin.settings.space.model_revision == 'rev-2026.1'
                        assert pin.settings.space.query_prefix == 'query: ' and pin.settings.space.dimension == 512
                        assert pin.settings.space.metric == 'cosine' and pin.settings.send_dimensions is True
                    elif op == Operation.SPARSE:
                        assert pin.settings.model_revision == 'rev-2026.1'
                        assert pin.settings.encoding == 'vocabulary/weights@2' and pin.settings.document_prompt == 'Document'
                    else:
                        assert pin.settings.top_n == 5
                narrow = await resolver.resolve(a, Operation.CHAT, candidate=candidate, overrides={'max_output_tokens': 12})
                assert pa.settings.max_output_tokens == 1024 and narrow.settings.max_output_tokens == 12
                assert pa.model == narrow.model and pa.endpoint == narrow.endpoint and pa.pool_ids == narrow.pool_ids
                smaller = await resolver.resolve(rerank, Operation.RERANK, candidate=admin(browser, csrf, mr, proxy), overrides={'top_n': 2})
                assert smaller.settings.top_n == 2 and smaller.settings.max_tokens_per_doc == 512
                for override in ({'max_output_tokens': True}, {'max_output_tokens': '12'}, {'max_output_tokens': 1025},
                                 {'max_output_tokens': 0}, {'credential': 'synthetic'}, {'tool_calls': False},
                                 {'max_output_tokens': 12, 'path': 'other'}, ['max_output_tokens']):
                    await reject(resolver, a, Rejection.INVALID_OVERRIDE, candidate=candidate, overrides=override)
                await reject(resolver, dense, Rejection.INVALID_OVERRIDE, operation=Operation.DENSE,
                             candidate=admin(browser, csrf, md, proxy), overrides={'space': {'dimension': 10}})
                with pytest.raises(ValueError):
                    narrow.settings.max_output_tokens = 13
    asyncio.run(run())


def test_current_state_denials_and_exact_evidence(target):
    async def run():
        async with rig(target) as (service, browser, app), client(app, '192.0.2.12') as guest:
            await initialized(service, browser)
            actor, csrf = await sign_in(browser)
            _, guest_csrf = await ordinary(app.state.identity.entry, browser, csrf, guest)
            resolver = BindingResolver(app.state.identity.entry)
            route = await create_pool(browser, csrf, name='Route', enabled=True)
            pool = await create_pool(browser, csrf, name='Binding', enabled=True)
            ep = await endpoint(browser, csrf, pool_id=str(route))
            mid, bid = await registered(browser, csrf, ep, pool)
            mu, unknown = await registered(browser, csrf, ep, contract=DENSE, model_revision=None)
            keyed = await endpoint(browser, csrf, auth='bearer')
            mk, no_key = await registered(browser, csrf, keyed)
            candidate = admin(browser, csrf, mid, ep)
            with forbid_provider_io():
                await reject(resolver, bid, Rejection.DISABLED)
                await reject(resolver, bid, Rejection.FORBIDDEN, candidate=admin(guest, guest_csrf, mid, ep))
                await reject(resolver, bid, Rejection.FORBIDDEN, candidate=admin(browser, guest_csrf, mid, ep))
                await reject(resolver, bid, Rejection.CHANGED, candidate=admin(browser, csrf, mid, ep, version=2))
                await reject(resolver, uuid4(), Rejection.MISSING, candidate=candidate)
                await reject(resolver, bid, Rejection.OPERATION_MISMATCH, operation=Operation.DENSE, candidate=candidate)
                await reject(resolver, unknown, Rejection.EMBEDDING_VERSION_UNKNOWN, operation=Operation.DENSE, candidate=admin(browser, csrf, mu, ep))
                await reject(resolver, no_key, Rejection.CREDENTIAL_UNAVAILABLE, candidate=admin(browser, csrf, mk, keyed))
                for field, table, identity, reason in (
                    ('hard_blocked', 'model_binding', bid, Rejection.HARD_BLOCKED),
                    ('trust_revoked', 'model_endpoint', ep, Rejection.TRUST_REVOKED),
                    ('quarantined', 'model_endpoint', ep, Rejection.QUARANTINED),
                ):
                    await sql(service, f'UPDATE {table} SET {field}=true WHERE id=:id', {'id': identity})
                    for mode in (None, candidate):
                        await reject(resolver, bid, reason, candidate=mode)
                    await sql(service, f'UPDATE {table} SET {field}=false WHERE id=:id', {'id': identity})
                for limit in (route, pool):
                    response = await save_pool(browser, csrf, pool=limit, enabled=False)
                    assert response.status_code == 204
                    for mode in (None, candidate):
                        await reject(resolver, bid, Rejection.POOL_DISABLED, candidate=mode)
                    assert (await save_pool(browser, csrf, pool=limit, version='2', enabled=True)).status_code == 204
                await sql(service, 'UPDATE model_binding SET enabled=true WHERE id=:b', {'b': bid})
                await reject(resolver, bid, Rejection.UNVERIFIED)
                await reject(resolver, bid, Rejection.ALREADY_ENABLED, candidate=candidate)
                await sql(service, VERIFY, {'b': bid})
                pin = await resolver.resolve(bid, Operation.CHAT)
                assert pin.model.id == mid
                assert (await save_endpoint(browser, csrf, ep, pool_id=str(route), concurrency_cap=10)).status_code == 204
                await reject(resolver, bid, Rejection.DISABLED)
                assert (await resolver.resolve(bid, Operation.CHAT, candidate=admin(browser, csrf, mid, ep, endpoint_version=2))).endpoint.version == 2
                await reject(resolver, bid, Rejection.CHANGED, candidate=candidate)
                r = await post(browser, csrf, f'models/{mid}', {**MODEL, 'provider_model_id': 'Edited/Exact', 'version': '1'})
                assert r.status_code == 204
                await reject(resolver, bid, Rejection.CHANGED, candidate=admin(browser, csrf, mid, ep, endpoint_version=2))
                # Endpoint edit rechecks auth at resolution, not just at original save.
                assert (await save_endpoint(browser, csrf, ep, version='2', auth='anthropic_key')).status_code == 204
                await reject(resolver, bid, Rejection.INCOMPATIBLE, candidate=admin(browser, csrf, mid, ep, model_version=2, endpoint_version=3))
                assert (await save_endpoint(browser, csrf, ep, version='3')).status_code == 204
                candidate = admin(browser, csrf, mid, ep, model_version=2, endpoint_version=4)
                for field, value in (('path', '/chat/completions'), ('adapter_version', 999)):
                    prior = (await sql(service, f'SELECT {field} FROM model_binding_revision WHERE id=:b', {'b': bid}))[0][0]
                    await sql(service, f'UPDATE model_binding_revision SET {field}=:v WHERE id=:b', {'b': bid, 'v': value})
                    await reject(resolver, bid, Rejection.INCOMPATIBLE, candidate=candidate)
                    await sql(service, f'UPDATE model_binding_revision SET {field}=:v WHERE id=:b', {'b': bid, 'v': prior})
                await sql(service, "UPDATE model_binding_revision SET settings=jsonb_set(settings, '{max_output_tokens}', 'true') "
                                   "WHERE id=:b", {'b': bid})
                await reject(resolver, bid, Rejection.INVALID_SETTINGS, candidate=candidate)
                for field, malformed, original in (('queue_ms', 'true', '100'), ('retries', '1.5', '0')):
                    command = "UPDATE model_endpoint_revision SET config=jsonb_set(config, ARRAY[CAST(:field AS text)], CAST(:value AS jsonb)) " \
                              "WHERE endpoint_id=:e AND version=4"
                    await sql(service, command, {'e': ep, 'field': field, 'value': malformed})
                    await reject(resolver, bid, Rejection.INCOMPATIBLE, candidate=candidate)
                    await sql(service, command, {'e': ep, 'field': field, 'value': original})
                await sql(service, "UPDATE model_endpoint_revision SET config=jsonb_set(config, '{base_url}', '\"http://proxy.invalid/../v1\"') "
                                   "WHERE endpoint_id=:e AND version=4", {'e': ep})
                await reject(resolver, bid, Rejection.INCOMPATIBLE, candidate=candidate)
                deployment = uuid4()
                async with service.engine.begin() as writer:
                    await writer.execute(text('INSERT INTO model_deployment (id,version) VALUES (:d,1)'), {'d': deployment})
                    await writer.execute(text('''INSERT INTO model_deployment_revision (id,version,actor_id,name,concurrency_cap,enabled)
                        VALUES (:d,1,:actor,'Retired test capacity',1,true)'''), {'d': deployment, 'actor': actor})
                    await writer.execute(text('UPDATE model_binding_revision SET pool_id=NULL, legacy_deployment_id=:d WHERE id=:b'),
                                         {'d': deployment, 'b': bid})
                await reject(resolver, bid, Rejection.CAPACITY_REVIEW, candidate=candidate)
                await sql(service, 'DELETE FROM identity_session WHERE digest=:d', {'d': candidate.session_digest})
                await reject(resolver, bid, Rejection.FORBIDDEN, candidate=candidate)
    asyncio.run(run())


def test_concurrent_commits_and_rollback_produce_whole_pins(target):
    async def run():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            actor, csrf = await sign_in(browser)
            pool = await create_pool(browser, csrf, enabled=True)
            ep = await endpoint(browser, csrf, pool_id=str(pool))
            mid, bid = await registered(browser, csrf, ep, pool)
            params = {'e': UUID(ep), 'm': mid, 'b': bid, 'actor': actor, 'p': pool}
            resolver = BindingResolver(app.state.identity.entry)
            await sql(service, 'UPDATE model_binding SET enabled=true WHERE id=:b', params)
            await sql(service, VERIFY, params)
            with forbid_provider_io():
                before = await resolver.resolve(bid, Operation.CHAT)
                for commit in (False, True):
                    # While this independent writer holds three changed heads and new
                    # evidence, a bounded reader must see only the whole committed old tuple.
                    async with service.engine.connect() as writer:
                        transaction = await writer.begin()
                        for statement in (
                            '''INSERT INTO model_endpoint_revision (endpoint_id,version,actor_id,config,concurrency_cap,credential_action)
                            SELECT endpoint_id,2,:actor,jsonb_set(config,'{base_url}','"http://proxy.invalid/new/v1"'), 20,'unchanged'
                            FROM model_endpoint_revision WHERE endpoint_id=:e AND version=1''',
                            '''INSERT INTO model_registration_revision (id,version,actor_id,name,provider_model_id)
                            VALUES (:m,2,:actor,'New model','Exactly/New')''',
                            '''INSERT INTO model_binding_revision (id,version,actor_id,endpoint_id,operation,adapter_id,adapter_version,path,settings)
                            SELECT id,2,:actor,endpoint_id,operation,adapter_id,adapter_version,path,
                                jsonb_set(settings,'{max_output_tokens}','64') FROM model_binding_revision WHERE id=:b AND version=1''',
                            'UPDATE model_endpoint SET version=2 WHERE id=:e',
                            'UPDATE model_registration SET version=2 WHERE id=:m',
                            'UPDATE model_binding SET version=2 WHERE id=:b',
                            'UPDATE model_capacity_pool SET enabled=false WHERE id=:p',
                        ):
                            await writer.execute(text(statement), params)
                        during = await asyncio.wait_for(resolver.resolve(bid, Operation.CHAT), timeout=2)
                        assert during == before
                        if commit:
                            await transaction.commit()
                        else:
                            await transaction.rollback()
                    if not commit:
                        assert await resolver.resolve(bid, Operation.CHAT) == before
                    else:
                        await reject(resolver, bid, Rejection.UNVERIFIED)
                        await sql(service, VERIFY, params)
                        after = await resolver.resolve(bid, Operation.CHAT)
                        assert (after.binding.version, after.model.version, after.endpoint.version) == (2, 2, 2)
                        assert after.pool_ids == () and before.pool_ids == (pool,)
                        assert after.endpoint.id == before.endpoint.id and after.binding.id == before.binding.id
                        assert after.connection.base_url == 'http://proxy.invalid/new/v1'
                        assert after.settings.max_output_tokens == 64 and after.provider_model_id == 'Exactly/New'
    asyncio.run(run())


def test_credential_replacement_revocation_and_process_restart(target, tmp_path, caplog):
    from backend.app.identity.service import Lifetimes
    from backend.app.identity.transport import BrowserPolicy
    from backend.app.main import create_app
    from scripts import dev

    async def run():
        await migrate.upgrade(target[0], migration_config())
        ring = keys(tmp_path)
        app = create_app(settings_loader=lambda: target[0], credential_loader=lambda: ring,
                         identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), target[1], Lifetimes()))
        second = 'synthetic-only-s044-replacement'
        async with app.router.lifespan_context(app), client(app) as browser:
            service = app.state.identity.service
            resolver = BindingResolver(app.state.identity.entry)
            await initialized(service, browser)
            _, csrf = await sign_in(browser)
            first = await save_endpoint(browser, csrf, auth='bearer', credential_action='replace', secret=SENTINEL)
            assert first.status_code == 201
            ep = first.json()['id']
            mid, bid = await registered(browser, csrf, ep)
            await sql(service, 'UPDATE model_binding SET enabled=true WHERE id=:b', {'b': bid})
            await sql(service, VERIFY, {'b': bid})
            with forbid_provider_io():
                original = await resolver.resolve(bid, Operation.CHAT)
                assert original.credential.identity == UUID(ep) and original.credential.version == 1
                first_pin = original.model_dump_json()
                r = await save_endpoint(browser, csrf, ep, auth='bearer', credential_action='replace', secret=second)
                assert r.status_code == 204
                await reject(resolver, bid, Rejection.DISABLED)
                await reject(resolver, bid, Rejection.CHANGED, candidate=admin(browser, csrf, mid, ep))
                await sql(service, VERIFY, {'b': bid})
                await reject(resolver, bid, Rejection.DISABLED)
                # Explicit activation is required even with new exact proof.
                await sql(service, 'UPDATE model_binding SET enabled=true WHERE id=:b', {'b': bid})
                replacement = await resolver.resolve(bid, Operation.CHAT)
                assert replacement.credential.identity == original.credential.identity
                assert replacement.endpoint.version == replacement.credential.version == 2
                assert original.model_dump_json() == first_pin
                assert await sql(service, 'SELECT version,state FROM model_endpoint_credential ORDER BY version') == [
                    (1, 'superseded'), (2, 'current')]
                # Out-of-band revocation must fail even while the head still references it;
                # do not fall back to the former credential or skip the state in candidate mode.
                await sql(service, "UPDATE model_endpoint_credential SET state='revoked' WHERE version=2")
                await reject(resolver, bid, Rejection.CREDENTIAL_UNAVAILABLE)
                await sql(service, 'UPDATE model_binding SET enabled=false WHERE id=:b', {'b': bid})
                await reject(resolver, bid, Rejection.CREDENTIAL_UNAVAILABLE, candidate=admin(browser, csrf, mid, ep, endpoint_version=2))
                await sql(service, "UPDATE model_endpoint_credential SET state='current' WHERE version=2")
                await sql(service, 'UPDATE model_binding SET enabled=true WHERE id=:b', {'b': bid})
                for item in (first.text, r.text, first_pin, replacement.model_dump_json(), repr(replacement), caplog.text):
                    assert SENTINEL not in item and second not in item and str(ring.active) not in item
                    assert not any(field in item for field in ('ciphertext', 'nonce', 'key_id'))
                return first_pin, replacement.model_dump_json()

    saved = asyncio.run(run())
    # A fresh OS process and pool. The worker receives only fixture DB selectors
    # and serialized pins via stdin, not an operator key, provider secret or session.
    result = subprocess.run([sys.executable, '-m', 'test_binding_resolution_postgres', str(target[1])],
                            env={**dev.postgres_environment(True, target[2], target[3]),
                                 'PYTHONPATH': os.pathsep.join(map(str, (dev.ROOT, Path(__file__).parent))),
                                 'KS_RAG_RUN_S012': '1'},
                            input='\n'.join(saved), text=True, capture_output=True, timeout=30, cwd=dev.ROOT)
    if result.returncode or result.stdout != 'resolver restart passed\n' or result.stderr:
        pytest.fail(f'isolated resolver restart failed (status {result.returncode})', pytrace=False)


async def restart(identity_path, historical, current):
    from backend.app.identity.service import Lifetimes
    from backend.app.identity.transport import BrowserPolicy
    from backend.app.main import create_app
    from backend.app.model_registry.custody import OperatorKeys

    if os.environ.get('RAG_TEST_MODE') != '1' or os.environ.get('KS_RAG_RUN_S012') != '1':
        raise RuntimeError('requires managed test slot')
    app = create_app(identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), identity_path, Lifetimes()),
                     credential_loader=lambda: OperatorKeys(None, {}))
    async with app.router.lifespan_context(app):
        service = app.state.identity.service
        with forbid_provider_io():
            recovered = await BindingResolver(app.state.identity.entry).resolve(current.binding.id, current.operation)
            assert recovered == current and recovered != historical
            assert historical.credential.version == historical.endpoint.version == 1
            assert historical.binding == recovered.binding and historical.model == recovered.model
            assert await sql(service, '''SELECT r.version, c.state FROM model_endpoint_revision r
                JOIN model_endpoint_credential c ON (c.endpoint_id,c.version)=(r.endpoint_id,r.credential_version)
                WHERE r.endpoint_id=:id AND r.version=:version''',
                {'id': historical.endpoint.id, 'version': historical.endpoint.version}) == [(1, 'superseded')]


if __name__ == '__main__':
    prior, latest = map(BindingPin.model_validate_json, sys.stdin.read().splitlines())
    asyncio.run(restart(Path(sys.argv[1]), prior, latest))
    print('resolver restart passed')


def test_incomplete_embedding_candidates_save_but_do_not_resolve(target):
    async def workflow():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            _, csrf = await sign_in(browser)
            resolver = BindingResolver(app.state.identity.entry)
            with forbid_provider_io():
                route = await endpoint(browser, csrf)
                for contract, settings, missing in (
                    (SPARSE, {}, ('encoding', 'preprocessing', 'vocabulary_size')),
                    (DENSE, {'space': {}}, ('dimension', 'preprocessing', 'metric', 'normalization')),
                ):
                    operation = Operation(contract[0])
                    model, bid = await registered(browser, csrf, route, contract=contract, settings=settings)
                    row, = await items(browser, csrf, f'models/{model}/bindings')
                    assert row['state'] == 'embedding-settings-incomplete'
                    space = row['settings'].get('space', row['settings'])
                    assert all(space[key] is None for key in missing)
                    await reject(resolver, bid, Rejection.INVALID_SETTINGS, operation=operation,
                                 candidate=admin(browser, csrf, model, route))
                    await reject(resolver, bid, Rejection.DISABLED, operation=operation)

    asyncio.run(workflow())
