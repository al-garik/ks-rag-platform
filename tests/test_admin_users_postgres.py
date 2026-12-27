"""S03.1 administrator operations; isolated PostgreSQL and real identity transport."""

import asyncio
import uuid
from time import monotonic
from datetime import timedelta

from sqlalchemy import text

import pytest

from backend.app.identity import crypto
from backend.app.identity.entry import AccountEntry
from test_account_entry_postgres import key, ordinary, sign_in
from test_identity_postgres import COOKIE, HEADERS, PASSWORD, PREFIX, client, initialized, login, post, pytestmark, rig, sql, target
from test_user_profile_postgres import PROFILE

USERS = '/admin/users'
SEARCH = dict(search='', after='', role='', state='')


async def detail(browser, target):
    reply = await browser.get(f'{PREFIX}{USERS}/{target}')
    assert reply.status_code == 200 and reply.headers['cache-control'] == 'no-store'
    return reply.json()


async def command(browser, account, csrf, action, version='0'):
    return await post(browser, f'{USERS}/{account}', {'command': action, 'version': version}, csrf=csrf)


def test_ordinary_and_unauthenticated_denied_for_every_admin_action(target):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app) as anonymous:
            await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            guest_id, guest_csrf = await ordinary(app.state.identity.entry, admin, csrf, guest)
            for browser, csrf_token, status in ((guest, guest_csrf, 403), (anonymous, guest_csrf, 401)):
                assert (await post(browser, USERS, SEARCH, csrf=csrf_token)).status_code == status
                assert (await browser.get(f'{PREFIX}{USERS}/{actor}')).status_code == status
                assert (await browser.get(f'{PREFIX}{USERS}/{uuid.uuid4()}')).status_code == status
                for selected_id in (actor, guest_id):
                    for action in ('make-admin', 'make-user', 'disable', 'enable', 'revoke-sessions'):
                        assert (await command(browser, selected_id, csrf_token, action)).status_code == status
            assert (await post(admin, USERS, SEARCH, csrf=guest_csrf)).status_code == 403
            assert (await post(admin, USERS, SEARCH, csrf=csrf, headers={**HEADERS, 'Origin': 'http://127.0.0.1:5173'})).status_code == 403
            assert (await command(admin, guest_id, guest_csrf, 'disable')).status_code == 403
            for extra in ({'login': 'other-login'}, {'target': str(actor)}, {'role': 'other'}, {'actor': str(guest_id)}):
                assert (await post(admin, f'{USERS}/{guest_id}', {'command': 'make-admin', 'version': '0', **extra}, csrf=csrf)).status_code == 400
            assert (await command(admin, guest_id, csrf, 'impersonate')).status_code == 400
            assert (await command(admin, guest_id, csrf, 'disable', '9'*100)).status_code == 400
            assert (await command(admin, uuid.uuid4(), csrf, 'disable')).status_code == 404
            assert (await admin.get(f'{PREFIX}{USERS}/not-an-id')).status_code == 400
            assert not (await detail(admin, guest_id))['audit']
            snapshot = await detail(admin, actor)
            assert snapshot['user']['role'] == 'admin' and snapshot['user']['active']
            assert (await guest.get(PREFIX+'/account')).status_code == 200
    asyncio.run(run())


