"""S03.3 browser-facing issuance, reconciliation and guarded handoff on real PostgreSQL."""

import asyncio
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from backend.app.identity import crypto
from test_account_entry_postgres import key, ordinary, registration, sign_in, team
from test_admin_teams_postgres import change as team_command
from test_admin_users_postgres import wait_for_installation_fence
from test_user_profile_postgres import PROFILE
from test_identity_postgres import COOKIE, HEADERS, PASSWORD, PREFIX, client, initialized, post, pytestmark, rig, sql, target

INV = '/admin/invitations'
RESET = '/admin/recovery'


def invite(**updates):
    return dict(id=str(uuid.uuid4()), role='user', login='Case-Invite', team='', minutes='15') | updates


async def page(browser, csrf, route=INV, **values):
    result = await post(browser, route+'/list', {'state': '', 'after': ''} | values, csrf=csrf)
    assert result.status_code == 200 and result.headers['cache-control'] == 'no-store'
    return result.json()


async def history(browser, csrf, route, proof_id):
    result = await post(browser, route+'/history', {'id': proof_id}, csrf=csrf)
    assert result.status_code == 200
    return result.json()['events']


def test_invitation_ledger_lifecycle_durable_and_proof_free(target, caplog):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            team_id = await team(service)
            body = invite(team=str(team_id))
            response = await post(admin, INV+'/issue', body, csrf=csrf)
            assert response.status_code == 201 and response.headers['referrer-policy'] == 'no-referrer'
            assert response.headers['cache-control'] == 'no-store' and 'set-cookie' not in response.headers
            receipt = response.json()
            assert receipt.keys() == {'id', 'proof', 'expires_at'} and receipt['id'] == body['id']
            raw = receipt['proof']
            assert await sql(service, '''SELECT digest, extract(epoch FROM expires_at-issued_at) FROM identity_entry_proof WHERE id=:id''',
                             {'id': body['id']}) == [(crypto.digest(raw, 'invite'), 900)]
            replay = await post(admin, INV+'/issue', body, csrf=csrf)
            assert replay.status_code == 409 and replay.json() == {'status': 'already-issued'}
            row, = (await page(admin, csrf, state='pending'))['links']
            assert row == {'id': body['id'], 'state': 'pending', 'role': 'user', 'team': 'Synthetic team', 'team_id': str(team_id),
                           'issuer': 'admin-01', 'login': 'case-invite', 'issued_at': row['issued_at'], 'expires_at': receipt['expires_at']}
            assert (await post(guest, '/register', registration(raw, 'unbound-name'))).status_code == 400
            redeemed = await post(guest, '/register', registration(raw, 'CASE-INVITE'))
            assert redeemed.status_code == 204 and 'set-cookie' not in redeemed.headers
            account, _ = await sign_in(guest, 'case-invite')
            assert await sql(service, 'SELECT team_id FROM identity_membership WHERE account_id=:id', {'id': account}) == [(team_id,)]
            assert (await post(guest, '/register', registration(raw, 'case-invite'))).status_code == 400
            events = await history(admin, csrf, INV, body['id'])
            assert [(e['action'], e['actor'], e['target'], e['outcome']) for e in events] == [
                ('invite-redeem', None, 'case-invite', 'committed'), ('invite-issue', 'admin-01', None, 'committed')]
            assert (events[-1]['team'], events[-1]['team_id'], events[-1]['role'], events[-1]['login']) == ('Synthetic team', str(team_id), 'user', 'case-invite')
            for label in ('expired', 'revoked'):
                payload = invite(login=f'{label}-link')
                issued = await post(admin, INV+'/issue', payload, csrf=csrf)
                assert issued.status_code == 201
                proof_id = payload['id']
                if label == 'expired':
                    await sql(service, "UPDATE identity_entry_proof SET issued_at=clock_timestamp()-interval '16 min', expires_at=clock_timestamp()-interval '1 min' WHERE id=:id", {'id': proof_id})
                else:
                    assert (await post(admin, INV+'/revoke', {'id': proof_id}, csrf=csrf)).status_code == 204
                    assert (await history(admin, csrf, INV, proof_id))[0]['actor'] == 'admin-01'
                assert [r['id'] for r in (await page(admin, csrf, state=label))['links']] == [proof_id]
                assert (await post(admin, INV+'/revoke', {'id': proof_id}, csrf=csrf)).status_code == 403
                assert (await post(guest, '/register', registration(issued.json()['proof'], payload['login']))).status_code == 400
            observed = await post(admin, INV+'/status', {'id': body['id']}, csrf=csrf)
            assert observed.status_code == 200 and observed.json()['link']['state'] == 'accepted' and raw not in observed.text
            assert (await post(admin, RESET+'/status', {'id': body['id']}, csrf=csrf)).json() == {'link': None}
            assert raw not in caplog.text and raw not in repr(await page(admin, csrf)) and raw not in repr(events)
        async with rig(target) as (_service, admin, _app):
            _, csrf = await sign_in(admin)
            assert [r['state'] for r in (await page(admin, csrf, state='accepted'))['links']] == ['accepted']
            assert await history(admin, csrf, INV, body['id']) == events
    asyncio.run(run())


