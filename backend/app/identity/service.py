"""Transactional identity authority, independent of browser and operator transports."""

import asyncio
import hmac
import logging
import os
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import asyncpg
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from ..postgres import transaction
from ..schema import SCHEMA_LOCK, database_revisions
from . import crypto, pressure


class Denied(Exception):
    pass


class NotAuthenticated(Denied):
    pass


class Throttled(Exception):
    def __init__(self, retry: int):
        self.retry = retry


@dataclass(frozen=True)
class Lifetimes:
    idle: int = 3600
    absolute: int = 86400
    fresh: int = 600
    bootstrap: int = 900
    audit_days: int = 90

    def __post_init__(self):
        if not (60 <= self.idle <= 3600 and self.idle <= self.absolute <= 86400
                and 30 <= self.fresh <= min(600, self.absolute) and 60 <= self.bootstrap <= 900
                and 1 <= self.audit_days <= 90):
            raise ValueError("unsupported identity lifetimes")


@dataclass(frozen=True)
class Session:
    actor: uuid.UUID
    login: str
    role: str
    fresh: bool
    csrf: str = field(repr=False)


@dataclass(frozen=True)
class IssuedSession:
    cookie: str = field(repr=False)
    session: Session


READ_INSTALL = "SELECT id, initialized_at, runtime_fence, pressure_key FROM identity_installation WHERE singleton"
READ_CREDENTIAL = """
    SELECT a.id, a.login, a.platform_role, a.auth_epoch, a.active, c.phc
    FROM identity_account a LEFT JOIN identity_credential c ON c.account_id = a.id
"""
READ_SESSION = """
    SELECT a.id, a.login, a.platform_role, a.auth_epoch, s.csrf,
           s.idle_until, s.absolute_until, s.fresh_until
    FROM identity_session s JOIN identity_account a ON a.id = s.account_id
    WHERE s.digest = :digest AND a.active AND a.auth_epoch = s.auth_epoch
"""
PRISTINE = text("""
    SELECT NOT (EXISTS (SELECT 1 FROM identity_account) OR EXISTS (SELECT 1 FROM identity_team)
                OR EXISTS (SELECT 1 FROM identity_audit WHERE action = 'setup'))
""")
LOG = logging.getLogger(__name__)


