"""R0 experiment outcomes: isolated PostgreSQL, no provider sends or production tables."""

import asyncio
import sys

import anyio
from sqlalchemy import text

from research.s04_r0.coordination import Coordination
from test_identity_postgres import pytestmark, target  # noqa: F401


def test_atomic_claim_cross_process_loss_and_disjoint_wait(target):
    async def run():
        proof = Coordination()
        peer = Coordination()
        try:
            await proof.setup()
            first = await proof.register('endpoint:A', 'pool:shared', 'pool:shared')
            process = await asyncio.create_subprocess_exec(sys.executable, '-m', 'research.s04_r0.coordination',
                '--worker', str(first), stdout=asyncio.subprocess.PIPE)
            stdout, _ = await asyncio.wait_for(process.communicate(), 5)
            assert (process.returncode, stdout.strip()) == (38, b'claimed')
            waiting = await peer.register('endpoint:B', 'pool:shared')
            assert await peer.try_claim(waiting, 1000) == 'waiting'
            # Waiting for the shared pool doesn't grab endpoint:B. No head-of-line block at an independent endpoint.
            isolated = await proof.register('endpoint:C')
            assert await proof.wait(isolated) == 'claimed'
            assert await proof.finish(isolated)
            assert await peer.wait(waiting) == 'claimed'  # same await continues across worker loss
            assert not await proof.accept_result(first)
            assert not await proof.finish(first)  # a late result cannot free the replacement
            assert await peer.accept_result(waiting)
            assert await peer.finish(waiting)
            async with proof.engine.connect() as db:
                rows = (await db.execute(text('SELECT state FROM r0_ticket ORDER BY id'))).scalars().all()
                assert rows == ['unknown-expired', 'closed', 'closed']
        finally:
            await peer.engine.dispose()
            await proof.engine.dispose()
    anyio.run(run)


def test_wait_priority_queue_timeout_cancel_and_limit_decrease(target):
    async def run():
        proof = Coordination()
        peer = Coordination()
        try:
            await proof.setup()
            active = await proof.register('endpoint:A', 'pool:shared')
            assert await proof.wait(active, lease_ms=10000) == 'claimed'
            older = await peer.register('endpoint:A', 'pool:shared', queue_ms=10000)
            younger = await proof.register('endpoint:A', 'pool:shared', queue_ms=10000)
            expiring = await peer.register('endpoint:A', queue_ms=110)
            assert await peer.wait(expiring) == 'queue-timeout'
            cancelled = await proof.register('endpoint:A')
            with anyio.move_on_after(0.09) as stop:
                await proof.wait(cancelled)
            assert stop.cancelled_caught
            assert await proof.wait(cancelled) == 'cancelled'
            assert await proof.finish(active)
            assert await proof.try_claim(younger, 1000) == 'waiting'
            assert await peer.wait(older) == 'claimed'
            assert await peer.finish(older)
            assert await proof.wait(younger) == 'claimed'
            assert await proof.finish(younger)
            async with proof.engine.begin() as db:
                await proof.fence(db)
                await db.execute(text("UPDATE r0_resource SET cap=2 WHERE name='endpoint:A'"))
            first, second = [await proof.register('endpoint:A') for _ in range(2)]
            results = await asyncio.gather(proof.try_claim(first, 10000), peer.try_claim(second, 10000))
            if results[1] == 'waiting':
                results[1] = await peer.wait(second, lease_ms=10000)
            assert results == ['claimed', 'claimed']
            async with proof.engine.begin() as db:
                await proof.fence(db)
                await db.execute(text("UPDATE r0_resource SET cap=1 WHERE name='endpoint:A'"))
            third = await proof.register('endpoint:A')
            assert await proof.try_claim(third, 1000) == 'waiting'
            assert await proof.finish(first)
            assert await proof.try_claim(third, 1000) == 'waiting'
            assert await peer.finish(second)
            assert await proof.wait(third) == 'claimed'
            assert await proof.finish(third)
        finally:
            await peer.engine.dispose()
            await proof.engine.dispose()
    anyio.run(run)


