"""S04.3 synthetic configuration assertions against real PostgreSQL and HTTP authority."""

import asyncio
import json
import shutil
import uuid
from contextlib import contextmanager
from unittest.mock import patch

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
DEPLOYMENT = {'name': 'Synthetic serving resource A', 'concurrency_cap': 2, 'enabled': True, 'pool_id': ''}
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


def binding(endpoint, deployment, contract=CHAT, **changes):
    operation, adapter_id, path, settings = contract
    return {'endpoint_id': endpoint, 'deployment_id': deployment, 'operation': operation, 'adapter_id': adapter_id,
            'adapter_version': 1, 'path': path, 'settings': settings, 'model_version': '1', **changes}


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
                pool_a = str(await create_pool(browser, csrf, name='Resource A pool', enabled=True))
                pool_b = str(await create_pool(browser, csrf, name='Resource B pool', enabled=True))
                proxy = await endpoint(browser, csrf, pool_id=route_pool, concurrency_cap=7)
                alternate = await endpoint(browser, csrf, name='Alternate synthetic route', pool_id=pool_b)
                a = await create(browser, csrf, 'deployments', {**DEPLOYMENT, 'pool_id': pool_a})
                b = await create(browser, csrf, 'deployments', {**DEPLOYMENT, 'concurrency_cap': 1, 'pool_id': pool_b})
                ma = await create(browser, csrf, 'models', MODEL)
                mb = await create(browser, csrf, 'models', {**MODEL, 'name': 'Synthetic B', 'provider_model_id': 'Proxy/B'})
                alias = await create(browser, csrf, 'models', {**MODEL, 'name': 'Alias of A', 'provider_model_id': 'Proxy/Alias'})
                for kind in (CHAT, DENSE, RERANK):
                    await create(browser, csrf, f'models/{ma}/bindings', binding(proxy, a, kind))
                await create(browser, csrf, f'models/{mb}/bindings', binding(proxy, b))
                await create(browser, csrf, f'models/{mb}/bindings', binding(alternate, b, SPARSE))
                await create(browser, csrf, f'models/{alias}/bindings', binding(proxy, a))
                await create(browser, csrf, f'models/{alias}/bindings', binding(alternate, a))
                catalog = (await post(browser, csrf, 'adapters/list', {'after_id': ''})).json()['adapters']
                assert {m['operation'] for m in catalog} == {'chat', 'dense_embedding', 'learned_sparse_embedding', 'rerank'}
                assert await items(browser, csrf, 'deployments', scope=a) == [next(d for d in await items(browser, csrf, 'deployments') if d['id'] == a)]
                registrations = {m['id']: m for m in await items(browser, csrf, 'models')}
                assert registrations[ma]['provider_model_id'] == 'Proxy/Chat-Exact:Q4'
                rows_a, rows_b, rows_alias = [await items(browser, csrf, f'models/{model}/bindings') for model in (ma, mb, alias)]
                for rows, did, cap, pool in ((rows_a, a, 2, pool_a), (rows_b, b, 1, pool_b), (rows_alias, a, 2, pool_a)):
                    assert all((row['deployment']['id'], row['deployment']['concurrency_cap'], row['deployment']['pool']['id'], row['state'])
                               == (did, cap, pool, 'configured') for row in rows)
                assert {r['endpoint']['id'] for r in rows_alias} == {proxy, alternate}
                assert {r['endpoint']['pool']['id'] for r in rows_a} == {route_pool}
                assert next(r for r in rows_b if r['operation'] == 'chat')['endpoint']['id'] == proxy
                assert next(r for r in rows_b if r['operation'] == 'learned_sparse_embedding')['endpoint']['pool']['id'] == pool_b
                for contract in (CHAT, DENSE, SPARSE, RERANK):
                    row = next(r for r in rows_a + rows_b if r['operation'] == contract[0])
                    assert (row['adapter_id'], row['path'], row['settings']) == contract[1:]
                for table, count in (('model_deployment', 2), ('model_registration', 3), ('model_binding', 7)):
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
            d = await create(browser, csrf, 'deployments', DEPLOYMENT)
            disabled = await create(browser, csrf, 'deployments', {**DEPLOYMENT, 'enabled': False})
            m = await create(browser, csrf, 'models', MODEL)
            unversioned = await create(browser, csrf, 'models', {**MODEL, 'model_revision': None})
            draft = binding(valid_endpoint, d)
            path = f'models/{m}/bindings'
            bid = await create(browser, csrf, path, draft)
            for name in ('models', 'deployments', 'adapters', path):
                assert (await post(guest, other_csrf, name + '/list', {'after_id': ''})).status_code == 403
            for name, value in (('models', MODEL), ('deployments', DEPLOYMENT), (path, draft),
                                (f'{path}/{bid}', {**draft, 'version': '1'})):
                assert (await post(guest, other_csrf, name, value)).status_code == 403
                assert (await post(browser, other_csrf, name, value)).status_code == 403
                assert (await post(browser, csrf, name, value, headers={**HEADERS, 'Origin': 'http://other.invalid'})).status_code == 403
            for values in ({'concurrency_cap': 0}, {'concurrency_cap': True}, {'pool_id': 'bad'}):
                assert (await post(browser, csrf, 'deployments', {**DEPLOYMENT, **values})).status_code == 400
            for pool in (invalid_pool, str(uuid.uuid4())):
                assert (await post(browser, csrf, 'deployments', {**DEPLOYMENT, 'pool_id': pool})).json()['status'] == 'deployment-pool-unavailable'
            for values in ({'provider_model_id': ' Proxy/Chat'}, {'model_revision': ''}, {'provider_model_id': 'x\u202e'}):
                assert (await post(browser, csrf, 'models', {**MODEL, **values})).status_code == 400
            assert (await save_pool(browser, csrf, pool=route_pool, enabled=False)).status_code == 204
            for changes, expected in (
                ({'endpoint_id': 'bad'}, 400), ({'deployment_id': str(uuid.uuid4())}, 409),
                ({'deployment_id': disabled}, 409), ({'endpoint_id': str(uuid.uuid4())}, 409),
                ({'endpoint_id': pooled}, 409), ({'endpoint_id': keyed}, 409), ({'adapter_version': 2}, 409),
                ({'adapter_version': True}, 400), ({'adapter_id': 'not-installed'}, 409), ({'operation': 'rerank'}, 409),
                ({'path': '/chat/completions'}, 409), ({'path': '../chat/completions'}, 409), ({'path': 'v1/chat/completions'}, 409),
                ({'settings': {'max_output_tokens': True}}, 400), ({'settings': {'max_output_tokens': 64, 'context_tokens': 32}}, 400),
                ({'settings': {'max_output_tokens': 64, 'secret': 'synthetic-only'}}, 400),
            ):
                assert (await post(browser, csrf, path, {**draft, **changes})).status_code == expected
            assert (await post(browser, csrf, f'models/{unversioned}/bindings', binding(valid_endpoint, d, DENSE))).json()['status'] == 'model-revision-required'
            for contract, invalid in ((DENSE, {'preprocessing': '   '}), (DENSE, {'preprocessing': 'name\u202e'}),
                                      (DENSE, {'query_prefix': 'null\0suffix'}), (DENSE, {'document_prefix': '\ud800'}),
                                      (SPARSE, {'encoding': '\0'}), (SPARSE, {'preprocessing': ' id '})):
                settings = contract[3]
                desired = ({**settings, 'space': {**settings['space'], **invalid}} if contract is DENSE else {**settings, **invalid})
                # json= in HTTPX cannot encode a lone surrogate; send ASCII JSON so the request reaches the API.
                response = await browser.post(PREFIX + URL + path,
                    content=json.dumps(binding(valid_endpoint, d, contract, settings=desired), ensure_ascii=True),
                    headers={**HEADERS, 'Content-Type': 'application/json', 'X-KSRAG-CSRF': csrf})
                assert response.status_code == 400
            assert (await save_endpoint(browser, csrf, valid_endpoint, auth='bearer')).status_code == 204
            current, = await items(browser, csrf, path)
            assert current['state'] == 'configured' and current['endpoint']['auth'] == 'bearer' and current['version'] == '1'
            assert (await post(browser, csrf, f'models/{unversioned}/bindings/{bid}', {**draft, 'version': '1'})).status_code == 404
            assert (await save_endpoint(browser, csrf, valid_endpoint, version='2', auth='anthropic_key')).status_code == 204
            current, = await items(browser, csrf, path)
            assert current['state'] == 'incompatible' and current['version'] == '1'
            assert (await post(browser, csrf, f'deployments/{d}', {**DEPLOYMENT, 'enabled': False, 'version': '1'})).status_code == 204
            current, = await items(browser, csrf, path)
            assert current['state'] == 'reference-unavailable' and current['deployment']['id'] == d
            assert await sql(service, 'SELECT count(*) FROM model_binding_revision') == [(1,)]
    asyncio.run(run())


