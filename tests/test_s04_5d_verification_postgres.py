"""The actual browser API over the permanent Gateway and controlled provider."""

import asyncio
import json
import os
from dataclasses import replace
from uuid import UUID, uuid4

import pytest

from test_account_entry_postgres import key, ordinary, registration, sign_in
from test_identity_postgres import client, post, pytestmark, target  # noqa: F401
from test_model_endpoints_postgres import SENTINEL
from test_s04_5c_gateway_postgres import WAIT, rig

from test_model_capacity_pools_postgres import create as pool, save as save_pool
from backend.app.model_registry.gateway import ModelGateway, Probe, Reconciliation, VerifiedTermination
from backend.app.model_registry.local_recovery import LocalRecovery, RecoveryUnavailable, lookup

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


async def command(f, phase, selection, operation, *, previous='', browser=None, csrf=None, discover=False, probe=None):
    body = {**selection, 'action_id': str(operation)}
    if discover or probe:
        body['probe'] = 'discover' if discover else probe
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
            ep = await f.endpoint('keyed', cap=1, approval=False, transport_ms=3000)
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
            assert await f.db('SELECT scope,resource_id FROM model_gateway_reservation') == [('endpoint', ep.id)]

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
            shared = await pool(f.browser, f.csrf, enabled=True, concurrency_cap=1)
            route = await f.endpoint('policy', route_pool=shared)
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
            assert (await save_pool(f.browser, f.csrf, pool=shared, enabled=False)).status_code == 204
            assert (await read(f, choice(route)))['reason'] == 'applicable-pool-unavailable'
            assert (await save_pool(f.browser, f.csrf, pool=shared, enabled=True, version='2')).status_code == 204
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


