"""S03.2 against the disposable PostgreSQL authority and real identity transport."""

import asyncio
import json
import shutil
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from backend.app import migrate
from backend.app.identity import crypto
from backend.app.identity.entry import AccountEntry
from backend.app.identity.service import Denied, Lifetimes
from backend.app.identity.transport import BrowserPolicy
from backend.app.main import create_app
from backend.app.schema import migration_config, schema_head
from test_account_entry_postgres import key, ordinary, sign_in
from test_admin_users_postgres import command as user_command, wait_for_installation_fence
from test_identity_postgres import COOKIE, HEADERS, ORIGIN, PASSWORD, PREFIX, client, initialized, post, pytestmark, rig, sql, target
from test_user_profile_postgres import PROFILE, SAVED

URL = '/admin/teams'
SEARCH = {'search': '', 'after_name': '', 'after_id': ''}
PEOPLE = {'search': '', 'after': ''}


async def create(browser, csrf, name='Synthetic team'):
    response = await post(browser, URL, {'name': name}, csrf=csrf)
    assert response.status_code == 201 and response.headers['cache-control'] == 'no-store'
    assert 'set-cookie' not in response.headers
    return uuid.UUID(response.json()['id'])


async def detail(browser, team):
    response = await browser.get(f'{PREFIX}{URL}/{team}')
    assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
    return response.json()


async def change(browser, csrf, team, action, version, **fields):
    return await post(browser, f'{URL}/{team}/commands/{action}', {'version': str(version), **fields}, csrf=csrf)


async def roster(browser, csrf, team, kind='members', **fields):
    response = await post(browser, f'{URL}/{team}/{kind}', {**PEOPLE, **fields}, csrf=csrf)
    assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
    return response.json()


async def invited_admin(first, csrf, second, entry):
    invite = await entry.issue_invitation(key(first), csrf, role='admin', bound_login='other-admin')
    assert (await post(second, '/register', {'login': 'other-admin', 'password': PASSWORD, 'proof': invite.proof})).status_code == 204
    return await sign_in(second, 'other-admin')


