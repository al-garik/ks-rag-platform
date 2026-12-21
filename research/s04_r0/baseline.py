"""Read-only proof of the existing managed preview baseline; emits aggregate evidence only."""

import argparse
import asyncio
import json
from pathlib import Path

from sqlalchemy import text

from backend.app.postgres import load_managed_postgres
from scripts import dev


async def inspect():
    import os

    env = dev.postgres_environment(False, dev.managed_postgres(dev.DEV_PROJECT))
    os.environ.clear()
    os.environ.update(env)
    engine = load_managed_postgres().engine(pool_size=1)
    try:
        async with engine.begin() as db:
            await db.execute(text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
            revision = await db.scalar(text('SELECT version_num FROM alembic_version'))
            tables = (await db.execute(text("""SELECT tablename FROM pg_tables
                WHERE schemaname='public' AND (tablename LIKE 'identity_%' OR tablename LIKE 'model_%')
                ORDER BY tablename"""))).scalars().all()
            # Hash in the DB. Neither row values nor internal digests are returned to output.
            summary = {}
            for table in tables:
                if not table.replace('_', '').isalnum():
                    raise RuntimeError('unexpected-table-name')
                result = (await db.execute(text(f'''SELECT count(*), encode(sha256(convert_to(coalesce(
                    string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') FROM (
                    SELECT encode(sha256(convert_to(to_jsonb(row)::text, 'UTF8')), 'hex') AS digest
                    FROM public."{table}" AS row) AS hashes'''))).one()
                summary[table] = tuple(result)
            return revision, summary
    finally:
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compare', type=Path, help='Compare after upgrade with a local, access-restricted aggregate snapshot')
    parser.add_argument('--snapshot', type=Path, help='Write only aggregate one-way fingerprints in an ignored owner-only file')
    args = parser.parse_args()
    revision, summary = asyncio.run(inspect())
    if args.snapshot:
        import os

        with os.fdopen(os.open(args.snapshot, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600), 'w') as stream:
            json.dump(summary, stream)
    counts = {key: summary[key][0] for key in ('identity_account', 'model_endpoint', 'model_endpoint_credential', 'model_binding')}
    matches = args.compare is None or json.loads(args.compare.read_text()) == {key: list(value) for key, value in summary.items()}
    print(json.dumps({'revision': revision, 'tables': len(summary), 'counts': counts, 'equal_to_snapshot': matches if args.compare else None}))
    return 0 if matches else 1


if __name__ == '__main__':
    raise SystemExit(main())