def test_s045d_local_operator_proof_after_sender_and_upstream_quiesce(target, tmp_path):
    async def workflow():
        async with rig(target, tmp_path) as f:
            shared = await pool(f.browser, f.csrf, enabled=True, concurrency_cap=1)
            ep = await f.endpoint('keyed', route_pool=shared, cap=1, approval=False, transport_ms=1200)
            alias = await f.endpoint('alias', route_pool=shared)
            independent = await f.endpoint('independent')
            await f.approve(ep, recovery=True)
            saved = await f.bind(ep, 'recoverable')
            selection = choice(**saved)
            assert (await read(f, selection))['reason'] == 'local-recovery-unavailable'
            await run_test(f, selection, expected='ineligible')
            assert not f.provider.sends

            f.recovery_path = tmp_path / 'recovery'
            f.recovery_path.mkdir(mode=0o700)
            lock = f.recovery_path / 'senders.lock'
            lock.write_text(str(uuid4()), encoding='ascii')
            lock.chmod(0o600)
            recovery = LocalRecovery(f.recovery_path)
            f.gateway = f.app.state.identity.model_gateway = ModelGateway(f.entry, f.ring, local_recovery=recovery)
            assert (await read(f, selection))['reason'] is None

            def confirm():
                assert not recovery.available()  # evidence collected under the exclusive lock
                return 'fixture/worker-cessation'

            async def exact(action):
                from uuid import UUID
                proof = await lookup(f.service.engine, action)
                return UUID(proof['attempt_id']), proof

            # A different process has a durable permit, but has not written yet.
            parked_action = await f.submit(saved)
            sender = f.start(parked_action, 'after-fence')
            await sender.event('parked')
            parked_attempt, parked_proof = await exact(parked_action)
            with pytest.raises(RecoveryUnavailable):
                recovery.attest(parked_proof, lambda: pytest.fail('active sender must prevent proof staging'))
            assert (await command(f, 'reconcile', selection, parked_action)).json()['command'] == 'proof-unavailable'
            assert len(await f.db('SELECT * FROM model_gateway_reservation')) == 2
            replacement = tmp_path / 'replacement-recovery'
            replacement.mkdir(mode=0o700)
            replacement_lock = replacement / 'senders.lock'
            replacement_lock.write_bytes(lock.read_bytes())  # even copied stamp cannot reuse the original lock
            replacement_lock.chmod(0o600)
            alternative = LocalRecovery(replacement)
            with pytest.raises(RecoveryUnavailable):
                alternative.attest(parked_proof, lambda: pytest.fail('replacement must not establish quiescence'))
            # Even a copied proof at a later verifier cannot reconcile under a different lock.
            (replacement / f'{parked_attempt}.json').write_text(json.dumps(dict(
                parked_proof, evidence_id=str(uuid4()), source='fixture/copied-proof')), encoding='ascii')
            (replacement / f'{parked_attempt}.json').chmod(0o600)
            f.app.state.identity.model_gateway = ModelGateway(f.entry, f.ring, local_recovery=alternative)
            assert (await command(f, 'reconcile', selection, parked_action)).json()['command'] == 'proof-unavailable'
            assert len(await f.db('SELECT * FROM model_gateway_reservation')) == 2
            f.app.state.identity.model_gateway = f.gateway
            await sender.stop(crash=True)
            assert not f.provider.sends
            # Killed before wire handoff, independently observed by the provider fixture.
            recovery.attest(parked_proof, confirm)
            assert (await command(f, 'reconcile', selection, parked_action)).json()['command'] == 'recorded'

            action = uuid4()
            running = asyncio.create_task(run_test(f, selection, action, parked_action))
            serial = await f.provider.observe('keyed', 'recoverable')
            await running
            attempt, proof = await exact(action)
            result = (await read(f, selection))['results'][0]
            assert (result['id'], result['state'], result['code'], result['recovery']) == (str(action), 'unresolved', 'timeout', True)
            # Sender exited, but the upstream worker is still processing. No proof.
            assert recovery.available()
            assert not any(stage == 'end' and index == serial for stage, index, _ in f.provider.trace)
            assert (await command(f, 'reconcile', selection, action)).json()['command'] == 'proof-unavailable'
            await run_test(f, choice(ep))
            refused = (await read(f, choice(ep)))['results'][0]
            assert (refused['state'], refused['code']) == ('settled', 'at-capacity')
            # The alias shares the occupied route pool; the independent endpoint does not.
            await run_test(f, choice(alias))
            aliased = (await read(f, choice(alias)))['results'][0]
            assert (aliased['state'], aliased['code']) == ('settled', 'at-capacity')
            assert f.provider.sends == [('keyed', 'recoverable')]
            separate = asyncio.create_task(run_test(f, choice(independent)))
            f.provider.end(await f.provider.observe('independent', 'model-list'))
            await separate
            assert (await read(f, choice(independent)))['results'][0]['code'] == 'verified'
            assert not any(stage == 'end' and index == serial for stage, index, _ in f.provider.trace)
            assert await f.db('SELECT attempt_id,scope,resource_id FROM model_gateway_reservation ORDER BY scope') == [
                (attempt, 'endpoint', ep.id), (attempt, 'pool', shared)]

            f.provider.end(serial, False)
            async with asyncio.timeout(WAIT):
                while not any(stage == 'end' and index == serial for stage, index, _ in f.provider.trace):
                    await asyncio.sleep(.01)
            # Controlled wrong sender evidence will not match this durable attempt.
            recovery.attest(dict(proof, sender_id=str(uuid4())), confirm)
            assert (await command(f, 'reconcile', selection, action)).json()['command'] == 'proof-unavailable'
            (f.recovery_path / f'{attempt}.json').rename(f.recovery_path / 'rejected-fixture-proof.json')
            with pytest.MonkeyPatch.context() as monkeypatch:
                def cut_publication(*args, **kwargs):
                    raise OSError('fixture publication interruption')
                monkeypatch.setattr(os, 'link', cut_publication)
                with pytest.raises(RecoveryUnavailable):
                    recovery.attest(proof, confirm)
            assert not (f.recovery_path / f'{attempt}.json').exists()
            evidence = recovery.attest(proof, confirm)
            # Reloading the guard does not change the durable file identity.
            f.app.state.identity.model_gateway = ModelGateway(f.entry, f.ring, local_recovery=LocalRecovery(f.recovery_path))
            fabricated = await post(f.browser, BASE + 'reconcile', {**selection, 'action_id': str(action), 'proof': str(evidence)}, csrf=f.csrf)
            assert fabricated.status_code == 400
            assert (await command(f, 'reconcile', selection, action)).json()['command'] == 'recorded'
            assert (await command(f, 'reconcile', selection, action)).json()['command'] == 'proof-unavailable'
            result = (await read(f, selection))['results'][0]
            assert (result['state'], result['code'], result['recovery']) == ('settled', 'confirmed-termination', False)
            assert not await f.db('SELECT * FROM model_gateway_reservation')
            assert await f.db('SELECT operator_id, evidence_id FROM model_gateway_reconciliation WHERE attempt_id=:id', {'id': attempt}) == [(f.actor, evidence)]
            assert f.provider.sends == [('keyed', 'recoverable'), ('independent', 'model-list')]
            after = asyncio.create_task(run_test(f, choice(ep), previous=refused['id']))
            f.provider.end(await f.provider.observe('keyed', 'model-list'))
            await after
            assert (await read(f, choice(ep)))['results'][0]['code'] == 'verified'
            assert parked_attempt != attempt

    asyncio.run(workflow())


