"""Atomic, bounded token buckets. No credential work while these locks are held."""

import hashlib
import hmac
import math
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from .crypto import Unavailable


@dataclass(frozen=True)
class Axis:
    name: str
    burst: int
    refill: float  # Tokens / second.
    capacity: int  # Exact keys; one additional shared overflow key.


# Floors and bursts are deliberately shared across workers, including unknown users.
AXES = {
    "login": (Axis("global", 40, 5, 0), Axis("source", 25, 2, 512),
              Axis("pair", 6, 1 / 20, 2048), Axis("login", 12, 1 / 20, 1024)),
    "setup": (Axis("global", 8, 1 / 4, 0), Axis("source", 4, 1 / 10, 128),
              Axis("pair", 4, 1 / 10, 256), Axis("login", 6, 1 / 10, 128)),
    "fresh": (Axis("global", 20, 2, 0), Axis("source", 20, 1, 512),
              Axis("pair", 6, 1 / 20, 2048), Axis("login", 12, 1 / 20, 1024)),
    "invite": (Axis("global", 16, 1, 0), Axis("source", 10, 1 / 4, 256),
               Axis("pair", 6, 1 / 10, 512), Axis("login", 12, 1 / 10, 256)),
    "recovery": (Axis("global", 12, 1 / 2, 0), Axis("source", 8, 1 / 6, 256),
                 Axis("pair", 5, 1 / 12, 512), Axis("login", 10, 1 / 12, 256)),
    "invalid-proof": (Axis("global", 20, 2, 0), Axis("source", 10, 1 / 4, 256)),
    "issue": (Axis("global", 24, 1, 0), Axis("source", 12, 1 / 4, 256),
              Axis("login", 12, 1 / 4, 256)),
}
TTL_SECONDS = 600  # Longer than the time it takes any bucket to refill.
CLEANUP_BATCH = 32
NAMESPACE = b"ks-rag/identity/pressure/v1\x00"


async def reserve(connection: AsyncConnection, lane: str, secret: bytes, source: str, login: str) -> int:
    """Return 0 for admission, otherwise a coarse retry delay. Caller commits before KDF."""
    if await connection.scalar(text("SELECT lane FROM identity_limit_lane WHERE lane = :lane FOR UPDATE"), {"lane": lane}) is None:
        raise Unavailable
    now = await connection.scalar(text("SELECT clock_timestamp()"))
    await connection.execute(text("""
        WITH expired AS (
            SELECT axis, key FROM identity_pressure WHERE lane = :lane
              AND touched < CAST(:now AS timestamptz) - make_interval(secs => :ttl)
            ORDER BY touched LIMIT :batch
        )
        DELETE FROM identity_pressure p USING expired e
        WHERE p.lane = :lane AND p.axis = e.axis AND p.key = e.key
    """), {"lane": lane, "now": now, "ttl": TTL_SECONDS, "batch": CLEANUP_BATCH})
    values = {"global": "", "source": source, "pair": f"{source}\x00{login}", "login": login}
    read = text("SELECT credit, touched FROM identity_pressure WHERE lane = :lane AND axis = :axis AND key = :key")
    update = text("""
        INSERT INTO identity_pressure(lane, axis, key, credit, touched) VALUES (:lane, :axis, :key, :credit, :now)
        ON CONFLICT(lane, axis, key) DO UPDATE SET credit = excluded.credit, touched = excluded.touched
    """)
    updates = []
    wait = 0
    for axis in AXES[lane]:
        key = (hmac.digest(secret, NAMESPACE + f"{lane}\x00{axis.name}\x00{values[axis.name]}".encode("ascii"),
                           hashlib.sha256) if axis.capacity else b"")
        params = {"lane": lane, "axis": axis.name, "key": key}
        row = (await connection.execute(read, params)).one_or_none()
        if row is None and axis.capacity:
            count = await connection.scalar(text("""
                SELECT count(*) FROM identity_pressure WHERE lane = :lane AND axis = :axis AND key <> :empty
            """), {"lane": lane, "axis": axis.name, "empty": b""})
            overflow = (await connection.execute(read, {**params, "key": b""})).one_or_none()
            # While shared overflow credit is depleted, untracked keys stay
            # charged there even if TTL cleanup just opened an exact slot.
            if count >= axis.capacity or (overflow is not None and
                    overflow.credit + max(0, (now - overflow.touched).total_seconds()) * axis.refill < axis.burst):
                params["key"] = b""
                row = overflow
        touched = now if row is None else max(now, row.touched)
        credit = axis.burst if row is None else min(axis.burst, row.credit + (touched - row.touched).total_seconds() * axis.refill)
        if credit < 1:
            wait = max(wait, math.ceil((1 - credit) / axis.refill))
        updates.append({**params, "now": touched, "credit": credit - 1})
    if wait:
        # Avoid precision/account details in retry headers; clients can jitter these bands.
        return 1 if wait == 1 else 5 if wait <= 5 else 20
    await connection.execute(update, updates)
    return 0
