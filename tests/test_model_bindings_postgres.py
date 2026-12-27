"""S04.3 synthetic configuration assertions against real PostgreSQL and HTTP authority."""

import asyncio
import json
import shutil
import uuid
from contextlib import contextmanager
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from backend.app import migrate
from backend.app.identity.service import Lifetimes
from backend.app.identity.transport import BrowserPolicy
from backend.app.main import create_app
from backend.app.schema import migration_config
from test_account_entry_postgres import ordinary, sign_in
from test_identity_postgres import COOKIE, HEADERS, ORIGIN, PREFIX, client, initialized, pytestmark, rig, sql, target
from test_identity_postgres import post as identity_post
from test_model_capacity_pools_postgres import create as create_pool, save as save_pool
from test_model_endpoints_postgres import save as save_endpoint

URL = '/admin/model-services/config/'
MODEL = {'name': 'Synthetic chat', 'provider_model_id': 'Proxy/Chat-Exact:Q4', 'model_revision': 'rev-2026.1'}
CHAT = ('chat', 'openai-compatible-chat-completions', 'chat/completions',
        {'max_output_tokens': 1024, 'context_tokens': 8192, 'vision': True, 'tool_calls': True})
DENSE = ('dense_embedding', 'openai-compatible-embeddings', 'embeddings', {'send_dimensions': True, 'space': {
    'dimension': 512, 'metric': 'cosine', 'preprocessing': 'plain@1', 'normalization': 'unit',
    'query_prefix': 'query: ', 'document_prefix': 'document: ',
}})
SPARSE = ('learned_sparse_embedding', 'tei-embed-sparse', 'embed_sparse', {'encoding': 'vocabulary/weights@2',
    'preprocessing': 'plain@1', 'vocabulary_size': 30000, 'query_prompt': 'Query', 'document_prompt': 'Document'})
RERANK = ('rerank', 'cohere-v2-rerank', 'rerank', {'top_n': 5, 'max_tokens_per_doc': 512})


async def post(browser, csrf, path, values, **kwargs):
    return await identity_post(browser, URL + path, values, csrf=csrf, **kwargs)


async def create(browser, csrf, path, values):
    response = await post(browser, csrf, path, values)
    assert response.status_code == 201, response.json()
    return response.json()['id']


async def items(browser, csrf, path, **filters):
    response = await post(browser, csrf, path + '/list', {'after_id': '', **filters})
    assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
    assert all(field not in response.text for field in ('"secret"', '"credential_version"', '"ciphertext"'))
    return response.json()['items']


def binding(endpoint, pool="", contract=CHAT, **changes):
    operation, adapter_id, path, settings = contract
    return {'endpoint_id': endpoint, 'pool_id': pool, 'operation': operation, 'adapter_id': adapter_id,
            'adapter_version': 1, 'path': path, 'settings': settings, 'model_version': '1', **changes}


def registration(endpoint, pool='', contract=CHAT, **changes):
    fields = binding(endpoint, pool, contract)
    del fields['model_version']
    return {**MODEL, **fields, **changes}


async def endpoint(browser, csrf, **changes):
    response = await save_endpoint(browser, csrf, base_url='http://proxy.invalid/tenant/api/v1', **changes)
    assert response.status_code == 201
    return response.json()['id']


@contextmanager
def forbid_provider_io():
    with patch('socket.getaddrinfo', side_effect=AssertionError('unexpected DNS')), \
         patch('httpx.AsyncHTTPTransport.handle_async_request', side_effect=AssertionError('unexpected provider send')):
        yield


