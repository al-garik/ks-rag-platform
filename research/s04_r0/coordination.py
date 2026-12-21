"""Disposable PostgreSQL experiment, not the R1 dispatcher or a product migration."""

import argparse
import os
import sys

import anyio
from sqlalchemy import text

from backend.app.postgres import load_managed_postgres, transaction
from scripts import dev


class Coordination:
    def __init__(self):
        if os.environ.get('KS_RAG_RUN_S012') != '1' or os.environ.get('RAG_TEST_MODE') != '1':
            raise RuntimeError('requires an isolated managed test profile')
        self.engine = load_managed_postgres().engine()
        self.changed = anyio.Event()

    async def setup(self):
        async with self.engine.begin() as db:
            for sql in (
                'CREATE TABLE r0_resource (name text PRIMARY KEY, cap integer NOT NULL CHECK (cap > 0))',
                "INSERT INTO r0_resource VALUES ('endpoint:A', 1), ('pool:shared', 1), ('endpoint:B', 1), ('endpoint:C', 1)",
                '''CREATE TABLE r0_ticket (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                   scopes text[] NOT NULL, queued_until timestamptz NOT NULL,
                   state text NOT NULL DEFAULT 'queued', leased_until timestamptz)''',
            ):
                await db.execute(text(sql))

    async def register(self, *scopes, queue_ms=2000):
        async with transaction(self.engine) as db:
            await self.fence(db)
            assert await db.scalar(text('SELECT count(*) FROM r0_resource WHERE name=ANY(CAST(:scopes AS text[]))'),
                                   {'scopes': sorted(set(scopes))}) == len(set(scopes))
            return await db.scalar(text('''INSERT INTO r0_ticket (scopes, queued_until)
                VALUES (:scopes, clock_timestamp() + :ms * interval '1 ms') RETURNING id'''),
                {'scopes': sorted(set(scopes)), 'ms': queue_ms})

    @staticmethod
    async def fence(db):
        # Short arbitration lock, not an installation-wide inference limit.
        await db.execute(text("SET LOCAL lock_timeout='500ms'"))
        await db.execute(text('SELECT pg_advisory_xact_lock(404042)'))

    async def try_claim(self, ticket, lease_ms):
        async with transaction(self.engine) as db:
            await self.fence(db)
            now = await db.scalar(text('SELECT clock_timestamp()'))
            await db.execute(text('''UPDATE r0_ticket SET state='unknown-expired'
                WHERE state='leased' AND leased_until<=:now'''), {'now': now})
            await db.execute(text('''UPDATE r0_ticket SET state='queue-timeout'
                WHERE state='queued' AND queued_until<=:now'''), {'now': now})
            state = await db.scalar(text('SELECT state FROM r0_ticket WHERE id=:id'), {'id': ticket})
            if state != 'queued':
                return state
            rows = (await db.execute(text('''SELECT id, scopes, queued_until FROM r0_ticket
                WHERE state='queued' AND id<=:id ORDER BY id'''), {'id': ticket})).all()
            free = {name: remaining for name, remaining in (await db.execute(text('''SELECT r.name, r.cap -
                (SELECT count(*) FROM r0_ticket t WHERE t.state='leased' AND r.name=ANY(t.scopes))
                FROM r0_resource r'''))).all()}
            ours = set(rows[-1].scopes)
            for older in rows[:-1]:
                if ours.intersection(older.scopes) and (all(free[s] > 0 for s in older.scopes) or
                        (older.queued_until - now).total_seconds() <= 0.6):
                    return 'waiting'
            if any(free[s] <= 0 for s in ours):
                return 'waiting'
            await db.execute(text('''UPDATE r0_ticket SET state='leased', leased_until=CAST(:now AS timestamptz) + :ms * interval '1 ms'
                WHERE id=:id'''), {'now': now, 'ms': lease_ms, 'id': ticket})
            return 'claimed'

    async def wait(self, ticket, *, lease_ms=1000):
        try:
            while True:
                state = await self.try_claim(ticket, lease_ms)
                if state != 'waiting':
                    return state
                # In-process signal accelerates release, while bounded polling covers process loss/missed wakeups.
                with anyio.move_on_after(0.04):
                    await self.changed.wait()
        except anyio.get_cancelled_exc_class():
            with anyio.move_on_after(0.3, shield=True):
                await self.finish(ticket, 'cancelled')
            raise

    async def finish(self, ticket, state='closed'):
        async with transaction(self.engine) as db:
            await self.fence(db)
            result = await db.execute(text('''UPDATE r0_ticket SET state=:state WHERE id=:id AND
                (state='queued' OR (state='leased' AND leased_until>clock_timestamp()))'''), {'id': ticket, 'state': state})
        self.changed.set()
        self.changed = anyio.Event()
        return result.rowcount == 1

    async def accept_result(self, ticket):
        async with transaction(self.engine) as db:
            return await db.scalar(text('''SELECT state='leased' AND leased_until>clock_timestamp()
                FROM r0_ticket WHERE id=:id'''), {'id': ticket})


async def worker(ticket):
    proof = Coordination()
    try:
        assert await proof.wait(ticket, lease_ms=700) == 'claimed'
        print('claimed', flush=True)
        os._exit(38)  # Deliberately skip user cleanup after the isolated, committed claim.
    finally:
        await proof.engine.dispose()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--managed', action='store_true')
    g.add_argument('--worker', type=int)
    args = p.parse_args()
    if args.managed:
        with dev.lifecycle_lock() as lock:
            dev.run_test_slot([sys.executable, '-m', 'pytest', '-qs', 'tests/test_s04_r0_coordination.py'],
                              browser=False, lock_fd=lock, postgres_acceptance=True)
    else:
        anyio.run(worker, args.worker)
