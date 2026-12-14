import asyncio

from scripts.s01_1_postgres_probe import prove


def test_postgres_access_and_migration_recovery_probe():
    asyncio.run(prove())
