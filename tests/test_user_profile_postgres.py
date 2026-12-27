"""S03.1 profile acceptance with the managed disposable PostgreSQL fixture."""

import asyncio
import json
import shutil

import pytest
from sqlalchemy import text

from backend.app import migrate
from backend.app.identity import crypto
from backend.app.identity.entry import AccountEntry
from backend.app.schema import migration_config
from test_account_entry_postgres import key, sign_in, team
from test_identity_postgres import COOKIE, HEADERS, PASSWORD, PREFIX, client, initialized, login, post, pytestmark, rig, sql, target
from scripts import dev

DEFAULT = dict(display_name='', contact_email=None, avatar_icon='initials', avatar_color='blue')
PROFILE = dict(display_name='  Ёлка Ива e\u0301  ', contact_email='synthetic+profile@example.test', avatar_icon='book', avatar_color='violet')
SAVED = {**PROFILE, 'display_name': 'Ёлка Ива é'}


async def own(browser):
    reply = await browser.get(PREFIX + '/account')
    assert reply.status_code == 200 and reply.headers['cache-control'] == 'no-store'
    return reply.json()['account']


def test_self_profile_is_persisted_without_changing_identity(target, caplog):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app, '192.0.2.13') as peer:
            installation = await initialized(service, admin)
            issuer, csrf = await sign_in(admin)
            assert (await own(admin))['profile'] == DEFAULT
            initial_cookie = admin.cookies[COOKIE]
            team_id = await team(service)
            invitation = await app.state.identity.entry.issue_invitation(key(admin), csrf, role='user', team=team_id)
            assert (await post(guest, '/register', {'login': 'member-01', 'password': 'Synthetic member password',
                                                    'proof': invitation.proof})).status_code == 204
            member, member_csrf = await sign_in(guest, 'member-01', 'Synthetic member password')
            assert (await own(guest))['profile'] == DEFAULT
            recovery = await app.state.identity.entry.issue_recovery(key(admin), csrf, member)
            snapshot = await sql(service, 'SELECT id, login, platform_role, active, auth_epoch FROM identity_account ORDER BY id')
            credentials = await sql(service, 'SELECT account_id, phc, issued_at FROM identity_credential ORDER BY account_id')
            for browser, csrf_value in ((admin, csrf), (guest, member_csrf)):
                saved = await post(browser, '/profile', PROFILE, csrf=csrf_value)
                assert saved.status_code == 204 and 'set-cookie' not in saved.headers
                assert (await own(browser))['profile'] == SAVED
            assert admin.cookies[COOKIE] == initial_cookie
            assert await sql(service, 'SELECT id, login, platform_role, active, auth_epoch FROM identity_account ORDER BY id') == snapshot
            assert await sql(service, 'SELECT account_id, phc, issued_at FROM identity_credential ORDER BY account_id') == credentials
            assert await sql(service, 'SELECT team_id, account_id FROM identity_membership') == [(team_id, member)]
            assert await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': recovery.id}) == [(None,)]
            issued = await login(peer)
            assert issued.status_code == 200 and 'profile' not in issued.json()['account']
            new = issued.json()['account']['id']
            assert new == str(issuer) and (await own(peer))['profile'] == SAVED
            renewed = await post(peer, '/reauthenticate', {'password': PASSWORD}, csrf=issued.json()['session']['csrf'])
            assert renewed.status_code == 200 and 'profile' not in renewed.json()['account']
            assert (await own(peer))['profile'] == SAVED
            sessions = await sql(service, 'SELECT * FROM identity_session ORDER BY digest')
            for field, value in (('account_id', str(issuer)), ('id', str(issuer)), ('login', 'other-login'),
                                 ('role', 'admin'), ('team_id', str(team_id)), ('language', 'ru'), ('appearance', 'dark')):
                assert (await post(guest, '/profile', {**PROFILE, field: value}, csrf=member_csrf)).status_code == 400
            for field, value in (('display_name', 'x'*81), ('display_name', 'line\nline'), ('display_name', '\ud800'),
                                 ('display_name', None), ('contact_email', 'not-an-address'), ('contact_email', ''),
                                 ('contact_email', {}), ('avatar_icon', 'https://example.test/a'), ('avatar_color', '#123456')):
                # httpx's JSON encoder emits Unicode directly, so use escaped JSON for a lone surrogate.
                if value == '\ud800':
                    reply = await guest.post(PREFIX+'/profile', content=json.dumps({**PROFILE, field: value}),
                                             headers={**HEADERS, 'Content-Type': 'application/json', 'X-KSRAG-CSRF': member_csrf})
                else:
                    reply = await post(guest, '/profile', {**PROFILE, field: value}, csrf=member_csrf)
                assert reply.status_code == 400
            assert (await post(guest, '/profile', DEFAULT, csrf=csrf)).status_code == 403
            assert (await post(guest, '/profile', DEFAULT, csrf=member_csrf, headers={**HEADERS, 'Origin': 'http://127.0.0.1:5173'})).status_code == 403
            async with client(app) as anonymous:
                assert (await post(anonymous, '/profile', DEFAULT, csrf=member_csrf)).status_code == 401
                assert (await login(anonymous, PROFILE['contact_email'])).status_code == 401
            assert await sql(service, 'SELECT * FROM identity_session ORDER BY digest') == sessions
            assert await sql(service, 'SELECT id, login, platform_role, active, auth_epoch FROM identity_account ORDER BY id') == snapshot
            assert await sql(service, 'SELECT account_id, phc, issued_at FROM identity_credential ORDER BY account_id') == credentials
            assert await sql(service, 'SELECT team_id, account_id FROM identity_membership') == [(team_id, member)]
            assert await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': recovery.id}) == [(None,)]
            await sql(service, "ALTER TABLE identity_profile ADD CHECK (display_name <> 'Fixture denied by database')")
            fail = await post(guest, '/profile', {**DEFAULT, 'display_name': 'Fixture denied by database'}, csrf=member_csrf)
            assert fail.status_code == 503
            assert (await own(guest))['profile'] == SAVED
            assert (await own(admin))['profile'] == SAVED
            assert 'Fixture denied by database' not in caplog.text and PROFILE['contact_email'] not in caplog.text
            await sql(service, "UPDATE identity_session SET idle_until=clock_timestamp()-interval '1 second' WHERE digest=:key", {'key': key(guest)})
            assert (await post(guest, '/profile', DEFAULT, csrf=member_csrf)).status_code == 401
            cleared = {**DEFAULT, 'display_name': 'Новая Ива', 'avatar_color': 'amber'}
            assert (await post(admin, '/profile', cleared, csrf=csrf)).status_code == 204
        async with rig(target) as (service, browser, _):
            assert (await service.operator_status())[0] == installation
            actor, _ = await sign_in(browser, 'ADMIN-01')
            assert actor == issuer and (await own(browser))['profile'] == cleared
    asyncio.run(run())