def test_preview_predecessor_019_to_020_keeps_existing_rows(target, tmp_path):
    """Rehearse only the already-packaged baseline migration with synthetic rows."""
    from alembic import command
    from sqlalchemy.exc import IntegrityError
    import pytest

    from backend.app import migrate
    from backend.app.schema import schema_head
    from test_s04_r1_migration import predecessor_config

    async def run():
        settings = target[0]
        engine = settings.engine(migration=True)
        config = predecessor_config(tmp_path / 'predecessor')
        objects = ('identity_account', 'model_endpoint', 'model_endpoint_revision', 'model_endpoint_credential',
                   'model_egress_approval', 'model_gateway_operation', 'model_gateway_reservation')
        keys = ("'00000000-0000-4000-8000-000000000001'", "'00000000-0000-4000-8000-000000000002'",
                "'00000000-0000-4000-8000-000000000003'", "'00000000-0000-4000-8000-000000000004'")
        actor, endpoint, operation, attempt = keys

        def baseline(db):
            config.attributes['connection'] = db
            try:
                command.upgrade(config, 's045d_activation_evidence')
            finally:
                config.attributes.pop('connection', None)

        async def snapshot(db):
            return [await db.scalar(text(f'SELECT jsonb_agg(to_jsonb(row) ORDER BY to_jsonb(row)) FROM {obj} AS row'))
                    for obj in objects]

        try:
            async with engine.begin() as db:
                await db.run_sync(baseline)
                for sql in (
                    f"INSERT INTO identity_account (id,login,platform_role) VALUES ({actor},'r0-admin','admin')",
                    f"INSERT INTO model_endpoint (id,version) VALUES ({endpoint},1)",
                    f"INSERT INTO model_endpoint_credential VALUES ({endpoint},1,'current',1,{actor},decode(repeat('00',12),'hex'),decode(repeat('11',20),'hex'))",
                    f"""INSERT INTO model_endpoint_revision (endpoint_id,version,actor_id,concurrency_cap,credential_version,credential_action,config)
                         VALUES ({endpoint},1,{actor},2,1,'replace','{{"name":"Synthetic only"}}')""",
                    f"""INSERT INTO model_egress_approval (endpoint_id,endpoint_version,base_url,trust,auth,forwarding,networks)
                         VALUES ({endpoint},1,'http://fixture.invalid','local','bearer','local-only',ARRAY['192.0.2.0/24']::cidr[])""",
                    f"""INSERT INTO model_gateway_operation (id,actor_id,pin,approval,probe,expires_at,attempt_id,sender_id,authorized_at)
                         VALUES ({operation},{actor},'{{}}','{{}}','basic',clock_timestamp(),{attempt},{actor},clock_timestamp())""",
                    f"INSERT INTO model_gateway_reservation VALUES ({attempt},'endpoint',{endpoint}),({attempt},'global',{actor})",
                ):
                    await db.execute(text(sql))
                before = await snapshot(db)
                assert all(before)
                assert await db.scalar(text('SELECT version_num FROM alembic_version')) == 's045d_activation_evidence'
            await migrate.upgrade(settings, config)
            async with engine.connect() as db:
                assert await db.scalar(text('SELECT version_num FROM alembic_version')) == schema_head(config) == 's045d_resource_capacity'
                assert await snapshot(db) == before
            with pytest.raises(IntegrityError, match='gateway_reservation_current_scope'):
                async with engine.begin() as db:
                    await db.execute(text(f"INSERT INTO model_gateway_reservation VALUES ({attempt},'global',{endpoint})"))
        finally:
            await engine.dispose()
    anyio.run(run)


def test_admission_pressure_and_wait_budget(target):
    """Finite readout on isolated PG, not a production throughput SLO."""
    import json
    import time
    from collections import Counter

    def ms(seconds):
        return round(seconds * 1000, 2)

    def stats(secs):
        seq = sorted(secs)
        return {key: ms(seq[int((len(seq) - 1) * fraction)]) for key, fraction in [('p50', .5), ('p95', .95), ('max', 1)]}

    async def workload():
        class Measured(Coordination):
            async def try_claim(self, ticket, lease_ms):
                t = time.monotonic()
                try:
                    return await super().try_claim(ticket, lease_ms)
                finally:
                    timings.append(time.monotonic() - t)

        for backlog in (8, 24):
            timings, registration, waiting, independent = [], [], [], []
            outcomes = Counter()
            actors = [Measured() for _ in range(3)]
            try:
                owner = actors[0]
                if backlog == 8:
                    await owner.setup()
                for _ in range(12):
                    started = time.monotonic()
                    ticket = await owner.register('endpoint:C')
                    assert await owner.try_claim(ticket, 3000) == 'claimed'
                    assert await owner.finish(ticket)
                    independent.append(time.monotonic() - started)
                solo = stats(independent)
                independent.clear()
                if backlog:
                    fake_ms = 180
                    hold = await owner.register('endpoint:A', 'pool:shared')
                    assert await owner.try_claim(hold, 10000) == 'claimed'
                    timings.clear()
                    async def ticket_job(index, disjoint):
                        actor = actors[index % 3]
                        started = time.monotonic()
                        scopes = ('endpoint:C',) if disjoint else (('endpoint:A' if index % 2 else 'endpoint:B'), 'pool:shared')
                        ticket = await actor.register(*scopes, queue_ms=2400 if disjoint else 1400)
                        queued = time.monotonic()
                        registration.append(queued - started)
                        outcome = await actor.wait(ticket, lease_ms=10000)
                        elapsed = time.monotonic() - queued
                        if disjoint:
                            assert outcome == 'claimed'
                            independent.append(elapsed)
                        else:
                            waiting.append(elapsed)
                            outcomes[outcome] += 1
                        if outcome == 'claimed':
                            await anyio.sleep(.035 if disjoint else fake_ms / 1000)
                            assert await actor.finish(ticket)
                    async with anyio.create_task_group() as group:
                        for n in range(backlog):
                            group.start_soon(ticket_job, n, False)
                        await anyio.sleep(.05)
                        for n in range(4):
                            group.start_soon(ticket_job, n, True)
                        with anyio.move_on_after(.95):
                            while len(independent) < 4:
                                await anyio.sleep(.01)
                        during_hold = len(independent)
                        assert await owner.finish(hold)
                assert outcomes['claimed'] > 0 and outcomes['queue-timeout'] > 0
                assert max(waiting) < 1.9  # bounded queue plus measured scheduling/DB observation lag
                print(json.dumps({'overlapping': backlog, 'independent': len(independent), 'independent_before_release': during_hold, 'overlap_outcomes': outcomes,
                    'units': 'ms', 'solo_register_claim_finish': solo, 'concurrent_registration': stats(registration),
                    'claim_transactions': len(timings), 'claim_transaction': stats(timings), 'disjoint_wait': stats(independent),
                    'overlap_wait': stats(waiting)}), flush=True)
            finally:
                for actor in actors:
                    await actor.engine.dispose()
    anyio.run(workload)