def test_recovery_administration_replaces_only_on_new_command_and_keeps_operator_proofs_private(target):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app, '192.0.2.13') as recipient:
            installation = await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            person, _ = await ordinary(app.state.identity.entry, admin, csrf, guest)
            operator = await app.state.identity.entry.operator_recovery(installation, uuid.uuid4(), actor, 'credential-lost')
            assert (await page(admin, csrf, RESET))['links'] == []
            for route in ('history', 'revoke'):
                assert (await post(admin, f'{RESET}/{route}', {'id': str(operator.id)}, csrf=csrf)).status_code == 403
            assert (await post(admin, RESET+'/issue', {'target': str(actor), 'id': str(uuid.uuid4())}, csrf=csrf)).status_code == 403
            first = {'target': str(person), 'id': str(uuid.uuid4())}
            second = first | {'id': str(uuid.uuid4())}
            results = [await post(admin, RESET+'/issue', body, csrf=csrf) for body in (first, second, first)]
            assert [r.status_code for r in results] == [201, 201, 409]
            assert (await guest.get(PREFIX+'/account')).status_code == 200
            assert (await page(admin, csrf, RESET, state='pending'))['links'][0]['id'] == second['id']
            newer = PASSWORD+' rotated'
            reject = await post(recipient, '/recover', registration(results[0].json()['proof'], password=newer))
            assert reject.status_code == 400
            success = await post(recipient, '/recover', registration(results[1].json()['proof'], password=newer))
            assert success.status_code == 204 and 'set-cookie' not in success.headers
            assert (await guest.get(PREFIX+'/account')).status_code == 401
            assert (await sign_in(recipient, 'invited-01', newer))[0] == person
            recorded = await history(admin, csrf, RESET, second['id'])
            assert [(e['action'], e['actor'], e['target']) for e in recorded] == [
                ('recovery-redeem', None, 'invited-01'), ('recovery-issue', 'admin-01', 'invited-01')]
            assert operator.proof not in repr(await page(admin, csrf, RESET)) and results[1].json()['proof'] not in repr(recorded)
    asyncio.run(run())


