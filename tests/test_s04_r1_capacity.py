"""Bounded R1 capacity proof on the managed isolated PostgreSQL slot."""

import asyncio
import json
from collections import Counter
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from uuid import uuid4

import anyio
import pytest
from sqlalchemy import text

from backend.app.model_registry import capacity as cap
from backend.app.model_registry.runtime_migration import ACTIVE_SCHEMA
from test_identity_postgres import pytestmark, target  # noqa: F401


@asynccontextmanager
async def rig(settings, *, workers=3, queue_type=cap.CapacityQueue):
    async with AsyncExitStack() as stack:
        async def make_engine():
            engine = settings.engine(pool_size=2)
            stack.push_async_callback(engine.dispose)
            return engine

        primary = await make_engine()
        async with primary.begin() as db:
            for sql in ACTIVE_SCHEMA:
                await db.execute(text(sql))
            await db.execute(text('CREATE TABLE fixture_cap (resource text PRIMARY KEY, concurrency int NOT NULL)'))
            await db.execute(text("INSERT INTO fixture_cap VALUES ('A',1),('B',1),('C',1),('shared',1)"))

        async def caps(db, keys):
            rows = await db.execute(text('SELECT resource,concurrency FROM fixture_cap '
                'WHERE resource=ANY(CAST(:keys AS text[]))'), {'keys': sorted(keys)})
            return {key: limit for key, limit in rows}

        queues = [queue_type(primary if n == 0 else await make_engine(), await make_engine(), caps) for n in range(workers)]
        for queue in queues:
            await stack.enter_async_context(queue.started())
        yield primary, queues


async def acquire(queue, *resources, ms=1400, execute_ms=3000):
    return await queue.acquire(resources, actor=uuid4(), queue_deadline=anyio.current_time() + ms / 1000,
                               execute_ms=execute_ms)


async def count(db, resources=()):
    async with db.connect() as conn:
        return await conn.scalar(text('SELECT count(*) FROM model_capacity_ticket '
            'WHERE cardinality(CAST(:keys AS text[]))=0 OR resources && CAST(:keys AS text[])'), {'keys': list(resources)})


async def until(check):
    with anyio.fail_after(2):
        while not await check():
            await anyio.sleep(.01)


def test_uncapped_without_database():
    async def run():
        # No engine, no listener, no dispatcher, no read_caps callback exists.
        queue = cap.CapacityQueue(None, None, None)
        assert await acquire(queue) is None

    anyio.run(run)


def test_pressure_coalesces_claims_and_all_disjoint_progresses(target):
    timings = []
    registrations = []

    class Measured(cap.CapacityQueue):
        async def _claim_batch(self, pending):
            started = anyio.current_time()
            try:
                return await super()._claim_batch(pending)
            finally:
                timings.append(anyio.current_time() - started)

        async def _register(self, *args):
            started = anyio.current_time()
            try:
                await super()._register(*args)
            finally:
                registrations.append(anyio.current_time() - started)

    def ms(seconds):
        return round(seconds * 1000, 2)

    def stats(secs):
        seq = sorted(secs)
        return {key: ms(seq[int((len(seq) - 1) * fraction)]) for key, fraction in [('p50', .5), ('p95', .95), ('max', 1)]}

    async def run():
        async with rig(target[0], queue_type=Measured) as (db, queues):
            for backlog, reference in ((8, 180), (24, 385)):
                lead = queues[0]
                solo, overlap, disjoint = [], [], []
                for _ in range(12):
                    started = anyio.current_time()
                    lease = await acquire(lead, 'C')
                    assert await lead.release_known(lease)
                    solo.append(anyio.current_time() - started)
                outcomes = Counter()
                hold = await acquire(lead, 'A', 'shared', execute_ms=10000)
                timings.clear()
                registrations.clear()
                ready = anyio.Event()

                async def job(index, separate):
                    queue = queues[index % 3]
                    started = anyio.current_time()
                    try:
                        keys = ('C',) if separate else ('B' if index % 2 else 'A', 'shared')
                        lease = await acquire(queue, *keys, ms=2400 if separate else 1400, execute_ms=10000)
                        if separate:
                            disjoint.append(anyio.current_time() - started)
                            if len(disjoint) == 4:
                                ready.set()
                        else:
                            overlap.append(anyio.current_time() - started)
                            outcomes['claimed'] += 1
                        await anyio.sleep(.035 if separate else .180)
                        assert await queue.release_known(lease)
                    except cap.CapacityError as err:
                        assert not separate and err.code is cap.Failure.QUEUE_TIMEOUT
                        overlap.append(anyio.current_time() - started)
                        outcomes[err.code.value] += 1

                async with anyio.create_task_group() as group:
                    for n in range(backlog):
                        group.start_soon(job, n, False)
                    await anyio.sleep(.05)
                    for n in range(4):
                        group.start_soon(job, n, True)
                    with anyio.fail_after(.95):
                        await ready.wait()
                    assert await lead.release_known(hold)
                assert outcomes['claimed'] > 0
                assert len(timings) < reference // 2
                assert max(overlap) < 1.65
                print(json.dumps({'overlapping': backlog, 'disjoint_before_release': len(disjoint), 'outcomes': outcomes,
                    'units': 'ms', 'solo': stats(solo), 'registration': stats(registrations),
                    'claim_transactions': len(timings), 'claim_transaction': stats(timings),
                    'disjoint_total_wait': stats(disjoint), 'overlap_total_wait': stats(overlap)}), flush=True)

    anyio.run(run)


