"""Bounded PostgreSQL admission. No provider, credential, or send-authority code.

The gateway owns the policy and operation lifetime. Only constrained calls
enter this queue; it stores active tickets/leases, not operation history.
"""

import asyncio
import random
from collections.abc import Awaitable, Callable, Mapping
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from uuid import UUID, uuid4

import anyio
import asyncpg
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from ..postgres import PostgresConnectionError, transaction


# Shared with capacity configuration writers; take after authority fences.
_ARBITRATION_KEY = 7318409221
_CHANNEL = 'model_capacity_change'
_MAX_QUEUE = 256
_MAX_ACTOR_QUEUE = 16
_MAX_LOCAL = 64
_TX_SECONDS = 0.35
_RECOVERY_MS = 750
_DB_ERRORS = (TimeoutError, SQLAlchemyError, PostgresConnectionError)
_LISTEN_ERRORS = (*_DB_ERRORS, OSError, asyncpg.PostgresError, asyncpg.InterfaceError)

# Staged schema for isolated proof. Place in the R1 migration with the cutover
# (adding an Alembic head now would make the reloading preview unready).
class Failure(StrEnum):
    OVERLOADED = 'model-queue-overloaded'
    QUEUE_TIMEOUT = 'model-queue-expired'
    UNAVAILABLE = 'model-capacity-unavailable'


class CapacityError(Exception):
    def __init__(self, code: Failure):
        self.code = code
        super().__init__(code.value)


@dataclass(frozen=True, slots=True)
class Lease:
    ticket: UUID
    worker: UUID
    deadline: float  # monotonic bound sampled before reading the authoritative DB clock


@dataclass(slots=True)
class _Waiter:
    deadline: float
    execute_ms: int
    ready: anyio.Event
    retry_until: float | None = None
    lease: Lease | None = None
    failed: Failure | None = None


ReadCaps = Callable[[AsyncConnection, frozenset[str]], Awaitable[Mapping[str, int]]]


async def fence_transaction(db):
    await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': _ARBITRATION_KEY})


async def active_physical_lease(db, endpoints=(), pools=()):
    """Registry changes consult only active endpoint/pool leases, not history."""
    # The caller already holds identity/installation authority. Order movement
    # of a physical assignment against claims as well as dispatch fences.
    await fence_transaction(db)
    resources = [*(f'endpoint:{key}' for key in endpoints), *(f'pool:{key}' for key in pools if key is not None)]
    return await db.scalar(text('''SELECT EXISTS(SELECT 1 FROM model_capacity_ticket
        WHERE dispatch_until IS NOT NULL AND release_until > statement_timestamp()
          AND resources && CAST(:resources AS text[]))'''), {'resources': resources})


async def notify_change(db):
    """Commit-ordered hint, including for configuration writers. Not durable state."""
    await db.execute(text('SELECT pg_notify(:channel, \'\')'), {'channel': _CHANNEL})


async def live_lease(db, lease: Lease) -> bool:
    """Caller holds its current authority fences, then the arbitration fence."""
    return await db.scalar(text('''SELECT EXISTS (SELECT 1 FROM model_capacity_ticket
        WHERE id=:id AND worker=:worker AND dispatch_until > clock_timestamp())'''),
        {'id': lease.ticket, 'worker': lease.worker})


async def spend_rate(db, lease: Lease, resource: str) -> bool:
    """Spend the reserved rate opportunity in the committed first-write fence."""
    spent = await db.scalar(text('''UPDATE model_capacity_ticket
        SET rate_committed_at=clock_timestamp()
        WHERE id=:id AND worker=:worker AND rate_committed_at IS NULL
          AND dispatch_until > clock_timestamp() AND :resource=ANY(resources)
        RETURNING rate_committed_at'''), {'id': lease.ticket, 'worker': lease.worker, 'resource': resource})
    if spent is None:
        return False
    await db.execute(text('''INSERT INTO model_capacity_rate(resource,admitted_at) VALUES (:resource,:spent)
        ON CONFLICT (resource) DO UPDATE SET admitted_at=excluded.admitted_at'''),
        {'resource': resource, 'spent': spent})
    return True


