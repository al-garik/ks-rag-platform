"""Verify the frozen six saved routes with the same application Gateway.

No network service, browser session, migration, fallback, or record changes
except the normal managed admission lifecycle. No raw provider data is printed.
"""

import argparse
import asyncio
import json
import os

from sqlalchemy import text

from backend.app.main import create_app
from backend.app.model_registry.preview_probe import frozen_results
from backend.app.model_registry.r1_frozen_inventory import check_predecessor
from backend.app.model_registry.runtime_migration import R1_SCHEMA
from backend.app.postgres import load_managed_postgres
from backend.app.schema import migration_config, schema_head
from scripts import dev


async def verify(preflight, maintenance=False):
    ledger = dev.read_ledger()
    target = dev.managed_postgres(dev.DEV_PROJECT)
    if maintenance:
        record = dev.maintenance_backend(ledger, target)
        if record.get('stage') != 'migrated':
            raise RuntimeError('preview-migration-not-confirmed')
    else:
        record = ledger.get('processes', {}).get('backend')
        if not record or record.get('postgres_target') != list(target) or not record.get('identity_origin'):
            raise RuntimeError('preview-database-not-owned')
        if not (dev.identity_matches(record) or dev.reconcile_process_identity(record)):
            raise RuntimeError('preview-backend-not-owned')
    fingerprint = dev.r1_fingerprint()
    if os.environ.get('RAG_IDENTITY_QUARANTINE', '0') != '0':
        raise RuntimeError('preview-identity-quarantined')
    env = dev.postgres_environment(False, target)
    env.update(RAG_IDENTITY_PROFILE='managed-dev', RAG_IDENTITY_ORIGIN=record['identity_origin'], RAG_IDENTITY_QUARANTINE='0')
    if not preflight:
        custody = dev.preview_custody_environment()
        if custody != record.get('preview_custody', {}):
            raise RuntimeError('preview-custody-configuration-changed')
        env.update(custody)
    os.environ.clear()
    os.environ.update(env)
    if preflight:
        engine = load_managed_postgres().engine(pool_size=1)
        try:
            async with engine.begin() as db:
                await db.execute(text('SET TRANSACTION READ ONLY'))
                await db.run_sync(check_predecessor, fingerprint)
        finally:
            await engine.dispose()
        print(json.dumps({'inventory': 'matches-frozen-scope', 'sent': 0}), flush=True)
        return
    if schema_head(migration_config()) != R1_SCHEMA:
        raise RuntimeError('managed-runtime-not-installed')
    app = create_app()
    async with app.router.lifespan_context(app):
        state = app.state.identity
        if state is None:
            raise RuntimeError('preview-authority-unavailable')
        async for result in frozen_results(state, fingerprint):
            print(json.dumps(result), flush=True)
            if result['result'] != 'verified':
                raise RuntimeError('unexpected-saved-route-result')
    if maintenance:
        record['stage'] = 'live-verified'
        dev.write_ledger(ledger)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    mode = args.add_mutually_exclusive_group()
    mode.add_argument('--preflight', action='store_true', help='read-only against the unchanged predecessor; sends no probes')
    mode.add_argument('--during-maintenance', action='store_true', help='verify the managed Gateway after migration but before restarting the preview backend')
    options = args.parse_args()
    try:
        if options.preflight:
            asyncio.run(verify(True))
        else:
            with dev.lifecycle_lock():
                asyncio.run(verify(False, maintenance=options.during_maintenance))
    except Exception as error:
        print(json.dumps({'result': 'blocked', 'category': type(error).__name__}), flush=True)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
