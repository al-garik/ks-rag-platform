"""The actual browser API over the permanent Gateway and controlled provider."""

import asyncio
from dataclasses import replace
from uuid import uuid4

from test_account_entry_postgres import key, ordinary, registration, sign_in
from test_identity_postgres import client, post, pytestmark, target  # noqa: F401
from test_model_endpoints_postgres import SENTINEL
from test_s04_5c_gateway_postgres import WAIT, rig

from backend.app.model_registry.gateway import ModelGateway, Probe, Reconciliation, VerifiedTermination

BASE = '/admin/model-services/verification/'


def choice(endpoint, binding=None, model=None, operation=None):
    fields = {'endpoint_id': str(endpoint.id), 'endpoint_version': str(endpoint.version)}
    if binding:
        fields.update(binding_id=str(binding.id), binding_version=str(binding.version),
                      model_id=str(model.id), model_version=str(model.version), operation=str(operation))
    return fields


async def read(f, selection):
    reply = await post(f.browser, BASE + 'read', selection, csrf=f.csrf)
    assert reply.status_code == 200
    assert SENTINEL not in reply.text and 'private-synthetic-provider-result' not in reply.text
    assert reply.headers['cache-control'] == 'no-store'
    return reply.json()


async def command(f, phase, selection, operation, *, previous='', browser=None, csrf=None):
    body = {**selection, 'action_id': str(operation)}
    if phase == 'prepare':
        body['previous'] = str(previous)
    return await post(browser or f.browser, BASE + phase, body, csrf=csrf or f.csrf)


async def run_test(f, selection, operation=None, previous='', *, expected='recorded'):
    operation = operation or uuid4()
    prepared = await command(f, 'prepare', selection, operation, previous=previous)
    assert prepared.status_code == 200
    result = prepared.json()['command']
    if result == 'prepared':
        driven = await command(f, 'test', selection, operation)
        assert driven.status_code == 200
        result = driven.json()['command']
    assert result == expected


def test_s045d_one_send_exact_revision_authority_and_recovery(target, tmp_path):
    async def workflow():
        async with rig(target, tmp_path) as f:
            ep = await f.endpoint('keyed', approval=False, transport_ms=3000)
            saved = await f.bind(ep, 'A-candidate')
            selection = choice(**saved)
            assert (await read(f, selection))['reason'] == 'egress_denied'
            await run_test(f, selection, expected='ineligible')
            assert not f.provider.sends
            await f.approve(ep)
            assert (await read(f, selection))['reason'] is None
            action = uuid4()
            running = asyncio.create_task(run_test(f, selection, action))
            serial = await f.provider.observe('keyed', 'A-candidate')
            assert (await read(f, selection))['results'][0]['state'] == 'pending'
            await asyncio.gather(run_test(f, selection, action, expected='replay'), run_test(f, selection, expected='changed'))
            assert (await command(f, 'test', selection, action)).json()['command'] == 'replay'
            assert (await command(f, 'prepare', choice(ep), action)).json()['command'] == 'conflict'
            assert (await command(f, 'test', choice(ep), action)).json()['command'] == 'conflict'
            await run_test(f, choice(ep))
            busy = (await read(f, choice(ep)))['results'][0]
            assert (busy['state'], busy['code']) == ('settled', 'at-capacity')
            await running
            uncertain = (await read(f, selection))['results'][0]
            assert (uncertain['id'], uncertain['state'], uncertain['code']) == (str(action), 'unresolved', 'timeout')
            await run_test(f, choice(ep), previous=busy['id'])
            assert (await read(f, choice(ep)))['results'][0]['code'] == 'at-capacity'
            assert f.provider.sends == [('keyed', 'A-candidate')]
            [(attempt, sender)] = await f.db('SELECT attempt_id, sender_id FROM model_gateway_operation WHERE id=:id', {'id': action})
            assert len(await f.db('SELECT * FROM model_gateway_reservation')) == 2

            async with client(f.app, '192.0.2.31') as guest:
                _, csrf = await ordinary(f.entry, f.browser, f.csrf, guest)
                denied = await post(guest, BASE + 'read', selection, csrf=csrf)
                assert denied.status_code == 403 and str(action) not in denied.text
                denied = await command(f, 'test', selection, action, browser=guest, csrf=csrf)
                assert denied.status_code == 403

            async with client(f.app, '192.0.2.32') as other:
                invite = await f.entry.issue_invitation(key(f.browser), f.csrf, role='admin', bound_login='second-admin')
                assert (await post(other, '/register', registration(invite.proof, 'second-admin'))).status_code == 204
                _, csrf = await sign_in(other, 'second-admin')
                projection = await post(other, BASE + 'read', selection, csrf=csrf)
                assert projection.status_code == 200 and projection.json()['results'] == []
                assert (await command(f, 'prepare', selection, action, browser=other, csrf=csrf)).status_code == 403
                assert (await command(f, 'test', selection, action, browser=other, csrf=csrf)).status_code == 403

            evidence_id = uuid4()
            match_attempt, quiescent = False, False

            async def verify(exact):
                assert (exact.operation_id, exact.attempt_id, exact.sender_id, exact.endpoint) == (action, attempt, sender, ep)
                if not quiescent:
                    return None
                if not match_attempt:
                    exact = replace(exact, attempt_id=uuid4())
                return VerifiedTermination(exact, evidence_id, Reconciliation.TERMINATION)

            verifier = ModelGateway(f.entry, f.ring, termination_verifier=verify)
            assert not await f.app.state.identity.model_gateway.reconcile(action, attempt, f.session)
            assert not await verifier.reconcile(action, attempt, f.session)
            f.provider.end(serial, False)
            async with asyncio.timeout(WAIT):
                while not any(stage == 'end' and pos == serial for stage, pos, _ in f.provider.trace):
                    await asyncio.sleep(.01)
            # The exact request task returned before proof, and the fixture
            # independently observed its provider worker ending.
            assert running.done()
            quiescent = True
            assert not await verifier.reconcile(action, attempt, f.session)
            match_attempt = True
            assert await verifier.reconcile(action, attempt, f.session)
            assert not await verifier.reconcile(action, attempt, f.session)
            assert (await read(f, selection))['results'][0]['code'] == 'confirmed-termination'
            assert await f.db('SELECT attempt_id, operator_id, evidence_id FROM model_gateway_reconciliation') == [(attempt, f.actor, evidence_id)]
            assert not await f.db('SELECT * FROM model_gateway_reservation')

            previous = (await read(f, choice(ep)))['results'][0]['id']
            fresh = uuid4()
            after = asyncio.create_task(run_test(f, choice(ep), fresh, previous))
            f.provider.end(await f.provider.observe('keyed', 'model-list'))
            await after
            assert (await read(f, choice(ep)))['results'][0]['code'] == 'verified'
            await run_test(f, choice(ep), fresh, previous, expected='replay')
            revised = await f.endpoint('keyed', endpoint=ep.id, version=2, cap=2, approval=False)
            view = await read(f, choice(revised))
            assert view['reason'] == 'egress_denied' and view['results'][0]['code'] == 'verified'
            assert not any(result['current'] for result in view['results'])
            assert (await read(f, choice(ep)))['reason'] == 'binding-changed'
            assert f.provider.sends == [('keyed', 'A-candidate'), ('keyed', 'model-list')]

    asyncio.run(workflow())


