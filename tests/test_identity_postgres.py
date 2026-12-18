"""S02.1 integration against disposable PostgreSQL; never the preview target."""

import asyncio
import logging
import os
import threading
import time
import uuid
from contextlib import asynccontextmanager

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from backend.app import migrate
from backend.app.identity import crypto, pressure
from backend.app.identity.service import Denied, Lifetimes, Throttled
from backend.app.identity.transport import BrowserPolicy
from backend.app.main import create_app
from backend.app.postgres import load_managed_postgres
from backend.app.schema import migration_config
from scripts import dev

pytestmark = pytest.mark.skipif(os.environ.get('KS_RAG_RUN_S012') != '1', reason='requires managed test slot')
PREFIX = '/api/identity'
ORIGIN = 'http://127.0.0.1:5174'
HEADERS = {'Origin': ORIGIN, 'X-KSRAG-Request': 'identity', 'Sec-Fetch-Site': 'same-origin'}
PASSWORD = 'Реальный тестовый пароль e\u0301  '
COOKIE = 'ksrag-test-session'


@pytest.fixture
def target(monkeypatch, tmp_path):
    with dev.isolated_postgres() as (target, profile):
        for name, value in dev.postgres_environment(True, target, profile).items():
            if name.startswith('RAG_'):
                monkeypatch.setenv(name, value)
        directory = tmp_path / 'identity'
        directory.mkdir(mode=0o700)
        yield load_managed_postgres(), directory, target, profile


def make_app(target, profile='managed-test'):
    origin = ORIGIN if profile == 'managed-test' else 'https://identity.test'
    return create_app(settings_loader=lambda: target[0], identity_loader=lambda: (BrowserPolicy(profile, origin), target[1], Lifetimes()))


@asynccontextmanager
async def rig(target):
    await migrate.upgrade(target[0], migration_config())
    app = make_app(target)
    async with app.router.lifespan_context(app), client(app) as browser:
        yield app.state.identity.service, browser, app


def client(app, source='192.0.2.11', *, origin=ORIGIN):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=(source, 3000)), base_url=origin)


async def post(browser, route, payload, *, headers=None, csrf=None):
    head = dict(HEADERS if headers is None else headers)
    if csrf is not None:
        head['X-KSRAG-CSRF'] = csrf
    return await browser.post(PREFIX + route, json=payload, headers=head)


async def sql(service, statement, params=None):
    async with service.engine.begin() as connection:
        result = await connection.execute(text(statement), params)
        return result.fetchall() if result.returns_rows else result.rowcount


async def arm(service, *, reason='initial-setup'):
    install, state = await service.operator_status()
    assert state == 'uninitialized'
    proof = await service.arm(install, uuid.uuid4(), reason)
    return install, proof


def setup_fields(proof, login='AdMin-01', operation=None):
    return {'proof': proof, 'login': login, 'password': PASSWORD, 'operation_id': str(operation or uuid.uuid4())}


async def initialized(service, browser):
    install, proof = await arm(service)
    r = await post(browser, '/setup', setup_fields(proof))
    assert r.status_code == 204 and 'set-cookie' not in r.headers
    assert (await browser.get(PREFIX+'/account')).status_code == 401
    return install


async def login(browser, username='ADMIN-01', password=PASSWORD):
    return await post(browser, '/login', {'login': username, 'password': password})


async def wait_blocked(service):
    deadline = time.monotonic() + 0.6
    while time.monotonic() < deadline:
        if (await sql(service, 'SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND cardinality(pg_blocking_pids(pid))>0'))[0][0]:
            return
        await asyncio.sleep(.01)
    pytest.fail('expected a real PostgreSQL lock wait')


def test_s041_identity_bootstrap_and_login_without_provider_keys(target):
    # Fresh managed installation: only PostgreSQL and ordinary identity setup
    # are supplied. No provider credential schema, seed or key files are provisioned.
    async def run():
        async with rig(target) as (service, browser, _):
            await initialized(service, browser)
            assert (await login(browser)).status_code == 200
            assert (await browser.get(PREFIX + '/account')).status_code == 200
    asyncio.run(run())


