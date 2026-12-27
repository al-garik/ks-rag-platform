"""S04.2b real admin transport, PostgreSQL and S04.1 custody; no provider I/O."""

import asyncio
import shutil
import uuid
from contextlib import asynccontextmanager

from backend.app import migrate
from backend.app.identity.service import Lifetimes
from backend.app.identity.transport import BrowserPolicy
from backend.app.main import create_app
from backend.app.model_registry.custody import CredentialRef, Custody, Envelope, OperatorKeys
from backend.app.schema import migration_config
from test_account_entry_postgres import ordinary, sign_in
from test_admin_teams_postgres import invited_admin
from test_identity_postgres import (COOKIE, HEADERS, ORIGIN, PASSWORD, PREFIX, client, initialized, post,
                                    pytestmark, rig, sql, target, wait_blocked)
from test_model_capacity_pools_postgres import create as create_pool, page as pool_page, save as save_pool

URL = '/admin/model-services/endpoints'
CHAT = {'adapter': 'openai-compatible-chat-completions', 'version': 1, 'path': 'chat/completions'}
VALUES = {'name': 'Synthetic endpoint', 'base_url': 'http://127.0.0.1:8000/local/v1/', 'trust': 'local', 'auth': 'none',
          'pool_id': '', 'concurrency_cap': 7, 'queue_ms': 100, 'transport_ms': 200,
          'rate_per_minute': None, 'retries': 0, 'credential_action': 'unchanged', 'secret': ''}
SENTINEL = 'synthetic-only-s042b-sentinel'


async def page(browser, csrf, after=''):
    r = await post(browser, URL + '/list', {'after_id': after}, csrf=csrf)
    assert r.status_code == 200 and r.headers['cache-control'] == 'no-store'
    assert SENTINEL not in r.text and all(key not in r.text for key in ('"ciphertext"', '"key_id"', '"credential_version"', '"secret"'))
    return r.json()


async def save(browser, csrf, endpoint=None, version='1', **changes):
    return await post(browser, f'{URL}/{endpoint}' if endpoint else URL,
                      {**VALUES, **changes, **({'version': version} if endpoint else {})}, csrf=csrf)


def keys(tmp_path, *, wrong=False, key_id=None):
    key_id = key_id or uuid.uuid4()
    path = tmp_path / ('synthetic-wrong-key' if wrong else 'synthetic-correct-key')
    path.touch(mode=0o600)
    path.write_bytes(bytes([2 if wrong else 1]) * 32)
    return OperatorKeys(key_id, {key_id: path})


def test_upgrade_and_restart_with_exact_credential_ref(target, tmp_path, caplog):
    async def run():
        prior = migration_config()
        copied = tmp_path / 'prior'
        shutil.copytree('backend/migrations', copied, ignore=shutil.ignore_patterns('009_*', '010_*', '011_*', '012_*', '013_*', '014_*', '015_*', '016_*', '017_*', '018_*', '019_*', '020_*', '021_*', '__pycache__'))
        prior.set_main_option('script_location', str(copied))
        await migrate.upgrade(target[0], prior)
        ring = keys(tmp_path)
        def app_for(config, ring):
            return create_app(settings_loader=lambda: target[0], config_loader=lambda: config,
                identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), target[1], Lifetimes()), credential_loader=lambda: ring)
        app = app_for(prior, ring)
        async with app.router.lifespan_context(app), client(app) as admin:
            service = app.state.identity.service
            assert await sql(service, 'SELECT version_num FROM alembic_version') == [('s042a_pools',)]
            await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            cookie = admin.cookies[COOKIE]
            pool = await create_pool(admin, csrf, enabled=True)
        await migrate.upgrade(target[0], migration_config())
        for step in (1, 2):
            app = app_for(migration_config(), ring)
            async with app.router.lifespan_context(app), client(app) as admin:
                service = app.state.identity.service
                admin.cookies.set(COOKIE, cookie, domain='127.0.0.1')
                assert (await admin.get(PREFIX + '/account')).json()['session']['csrf'] == csrf
                if step == 1:
                    empty = await page(admin, csrf)
                    assert empty['endpoints'] == [] and empty['credential_storage_available']
                    creation = await save(admin, csrf, pool_id=str(pool), auth='bearer', credential_action='replace', secret=SENTINEL)
                    assert creation.status_code == 201 and SENTINEL not in creation.text
                    endpoint = uuid.UUID(creation.json()['id'])
                else:
                    current, = (await page(admin, csrf))['endpoints']
                    assert current['id'] == str(endpoint) and current['version'] == '1' and current['credential_configured']
                    assert current['pool']['id'] == str(pool) and current['concurrency_cap'] == 7
                    assert current['base_url'] == VALUES['base_url'].rstrip('/')
                    nonce, ct = (await sql(service, 'SELECT nonce,ciphertext FROM model_endpoint_credential'))[0]
                    assert SENTINEL.encode() not in ct
                    assert Custody(ring.files).open(CredentialRef(endpoint, 1), Envelope(ring.active, nonce, ct)) == SENTINEL.encode()
                    assert await sql(service, '''SELECT version,actor_id,credential_version,credential_action,
                        occurred_at IS NOT NULL, NOT (config ? 'secret') FROM model_endpoint_revision''') == [(1, actor, 1, 'replace', True, True)]
                    assert (await save(admin, csrf, endpoint, auth='bearer', pool_id=str(pool), concurrency_cap=9)).status_code == 204
        assert SENTINEL not in caplog.text
    asyncio.run(run())