def scope_keys(endpoint: UUID, model: UUID | None, pools: tuple[UUID, ...]) -> frozenset[str]:
    """Stable registry identities, independent of provider protocol or aliases."""
    return frozenset((f'endpoint:{endpoint}', f'rate:{endpoint}', *(f'pool:{pool}' for pool in pools),
                      *((f'model:{model}',) if model is not None else ())))


async def configured_caps(db: AsyncConnection, keys: frozenset[str]) -> Mapping[str, int]:
    """Read current caps directly from stable registry resources, not a second registry.

    Disabled pools and unknown resources return no cap for arbitration, which
    cannot claim a ticket that includes them. At operation resolution, current
    policy must independently reject an unavailable assigned pool.
    """
    scopes: dict[str, list[UUID]] = {'endpoint': [], 'model': [], 'pool': [], 'rate': []}
    for key in keys:
        kind, _, identity = key.partition(':')
        scopes[kind].append(UUID(identity))
    if not keys:
        return {}
    result = await db.execute(text('''SELECT 'endpoint:' || e.id,r.concurrency_cap
        FROM model_endpoint e JOIN model_endpoint_revision r ON (r.endpoint_id,r.version)=(e.id,e.version)
        WHERE e.id=ANY(CAST(:endpoint AS uuid[])) AND r.concurrency_cap IS NOT NULL
          AND NOT e.trust_revoked AND NOT e.quarantined
        UNION ALL
        SELECT 'model:' || m.id,r.concurrency_cap
        FROM model_registration m JOIN model_registration_revision r USING (id,version)
        WHERE m.id=ANY(CAST(:model AS uuid[])) AND r.concurrency_cap IS NOT NULL
        UNION ALL
        SELECT 'pool:' || id,concurrency_cap FROM model_capacity_pool
        WHERE id=ANY(CAST(:pool AS uuid[])) AND enabled
        UNION ALL
        SELECT 'rate:' || e.id,CAST(r.config->>'rate_per_minute' AS integer)
        FROM model_endpoint e JOIN model_endpoint_revision r ON (r.endpoint_id,r.version)=(e.id,e.version)
        WHERE e.id=ANY(CAST(:rate AS uuid[])) AND r.config->>'rate_per_minute' IS NOT NULL
          AND NOT e.trust_revoked AND NOT e.quarantined'''), scopes)
    return {key: limit for key, limit in result}


def _eligible_waiters(rows, free, owned, now):
    """Select fitting owned tickets in order without transitive suppression."""
    priority = set()
    selected = []
    for row in rows:
        scopes = frozenset(row.resources)
        if not scopes <= free.keys() or not scopes.isdisjoint(priority):
            continue
        if all(free[key] > 0 for key in scopes):
            if row.id not in owned:
                priority.update(scopes)
            else:
                selected.append(row.id)
                for key in scopes:
                    free[key] -= 1
        elif now - row.enqueued_at >= min(timedelta(milliseconds=600), (row.queue_until - row.enqueued_at) / 2):
            priority.update(scopes)
    return selected