def test_admin_search_pagination_profiles_and_restart(target):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            installation = await initialized(service, admin)
            administrator, csrf = await sign_in(admin)
            guest_id, guest_csrf = await ordinary(app.state.identity.entry, admin, csrf, guest)
            assert (await post(guest, '/profile', PROFILE, csrf=guest_csrf)).status_code == 204
            async with service.db() as conn:
                for index in range(22):
                    await AccountEntry.create_account(conn, f'page-{index:02d}', 'user', crypto.DUMMY)
            first = (await post(admin, USERS, SEARCH, csrf=csrf)).json()
            assert len(first['users']) == 20 and first['next'] == 'page-17'
            assert [row['login'] for row in first['users'][:3]] == ['admin-01', 'invited-01', 'page-00']
            tail = (await post(admin, USERS, {**SEARCH, 'after': first['next']}, csrf=csrf)).json()
            assert [row['login'] for row in tail['users']] == ['page-18', 'page-19', 'page-20', 'page-21']
            assert tail['next'] is None
            for term in ('ёлка', 'synthetic+profile', 'INVITED'):
                result = await post(admin, USERS, {**SEARCH, 'search': term}, csrf=csrf)
                assert result.status_code == 200
                rows = result.json()['users']
                assert [row['id'] for row in rows] == [str(guest_id)]
                assert set(rows[0]['profile']) == {'display_name', 'avatar_icon', 'avatar_color'}
            for filters in ({'search': '%'}, {'state': 'disabled'}, {'search': 'invited', 'role': 'admin'}):
                assert (await post(admin, USERS, {**SEARCH, **filters}, csrf=csrf)).json()['users'] == []
            for filters in ({'search': '\0'}, {'state': 'bogus'}, {'after': 'UPPER-01'}):
                assert (await post(admin, USERS, {**SEARCH, **filters}, csrf=csrf)).status_code == 400
            actor = await detail(admin, guest_id)
            assert actor['user']['profile']['contact_email'] == PROFILE['contact_email']
            assert (await command(admin, guest_id, csrf, 'disable')).status_code == 204
        async with rig(target) as (service, browser, _):
            assert (await service.operator_status())[0] == installation
            actor, csrf = await sign_in(browser)
            assert actor == administrator
            disabled = (await post(browser, USERS, {**SEARCH, 'state': 'disabled'}, csrf=csrf)).json()['users']
            assert [row['id'] for row in disabled] == [str(guest_id)]
            selected = await detail(browser, guest_id)
            assert not selected['user']['active'] and selected['user']['version'] == '1'
            assert selected['audit'][0]['action'] == 'account-disable' and selected['audit'][0]['actor'] == 'admin-01'
    asyncio.run(run())