def test_teams_lifecycle_persistence_and_audit(target, caplog):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            installation = await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            entry = app.state.identity.entry
            person, guest_csrf = await ordinary(entry, admin, csrf, guest)
            assert (await post(guest, '/profile', PROFILE, csrf=guest_csrf)).status_code == 204
            team = await create(admin, csrf, '  Исследования и cafe\u0301  ')
            another = await create(admin, csrf, 'Other team')
            snapshot = await detail(admin, team)
            assert snapshot['team'] == dict(id=str(team), name='Исследования и café', active=True, version='0', member_count=0)
            assert (await roster(admin, csrf, team, 'candidates', search='ЁлКа'))['people'] == [
                {'id': str(person), 'login': 'invited-01', 'display_name': SAVED['display_name'], 'active': True}]
            assert (await change(admin, csrf, team, 'add', 0, member=str(person))).status_code == 204
            assert (await change(admin, csrf, another, 'add', 0, member=str(person))).status_code == 204
            assert (await change(admin, csrf, team, 'add', 1, member=str(person))).status_code == 409
            assert (await roster(admin, csrf, team, 'candidates', search='invited'))['people'] == []
            assert (await change(admin, csrf, team, 'rename', 1, name='Team Север')).status_code == 204
            invite = await entry.issue_invitation(key(admin), csrf, role='user', team=team, bound_login='not-revived')
            # Fault after the disable trigger: no state, version or proof effect may commit without audit.
            await sql(service, "ALTER TABLE identity_audit ADD CONSTRAINT fixture_team_undo CHECK (action NOT IN ('team-disable', 'member-remove'))")
            assert (await change(admin, csrf, team, 'disable', 2)).status_code == 503
            assert (await change(admin, csrf, team, 'remove', 2, member=str(person))).status_code == 503
            snapshot = await detail(admin, team)
            assert (snapshot['team']['active'], snapshot['team']['version'], snapshot['team']['member_count']) == (True, '2', 1)
            assert [item['action'] for item in snapshot['audit']] == ['team-rename', 'member-add', 'team-create']
            assert await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': invite.id}) == [(None,)]
            await sql(service, 'ALTER TABLE identity_audit DROP CONSTRAINT fixture_team_undo')
            disabled = await change(admin, csrf, team, 'disable', 2)
            assert disabled.status_code == 204 and 'set-cookie' not in disabled.headers
            snapshot = (await detail(admin, team))['team']
            assert (snapshot['active'], snapshot['version'], snapshot['member_count']) == (False, '3', 1)
            assert (await guest.get(PREFIX+'/account')).status_code == 200
            assert (await roster(admin, csrf, team))['people'][0]['id'] == str(person)
            assert (await post(admin, f'{URL}/{team}/candidates', PEOPLE, csrf=csrf)).status_code == 409
            assert (await change(admin, csrf, team, 'add', 3, member=str(actor))).status_code == 409
            with pytest.raises(Denied):
                await entry.issue_invitation(key(admin), csrf, role='user', team=team)
            assert (await change(admin, csrf, team, 'rename', 3, name='Disabled Север')).status_code == 204
            renamed = (await detail(admin, team))['team']
            assert (renamed['active'], renamed['name'], renamed['member_count']) == (False, 'Disabled Север', 1)
            account_url = f'{PREFIX}/admin/users/{person}'
            assert (await guest.get(account_url)).status_code == 403
            user_detail = await admin.get(account_url)
            assert user_detail.status_code == 200 and user_detail.json()['teams'] == [
                {'id': str(team), 'name': 'Disabled Север', 'active': False},
                {'id': str(another), 'name': 'Other team', 'active': True},
            ]
            assert (await change(admin, csrf, team, 'remove', 4, member=str(person))).status_code == 204
            assert (await change(admin, csrf, team, 'enable', 5)).status_code == 204
            assert (await admin.get(account_url)).json()['teams'] == [
                {'id': str(another), 'name': 'Other team', 'active': True},
            ]
            assert (await post(guest, '/register', {'login': 'not-revived', 'password': PASSWORD, 'proof': invite.proof})).status_code == 400
            assert await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': invite.id}) == [('revoked',)]
            assert (await roster(admin, csrf, team))['people'] == [] and (await guest.get(PREFIX+'/account')).status_code == 200
            assert (await roster(admin, csrf, another))['people'][0]['id'] == str(person)
            assert await sql(service, """SELECT actor_id, team_id, target_id, action, outcome FROM identity_audit
                WHERE installation_id=:installation AND team_id=:team AND reason='admin-request' ORDER BY id""",
                {'installation': installation, 'team': team}) == [(actor, team, member, event, 'committed') for event, member in [
                    ('team-create', None), ('member-add', person), ('team-rename', None), ('team-disable', None),
                    ('team-rename', None), ('member-remove', person), ('team-enable', None)]]
            final = await detail(admin, team)
            assert final['audit'][1]['member'] == 'invited-01'
            assert all(item['actor'] == 'admin-01' and item['at'] for item in final['audit'])
            for private in (admin.cookies[COOKIE], csrf, guest_csrf, invite.proof, PROFILE['contact_email']):
                assert private not in repr(final) and private not in caplog.text
        async with rig(target) as (service, admin, _):
            assert (await service.operator_status())[0] == installation
            _, csrf = await sign_in(admin)
            assert await detail(admin, team) == final
            assert (await roster(admin, csrf, another))['people'][0]['id'] == str(person)
    asyncio.run(run())