def test_s045d_discovery_exact_ids_redaction_and_receipt_recovery(target, tmp_path):
    async def workflow():
        async with rig(target, tmp_path) as f:
            ep = await f.endpoint('keyed', approval=False)
            selection = choice(ep)
            action = uuid4()
            assert (await command(f, 'prepare', selection, action, discover=True)).json()['command'] == 'ineligible'
            assert not f.provider.sends
            await f.approve(ep)
            assert (await command(f, 'prepare', selection, action, discover=True)).json()['command'] == 'prepared'
            # Connection verification and model discovery have distinct intents.
            assert (await command(f, 'test', selection, action)).json()['command'] == 'conflict'
            first = asyncio.create_task(command(f, 'test', selection, action, discover=True))
            serial = await f.provider.observe('keyed', 'model-list')
            assert (await command(f, 'test', selection, action, discover=True)).json()['command'] == 'replay'
            assert (await read(f, selection))['catalog'] is None
            identifiers = ['fixture/Exact:Case', 'fixture/Exact:Case', ' fixture/bad', '\x00bad',
                           'prefix-' + SENTINEL, *[f'model{i}' for i in range(70)]]
            wire = json.dumps(dict(object='list', data=[dict(id=x, extra='private-synthetic-provider-result') for x in identifiers]))
            f.provider.end(serial, wire.encode())
            reply = await first
            assert reply.json()['command'] == 'recorded' and 'fixture/Exact:Case' not in reply.text
            expected = dict(id=str(action), ids=['fixture/Exact:Case', *[f'model{i}' for i in range(63)]], truncated=True)
            assert (await read(f, selection))['catalog'] == expected
            assert (await read(f, selection))['catalog'] == expected
            assert (await command(f, 'test', selection, action, discover=True)).json()['command'] == 'replay'
            assert f.provider.sends == [('keyed', 'model-list')]
            changed = dict(selection, endpoint_version=str(ep.version + 1))
            assert (await read(f, changed))['catalog'] is None
            saved = await f.bind(ep, 'fixture/Exact:Case')
            unrelated = await command(f, 'prepare', choice(**saved), uuid4(), discover=True)
            assert unrelated.status_code == 400
            assert await f.db('SELECT count(*) FROM model_gateway_reservation') == [(0,)]

    asyncio.run(workflow())