def test_link_admin_guards_input_roles_origin_csrf_and_freshness(target):
    async def run():
        async with rig(target) as (service, admin, app), client(app, '192.0.2.12') as guest, client(app) as anon:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            person, guest_csrf = await ordinary(app.state.identity.entry, admin, csrf, guest)
            assert (await post(guest, '/profile', PROFILE | {'contact_email': 'never-a-recovery-key@example.invalid'}, csrf=guest_csrf)).status_code == 204
            for search, expected in [('never-a-recovery-key', []), ('admin-01', []), ('invited-01', [str(person)])]:
                result = await post(admin, RESET+'/targets', {'search': search, 'after': ''}, csrf=csrf)
                assert result.status_code == 200 and [row['id'] for row in result.json()['targets']] == expected
                assert 'contact_email' not in result.text and 'phc' not in result.text
            for browser, token, status in ((anon, csrf, 401), (guest, guest_csrf, 403)):
                assert (await post(browser, RESET+'/targets', {'search': '', 'after': ''}, csrf=token)).status_code == status
                for base in (INV, RESET):
                    for action, body in (('list', {'state': '', 'after': ''}), ('history', {'id': str(uuid.uuid4())}),
                                         ('revoke', {'id': str(uuid.uuid4())}), ('status', {'id': str(uuid.uuid4())}), ('issue', invite() if base == INV else {'id': str(uuid.uuid4()), 'target': str(person)})):
                        result = await post(browser, base+'/'+action, body, csrf=token)
                        assert result.status_code == status and set(result.json()) == {'status'}
            assert (await post(admin, INV+'/issue', invite(), csrf=guest_csrf)).status_code == 403
            assert (await post(admin, INV+'/issue', invite(), csrf=csrf, headers=HEADERS | {'Origin': 'http://127.0.0.1:5173'})).status_code == 403
            for update in ({'login': 'invalid login'}, {'minutes': '5'}, {'minutes': '10081'}, {'role': 'admin', 'minutes': '61'},
                           {'role': 'admin', 'login': ''}, {'role': 'owner'}, {'proof': crypto.new_token()}):
                response = await post(admin, INV+'/issue', invite(**update), csrf=csrf)
                assert response.status_code in {400, 403} and set(response.json()) == {'status'}
            body = {'id': str(uuid.uuid4()), 'target': str(person)}
            issued = await post(admin, RESET+'/issue', body, csrf=csrf)
            assert issued.status_code == 201
            await sql(service, "UPDATE identity_session SET fresh_until=clock_timestamp()-interval '1 sec' WHERE digest=:id", {'id': key(admin)})
            for route, payload in ((INV+'/issue', invite(role='admin')), (RESET+'/issue', body | {'id': str(uuid.uuid4())}),
                                   (RESET+'/revoke', {'id': body['id']})):
                response = await post(admin, route, payload, csrf=csrf)
                assert response.status_code == 403 and response.json() == {'status': 'fresh-password-required'}
            assert (await post(admin, INV+'/issue', invite(), csrf=csrf)).status_code == 201
    asyncio.run(run())


@pytest.mark.parametrize('ordering', ['team-first', 'logout-first', 'handoff-first', 'suspended'])
def test_one_time_receipt_ordered_at_actual_asgi_send(target, monkeypatch, ordering):
    async def run():
        async with rig(target) as (service, admin, app):
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            team_id = await team(service)
            requested = invite(team=str(team_id))
            entered, release, cancelled = asyncio.Event(), asyncio.Event(), asyncio.Event()
            body_sent = []
            observe = service.observe

            async def delay(key, handoff, **options):
                if options.get('fenced') and ordering in {'team-first', 'logout-first'}:
                    entered.set()
                    await release.wait()
                return await observe(key, handoff, **options)

            monkeypatch.setattr(service, 'observe', delay)
            async with service.engine.connect() as competitor:
                await competitor.execute(text('SELECT 1'))
                await competitor.commit()

                async def instrument(scope, receive, send):
                    status = None
                    async def guarded(message):
                        nonlocal status
                        if message['type'] == 'http.response.start':
                            status = message['status']
                            if status == 201 and ordering == 'suspended':
                                try:
                                    await release.wait()
                                except asyncio.CancelledError:
                                    cancelled.set()
                                    raise
                        if message['type'] == 'http.response.body' and status == 201:
                            with pytest.raises(DBAPIError) as error:
                                await competitor.execute(text('SELECT singleton FROM identity_installation FOR NO KEY UPDATE NOWAIT'))
                            assert error.value.orig.sqlstate == '55P03'
                            await competitor.rollback()
                            body_sent.append(True)
                        await send(message)
                    await app(scope, receive, guarded)

                async with client(instrument) as request:
                    request.cookies.set(COOKIE, admin.cookies[COOKIE], domain='127.0.0.1')
                    task = asyncio.create_task(post(request, INV+'/issue', requested, csrf=csrf))
                    if ordering in {'team-first', 'logout-first'}:
                        try:
                            await asyncio.wait_for(entered.wait(), 2)
                            action = await (team_command(admin, csrf, team_id, 'disable', 0) if ordering == 'team-first' else post(admin, '/logout', {}, csrf=csrf))
                            assert action.status_code == 204
                        finally:
                            release.set()
                    response = await task
                    assert response.status_code == {'team-first': 503, 'logout-first': 401, 'handoff-first': 201, 'suspended': 503}[ordering]
                    assert ('proof' in response.json()) == (ordering == 'handoff-first')
                    assert body_sent == ([True] if ordering == 'handoff-first' else [])
                    assert cancelled.is_set() == (ordering == 'suspended')
            assert await sql(service, 'SELECT closed_as FROM identity_entry_proof WHERE id=:id', {'id': requested['id']}) == [
                ('revoked' if ordering == 'team-first' else None,)]
    asyncio.run(run())



