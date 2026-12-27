"""S02.3 account transitions against synthetic accounts in isolated PostgreSQL."""

import asyncio
import logging
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text

from backend.app import migrate
from backend.app.identity import crypto, pressure
from backend.app.identity.entry import AccountEntry
from backend.app.identity.service import Denied, ExpiredFreshness, Identity, Throttled
from backend.app.schema import migration_config, schema_head
from test_identity_postgres import (
    COOKIE, HEADERS, ORIGIN, PASSWORD, PREFIX, client, initialized, login, make_app, post, pytestmark,
    rig, sql, target, wait_blocked,
)

REPLACEMENT = 'Синтетический новый пароль e\u0301  '
LATER = 'A separate synthetic replacement password'


def registration(proof, username='Invited-01', password=PASSWORD):
    return {'login': username, 'password': password, 'proof': proof}


def change(current=PASSWORD, replacement=REPLACEMENT):
    return {'current_password': current, 'new_password': replacement}


def key(browser, name=COOKIE):
    return crypto.digest(browser.cookies[name], 'session')


async def sign_in(browser, username='admin-01', password=PASSWORD):
    result = await login(browser, username, password)
    assert result.status_code == 200
    return uuid.UUID(result.json()['account']['id']), result.json()['session']['csrf']


async def ordinary(entry, admin, csrf, guest, username='invited-01'):
    invite = await entry.issue_invitation(key(admin), csrf, role='user', bound_login=username)
    assert (await post(guest, '/register', registration(invite.proof, username))).status_code == 204
    return await sign_in(guest, username)


async def end(browser, csrf):
    assert (await post(browser, '/logout', {}, csrf=csrf)).status_code == 204


async def team(service):
    team_id = uuid.uuid4()
    await sql(service, "INSERT INTO identity_team (id, name) VALUES (:id, 'Synthetic team')", {'id': team_id})
    return team_id


async def fail_audit(service, action):
    # Database-level audit failure after the preceding writes, not a mock endpoint.
    assert action in {'invite-redeem', 'recovery-redeem', 'password-change', 'repair-admin'}
    await sql(service, f"ALTER TABLE identity_audit ADD CONSTRAINT fixture_stop_audit CHECK (action <> '{action}')")


async def allow_audit(service):
    await sql(service, "ALTER TABLE identity_audit DROP CONSTRAINT fixture_stop_audit")


def test_invite_policy_atomic_role_team_and_canonical_collision(target, caplog):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            await initialized(service, admin)
            issuer, csrf = await sign_in(admin)
            entry = app.state.identity.entry
            team_id = await team(service)
            for params in ({'role': 'other'}, {'role': 'admin'}, {'role': 'admin', 'bound_login': 'valid', 'lifetime': 3601},
                           {'role': 'user', 'lifetime': 899}, {'role': 'user', 'lifetime': 604801},
                           {'role': 'user', 'team': uuid.uuid4()}):
                with pytest.raises(Denied):
                    await entry.issue_invitation(key(admin), csrf, **params)
            with pytest.raises(Denied):
                await entry.issue_invitation(key(admin), crypto.new_token(), role='user')
            issue = await entry.issue_invitation(key(admin), csrf, role='user', team=team_id)
            payload = registration(issue.proof)
            assert issue.proof not in repr(issue)
            assert await sql(service, '''SELECT digest, closed_as, extract(epoch FROM expires_at-issued_at)
                FROM identity_entry_proof WHERE id=:id''', {'id': issue.id}) == [(crypto.digest(issue.proof, 'invite'), None, 86400)]
            assert (await guest.get(PREFIX+'/register')).status_code == 405
            assert (await guest.get(PREFIX+'/recover')).status_code == 405
            for extra in ({'role': 'admin'}, {'team_id': str(team_id)}, {'target_id': str(issuer)}):
                assert (await post(guest, '/register', {**payload, **extra})).status_code == 400
            for route in ('/invite', '/recovery-issue', '/repair-admin'):
                assert (await post(guest, route, {})).status_code == 404
            assert (await post(guest, '/register', payload, headers={**HEADERS, 'Origin': 'http://127.0.0.1:5173'})).status_code == 403
            collision = await post(guest, '/register', registration(issue.proof, 'ADMIN-01'))
            unknown = await post(guest, '/register', registration(crypto.new_token(), 'Other-01'))
            malformed = await post(guest, '/register', registration('malformed', 'Other-01'))
            assert [(r.status_code, r.json()) for r in (collision, unknown, malformed)] == [(400, {'status': 'entry-unavailable'})]*3
            await fail_audit(service, 'invite-redeem')
            failed = await post(guest, '/register', payload)
            assert failed.status_code == 503
            assert await sql(service, "SELECT count(*) FROM identity_account") == [(1,)]
            assert await sql(service, "SELECT count(*) FROM identity_membership") == [(0,)]
            assert await sql(service, "SELECT closed_as FROM identity_entry_proof WHERE id=:id", {'id': issue.id}) == [(None,)]
            await allow_audit(service)
            result = await post(guest, '/register', payload)
            assert result.status_code == 204 and 'set-cookie' not in result.headers
            assert result.headers['cache-control'] == 'no-store' and result.headers['referrer-policy'] == 'no-referrer'
            assert (await guest.get(PREFIX+'/account')).status_code == 401
            assert (await post(guest, '/register', payload)).json() == collision.json()
            account, user_csrf = await sign_in(guest, 'INVITED-01')
            assert await sql(service, 'SELECT team_id, account_id FROM identity_membership') == [(team_id, account)]
            assert await sql(service, '''SELECT action, actor_id, target_id, assigned_role, team_id
                 FROM identity_audit WHERE proof_id=:id ORDER BY id''', {'id': issue.id}) == [
                    ('invite-issue', issuer, None, 'user', team_id), ('invite-redeem', None, account, None, None)]
            for action in (entry.issue_invitation(key(guest), user_csrf, role='user'),
                           entry.revoke_invitation(key(guest), user_csrf, issue.id),
                           entry.issue_recovery(key(guest), user_csrf, account),
                           entry.revoke_recovery(key(guest), user_csrf, issue.id)):
                with pytest.raises(Denied):
                    await action
            audit = await sql(service, 'SELECT to_jsonb(identity_audit)::text FROM identity_audit')
            for value in (issue.proof, PASSWORD, csrf, user_csrf, admin.cookies[COOKIE], guest.cookies[COOKIE]):
                assert value not in str(audit) and value not in caplog.text and value not in failed.text
    with caplog.at_level(logging.WARNING):
        asyncio.run(run())