def test_bootstrap_initialization_concurrent_claim_and_irreversible(target):
    async def run():
        async with rig(target) as (service, browser, _):
            await migrate.upgrade(target[0], migration_config())  # Repeat leaves the same singleton.
            install, state = await service.operator_status()
            assert state == 'uninitialized'
            assert (await browser.get(PREFIX+'/setup')).status_code == 405
            assert (await post(browser, '/setup', setup_fields(crypto.new_token()))).status_code == 400
            with pytest.raises(Denied):
                await service.arm(uuid.uuid4(), uuid.uuid4(), 'initial-setup')
            first, second = uuid.uuid4(), uuid.uuid4()
            outcomes = await asyncio.gather(service.arm(install, first, 'initial-setup'), service.arm(install, second, 'initial-setup'), return_exceptions=True)
            assert sorted(isinstance(item, Denied) for item in outcomes) == [False, True]
            index = next(i for i, item in enumerate(outcomes) if isinstance(item, str))
            op, old_proof = [first, second][index], outcomes[index]
            assert await service.operator_status(op) == (install, ('arm', 'committed'))
            assert await service.arm(install, op, 'initial-setup') is None  # Lost ACK, no proof re-delivery.
            assert (await sql(service, 'SELECT count(*) FROM identity_bootstrap'))[0][0] == 1
            with pytest.raises(Throttled):
                await service.arm(install, uuid.uuid4(), 'replace-proof')
            await sql(service, "UPDATE identity_bootstrap SET armed_at=clock_timestamp()-interval '16 minutes', "
                      "expires_at=clock_timestamp()-interval '1 second'")
            _, proof = await arm(service, reason='replace-proof')
            assert (await post(browser, '/setup', setup_fields(old_proof))).status_code == 400
            payload1, payload2 = setup_fields(proof), setup_fields(proof, 'admin-two')
            who = await asyncio.gather(post(browser, '/setup', payload1), post(browser, '/setup', payload2))
            assert sorted(r.status_code for r in who) == [204, 400]
            assert all('set-cookie' not in r.headers for r in who)
            winner = (payload1 if who[0].status_code == 204 else payload2)
            assert await service.operator_status(uuid.UUID(winner['operation_id'])) == (install, ('setup', 'committed'))
            assert (await post(browser, '/setup', winner)).status_code == 400
            assert await sql(service, 'SELECT login, platform_role FROM identity_account') == [(winner['login'].lower(), 'admin')]
            for table, count in [('identity_credential', 1), ('identity_bootstrap', 0), ('identity_session', 0), ('identity_audit', 3)]:
                assert await sql(service, f'SELECT count(*) FROM {table}') == [(count,)]
            with pytest.raises(Denied):
                await service.arm(install, uuid.uuid4(), 'replace-proof')
            with pytest.raises(DBAPIError):
                await sql(service, 'UPDATE identity_installation SET initialized_at = NULL')
            with pytest.raises(DBAPIError):
                await sql(service, 'DELETE FROM identity_installation')
            assert (await browser.get(PREFIX+'/account')).status_code == 401
    asyncio.run(run())


def test_bootstrap_expiry_is_checked_after_observed_lock_wait(target, monkeypatch):
    async def run():
        async with rig(target) as (service, browser, _):
            _, proof = await arm(service)
            async with service.engine.begin() as locker:
                await locker.execute(text('SELECT id FROM identity_installation WHERE singleton FOR UPDATE'))
                await locker.execute(text("UPDATE identity_bootstrap SET expires_at = clock_timestamp() + interval '370 milliseconds'"))
                request = asyncio.create_task(post(browser, '/setup', setup_fields(proof)))
                await wait_blocked(service)
                await asyncio.sleep(.38)
            assert (await request).status_code == 400
            assert await sql(service, 'SELECT initialized_at FROM identity_installation') == [(None,)]
            assert await sql(service, 'SELECT count(*) FROM identity_account') == [(0,)]
    asyncio.run(run())


def test_bootstrap_rollback_and_missing_marker_fail_closed(target, monkeypatch):
    async def run():
        async with rig(target) as (service, browser, _):
            install, proof = await arm(service)
            operation = uuid.uuid4()
            async def fail_before_commit(*args, **kwargs):
                raise RuntimeError('synthetic fault')
            with monkeypatch.context() as m:
                m.setattr(service, 'audit', fail_before_commit)
                assert (await post(browser, '/setup', setup_fields(proof, operation=operation))).status_code == 503
            assert await sql(service, 'SELECT count(*) FROM identity_account') == [(0,)]
            assert await sql(service, 'SELECT COUNT(*) FROM identity_bootstrap') == [(1,)]
            assert await service.operator_status(operation) == (install, None)
            assert (await post(browser, '/setup', setup_fields(proof, operation=operation))).status_code == 204
            await sql(service, 'ALTER TABLE identity_installation RENAME TO fixture_quarantined_marker')
            assert (await login(browser)).status_code == 503
            assert (await post(browser, '/setup', setup_fields(proof))).status_code == 503
            with pytest.raises(crypto.Unavailable):
                await service.arm(install, uuid.uuid4(), 'replace-proof')
    asyncio.run(run())