def test_freshness_expires_between_commit_and_receipt(target, monkeypatch):
    async def run():
        async with rig(target) as (service, admin, _app):
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            body = invite(role='admin')
            observe = service.observe

            async def delay(session, handoff, **options):
                if options.get('fenced'):
                    assert await sql(service, 'SELECT id FROM identity_entry_proof WHERE id=:id', {'id': body['id']}) == [(uuid.UUID(body['id']),)]
                    await sql(service, "UPDATE identity_session SET fresh_until=clock_timestamp()-interval '1 sec' WHERE digest=:id", {'id': session})
                return await observe(session, handoff, **options)

            monkeypatch.setattr(service, 'observe', delay)
            result = await post(admin, INV+'/issue', body, csrf=csrf)
            assert result.status_code == 503 and 'proof' not in result.json()
            status = await post(admin, INV+'/status', {'id': body['id']}, csrf=csrf)
            assert status.status_code == 200 and status.json()['link']['state'] == 'pending'
    asyncio.run(run())


def test_concurrent_same_issue_id_has_one_commit_and_no_second_bearer(target, monkeypatch):
    async def run():
        async with rig(target) as (service, admin, app), client(app) as other:
            await initialized(service, admin)
            _, csrf = await sign_in(admin)
            other.cookies.set(COOKIE, admin.cookies[COOKIE], domain='127.0.0.1')
            entry = app.state.identity.entry
            original = entry.mint
            entered, release = asyncio.Event(), asyncio.Event()
            blocker = None

            async def pause(connection, *args, **kwargs):
                nonlocal blocker
                result = await original(connection, *args, **kwargs)
                blocker = await connection.scalar(text('SELECT pg_backend_pid()'))
                entered.set()
                await release.wait()
                return result

            monkeypatch.setattr(entry, 'mint', pause)
            body = invite()
            first = asyncio.create_task(post(admin, INV+'/issue', body, csrf=csrf))
            second = None
            try:
                await asyncio.wait_for(entered.wait(), 2)
                second = asyncio.create_task(post(other, INV+'/issue', body, csrf=csrf))
                await wait_for_installation_fence(service, blocker)
            finally:
                release.set()
            a, b = await asyncio.gather(first, second)
            assert a.status_code == 201 and b.status_code == 409 and b.json() == {'status': 'already-issued'}
            assert len(await history(admin, csrf, INV, body['id'])) == 1
    asyncio.run(run())



def test_retained_audit_prevents_identity_reuse_after_proof_prune(target):
    async def run():
        async with rig(target) as (service, admin, _app):
            await initialized(service, admin)
            actor, csrf = await sign_in(admin)
            body = invite()
            assert (await post(admin, INV+'/issue', body, csrf=csrf)).status_code == 201
            # Model the independent maintenance batches leaving retained audit.
            await sql(service, 'DELETE FROM identity_entry_proof WHERE id=:id', {'id': body['id']})
            replay = await post(admin, INV+'/issue', body, csrf=csrf)
            assert replay.status_code == 409 and replay.json() == {'status': 'already-issued'}
            rows = await sql(service, 'SELECT action, actor_id FROM identity_audit WHERE proof_id=:id', {'id': body['id']})
            assert rows == [('invite-issue', actor)]
    asyncio.run(run())