def test_authority_invalid_inputs_and_pool_relationships(target):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app) as anon:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            _, guest_csrf = await ordinary(app.state.identity.entry, admin, csrf, guest)
            pool = await create_pool(admin, csrf, enabled=True)
            created = await save(admin, csrf, pool_id=str(pool))
            assert created.status_code == 201
            endpoint = created.json()['id']
            assert (await page(admin, csrf))['endpoints'][0]['credential_configured'] is False
            for browser, token, status in ((anon, csrf, 401), (guest, guest_csrf, 403)):
                assert (await post(browser, URL + '/list', {'after_id': ''}, csrf=token)).status_code == status
                assert (await save(browser, token)).status_code == status
                assert (await save(browser, token, endpoint)).status_code == status
            assert (await save(admin, guest_csrf, endpoint)).status_code == 403
            assert (await post(admin, URL, VALUES, headers={**HEADERS, 'Origin': 'http://other.test'}, csrf=csrf)).status_code == 403
            for url in ('http://a.test/x/../y', 'http://a.test/%2e', 'http://a.test//v1', 'http://:pw@a.test',
                        'http://user@a.test', 'http://a.test/x?token=1', 'http://a.test/x#fragment', 'http://a.test\\x',
                        'http://a.test:0', 'http://a.test:65536', 'http://0177.0.0.1', 'http://0x7f000001', 'file:///v1', ' http://a.test'):
                assert (await save(admin, csrf, base_url=url)).status_code == 400
            for invalid in ({'trust': ''}, {'auth': ''}, {'trust': 'external'}, {'concurrency_cap': 0}, {'concurrency_cap': True},
                            {'queue_ms': 300001}, {'transport_ms': 0}, {'rate_per_minute': -1}, {'retries': 4}, {'proxy': 'anything'},
                            {'operations': []}, {'operations': [CHAT, CHAT]}, {'operations': [{**CHAT, 'version': True}]},
                            {'operations': [{**CHAT, 'path': '//host.test'}]}, {'operations': [{**CHAT, 'path': '%2fchat'}]},
                            {'operations': [{**CHAT, 'override': {'Authorization': 'synthetic'}}]}, {'secret': SENTINEL},
                            {'credential_action': 'replace', 'secret': 'bad\nheader', 'auth': 'bearer'},
                            {'auth': 'bearer', 'operations': [{'adapter': 'tei-embed-sparse', 'version': 1, 'path': 'embed_sparse'}]}):
                assert (await save(admin, csrf, **invalid)).status_code == 400
            for version in ('0', '01', '9223372036854775808', 1):
                assert (await save(admin, csrf, endpoint, version=version)).status_code == 400
            assert (await save(admin, csrf, endpoint, version='2')).json() == {'status': 'endpoint-changed'}
            assert (await save(admin, csrf, str(uuid.uuid4()))).status_code == 404
            assert (await save(admin, csrf, pool_id=str(uuid.uuid4()))).json() == {'status': 'endpoint-pool-unavailable'}
            assert (await save_pool(admin, csrf, pool=pool, enabled=False)).status_code == 204
            assert (await save(admin, csrf, pool_id=str(pool))).status_code == 409
            assert (await page(admin, csrf))['endpoints'][0]['pool']['enabled'] is False
            assert (await pool_page(admin, csrf))['pools'][0]['endpoint_count'] == 1
            for scope in ({'pool_id': str(pool)}, {'endpoint_id': endpoint}):
                result = await post(admin, URL + '/list', {'after_id': '', **scope}, csrf=csrf)
                assert [row['id'] for row in result.json()['endpoints']] == [endpoint]
            assert (await save(admin, csrf, endpoint, pool_id=str(pool), concurrency_cap=10)).status_code == 204
            assert (await save(admin, csrf, endpoint, version='2', pool_id='')).status_code == 204
            assert (await pool_page(admin, csrf))['pools'][0]['endpoint_count'] == 0
            assert await sql(service, 'SELECT version,concurrency_cap,pool_id FROM model_endpoint_revision ORDER BY version') == [
                (1, 7, pool), (2, 10, pool), (3, 7, None)]
            await sql(service, "UPDATE identity_session SET fresh_until=clock_timestamp()-interval '1 second'")
            assert (await save(admin, csrf)).status_code == 201
            assert (await save(admin, csrf, auth='bearer', credential_action='replace', secret=SENTINEL)).json() == {'status': 'fresh-password-required'}
            keyed = await save(admin, csrf, auth='bearer')
            assert keyed.status_code == 201
            assert any(row['id'] == keyed.json()['id'] and row['auth'] == 'bearer' and not row['credential_configured']
                       for row in (await page(admin, csrf))['endpoints'])
    asyncio.run(run())