def test_each_team_route_checks_current_role_transport_and_input(target):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app) as anon:
            await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            person, guest_csrf = await ordinary(app.state.identity.entry, admin, csrf, guest)
            team = await create(admin, csrf)
            for browser, token, status in ((anon, csrf, 401), (guest, guest_csrf, 403)):
                for team_id in (team, uuid.uuid4()):
                    assert (await browser.get(f'{PREFIX}{URL}/{team_id}')).status_code == status
                    for kind in ('members', 'candidates'):
                        assert (await post(browser, f'{URL}/{team_id}/{kind}', PEOPLE, csrf=token)).status_code == status
                    for op, extra in [('rename', {'name': 'Different'}), ('add', {'member': str(actor)}),
                                      ('remove', {'member': str(person)}), ('enable', {}), ('disable', {})]:
                        assert (await change(browser, token, team_id, op, 0, **extra)).status_code == status
                assert (await post(browser, f'{URL}/search', SEARCH, csrf=token)).status_code == status
                assert (await post(browser, URL, {'name': 'Other'}, csrf=token)).status_code == status
            assert (await change(admin, guest_csrf, team, 'disable', 0)).status_code == 403
            assert (await post(admin, URL, {'name': 'Other'}, csrf=csrf, headers={**HEADERS, 'Origin': 'http://127.0.0.1:5173'})).status_code == 403
            for name in ('', ' ', '\nName', 'bad\u202ename', 'x'*129, '\ud800'):
                # ASCII-escaped malformed Unicode is still untrusted JSON input on the wire.
                response = await admin.post(PREFIX + URL, content=json.dumps({'name': name}), headers={**HEADERS, 'Content-Type': 'application/json', 'X-KSRAG-CSRF': csrf})
                assert response.status_code == 400
            assert (await change(admin, csrf, team, 'disable', '01')).status_code == 400
            assert (await change(admin, csrf, team, 'disable', 0, active='false')).status_code == 400
            assert (await change(admin, csrf, team, 'add', 0, member='not-an-id')).status_code == 400
            assert (await change(admin, csrf, team, 'add', 0, member=str(uuid.uuid4()))).json() == {'status': 'member-ineligible'}
            assert (await user_command(admin, person, csrf, 'disable')).status_code == 204
            assert (await change(admin, csrf, team, 'add', 0, member=str(person))).json() == {'status': 'member-ineligible'}
            await sql(service, "UPDATE identity_session SET fresh_until=clock_timestamp()-interval '1 second' WHERE digest=:key", {'key': key(admin)})
            assert (await change(admin, csrf, team, 'rename', 0, name='Other')).json() == {'status': 'fresh-password-required'}
            assert (await post(admin, URL, {'name': 'Other'}, csrf=csrf)).json() == {'status': 'fresh-password-required'}
            assert (await detail(admin, team))['team']['version'] == '0'
            rotated = await post(admin, '/reauthenticate', {'password': PASSWORD}, csrf=csrf)
            assert rotated.status_code == 200
            new_csrf = rotated.json()['session']['csrf']
            assert (await change(admin, csrf, team, 'disable', 0)).status_code == 403
            assert (await change(admin, new_csrf, uuid.uuid4(), 'disable', 0)).status_code == 404
            assert (await change(admin, new_csrf, team, 'disable', 0)).status_code == 204
            await sql(service, "UPDATE identity_session SET idle_until=clock_timestamp()-interval '1 second' WHERE digest=:key", {'key': key(admin)})
            assert (await admin.get(f'{PREFIX}{URL}/{team}')).status_code == 401
            assert (await change(admin, new_csrf, team, 'enable', 1)).status_code == 401
    asyncio.run(run())


def test_team_and_member_cursors_and_stored_disabled_accounts(target):
    async def run():
        async with rig(target) as (service, admin, _):
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            team = await create(admin, csrf, 'Ядро %')
            async with service.db() as conn:
                for number in range(22):
                    await conn.execute(text("INSERT INTO identity_team (id, name) VALUES (:id, 'Ядро %')"), {'id': uuid.UUID(int=number+1)})
                    person = await AccountEntry.create_account(conn, f'roster-{number:02}', 'user', crypto.DUMMY, team=team)
                await conn.execute(text('UPDATE identity_account SET active=false WHERE id=:id'), {'id': person})
            response = await post(admin, f'{URL}/search', {**SEARCH, 'search': 'Ядро %'}, csrf=csrf)
            assert response.status_code == 200
            first = response.json()
            assert len(first['teams']) == 20 and first['next'] == {'id': first['teams'][-1]['id'], 'name': 'Ядро %'}
            after = {'after_id': first['next']['id'], 'after_name': first['next']['name']}
            tail = (await post(admin, f'{URL}/search', {**SEARCH, **after}, csrf=csrf)).json()
            assert len(tail['teams']) == 3 and tail['next'] is None
            assert set(row['id'] for row in first['teams'] + tail['teams']) == {str(team)} | {str(uuid.UUID(int=i+1)) for i in range(22)}
            assert (await post(admin, f'{URL}/search', {**SEARCH, 'search': '_'}, csrf=csrf)).json()['teams'] == []
            first_members = await roster(admin, csrf, team)
            assert len(first_members['people']) == 20 and first_members['next'] == 'roster-19'
            page = await roster(admin, csrf, team, after=first_members['next'])
            assert [(p['login'], p['active']) for p in page['people']] == [('roster-20', True), ('roster-21', False)]
            assert (await detail(admin, team))['team']['member_count'] == 22
            assert (await change(admin, csrf, team, 'remove', 22, member=str(person))).status_code == 204
    asyncio.run(run())