class Identity:
    def __init__(self, engine: AsyncEngine, revision: str, budget: crypto.NativeBudget, times: Lifetimes = Lifetimes()):
        self.engine = engine
        self.revision = revision
        self.budget = budget
        self.times = times

    @asynccontextmanager
    async def db(self) -> AsyncIterator[AsyncConnection]:
        try:
            async with asyncio.timeout(3):
                async with transaction(self.engine) as connection:
                    await connection.execute(text("SET LOCAL lock_timeout = '750ms'"))
                    await connection.execute(text("SET LOCAL statement_timeout = '1250ms'"))
                    writable = await connection.scalar(text(
                        "SELECT NOT pg_is_in_recovery() AND current_setting('transaction_read_only') = 'off'"
                    ))
                    if (not writable or not await connection.scalar(text("SELECT pg_try_advisory_xact_lock_shared(:key)"), {"key": SCHEMA_LOCK})
                            or await connection.run_sync(database_revisions) != (self.revision,)):
                        raise crypto.Unavailable
                    yield connection
        except (TimeoutError, OSError, SQLAlchemyError, asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
            state = getattr(getattr(exc, "orig", exc), "sqlstate", None)
            if not isinstance(state, str) or len(state) != 5 or not state.isascii() or not state.isalnum():
                state = "none"
            LOG.warning("identity transaction unavailable (%s, SQLSTATE %s)", type(exc).__name__, state)
            raise crypto.Unavailable from None

    async def installation(self, connection: AsyncConnection, *, lock: bool = False, initialized: bool = False):
        row = (await connection.execute(text(READ_INSTALL + (" FOR UPDATE" if lock else "")))).one_or_none()
        if row is None or (row.runtime_fence is not None and row.runtime_fence != self.budget.fence):
            raise crypto.Unavailable
        if initialized and row.initialized_at is None:
            raise NotAuthenticated
        return row

    @staticmethod
    async def now(connection: AsyncConnection) -> datetime:
        return await connection.scalar(text("SELECT clock_timestamp()"))

    @staticmethod
    async def audit(connection, installation, action, actor_class, reason, *, actor=None, operator=None, operation=None):
        await connection.execute(text("""
            INSERT INTO identity_audit (installation_id, action, actor_class, reason, actor_id, operator_uid, operation_id, outcome)
            VALUES (:installation, :action, :actor_class, :reason, :actor, :operator, :operation, 'committed')
        """), dict(installation=installation, action=action, actor_class=actor_class, reason=reason,
                   actor=actor, operator=operator, operation=operation))

    async def operator_status(self, operation: uuid.UUID | None = None):
        async with self.db() as connection:
            install = await self.installation(connection, lock=True)
            if operation is not None:
                row = (await connection.execute(text("""
                    SELECT action, outcome FROM identity_audit WHERE installation_id = :target AND operation_id = :operation
                """), {"target": install.id, "operation": operation})).one_or_none()
                return (install.id, (row.action, row.outcome) if row else None)
            return install.id, "initialized" if install.initialized_at is not None else "uninitialized"

    async def arm(self, target: uuid.UUID, operation: uuid.UUID, reason: str) -> str | None:
        if reason not in {"initial-setup", "replace-proof"}:
            raise Denied
        async with self.db() as connection:
            install = await self.installation(connection, lock=True)
            if install.id != target:
                raise Denied
            previous = (await connection.execute(text("""
                SELECT action, operator_uid, reason FROM identity_audit WHERE operation_id = :operation
            """), {"operation": operation})).one_or_none()
            if previous:
                if previous == ("arm", os.getuid(), reason):
                    return None  # Operation committed; proof cannot be re-delivered.
                raise Denied
            if install.initialized_at is not None or not await connection.scalar(PRISTINE):
                raise Denied
            current = (await connection.execute(text("SELECT armed_at FROM identity_bootstrap WHERE singleton FOR UPDATE"))).one_or_none()
            if (current is None) != (reason == "initial-setup"):
                raise Denied
            now = await self.now(connection)
            if current is not None and now < current.armed_at + timedelta(seconds=2):
                raise Throttled(2)
            proof = crypto.new_token()
            parameters = {"digest": crypto.digest(proof, "bootstrap"), "op": operation,
                          "lifetime": self.times.bootstrap, "now": now}
            # Bootstrap is singleton; reject even an improbable reissue of the same proof.
            for _ in range(3):
                taken = await connection.scalar(text("SELECT EXISTS (SELECT 1 FROM identity_bootstrap WHERE proof_digest = :digest)"),
                                                {"digest": parameters["digest"]})
                if not taken:
                    break
                proof = crypto.new_token()
                parameters["digest"] = crypto.digest(proof, "bootstrap")
            else:
                raise crypto.Unavailable
            await connection.execute(text("""
                INSERT INTO identity_bootstrap(singleton, arm_id, proof_digest, armed_at, expires_at)
                VALUES (true, :op, :digest, :now, CAST(:now AS timestamptz) + make_interval(secs => :lifetime))
                ON CONFLICT(singleton) DO UPDATE SET arm_id = excluded.arm_id, proof_digest = excluded.proof_digest,
                    armed_at = excluded.armed_at, expires_at = excluded.expires_at
            """), parameters)
            if install.runtime_fence is None:
                await connection.execute(text("UPDATE identity_installation SET runtime_fence = :fence WHERE singleton"),
                                         {"fence": self.budget.fence})
            await self.audit(connection, install.id, "arm", "operator", reason, operator=os.getuid(), operation=operation)
        return proof

    @asynccontextmanager
    async def slot(self):
        try:
            slot = self.budget.acquire()
        except OSError:
            raise crypto.Unavailable from None
        if slot is None:
            raise Throttled(1)
        try:
            yield slot
        finally:
            slot.close()

    async def setup(self, source: str, login: str, password: bytes, proof: str, operation: uuid.UUID) -> None:
        submitted = crypto.digest(proof, "bootstrap")
        async with self.slot() as slot:
            async with self.db() as connection:
                install = await self.installation(connection)
                if install.initialized_at is not None or install.runtime_fence is None:
                    raise Denied
                retry = await pressure.reserve(connection, "setup", install.pressure_key, source, login)
            if retry:
                raise Throttled(retry)
            phc = await slot.run(crypto.HASHER.hash, password)

        async with self.db() as connection:
            install = await self.installation(connection, lock=True)
            if install.initialized_at is not None or not await connection.scalar(PRISTINE):
                raise Denied
            claim = (await connection.execute(text("""
                SELECT proof_digest, expires_at FROM identity_bootstrap WHERE singleton FOR UPDATE
            """))).one_or_none()
            now = await self.now(connection)  # Not transaction time; installation/claim may have blocked.
            if (claim is None or claim.expires_at <= now or not hmac.compare_digest(claim.proof_digest, submitted)):
                raise Denied
            if await connection.scalar(text("SELECT EXISTS (SELECT 1 FROM identity_audit WHERE operation_id = :op)"), {"op": operation}):
                raise Denied
            actor = uuid.uuid4()
            await connection.execute(text("INSERT INTO identity_account(id, login, platform_role) VALUES (:actor, :login, 'admin')"),
                                     {"actor": actor, "login": login})
            await connection.execute(text("INSERT INTO identity_credential(account_id, phc) VALUES (:actor, :phc)"),
                                     {"actor": actor, "phc": phc})
            await connection.execute(text("DELETE FROM identity_bootstrap WHERE singleton"))
            await connection.execute(text("UPDATE identity_installation SET initialized_at = :now WHERE singleton"), {"now": now})
            await self.audit(connection, install.id, "setup", "proof", "proof-redeemed", actor=actor, operation=operation)

    async def credential(self, connection, *, login=None, actor=None, lock=False):
        if lock:
            await connection.scalar(text("SELECT id FROM identity_account WHERE id = :id FOR UPDATE"), {"id": actor})
        where = "WHERE a.id = :key" if actor is not None else "WHERE a.login = :key"
        return (await connection.execute(text(READ_CREDENTIAL + where), {"key": actor if actor is not None else login})).one_or_none()

    @staticmethod
    def record_or_dummy(account):
        if account is None or not account.active:
            return None
        if not crypto.approved_phc(account.phc):
            LOG.warning("identity credential profile rejected")
            return None
        return account.phc

    async def current(self, connection, key: bytes, *, lock: bool = True):
        if lock:
            actor = await connection.scalar(text("SELECT account_id FROM identity_session WHERE digest = :digest"), {"digest": key})
            if actor is None:
                raise NotAuthenticated
            await connection.scalar(text("SELECT id FROM identity_account WHERE id = :actor FOR UPDATE"), {"actor": actor})
        row = (await connection.execute(text(READ_SESSION + (" FOR UPDATE OF s" if lock else "")), {"digest": key})).one_or_none()
        now = await self.now(connection)
        if row is None or row.idle_until <= now or row.absolute_until <= now:
            raise NotAuthenticated
        return row, now

    @staticmethod
    def projection(row, now):
        return Session(row.id, row.login, row.platform_role, row.fresh_until > now, row.csrf)

    @staticmethod
    def synchronize(row, csrf):
        if not crypto.valid_token(csrf) or not hmac.compare_digest(row.csrf, csrf):
            raise Denied

    async def issue(self, connection, account, now, *, absolute=None, exclude=None) -> IssuedSession:
        absolute = absolute or now + timedelta(seconds=self.times.absolute)
        csrf = crypto.new_token()
        for _ in range(3):
            cookie = crypto.new_token()
            key = crypto.digest(cookie, "session")
            if exclude is not None and hmac.compare_digest(exclude, key):
                continue
            inserted = await connection.scalar(text("""
                INSERT INTO identity_session(digest, account_id, auth_epoch, csrf, idle_until, absolute_until, fresh_until)
                VALUES (:digest, :account, :epoch, :csrf, :idle, :absolute, :fresh)
                ON CONFLICT(digest) DO NOTHING RETURNING account_id
            """), {"digest": key, "account": account.id, "epoch": account.auth_epoch, "csrf": csrf,
                   "idle": min(absolute, now + timedelta(seconds=self.times.idle)), "absolute": absolute,
                   "fresh": min(absolute, now + timedelta(seconds=self.times.fresh))})
            if inserted:
                return IssuedSession(cookie, Session(account.id, account.login, account.platform_role, True, csrf))
        raise crypto.Unavailable

    async def login(self, source, login, password, presented: bytes | None) -> IssuedSession:
        async with self.slot() as slot:
            async with self.db() as connection:
                install = await self.installation(connection)
                retry = await pressure.reserve(connection, "login", install.pressure_key, source, login)
                account = await self.credential(connection, login=login) if not retry and install.initialized_at else None
            if retry:
                raise Throttled(retry)
            record = self.record_or_dummy(account) if password is not None else None
            verified = await slot.run(crypto.verify, record, password if password is not None else b"")
        if not verified:
            raise NotAuthenticated
        async with self.db() as connection:
            install = await self.installation(connection, initialized=True)
            # A live session uses the distinct CSRF-bearing reauthentication path.
            if presented is not None:
                try:
                    await self.current(connection, presented, lock=False)
                except NotAuthenticated:
                    pass
                else:
                    raise NotAuthenticated
            current = await self.credential(connection, actor=account.id, lock=True)
            if current is None or not current.active or current.auth_epoch != account.auth_epoch or current.phc != record:
                raise NotAuthenticated
            response = await self.issue(connection, current, await self.now(connection), exclude=presented)
            await self.audit(connection, install.id, "login", "account", "password-verified", actor=current.id)
        return response

    async def observe(self, key: bytes) -> Session:
        async with self.db() as connection:
            await self.installation(connection, initialized=True)
            row, now = await self.current(connection, key)
            return self.projection(row, now)

    async def touch(self, key: bytes, csrf: str) -> None:
        async with self.db() as connection:
            await self.installation(connection, initialized=True)
            row, now = await self.current(connection, key)
            self.synchronize(row, csrf)
            until = min(row.absolute_until, now + timedelta(seconds=self.times.idle))
            if until >= row.idle_until + timedelta(seconds=min(60, self.times.idle // 4)):
                await connection.execute(text("UPDATE identity_session SET idle_until = :until WHERE digest = :key"),
                                         {"key": key, "until": until})

    async def logout(self, key: bytes, csrf: str) -> None:
        async with self.db() as connection:
            install = await self.installation(connection, initialized=True)
            row, _ = await self.current(connection, key)
            self.synchronize(row, csrf)
            await connection.execute(text("DELETE FROM identity_session WHERE digest = :key"), {"key": key})
            await self.audit(connection, install.id, "logout", "account", "user-request", actor=row.id)

    async def reauthenticate(self, source, key: bytes, csrf: str, password: bytes | None) -> IssuedSession:
        async with self.slot() as slot:
            async with self.db() as connection:
                install = await self.installation(connection, initialized=True)
                row, _ = await self.current(connection, key, lock=False)
                self.synchronize(row, csrf)
                retry = await pressure.reserve(connection, "fresh", install.pressure_key, source, row.login)
                account = await self.credential(connection, actor=row.id) if not retry else None
            if retry:
                raise Throttled(retry)
            record = self.record_or_dummy(account) if password is not None else None
            verified = await slot.run(crypto.verify, record, password if password is not None else b"")
        if not verified:
            raise NotAuthenticated
        async with self.db() as connection:
            install = await self.installation(connection, initialized=True)
            row, now = await self.current(connection, key)
            self.synchronize(row, csrf)
            current = await self.credential(connection, actor=row.id)
            if current is None or row.auth_epoch != account.auth_epoch or current.phc != record:
                raise NotAuthenticated
            response = await self.issue(connection, current, now, absolute=row.absolute_until, exclude=key)
            await connection.execute(text("DELETE FROM identity_session WHERE digest = :key"), {"key": key})
            await self.audit(connection, install.id, "reauthenticate", "account", "password-verified", actor=row.id)
        return response

    async def prune(self, target: uuid.UUID) -> tuple[int, int]:
        """Bound maintenance; arm operation receipts stay until initialization closes."""
        async with self.db() as connection:
            install = await self.installation(connection)
            if install.id != target:
                raise Denied
            removed = await connection.execute(text("""
                DELETE FROM identity_session WHERE digest IN (
                    SELECT digest FROM identity_session WHERE idle_until <= clock_timestamp()
                    ORDER BY idle_until LIMIT 256 FOR UPDATE SKIP LOCKED)
            """))
            audit = await connection.execute(text("""
                DELETE FROM identity_audit WHERE id IN (
                    SELECT id FROM identity_audit WHERE occurred_at < clock_timestamp() - make_interval(days => :days)
                        AND (operation_id IS NULL OR :initialized)
                    ORDER BY occurred_at LIMIT 256 FOR UPDATE SKIP LOCKED)
            """), {"days": self.times.audit_days, "initialized": install.initialized_at is not None})
            return removed.rowcount, audit.rowcount