def test_configuration_capacity_topology_and_operation_contracts(target):
    async def run():
        async with rig(target) as (service, browser, _):
            await initialized(service, browser)
            actor, csrf = await sign_in(browser)
            with forbid_provider_io():
                route_pool = str(await create_pool(browser, csrf, name='Proxy request budget', enabled=True))
                pool_a = str(await create_pool(browser, csrf, name='Resource A pool', enabled=True, concurrency_cap=2))
                pool_b = str(await create_pool(browser, csrf, name='Resource B pool', enabled=True, concurrency_cap=1))
                proxy = await endpoint(browser, csrf, pool_id=route_pool, concurrency_cap=7)
                alternate = await endpoint(browser, csrf, name='Alternate synthetic route', pool_id=pool_b)
                ma = await create(browser, csrf, 'register', registration(proxy, pool_a))
                mb = await create(browser, csrf, 'register', registration(proxy, pool_b, name='Synthetic B', provider_model_id='Proxy/B'))
                alias = await create(browser, csrf, 'register', registration(proxy, pool_a, name='Alias of A', provider_model_id='Proxy/Alias'))
                inherited = await create(browser, csrf, 'register', registration(proxy, name='Inherited', model_revision=None))
                for kind in (DENSE, RERANK):
                    await create(browser, csrf, f'models/{ma}/bindings', binding(proxy, pool_a, kind))
                await create(browser, csrf, f'models/{mb}/bindings', binding(alternate, pool_b, SPARSE))
                await create(browser, csrf, f'models/{alias}/bindings', binding(alternate, pool_a))
                catalog = (await post(browser, csrf, 'adapters/list', {'after_id': ''})).json()['adapters']
                assert {m['operation'] for m in catalog} == {'chat', 'dense_embedding', 'learned_sparse_embedding', 'rerank'}
                assert (await post(browser, csrf, 'deployments/list', {'after_id': ''})).status_code == 404
                stored, = await items(browser, csrf, 'models', scope=ma)
                assert stored['id'] == ma and stored['provider_model_id'] == 'Proxy/Chat-Exact:Q4' and stored['has_embeddings']
                assert stored['operations'] == ['chat', 'dense_embedding', 'rerank']
                unembedded, = await items(browser, csrf, 'models', scope=alias)
                assert unembedded['operations'] == ['chat'] and not unembedded['has_embeddings']
                rows_a, rows_b, rows_alias = [await items(browser, csrf, f'models/{model}/bindings') for model in (ma, mb, alias)]
                for rows, pool, cap in ((rows_a, pool_a, 2), (rows_b, pool_b, 1), (rows_alias, pool_a, 2)):
                    assert all((row['pool']['id'], row['state']) == (pool, 'configured') for row in rows)
                    assert await sql(service, 'SELECT concurrency_cap FROM model_capacity_pool WHERE id=:pool', {'pool': pool}) == [(cap,)]
                assert {r['endpoint']['id'] for r in rows_alias} == {proxy, alternate}
                assert {r['endpoint']['pool']['id'] for r in rows_a} == {route_pool}
                chat_b = next(r for r in rows_b if r['operation'] == 'chat')
                assert chat_b['endpoint']['id'] == proxy and chat_b['endpoint']['concurrency_cap'] == 7
                sparse_b = next(r for r in rows_b if r['operation'] == 'learned_sparse_embedding')
                assert sparse_b['endpoint']['pool']['id'] == sparse_b['pool']['id'] == pool_b
                default, = await items(browser, csrf, f'models/{inherited}/bindings')
                assert default['pool'] is None and default['endpoint']['pool']['id'] == route_pool
                for contract in (CHAT, DENSE, SPARSE, RERANK):
                    row = next(r for r in rows_a + rows_b if r['operation'] == contract[0])
                    assert (row['adapter_id'], row['path'], row['settings']) == contract[1:]
                for table, count in (('model_registration', 4), ('model_binding', 8)):
                    assert await sql(service, f'SELECT count(*) FROM {table}_revision WHERE actor_id=:actor AND occurred_at IS NOT NULL', {'actor': actor}) == [(count,)]
    asyncio.run(run())