async def order_writes(service, monkeypatch, winning_action, first, second, *, commit=True, hold_before_writes=False):
    reached, release = asyncio.Event(), asyncio.Event()
    audit = service.audit
    installation_read = service.installation
    blocker = None

    async def hold(connection):
        nonlocal blocker
        blocker = await connection.scalar(text('SELECT pg_backend_pid()'))
        reached.set()
        await release.wait()

    async def hold_fence(connection, *, lock=False, initialized=False):
        value = await installation_read(connection, lock=lock, initialized=initialized)
        if lock and asyncio.current_task() is winner:
            await hold(connection)
        return value

    async def hold_first(connection, installation, action, *args, **kwargs):
        if asyncio.current_task() is winner and action == winning_action:
            await hold(connection)
            if not commit:
                raise crypto.Unavailable
        await audit(connection, installation, action, *args, **kwargs)

    if hold_before_writes:
        monkeypatch.setattr(service, 'installation', hold_fence)
    else:
        monkeypatch.setattr(service, 'audit', hold_first)
    winner = asyncio.create_task(first())
    waiter = None
    try:
        await asyncio.wait_for(reached.wait(), 2)
        waiter = asyncio.create_task(second())
        await wait_for_installation_fence(service, blocker)
    finally:
        release.set()
        await asyncio.gather(winner, *([waiter] if waiter is not None else []))
        monkeypatch.setattr(service, 'audit', audit)
        monkeypatch.setattr(service, 'installation', installation_read)
    return winner.result(), waiter.result()


@pytest.mark.parametrize('commit', [True, False])
def test_explicit_member_adds_wait_and_commit_at_most_once(target, monkeypatch, commit):
    async def run():
        async with rig(target) as (service, first, app), client(app, '192.0.2.12') as second:
            await initialized(service, first)
            actor, csrf = await sign_in(first)
            _, peer_csrf = await sign_in(second)
            team = await create(first, csrf)
            winner, waiter = await order_writes(service, monkeypatch, 'member-add',
                lambda: change(first, csrf, team, 'add', 0, member=str(actor)),
                lambda: change(second, peer_csrf, team, 'add', 0, member=str(actor)), commit=commit)
            assert (winner.status_code, waiter.status_code) == ((204, 409) if commit else (503, 204))
            assert await sql(service, 'SELECT team_id, account_id FROM identity_membership') == [(team, actor)]
            snapshot = await detail(first, team)
            assert snapshot['team']['version'] == '1'
            assert [event['action'] for event in snapshot['audit']] == ['member-add', 'team-create']
            assert (await first.get(PREFIX+'/account')).status_code == (await second.get(PREFIX+'/account')).status_code == 200
    asyncio.run(run())


@pytest.mark.parametrize('disable_first', [True, False])
def test_disable_orders_with_invitation_redemption_and_fences_old_roster(target, monkeypatch, disable_first):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            team = await create(admin, csrf)
            invitation = await app.state.identity.entry.issue_invitation(key(admin), csrf, role='user', team=team, bound_login='waited-invite')
            async def redeem():
                return await post(guest, '/register', {'proof': invitation.proof, 'login': 'waited-invite', 'password': PASSWORD})
            async def disable():
                return await change(admin, csrf, team, 'disable', 0)
            one, two = await order_writes(service, monkeypatch, 'team-disable' if disable_first else 'invite-redeem',
                                          disable if disable_first else redeem, redeem if disable_first else disable,
                                          hold_before_writes=disable_first)
            assert (one.status_code, two.status_code) == (204, 400 if disable_first else 409)
            proof = 'revoked' if disable_first else 'redeemed'
            assert await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': invitation.id}) == [(proof,)]
            members = (await roster(admin, csrf, team))['people']
            assert [p['login'] for p in members] == ([] if disable_first else ['waited-invite'])
            assert (await detail(admin, team))['team']['version'] == '1'
            if disable_first:
                assert (await change(admin, csrf, team, 'enable', 1)).status_code == 204
                assert (await redeem()).status_code == 400
            else:
                assert (await change(admin, csrf, team, 'disable', 1)).status_code == 204
                assert (await roster(admin, csrf, team))['people'] == members
    asyncio.run(run())