@pytest.mark.parametrize("has_profile", [False, True])
def test_forward_upgrade_preserves_installation_sessions_and_existing_profile(target, tmp_path, has_profile):
    async def run():
        old = migration_config()
        base = dev.ROOT / 'backend/migrations'
        scripts = tmp_path / 'prior-migrations'
        excluded = ('006_*', '007_*', '008_*', '009_*', '010_*', '011_*', '012_*', '013_*', '014_*', '015_*', '016_*', '017_*', '018_*', '019_*', '020_*', '021_*', '__pycache__') if has_profile else ('005_*', '006_*', '007_*', '008_*', '009_*', '010_*', '011_*', '012_*', '013_*', '014_*', '015_*', '016_*', '017_*', '018_*', '019_*', '020_*', '021_*', '__pycache__')
        shutil.copytree(base, scripts, ignore=shutil.ignore_patterns(*excluded))
        old.set_main_option('script_location', str(scripts))
        await migrate.upgrade(target[0], old)
        engine = target[0].engine()
        budget = crypto.NativeBudget(target[1])
        raw = crypto.new_token()
        try:
            async with engine.begin() as conn:
                installation = await conn.scalar(text('SELECT id FROM identity_installation'))
                await conn.execute(text('UPDATE identity_installation SET runtime_fence=:scope, initialized_at=clock_timestamp()'), {'scope': budget.fence})
                actor = await AccountEntry.create_account(conn, 'legacy-account', 'admin', crypto.DUMMY)
                if has_profile:
                    await conn.execute(text("""INSERT INTO identity_profile(account_id, display_name, contact_email, avatar_icon, avatar_color)
                        VALUES (:actor, :display_name, :contact_email, :avatar_icon, :avatar_color)"""), {"actor": actor, **SAVED})
                await conn.execute(text("""INSERT INTO identity_audit(installation_id, action, actor_class, actor_id, reason, outcome)
                    VALUES (:installation, 'login', 'account', :actor, 'password-verified', 'committed')"""),
                    {"installation": installation, "actor": actor})
                await conn.execute(text('''INSERT INTO identity_session(digest, account_id, auth_epoch, csrf, idle_until, absolute_until, fresh_until)
                    VALUES (:key, :id, 0, :csrf, clock_timestamp()+interval '1 hour', clock_timestamp()+interval '24 hours',
                            clock_timestamp()+interval '10 minutes')'''), {'id': actor, 'key': crypto.digest(raw, 'session'), 'csrf': crypto.new_token()})
        finally:
            await budget.close()
            await engine.dispose()
        async with rig(target) as (service, browser, _):
            assert (await service.operator_status())[0] == installation
            browser.cookies.set(COOKIE, raw, domain='127.0.0.1')
            account = await own(browser)
            assert account == {'id': str(actor), 'login': 'legacy-account', 'role': 'admin', 'profile': SAVED if has_profile else DEFAULT}
            assert await sql(service, 'SELECT action, actor_id FROM identity_audit') == [('login', actor)]
    asyncio.run(run())
