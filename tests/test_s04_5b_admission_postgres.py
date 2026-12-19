"""R09: provider-observed concurrency and durable faults in the managed test slot."""

import asyncio
import socket
from contextlib import asynccontextmanager
from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy import text

from research.s04_5b_admission import Ledger, Pin
from s045b_provider_fixture import Channel, Harness, Provider, RECEIPT, close_writer, frame, until
from test_identity_postgres import pytestmark, target  # noqa: F401 - managed isolated profile


A = Pin('a', 1, 'proxy', 'route', 'A')
B = Pin('b', 1, 'proxy', 'route', 'B', 'dense')
X = Pin('x', 1, 'alias', 'A', 'A')
Y = Pin('y', 1, 'duplicate', 'B', 'B', 'rerank')
Z = Pin('z', 1, 'other', None, None, 'connection-probe')
CAPS = {'global': 6, 'endpoint:proxy': 4, 'endpoint:alias': 2, 'endpoint:duplicate': 3,
        'endpoint:other': 3, 'pool:route': 3, 'pool:A': 1, 'pool:B': 2}


@asynccontextmanager
async def rig(**limits):
    ledger = Ledger()
    harness = Harness()
    caps = CAPS | limits
    try:
        await ledger.setup()
        await ledger.configure(limits={k: (v, True) for k, v in caps.items()}, pins=(A, B, X, Y, Z),
                               actors=dict.fromkeys(('admin', 'agent', 'ingestor'), True))
        yield ledger, harness, caps
    finally:
        try:
            await harness.close()
        finally:
            await ledger.close()


async def receive(worker):
    _, _, attempt = await worker.started()
    await worker.finish()
    assert await worker.message('outcome') == 'received'
    await worker.join()
    return attempt


async def no_transaction(ledger):
    rows = await ledger.read("""SELECT count(*) FROM pg_stat_activity WHERE datname=current_database()
        AND pid<>pg_backend_pid() AND state='idle in transaction'""")
    assert rows == [(0,)]


def test_independent_bindings_alias_and_atomic_pool_refusal(target):
    async def run():
        async with rig(**{'global': 4}) as (ledger, h, caps):
            a = await h.launch(A, actor='admin')
            b1 = await h.launch(B, actor='agent')
            b2 = await h.launch(B, actor='ingestor')
            for w in (a, b1, b2):
                await w.started()
            x = await h.launch(X)
            b3 = await h.launch(B)
            await x.message('queued')
            await b3.message('queued')
            # Both refusers already tried all scopes. The last global slot is still usable.
            assert await ledger.read('SELECT count(*) FROM r09_charge WHERE effect IN (:x,:b)', x=x.op, b=b3.op) == [(0,)]
            z = await h.launch(Z)
            await z.started()
            assert set(h.provider.starts()) == {w.op for w in (a, b1, b2, z)}
            await no_transaction(ledger)
            await receive(z)
            await x.still_queued()  # A held on another endpoint/URL; global now has space.
            await receive(b1)
            await b3.started()
            await x.still_queued()
            await receive(a)
            await receive(x)
            await receive(b2)
            await receive(b3)
            peak = h.provider.assert_trace(caps, [w.op for w in (a, b1, b2, x, b3, z)])
            assert (peak['global'], peak['pool:route'], peak['pool:A'], peak['pool:B']) == (4, 3, 1, 2)
    asyncio.run(run())


def test_duplicate_pool_references_use_one_charge_and_share_across_endpoints(target):
    async def run():
        async with rig() as (ledger, h, caps):
            y = await h.launch(Y)
            await y.started()
            b = await h.launch(B)
            await b.started()  # B is still available up to 2, not exhausted by a double reference.
            second = await h.launch(Y, fault='park-queued')
            await second.message('queued')
            # Both admitted workers are parked in provider I/O; the refuser is parked outside
            # the database. NOWAIT checks the actual conflicting gate lock, not timing.
            assert await ledger.read('SELECT id FROM r09_gate WHERE id=1 FOR UPDATE NOWAIT') == [(1,)]
            assert h.provider.starts() == [y.op, b.op]
            assert await ledger.read('SELECT key FROM r09_charge WHERE effect=:e ORDER BY key', e=y.op) == [
                ('endpoint:duplicate',), ('global',), ('pool:B',)]
            await receive(b)
            second.resume_queue()
            await receive(second)
            await receive(y)
            peak = h.provider.assert_trace(caps, [y.op, b.op, second.op])
            assert peak['pool:B'] == 2
    asyncio.run(run())