def test_invite_freshness_binding_revocation_and_authority_loss(target):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            await initialized(service, admin)
            issuer, csrf = await sign_in(admin)
            entry = app.state.identity.entry
            privileged = await entry.issue_invitation(key(admin), csrf, role='admin', bound_login='SECOND-Admin')
            assert await sql(service, 'SELECT bound_login, extract(epoch FROM expires_at-issued_at) FROM identity_entry_proof') == [('second-admin', 3600)]
            assert (await post(guest, '/register', registration(privileged.proof, 'third-admin'))).status_code == 400
            assert (await post(guest, '/register', registration(privileged.proof, 'SECOND-ADMIN'))).status_code == 204
            second, second_csrf = await sign_in(guest, 'second-admin')
            assert await sql(service, 'SELECT platform_role FROM identity_account WHERE id=:id', {'id': second}) == [('admin',)]
            await sql(service, 'UPDATE identity_session SET fresh_until=clock_timestamp()-interval \'1 second\' WHERE account_id=:id', {'id': issuer})
            with pytest.raises(Denied):
                await entry.issue_invitation(key(admin), csrf, role='admin', bound_login='another-admin')
            retired = await entry.issue_invitation(key(admin), csrf, role='user')
            await entry.revoke_invitation(key(guest), second_csrf, retired.id)
            assert (await post(admin, '/register', registration(retired.proof))).status_code == 400
            team_id = await team(service)
            no_team = await entry.issue_invitation(key(admin), csrf, role='user', team=team_id)
            lost_issuer = await entry.issue_invitation(key(admin), csrf, role='user')
            await sql(service, "UPDATE identity_team SET active=false WHERE id=:id", {'id': team_id})
            await sql(service, "UPDATE identity_team SET active=true WHERE id=:id", {'id': team_id})
            await sql(service, "UPDATE identity_account SET platform_role='user' WHERE id=:id", {'id': issuer})
            await sql(service, "UPDATE identity_account SET platform_role='admin' WHERE id=:id", {'id': issuer})
            for proof in (no_team, lost_issuer):
                assert (await post(guest, '/register', registration(proof.proof))).status_code == 400
                assert await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': proof.id}) == [('revoked',)]
            assert (await post(admin, '/activity', {}, csrf=csrf)).status_code == 401
    asyncio.run(run())


def test_invite_concurrent_claim_and_expiry_after_proof_lock(target, monkeypatch):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as a, client(app, '192.0.2.13') as b:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            entry = app.state.identity.entry
            invite = await entry.issue_invitation(key(admin), csrf, role='user', team=await team(service))
            replies = await asyncio.gather(post(a, '/register', registration(invite.proof, 'first-01')),
                                           post(b, '/register', registration(invite.proof, 'second-01')))
            assert sorted(r.status_code for r in replies) == [204, 400]
            assert await sql(service, 'SELECT count(*) FROM identity_membership') == [(1,)]
            expiring = await entry.issue_invitation(key(admin), csrf, role='user')
            # This negative proof targets expiry ordering, independent of KDF speed.
            async def fast_hash(slot, call, *args):
                assert call == crypto.HASHER.hash
                return crypto.DUMMY
            monkeypatch.setattr(crypto.NativeSlot, 'run', fast_hash)
            await sql(service, "UPDATE identity_entry_proof SET expires_at=clock_timestamp()+interval '400ms' WHERE id=:id", {'id': expiring.id})
            async with service.engine.begin() as hold:
                await hold.execute(text('SELECT id FROM identity_entry_proof WHERE id=:id FOR UPDATE'), {'id': expiring.id})
                waiter = asyncio.create_task(post(a, '/register', registration(expiring.proof, 'late-user')))
                await wait_blocked(service)
                await asyncio.sleep(.42)
            assert (await waiter).status_code == 400
            assert await sql(service, '''SELECT i.observed_at >= p.expires_at FROM identity_clock i
                        CROSS JOIN identity_entry_proof p WHERE p.id=:id''', {'id': expiring.id}) == [(True,)]
            assert await sql(service, "SELECT count(*) FROM identity_account WHERE login='late-user'") == [(0,)]
    asyncio.run(run())