def test_known_release_does_not_wait_for_registration_arbitration(target):
    async def run():
        async with rig(target[0], workers=1) as (engine, (queue,)):
            lease = await acquire(queue, 'C')
            async with engine.begin() as writer:
                await cap.fence_transaction(writer)
                assert await queue.release_known(lease)
                assert not await queue.release_known(lease)
            assert await count(engine) == 0

    anyio.run(run)


def test_known_release_recovers_once_after_a_transient_timeout(target, monkeypatch):
    async def run():
        async with rig(target[0], workers=2) as (engine, (owner, peer)):
            held = await acquire(owner, 'A', execute_ms=3000)
            waiting = asyncio.create_task(acquire(peer, 'A', ms=1800))
            release = owner._release
            attempts = []

            async def delay_once(ticket):
                attempts.append(ticket)
                if len(attempts) == 1:
                    await asyncio.sleep(cap._TX_SECONDS * 2)
                return await release(ticket)

            monkeypatch.setattr(owner, '_release', delay_once)
            try:
                assert await owner.release_known(held)
                assert attempts == [held.ticket, held.ticket]
                await peer.release_known(await waiting)
                assert await count(engine) == 0
            finally:
                if not waiting.done():
                    waiting.cancel()
                    with suppress(asyncio.CancelledError):
                        await waiting

    anyio.run(run)


def test_aging_suppresses_overlap_without_transitively_blocking_disjoint(target):
    async def run():
        async with rig(target[0]) as (db, (worker, peer, third)):
            first = await acquire(worker, 'A', 'shared', execute_ms=10000)
            older = asyncio.create_task(acquire(peer, 'B', 'shared', ms=3000))

            async def waiting_for_b():
                return await count(db, ('B',)) == 1

            await until(waiting_for_b)
            await anyio.sleep(.65)  # age older while A continues to occupy shared
            middle = asyncio.create_task(acquire(third, 'B', 'C', ms=2600))

            async def waiting_for_c():
                return await count(db, ('C',)) == 1

            await until(waiting_for_c)
            independent = await acquire(worker, 'C', ms=500)
            assert not middle.done() and not older.done()
            assert await worker.release_known(independent)
            assert await worker.release_known(first)
            older_lease = await older
            assert not middle.done()
            assert await peer.release_known(older_lease)
            middle_lease = await middle
            assert await third.release_known(middle_lease)

    anyio.run(run)


def test_finite_expiry_missed_notification_and_current_lease(target, monkeypatch):
    async def test_no_notification(self):
        await asyncio.Future()

    monkeypatch.setattr(cap.CapacityQueue, '_listen', test_no_notification)

    async def run():
        async with rig(target[0], workers=2) as (engine, (worker, peer)):
            vanished = await acquire(worker, 'A', 'shared', execute_ms=120)
            async with engine.begin() as db:
                assert await cap.live_lease(db, vanished)
            waiting = asyncio.create_task(acquire(peer, 'B', 'shared', ms=2000))
            await anyio.sleep(.2)
            assert not waiting.done()  # local work expired, uncertainty grace remains
            async with engine.begin() as db:
                assert not await cap.live_lease(db, vanished)
            replacement = await waiting
            assert not await worker.release_known(vanished)
            async with engine.begin() as db:
                assert await cap.live_lease(db, replacement)
            assert await peer.release_known(replacement)

    anyio.run(run)