@pytest.mark.parametrize('limiting,pins', [
    ('global', (B, X, Z)), ('endpoint:proxy', (A, B, B)), ('pool:route', (A, B, B)),
])
def test_simultaneous_processes_contend_at_each_scope(target, limiting, pins):
    async def run():
        async with rig(**{limiting: 2}) as (ledger, h, caps):
            workers = [await h.launch(pin, go=False) for pin in pins]
            for w in workers:
                w.go()
            await until(lambda: [w for w in workers if w.control.poll()])
            waiter, = [w for w in workers if w.control.poll()]
            await waiter.message('queued')
            active = [w for w in workers if w is not waiter]
            for w in active:
                await w.started()
            assert set(h.provider.starts()) == {w.op for w in active}
            assert await ledger.read('SELECT count(*) FROM r09_charge WHERE effect=:e', e=waiter.op) == [(0,)]
            await no_transaction(ledger)
            await receive(active[0])
            await receive(waiter)
            await receive(active[1])
            assert h.provider.assert_trace(caps, [w.op for w in workers])[limiting] == 2
    asyncio.run(run())


@pytest.mark.parametrize('limiting', ['global', 'endpoint:proxy', 'pool:route'])
def test_cap_reduction_drain_live_and_uncertain_across_revisions(target, limiting):
    async def run():
        async with rig(**{limiting: 3}) as (ledger, h, caps):
            a = await h.launch(A, fault='crash-busy')
            await a.started()
            await a.join(44)  # Provider remains active, ledger must still count it.
            b1 = await h.launch(B)
            await b1.started()
            b2 = await h.launch(B)
            await b2.started()
            stale = await h.launch(B)
            await stale.message('queued')
            revised = replace(B, revision=2)
            await ledger.configure(limits={limiting: (2, True)}, pins=(revised,))
            h.provider.cap_edits[len(h.provider.trace)] = {limiting: 2}
            assert await stale.message('outcome') == 'denied'
            await stale.join()
            candidate = await h.launch(revised)
            await candidate.message('queued')
            await receive(b1)
            await candidate.still_queued()  # Occupancy == new cap; includes crashed sender.
            assert h.provider.starts() == [a.op, b1.op, b2.op]
            await no_transaction(ledger)
            await receive(b2)
            await receive(candidate)
            _, _, attempt = await a.started()
            await a.finish('terminate')
            assert await ledger.resolve_observed(a.op, attempt, h.provider.confirmed[a.op, attempt])
            assert h.provider.assert_trace(caps, [a.op, b1.op, b2.op, candidate.op])[limiting] == 3
    asyncio.run(run())


def test_duplicate_submission_receipt_restart_and_intent_conflict(target):
    async def run():
        async with rig() as (ledger, h, caps):
            op = uuid4()
            pair = [await h.launch(A, op=op, go=False) for _ in range(2)]
            for w in pair:
                w.go()
            sent = await until(lambda: next((w for w in pair if w.channel.request), None))
            duplicate, = [w for w in pair if w is not sent]
            assert await duplicate.message('outcome') == 'held'
            await duplicate.join()
            conflict = await h.launch(B, op=op)
            assert await conflict.message('outcome') == 'conflict'
            await conflict.join()
            attempt = await receive(sent)
            replay = await h.launch(A, op=op)
            assert await replay.message('outcome') == 'received'
            assert await replay.message('receipt') == (attempt, RECEIPT)
            await replay.join()
            assert await ledger.status(op) == ('received', attempt, RECEIPT)
            assert op != attempt
            h.provider.assert_trace(caps, [op])
    asyncio.run(run())


@pytest.mark.parametrize('fault,exit_code', [('before-fence', 41), ('before-commit', 42)])
def test_crash_before_commit_rolls_back_and_operation_can_resume(target, fault, exit_code):
    async def run():
        async with rig() as (ledger, h, caps):
            dead = await h.launch(A, fault=fault)
            await dead.join(exit_code)
            await until(dead.channel.closed.is_set)
            if fault == 'before-commit':
                # Wait for the dead backend's transaction rollback, not just local process exit.
                async with ledger.write():
                    pass
            assert await ledger.status(dead.op) == ('queued', None, None)
            assert await ledger.read('SELECT count(*) FROM r09_charge') == [(0,)]
            assert not h.provider.starts()
            restarted = await h.launch(A, op=dead.op)
            attempt = await receive(restarted)
            assert await ledger.status(dead.op) == ('received', attempt, RECEIPT)
            h.provider.assert_trace(caps, [dead.op])
    asyncio.run(run())


