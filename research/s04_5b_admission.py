"""Disposable S04.5b ledger. No app entry point, migration or provider transport."""

import json
import os
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass
from uuid import UUID, uuid4

from sqlalchemy import text

from backend.app.postgres import load_managed_postgres, transaction


DDL = (
    'CREATE TABLE r09_gate (id integer PRIMARY KEY CHECK (id = 1))',
    'INSERT INTO r09_gate VALUES (1)',
    'CREATE TABLE r09_limit (key text PRIMARY KEY, cap integer NOT NULL CHECK (cap > 0), enabled boolean NOT NULL)',
    'CREATE TABLE r09_route (id text PRIMARY KEY, pin jsonb NOT NULL)',
    'CREATE TABLE r09_actor (id text PRIMARY KEY, enabled boolean NOT NULL)',
    '''CREATE TABLE r09_effect (
        id uuid PRIMARY KEY, actor text NOT NULL, pin jsonb NOT NULL, expires timestamptz NOT NULL,
        state text NOT NULL CHECK (state IN ('queued','expired','denied','held','received','terminated','reset')),
        attempt uuid UNIQUE, receipt text,
        CHECK ((state IN ('queued','expired','denied')) = (attempt IS NULL)),
        CHECK ((state = 'received') = (receipt IS NOT NULL))
    )''',
    '''CREATE TABLE r09_charge (
        effect uuid REFERENCES r09_effect(id), key text REFERENCES r09_limit(key), PRIMARY KEY (effect, key)
    )''',
    'CREATE INDEX r09_charge_key ON r09_charge (key)',
    '''CREATE TABLE r09_resolution (
        attempt uuid PRIMARY KEY REFERENCES r09_effect(attempt), actor text NOT NULL,
        outcome text NOT NULL CHECK (outcome IN ('received','terminated','reset')),
        evidence text NOT NULL, resolved_at timestamptz NOT NULL DEFAULT clock_timestamp()
    )''',
)


@dataclass(frozen=True)
class Pin:
    """Synthetic stand-in for exact S04.4 refs; revision is not a capacity key."""

    route: str
    revision: int
    endpoint: str
    route_pool: str | None
    binding_pool: str | None
    operation: str = 'chat'

    def keys(self):
        pools = {p for p in (self.route_pool, self.binding_pool) if p is not None}
        return ['global', f'endpoint:{self.endpoint}', *(f'pool:{p}' for p in sorted(pools))]

    def json(self):
        return json.dumps(asdict(self))


@dataclass(frozen=True)
class Permit:
    attempt: UUID  # Never returned by status or duplicate admission as a permit.
    pin: Pin
    remaining: float