def test_recovery_replacement_revocation_atomic_reset_and_replay(target):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app, '192.0.2.13') as another:
            await initialized(service, admin)
            issuer, csrf = await sign_in(admin)
            entry = app.state.identity.entry
            account, user_csrf = await ordinary(entry, admin, csrf, guest)
            _, other_csrf = await sign_in(another, 'invited-01')
            with pytest.raises(Denied):
                await entry.issue_recovery(key(admin), csrf, issuer)
            first = await entry.issue_recovery(key(admin), csrf, account)
            revoked = await entry.issue_recovery(key(admin), csrf, account)
            await entry.revoke_recovery(key(admin), csrf, revoked.id)
            reset = await entry.issue_recovery(key(admin), csrf, account)
            assert await sql(service, 'SELECT extract(epoch FROM expires_at-issued_at) FROM identity_entry_proof WHERE id=:id',
                             {'id': reset.id}) == [(900,)]
            async with client(app, '192.0.2.14') as outside:
                for stale in (first, revoked):
                    assert (await post(outside, '/recover', registration(stale.proof, password=REPLACEMENT))).status_code == 400
                assert (await post(outside, '/register', registration(reset.proof))).status_code == 400
                assert (await post(outside, '/recover', registration(reset.proof, 'admin-01', REPLACEMENT))).status_code == 400
                await fail_audit(service, 'recovery-redeem')
                payload = registration(reset.proof, 'INVITED-01', REPLACEMENT)
                assert (await post(outside, '/recover', payload)).status_code == 503
                assert (await guest.get(PREFIX+'/account')).status_code == 200
                assert await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': reset.id}) == [(None,)]
                await allow_audit(service)
                async with client(app, '192.0.2.15') as contender:
                    replies = await asyncio.gather(post(outside, '/recover', payload), post(contender, '/recover', payload))
                assert sorted(r.status_code for r in replies) == [204, 400]
                assert all('set-cookie' not in r.headers for r in replies)
                assert (await outside.get(PREFIX+'/account')).status_code == 401
                for browser, csrf_value in ((guest, user_csrf), (another, other_csrf)):
                    assert (await post(browser, '/activity', {}, csrf=csrf_value)).status_code == 401
                assert (await login(outside, 'invited-01')).status_code == 401
                await sign_in(outside, 'invited-01', REPLACEMENT)
                assert (await post(outside, '/recover', payload)).status_code == 400
            assert await sql(service, "SELECT platform_role, active FROM identity_account WHERE id=:id", {'id': account}) == [('user', True)]
            assert await sql(service, "SELECT action, actor_id, target_id FROM identity_audit WHERE proof_id=:id ORDER BY id", {'id': reset.id}) == [
                ('recovery-issue', issuer, account), ('recovery-redeem', None, account)]
            assert (await admin.get(PREFIX+'/account')).status_code == 200
    asyncio.run(run())


def test_recovery_dies_on_authority_change_or_when_stale_admin_issues(target):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app, '192.0.2.13') as outside:
            await initialized(service, admin)
            issuer, csrf = await sign_in(admin)
            entry = app.state.identity.entry
            account, _ = await ordinary(entry, admin, csrf, guest)
            reset = await entry.issue_recovery(key(admin), csrf, account)
            await sql(service, "UPDATE identity_session SET fresh_until=clock_timestamp()-interval '1 second' WHERE account_id=:id", {'id': issuer})
            with pytest.raises(Denied):
                await entry.issue_recovery(key(admin), csrf, account)
            with pytest.raises(Denied):
                await entry.revoke_recovery(key(admin), csrf, reset.id)
            await sql(service, 'UPDATE identity_account SET active=false WHERE id=:id', {'id': issuer})
            await sql(service, 'UPDATE identity_account SET active=true WHERE id=:id', {'id': issuer})
            assert (await post(outside, '/recover', registration(reset.proof))).status_code == 400
            _, csrf = await sign_in(admin)
            new_reset = await entry.issue_recovery(key(admin), csrf, account)
            await sql(service, "UPDATE identity_account SET platform_role='admin' WHERE id=:id", {'id': account})
            await sql(service, "UPDATE identity_account SET platform_role='user' WHERE id=:id", {'id': account})
            assert (await post(outside, '/recover', registration(new_reset.proof))).status_code == 400
            expires = await entry.issue_recovery(key(admin), csrf, account)
            await sql(service, "UPDATE identity_entry_proof SET issued_at=clock_timestamp()-interval '2 minutes', expires_at=clock_timestamp()-interval '1 second' WHERE id=:id", {'id': expires.id})
            assert (await post(outside, '/recover', registration(expires.proof))).status_code == 400
    asyncio.run(run())