def test_waiting_team_command_loses_current_authority_after_admin_demotion(target, monkeypatch):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as peer:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            member, peer_csrf = await invited_admin(admin, csrf, peer, app.state.identity.entry)
            team = await create(admin, csrf)
            first, waiting = await order_writes(service, monkeypatch, 'role-change',
                lambda: user_command(admin, member, csrf, 'make-user'),
                lambda: change(peer, peer_csrf, team, 'rename', 0, name='Stale command'))
            assert (first.status_code, waiting.status_code) == (204, 401)
            assert (await peer.get(f'{PREFIX}{URL}/{team}')).status_code == 401
            _, demoted_csrf = await sign_in(peer, 'other-admin')
            assert (await peer.get(f'{PREFIX}{URL}/{team}')).status_code == 403
            assert (await post(peer, f'{URL}/{team}/members', PEOPLE, csrf=demoted_csrf)).status_code == 403
            snapshot = await detail(admin, team)
            assert snapshot['team']['name'] == 'Synthetic team' and snapshot['team']['version'] == '0'
            assert [event['action'] for event in snapshot['audit']] == ['team-create']
    asyncio.run(run())


def test_upgrade_from_accepted_revision_keeps_real_accounts_team_memberships_sessions_and_proofs(target, tmp_path):
    async def run():
        old = migration_config()
        scripts = tmp_path / 'accepted-migrations'
        shutil.copytree('backend/migrations', scripts, ignore=shutil.ignore_patterns('007_*', '008_*', '009_*', '010_*', '011_*', '012_*', '013_*', '014_*', '015_*', '016_*', '017_*', '018_*', '019_*', '020_*', '021_*', '__pycache__'))
        old.set_main_option('script_location', str(scripts))
        await migrate.upgrade(target[0], old)
        app = create_app(settings_loader=lambda: target[0], config_loader=lambda: old,
                         identity_loader=lambda: (BrowserPolicy('managed-test', ORIGIN), target[1], Lifetimes()))
        async with app.router.lifespan_context(app), client(app) as admin:
            service = app.state.identity.service
            assert await sql(service, 'SELECT version_num FROM alembic_version') == [('s031_admin',)]
            installation = await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            assert (await post(admin, '/profile', PROFILE, csrf=csrf)).status_code == 204
            team = uuid.uuid4()
            await sql(service, "INSERT INTO identity_team (id, name) VALUES (:id, 'Existing team')", {'id': team})
            await sql(service, 'INSERT INTO identity_membership (team_id, account_id) VALUES (:team, :actor)', {'team': team, 'actor': actor})
            invite = await app.state.identity.entry.issue_invitation(key(admin), csrf, role='user', team=team, bound_login='before-upgrade')
            old_cookie = admin.cookies[COOKIE]
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            assert await sql(service, 'SELECT version_num FROM alembic_version') == [(schema_head(migration_config()),)]
            assert (await service.operator_status())[0] == installation
            admin.cookies.set(COOKIE, old_cookie, domain='127.0.0.1')
            account = (await admin.get(PREFIX+'/account')).json()
            assert account['account']['id'] == str(actor) and account['account']['profile'] == SAVED
            assert account['session']['csrf'] == csrf
            assert (await detail(admin, team))['team'] == dict(id=str(team), name='Existing team', active=True, version='0', member_count=1)
            assert (await roster(admin, csrf, team))['people'][0]['id'] == str(actor)
            assert (await post(guest, '/register', {'proof': invite.proof, 'login': 'before-upgrade', 'password': PASSWORD})).status_code == 204
            assert (await detail(admin, team))['team']['version'] == '1'
            assert [p['login'] for p in (await roster(admin, csrf, team))['people']] == ['admin-01', 'before-upgrade']
            assert await sql(service, "SELECT action FROM identity_audit WHERE proof_id=:id ORDER BY id", {'id': invite.id}) == [('invite-issue',), ('invite-redeem',)]
    asyncio.run(run())