def test_expected_versions_concurrency_and_transactional_rollback(target):
    async def run():
        async with rig(target) as (service, browser, _):
            await initialized(service, browser)
            actor, csrf = await sign_in(browser)
            e = await endpoint(browser, csrf)
            d = await create(browser, csrf, 'deployments', DEPLOYMENT)
            m = await create(browser, csrf, 'models', MODEL)
            path = f'models/{m}/bindings'
            saved = binding(e, d, DENSE)
            bid = await create(browser, csrf, path, saved)
            for resource, values in ((f'deployments/{d}', DEPLOYMENT), (f'{path}/{bid}', saved), (f'models/{m}', MODEL)):
                first, second = await asyncio.gather(*(post(browser, csrf, resource, {**values, 'version': '1'}) for _ in range(2)))
                assert sorted([first.status_code, second.status_code]) == [204, 409]
                assert (second if second.status_code == 409 else first).json()['status'] == 'model-config-changed'
            assert (await post(browser, csrf, path, saved)).json()['status'] == 'model-config-changed'
            assert (await post(browser, csrf, f'models/{m}', {**MODEL, 'model_revision': None, 'version': '2'})).json()['status'] == 'model-revision-required'
            await sql(service, '''ALTER TABLE model_binding_revision ADD CONSTRAINT synthetic_fail_audit CHECK (version < 3)''')
            try:
                response = await post(browser, csrf, f'{path}/{bid}', {**saved, 'model_version': '2', 'version': '2'})
            except DBAPIError:
                pass
            else:
                assert response.status_code == 503
            for table in ('model_binding', 'model_registration', 'model_deployment'):
                assert await sql(service, f'SELECT version FROM {table}') == [(2,)]
                assert await sql(service, f'SELECT version, actor_id FROM {table}_revision ORDER BY version') == [(1, actor), (2, actor)]
    asyncio.run(run())