def test_password_change_rollback_revoke_all_and_reject_wrong_authority(target, caplog):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.15') as second, client(app, '192.0.2.16') as outside:
            installation = await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            _, second_csrf = await sign_in(second)
            presenting, other = admin.cookies[COOKIE], second.cookies[COOKIE]
            stale_proof = await app.state.identity.entry.operator_recovery(installation, uuid.uuid4(), actor, 'credential-lost')
            assert (await post(outside, '/change-password', change(), csrf=csrf)).status_code == 401
            assert (await post(admin, '/change-password', change())).status_code == 403
            assert (await post(admin, '/change-password', change(), csrf=second_csrf)).status_code == 403
            assert (await post(admin, '/change-password', change(), csrf=csrf, headers={**HEADERS, 'Origin': 'null'})).status_code == 403
            assert (await post(admin, '/change-password', {**change(), 'target': str(actor)}, csrf=csrf)).status_code == 400
            assert (await post(admin, '/change-password', change(replacement='too short'), csrf=csrf)).status_code == 400
            wrong = await post(admin, '/change-password', change(current=LATER), csrf=csrf)
            assert wrong.status_code == 400 and wrong.json() == {'status': 'incorrect-current-password'}
            await fail_audit(service, 'password-change')
            assert (await post(admin, '/change-password', change(), csrf=csrf)).status_code == 503
            assert (await admin.get(PREFIX+'/account')).status_code == 200
            assert (await second.get(PREFIX+'/account')).status_code == 200
            assert await sql(service, "SELECT closed_as FROM identity_entry_proof WHERE id=:id", {'id': stale_proof.id}) == [(None,)]
            await allow_audit(service)
            ok = await post(admin, '/change-password', change(), csrf=csrf)
            assert ok.status_code == 204 and 'Max-Age=0' in ok.headers['set-cookie'] and 'Secure' not in ok.headers['set-cookie']
            for raw in (presenting, other):
                assert (await outside.get(PREFIX+'/account', headers={'Cookie': f'{COOKIE}={raw}'})).status_code == 401
            assert await sql(service, 'SELECT count(*) FROM identity_session') == [(0,)]
            assert await sql(service, 'SELECT auth_epoch FROM identity_account WHERE id=:id', {'id': actor}) == [(1,)]
            assert (await post(outside, '/recover', registration(stale_proof.proof, 'admin-01', LATER))).status_code == 400
            assert (await login(outside)).status_code == 401
            await sign_in(outside, password=REPLACEMENT.replace('e\u0301', 'é'))
            audit = await sql(service, "SELECT actor_id, target_id, outcome, reason FROM identity_audit WHERE action='password-change'")
            assert audit == [(actor, actor, 'committed', 'password-verified')]
            assert not any(v in caplog.text + str(audit) + wrong.text for v in (PASSWORD, REPLACEMENT, csrf, presenting, other))
    asyncio.run(run())


def test_password_and_recovery_races_invalidate_in_flight_login_and_change(target, monkeypatch):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as second, client(app, '192.0.2.13') as third:
            install = await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            _, second_csrf = await sign_in(second)
            entry = app.state.identity.entry
            reset = await entry.operator_recovery(install, uuid.uuid4(), actor, 'credential-lost')
            login_verified, change_verified, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
            actual_run = crypto.NativeSlot.run

            async def gate(slot, function, *args):
                result = await actual_run(slot, function, *args)
                if function is crypto.verify and result is True and not login_verified.is_set():
                    login_verified.set()
                    await release.wait()
                if function is crypto.verify_and_hash and result is not None and not change_verified.is_set():
                    change_verified.set()
                    await release.wait()
                return result

            monkeypatch.setattr(crypto.NativeSlot, 'run', gate)
            in_flight_login = asyncio.create_task(login(third))
            await asyncio.wait_for(login_verified.wait(), 3)
            in_flight_change = asyncio.create_task(post(admin, '/change-password', change(), csrf=csrf))
            await asyncio.wait_for(change_verified.wait(), 3)
            try:
                assert (await post(second, '/change-password', change(replacement=LATER), csrf=second_csrf)).status_code == 204
                assert (await post(second, '/recover', registration(reset.proof, 'admin-01', REPLACEMENT))).status_code == 400
            finally:
                release.set()
            assert (await in_flight_change).status_code == 401
            rejected = await in_flight_login
            assert rejected.status_code == 401 and 'set-cookie' not in rejected.headers
            # Reverse order: the recovery wins while the password change is off-lock.
            _, csrf = await sign_in(admin, password=LATER)
            reset = await entry.operator_recovery(install, uuid.uuid4(), actor, 'credential-compromised')
            release.clear()
            change_verified.clear()
            loser = asyncio.create_task(post(admin, '/change-password', change(current=LATER), csrf=csrf))
            await asyncio.wait_for(change_verified.wait(), 3)
            try:
                assert (await post(second, '/recover', registration(reset.proof, 'admin-01', PASSWORD))).status_code == 204
            finally:
                release.set()
            assert (await loser).status_code == 401
            await sign_in(third)
            assert await sql(service, "SELECT count(*) FROM identity_audit WHERE action='password-change'") == [(1,)]
    asyncio.run(run())


def test_password_change_secure_profile_and_expired_current(target):
    async def run():
        await migrate.upgrade(target[0], migration_config())
        secure = make_app(target, profile='production')
        origin = 'https://identity.test'
        headers = {**HEADERS, 'Origin': origin}
        async with secure.router.lifespan_context(secure), client(secure, origin=origin) as browser:
            service = secure.state.identity.service
            install, _ = await service.operator_status()
            proof = await service.arm(install, uuid.uuid4(), 'initial-setup')
            assert (await post(browser, '/setup', {**registration(proof, 'admin-01'), 'operation_id': str(uuid.uuid4())}, headers=headers)).status_code == 204
            session = await post(browser, '/login', {'login': 'admin-01', 'password': PASSWORD}, headers=headers)
            assert session.status_code == 200 and '__Host-ksrag-session=' in session.headers['set-cookie']
            csrf = session.json()['session']['csrf']
            await sql(service, "UPDATE identity_session SET idle_until=clock_timestamp()-interval '1 second'")
            assert (await post(browser, '/change-password', change(), headers=headers, csrf=csrf)).status_code == 401
            session = await post(browser, '/login', {'login': 'admin-01', 'password': PASSWORD}, headers=headers)
            csrf = session.json()['session']['csrf']
            deny = await post(browser, '/change-password', change(), headers=HEADERS, csrf=csrf)
            assert deny.status_code == 403 and 'set-cookie' not in deny.headers
            ok = await post(browser, '/change-password', change(), headers=headers, csrf=csrf)
            cookie = ok.headers['set-cookie']
            assert ok.status_code == 204 and all(flag in cookie for flag in ('__Host-ksrag-session=', 'Secure', 'HttpOnly', 'SameSite=lax', 'Path=/', 'Max-Age=0'))
            assert 'Domain=' not in cookie
    asyncio.run(run())


