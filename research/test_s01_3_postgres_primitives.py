"""Scratch locking and uniqueness probes; not application policy or schema."""

import asyncio
import os
import time

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.app.postgres import dispose, load_managed_postgres, transaction
from scripts import dev

pytestmark = pytest.mark.skipif(
    os.getenv("KS_RAG_RUN_S012") != "1", reason="requires the managed serial PostgreSQL test slot"
)


@pytest.fixture
def settings(monkeypatch):
    with dev.isolated_postgres() as (target, profile):
        for key, value in dev.postgres_environment(True, target, profile).items():
            if key.startswith("RAG_"):
                monkeypatch.setenv(key, value)
        yield load_managed_postgres()


def test_exact_key_uniqueness(settings):
    async def probe():
        engine = settings.engine()
        try:
            async with transaction(engine) as conn:
                await conn.execute(text('CREATE TABLE scratch_keys (k text COLLATE "C" PRIMARY KEY)'))
                await conn.execute(text("INSERT INTO scratch_keys VALUES ('alex-01'),('alex_01'),('007')"))
                with pytest.raises(IntegrityError) as duplicate:
                    async with conn.begin_nested():
                        await conn.execute(text("INSERT INTO scratch_keys VALUES (:key)"), {"key": "ALEx-01".lower()})
                assert duplicate.value.orig.sqlstate == "23505"
                assert (await conn.scalars(text("SELECT k FROM scratch_keys ORDER BY k"))).all() == [
                    "007", "alex-01", "alex_01",
                ]
        finally:
            await dispose(engine)

    asyncio.run(probe())


@pytest.mark.parametrize("first,expected", [("commit", 0), ("rollback", 1), ("expiry", 0)])
def test_conditional_claim_order(settings, first, expected):
    async def probe():
        engine = settings.engine()
        entered = asyncio.get_running_loop().create_future()
        lock = text("SELECT k FROM scratch_claim WHERE k = 1 FOR UPDATE")
        claim = text("""UPDATE scratch_claim SET used = true
                        WHERE k = 1 AND NOT used AND deadline > clock_timestamp() RETURNING k""")

        async def waiter():
            async with transaction(engine) as conn:
                entered.set_result(await conn.scalar(text("SELECT pg_backend_pid()")))
                await conn.execute(lock)
                return len((await conn.execute(claim)).all())

        try:
            async with transaction(engine) as conn:
                await conn.execute(text("CREATE TABLE scratch_claim (k int PRIMARY KEY, used bool, deadline timestamptz)"))
                await conn.execute(text("""INSERT INTO scratch_claim VALUES
                    (1, false, clock_timestamp() + (:seconds * interval '1 second'))"""),
                    {"seconds": 3 if first == "expiry" else 30})
            async with engine.connect() as conn:
                async with conn.begin() as writer:
                    await conn.execute(lock)
                    pid = await conn.scalar(text("SELECT pg_backend_pid()"))
                    if first != "expiry":
                        assert len((await conn.execute(claim)).all()) == 1
                    task = asyncio.create_task(waiter())
                    try:
                        waiter_pid = await asyncio.wait_for(entered, timeout=3)
                        until = time.monotonic() + 2
                        while not await conn.scalar(text("SELECT :writer = ANY(pg_blocking_pids(:waiter))"),
                                                    {"writer": pid, "waiter": waiter_pid}):
                            assert time.monotonic() < until, "waiter never blocked on writer"
                            await asyncio.sleep(.01)
                        if first == "expiry":
                            assert await conn.scalar(text("SELECT deadline > clock_timestamp() FROM scratch_claim"))
                            await conn.execute(text("""SELECT pg_sleep(GREATEST(0, extract(epoch FROM
                                deadline - clock_timestamp())) + 0.02) FROM scratch_claim"""))
                        if first == "rollback":
                            await writer.rollback()
                        else:
                            await writer.commit()
                        assert await asyncio.wait_for(task, timeout=4) == expected
                    finally:
                        if not task.done():
                            task.cancel()
                            await asyncio.gather(task, return_exceptions=True)
            async with transaction(engine) as conn:
                assert (await conn.scalar(text("SELECT used FROM scratch_claim"))) is (first != "expiry")
        finally:
            await dispose(engine)

    asyncio.run(probe())


@pytest.mark.parametrize("first,expected_owner", [("commit", "first"), ("rollback", "waiter")])
def test_concurrent_canonical_key_inserts(settings, first, expected_owner):
    raw_first, raw_waiter = "RACE-01", "Race-01"
    first_key, waiter_key = raw_first.lower(), raw_waiter.lower()
    assert raw_first != raw_waiter
    assert first_key == waiter_key == "race-01"

    async def probe():
        engine = settings.engine()
        entered = asyncio.get_running_loop().create_future()
        insert = text("INSERT INTO scratch_keys VALUES (:key, :marker)")

        async def waiter():
            try:
                async with transaction(engine) as conn:
                    entered.set_result(await conn.scalar(text("SELECT pg_backend_pid()")))
                    await conn.execute(insert, {"key": waiter_key, "marker": "waiter"})
            except IntegrityError as error:
                return error.orig.sqlstate
            return "committed"

        try:
            async with transaction(engine) as conn:
                await conn.execute(text('CREATE TABLE scratch_keys (k text COLLATE "C" PRIMARY KEY, marker text)'))
            async with engine.connect() as conn:
                async with conn.begin() as writer:
                    await conn.execute(insert, {"key": first_key, "marker": "first"})
                    pid = await conn.scalar(text("SELECT pg_backend_pid()"))
                    task = asyncio.create_task(waiter())
                    try:
                        waiter_pid = await asyncio.wait_for(entered, timeout=3)
                        until = time.monotonic() + 2
                        while not await conn.scalar(text("SELECT :writer = ANY(pg_blocking_pids(:waiter))"),
                                                    {"writer": pid, "waiter": waiter_pid}):
                            assert time.monotonic() < until, "no concurrent unique index wait"
                            await asyncio.sleep(.01)
                        if first == "rollback":
                            await writer.rollback()
                        else:
                            await writer.commit()
                        assert await asyncio.wait_for(task, timeout=4) == ("23505" if first == "commit" else "committed")
                    finally:
                        if not task.done():
                            task.cancel()
                            await asyncio.gather(task, return_exceptions=True)
            async with transaction(engine) as conn:
                assert (await conn.execute(text("SELECT k, marker FROM scratch_keys"))).all() == [
                    ("race-01", expected_owner),
                ]
        finally:
            await dispose(engine)

    asyncio.run(probe())