def test_session_rotation_activity_expiry_and_device_isolation(target):
    async def run():
        async with rig(target) as (service, first, app):
            await initialized(service, first)
            supplied = crypto.new_token()
            first.cookies.set(COOKIE, supplied, domain='127.0.0.1', path='/')
            one = await login(first, password=PASSWORD.replace('e\u0301', 'é'))
            assert one.status_code == 200 and first.cookies[COOKIE] != supplied
            assert 'Path=/' in one.headers['set-cookie'] and 'HttpOnly' in one.headers['set-cookie']
            assert 'SameSite=lax' in one.headers['set-cookie'] and 'Secure' not in one.headers['set-cookie']
            assert 'Domain=' not in one.headers['set-cookie'] and 'Max-Age=' not in one.headers['set-cookie']
            assert one.headers['cache-control'] == 'no-store' and one.headers['referrer-policy'] == 'no-referrer'
            assert one.json()['account']['login'] == 'admin-01' and one.json()['account']['role'] == 'admin'
            old = first.cookies[COOKIE]
            csrf = one.json()['session']['csrf']
            key = crypto.digest(old, 'session')
            await sql(service, "UPDATE identity_session SET idle_until=clock_timestamp()+interval '10 seconds', fresh_until=clock_timestamp()-interval '1 second' WHERE digest=:key", {'key': key})
            before = (await sql(service, 'SELECT idle_until, absolute_until FROM identity_session WHERE digest=:key', {'key': key}))[0]
            observed = await first.get(PREFIX+'/account')
            assert observed.status_code == 200 and not observed.json()['session']['fresh']
            assert await sql(service, 'SELECT idle_until, absolute_until FROM identity_session WHERE digest=:key', {'key': key}) == [before]
            assert (await post(first, '/activity', {}, csrf=crypto.new_token())).status_code == 403
            assert (await post(first, '/activity', {}, csrf=csrf)).status_code == 204
            idle, absolute, fresh = (await sql(service, 'SELECT idle_until, absolute_until, fresh_until FROM identity_session WHERE digest=:key', {'key': key}))[0]
            assert idle > before[0] and absolute == before[1] and fresh < idle
            async with client(app, '192.0.2.12') as concurrent, client(app, '192.0.2.13') as other:
                concurrent.cookies.set(COOKIE, old, domain='127.0.0.1', path='/')
                two = await login(other)
                assert two.status_code == 200 and other.cookies[COOKIE] != old
                out = await asyncio.gather(post(first, '/reauthenticate', {'password': PASSWORD}, csrf=csrf),
                                           post(concurrent, '/reauthenticate', {'password': PASSWORD}, csrf=csrf))
                assert sorted(r.status_code for r in out) == [200, 401]
                winner = first if out[0].status_code == 200 else concurrent
                stale = concurrent if winner is first else first
                body = next(r.json() for r in out if r.status_code == 200)
                new_csrf = body['session']['csrf']
                assert new_csrf != csrf and body['session']['fresh']
                assert 'set-cookie' not in next(r.headers for r in out if r.status_code == 401)
                assert (await stale.get(PREFIX+'/account')).status_code == 401
                assert (await post(stale, '/logout', {}, csrf=csrf)).status_code == 401
                assert (await other.get(PREFIX+'/account')).status_code == 200
                new_key = crypto.digest(winner.cookies[COOKIE], 'session')
                assert await sql(service, 'SELECT absolute_until FROM identity_session WHERE digest=:key', {'key': new_key}) == [(absolute,)]
                assert (await post(winner, '/logout', {}, csrf=csrf)).status_code == 403
                signed_out = await post(winner, '/logout', {}, csrf=new_csrf)
                assert signed_out.status_code == 204 and 'Max-Age=0' in signed_out.headers['set-cookie']
                assert 'HttpOnly' in signed_out.headers['set-cookie'] and 'Path=/' in signed_out.headers['set-cookie']
                assert (await winner.get(PREFIX+'/account')).status_code == 401
                assert (await other.get(PREFIX+'/account')).status_code == 200
                other_key = crypto.digest(other.cookies[COOKIE], 'session')
                await sql(service, "UPDATE identity_session SET idle_until=clock_timestamp()-interval '1 second' WHERE digest=:key", {'key': other_key})
                assert (await other.get(PREFIX+'/account')).status_code == 401
                assert (await post(other, '/activity', {}, csrf=two.json()['session']['csrf'])).status_code == 401
                three = await login(other)
                assert three.status_code == 200
                await sql(service, "UPDATE identity_session SET idle_until=clock_timestamp()-interval '2 seconds', absolute_until=clock_timestamp()-interval '1 second', fresh_until=clock_timestamp()-interval '2 seconds' WHERE digest=:key", {'key': crypto.digest(other.cookies[COOKIE], 'session')})
                assert (await other.get(PREFIX+'/account')).status_code == 401
    asyncio.run(run())


def test_transport_cookie_names_and_body_failures(target, caplog):
    caplog.set_level(logging.INFO, logger="backend.app")
    async def run():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            canary = crypto.new_token()
            response = await browser.post(PREFIX+'/login?proof='+canary, json={'login':'ADMIN-01','password':canary}, headers=HEADERS)
            assert response.status_code == 403
            for key, value in [('Origin', 'null'), ('Origin', 'http://127.0.0.1:5173'), ('Sec-Fetch-Site', 'same-site'),
                               ('X-KSRAG-Request', 'other'), ('Content-Type', 'text/plain'), ('Host', 'localhost:5174')]:
                r = await post(browser, '/login', {'login': 'ADMIN-01','password':PASSWORD}, headers={**HEADERS, key:value})
                assert r.status_code == 403 and 'set-cookie' not in r.headers
            no_origin = {k:v for k,v in HEADERS.items() if k != 'Origin'}
            assert (await post(browser, '/login', {'login':'admin-01','password':PASSWORD}, headers=no_origin)).status_code == 403
            duplicate = list({**HEADERS, 'Content-Type':'application/json'}.items()) + [('origin', ORIGIN)]
            assert (await browser.post(PREFIX+'/login', content=b'{}', headers=duplicate)).status_code == 403
            for bad in [b'{"login":"ADMIN-01","login":"OTHER","password":"a"}', b'{' + b'x'*5000, b'\xff']:
                r = await browser.post(PREFIX+'/login', content=bad, headers={**HEADERS, 'Content-Type':'application/json'})
                assert r.status_code == 401 and r.json() == {'status':'invalid-credentials'}
            r = await login(browser)
            assert r.status_code == 200
            ck = browser.cookies[COOKIE]
            assert (await browser.get(PREFIX+'/account', headers={'Cookie': f'{COOKIE}={ck}; {COOKIE}={canary}'})).status_code == 403
            assert (await browser.get(PREFIX+'/account', headers=[('Cookie', f'{COOKIE}={ck}'), ('Cookie', f'{COOKIE}={ck}')])).status_code == 403
            assert (await browser.get(PREFIX+'/account', headers=[('Host', '127.0.0.1:5174'), ('Host', '127.0.0.1:5174')])).status_code == 403
            assert (await browser.get(PREFIX+'/account', headers={'Cookie': f'ksrag-dev-session={ck}'})).status_code == 401
            assert (await browser.get(PREFIX+'/account', headers={'Cookie': f'{COOKIE}={ck}', 'Sec-Fetch-Site': 'cross-site'})).status_code == 403
            assert (await browser.get(PREFIX+'/logout')).status_code == 405
            assert (await browser.get(PREFIX+'/account')).status_code == 200
            secure = make_app(target, 'production')
            origin = 'https://identity.test'
            secure_headers = {**HEADERS, 'Origin': origin}
            async with secure.router.lifespan_context(secure), client(secure, origin=origin) as secured, client(secure, origin='http://identity.test') as http:
                r = await post(secured, '/login', {'login':'admin-01','password':PASSWORD}, headers=secure_headers)
                assert r.status_code == 200
                assert r.headers['set-cookie'].startswith('__Host-ksrag-session=') and 'Secure' in r.headers['set-cookie']
                assert 'Domain=' not in r.headers['set-cookie'] and 'HttpOnly' in r.headers['set-cookie']
                assert (await http.get(PREFIX+'/account', headers={'X-Forwarded-Proto':'https'})).status_code == 403
                assert (await secured.get(PREFIX+'/account', headers={'Cookie':f'{COOKIE}={ck}'})).status_code == 401
                logout = await post(secured, '/logout', {}, csrf=r.json()['session']['csrf'], headers=secure_headers)
                assert logout.status_code == 204 and 'Max-Age=0' in logout.headers['set-cookie'] and 'Secure' in logout.headers['set-cookie']
            # Check without carrying secrets into a failed assert's representation.
            server_messages = "\n".join(record.getMessage() for record in caplog.records if record.name.startswith("backend.app"))
            if any(value in server_messages for value in (canary, PASSWORD, ck)):
                pytest.fail('secret present in recorded diagnostics', pytrace=False)
    asyncio.run(run())


