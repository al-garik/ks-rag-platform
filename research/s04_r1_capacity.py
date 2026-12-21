"""Run the R1 capacity candidate on the single managed isolated test slot."""

import argparse
import os
import sys
from uuid import uuid4

import anyio
from sqlalchemy import text

from backend.app.model_registry.capacity import CapacityQueue
from backend.app.postgres import load_managed_postgres
from scripts import dev


async def worker(*, hold):
    if os.environ.get('KS_RAG_RUN_S012') != '1' or os.environ.get('RAG_TEST_MODE') != '1':
        raise RuntimeError('requires an isolated managed test profile')
    settings = load_managed_postgres()
    writer, listener = settings.engine(pool_size=1), settings.engine(pool_size=1)

    async def caps(db, keys):
        rows = await db.execute(text('SELECT resource,concurrency FROM fixture_cap '
            'WHERE resource=ANY(CAST(:keys AS text[]))'), {'keys': sorted(keys)})
        return {key: limit for key, limit in rows}

    queue = CapacityQueue(writer, listener, caps)
    async with queue.started():
        lease = await queue.acquire(('A', 'shared'), actor=uuid4(),
                                    queue_deadline=anyio.current_time() + 2, execute_ms=6000 if hold else 300)
        print(lease.ticket, flush=True)  # disposable fixture ID only
        if not hold:
            os._exit(38)  # Simulate worker loss after acknowledged admission without cleanup.
        with anyio.fail_after(5):
            if await anyio.to_thread.run_sync(sys.stdin.readline, abandon_on_cancel=True) != 'release\n':
                raise RuntimeError('fixture release signal missing')
            if not await queue.release_known(lease):
                raise RuntimeError('fixture lease not released')
    await writer.dispose()
    await listener.dispose()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--hold', action='store_true')
    parser.add_argument('--faults-only', action='store_true')
    parser.add_argument('--migration-only', action='store_true')
    args = parser.parse_args()
    if args.worker:
        async def run_worker():
            await worker(hold=args.hold)

        anyio.run(run_worker)
    else:
        options = ['-k', 'not pressure_coalesces'] if args.faults_only else []
        tests = 'tests/test_s04_r1_migration.py' if args.migration_only else 'tests/test_s04_r1_capacity.py'
        with dev.lifecycle_lock() as lock:
            dev.run_test_slot([sys.executable, '-m', 'pytest', '-qs', tests, *options],
                              browser=False, lock_fd=lock, postgres_acceptance=True)