def test_caps_edit_drains_and_wakes_across_connections(target):
    async def run():
        async with rig(target[0], workers=2) as (engine, (worker, peer)):
            async def change(limit):
                async with engine.begin() as db:
                    await cap.fence_transaction(db)
                    await db.execute(text("UPDATE fixture_cap SET concurrency=:cap WHERE resource='C'"), {'cap': limit})
                    await cap.notify_change(db)

            one = await acquire(worker, 'C', execute_ms=4000)
            two = asyncio.create_task(acquire(peer, 'C', ms=2500, execute_ms=4000))

            async def two_tickets():
                return await count(engine, ('C',)) == 2

            await until(two_tickets)
            assert not two.done()
            await change(2)
            lease = await two
            await change(1)
            three = asyncio.create_task(acquire(worker, 'C', ms=2500))

            async def three_tickets():
                return await count(engine, ('C',)) == 3

            await until(three_tickets)
            assert not three.done()
            assert await worker.release_known(one)
            await anyio.sleep(.07)
            assert not three.done()
            assert await peer.release_known(lease)
            assert await worker.release_known(await three)

    anyio.run(run)


def test_unacknowledged_registration_and_claim_cannot_admit(target):
    class LostAck(cap.CapacityQueue):
        fail_stage = 'register'

        async def _register(self, *args):
            await super()._register(*args)
            if self.fail_stage == 'register':
                raise cap.PostgresConnectionError('fixture commit acknowledgement lost')

        async def _claim_batch(self, pending):
            result = await super()._claim_batch(pending)
            if self.fail_stage == 'claim' and any(isinstance(v, cap.Lease) for v in result.values()):
                raise cap.PostgresConnectionError('fixture commit acknowledgement lost')
            return result

    async def run():
        async with rig(target[0], workers=2, queue_type=LostAck) as (engine, (worker, peer)):
            peer.fail_stage = None
            with pytest.raises(cap.CapacityError, match=cap.Failure.UNAVAILABLE):
                await acquire(worker, 'C')
            worker.fail_stage = 'claim'
            with pytest.raises(cap.CapacityError, match=cap.Failure.QUEUE_TIMEOUT):
                await acquire(worker, 'C', ms=250, execute_ms=2500)
            # Unacknowledged receives never become handoffs, and cancellation
            # cleanup (or expiry on failure) permits a later independent owner.
            assert await peer.release_known(await acquire(peer, 'C', ms=1000))

    anyio.run(run)


def test_queue_deadline_includes_database_lock_wait_and_queued_cancel(target):
    async def run():
        async with rig(target[0], workers=2) as (engine, (worker, peer)):
            async with engine.begin() as db:
                await cap.fence_transaction(db)
                start = anyio.current_time()
                with pytest.raises(cap.CapacityError, match=cap.Failure.QUEUE_TIMEOUT):
                    await acquire(peer, 'C', ms=80)
                assert anyio.current_time() - start < .24
            one = await acquire(worker, 'C')
            two = asyncio.create_task(acquire(peer, 'C', ms=1000))

            async def two_tickets():
                return await count(engine, ('C',)) == 2

            async def one_ticket():
                return await count(engine, ('C',)) == 1

            await until(two_tickets)
            two.cancel()
            with pytest.raises(asyncio.CancelledError):
                await two
            await until(one_ticket)
            assert await worker.release_known(one)

    anyio.run(run)