def test_s045d_basic_budget_and_declared_chat_probes(target, tmp_path):
    async def workflow():
        async with rig(target, tmp_path) as f:
            ep = await f.endpoint('keyed')
            record = await f.bind(ep, 'fixture-capabilities')
            selection = choice(**record)
            capped = await f.bind(ep, 'fixture-basic', settings={'max_output_tokens': 16})
            denied = await command(f, 'prepare', choice(**capped), uuid4(), probe='vision')
            assert denied.json()['command'] == 'ineligible' and not f.provider.sends

            async def drive(target, alias, probe, answer, expected, *, previous='', finish='stop', calls=None):
                action = uuid4()
                assert (await command(f, 'prepare', target, action, previous=previous, probe=probe)).json()['command'] == 'prepared'
                sent = asyncio.create_task(command(f, 'test', target, action, probe=probe))
                serial = await f.provider.observe('keyed', alias)
                message = dict(role='assistant', content=answer)
                if calls is not None:
                    message['tool_calls'] = calls
                f.provider.end(serial, json.dumps(dict(choices=[dict(index=0, finish_reason=finish, message=message)])).encode())
                assert (await sent).json()['command'] == 'recorded'
                receipt = (await read(f, target))['results'][0]
                assert (receipt['probe'], receipt['code'], receipt['state']) == (probe or 'basic', expected, 'settled')
                return action, f.provider.chat_requests[-1]

            _, capped_wire = await drive(choice(**capped), 'fixture-basic', None, None, 'chat-output-limit', finish='length')
            assert capped_wire['max_completion_tokens'] == 16
            calls = [dict(id='fixture_call', type='function', function=dict(name='verification_lookup', arguments='{"item":"test-item"}'))]
            current, body = await drive(selection, 'fixture-capabilities', 'tool-call', None, 'verified', finish='tool_calls', calls=calls)
            assert body['max_completion_tokens'] == 512 and body['tools'][0]['function']['name'] == 'verification_lookup'
            current, body = await drive(selection, 'fixture-capabilities', 'tool-result', '6721', 'verified', previous=current)
            assert body['messages'][-1] == {'role': 'tool', 'tool_call_id': 'verification_call', 'content': '6721'}
            current, body = await drive(selection, 'fixture-capabilities', 'vision', 'red', 'vision-not-confirmed', previous=current)
            content = body['messages'][0]['content']
            assert content[1]['image_url']['url'].startswith('data:image/png;base64,')
            current, _ = await drive(selection, 'fixture-capabilities', 'vision', 'Blue', 'verified', previous=current)
            activated = BASE + 'activate'
            assert not (await read(f, selection))['ready']
            assert (await post(f.browser, activated, selection, csrf=f.csrf)).json()['command'] == 'ineligible'
            _, _ = await drive(selection, 'fixture-capabilities', None, 'ok', 'verified', previous=current)
            assert not (await read(f, selection))['ready']
            assert (await post(f.browser, activated, selection, csrf=f.csrf)).json()['command'] == 'ineligible'
            capped_selection = choice(**capped)
            last = (await read(f, capped_selection))['results'][0]['id']
            _, _ = await drive(capped_selection, 'fixture-basic', None, 'ok', 'verified', previous=last)
            assert len(f.provider.sends) == 7 and not await f.db('SELECT * FROM model_gateway_reservation')
            assert not await f.db('SELECT id FROM model_binding WHERE enabled')
            assert (await read(f, capped_selection))['ready']
            assert (await post(f.browser, activated, capped_selection, csrf='x')).status_code == 403
            changed = dict(capped_selection, endpoint_version=str(ep.version + 1))
            assert (await post(f.browser, activated, changed, csrf=f.csrf)).json()['command'] == 'ineligible'
            assert (await post(f.browser, activated, capped_selection, csrf=f.csrf)).json()['command'] == 'recorded'
            assert (await post(f.browser, activated, capped_selection, csrf=f.csrf)).json()['command'] == 'replay'
            assert (await read(f, capped_selection))['reason'] == 'candidate-already-enabled'
            assert await f.db('SELECT activated_by, cardinality(capability_receipts) FROM model_operation_verification') == [(f.actor, 0)]
            assert len(f.provider.sends) == 7
            listed = await post(f.browser, f'/admin/model-services/config/endpoints/{ep.id}/bindings/list',
                                {'after_id': '', 'model_id': str(record['model'].id)}, csrf=f.csrf)
            assert listed.status_code == 200 and [row['id'] for row in listed.json()['items']] == [str(record['binding'].id)]

    asyncio.run(workflow())