def test_operator_recovery_and_offline_admin_repair_rollback_receipts_and_restart(target):
    async def run():
        supplied = crypto.password_bytes(REPLACEMENT, setting=True)
        repair_op = uuid.uuid4()
        async with rig(target) as (service, admin, app), client(app, '192.0.2.13') as recovery:
            install, _ = await service.operator_status()
            entry = app.state.identity.entry
            with pytest.raises(Denied):
                await entry.operator_recovery(install, uuid.uuid4(), uuid.uuid4(), 'credential-lost')
            assert await initialized(service, admin) == install
            actor, csrf = await sign_in(admin)
            with pytest.raises(Denied):
                await entry.operator_recovery(uuid.uuid4(), uuid.uuid4(), actor, 'credential-lost')
            operation = uuid.uuid4()
            reset = await entry.operator_recovery(install, operation, actor, 'credential-lost')
            assert await entry.operator_recovery(install, operation, actor, 'credential-lost') is None
            assert await service.operator_status(operation) == (install, ('recovery-issue', 'committed'))
            with pytest.raises(Denied):
                await entry.operator_recovery(install, operation, uuid.uuid4(), 'credential-lost')
            with pytest.raises(Denied):
                await entry.revoke_recovery(key(admin), csrf, reset.id)
            assert (await post(recovery, '/recover', registration(reset.proof, 'ADMIN-01', REPLACEMENT))).status_code == 204
            assert (await admin.get(PREFIX+'/account')).status_code == 401
            assert (await login(recovery)).status_code == 401
            _, csrf = await sign_in(recovery, password=REPLACEMENT)
            pending = await entry.operator_recovery(install, uuid.uuid4(), actor, 'credential-compromised')
            historical_team = await team(service)
            await sql(service, 'INSERT INTO identity_membership VALUES (:team, :actor)', {'team': historical_team, 'actor': actor})
            # Losing the final administrator is an injected incident, not an ordinary supported operation.
            await sql(service, 'UPDATE identity_account SET active=false WHERE id=:id', {'id': actor})
            with pytest.raises(crypto.Unavailable):
                await entry.repair_administration(install, repair_op, 'no-eligible-admin', 'repair-admin', supplied)
        budget = crypto.NativeBudget(target[1])
        engine = target[0].engine(migration=True)
        service = Identity(engine, schema_head(migration_config()), budget)
        entry = AccountEntry(service)
        try:
            with pytest.raises(Denied):
                await entry.repair_administration(uuid.uuid4(), repair_op, 'no-eligible-admin', 'repair-admin', supplied)
            with pytest.raises(Denied):
                await entry.repair_administration(install, repair_op, 'no-eligible-admin', 'ADMIN-01', supplied)
            await fail_audit(service, 'repair-admin')
            with pytest.raises(crypto.Unavailable):
                await entry.repair_administration(install, repair_op, 'no-eligible-admin', 'repair-admin', supplied)
            assert await service.operator_status(repair_op) == (install, None)
            assert await sql(service, 'SELECT count(*) FROM identity_account') == [(1,)]
            await allow_audit(service)
            repaired = await entry.repair_administration(install, repair_op, 'no-eligible-admin', 'RePair-Admin', supplied)
            assert repaired != actor
            assert await entry.repair_administration(install, repair_op, 'no-eligible-admin', 'repair-admin', supplied) == repaired
            with pytest.raises(Denied):
                await entry.repair_administration(install, uuid.uuid4(), 'no-eligible-admin', 'second-repair', supplied)
            assert await sql(service, "SELECT actor_class, operator_uid IS NOT NULL, target_id, reason FROM identity_audit WHERE action='repair-admin'") == [
                ('operator', True, repaired, 'no-eligible-admin')]
            await sql(service, "UPDATE identity_audit SET occurred_at=clock_timestamp()-interval '91 days'")
            await service.prune(install)
            assert await service.operator_status(repair_op) == (install, ('repair-admin', 'committed'))
            assert await service.operator_status(operation) == (install, ('recovery-issue', 'committed'))
            assert await entry.operator_recovery(install, operation, actor, 'credential-lost') is None
            assert await sql(service, "SELECT target_id FROM identity_operator_receipt WHERE action='repair-admin'") == [(repaired,)]
            assert await sql(service, "SELECT count(*) FROM identity_audit WHERE action='setup'") == [(1,)]
            assert await service.operator_status() == (install, 'initialized')
            assert await sql(service, 'SELECT team_id, account_id FROM identity_membership') == [(historical_team, actor)]
            assert await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': pending.id}) == [('revoked',)]
            assert await sql(service, 'SELECT count(*) FROM identity_session') == [(0,)]
            assert await sql(service, 'SELECT count(*) FROM identity_bootstrap') == [(0,)]
        finally:
            await engine.dispose()
            await budget.close()
        async with rig(target) as (_, browser, _):
            assert (await browser.get(PREFIX+'/account')).status_code == 401
            assert (await login(browser, 'admin-01', REPLACEMENT)).status_code == 401
            assert (await sign_in(browser, 'REPAIR-ADMIN', REPLACEMENT))[0] == repaired
    asyncio.run(run())


