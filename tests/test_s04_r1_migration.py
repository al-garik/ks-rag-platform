"""Rehearse the packaged R1 conversion on isolated PostgreSQL."""

import re
import subprocess
from dataclasses import replace
from shutil import copyfile
from pathlib import Path
from uuid import UUID

import anyio
import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from backend.app import migrate
from backend.app.postgres import load_managed_postgres
from scripts import dev
from backend.app.model_registry.capacity import configured_caps, scope_keys
from backend.app.model_registry.runtime_migration import CUTOVER_GRACE_MS, R1_SCHEMA
from backend.app.schema import migration_config
from test_identity_postgres import pytestmark, target  # noqa: F401


def predecessor_config(directory):
    versions = directory / 'versions'
    versions.mkdir(parents=True)
    config = migration_config()
    root = Path(config.get_main_option('script_location'))
    copyfile(root / 'env.py', directory / 'env.py')
    for path in (root / 'versions').glob('*.py'):
        if path.name[:3].isdigit() and 1 <= int(path.name[:3]) <= 20:
            copyfile(path, versions / path.name)
    config.set_main_option('script_location', str(directory))
    return config


def rollback_conversion(context):
    original = command.upgrade

    def fail(config, revision):
        original(config, revision)
        raise RuntimeError('fixture rollback after conversion')

    context.setattr(command, 'upgrade', fail)


async def rehearse_backup_restore(target, snapshot, expected, monkeypatch):
    container, _ = target[2]
    source = target[0].database
    assert re.fullmatch(r's012_[0-9a-f]{32}', source)
    dump = subprocess.run(['docker', 'exec', container, 'sh', '-c',
        'exec pg_dump -Fc -U "$POSTGRES_USER" --no-owner --no-acl "$1"', 'dump', source],
        capture_output=True, timeout=30)
    assert dump.returncode == 0 and 0 < len(dump.stdout) < 1024 * 1024
    with dev.isolated_postgres() as (target_db, profile), monkeypatch.context() as environment:
        assert target_db == target[2]
        for name, value in dev.postgres_environment(True, target_db, profile).items():
            if name.startswith('RAG_'):
                environment.setenv(name, value)
        restored = load_managed_postgres()
        assert re.fullmatch(r's012_[0-9a-f]{32}', restored.database) and restored.database != source
        restore = subprocess.run(['docker', 'exec', '-i', container, 'sh', '-c',
            'exec pg_restore -U "$POSTGRES_USER" --role="$1" --exit-on-error --no-owner --no-acl -d "$1"',
            'restore', restored.database], input=dump.stdout, capture_output=True, timeout=30)
        assert restore.returncode == 0  # Do not print dump data or driver diagnostics.
        engine = restored.engine(migration=True)
        try:
            async with engine.begin() as db:
                assert await db.scalar(text('SELECT version_num FROM alembic_version')) == 's045d_resource_capacity'
                assert await snapshot(db) == expected
            await migrate.upgrade(restored, migration_config())
            async with engine.begin() as db:
                assert await db.scalar(text('SELECT version_num FROM alembic_version')) == R1_SCHEMA
                assert await snapshot(db) == expected
        finally:
            await engine.dispose()