def test_post_verify_password_and_state_races_deny_session(target, monkeypatch):
    async def run():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            async with client(app, '192.0.2.28') as other:
                ok = await login(other)
                assert ok.status_code == 200
                started, proceed = threading.Event(), threading.Event()
                verify = crypto.verify
                def paused(record, value):
                    result = verify(record, value)
                    started.set()
                    if not proceed.wait(4):
                        raise RuntimeError('synthetic wait elapsed')
                    return result
                monkeypatch.setattr(crypto, 'verify', paused)
                for update in ['UPDATE identity_account SET active=false',
                               "UPDATE identity_credential SET phc='not-a-supported-profile'"]:
                    attempt = asyncio.create_task(login(browser))
                    try:
                        assert await asyncio.to_thread(started.wait, 3)
                        await sql(service, update)
                    finally:
                        proceed.set()
                    assert (await attempt).status_code == 401
                    assert (await other.get(PREFIX+'/account')).status_code == 401
                    await sql(service, 'UPDATE identity_account SET active=true')
                    assert (await other.get(PREFIX+'/account')).status_code == 401
                    started.clear(); proceed.clear()
                monkeypatch.setattr(crypto, 'verify', verify)
                assert (await login(browser)).status_code == 401  # Malformed credential uses dummy and stays denied.
                assert (await sql(service, "SELECT count(*) FROM identity_audit WHERE action='login'")) == [(1,)]
    asyncio.run(run())


def test_a_real_native_verify_keeps_slot_after_request_cancellation(target, monkeypatch):
    async def run():
        async with rig(target) as (service, browser, _):
            await initialized(service, browser)
            started, release, exited = threading.Event(), threading.Event(), threading.Event()
            verify = crypto.verify
            def measured(*args):
                started.set()
                try:
                    return verify(*args)  # Actual native verification, not a fixture hasher.
                finally:
                    release.wait(5)
                    exited.set()
            monkeypatch.setattr(crypto, 'verify', measured)
            holders = [service.budget.acquire() for _ in range(3)]
            attempt = asyncio.create_task(login(browser))
            try:
                assert await asyncio.to_thread(started.wait, 2)
                attempt.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await attempt
                assert not exited.is_set()
                assert (await login(browser)).status_code == 429
                assert (await browser.get('/api/healthz')).status_code == 200
                release.set()
                deadline = time.monotonic()+3
                while (available := service.budget.acquire()) is None:
                    assert time.monotonic() < deadline
                    await asyncio.sleep(.01)
                available.close()
                assert exited.is_set()
            finally:
                release.set()
                for holder in holders:
                    holder.close()
            assert (await login(browser)).status_code == 200
    asyncio.run(run())


def test_source_pair_and_installation_pressure_degrade_and_recover(target):
    async def run():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            for i in range(6):
                request = await post(browser, '/login', {'login':'ADMIN-01', 'password':'not the actual synthetic password'},
                                     headers={**HEADERS, 'X-Forwarded-For': f'198.51.100.{i+1}'})
                assert request.status_code == 401 and request.json() == {'status':'invalid-credentials'}
            assert (await login(browser)).status_code == 429
            async with client(app, '192.0.2.14') as independent:
                assert (await login(independent)).status_code == 200
            # Age the shared pair in the isolated clock fixture instead of sleeping twenty seconds.
            await sql(service, "UPDATE identity_pressure SET touched=touched-interval '21 seconds' WHERE axis='pair'")
            assert (await login(browser)).status_code == 200
            for i in range(4):
                async with client(app, f'198.51.100.{i+1}') as distributed:
                    assert (await login(distributed, password='wrong synthetic input')).status_code == 401
            async with client(app, '203.0.113.7') as distributed:
                slow = await login(distributed, password='wrong synthetic input')
                assert slow.status_code == 429 and 1 <= int(slow.headers['retry-after']) <= 20
                await sql(service, "UPDATE identity_pressure SET touched=touched-interval '21 seconds' WHERE axis='login'")
                assert (await login(distributed)).status_code == 200
            await sql(service, "UPDATE identity_pressure SET credit=0,touched=clock_timestamp() WHERE axis='global' AND lane='login'")
            async with client(app, '203.0.113.8') as fresh:
                assert (await login(fresh, 'unknown-name')).status_code == 429
                assert (await fresh.get('/api/healthz')).status_code == 200
    asyncio.run(run())