def test_invalid_proof_and_admitted_consumption_have_separate_budgets(target, monkeypatch):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            entry = app.state.identity.entry
            invite = await entry.issue_invitation(key(admin), csrf, role='user')
            for lane in ('invalid-proof', 'invite', 'issue'):
                monkeypatch.setitem(pressure.AXES, lane, (pressure.Axis('global', 1, .001, 0),))
            hashes = 0
            actual_run = crypto.NativeSlot.run

            async def counted(slot, function, *args):
                nonlocal hashes
                hashes += 1
                return await actual_run(slot, function, *args)

            monkeypatch.setattr(crypto.NativeSlot, 'run', counted)
            assert (await post(guest, '/register', registration('not-a-proof'))).status_code == 400
            denied = await post(guest, '/recover', registration(crypto.new_token()))
            assert denied.status_code == 429 and denied.headers['retry-after'] == '20'
            assert hashes == 0
            assert (await post(guest, '/register', registration(invite.proof))).status_code == 204
            another = await entry.issue_invitation(key(admin), csrf, role='user')
            assert (await post(guest, '/register', registration(another.proof, 'other-user'))).status_code == 429
            assert hashes == 1
            # The previous issue installed a row with remaining credit, clamped to the new burst.
            with pytest.raises(Throttled):
                await entry.issue_invitation(key(admin), csrf, role='user')
    asyncio.run(run())


def test_unarmed_entry_refuses_before_native_work(target, monkeypatch):
    async def no_dispatch(*args):
        pytest.fail('uninitialized entry dispatched native credential work')

    monkeypatch.setattr(crypto.NativeSlot, 'run', no_dispatch)

    async def run():
        async with rig(target) as (service, guest, _):
            for route in ('/register', '/recover'):
                for proof in (crypto.new_token(), 'invalid'):
                    assert (await post(guest, route, registration(proof))).status_code == 400
            assert await sql(service, 'SELECT count(*) FROM identity_pressure') == [(0,)]
    asyncio.run(run())


@pytest.mark.parametrize('action', ['invite', 'recovery'])
def test_expired_admin_freshness_persists_after_restart_and_clock_regression(target, monkeypatch, action):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            account, _ = await ordinary(app.state.identity.entry, admin, csrf, guest)
            raw = admin.cookies[COOKIE]
            old = (await sql(service, 'SELECT observed_at FROM identity_clock'))[0][0]
            deadline = (await sql(service, "UPDATE identity_session SET fresh_until=clock_timestamp()+interval '30ms' "
                                  "WHERE digest=:digest RETURNING fresh_until", {'digest': key(admin)}))[0][0]
            await asyncio.sleep(.065)

            async def issue(entry, token):
                if action == 'invite':
                    return await entry.issue_invitation(token, csrf, role='admin', bound_login='other-admin')
                return await entry.issue_recovery(token, csrf, account)

            with pytest.raises(ExpiredFreshness):
                await issue(app.state.identity.entry, key(admin))
            assert (await sql(service, 'SELECT observed_at FROM identity_clock'))[0][0] >= deadline
        async with rig(target) as (service, admin, app):
            assert old < deadline
            async def regressed(connection):
                return old + (deadline - old) / 2
            monkeypatch.setattr(service, 'database_time', regressed)
            with pytest.raises(crypto.Unavailable):
                await issue(app.state.identity.entry, crypto.digest(raw, 'session'))
    asyncio.run(run())


@pytest.mark.parametrize('fault', ['missing-setup', 'no-account-history', 'bootstrap-reopened'])
def test_repair_refuses_inconsistent_installation(target, monkeypatch, fault):
    async def run():
        async with rig(target) as (service, admin, _):
            install = await initialized(service, admin)
            if fault == 'missing-setup':
                await sql(service, "DELETE FROM identity_audit WHERE action='setup'")
                await sql(service, 'UPDATE identity_account SET active=false')
            elif fault == 'no-account-history':
                # Simulated incomplete restore, not an available product operation.
                # This test models restoration of the identity tables only.
                # Temporarily bypass the legacy-history guard on empty fixture tables
                # as the backup owner would; leave it installed for the invocation.
                protected = ('model_gateway_operation', 'model_gateway_reservation',
                             'model_gateway_reconciliation', 'model_egress_approval')
                async with service.db() as db:
                    for table in protected:
                        assert await db.scalar(text(f'SELECT count(*) FROM {table}')) == 0
                        await db.execute(text(f'ALTER TABLE {table} DISABLE TRIGGER model_r1_legacy_readonly'))
                    await db.execute(text('TRUNCATE identity_account CASCADE'))
                    for table in protected:
                        await db.execute(text(f'ALTER TABLE {table} ENABLE TRIGGER model_r1_legacy_readonly'))
            else:
                await sql(service, """INSERT INTO identity_bootstrap(singleton,arm_id,proof_digest,armed_at,expires_at)
                          VALUES (true, gen_random_uuid(), :digest, clock_timestamp(), clock_timestamp()+interval '1 minute')""",
                          {'digest': crypto.digest(crypto.new_token(), 'bootstrap')})
        async with target[0].engine(migration=True).connect() as probe:
            assert await probe.scalar(text('SELECT initialized_at IS NOT NULL FROM identity_installation'))
            engine = probe.engine
        budget = crypto.NativeBudget(target[1])
        try:
            async def no_dispatch(*args):
                pytest.fail('inconsistent installation dispatched native credential work')
            monkeypatch.setattr(crypto.NativeSlot, 'run', no_dispatch)
            service = Identity(engine, schema_head(migration_config()), budget)
            with pytest.raises(crypto.Unavailable):
                await AccountEntry(service).repair_administration(install, uuid.uuid4(), 'no-eligible-admin',
                                                                  'repair-admin', crypto.password_bytes(PASSWORD, setting=True))
            assert await sql(service, "SELECT count(*) FROM identity_operator_receipt") == [(0,)]
        finally:
            await engine.dispose()
            await budget.close()
    asyncio.run(run())