@pytest.mark.parametrize('previous', ['s045d_activation_evidence', 's045d_resource_capacity', None])
def test_staged_conversion_preserves_history_and_exact_policy(target, tmp_path, previous, monkeypatch):
    staged = migration_config()
    predecessor = predecessor_config(tmp_path / 'predecessor')

    async def run():
        engine = target[0].engine(migration=True)
        config = predecessor
        protected = ('identity_account', 'identity_installation', 'identity_team', 'identity_session', 'identity_membership', 'identity_credential', 'identity_entry_proof',
                     'model_capacity_pool', 'model_endpoint', 'model_endpoint_revision', 'model_endpoint_credential',
                     'model_registration', 'model_registration_revision', 'model_binding', 'model_binding_revision',
                     'model_egress_approval', 'model_gateway_operation', 'model_gateway_reservation')
        current = 's045d_resource_capacity'
        actor, one, two, effect, attempt, pool, unsent, model, binding, stale, revoked, quarantined = [
            f'00000000-0000-4000-8000-0000000000{i:02d}' for i in range(1, 13)]

        def baseline(db):
            config.attributes['connection'] = db
            try:
                command.upgrade(config, previous)
            finally:
                config.attributes.pop('connection', None)

        async def snapshot(db):
            result = {}
            for table in protected:
                remove = (' - ARRAY[\'r1_marked_at\',\'r1_state\']' if table == 'model_gateway_operation' else
                          " - 'concurrency_cap'" if table == 'model_registration_revision' else
                          " - 'r1_dialect_from_version'" if table == 'model_binding_revision' else '')
                result[table] = await db.scalar(text(f'SELECT jsonb_agg(row ORDER BY row) FROM '
                    f'(SELECT to_jsonb(t){remove} AS row FROM {table} AS t) q'))
            return result

        try:
            if previous:
                async with engine.begin() as db:
                    await db.run_sync(baseline)
                    fixtures = (
                        f"INSERT INTO identity_account (id,login,platform_role) VALUES ('{actor}','r1-fixture','admin')",
                        f"INSERT INTO identity_credential (account_id,phc) VALUES ('{actor}','fixture PHC envelope')",
                        f"INSERT INTO identity_team (id,name) VALUES ('{one}','Synthetic team')",
                        f"INSERT INTO identity_membership VALUES ('{one}','{actor}')",
                        f"""INSERT INTO identity_session (digest,account_id,auth_epoch,csrf,idle_until,absolute_until,fresh_until)
                            VALUES (decode(repeat('01',32),'hex'),'{actor}',0,repeat('s',43), clock_timestamp()+interval '1 hour',
                                clock_timestamp()+interval '2 hours',clock_timestamp()+interval '10 minutes')""",
                        f"""INSERT INTO identity_entry_proof (id,purpose,digest,issuer_id,assigned_role,team_id,issued_at,expires_at)
                            VALUES ('{two}','invite',decode(repeat('02',32),'hex'),'{actor}','user','{one}',clock_timestamp(),
                                clock_timestamp()+interval '1 hour')""",
                        f"INSERT INTO model_capacity_pool (id,name,description,concurrency_cap,enabled,version) VALUES ('{pool}','Fixture pool','',2,true,1)",
                        f"""INSERT INTO model_endpoint (id,version,trust_revoked,quarantined) VALUES
                            ('{one}',1,false,false),('{two}',2,false,false),('{stale}',2,false,false),
                            ('{revoked}',1,true,false),('{quarantined}',1,false,true)""",
                        f"INSERT INTO model_endpoint_credential VALUES ('{one}',1,'current',1,'{actor}',decode(repeat('00',12),'hex'),decode(repeat('11',20),'hex'))",
                        f"""INSERT INTO model_endpoint_revision (endpoint_id,version,actor_id,concurrency_cap,
                            credential_version,credential_action,config,pool_id) VALUES
                            ('{one}',1,'{actor}',2,1,'replace','{{"base_url":"http://fixture.invalid/one","trust":"local","auth":"bearer"}}','{pool}'),
                            ('{two}',1,'{actor}',3,NULL,'unchanged','{{"base_url":"http://fixture.invalid/two","trust":"local","auth":"none"}}',NULL),
                            ('{two}',2,'{actor}',3,NULL,'unchanged','{{"base_url":"http://fixture.invalid/drift","trust":"local","auth":"none"}}',NULL)""",
                        f"""INSERT INTO model_endpoint_revision (endpoint_id,version,actor_id,concurrency_cap,
                            credential_action,config) SELECT id,v.version,'{actor}',1,'unchanged',
                            '{{"base_url":"http://fixture.invalid/blocked","trust":"local","auth":"none"}}'::jsonb
                            FROM model_endpoint CROSS JOIN generate_series(1,2) AS v(version)
                            WHERE id IN ('{stale}','{revoked}','{quarantined}') AND v.version <= model_endpoint.version""",
                        f"""INSERT INTO model_egress_approval (endpoint_id,endpoint_version,base_url,trust,auth,forwarding,networks)
                            VALUES ('{one}',1,'http://fixture.invalid/one','local','bearer','local-only',ARRAY['192.0.2.0/24']::cidr[]),
                                   ('{two}',2,'http://fixture.invalid/two','local','none','local-only',ARRAY['192.0.2.0/24']::cidr[]),
                                   ('{stale}',1,'http://fixture.invalid/blocked','local','none','local-only',ARRAY['192.0.2.0/24']::cidr[]),
                                   ('{revoked}',1,'http://fixture.invalid/blocked','local','none','local-only',ARRAY['192.0.2.0/24']::cidr[]),
                                   ('{quarantined}',1,'http://fixture.invalid/blocked','local','none','local-only',ARRAY['192.0.2.0/24']::cidr[])""",
                        f"INSERT INTO model_registration (id,version) VALUES ('{model}',1)",
                        f"INSERT INTO model_registration_revision (id,version,actor_id,name,provider_model_id) VALUES ('{model}',1,'{actor}','Fixture','alias')",
                        f"INSERT INTO model_binding (id,version,model_id) VALUES ('{binding}',1,'{model}')",
                        f"""INSERT INTO model_binding_revision (id,version,actor_id,endpoint_id,operation,adapter_id,adapter_version,path,settings,pool_id)
                            VALUES ('{binding}',1,'{actor}','{one}','chat','openai-chat',1,'chat/completions','{{}}','{pool}')""",
                        f"""INSERT INTO model_gateway_operation (id,actor_id,pin,approval,probe,expires_at,attempt_id,sender_id,authorized_at)
                            VALUES ('{effect}','{actor}','{{}}','{{}}','basic',clock_timestamp(),'{attempt}','{actor}',clock_timestamp()),
                                   ('{unsent}','{actor}','{{}}','{{}}','basic',clock_timestamp(),NULL,NULL,NULL)""",
                        f"INSERT INTO model_gateway_reservation VALUES ('{attempt}','endpoint','{one}'),('{attempt}','pool','{pool}')",
                    )
                    for statement in fixtures:
                        await db.execute(text(statement))
                    if previous != current:
                        await db.execute(text(f"INSERT INTO model_gateway_reservation VALUES ('{attempt}','global','{actor}')"))
                    before = await snapshot(db)
                await migrate.upgrade(target[0], config)
                async with engine.begin() as db:
                    assert await db.scalar(text('SELECT version_num FROM alembic_version')) == current
                    assert await snapshot(db) == before
            if previous is not None:
                with pytest.raises(migrate.PreviewMaintenanceRequired):
                    await migrate.upgrade(target[0], staged, managed_preview=True)
                with pytest.raises(migrate.PreviewMaintenanceRequired):
                    await migrate.upgrade(replace(target[0], isolated_test=False), staged)
                async with engine.begin() as db:
                    assert await db.scalar(text('SELECT version_num FROM alembic_version')) == current
                    assert await snapshot(db) == before
            if previous == current:
                await rehearse_backup_restore(target, snapshot, before, monkeypatch)
                with monkeypatch.context() as fault:
                    rollback_conversion(fault)
                    with pytest.raises(RuntimeError, match='fixture rollback after conversion'):
                        await migrate.upgrade(target[0], migration_config())
                async with engine.begin() as db:
                    assert await db.scalar(text('SELECT version_num FROM alembic_version')) == current
                    assert await db.scalar(text("SELECT to_regclass('model_capacity_ticket')")) is None
                    assert await snapshot(db) == before
            await migrate.upgrade(target[0], staged)
            async with engine.begin() as db:
                assert await db.scalar(text('SELECT version_num FROM alembic_version')) == R1_SCHEMA
                if previous is None:
                    assert await db.scalar(text('SELECT count(*) FROM model_connection_policy')) == 0
                    assert await db.scalar(text('SELECT count(*) FROM model_capacity_ticket')) == 0
                else:
                    assert await snapshot(db) == before
                    policies = (await db.execute(text('''SELECT p.endpoint_id,p.policy_id,a.approval_id,
                        (p.base_url,p.trust,p.auth,p.forwarding,p.networks) =
                        (a.base_url,a.trust,a.auth,a.forwarding,a.networks) AS exact
                        FROM model_connection_policy p JOIN model_egress_approval a
                        ON (p.endpoint_id,p.imported_revision)=(a.endpoint_id,a.endpoint_version)'''))).all()
                    assert [(str(row.endpoint_id), row.policy_id == row.approval_id, row.exact) for row in policies] == [(one, True, True)]
                    states = (await db.execute(text('SELECT id::text,r1_state FROM model_gateway_operation ORDER BY id'))).all()
                    assert states == [(effect, 'unknown'), (unsent, 'closed-unsent')]
                    grace = (await db.execute(text('''SELECT id::text,resources, dispatch_until=enqueued_at,
                        extract(epoch FROM release_until-dispatch_until)*1000 FROM model_capacity_ticket'''))).one()
                    assert grace == (attempt, ['endpoint:' + one, 'pool:' + pool], True, CUTOVER_GRACE_MS)
                    keys = scope_keys(UUID(one), UUID(model), (UUID(pool), UUID(pool)))
                    assert await configured_caps(db, keys) == {f'endpoint:{one}': 2, f'pool:{pool}': 2}
                    await db.execute(text('UPDATE model_registration_revision SET concurrency_cap=3'))
                    assert await configured_caps(db, keys) == {f'endpoint:{one}': 2, f'pool:{pool}': 2, f'model:{model}': 3}
                    await db.execute(text('UPDATE model_endpoint_revision SET concurrency_cap=NULL WHERE endpoint_id=:id'),
                                     {'id': UUID(one)})
                    await db.execute(text('UPDATE model_capacity_pool SET enabled=false'))
                    assert await configured_caps(db, keys) == {f'model:{model}': 3}

            for statement in (
                "UPDATE model_gateway_operation SET code='fixture-invalid-write'",
                'INSERT INTO model_gateway_reservation SELECT * FROM model_gateway_reservation WHERE false',
                'DELETE FROM model_gateway_reconciliation WHERE false',
                'UPDATE model_egress_approval SET networks=networks WHERE false',
            ):
                with pytest.raises(DBAPIError, match='superseded model runtime'):
                    async with engine.begin() as db:
                        await db.execute(text(statement))
            with pytest.raises(IntegrityError, match='model_capacity_ticket'):
                async with engine.begin() as db:
                    await db.execute(text("""INSERT INTO model_capacity_ticket
                        (id,worker,actor,resources,enqueued_at,queue_until,execute_ms,dispatch_until)
                        VALUES (gen_random_uuid(),gen_random_uuid(),gen_random_uuid(),ARRAY['C'],
                            statement_timestamp(),statement_timestamp() + interval '1 second',1,statement_timestamp())"""))
        finally:
            await engine.dispose()

    anyio.run(run)