def test_authorization_and_invalid_or_disabled_references(target):
    async def run():
        async with rig(target) as (service, browser, app), client(app, '192.0.2.12') as guest:
            await initialized(service, browser)
            _, csrf = await sign_in(browser)
            _, other_csrf = await ordinary(app.state.identity.entry, browser, csrf, guest)
            valid_endpoint = await endpoint(browser, csrf)
            keyed = await endpoint(browser, csrf, auth='anthropic_key')
            invalid_pool = str(await create_pool(browser, csrf, name='Disabled pool', enabled=False))
            route_pool = str(await create_pool(browser, csrf, name='Current route pool', enabled=True))
            pooled = await endpoint(browser, csrf, pool_id=route_pool)
            extra = str(await create_pool(browser, csrf, name='Optional pool', enabled=True))
            m = await create(browser, csrf, 'register', registration(valid_endpoint, extra))
            draft = binding(valid_endpoint, extra)
            path = f'models/{m}/bindings'
            bid = (await items(browser, csrf, path))[0]['id']
            for name in ('models', 'adapters', path):
                assert (await post(guest, other_csrf, name + '/list', {'after_id': ''})).status_code == 403
            for name, value in (('register', registration(valid_endpoint)), (path, draft),
                                (f'{path}/{bid}', {**draft, 'version': '1'})):
                assert (await post(guest, other_csrf, name, value)).status_code == 403
                assert (await post(browser, other_csrf, name, value)).status_code == 403
                assert (await post(browser, csrf, name, value, headers={**HEADERS, 'Origin': 'http://other.invalid'})).status_code == 403
            for values in ({'provider_model_id': ' Proxy/Chat'}, {'model_revision': ''}, {'provider_model_id': 'x\u202e'}):
                assert (await post(browser, csrf, 'register', registration(valid_endpoint, **values))).status_code == 400
            assert (await save_pool(browser, csrf, pool=route_pool, enabled=False)).status_code == 204
            for changes, expected in (
                ({'endpoint_id': 'bad'}, 400), ({'pool_id': 'bad'}, 400), ({'pool_id': str(uuid.uuid4())}, 409),
                ({'pool_id': invalid_pool}, 409), ({'endpoint_id': str(uuid.uuid4())}, 409),
                ({'endpoint_id': pooled}, 409), ({'endpoint_id': keyed}, 409), ({'adapter_version': 2}, 409),
                ({'adapter_version': True}, 400), ({'adapter_id': 'not-installed'}, 409), ({'operation': 'rerank'}, 409),
                ({'path': '/chat/completions'}, 409), ({'path': '../chat/completions'}, 409), ({'path': 'v1/chat/completions'}, 409),
                ({'settings': {'max_output_tokens': True}}, 400), ({'settings': {'max_output_tokens': 64, 'context_tokens': 32}}, 400),
                ({'settings': {'max_output_tokens': 64, 'secret': 'synthetic-only'}}, 400),
            ):
                assert (await post(browser, csrf, 'register', registration(valid_endpoint, **changes))).status_code == expected
            assert await sql(service, 'SELECT count(*) FROM model_registration') == [(1,)]
            unknown = await create(browser, csrf, 'register', registration(valid_endpoint, contract=DENSE, model_revision=None))
            row, = await items(browser, csrf, f'models/{unknown}/bindings')
            assert row['state'] == 'embedding-version-unknown' and 'model_revision' not in row['settings']['space']
            assert (await post(browser, csrf, f'models/{unknown}', {**MODEL, 'version': '1'})).status_code == 204
            assert (await items(browser, csrf, f'models/{unknown}/bindings'))[0]['state'] == 'configured'
            for contract, invalid in ((DENSE, {'preprocessing': '   '}), (DENSE, {'preprocessing': 'name\u202e'}),
                                      (DENSE, {'query_prefix': 'null\0suffix'}), (DENSE, {'document_prefix': '\ud800'}),
                                      (SPARSE, {'encoding': '\0'}), (SPARSE, {'preprocessing': ' id '})):
                settings = contract[3]
                desired = ({**settings, 'space': {**settings['space'], **invalid}} if contract is DENSE else {**settings, **invalid})
                # json= in HTTPX cannot encode a lone surrogate; send ASCII JSON so the request reaches the API.
                response = await browser.post(PREFIX + URL + path,
                    content=json.dumps(binding(valid_endpoint, extra, contract, settings=desired), ensure_ascii=True),
                    headers={**HEADERS, 'Content-Type': 'application/json', 'X-KSRAG-CSRF': csrf})
                assert response.status_code == 400
            assert (await save_endpoint(browser, csrf, valid_endpoint, auth='bearer')).status_code == 204
            current, = await items(browser, csrf, path)
            assert current['state'] == 'configured' and current['endpoint']['auth'] == 'bearer' and current['version'] == '1'
            assert (await post(browser, csrf, f'models/{unknown}/bindings/{bid}', {**draft, 'version': '1'})).status_code == 404
            assert (await post(browser, csrf, f'{path}/{bid}', {**draft, 'version': '1'})).status_code == 204
            assert (await save_endpoint(browser, csrf, valid_endpoint, version='2', auth='anthropic_key')).status_code == 204
            current, = await items(browser, csrf, path)
            assert current['state'] == 'incompatible' and current['version'] == '2'
            assert (await post(browser, csrf, f'{path}/{bid}', {**draft, 'version': '2'})).json()['status'] == 'binding-incompatible'
            assert (await save_pool(browser, csrf, pool=extra, enabled=False)).status_code == 204
            current, = await items(browser, csrf, path)
            assert current['state'] == 'reference-unavailable' and current['pool']['id'] == extra
            assert await sql(service, 'SELECT count(*) FROM model_binding_revision') == [(3,)]
    asyncio.run(run())