def test_high_cardinality_overflow_and_bounded_expiry_work(target):
    async def run():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            # Fill exact space using independent SQL fixture rows; exercise the product overflow path.
            for axis in pressure.AXES['login']:
                if axis.capacity:
                    await sql(service, """
                        INSERT INTO identity_pressure(lane, axis, key, credit, touched)
                        SELECT 'login', :axis, sha256(int4send(i)), 1, clock_timestamp()
                        FROM generate_series(1, :max) AS i
                    """, {'axis': axis.name, 'max': axis.capacity})
            for i in range(10):
                async with client(app, f'203.0.113.{i+1}') as hostile:
                    assert (await login(hostile, f'not-found-{i}')).status_code in {401, 429}
            assert dict(await sql(service, "SELECT axis, count(*) FROM identity_pressure WHERE lane='login' GROUP BY axis")) == {
                axis.name: axis.capacity+1 for axis in pressure.AXES['login']}
            assert await sql(service, "SELECT count(*) FROM identity_pressure WHERE lane='login' AND octet_length(key) NOT IN (0,32)") == [(0,)]
            before = (await sql(service, "UPDATE identity_pressure SET touched=clock_timestamp()-interval '601 seconds' WHERE lane='login' RETURNING 1"))
            assert (await login(browser, 'Ω'*500)).status_code == 401
            after = (await sql(service, "SELECT count(*) FROM identity_pressure WHERE lane='login'"))[0][0]
            assert len(before)-pressure.CLEANUP_BATCH <= after <= len(before)-pressure.CLEANUP_BATCH+4
    asyncio.run(run())


def owned_docker(*args):
    result = dev.run(['docker', *args], check=False, capture=True, timeout=25)
    if result.returncode:
        pytest.fail('disposable PostgreSQL operation failed', pytrace=False)


def test_db_unavailable_denies_cookie_and_real_logout_revocation(target):
    async def run():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            valid = await login(browser)
            assert valid.status_code == 200
            csrf = valid.json()['session']['csrf']
            container, _ = target[2]
            assert dev.managed_postgres(dev.TEST_PROJECT) == target[2]
            try:
                owned_docker('stop', '--time', '5', container)
                attempt = await post(browser, '/logout', {}, csrf=csrf)
                assert attempt.status_code == 503 and 'set-cookie' not in attempt.headers
                assert (await login(browser)).status_code == 503
                assert (await browser.get('/api/healthz')).status_code == 200
                assert (await browser.get(PREFIX+'/account')).status_code == 503
            finally:
                owned_docker('start', container)
            deadline = time.monotonic() + 10
            while (await browser.get('/api/readyz')).status_code != 200:
                assert time.monotonic() < deadline
                await asyncio.sleep(.1)
            assert (await browser.get(PREFIX+'/account')).status_code == 200
            assert (await post(browser, '/logout', {}, csrf=csrf)).status_code == 204
            assert (await browser.get(PREFIX+'/account')).status_code == 401
            assert (await login(browser)).status_code == 200
    asyncio.run(run())


@pytest.mark.parametrize('first_commit', [True, False])
def test_product_canonical_unique_index_wait_and_single_winner(target, first_commit):
    async def run():
        async with rig(target) as (service, _, app):
            keys = ['Case-Key-01', 'CASE-key-01']
            actors = [uuid.uuid4(), uuid.uuid4()]
            insert = "INSERT INTO identity_account(id, login, platform_role) VALUES (:id,:login,'user')"
            async with service.engine.connect() as connection:
                tx = await connection.begin()
                await connection.execute(text(insert), {'id': actors[0], 'login': crypto.canonical_login(keys[0])})
                waiter = asyncio.create_task(sql(service, insert, {'id': actors[1], 'login': crypto.canonical_login(keys[1])}))
                try:
                    await wait_blocked(service)
                finally:
                    await (tx.commit() if first_commit else tx.rollback())
                if first_commit:
                    with pytest.raises(DBAPIError) as exc:
                        await waiter
                    assert exc.value.orig.sqlstate == '23505'
                else:
                    assert await waiter == 1
                assert await sql(service, 'SELECT id, login FROM identity_account') == [(actors[0 if first_commit else 1], 'case-key-01')]
                install, _ = await service.operator_status()
                with pytest.raises(Denied):
                    await service.arm(install, uuid.uuid4(), 'initial-setup')
    asyncio.run(run())


@pytest.mark.parametrize('fault', ['missing-claim', 'missing-receipt', 'mismatched-receipt'])
def test_bootstrap_partial_authority_quarantines_operator_and_setup(target, fault):
    async def run():
        async with rig(target) as (service, browser, _):
            install, proof = await arm(service)
            commands = {
                'missing-claim': 'DELETE FROM identity_bootstrap',
                'missing-receipt': "DELETE FROM identity_audit WHERE action='arm'",
                'mismatched-receipt': 'UPDATE identity_bootstrap SET arm_id=gen_random_uuid()',
            }
            await sql(service, commands[fault])
            with pytest.raises(crypto.Unavailable):
                await service.operator_status()
            for reason in ('initial-setup', 'replace-proof'):
                with pytest.raises(crypto.Unavailable):
                    await service.arm(install, uuid.uuid4(), reason)
            assert (await post(browser, '/setup', setup_fields(proof))).status_code == 503
            assert await sql(service, 'SELECT count(*) FROM identity_account') == [(0,)]
    asyncio.run(run())