class Ledger:
    def __init__(self):
        if os.environ.get('KS_RAG_RUN_S012') != '1' or os.environ.get('RAG_TEST_MODE') != '1':
            raise RuntimeError('R09 requires a managed disposable PostgreSQL profile')
        self.engine = load_managed_postgres().engine(pool_size=2)

    async def close(self):
        await self.engine.dispose()

    async def setup(self):
        async with transaction(self.engine) as conn:
            for stmt in DDL:
                await conn.execute(text(stmt))

    @asynccontextmanager
    async def write(self):
        # Every mutation takes this row first. Reads after the lock use a fresh READ COMMITTED snapshot.
        async with transaction(self.engine) as conn:
            await conn.execute(text("SET LOCAL statement_timeout = '4s'"))
            await conn.execute(text("SET LOCAL lock_timeout = '2s'"))
            await conn.execute(text('SELECT id FROM r09_gate WHERE id = 1 FOR UPDATE'))
            yield conn

    async def configure(self, *, limits=None, pins=(), actors=None):
        """Trusted fixture-only configuration writer. No physical reassignment exercised."""
        async with self.write() as conn:
            for key, (cap, enabled) in (limits or {}).items():
                await conn.execute(text('''INSERT INTO r09_limit VALUES (:k,:c,:e)
                    ON CONFLICT (key) DO UPDATE SET cap=:c, enabled=:e'''), dict(k=key, c=cap, e=enabled))
            for pin in pins:
                await conn.execute(text('''INSERT INTO r09_route VALUES (:r, CAST(:p AS jsonb))
                    ON CONFLICT (id) DO UPDATE SET pin=EXCLUDED.pin'''), dict(r=pin.route, p=pin.json()))
            for actor, enabled in (actors or {}).items():
                await conn.execute(text('''INSERT INTO r09_actor VALUES (:a,:e)
                    ON CONFLICT (id) DO UPDATE SET enabled=:e'''), dict(a=actor, e=enabled))

    async def submit(self, op, actor, pin, ttl):
        async with self.write() as conn:
            await conn.execute(text('''INSERT INTO r09_effect (id, actor, pin, expires, state)
                VALUES (:id,:a,CAST(:p AS jsonb),clock_timestamp() + :ttl * interval '1 second','queued')
                ON CONFLICT (id) DO NOTHING'''), dict(id=op, a=actor, p=pin.json(), ttl=float(ttl)))
            row = (await conn.execute(text('''SELECT state, (actor=:a AND pin=CAST(:p AS jsonb)) AS same
                FROM r09_effect WHERE id=:id'''), dict(id=op, a=actor, p=pin.json()))).one()
            return row.state if row.same else 'conflict'

    async def authorize(self, op, *, before_commit=None):
        async with self.write() as conn:
            row = (await conn.execute(text('''SELECT f.state, CAST(f.pin AS text) AS pin,
                (f.expires <= clock_timestamp()) AS expired,
                (actor.enabled IS TRUE AND r.pin IS NOT NULL AND r.pin = f.pin) AS authorized
                FROM r09_effect f LEFT JOIN r09_actor actor ON actor.id=f.actor
                LEFT JOIN r09_route r ON r.id=f.pin->>'route' WHERE f.id=:id'''), dict(id=op))).one()
            if row.state != 'queued':
                return row.state
            if row.expired:
                return await self._without_send(conn, op, 'expired')
            if not row.authorized:
                return await self._without_send(conn, op, 'denied')
            pin = Pin(**json.loads(row.pin))
            keys = pin.keys()
            scopes = (await conn.execute(text('''SELECT lim.cap, lim.enabled, (
                    SELECT count(*) FROM r09_charge c JOIN r09_effect f ON f.id=c.effect
                    WHERE c.key=lim.key AND f.state='held'
                ) AS occupancy FROM r09_limit lim WHERE lim.key = ANY(CAST(:keys AS text[]))'''),
                dict(keys=keys))).all()
            if len(scopes) != len(keys) or any(not row.enabled for row in scopes):
                return await self._without_send(conn, op, 'denied')
            if any(row.occupancy >= row.cap for row in scopes):
                return 'queued'
            # Recheck the DB clock after any wait/SQL. The worker also enforces a conservative
            # monotonic remaining bound before its first write in case commit itself is slow.
            remaining = (await conn.execute(text('''SELECT EXTRACT(epoch FROM expires-clock_timestamp())
                FROM r09_effect WHERE id=:id'''), dict(id=op))).scalar_one()
            if remaining <= 0:
                return await self._without_send(conn, op, 'expired')
            attempt = uuid4()
            await conn.execute(text("UPDATE r09_effect SET state='held', attempt=:a WHERE id=:id"),
                               dict(id=op, a=attempt))
            await conn.execute(text('INSERT INTO r09_charge VALUES (:id,:key)'),
                               [dict(id=op, key=key) for key in keys])
            if before_commit is not None:
                before_commit()
        return Permit(attempt, pin, float(remaining))  # Only after commit ACK, never from a read.

    @staticmethod
    async def _without_send(conn, op, state):
        await conn.execute(text('UPDATE r09_effect SET state=:s WHERE id=:id'), dict(s=state, id=op))
        return state

    async def resolve_observed(self, op, attempt, observation):
        """Trusted fixture observer only; absence is not evidence. Not an operator API.

        Workers supply an exact parsed terminal frame; the test supervisor supplies an
        exact provider observation or paired verified reset. No timer calls this method.
        """
        if observation is None or (op, attempt) != (observation.op, observation.attempt):
            return False
        async with self.write() as conn:
            changed = await conn.execute(text('''UPDATE r09_effect SET state=:s, receipt=:r
                WHERE id=:id AND attempt=:a AND state='held' '''),
                dict(id=op, a=attempt, s=observation.outcome, r=observation.receipt))
            if changed.rowcount != 1:
                return False
            await conn.execute(text('''INSERT INTO r09_resolution (attempt,actor,outcome,evidence)
                VALUES (:a,:actor,:s,:e)'''), dict(a=attempt, actor=observation.actor,
                s=observation.outcome, e=observation.evidence))
            return True

    async def read(self, stmt, **params):
        async with transaction(self.engine) as conn:
            return (await conn.execute(text(stmt), params)).all()

    async def status(self, op):
        row, = await self.read('SELECT state, attempt, receipt FROM r09_effect WHERE id=:id', id=op)
        return tuple(row)


@dataclass(frozen=True)
class Observation:
    """Internal evidence value from the isolated transport or supervisor, not caller input."""

    op: UUID
    attempt: UUID
    outcome: str
    actor: str
    evidence: str
    receipt: str | None = None