@pytest.mark.parametrize('route, authorized_status', [('creation', 201), ('missing', 404), ('disabled', 409)])
@pytest.mark.parametrize('ordering', ['logout-first', 'handoff-first', 'expiry-suspends-send'])
def test_team_projection_and_receipt_handoff_obeys_current_authority(target, monkeypatch, route, authorized_status, ordering):
    async def run():
        async with rig(target) as (service, admin, app):
            await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            team = await create(admin, csrf, 'Baseline handoff team')
            if route == 'disabled':
                assert (await change(admin, csrf, team, 'disable', 0)).status_code == 204
            elif route == 'missing':
                team = uuid.uuid4()
            observe = service.observe
            entered, release, cancelled = asyncio.Event(), asyncio.Event(), asyncio.Event()
            guarded_status = None
            delivered = []
            session_key = key(admin)

            async def delay(key, handoff, *, read=None, **options):
                if ordering == 'logout-first':
                    entered.set()
                    await release.wait()
                elif ordering == 'expiry-suspends-send':
                    # Start current with a session deadline shorter than the ordinary 50 ms fuse.
                    now = (await sql(service, 'SELECT clock_timestamp()'))[0][0]
                    await sql(service, 'UPDATE identity_session SET idle_until=:idle WHERE digest=:key',
                              {'key': session_key, 'idle': now + timedelta(milliseconds=35)})

                    async def sampled_clock(_connection):
                        return now

                    monkeypatch.setattr(service, 'database_time', sampled_clock)
                return await observe(key, handoff, read=read, **options)

            monkeypatch.setattr(service, 'observe', delay)
            async with service.engine.connect() as competitor:
                await competitor.execute(text('SELECT 1'))
                await competitor.commit()

                async def instrument(scope, receive, send):
                    async def at_server(message):
                        nonlocal guarded_status
                        if message['type'] == 'http.response.start':
                            guarded_status = message['status']
                            if ordering == 'expiry-suspends-send' and guarded_status == authorized_status:
                                try:
                                    await release.wait()
                                except asyncio.CancelledError:
                                    cancelled.set()
                                    raise
                        if message['type'] == 'http.response.body' and guarded_status == authorized_status:
                            # Check that a distinct live database transaction cannot get the
                            # presenting account's lock at the actual ASGI body handoff.
                            with pytest.raises(DBAPIError) as error:
                                await competitor.execute(text('SELECT id FROM identity_account WHERE id=:id FOR UPDATE NOWAIT'), {'id': actor})
                            assert error.value.orig.sqlstate == '55P03'
                            await competitor.rollback()
                            delivered.append(guarded_status)
                        await send(message)
                    await app(scope, receive, at_server)

                async with client(instrument) as request:
                    request.cookies.set(COOKIE, admin.cookies[COOKIE], domain='127.0.0.1')
                    operation = (post(request, URL, {'name': 'Committed before handoff'}, csrf=csrf) if route == 'creation' else
                                 post(request, f'{URL}/{team}/candidates', PEOPLE, csrf=csrf) if route == 'disabled' else
                                 request.get(f'{PREFIX}{URL}/{team}'))
                    pending = asyncio.create_task(operation)
                    if ordering == 'logout-first':
                        try:
                            await asyncio.wait_for(entered.wait(), 2)
                            assert (await post(admin, '/logout', {}, csrf=csrf)).status_code == 204
                        finally:
                            release.set()
                    result = await pending
                    if ordering == 'logout-first':
                        assert result.status_code == 401 and result.json() == {'status': 'not-authenticated'}
                    elif ordering == 'handoff-first':
                        assert result.status_code == authorized_status and delivered == [authorized_status]
                        assert (await post(admin, '/logout', {}, csrf=csrf)).status_code == 204
                    else:
                        assert cancelled.is_set()
                        assert result.status_code == 503 and result.json() == {'status': 'temporarily-unavailable'}
                    assert delivered == ([authorized_status] if ordering == 'handoff-first' else [])
            if route == 'creation':
                rows = await sql(service, """
                    SELECT t.id, a.actor_id FROM identity_team t JOIN identity_audit a ON a.team_id=t.id
                    WHERE t.name='Committed before handoff' AND a.action='team-create'
                """)
                assert len(rows) == 1 and rows[0].actor_id == actor
                if ordering == 'handoff-first':
                    assert result.json() == {'id': str(rows[0].id)}
    asyncio.run(run())