def test_expected_versions_concurrency_and_transactional_rollback(target):
    async def run():
        async with rig(target) as (service, browser, _):
            await initialized(service, browser)
            actor, csrf = await sign_in(browser)
            e = await endpoint(browser, csrf)
            m = await create(browser, csrf, 'register', registration(e, contract=DENSE))
            path = f'models/{m}/bindings'
            saved = binding(e, contract=DENSE)
            bid = (await items(browser, csrf, path))[0]['id']
            for resource, values in ((f'{path}/{bid}', saved), (f'models/{m}', MODEL)):
                first, second = await asyncio.gather(*(post(browser, csrf, resource, {**values, 'version': '1'}) for _ in range(2)))
                assert sorted([first.status_code, second.status_code]) == [204, 409]
                assert (second if second.status_code == 409 else first).json()['status'] == 'model-config-changed'
            assert (await post(browser, csrf, path, saved)).json()['status'] == 'model-config-changed'
            await sql(service, """ALTER TABLE model_binding_revision ADD CONSTRAINT synthetic_fail_audit
                CHECK (version < 3 AND operation <> 'chat')""")
            for resource, draft in ((f'{path}/{bid}', {**saved, 'model_version': '2', 'version': '2'}),
                                    ('register', registration(e))):
                try:
                    response = await post(browser, csrf, resource, draft)
                except DBAPIError:
                    pass
                else:
                    assert response.status_code == 503
            for table in ('model_binding', 'model_registration'):
                assert await sql(service, f'SELECT version FROM {table}') == [(2,)]
                assert await sql(service, f'SELECT version, actor_id FROM {table}_revision ORDER BY version') == [(1, actor), (2, actor)]
    asyncio.run(run())


def test_forward_upgrade_and_restart_preserves_audit_and_requires_capacity_review(target, tmp_path):
    async def run():
        prior = migration_config()
        copied = tmp_path / 'prior'
        shutil.copytree('backend/migrations', copied, ignore=shutil.ignore_patterns('011_*', '012_*', '013_*', '014_*', '015_*', '016_*', '017_*', '018_*', '019_*', '020_*', '021_*', '__pycache__'))
        prior.set_main_option('script_location', str(copied))
        await migrate.upgrade(target[0], prior)
        def app_for(config):
            return create_app(settings_loader=lambda: target[0], config_loader=lambda: config,
                identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), target[1], Lifetimes()))
        app = app_for(prior)
        async with app.router.lifespan_context(app), client(app) as browser:
            service = app.state.identity.service
            await initialized(service, browser)
            actor, csrf = await sign_in(browser)
            cookie = browser.cookies[COOKIE]
            e = await endpoint(browser, csrf)
            m, d, b = [uuid.uuid4() for _ in range(3)]
            params = {'m': m, 'd': d, 'b': b, 'e': e, 'actor': actor,
                      'settings': json.dumps({'max_output_tokens': 64, 'vision': False, 'tool_calls': False}),
                      'legacy': json.dumps({'operations': [{'adapter': CHAT[1], 'vision': True}]})}
            async with service.engine.begin() as conn:
                for table, command in (('model_registration', ':m, 1'), ('model_deployment', ':d, 1'), ('model_binding', ':b, 1, :m')):
                    await conn.execute(text(f'INSERT INTO {table} VALUES ({command})'), params)
                await conn.execute(text("""INSERT INTO model_registration_revision (id, version, actor_id, name, provider_model_id)
                    VALUES (:m, 1, :actor, 'Old model', 'Exact/Old')"""), params)
                await conn.execute(text("""INSERT INTO model_deployment_revision (id, version, actor_id, name, concurrency_cap, enabled)
                    VALUES (:d, 1, :actor, 'Old capacity', 2, true)"""), params)
                await conn.execute(text("""INSERT INTO model_binding_revision
                    (id, version, actor_id, endpoint_id, deployment_id, operation, adapter_id, adapter_version, path, settings)
                    VALUES (:b, 1, :actor, :e, :d, 'chat', 'openai-compatible-chat-completions', 1, 'chat/completions',
                    CAST(:settings AS jsonb))"""), params)
                await conn.execute(text('UPDATE model_endpoint_revision SET config=config || CAST(:legacy AS jsonb)'), params)
        await migrate.upgrade(target[0], migration_config())
        path = f'models/{m}/bindings'
        for step in (1, 2):
            app = app_for(migration_config())
            async with app.router.lifespan_context(app), client(app) as browser:
                browser.cookies.set(COOKIE, cookie, domain='127.0.0.1')
                row, = await items(browser, csrf, path)
                assert row['id'] == str(b) and row['endpoint']['id'] == e and row['pool'] is None
                assert row['endpoint']['base_url'] == 'http://proxy.invalid/tenant/api/v1' and row['settings']['vision'] is False
                service = app.state.identity.service
                if step == 1:
                    assert row['state'] == 'capacity-review' and row['version'] == '1'
                    assert (await post(browser, csrf, f'{path}/{b}', {**binding(e, settings={'max_output_tokens': 64}), 'version': '1'})).status_code == 204
                else:
                    assert row['state'] == 'configured' and row['version'] == '2'
                    assert await sql(service, 'SELECT version, legacy_deployment_id, actor_id FROM model_binding_revision ORDER BY version') == [(1, d, actor), (2, None, actor)]
                    assert await sql(service, 'SELECT id, concurrency_cap FROM model_deployment_revision') == [(d, 2)]
    asyncio.run(run())