def test_real_worker_loss_allows_other_worker_and_finite_continuation(target):
    import sys
    from uuid import UUID

    async def run():
        async with rig(target[0], workers=1) as (engine, (survivor,)):
            process = await asyncio.create_subprocess_exec(sys.executable, '-m', 'research.s04_r1_capacity', '--worker',
                                                           stdout=asyncio.subprocess.PIPE)
            try:
                stdout, _ = await asyncio.wait_for(process.communicate(), 4)
                assert process.returncode == 38
                vanished = UUID(stdout.strip().decode())
                async with engine.begin() as db:
                    assert await db.scalar(text('SELECT worker FROM model_capacity_ticket WHERE id=:id'), {'id': vanished})
                blocked = asyncio.create_task(acquire(survivor, 'shared', ms=2400))
                independent = await acquire(survivor, 'C', ms=500)
                assert not blocked.done()
                assert await survivor.release_known(independent)
                assert await survivor.release_known(await blocked)
                assert await count(engine) == 0
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()

    anyio.run(run)


def test_local_caller_and_global_queue_bounds(target, monkeypatch):
    monkeypatch.setattr(cap, '_MAX_LOCAL', 1)
    monkeypatch.setattr(cap, '_MAX_QUEUE', 2)
    monkeypatch.setattr(cap, '_MAX_ACTOR_QUEUE', 1)

    async def run():
        async with rig(target[0]) as (engine, (owner, second, third)):
            actor, other = uuid4(), uuid4()

            async def submit(queue, principal):
                return await queue.acquire(('C',), actor=principal, queue_deadline=anyio.current_time() + 2.5,
                                           execute_ms=3000)

            hold = await acquire(owner, 'C', execute_ms=8000)
            first = asyncio.create_task(submit(owner, actor))

            async def one_waiter():
                return await count(engine, ('C',)) == 2

            await until(one_waiter)
            with pytest.raises(cap.CapacityError, match=cap.Failure.OVERLOADED):
                await submit(owner, other)  # worker local
            with pytest.raises(cap.CapacityError, match=cap.Failure.OVERLOADED):
                await submit(second, actor)  # caller across workers
            waiting = asyncio.create_task(submit(second, other))

            async def two_waiters():
                return await count(engine, ('C',)) == 3

            await until(two_waiters)
            with pytest.raises(cap.CapacityError, match=cap.Failure.OVERLOADED):
                await submit(third, uuid4())  # durable global queue bound, not execution cap
            separate = await acquire(third)  # named queue bounds don't constrain an uncapped call
            assert separate is None
            assert await owner.release_known(hold)
            assert await owner.release_known(await first)
            assert await second.release_known(await waiting)

    anyio.run(run)


def test_aged_overlap_gets_a_turn_during_repeated_borrowers(target):
    async def run():
        async with rig(target[0]) as (engine, (holder, older, younger)):
            hold = await acquire(holder, 'A', 'shared', execute_ms=8000)
            aged = asyncio.create_task(acquire(older, 'B', 'shared', ms=2900))

            async def old_waiting():
                return await count(engine, ('B',)) == 1

            await until(old_waiting)
            for _ in range(3):
                quick = await acquire(younger, 'B', ms=400)
                assert await younger.release_known(quick)
            await anyio.sleep(.62)
            repeated = [asyncio.create_task(acquire(younger, 'B', ms=2000)) for _ in range(5)]
            await anyio.sleep(.09)
            assert not any(job.done() for job in repeated)
            independent = await acquire(holder, 'C', ms=400)
            assert await holder.release_known(independent)
            assert await holder.release_known(hold)
            lease = await aged
            assert not any(job.done() for job in repeated)
            assert await older.release_known(lease)
            for job in repeated:
                assert await younger.release_known(await job)

    anyio.run(run)


def test_active_process_competition_and_cross_process_release(target):
    import sys

    async def run():
        async with rig(target[0], workers=1) as (engine, (local,)):
            process = await asyncio.create_subprocess_exec(sys.executable, '-m', 'research.s04_r1_capacity',
                '--worker', '--hold', stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
            try:
                assert await asyncio.wait_for(process.stdout.readline(), 4)
                other = asyncio.create_task(acquire(local, 'B', 'shared', ms=2500))

                async def competing():
                    return await count(engine, ('shared',)) == 2

                await until(competing)
                free = await acquire(local, 'C', ms=500)
                assert process.returncode is None and not other.done()
                assert await local.release_known(free)
                process.stdin.write(b'release\n')
                await process.stdin.drain()
                assert await asyncio.wait_for(process.wait(), 2) == 0
                assert await local.release_known(await other)
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()

    anyio.run(run)