@pytest.mark.parametrize('fault', ['credential-before-reset', 'other-session-before-change', 'pressure-before-issue'])
def test_deadlines_rechecked_after_actual_database_wait_and_undo_writes(target, monkeypatch, fault):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as second:
            install = await initialized(service, admin)
            account, csrf = await sign_in(admin)
            _, other_csrf = await sign_in(second)
            entry = app.state.identity.entry
            reset = await entry.operator_recovery(install, uuid.uuid4(), account, 'credential-lost')
            phc = (await sql(service, 'SELECT phc FROM identity_credential'))[0][0]
            if fault == 'credential-before-reset':
                async def precomputed(slot, function, *args):
                    assert function == crypto.HASHER.hash
                    return crypto.DUMMY
                monkeypatch.setattr(crypto.NativeSlot, 'run', precomputed)
                update = "UPDATE identity_entry_proof SET expires_at=clock_timestamp()+interval '475ms' WHERE id=:proof"
                lock = 'SELECT account_id FROM identity_credential WHERE account_id=:account FOR UPDATE'
                call = post(second, '/recover', registration(reset.proof, 'admin-01', REPLACEMENT))
                expect = 400
            elif fault == 'other-session-before-change':
                async def precomputed(slot, function, *args):
                    assert function is crypto.verify_and_hash
                    return crypto.DUMMY
                monkeypatch.setattr(crypto.NativeSlot, 'run', precomputed)
                update = "UPDATE identity_session SET idle_until=clock_timestamp()+interval '475ms' WHERE digest=:presenting"
                lock = 'SELECT digest FROM identity_session WHERE digest=:other FOR UPDATE'
                call = post(admin, '/change-password', change(), csrf=csrf)
                expect = 401
            else:
                update = "UPDATE identity_session SET fresh_until=clock_timestamp()+interval '475ms' WHERE digest=:presenting"
                lock = "SELECT lane FROM identity_limit_lane WHERE lane='issue' FOR UPDATE"
                call = entry.issue_invitation(key(admin), csrf, role='admin', bound_login='fresh-required')
                expect = None
            inputs = {'proof': reset.id, 'account': account, 'presenting': key(admin), 'other': key(second)}
            async with service.engine.begin() as hold:
                await hold.execute(text(lock), inputs)
                await sql(service, update, inputs)
                waiter = asyncio.create_task(call)
                await wait_blocked(service)
                await asyncio.sleep(.49)
            if expect is None:
                with pytest.raises(ExpiredFreshness):
                    await waiter
            else:
                assert (await waiter).status_code == expect
            assert await sql(service, 'SELECT phc FROM identity_credential') == [(phc,)]
            assert await sql(service, "SELECT purpose, closed_as FROM identity_entry_proof") == [('recovery', None)]
            assert await sql(service, "SELECT count(*) FROM identity_audit WHERE action IN "
                                      "('invite-issue','recovery-redeem','password-change')") == [(0,)]
            assert (await post(second, '/activity', {}, csrf=other_csrf)).status_code == 204
    asyncio.run(run())


@pytest.mark.parametrize('action', ['login', 'logout', 'reauthenticate'])
def test_existing_account_first_audit_does_not_conflict_with_installation_fence(target, monkeypatch, action):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            install = await initialized(service, admin)
            account, csrf = await sign_in(admin)
            reached, release = asyncio.Event(), asyncio.Event()
            original = service.audit

            async def gate(connection, installation, event, *args, **kwargs):
                if event == action:
                    reached.set()
                    await release.wait()
                return await original(connection, installation, event, *args, **kwargs)

            monkeypatch.setattr(service, 'audit', gate)
            if action == 'login':
                command = login(guest)
            elif action == 'logout':
                command = post(admin, '/logout', {}, csrf=csrf)
            else:
                command = post(admin, '/reauthenticate', {'password': PASSWORD}, csrf=csrf)
            first = asyncio.create_task(command)
            await asyncio.wait_for(reached.wait(), 3)
            entry = app.state.identity.entry
            second = asyncio.create_task(entry.operator_recovery(install, uuid.uuid4(), account, 'credential-lost'))
            try:
                await wait_blocked(service)
            finally:
                release.set()
            assert (await first).status_code == (204 if action == 'logout' else 200)
            assert (await second).id
    asyncio.run(run())