def test_expiry_and_current_revocation_before_send(target):
    async def run():
        async with rig() as (ledger, h, caps):
            active = await h.launch(A)
            await active.started()
            expiring = await h.launch(X, ttl=1.5)
            await expiring.message('queued')
            stale = await h.launch(X, actor='agent')
            await stale.message('queued')
            await ledger.configure(actors={'agent': False})
            assert await stale.message('outcome') == 'denied'
            await stale.join()
            assert await expiring.message('outcome') == 'expired'
            await expiring.join()
            before = await h.launch(X, fault='before-fence', ttl=.01)
            await before.join(41)
            # Retrying with a longer TTL must not extend an existing effect's deadline.
            replay = await h.launch(X, op=before.op, ttl=18, go=False)
            await receive(active)
            replay.go()
            assert await replay.message('outcome') == 'expired'
            await replay.join()
            assert await ledger.status(before.op) == ('expired', None, None)
            h.provider.assert_trace(caps, [active.op])
    asyncio.run(run())


def test_queue_expiry_during_postgres_gate_wait(target):
    async def run():
        async with rig() as (ledger, h, caps):
            expired = await h.launch(A, fault='before-fence', ttl=1.25)
            await expired.join(41)
            # Start a direct second process retry with a durable queued effect, but make its
            # first mutation wait on the PostgreSQL gate until the DB clock passes expiry, directly at authorization.
            retry = await h.launch(A, op=expired.op, fault='resume-queued', go=False)
            async with ledger.write() as blocker:
                retry.go()
                async with asyncio.timeout(1):
                    while not (await blocker.execute(text('''SELECT EXISTS (SELECT 1 FROM pg_stat_activity
                          WHERE datname=current_database() AND cardinality(pg_blocking_pids(pid))>0)'''))).scalar_one():
                        await blocker.execute(text('SELECT pg_stat_clear_snapshot()'))
                        await asyncio.sleep(.01)
                now = text('SELECT clock_timestamp() >= expires FROM r09_effect WHERE id=:id')
                assert not (await blocker.execute(now, dict(id=expired.op))).scalar_one()
                async with asyncio.timeout(1.7):
                    while not (await blocker.execute(now, dict(id=expired.op))).scalar_one():
                        await asyncio.sleep(.02)
            assert await retry.message('outcome') == 'expired'
            await retry.join()
            h.provider.assert_trace(caps, [])
    asyncio.run(run())


def test_crash_after_authorization_before_write_requires_verified_reset(target):
    async def run():
        async with rig() as (ledger, h, caps):
            dead = await h.launch(A, fault='before-write')
            dead.permit = await dead.message('permit')
            await dead.join(43)
            await until(dead.channel.closed.is_set)
            attempt = dead.permit
            assert await ledger.status(dead.op) == ('held', attempt, None)
            duplicate = await h.launch(A, op=dead.op)
            assert await duplicate.message('outcome') == 'held'
            await duplicate.join()
            alias = await h.launch(X)
            await alias.message('queued')
            assert not h.provider.starts()
            assert not h.provider.verified_reset(dead, uuid4())
            assert not await ledger.resolve_observed(dead.op, attempt, None)
            await alias.still_queued()
            proof = h.provider.verified_reset(dead, attempt)
            results = await asyncio.gather(*(ledger.resolve_observed(dead.op, attempt, proof) for _ in range(2)))
            assert sorted(results) == [False, True]
            assert await ledger.status(dead.op) == ('reset', attempt, None)
            assert await ledger.read('SELECT actor,outcome,evidence FROM r09_resolution WHERE attempt=:a', a=attempt) == [
                ('synthetic-operator', 'reset', 'joined-sender-closed-unused-channel')]
            await receive(alias)
            replay = await h.launch(A, op=dead.op)
            assert await replay.message('outcome') == 'reset'
            await replay.join()
            h.provider.assert_trace(caps, [alias.op])
    asyncio.run(run())


@pytest.mark.parametrize('fault,outcome', [
    ('timeout', 'timeout'), ('interrupted', 'interrupted'), ('cancel', 'cancelled'),
    ('crash-busy', None), ('after-response', None),
])
def test_local_failure_never_releases_before_exact_reconciliation(target, fault, outcome):
    async def run():
        async with rig() as (ledger, h, caps):
            failed = await h.launch(A, fault=fault)
            _, op, attempt = await failed.started()
            if fault == 'after-response':
                await failed.finish()
                await failed.join(45)
            elif fault == 'crash-busy':
                await failed.join(44)
            else:
                assert await failed.message('outcome') == outcome
                await failed.join()
            if fault != 'after-response':
                assert h.provider.active == {(op, attempt): 'a'}
            assert await ledger.status(op) == ('held', attempt, None)
            duplicate = await h.launch(A, op=op)
            assert await duplicate.message('outcome') == 'held'
            await duplicate.join()
            alias = await h.launch(X)
            await alias.message('queued')
            assert h.provider.starts() == [op]
            assert not h.provider.verified_reset(failed, attempt)
            assert not await ledger.resolve_observed(op, attempt, None)
            await no_transaction(ledger)
            if fault != 'after-response':
                await failed.finish('terminate')
            proof = h.provider.confirmed[op, attempt]
            assert not await ledger.resolve_observed(op, uuid4(), proof)
            assert not await ledger.resolve_observed(uuid4(), attempt, proof)
            await alias.still_queued()  # Provider now idle, but capacity is not yet reconciled.
            assert h.provider.starts() == [op]
            assert await ledger.resolve_observed(op, attempt, proof)
            expected = ('received', attempt, RECEIPT) if fault == 'after-response' else ('terminated', attempt, None)
            assert await ledger.status(op) == expected
            assert not await ledger.resolve_observed(op, attempt, proof)
            await receive(alias)
            replay = await h.launch(A, op=op)
            assert await replay.message('outcome') == expected[0]
            if expected[0] == 'received':
                assert await replay.message('receipt') == (attempt, RECEIPT)
            await replay.join()
            h.provider.assert_trace(caps, [op, alias.op])
    asyncio.run(run())