def test_s045d_preflight_policy_custody_and_pre_send_expiry(target, tmp_path):
    async def workflow():
        async with rig(target, tmp_path) as f:
            route = await f.endpoint('policy')
            action = uuid4()
            assert (await command(f, 'prepare', choice(route), action)).json()['command'] == 'prepared'
            assert (await read(f, choice(route)))['results'][0]['state'] == 'prepared'
            assert (await command(f, 'prepare', choice(route), action)).json()['command'] == 'replay'
            assert not f.provider.sends  # Lost prepare acknowledgement cannot dispatch.
            await f.approve(route, scope='10.1.1.0/24')
            assert (await read(f, choice(route)))['reason'] == 'egress_denied'
            await f.approve(route, forwarding='external')
            assert (await read(f, choice(route)))['reason'] == 'forwarding-policy-incompatible'
            await f.approve(route)
            await f.db('UPDATE model_gateway_limit SET enabled=false')
            assert (await read(f, choice(route)))['reason'] == 'capacity-unavailable'
            await f.db('UPDATE model_gateway_limit SET enabled=true')
            rate = await f.endpoint(rate_per_minute=1, retries=2)
            view = await read(f, choice(rate))
            assert view['reason'] == 'rate-policy-unsupported' and view['retries_ignored']
            await run_test(f, choice(rate), expected='ineligible')
            keyed = await f.endpoint('keyed')
            gateway = f.app.state.identity.model_gateway
            from backend.app.model_registry.custody import OperatorKeys
            f.app.state.identity.model_gateway = ModelGateway(f.entry, OperatorKeys(None, {}))
            assert (await read(f, choice(keyed)))['reason'] == 'credential-unavailable'
            await run_test(f, choice(keyed), expected='ineligible')
            f.app.state.identity.model_gateway = gateway
            expiry = await f.endpoint('expiry', queue_ms=1)
            action = await f.submit({'endpoint': expiry}, probe=Probe.MODEL_LIST)
            await asyncio.sleep(.01)
            row = (await read(f, choice(expiry)))['results'][0]
            assert (row['id'], row['state'], row['code']) == (str(action), 'settled', 'queue-expired')
            await run_test(f, choice(expiry), operation=action, expected='replay')
            assert not f.provider.sends
            assert not await f.db('SELECT * FROM model_gateway_reservation')

    asyncio.run(workflow())


def test_s045d_blank_chat_terminates_without_verifying(target, tmp_path):
    async def workflow():
        async with rig(target, tmp_path) as f:
            ep = await f.endpoint()
            selection = choice(**await f.bind(ep, 'blank-answer'))
            sending = asyncio.create_task(run_test(f, selection))
            f.provider.end(await f.provider.observe('proxy', 'blank-answer'))
            await sending
            result = (await read(f, selection))['results'][0]
            assert (result['state'], result['code'], result['current']) == ('settled', 'no-chat-answer', True)
            assert not await f.db('SELECT * FROM model_gateway_reservation')

    asyncio.run(workflow())