def test_s045d_tei_metadata_and_embedding_observations_without_activation(target, tmp_path):
    async def workflow():
        async with rig(target, tmp_path) as f:
            dense_endpoint = await f.endpoint('dense')
            sparse_endpoint = await f.endpoint('sparse', native=True, approval=False)
            rank_endpoint = await f.endpoint('reranker', native=True)

            async def drive(target, route, alias, data, probe=None):
                action = uuid4()
                rows = (await read(f, target))['results']
                assert (await command(f, 'prepare', target, action, previous=rows[0]['id'] if rows else '', probe=probe)).json()['command'] == 'prepared'
                sending = asyncio.create_task(command(f, 'test', target, action, probe=probe))
                start = await f.provider.observe(route, alias)
                f.provider.end(start, json.dumps(data).encode())
                assert (await sending).json()['command'] == 'recorded'
                status = await read(f, target)
                assert status['results'][0]['state'] == 'settled' and status['results'][0]['code'] == 'verified'
                return status

            assert (await read(f, choice(dense_endpoint)))['tei_reason'] == 'tei-prefix-unsupported'
            denied = await command(f, 'prepare', choice(sparse_endpoint), uuid4(), probe='tei-info')
            assert denied.json()['command'] == 'ineligible' and not f.provider.sends
            await f.approve(sparse_endpoint)
            metadata = dict(model_id='Fixture/SPLADE', model_sha='checkpoint-1', model_type={'embedding': {'pooling': 'splade'}},
                            max_input_length=512, private='private-synthetic-provider-result')
            tei = await drive(choice(sparse_endpoint), 'sparse', 'tei-info', metadata, 'tei-info')
            assert tei['inspection'] == dict(id=tei['results'][0]['id'], model_id='Fixture/SPLADE', model_revision='checkpoint-1',
                                              operation='learned_sparse_embedding', max_input_length=512)
            assert (await read(f, choice(sparse_endpoint)))['inspection'] == tei['inspection']
            dense = await f.bind(dense_endpoint, 'Fixture/Dense', contract=('dense_embedding', 'openai-compatible-embeddings', 'embeddings',
                                {'send_dimensions': False, 'space': {'query_prefix': 'q: '}}), model_revision=None)
            sparse = await f.bind(sparse_endpoint, 'Fixture/SPLADE', contract=('learned_sparse_embedding', 'tei-embed-sparse', 'embed_sparse', {}),
                                 model_revision=None)
            dense_status = await drive(choice(**dense), 'dense', 'dense-embedding', {'data': [{'index': 0, 'embedding': [0.1, 0.2, 0.3]}]}, 'embedding-shape')
            assert dense_status['reason'] == 'embedding-version-unknown'
            assert dense_status['shape'] == dict(id=dense_status['results'][0]['id'], dimension=3, sparse_entries=None)
            sparse_status = await drive(choice(**sparse), 'sparse', 'sparse-embedding', [[{'index': 92000, 'value': 0.5}]], 'embedding-shape')
            assert sparse_status['reason'] == 'embedding-version-unknown'
            assert sparse_status['shape'] == dict(id=sparse_status['results'][0]['id'], dimension=None, sparse_entries=1)
            rank = await f.bind(rank_endpoint, 'Fixture/Reranker', contract=('rerank', 'tei-native-rerank', 'rerank', {'top_n': 2}))
            rank_status = await drive(choice(**rank), 'reranker', 'native-rerank', [{'index': 1, 'score': .9}, {'index': 0, 'score': .1}])
            assert rank_status['shape'] is None
            assert len(f.provider.sends) == 4
            assert not await f.db('SELECT id FROM model_binding WHERE enabled')
            assert not await f.db('SELECT * FROM model_gateway_reservation')

    asyncio.run(workflow())


def test_s045d_preview_plan_reads_are_scoped_and_all_or_none(target, tmp_path):
    from backend.app.model_registry.development_plan import inspect_plan, load

    async def workflow():
        async with rig(target, tmp_path) as f:
            directory = tmp_path / 'plan'
            directory.mkdir(mode=0o700)
            lock = directory / 'senders.lock'
            lock.write_text(str(uuid4()), encoding='ascii')
            lock.chmod(0o600)
            recovery = LocalRecovery(directory)
            gateway = f.app.state.identity.model_gateway = ModelGateway(f.entry, f.ring, local_recovery=recovery)
            ep = await f.endpoint('keyless', approval=False)
            await f.approve(ep, recovery=True)
            action = uuid4()
            plan = {'steps': [{'endpoint': {'id': str(ep.id), 'version': ep.version}, 'action_id': str(action), 'probe': 'discover'}]}
            manifest = directory / 'live-check-plan.json'
            manifest.write_text(json.dumps(plan))
            manifest.chmod(0o600)
            assert load(recovery) is not None
            async with f.service.db() as db:
                actor, _ = await f.entry.admin(db, f.session.digest, f.csrf, fresh=False)
                found = await inspect_plan(db, None, actor, gateway=gateway, session=f.session)
                assert [(item['id'], item['probe'], item['used']) for item in found['steps']] == [(str(action), 'discover', False)]
                plan['steps'].append(dict(plan['steps'][0], action_id=str(uuid4()), endpoint={'id': str(ep.id), 'version': ep.version+1}))
                manifest.write_text(json.dumps(plan))
                assert await inspect_plan(db, None, actor, gateway=gateway, session=f.session) == {'steps': []}
                plan['steps'][1] = dict(plan['steps'][0], action_id=str(uuid4()), probe='vision')
                manifest.write_text(json.dumps(plan))
                assert await inspect_plan(db, None, actor, gateway=gateway, session=f.session) == {'steps': []}
            assert (await post(f.browser, BASE+'development-plan', {}, csrf=f.csrf)).status_code == 404
            assert not f.provider.sends

    asyncio.run(workflow())