def test_forward_upgrade_and_restart_retains_record_links_but_not_legacy_operations(target, tmp_path):
    async def run():
        prior = migration_config()
        copied = tmp_path / 'prior'
        shutil.copytree('backend/migrations', copied, ignore=shutil.ignore_patterns('010_*', '__pycache__'))
        prior.set_main_option('script_location', str(copied))
        await migrate.upgrade(target[0], prior)
        def app_for(config):
            return create_app(settings_loader=lambda: target[0], config_loader=lambda: config,
                identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), target[1], Lifetimes()))
        app = app_for(prior)
        async with app.router.lifespan_context(app), client(app) as browser:
            service = app.state.identity.service
            await initialized(service, browser)
            _, csrf = await sign_in(browser)
            cookie = browser.cookies[COOKIE]
            e = await endpoint(browser, csrf)
            await sql(service, "UPDATE model_endpoint_revision SET config=config || CAST(:legacy AS jsonb)", {
                'legacy': '{"operations":[{"adapter":"openai-compatible-chat-completions","vision":true}]}',
            })
        await migrate.upgrade(target[0], migration_config())
        for step in (1, 2):
            app = app_for(migration_config())
            async with app.router.lifespan_context(app), client(app) as browser:
                browser.cookies.set(COOKIE, cookie, domain='127.0.0.1')
                if step == 1:
                    for kind in ('models', 'deployments'):
                        assert await items(browser, csrf, kind) == []
                    m = await create(browser, csrf, 'models', MODEL)
                    d = await create(browser, csrf, 'deployments', DEPLOYMENT)
                    b = await create(browser, csrf, f'models/{m}/bindings', binding(e, d, CHAT, settings={'max_output_tokens': 1024}))
                else:
                    current, = await items(browser, csrf, f'models/{m}/bindings')
                    assert current['id'] == b and current['deployment']['id'] == d and current['endpoint']['id'] == e
                    assert current['endpoint']['base_url'] == 'http://proxy.invalid/tenant/api/v1'
                    assert current['settings']['vision'] is False and current['settings']['tool_calls'] is False
                    assert current['version'] == '1'
    asyncio.run(run())