def test_audited_reset_after_verified_provider_stop(target):
    async def run():
        async with rig() as (ledger, h, caps):
            dead = await h.launch(A, fault='live-reset')
            _, op, attempt = await dead.started()
            await dead.message('parked')
            alias = await h.launch(X)
            await alias.message('queued')
            assert not h.provider.verified_reset(dead, attempt)  # Provider still busy.
            await dead.finish('reset')
            assert dead.process.exitcode is None and not h.provider.verified_reset(dead, attempt)
            dead.control.send('exit')
            await dead.join()
            assert (op, attempt) not in h.provider.confirmed
            await alias.still_queued()
            assert not h.provider.verified_reset(dead, uuid4())
            proof = h.provider.verified_reset(dead, attempt)
            assert await ledger.resolve_observed(op, attempt, proof)
            assert await ledger.read('SELECT actor,outcome,evidence FROM r09_resolution WHERE attempt=:a', a=attempt) == [
                ('synthetic-operator', 'reset', 'joined-sender-provider-controlled-stop')]
            await receive(alias)
            replay = await h.launch(A, op=op)
            assert await replay.message('outcome') == 'reset'
            await replay.join()
            h.provider.assert_trace(caps, [op, alias.op])
    asyncio.run(run())


def test_distinct_binding_pools_are_enforced_with_room_at_every_other_scope(target):
    async def run():
        async with rig(**{'pool:route': 4}) as (ledger, h, caps):
            b1 = await h.launch(B)
            b2 = await h.launch(B)
            await b1.started()
            await b2.started()
            b3 = await h.launch(B)
            await b3.message('queued')  # Global, proxy, route all still have room.
            x = await h.launch(X)
            await x.started()
            a = await h.launch(A)
            await a.message('queued')  # Distinct A pool is full, even from the other endpoint.
            await receive(x)
            await a.started()  # A overlaps B+B; B's binding pool remains independently full.
            await b3.still_queued()
            await receive(b1)
            await receive(b3)
            await receive(a)
            await receive(b2)
            peak = h.provider.assert_trace(caps, [w.op for w in (b1, b2, b3, x, a)])
            assert (peak['pool:route'], peak['pool:A'], peak['pool:B']) == (3, 1, 2)
    asyncio.run(run())


def test_recovery_dispatches_the_durable_pin_and_rechecks_its_revision(target):
    async def run():
        async with rig() as (ledger, h, caps):
            first = await h.launch(A, fault='before-fence')
            await first.join(41)
            recovered = await h.launch(B, op=first.op, fault='resume-queued')
            route, op, _ = await recovered.started()
            assert (route, op) == ('a', first.op)  # From the wire, not the recovery argument.
            await receive(recovered)
            next_op = await h.launch(B, fault='before-fence')
            await next_op.join(41)
            await ledger.configure(pins=(replace(B, revision=2),))
            denied = await h.launch(A, op=next_op.op, fault='resume-queued')
            assert await denied.message('outcome') == 'denied'
            await denied.join()
            assert await ledger.status(next_op.op) == ('denied', None, None)
            h.provider.assert_trace(caps, [first.op])
    asyncio.run(run())


def test_provider_oracle_detects_a_second_write_on_the_same_channel():
    async def run():
        provider, channel = Provider(), Channel(None)
        op, attempt = uuid4(), uuid4()
        server, client = socket.socketpair()
        task = asyncio.create_task(provider.serve(server, channel))
        _, writer = await asyncio.open_connection(sock=client)
        try:
            request = frame('a', str(op), str(attempt))
            writer.write(request + request)
            await writer.drain()
            writer.write_eof()
            assert await until(lambda: channel.request) == ('a', op, attempt)
            channel.finish.set()
            with pytest.raises(AssertionError, match='extra request bytes'):
                await asyncio.wait_for(task, 2)
        finally:
            await close_writer(writer)
    asyncio.run(run())
