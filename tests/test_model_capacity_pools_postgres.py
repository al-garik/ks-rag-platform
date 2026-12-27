"""S04.2a contract using the real admin browser transport and PostgreSQL."""

import asyncio
import shutil
import uuid
from contextlib import asynccontextmanager

from sqlalchemy.exc import DBAPIError

from backend.app import migrate
from backend.app.identity.service import Lifetimes
from backend.app.identity.transport import BrowserPolicy
from backend.app.main import create_app
from backend.app.schema import migration_config
from test_account_entry_postgres import ordinary, sign_in
from test_admin_teams_postgres import invited_admin
from test_identity_postgres import (COOKIE, HEADERS, ORIGIN, PASSWORD, PREFIX, client, initialized, post,
                                    pytestmark, rig, sql, target, wait_blocked)

URL = '/admin/model-services/pools'
POOL = {'name': 'GPU Север', 'description': 'Shared accelerator budget', 'concurrency_cap': 3, 'enabled': False}


async def page(browser, csrf, **cursor):
    res = await post(browser, URL + '/list', {'after_name': '', 'after_id': '', **cursor}, csrf=csrf)
    assert res.status_code == 200 and res.headers['cache-control'] == 'no-store'
    return res.json()


async def save(browser, csrf, *, pool=None, version='1', **values):
    return await post(browser, URL if pool is None else f'{URL}/{pool}',
                      {**POOL, **values, **({'version': version} if pool else {})}, csrf=csrf)


async def create(browser, csrf, **values):
    res = await save(browser, csrf, **values)
    assert res.status_code == 201 and res.headers['cache-control'] == 'no-store'
    assert 'set-cookie' not in res.headers
    return uuid.UUID(res.json()['id'])


def test_upgrade_from_accepted_head_preserves_identity_and_pool_state_survives_restart(target, tmp_path):
    async def run():
        old = migration_config()
        scripts = tmp_path / 'prior-migrations'
        shutil.copytree('backend/migrations', scripts, ignore=shutil.ignore_patterns('008_*', '009_*', '010_*', '011_*', '012_*', '013_*', '014_*', '015_*', '016_*', '017_*', '018_*', '019_*', '020_*', '021_*', '__pycache__'))
        old.set_main_option('script_location', str(scripts))
        await migrate.upgrade(target[0], old)
        app = create_app(settings_loader=lambda: target[0], config_loader=lambda: old,
                         identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), target[1], Lifetimes()))
        async with app.router.lifespan_context(app), client(app) as admin:
            service = app.state.identity.service
            assert await sql(service, 'SELECT version_num FROM alembic_version') == [('s032_teams',)]
            installation = await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            cookie = admin.cookies[COOKIE]
        async with rig(target) as (service, admin, _):
            assert await sql(service, 'SELECT version_num FROM alembic_version') == [('s04r1_managed_runtime',)]
            assert (await service.operator_status())[0] == installation
            admin.cookies.set(COOKIE, cookie, domain='127.0.0.1')
            assert (await admin.get(PREFIX + '/account')).json()['session']['csrf'] == csrf
            assert await page(admin, csrf) == {'pools': [], 'next': None}
            pool = await create(admin, csrf, name='  GPU cafe\u0301  ')
            assert await page(admin, csrf) == {'pools': [{**POOL, 'endpoint_count': 0, 'name': 'GPU café', 'id': str(pool), 'version': '1'}], 'next': None}
            assert (await save(admin, csrf, pool=pool, enabled=True)).status_code == 204
            assert (await save(admin, csrf, pool=pool, version='2', concurrency_cap=1, description='Revised quota')).status_code == 204
        async with rig(target) as (service, admin, _):
            admin.cookies.set(COOKIE, cookie, domain='127.0.0.1')
            assert await page(admin, csrf) == {'pools': [{**POOL, 'endpoint_count': 0, 'id': str(pool), 'version': '3', 'concurrency_cap': 1,
                                                   'description': 'Revised quota'}], 'next': None}
            assert await sql(service, '''SELECT version, actor_id, name, description, concurrency_cap, enabled,
                occurred_at IS NOT NULL FROM model_capacity_pool_audit WHERE pool_id=:id ORDER BY version''', {'id': pool}) == [
                    (1, actor, 'GPU café', POOL['description'], 3, False, True),
                    (2, actor, POOL['name'], POOL['description'], 3, True, True),
                    (3, actor, POOL['name'], 'Revised quota', 1, False, True),
                ]
    asyncio.run(run())