class CapacityQueue:
    def __init__(self, engine: AsyncEngine, listen_engine: AsyncEngine, read_caps: ReadCaps):
        self._engine, self._listen_engine, self._read_caps = engine, listen_engine, read_caps
        self._worker = uuid4()
        self._pending: dict[UUID, _Waiter] = {}
        self._abandoned: set[UUID] = set()
        self._registering = 0
        self._registration = anyio.Lock()
        self._changed = anyio.Event()
        self._running = False

    @asynccontextmanager
    async def _arbitrate(self):
        # Includes pool checkout, lock wait and the acknowledged commit.
        async with asyncio.timeout(_TX_SECONDS):
            async with transaction(self._engine) as db:
                await db.execute(text("SET LOCAL statement_timeout = '300ms'"))
                await fence_transaction(db)
                yield db

    @asynccontextmanager
    async def started(self):
        """Own one worker dispatcher and a dedicated LISTEN connection."""
        if self._running:
            raise RuntimeError('capacity dispatcher already running')
        self._running = True
        try:
            async with anyio.create_task_group() as tasks:
                tasks.start_soon(self._listen)
                tasks.start_soon(self._dispatch)
                try:
                    yield self
                finally:
                    tasks.cancel_scope.cancel()
        finally:
            self._running = False

    async def acquire(self, resources: tuple[str, ...], *, actor: UUID, queue_deadline: float,
                      execute_ms: int, retry_until: float | None = None) -> Lease | None:
        if not resources:
            return None  # No queue budget, SQL, or arbitration for uncapped operations.
        if not self._running or not 1 <= execute_ms <= 900_000:
            raise CapacityError(Failure.UNAVAILABLE)
        if len(self._pending) + self._registering >= _MAX_LOCAL:
            raise CapacityError(Failure.OVERLOADED)
        scopes = sorted(set(resources))
        if not 1 <= len(scopes) <= 5:
            raise CapacityError(Failure.UNAVAILABLE)
        loop = asyncio.get_running_loop()
        ticket = uuid4()
        state = _Waiter(queue_deadline, execute_ms, anyio.Event(), retry_until)
        completed = False
        maybe_persisted = False
        self._registering += 1
        try:
            async with asyncio.timeout_at(queue_deadline):
                try:
                    # At most one registration per worker can occupy the DB
                    # pool or wait on arbitration. The original queue deadline
                    # and local waiter budget also cover this in-process wait.
                    async with self._registration:
                        maybe_persisted = True
                        await self._register(ticket, actor, scopes, queue_deadline, execute_ms, retry_until)
                except CapacityError:
                    maybe_persisted = False  # Known rollback, not a lost acknowledgement.
                    raise
                finally:
                    self._registering -= 1
                self._pending[ticket] = state
                self._changed.set()
                await state.ready.wait()
                if state.failed is not None:
                    raise CapacityError(state.failed)
                if state.lease is None or loop.time() >= min(state.lease.deadline, queue_deadline):
                    raise CapacityError(Failure.QUEUE_TIMEOUT)
                completed = True
                return state.lease
        except TimeoutError:
            code = Failure.QUEUE_TIMEOUT
        except (SQLAlchemyError, PostgresConnectionError):
            code = Failure.UNAVAILABLE
        finally:
            # Admission was never returned, so this call cannot have sent.
            self._pending.pop(ticket, None)
            if maybe_persisted and not completed and len(self._abandoned) < _MAX_LOCAL:
                self._abandoned.add(ticket)
                self._changed.set()  # Never extend a caller's queue deadline for cleanup.
        raise CapacityError(code)

    async def _register(self, ticket, actor, scopes, deadline, execute_ms, retry_until=None):
        loop = asyncio.get_running_loop()
        async with self._arbitrate() as db:
            await self._prune(db)
            totals = (await db.execute(text('''SELECT count(*) AS total,
                count(*) FILTER (WHERE actor=:actor) AS caller FROM model_capacity_ticket
                WHERE dispatch_until IS NULL AND queue_until > clock_timestamp()'''), {'actor': actor})).one()
            if totals.total >= _MAX_QUEUE or totals.caller >= _MAX_ACTOR_QUEUE:
                raise CapacityError(Failure.OVERLOADED)
            ms_left = int((deadline - loop.time()) * 1000)
            if ms_left < 1:
                raise CapacityError(Failure.QUEUE_TIMEOUT)
            await db.execute(text('''WITH now AS (SELECT clock_timestamp() AS at)
                INSERT INTO model_capacity_ticket (id,worker,actor,resources,enqueued_at,queue_until,execute_ms,retry_until)
                SELECT :id,:worker,:actor,CAST(:scopes AS text[]),at,
                    at + :milliseconds * interval '1 millisecond',:execute_ms,
                    at + :retry_ms * interval '1 millisecond' FROM now'''),
                dict(id=ticket, worker=self._worker, actor=actor, scopes=scopes,
                     milliseconds=ms_left, execute_ms=execute_ms,
                     retry_ms=None if retry_until is None else int((retry_until - loop.time()) * 1000)))

    @staticmethod
    async def _prune(db):
        # Bounded physical cleanup; visibility additionally tests expiry even
        # if a wave of expired rows remains beyond this batch.
        await db.execute(text('''DELETE FROM model_capacity_ticket WHERE number IN (
            SELECT number FROM model_capacity_ticket WHERE
                (dispatch_until IS NULL AND queue_until <= statement_timestamp()) OR
                (dispatch_until IS NOT NULL AND release_until <= statement_timestamp())
            LIMIT 128)'''))

    async def release_known(self, lease: Lease):
        """Release after known completion/unsent. Unknown effects age out."""
        if lease.worker != self._worker:
            return False
        # A local timeout can leave the deletion unacknowledged. Retry the
        # exact owner-scoped release at most once; never retry the model send
        # on this evidence, acquire arbitration, or extend the persisted lease.
        for _ in range(2):
            with anyio.move_on_after(_TX_SECONDS, shield=True):
                try:
                    return await self._release(lease.ticket)
                except TimeoutError:
                    pass
                except (SQLAlchemyError, PostgresConnectionError):
                    return False
        return False

    async def _release(self, ticket):
        # No arbitration lock: only the owner releases the exact admitted
        # ticket after closing its attempt (or before any send on connect
        # failure). A concurrent claim can see stale occupancy, but this
        # deletion cannot create another lease or overstate free capacity.
        async with transaction(self._engine) as db:
            row = await db.scalar(text('''DELETE FROM model_capacity_ticket
                WHERE id=:id AND worker=:worker AND dispatch_until IS NOT NULL
                RETURNING id'''), {'id': ticket, 'worker': self._worker})
            if row is not None:
                await notify_change(db)
        if row is not None:
            self._changed.set()
        return row is not None

    async def _claim_batch(self, pending):
        loop = asyncio.get_running_loop()
        results = {}
        async with self._arbitrate() as db:
            await self._prune(db)
            # Queue time does not consume execution time. Sample before the DB
            # clock read to ensure the local deadline is no later than its lease.
            started = loop.time()
            now = await db.scalar(text('SELECT clock_timestamp()'))
            rows = (await db.execute(text('''SELECT id, resources, enqueued_at, queue_until FROM model_capacity_ticket
                WHERE dispatch_until IS NULL AND queue_until > :now ORDER BY number'''), {'now': now})).all()
            keys = frozenset(key for row in rows for key in row.resources)
            caps = dict(await self._read_caps(db, keys)) if keys else {}
            free = {key: limit for key, limit in caps.items() if key in keys and type(limit) is int and limit > 0}
            if free:
                counts = await db.execute(text('''SELECT resource, count(*) FROM model_capacity_ticket t
                    CROSS JOIN LATERAL unnest(t.resources) AS resource
                    WHERE dispatch_until IS NOT NULL AND release_until > :now
                    AND t.resources && CAST(:keys AS text[]) AND resource=ANY(CAST(:keys AS text[]))
                    AND (resource NOT LIKE 'rate:%' OR rate_committed_at IS NULL)
                    GROUP BY resource'''), {'now': now, 'keys': list(free)})
                for key, count in counts:
                    free[key] -= (caps[key] if key.startswith('rate:') else count)
            rate_keys = [key for key in free if key.startswith('rate:')]
            if rate_keys:
                admitted = dict((row.resource, row.admitted_at) for row in (await db.execute(text('''SELECT resource,admitted_at
                    FROM model_capacity_rate WHERE resource=ANY(CAST(:keys AS text[]))'''), {'keys': rate_keys})).all())
                for key in rate_keys:
                    prior = admitted.get(key)
                    free[key] = int(free[key] > 0 and (prior is None or now >= prior + timedelta(seconds=60 / caps[key])))
            owned = {key for key, item in pending.items() if item.deadline > loop.time()}
            select = _eligible_waiters(rows, free, owned, now)
            for row in rows:
                if row.id in owned and not set(row.resources) <= free.keys():
                    results[row.id] = Failure.UNAVAILABLE
            if select:
                claimed = (await db.execute(text('''UPDATE model_capacity_ticket SET
                    dispatch_until = LEAST(retry_until, CAST(:now AS timestamptz) + execute_ms * interval '1 millisecond'),
                    release_until = LEAST(retry_until, CAST(:now AS timestamptz) + execute_ms * interval '1 millisecond')
                        + :grace * interval '1 millisecond'
                    WHERE id=ANY(CAST(:ids AS uuid[])) AND worker=:worker AND queue_until > clock_timestamp()
                    AND dispatch_until IS NULL RETURNING id'''),
                    {'now': now, 'grace': _RECOVERY_MS, 'ids': select, 'worker': self._worker})).scalars()
                for key in claimed:
                    state = pending[key]
                    deadline = started + state.execute_ms / 1000
                    results[key] = Lease(key, self._worker, min(deadline, state.retry_until) if state.retry_until is not None else deadline)
                if any(isinstance(result, Lease) for result in results.values()):
                    await notify_change(db)
        return results

    async def _discard_abandoned(self, abandoned):
        async with self._arbitrate() as db:
            result = await db.execute(text('DELETE FROM model_capacity_ticket '
                'WHERE worker=:worker AND id=ANY(CAST(:ids AS uuid[]))'), {'worker': self._worker, 'ids': list(abandoned)})
            if result.rowcount:
                await notify_change(db)

    async def _dispatch(self):
        while True:
            if not self._abandoned and not any(not item.ready.is_set() for item in self._pending.values()):
                await self._changed.wait()
            self._changed = anyio.Event()
            if self._abandoned:
                abandoned, self._abandoned = self._abandoned, set()
                with suppress(*_DB_ERRORS):  # Falls back to finite expiry on cleanup failure.
                    await self._discard_abandoned(abandoned)
            pending = {key: item for key, item in self._pending.items() if not item.ready.is_set()}
            if pending:
                with suppress(*_DB_ERRORS):
                    for key, result in (await self._claim_batch(pending)).items():
                        item = pending[key]
                        if isinstance(result, Lease):
                            item.lease = result
                        else:
                            item.failed = result
                        item.ready.set()
                # Coalesce hint bursts. Missed notifications and aging/expiry
                # need only this worker-level reconciliation, never waiter polls.
                await anyio.sleep(0.020)
                with anyio.move_on_after(random.uniform(0.25, 0.35)):
                    await self._changed.wait()

    async def _listen(self):
        def wake(*_):
            self._changed.set()

        while True:
            with suppress(*_LISTEN_ERRORS):
                async with self._listen_engine.connect() as db:
                    driver = (await db.get_raw_connection()).driver_connection
                    closed = anyio.Event()
                    def terminated(_):
                        closed.set()
                    driver.add_termination_listener(terminated)
                    try:
                        with anyio.fail_after(_TX_SECONDS):
                            await driver.add_listener(_CHANNEL, wake)
                        # Reconcile a missed hint when the subscription resumes.
                        self._changed.set()
                        await closed.wait()
                    finally:
                        with anyio.move_on_after(_TX_SECONDS, shield=True):
                            driver.remove_termination_listener(terminated)
                            if not driver.is_closed():
                                await driver.remove_listener(_CHANNEL, wake)
            await anyio.sleep(0.5)