@pytest.mark.parametrize('action,lane', [('register', 'invite'), ('recover', 'recovery')])
def test_expired_open_proof_is_cheap_and_never_resurrects(target, monkeypatch, action, lane):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            install = await initialized(service, admin)
            account, csrf = await sign_in(admin)
            entry = app.state.identity.entry
            if lane == 'invite':
                expired = await entry.issue_invitation(key(admin), csrf, role='user')
                current = await entry.issue_invitation(key(admin), csrf, role='user')
                valid_login = 'new-user'
            else:
                expired = await entry.operator_recovery(install, uuid.uuid4(), account, 'credential-lost')
                ordinary_id, _ = await ordinary(entry, admin, csrf, guest)
                current = await entry.issue_recovery(key(admin), csrf, ordinary_id)
                valid_login = 'invited-01'
            deadline = (await sql(service, "UPDATE identity_entry_proof SET expires_at=clock_timestamp()+interval '30ms' "
                                  "WHERE id=:id RETURNING expires_at", {'id': expired.id}))[0][0]
            await asyncio.sleep(.065)
            actual_run = crypto.NativeSlot.run
            native = 0

            async def counted(slot, function, *args):
                nonlocal native
                native += 1
                return await actual_run(slot, function, *args)

            monkeypatch.setattr(crypto.NativeSlot, 'run', counted)
            assert (await post(guest, '/'+action, registration(expired.proof, 'admin-01'))).status_code == 400
            assert native == 0
            assert await sql(service, 'SELECT count(*) FROM identity_pressure WHERE lane=:lane', {'lane': lane}) == [(0,)]
            assert (await sql(service, 'SELECT observed_at FROM identity_clock'))[0][0] >= deadline
            assert (await post(guest, '/'+action, registration(current.proof, valid_login))).status_code == 204
            assert native == 1
        async with rig(target) as (service, guest, _):
            async def regressed(connection):
                return deadline - timedelta(milliseconds=10)
            monkeypatch.setattr(service, 'database_time', regressed)
            assert (await post(guest, '/'+action, registration(expired.proof, 'admin-01'))).status_code == 503
            assert native == 1
    asyncio.run(run())


def test_post_wait_expiry_persists_the_exact_observation_across_restart(target, monkeypatch):
    async def run():
        async with rig(target) as (service, admin, app):
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            raw = admin.cookies[COOKIE]
            live = (await sql(service, 'SELECT observed_at FROM identity_clock'))[0][0]
            deadline = live + timedelta(seconds=2)
            await sql(service, 'UPDATE identity_session SET fresh_until=:deadline', {'deadline': deadline})
            sampled = deadline + timedelta(milliseconds=1)
            clock = iter((live, sampled, deadline - timedelta(milliseconds=1)))

            async def controlled(connection):
                return next(clock)

            monkeypatch.setattr(service, 'database_time', controlled)
            async with service.engine.begin() as hold:
                await hold.execute(text("SELECT lane FROM identity_limit_lane WHERE lane='issue' FOR UPDATE"))
                waiter = asyncio.create_task(app.state.identity.entry.issue_invitation(key(admin), csrf, role='admin',
                                                                                         bound_login='other-admin'))
                await wait_blocked(service)
            with pytest.raises(ExpiredFreshness):
                await waiter
            assert (await sql(service, 'SELECT observed_at FROM identity_clock'))[0][0] == sampled
            assert await sql(service, 'SELECT count(*) FROM identity_entry_proof') == [(0,)]
            assert await sql(service, "SELECT count(*) FROM identity_audit WHERE action='invite-issue'") == [(0,)]
        async with rig(target) as (service, _, app):
            async def regressed(connection):
                return deadline - timedelta(milliseconds=1)
            monkeypatch.setattr(service, 'database_time', regressed)
            with pytest.raises(crypto.Unavailable):
                await app.state.identity.entry.issue_invitation(crypto.digest(raw, 'session'), csrf, role='admin',
                                                               bound_login='other-admin')
    asyncio.run(run())


def test_production_profile_operator_repair_excludes_second_operator_and_browser(target, monkeypatch, capsys):
    from argparse import Namespace
    from backend.app.identity import operator
    from backend.app.identity.service import Lifetimes
    from backend.app.identity.transport import BrowserPolicy

    async def run():
        async with rig(target) as (service, browser, _):
            install = await initialized(service, browser)
            await sql(service, 'UPDATE identity_account SET active=false')
        entered, release = asyncio.Event(), asyncio.Event()
        original = crypto.NativeSlot.run

        async def hold(slot, fn, *args):
            entered.set()
            await release.wait()
            return await original(slot, fn, *args)

        monkeypatch.setattr(crypto.NativeSlot, 'run', hold)
        monkeypatch.setattr(operator, 'repair_input', lambda installation: (
            'repair-admin', crypto.password_bytes(REPLACEMENT, setting=True)))
        def identity_loader():
            return BrowserPolicy('production', 'https://identity.test'), target[1], Lifetimes()

        def repair(op):
            return operator.operate(Namespace(action='repair-admin', installation=install, operation=op, reason='no-eligible-admin'),
                                    identity_loader=identity_loader, settings_loader=lambda: target[0])

        winner, loser = uuid.uuid4(), uuid.uuid4()
        task = asyncio.create_task(repair(winner))
        await asyncio.wait_for(entered.wait(), 3)
        try:
            with pytest.raises(crypto.Unavailable):
                await repair(loser)
            with pytest.raises(BlockingIOError):
                crypto.NativeBudget(target[1], browser=True)
        finally:
            release.set()
        await task
        output = capsys.readouterr().out
        assert 'No browser session created.' in output and REPLACEMENT not in output
        async with rig(target) as (service, browser, _):
            assert await service.operator_status(winner) == (install, ('repair-admin', 'committed'))
            assert await service.operator_status(loser) == (install, None)
            assert await sql(service, 'SELECT count(*) FROM identity_session') == [(0,)]
            await sign_in(browser, 'REPAIR-ADMIN', REPLACEMENT)
    asyncio.run(run())