def test_denial_invalid_cap_and_audit_rollback(target):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app) as anon:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            _, guest_csrf = await ordinary(app.state.identity.entry, admin, csrf, guest)
            pool = await create(admin, csrf)
            missing = uuid.uuid4()
            for browser, token, status in ((anon, csrf, 401), (guest, guest_csrf, 403)):
                assert (await post(browser, URL + '/list', {'after_name': '', 'after_id': ''}, csrf=token)).status_code == status
                assert (await save(browser, token)).status_code == status
                for target_pool in (pool, missing):
                    assert (await save(browser, token, pool=target_pool, enabled=True)).status_code == status
            assert (await save(admin, csrf, pool=missing)).status_code == 404
            assert (await save(admin, guest_csrf, pool=pool)).status_code == 403
            assert (await post(admin, URL, POOL, headers={**HEADERS, 'Origin': 'http://other.test'}, csrf=csrf)).status_code == 403
            for invalid in (0, -1, 0.5, 1.0, True, '3', None, 2**31):
                assert (await save(admin, csrf, concurrency_cap=invalid)).status_code == 400
                assert (await save(admin, csrf, pool=pool, concurrency_cap=invalid)).status_code == 400
            for invalid in ('', '0', '-1', '01', '9223372036854775808', 1):
                assert (await save(admin, csrf, pool=pool, version=invalid)).status_code == 400
            for body in ({key: value for key, value in POOL.items() if key != 'enabled'}, {**POOL, 'enabled': 'false'},
                         {**POOL, 'name': ' '}, {**POOL, 'description': 'a' * 513}, {**POOL, 'extra': 'not permitted'}):
                assert (await post(admin, URL, body, csrf=csrf)).status_code == 400
            try:
                await sql(service, 'UPDATE model_capacity_pool SET concurrency_cap = 0')
            except DBAPIError as exc:
                assert exc.orig.sqlstate == '23514'
            else:
                raise AssertionError('database did not enforce a positive cap')
            await sql(service, 'ALTER TABLE model_capacity_pool_audit ADD CONSTRAINT fixture_reject_edit CHECK (NOT enabled)')
            assert (await save(admin, csrf, pool=pool, enabled=True)).status_code == 503
            assert (await save(admin, csrf, enabled=True)).status_code == 503
            assert (await page(admin, csrf))['pools'] == [{**POOL, 'endpoint_count': 0, 'id': str(pool), 'version': '1'}]
            assert await sql(service, 'SELECT version FROM model_capacity_pool_audit') == [(1,)]
            await sql(service, "UPDATE identity_session SET fresh_until=clock_timestamp()-interval '1 second' WHERE account_id=(SELECT id FROM identity_account WHERE login='admin-01')")
            denied = await save(admin, csrf, pool=pool, enabled=True)
            assert denied.status_code == 403 and denied.json() == {'status': 'fresh-password-required'}
            res = await post(admin, '/reauthenticate', {'password': PASSWORD}, csrf=csrf)
            assert res.status_code == 200
            await sql(service, 'ALTER TABLE model_capacity_pool_audit DROP CONSTRAINT fixture_reject_edit')
            assert (await save(admin, res.json()['session']['csrf'], pool=pool, enabled=True)).status_code == 204
    asyncio.run(run())


def test_two_admins_wait_and_only_one_expected_version_commits(target, monkeypatch):
    async def run():
        async with rig(target) as (service, first, app), client(app, '192.0.2.12') as second:
            await initialized(service, first)
            actor, csrf = await sign_in(first)
            _, peer_csrf = await invited_admin(first, csrf, second, app.state.identity.entry)
            pool = await create(first, csrf)
            assert await page(first, csrf) == await page(second, peer_csrf)
            inserted, release = asyncio.Event(), asyncio.Event()
            finish = service.finish_before

            @asynccontextmanager
            async def hold_first(connection, *deadlines):
                async with finish(connection, *deadlines):
                    yield
                    if not inserted.is_set():
                        inserted.set()  # First pool update and audit inserted, still uncommitted.
                        await asyncio.wait_for(release.wait(), 1)

            monkeypatch.setattr(service, 'finish_before', hold_first)
            winner = asyncio.create_task(save(first, csrf, pool=pool, enabled=True, concurrency_cap=5))
            waiter = None
            try:
                await asyncio.wait_for(inserted.wait(), 1)
                waiter = asyncio.create_task(save(second, peer_csrf, pool=pool, concurrency_cap=9))
                await wait_blocked(service)
                assert not waiter.done()
            finally:
                release.set()
                await asyncio.gather(winner, *([waiter] if waiter is not None else []))
            assert (winner.result().status_code, waiter.result().status_code) == (204, 409)
            assert waiter.result().json() == {'status': 'pool-changed'}
            assert (await save(first, csrf, pool=pool)).status_code == 409
            assert (await page(first, csrf))['pools'] == [{**POOL, 'endpoint_count': 0, 'id': str(pool), 'version': '2', 'enabled': True, 'concurrency_cap': 5}]
            assert await sql(service, 'SELECT version, actor_id, concurrency_cap FROM model_capacity_pool_audit ORDER BY version') == [
                (1, actor, 3), (2, actor, 5)]
    asyncio.run(run())


def test_list_keyset_tiebreaks_duplicate_names(target):
    async def run():
        async with rig(target) as (service, admin, _):
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            ids = []
            for _ in range(22):
                ids.append(str(await create(admin, csrf)))
            first = await page(admin, csrf)
            next_key = first['next']
            second = await page(admin, csrf, after_name=next_key['name'], after_id=next_key['id'])
            assert [pool['id'] for pool in first['pools']] == sorted(ids)[:20]
            assert [pool['id'] for pool in second['pools']] == sorted(ids)[20:]
            assert second['next'] is None
    asyncio.run(run())