def test_admin_freshness_revocation_state_roles_and_audit_atomicity(target, caplog):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app, '192.0.2.13') as peer:
            installation = await initialized(service, admin)
            issuer, csrf = await sign_in(admin)
            entry = app.state.identity.entry
            guest_id, guest_csrf = await ordinary(entry, admin, csrf, guest)
            await sign_in(peer, 'invited-01')
            recovery = await entry.issue_recovery(key(admin), csrf, guest_id)
            session_key = key(admin)
            old_cookie = admin.cookies[COOKIE]
            await sql(service, "UPDATE identity_session SET fresh_until=clock_timestamp()-interval '1 second' WHERE digest=:key", {'key': session_key})
            for action in ('disable', 'enable', 'make-admin', 'make-user', 'revoke-sessions'):
                denied = await command(admin, guest_id, csrf, action)
                assert denied.status_code == 403 and denied.json()['status'] == 'fresh-password-required'
            bad = await post(admin, '/reauthenticate', {'password': 'Synthetic incorrect passphrase'}, csrf=csrf)
            assert bad.status_code == 401
            renewed = await post(admin, '/reauthenticate', {'password': PASSWORD}, csrf=csrf)
            assert renewed.status_code == 200 and renewed.json()['session']['fresh'] is True
            new_csrf = renewed.json()['session']['csrf']
            assert new_csrf != csrf and admin.cookies[COOKIE] != old_cookie
            assert (await command(admin, guest_id, csrf, 'disable')).status_code == 403
            async with client(app) as stale:
                stale.cookies.set(COOKIE, old_cookie, domain='127.0.0.1')
                assert (await stale.get(f'{PREFIX}{USERS}/{guest_id}')).status_code == 401
            await sql(service, "ALTER TABLE identity_audit ADD CONSTRAINT fixture_admin_undo CHECK (action <> 'account-disable')")
            assert (await command(admin, guest_id, new_csrf, 'disable')).status_code == 503
            assert (await guest.get(PREFIX+'/account')).status_code == (await peer.get(PREFIX+'/account')).status_code == 200
            assert (await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': recovery.id})) == [(None,)]
            assert not (await detail(admin, guest_id))['audit']
            await sql(service, 'ALTER TABLE identity_audit DROP CONSTRAINT fixture_admin_undo')
            revoked = await command(admin, guest_id, new_csrf, 'revoke-sessions')
            assert revoked.status_code == 204 and 'set-cookie' not in revoked.headers
            assert (await guest.get(PREFIX+'/account')).status_code == (await peer.get(PREFIX+'/account')).status_code == 401
            assert (await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': recovery.id})) == [(None,)]
            assert (await detail(admin, guest_id))['user']['version'] == '0'
            await sign_in(guest, 'invited-01')
            assert (await command(admin, guest_id, new_csrf, 'disable')).status_code == 204
            assert (await guest.get(PREFIX+'/account')).status_code == 401
            assert (await login(guest, 'invited-01')).status_code == 401
            assert (await command(admin, guest_id, new_csrf, 'enable')).status_code == 409  # stale confirmation
            assert (await command(admin, guest_id, new_csrf, 'enable', '1')).status_code == 204
            assert (await guest.get(PREFIX+'/account')).status_code == 401
            assert (await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': recovery.id})) == [('revoked',)]
            await sign_in(guest, 'invited-01')
            assert (await command(admin, guest_id, new_csrf, 'make-admin', '2')).status_code == 204
            assert (await guest.get(PREFIX+'/account')).status_code == 401
            _, promoted_csrf = await sign_in(guest, 'invited-01')
            assert (await detail(guest, issuer))['user']['role'] == 'admin'
            proof = await entry.issue_invitation(key(guest), promoted_csrf, role='user', bound_login='must-not-revive')
            assert (await command(admin, guest_id, new_csrf, 'make-user', '3')).status_code == 204
            assert (await guest.get(PREFIX+'/account')).status_code == 401
            assert (await command(admin, guest_id, new_csrf, 'make-admin', '4')).status_code == 204
            assert (await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': proof.id})) == [('revoked',)]
            actions = await sql(service, '''SELECT actor_id, target_id, action, assigned_role, outcome FROM identity_audit
                WHERE installation_id=:installation AND reason='admin-request' ORDER BY id''', {'installation': installation})
            assert actions == [(issuer, guest_id, action, role, 'committed') for action, role in [
                ('sessions-revoke', None), ('account-disable', None), ('account-enable', None), ('role-change', 'admin'),
                ('role-change', 'user'), ('role-change', 'admin')]]
            result = await detail(admin, guest_id)
            assert [item['action'] for item in result['audit']] == [row[2] for row in reversed(actions)]
            assert all(set(item) == {'actor', 'action', 'role', 'at'} and item['actor'] == 'admin-01' for item in result['audit'])
            assert all(value not in repr(result) and value not in caplog.text for value in (old_cookie, csrf, new_csrf, recovery.proof, proof.proof, guest_csrf))
    asyncio.run(run())


async def wait_for_installation_fence(service, blocker):
    deadline = monotonic() + 0.6
    while monotonic() < deadline:
        rows = await sql(service, """
            SELECT pid FROM pg_stat_activity WHERE datname=current_database() AND wait_event_type='Lock'
              AND query LIKE '%FROM identity_installation WHERE singleton FOR NO KEY UPDATE%'
              AND :blocker=ANY(pg_blocking_pids(pid))
        """, {'blocker': blocker})
        if len(rows) == 1:
            assert rows[0][0] != blocker
            return
        await asyncio.sleep(.01)
    pytest.fail("competing command did not wait on the first transaction’s installation fence")


@pytest.mark.parametrize('first_action, second_action, first_commits', [
    ('make-user', 'disable', True), ('disable', 'make-user', True), ('make-user', 'disable', False),
])
def test_concurrent_last_admin_checks_run_after_real_installation_fence_wait(target, monkeypatch, first_action, second_action, first_commits):
    async def run():
        async with rig(target) as (service, first, app), client(app, '192.0.2.12') as second:
            await initialized(service, first)
            a, csrf_a = await sign_in(first)
            entry = app.state.identity.entry
            proof = await entry.issue_invitation(key(first), csrf_a, role='admin', bound_login='second-admin')
            assert (await post(second, '/register', {'login': 'second-admin', 'proof': proof.proof, 'password': PASSWORD})).status_code == 204
            b, csrf_b = await sign_in(second, 'second-admin')
            reached, release = asyncio.Event(), asyncio.Event()
            real_audit = service.audit
            blocker = None

            async def block_first(*args, **kwargs):
                nonlocal blocker
                if kwargs.get('target') == a:
                    blocker = await args[0].scalar(text('SELECT pg_backend_pid()'))
                    reached.set()
                    await release.wait()
                    if not first_commits:
                        raise crypto.Unavailable
                return await real_audit(*args, **kwargs)

            monkeypatch.setattr(service, 'audit', block_first)
            winner = asyncio.create_task(command(first, a, csrf_a, first_action))
            await asyncio.wait_for(reached.wait(), 2)
            loser = asyncio.create_task(command(second, b, csrf_b, second_action))
            try:
                await wait_for_installation_fence(service, blocker)
            finally:
                release.set()
            first_result, second_result = await asyncio.gather(winner, loser)
            if first_commits:
                assert first_result.status_code == 204
                assert second_result.status_code == 409 and second_result.json()['status'] == 'last-administrator'
            else:
                assert first_result.status_code == 503 and second_result.status_code == 204
            losing_admin, surviving_admin, survivor_csrf, survivor = ((first, second, csrf_b, b) if first_commits else (second, first, csrf_a, a))
            assert (await losing_admin.get(PREFIX+'/account')).status_code == 401
            assert (await surviving_admin.get(PREFIX+'/account')).status_code == 200
            assert await sql(service, "SELECT id FROM identity_account WHERE active AND platform_role='admin'") == [(survivor,)]
            assert await sql(service, "SELECT target_id FROM identity_audit WHERE reason='admin-request'") == [(a if first_commits else b,)]
            # A role flag alone is insufficient: this extra admin has no usable credential.
            async with service.db() as conn:
                await AccountEntry.create_account(conn, 'broken-admin', 'admin', 'not-an-approved-record')
            still_denied = await command(surviving_admin, survivor, survivor_csrf, second_action)
            assert still_denied.status_code == 409 and still_denied.json()['status'] == 'last-administrator'
    asyncio.run(run())


def test_admin_freshness_rechecked_after_a_blocking_effect_and_undone(target, monkeypatch):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            member, _ = await ordinary(app.state.identity.entry, admin, csrf, guest)
            now = (await sql(service, 'SELECT clock_timestamp()'))[0][0]
            watch = key(admin)
            await sql(service, 'UPDATE identity_session SET fresh_until=:deadline WHERE digest=:key', {'deadline': now+timedelta(seconds=5), 'key': watch})
            audit = service.audit

            async def delay_after_write(*args, **kwargs):
                await audit(*args, **kwargs)
                if kwargs.get('target') == member:
                    crossed.set()
                    await released.wait()

            crossed, released = asyncio.Event(), asyncio.Event()
            monkeypatch.setattr(service, 'audit', delay_after_write)
            frozen = now

            async def clock(_):
                return frozen

            # Deterministic clock crossing while the final audit/effect is suspended.
            monkeypatch.setattr(service, 'database_time', clock)
            pending = asyncio.create_task(command(admin, member, csrf, 'disable'))
            try:
                await asyncio.wait_for(crossed.wait(), 1)
                frozen = now + timedelta(seconds=6)
            finally:
                released.set()
            denied = await pending
            assert denied.status_code == 403 and denied.json()['status'] == 'fresh-password-required'
            assert (await guest.get(PREFIX+'/account')).status_code == 200
            row = await detail(admin, member)
            assert row['user']['active'] and row['user']['version'] == '0' and row['audit'] == []
    asyncio.run(run())


@pytest.mark.parametrize('credential_action', ['password-change', 'recovery-redeem'])
@pytest.mark.parametrize('admin_first', [True, False])
def test_admin_orders_against_credential_transitions(target, monkeypatch, credential_action, admin_first):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app, '192.0.2.13') as outside:
            await initialized(service, admin)
            administrator, csrf = await sign_in(admin)
            member, member_csrf = await ordinary(app.state.identity.entry, admin, csrf, guest)
            recovery = await app.state.identity.entry.issue_recovery(key(admin), csrf, member)
            replacement = 'Synthetic replacement пароль for the fenced command'
            acquired, release = asyncio.Event(), asyncio.Event()
            install = service.installation
            winner_task, blocker = None, None

            async def gated_installation(connection, *, lock=False, initialized=False):
                nonlocal blocker
                result = await install(connection, lock=lock, initialized=initialized)
                if lock and asyncio.current_task() is winner_task:
                    blocker = await connection.scalar(text('SELECT pg_backend_pid()'))
                    acquired.set()
                    await release.wait()
                return result

            monkeypatch.setattr(service, 'installation', gated_installation)
            admin_request = command(admin, member, csrf, 'disable')
            if credential_action == 'password-change':
                credential_request = post(guest, '/change-password', {'current_password': PASSWORD, 'new_password': replacement}, csrf=member_csrf)
            else:
                credential_request = post(outside, '/recover', {'login': 'invited-01', 'password': replacement, 'proof': recovery.proof})
            first, second = (admin_request, credential_request) if admin_first else (credential_request, admin_request)
            winner_task = asyncio.create_task(first)
            await asyncio.wait_for(acquired.wait(), 2)
            waiter = asyncio.create_task(second)
            try:
                await wait_for_installation_fence(service, blocker)
            finally:
                release.set()
            one, two = await asyncio.gather(winner_task, waiter)
            assert one.status_code == 204
            assert two.status_code == ((401 if credential_action == 'password-change' else 400) if admin_first else 409)
            assert (await guest.get(PREFIX+'/account')).status_code == 401
            assert (await admin.get(PREFIX+'/account')).status_code == 200
            assert await sql(service, "SELECT id FROM identity_account WHERE active AND platform_role='admin'") == [(administrator,)]
            selected = await detail(admin, member)
            assert selected['user']['active'] is (not admin_first) and selected['user']['version'] == '1'
            assert await sql(service, """SELECT action FROM identity_audit WHERE target_id=:id
                AND action IN ('account-disable', 'password-change', 'recovery-redeem')""", {'id': member}) == [
                    ('account-disable' if admin_first else credential_action,)]
            closed = 'redeemed' if not admin_first and credential_action == 'recovery-redeem' else 'revoked'
            assert await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': recovery.id}) == [(closed,)]
            if admin_first:
                assert (await command(admin, member, csrf, 'enable', '1')).status_code == 204
                await sign_in(guest, 'invited-01')  # Original credential still works.
            else:
                assert (await login(guest, 'invited-01')).status_code == 401
                await sign_in(guest, 'invited-01', replacement)
    asyncio.run(run())


@pytest.mark.parametrize('delivery_wins, action, list_read', [
    (True, 'make-user', True), (False, 'make-user', False),
    (True, 'disable', False), (False, 'disable', True),
    (True, 'revoke-sessions', True), (False, 'revoke-sessions', False),
])
def test_admin_reads_are_ordered_through_final_authorized_handoff(target, monkeypatch, delivery_wins, action, list_read):
    async def run():
        async with rig(target) as (service, browser, app), client(app, '192.0.2.12') as other:
            await initialized(service, browser)
            reader, reader_csrf = await sign_in(browser)
            read_key = key(browser)
            invitation = await app.state.identity.entry.issue_invitation(read_key, reader_csrf, role='admin', bound_login='other-admin')
            assert (await post(other, '/register', {'login': 'other-admin', 'password': PASSWORD, 'proof': invitation.proof})).status_code == 204
            actor, other_csrf = await sign_in(other, 'other-admin')
            pending, release = asyncio.Event(), asyncio.Event()
            events = []
            observe = service.observe
            audit = service.audit

            async def observe_ordered(key, handoff, *, read=None, **options):
                if key != read_key or read is None:
                    return await observe(key, handoff, read=read, **options)

                async def visited(connection, install, row):
                    result = await read(connection, install, row)
                    if delivery_wins:
                        pending.set()
                        await release.wait()
                    return result

                async def handed(value, deadline):
                    await handoff(value, deadline)
                    events.append('handed-off')

                if not delivery_wins:
                    pending.set()
                    await release.wait()
                return await observe(key, handed, read=visited, **options)

            async def audit_ordered(*args, **kwargs):
                if kwargs.get('target') == reader:
                    events.append('admin-write')
                await audit(*args, **kwargs)

            monkeypatch.setattr(service, 'observe', observe_ordered)
            monkeypatch.setattr(service, 'audit', audit_ordered)
            request = post(browser, USERS, SEARCH, csrf=reader_csrf) if list_read else browser.get(f'{PREFIX}{USERS}/{actor}')
            observed = asyncio.create_task(request)
            await asyncio.wait_for(pending.wait(), 1)
            revocation = asyncio.create_task(command(other, reader, other_csrf, action))
            if delivery_wins:
                deadline = monotonic() + 0.6
                try:
                    while monotonic() < deadline:
                        rows = await sql(service, """SELECT pid FROM pg_stat_activity
                            WHERE datname=current_database() AND wait_event_type='Lock'
                              AND query LIKE '%FROM identity_account WHERE id =%FOR UPDATE%'
                              AND cardinality(pg_blocking_pids(pid))=1""")
                        if rows:
                            break
                        await asyncio.sleep(.01)
                    else:
                        pytest.fail('admin revocation must wait for the ordered reader account lock')
                    assert not revocation.done()
                finally:
                    release.set()
            else:
                assert (await revocation).status_code == 204
                release.set()
            response, changed = await asyncio.gather(observed, revocation)
            assert changed.status_code == 204
            if delivery_wins:
                assert response.status_code == 200 and events == ['handed-off', 'admin-write']
            else:
                assert response.status_code == 401 and events == ['admin-write']
                assert response.json() == {'status': 'not-authenticated'}
            assert (await browser.get(PREFIX+'/account')).status_code == 401
    asyncio.run(run())