def test_unbound_runtime_cannot_dispatch_kdf_from_either_directory(target, tmp_path, monkeypatch):
    async def run():
        async with rig(target) as (service, browser, _):
            second = tmp_path / 'other-runtime'
            second.mkdir(mode=0o700)
            standby = make_app((target[0], second, *target[2:]))
            launched = []
            def dispatch(*args):
                launched.append(True)
                return False
            monkeypatch.setattr(crypto, 'verify', dispatch)
            async with standby.router.lifespan_context(standby), client(standby) as other:
                assert [reply.status_code for reply in await asyncio.gather(login(browser), login(other))] == [401, 401]
                assert launched == []
                assert await sql(service, 'SELECT count(*) FROM identity_pressure') == [(0,)]
    asyncio.run(run())


def test_operational_verify_error_is_unavailable_for_real_and_dummy(target, monkeypatch):
    from argon2.exceptions import VerificationError
    from unittest.mock import Mock

    async def run():
        async with rig(target) as (service, browser, _):
            await initialized(service, browser)
            monkeypatch.setattr(crypto, 'HASHER', Mock(verify=Mock(side_effect=VerificationError('synthetic resource error'))))
            for username in ('admin-01', 'unknown-01'):
                answer = await login(browser, username)
                assert answer.status_code == 503 and answer.json() == {'status': 'temporarily-unavailable'}
                assert 'set-cookie' not in answer.headers
            assert await sql(service, 'SELECT count(*) FROM identity_session') == [(0,)]
    asyncio.run(run())


def test_real_postgres_lock_timeout_fails_closed_then_recovers(target, caplog, monkeypatch):
    async def run():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            assert (await login(browser)).status_code == 200
            async with service.engine.begin() as locker:
                await locker.execute(text('SELECT id FROM identity_account FOR UPDATE'))
                pending = asyncio.create_task(browser.get(PREFIX+'/account'))
                await wait_blocked(service)
                assert (await browser.get('/api/healthz')).status_code == 200
                failure = await asyncio.wait_for(pending, 2)
                assert failure.status_code == 503 and failure.json() == {'status': 'temporarily-unavailable'}
                assert 'set-cookie' not in failure.headers
            assert 'SQLSTATE 55P03' in caplog.text
            assert (await browser.get(PREFIX+'/account')).status_code == 200
            calls = []
            verify = crypto.verify
            def observed_verify(*args):
                calls.append(True)
                return verify(*args)
            monkeypatch.setattr(crypto, 'verify', observed_verify)
            async with client(app, '192.0.2.50') as new_device:
                async with service.engine.begin() as locker:
                    await locker.execute(text("SELECT lane FROM identity_limit_lane WHERE lane='login' FOR UPDATE"))
                    waiting = asyncio.create_task(login(new_device))
                    await wait_blocked(service)
                    failure = await asyncio.wait_for(waiting, 2)
                    assert failure.status_code == 503 and not calls and 'set-cookie' not in failure.headers
                assert (await login(new_device)).status_code == 200 and calls == [True]
    asyncio.run(run())


def test_observed_bootstrap_freshness_and_idle_expiry_survive_clock_rollback_and_restart(target, monkeypatch):
    from datetime import timedelta
    from backend.app.identity.service import Identity

    simulated = None
    real_time = Identity.database_time

    async def sampled(connection):
        return simulated if simulated is not None else await real_time(connection)

    monkeypatch.setattr(Identity, 'database_time', staticmethod(sampled))

    async def run():
        nonlocal simulated
        async with rig(target) as (service, browser, _):
            install, proof = await arm(service)
            expires = (await sql(service, 'SELECT expires_at FROM identity_bootstrap'))[0][0]
            simulated = expires + timedelta(seconds=1)
            assert (await post(browser, '/setup', setup_fields(proof))).status_code == 400
            assert await sql(service, 'SELECT observed_at FROM identity_clock') == [(simulated,)]
        simulated = expires - timedelta(seconds=1)
        async with rig(target) as (service, browser, _):
            assert (await post(browser, '/setup', setup_fields(proof))).status_code == 503
            assert await sql(service, 'SELECT count(*) FROM identity_account') == [(0,)]
            simulated = expires + timedelta(seconds=2)
            proof = await service.arm(install, uuid.uuid4(), 'replace-proof')
            assert (await post(browser, '/setup', setup_fields(proof))).status_code == 204
            assert (await login(browser)).status_code == 200
            token = browser.cookies[COOKIE]
            fresh, idle = (await sql(service, 'SELECT fresh_until, idle_until FROM identity_session'))[0]
            simulated = fresh + timedelta(seconds=1)
            assert (await browser.get(PREFIX+'/account')).json()['session']['fresh'] is False
            assert await sql(service, 'SELECT observed_at FROM identity_clock') == [(simulated,)]
        async with rig(target) as (service, browser, _):
            browser.cookies.set(COOKIE, token, domain='127.0.0.1')
            simulated = fresh - timedelta(seconds=1)
            assert (await browser.get(PREFIX+'/account')).status_code == 503
            simulated = fresh + timedelta(seconds=2)
            assert (await browser.get(PREFIX+'/account')).json()['session']['fresh'] is False
            simulated = idle + timedelta(seconds=1)
            assert (await browser.get(PREFIX+'/account')).status_code == 401
        async with rig(target) as (service, browser, _):
            browser.cookies.set(COOKIE, token, domain='127.0.0.1')
            simulated = idle - timedelta(seconds=1)
            assert (await browser.get(PREFIX+'/account')).status_code == 503
            simulated = idle + timedelta(seconds=2)
            assert (await browser.get(PREFIX+'/account')).status_code == 401
    asyncio.run(run())