def test_missing_wrong_replacement_revocation_and_transaction_rollback(target, tmp_path, caplog):
    async def run():
        async with rig(target) as (service, admin, app):
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            registry = app.state.identity.endpoints
            registry.keys = OperatorKeys(None, {})
            async def replace(endpoint=None, version='1'):
                return await save(admin, csrf, endpoint, version, auth='bearer', credential_action='replace', secret=SENTINEL + version)
            assert (await replace()).json() == {'status': 'endpoint-custody-unavailable'}
            assert (await save(admin, csrf, credential_action='replace', secret=SENTINEL)).status_code == 409
            empty = await page(admin, csrf)
            assert empty['endpoints'] == [] and not empty['credential_storage_available']
            ring = registry.keys = keys(tmp_path)
            endpoint = (await replace()).json()['id']
            assert (await save(admin, csrf, endpoint, auth='bearer', base_url='https://other.invalid/v1')).json() == {
                'status': 'endpoint-credential-conflict'}
            assert (await save(admin, csrf, endpoint, auth='bearer', operations=[CHAT])).status_code == 400
            for unavailable in (OperatorKeys(None, {}), keys(tmp_path, wrong=True, key_id=ring.active)):
                registry.keys = unavailable
                assert (await save(admin, csrf, endpoint, auth='bearer')).status_code == 503
                assert (await replace(endpoint)).status_code == 503
            registry.keys = ring
            await sql(service, 'ALTER TABLE model_endpoint_revision ADD CONSTRAINT fixture_reject_edit CHECK (version = 1)')
            assert (await replace(endpoint)).status_code == 503
            assert await sql(service, 'SELECT version,state FROM model_endpoint_credential') == [(1, 'current')]
            assert await sql(service, 'SELECT version FROM model_endpoint') == [(1,)]
            await sql(service, 'ALTER TABLE model_endpoint_revision DROP CONSTRAINT fixture_reject_edit')
            assert (await replace(endpoint)).status_code == 204
            assert await sql(service, 'SELECT version,state FROM model_endpoint_credential ORDER BY version') == [(1, 'superseded'), (2, 'current')]
            registry.keys = OperatorKeys(None, {})
            assert (await save(admin, csrf, endpoint, '2', auth='bearer', credential_action='remove')).status_code == 204
            row = (await page(admin, csrf))['endpoints'][0]
            assert row['auth'] == 'bearer' and not row['credential_configured'] and row['version'] == '3'
            assert (await save(admin, csrf, endpoint, '3', auth='none')).status_code == 204  # Explicit mode change.
            assert await sql(service, 'SELECT version,state FROM model_endpoint_credential ORDER BY version') == [(1, 'superseded'), (2, 'revoked')]
            assert await sql(service, 'SELECT version,credential_version,credential_action FROM model_endpoint_revision ORDER BY version') == [
                (1, 1, 'replace'), (2, 2, 'replace'), (3, None, 'remove'), (4, None, 'unchanged')]
            assert SENTINEL not in caplog.text
    asyncio.run(run())


def test_concurrent_expected_version_allows_only_one_revision(target, monkeypatch):
    async def run():
        async with rig(target) as (service, first, app), client(app, '192.0.2.12') as second:
            await initialized(service, first)
            actor, csrf = await sign_in(first)
            _, peer_csrf = await invited_admin(first, csrf, second, app.state.identity.entry)
            endpoint = (await save(first, csrf)).json()['id']
            entered, release = asyncio.Event(), asyncio.Event()
            finish = service.finish_before

            @asynccontextmanager
            async def hold_first(connection, *deadlines):
                async with finish(connection, *deadlines):
                    yield
                    if not entered.is_set():
                        entered.set()
                        await asyncio.wait_for(release.wait(), 1)

            monkeypatch.setattr(service, 'finish_before', hold_first)
            winner = asyncio.create_task(save(first, csrf, endpoint, concurrency_cap=11))
            waiter = None
            try:
                await asyncio.wait_for(entered.wait(), 1)
                waiter = asyncio.create_task(save(second, peer_csrf, endpoint, concurrency_cap=99))
                await wait_blocked(service)
                assert not waiter.done()
            finally:
                release.set()
                await asyncio.gather(winner, *([waiter] if waiter is not None else []))
            assert (winner.result().status_code, waiter.result().status_code) == (204, 409)
            assert await sql(service, 'SELECT version,actor_id,concurrency_cap FROM model_endpoint_revision ORDER BY version') == [
                (1, actor, 7), (2, actor, 11)]
    asyncio.run(run())