def test_account_response_denied_if_logout_wins_before_handoff(target, monkeypatch):
    async def run():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            csrf = (await login(browser)).json()['session']['csrf']
            paused, release = asyncio.Event(), asyncio.Event()
            observe = service.observe

            async def delay(key, handoff):
                paused.set()
                await release.wait()
                return await observe(key, handoff)

            monkeypatch.setattr(service, 'observe', delay)
            pending = asyncio.create_task(browser.get(PREFIX+'/account'))
            try:
                await asyncio.wait_for(paused.wait(), 2)
                assert (await post(browser, '/logout', {}, csrf=csrf)).status_code == 204
            finally:
                release.set()
            assert (await pending).json() == {'status': 'not-authenticated'}
    asyncio.run(run())


def test_account_body_is_handed_off_while_authority_is_locked(target):
    async def run():
        async with rig(target) as (service, browser, app):
            await initialized(service, browser)
            result = await login(browser)
            csrf = result.json()['session']['csrf']
            # Warm an independent PostgreSQL connection before the 50 ms handoff.
            async with service.engine.connect() as competitor:
                await competitor.execute(text('SELECT 1'))
                await competitor.commit()
                checked = False

                async def instrument(scope, receive, send):
                    async def at_server(message):
                        nonlocal checked
                        if scope['path'] == PREFIX+'/account' and message['type'] == 'http.response.body':
                            with pytest.raises(DBAPIError) as conflict:
                                await competitor.execute(text('SELECT id FROM identity_account FOR UPDATE NOWAIT'))
                            assert conflict.value.orig.sqlstate == '55P03'
                            await competitor.rollback()
                            checked = True
                        await send(message)
                    await app(scope, receive, at_server)

                async with client(instrument) as observed:
                    observed.cookies.set(COOKIE, browser.cookies[COOKIE], domain='127.0.0.1')
                    assert (await observed.get(PREFIX+'/account')).status_code == 200
                assert checked
            assert (await post(browser, '/logout', {}, csrf=csrf)).status_code == 204
            assert (await browser.get(PREFIX+'/account')).status_code == 401
    asyncio.run(run())


def test_overflow_debit_survives_exact_bucket_cleanup_and_refill(target, monkeypatch):
    monkeypatch.setitem(pressure.AXES, 'login', (pressure.Axis('pair', 2, 1/20, 1),))

    async def run():
        async with rig(target) as (service, browser, _):
            await initialized(service, browser)
            assert (await login(browser, 'old-exact')).status_code == 401
            for _ in range(2):
                assert (await login(browser, 'overflow-user')).status_code == 401
            await sql(service, "UPDATE identity_pressure SET touched=touched-interval '601 seconds' WHERE lane='login' AND octet_length(key)>0")
            assert (await login(browser, 'overflow-user')).status_code == 429
            assert await sql(service, "SELECT octet_length(key) FROM identity_pressure WHERE lane='login'") == [(0,)]
            await sql(service, "UPDATE identity_pressure SET touched=touched-interval '41 seconds' WHERE lane='login'")
            assert (await login(browser, 'overflow-user')).status_code == 401
            assert await sql(service, "SELECT octet_length(key) FROM identity_pressure WHERE lane='login' ORDER BY key") == [(0,), (32,)]
    asyncio.run(run())


def test_managed_profile_quarantine_blocks_http(target, monkeypatch):
    async def run():
        await migrate.upgrade(target[0], migration_config())
        monkeypatch.setenv('RAG_IDENTITY_PROFILE', 'managed-test')
        monkeypatch.setenv('RAG_IDENTITY_ORIGIN', ORIGIN)
        monkeypatch.setenv('RAG_IDENTITY_QUARANTINE', '1')
        app = create_app(settings_loader=lambda: target[0])
        async with app.router.lifespan_context(app), client(app) as browser:
            assert (await browser.get('/api/readyz')).status_code == 200
            assert (await login(browser)).status_code == 503
            assert (await browser.get(PREFIX+'/account')).status_code == 503
    asyncio.run(run())


@pytest.mark.parametrize('legacy_state', ['initialized', 'armed'])
def test_upgrade_from_applied_revision_preserves_installation_and_retires_legacy_authority(target, tmp_path, legacy_state):
    async def run():
        old = migration_config()
        base = dev.ROOT / 'backend' / 'migrations'
        scripts = tmp_path / 'legacy-migrations'
        versions = scripts / 'versions'
        versions.mkdir(parents=True)
        (scripts / 'env.py').write_bytes((base / 'env.py').read_bytes())
        for name in ('001_control_plane_baseline.py', '002_identity.py'):
            (versions / name).write_bytes((base / 'versions' / name).read_bytes())
        old.set_main_option('script_location', str(scripts))
        await migrate.upgrade(target[0], old)
        engine = target[0].engine()
        budget = crypto.NativeBudget(target[1])
        actor, receipt = uuid.uuid4(), uuid.uuid4()
        former = crypto.new_token()
        try:
            async with engine.begin() as conn:
                installation = await conn.scalar(text('SELECT id FROM identity_installation'))
                await conn.execute(text('UPDATE identity_installation SET runtime_fence=:scope'), {'scope': budget.fence})
                if legacy_state == 'initialized':
                    await conn.execute(text('UPDATE identity_installation SET initialized_at=clock_timestamp()'))
                    await conn.execute(text("INSERT INTO identity_account(id, login, platform_role) VALUES (:id,'admin-01','admin')"), {'id': actor})
                    phc = await asyncio.to_thread(crypto.HASHER.hash, crypto.password_bytes(PASSWORD, setting=True))
                    await conn.execute(text('INSERT INTO identity_credential(account_id, phc) VALUES (:id,:phc)'), {'id': actor, 'phc': phc})
                    await conn.execute(text("""
                        INSERT INTO identity_session(digest, account_id, auth_epoch, csrf, idle_until, absolute_until, fresh_until)
                        VALUES (:key, :id, 0, :csrf, clock_timestamp()+interval '1 hour',
                                clock_timestamp()+interval '24 hours', clock_timestamp()+interval '10 minutes')
                    """), {'key': crypto.digest(former, 'session'), 'id': actor, 'csrf': crypto.new_token()})
                else:
                    await conn.execute(text("""
                        INSERT INTO identity_bootstrap(singleton, arm_id, proof_digest, armed_at, expires_at)
                        VALUES (true, :receipt, :key, clock_timestamp()-interval '10 seconds', clock_timestamp()+interval '15 minutes')
                    """), {'receipt': receipt, 'key': crypto.digest(former, 'bootstrap')})
                    await conn.execute(text("""
                        INSERT INTO identity_audit (installation_id, action, actor_class, reason, operator_uid, operation_id, outcome)
                        VALUES (:id, 'arm', 'operator', 'initial-setup', :uid, :receipt, 'committed')
                    """), {'id': installation, 'uid': os.getuid(), 'receipt': receipt})
        finally:
            await budget.close()
            await engine.dispose()
        async with rig(target) as (service, browser, _):
            assert (await service.operator_status())[0] == installation
            if legacy_state == 'initialized':
                browser.cookies.set(COOKIE, former, domain='127.0.0.1')
                assert (await browser.get(PREFIX+'/account')).status_code == 401
                reply = await login(browser)
                assert reply.status_code == 200 and reply.json()['account']['id'] == str(actor)
            else:
                assert await service.operator_status(receipt) == (installation, ('arm', 'committed'))
                assert (await post(browser, '/setup', setup_fields(former))).status_code == 400
                replacement = await service.arm(installation, uuid.uuid4(), 'replace-proof')
                assert (await post(browser, '/setup', setup_fields(replacement))).status_code == 204
    asyncio.run(run())


def test_live_session_extension_orders_before_waiting_login_snapshot(target, monkeypatch):
    from datetime import timedelta

    async def run():
        async with rig(target) as (service, browser, _):
            await initialized(service, browser)
            result = await login(browser)
            assert result.status_code == 200
            csrf = result.json()['session']['csrf']
            phc = await asyncio.to_thread(crypto.HASHER.hash, crypto.password_bytes(PASSWORD, setting=True))
            other = uuid.uuid4()
            await sql(service, "INSERT INTO identity_account(id, login, platform_role) VALUES (:id,'other-actor','user')", {'id': other})
            await sql(service, 'INSERT INTO identity_credential(account_id, phc) VALUES (:id,:phc)', {'id': other, 'phc': phc})
            now = (await sql(service, 'SELECT clock_timestamp()'))[0][0]
            deadline = now + timedelta(seconds=10)
            await sql(service, 'UPDATE identity_session SET idle_until=:cutoff', {'cutoff': deadline})
            db = service.db
            updated, release = asyncio.Event(), asyncio.Event()

            @asynccontextmanager
            async def delay_activity_commit():
                async with db() as connection:
                    yield connection
                    if asyncio.current_task().get_name() == 'activity':
                        updated.set()
                        await release.wait()

            async def clock(_):
                return now

            monkeypatch.setattr(service, 'db', delay_activity_commit)
            monkeypatch.setattr(service, 'database_time', clock)
            activity = asyncio.create_task(post(browser, '/activity', {}, csrf=csrf), name='activity')
            waiting = None
            try:
                await asyncio.wait_for(updated.wait(), 2)
                waiting = asyncio.create_task(login(browser, 'other-actor'))
                await wait_blocked(service)
                now = deadline + timedelta(seconds=1)
            finally:
                release.set()
            assert (await activity).status_code == 204
            reply = await waiting
            assert reply.status_code == 401 and 'set-cookie' not in reply.headers
            assert (await browser.get(PREFIX+'/account')).json()['account']['login'] == 'admin-01'
            assert await sql(service, 'SELECT count(*) FROM identity_session') == [(1,)]
    asyncio.run(run())


def test_clock_write_permission_denies_session_issuance_then_recovers(target, caplog):
    async def run():
        async with rig(target) as (service, browser, _):
            await initialized(service, browser)
            await sql(service, 'ALTER TABLE identity_clock ENABLE ROW LEVEL SECURITY')
            await sql(service, 'ALTER TABLE identity_clock FORCE ROW LEVEL SECURITY')
            await sql(service, 'CREATE POLICY fixture_read_clock ON identity_clock FOR SELECT USING (true)')
            await sql(service, 'CREATE POLICY fixture_deny_clock_write ON identity_clock FOR UPDATE USING (true) WITH CHECK (false)')
            failure = await login(browser)
            assert failure.status_code == 503 and failure.json() == {'status': 'temporarily-unavailable'}
            assert 'set-cookie' not in failure.headers and await sql(service, 'SELECT count(*) FROM identity_session') == [(0,)]
            assert 'SQLSTATE 42501' in caplog.text
            await sql(service, 'ALTER TABLE identity_clock DISABLE ROW LEVEL SECURITY')
            assert (await login(browser)).status_code == 200
    asyncio.run(run())
