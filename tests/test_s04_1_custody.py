"""Finite synthetic custody proof. DDL and backup tooling are fixture-only."""

import asyncio
import hmac
import os
import re
import subprocess
import sys
import traceback
from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from backend.app.postgres import dispose, load_managed_postgres, transaction
from scripts import dev
from scripts.s04_1_custody import CredentialRef, Custody, CustodyError, Envelope

IDENTITY = UUID(int=1)
OLD, NEW = UUID(int=2), UUID(int=3)
REFS = (CredentialRef(IDENTITY, 1), CredentialRef(IDENTITY, 2))
VALUES = ('synthetic credential v1, \u041f\u0440\u0438\u0432\u0435\u0442  '.encode(), b'synthetic replacement v2')
TABLE = 's041_envelope'


def provision(path):
    # Synthetic key generation belongs to test setup, never to custody load/write.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as file:
        file.write(os.urandom(32))
    path.chmod(0o400)
    return path


def require_value(actual, expected):
    if not hmac.compare_digest(actual, expected):
        pytest.fail('synthetic credential bytes mismatch', pytrace=False)


def flip(value):
    return bytes([value[0] ^ 1]) + value[1:]


def test_bound_envelope_and_sanitized_failure(tmp_path, caplog, capsys):
    key_file = provision(tmp_path / 'synthetic-key-path-marker')
    wrong_file = provision(tmp_path / 'synthetic-wrong-key')
    custody = Custody({OLD: key_file, NEW: key_file})  # Deliberately alias key bytes to isolate key-ID AAD.
    ref = REFS[0]
    envelope = custody.seal(ref, OLD, VALUES[0])
    require_value(custody.open(ref, envelope), VALUES[0])
    assert custody.seal(ref, OLD, VALUES[0]) != envelope

    auth = 'credential authentication failed'
    unavailable = 'credential key unavailable'
    missing = tmp_path / 'synthetic-missing-key-path-marker'
    checks = (
        (auth, lambda: custody.open(ref, replace(envelope, ciphertext=flip(envelope.ciphertext)))),
        (auth, lambda: custody.open(ref, replace(envelope, nonce=flip(envelope.nonce)))),
        (auth, lambda: custody.open(ref, replace(envelope, ciphertext=envelope.ciphertext[:16]))),
        (auth, lambda: custody.open(ref, replace(envelope, key_id=NEW))),
        (auth, lambda: custody.open(REFS[1], envelope)),
        (auth, lambda: custody.open(replace(ref, identity=uuid4()), envelope)),
        (auth, lambda: Custody({OLD: wrong_file}).open(ref, envelope)),
        (unavailable, lambda: Custody({}).open(ref, envelope)),
        (unavailable, lambda: Custody({}).seal(ref, OLD, VALUES[0])),
        (unavailable, lambda: Custody({OLD: missing})),
        ('credential reference is invalid', lambda: custody.open(replace(ref, version=0), envelope)),
        ('credential payload is invalid', lambda: custody.seal(ref, OLD, b'')),
    )
    for message, call in checks:
        with pytest.raises(CustodyError, match=f'^{message}$') as error:
            call()
        assert error.value.__cause__ is error.value.__context__ is None
        formatted = ''.join(traceback.format_exception(error.value))
        if any(marker in formatted for marker in (str(key_file), str(missing), VALUES[0].decode())):
            pytest.fail('custody failure diagnostic leaked fixture data', pytrace=False)
    assert not missing.exists()
    assert repr(envelope) == f'Envelope(key_id={OLD!r})'
    assert not caplog.records
    assert capsys.readouterr() == ('', '')


def test_key_file_admission_does_not_create_or_modify(tmp_path):
    short = tmp_path / 'short'
    short.write_bytes(b'')
    short.chmod(0o400)
    long = tmp_path / 'long'
    long.write_bytes(bytes(33))
    long.chmod(0o400)
    broad = provision(tmp_path / 'broad')
    broad.chmod(0o644)
    link = tmp_path / 'symlink'
    link.symlink_to(provision(tmp_path / 'valid'))
    fifo = tmp_path / 'fifo'
    os.mkfifo(fifo, 0o600)
    for invalid in (short, long, broad, link, fifo, tmp_path):
        with pytest.raises(CustodyError, match='^credential key unavailable$'):
            Custody({OLD: invalid})
    assert short.stat().st_size == 0
    assert long.stat().st_size == 33
    assert broad.stat().st_mode & 0o777 == 0o644


async def read(conn, ref, *, lock=False):
    sql = f'SELECT key_id, nonce, ciphertext FROM {TABLE} WHERE identity=:identity AND version=:version'
    row = (await conn.execute(text(sql + (' FOR UPDATE' if lock else '')), vars(ref))).one_or_none()
    if row is None:
        raise CustodyError('credential envelope unavailable')
    # Textual SQL returns asyncpg's UUID subclass; normalize at the DB boundary.
    return Envelope(UUID(bytes=row.key_id.bytes), row.nonce, row.ciphertext)


async def write(conn, ref, env, *, create=False):
    if create:
        sql = f'INSERT INTO {TABLE} (identity, version, key_id, nonce, ciphertext) VALUES (:identity, :version, :key_id, :nonce, :ciphertext)'
    else:
        sql = f'UPDATE {TABLE} SET key_id=:key_id, nonce=:nonce, ciphertext=:ciphertext WHERE identity=:identity AND version=:version'
    await conn.execute(text(sql), {**vars(ref), **vars(env)})


async def rotate(conn, ref, custody):
    env = await read(conn, ref, lock=True)
    plaintext = custody.open(ref, env)  # Authenticate even an already-rotated row.
    if env.key_id == NEW:
        return False
    await write(conn, ref, custody.seal(ref, NEW, plaintext))
    return True


def restart(env, key_files, operation):
    result = subprocess.run(
        [sys.executable, '-m', 'test_s04_1_custody', operation, *(str(p) for p in key_files)],
        env={**env, 'KS_RAG_RUN_S012': os.environ['KS_RAG_RUN_S012'],
             'PYTHONPATH': os.pathsep.join(map(str, (dev.ROOT, Path(__file__).parent)))},
        capture_output=True, timeout=30, cwd=dev.ROOT,
    )
    # Do not forward arbitrary child stderr or stdout.
    if result.returncode or result.stdout != b'custody worker passed\n' or result.stderr:
        safe = re.fullmatch(rb'custody error: ([A-Za-z0-9_]{1,60})\n', result.stderr)
        kind = safe[1].decode('ascii') if safe else 'no classified failure'
        pytest.fail(f'custody worker {operation} failed (status {result.returncode}; {kind})', pytrace=False)


def postgres_tool(container, tool, args, data=None):
    commands = {
        'pg_dump': 'exec pg_dump -U "$POSTGRES_USER" "$@"',
        'pg_restore': 'exec pg_restore -U "$POSTGRES_USER" "$@"',
    }
    result = subprocess.run(
        ['docker', 'exec', '-i', container, 'sh', '-c', commands[tool], tool, *args],
        input=data, capture_output=True, timeout=30,
    )
    if result.returncode:
        pytest.fail(f'isolated PostgreSQL {tool} failed', pytrace=False)
    return result.stdout


@pytest.mark.skipif(os.environ.get('KS_RAG_RUN_S012') != '1', reason='requires managed test slot')
def test_postgres_restart_rotation_and_paired_restore(tmp_path, monkeypatch):
    keys = tmp_path / 'keys'
    keys.mkdir(mode=0o700)
    old_file, new_file = (provision(keys / name) for name in ('old', 'new'))
    backup = tmp_path / 'protected-key-backup'
    backup.mkdir(mode=0o700)
    backup_file = backup / 'old'
    with os.fdopen(
        os.open(backup_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400), 'wb',
    ) as file:
        file.write(old_file.read_bytes())

    with dev.isolated_postgres() as (target, profile):
        env = dev.postgres_environment(True, target, profile)
        for name in ('RAG_DEV_MODE', 'RAG_TEST_MODE', 'RAG_POSTGRES_HOST', 'RAG_TEST_POSTGRES_PROFILE'):
            monkeypatch.setenv(name, env[name])
        source = load_managed_postgres()

        async def create():
            engine = source.engine()
            try:
                async with transaction(engine) as conn:
                    await conn.execute(text(f'''CREATE TABLE {TABLE} (
                        identity uuid NOT NULL, version bigint NOT NULL, key_id uuid NOT NULL,
                        nonce bytea NOT NULL, ciphertext bytea NOT NULL, PRIMARY KEY (identity, version)
                    )'''))
                    custody = Custody({OLD: old_file})
                    for ref, value in zip(REFS, VALUES, strict=True):
                        await write(conn, ref, custody.seal(ref, OLD, value), create=True)
            finally:
                await dispose(engine)

        asyncio.run(create())
        # A fresh worker sees only committed rows and explicit key files.
        restart(env, [old_file], 'read-old')
        dump = postgres_tool(target[0], 'pg_dump', ['-Fc', '-Z', '0', '--no-owner', '--no-acl', '-t', TABLE, '-d', source.database])
        # Supplementary sentinel scan, not proof of the archive's full contents.
        if not dump.startswith(b'PGDMP') or any(
            marker in dump for value in VALUES for marker in (value, value.hex().encode('ascii'))
        ):
            pytest.fail('PostgreSQL archive format or plaintext sentinel check failed', pytrace=False)
        restart(env, [old_file, new_file], 'interrupt')
        restart(env, [old_file, new_file], 'resume')
        restart(env, [new_file], 'read-new')
        restart(env, [old_file, new_file], 'repeat')

        # Restore the pre-rotation DB archive, not rows read from the live database.
        with dev.isolated_postgres() as (restore_target, restore_profile):
            restore_env = dev.postgres_environment(True, restore_target, restore_profile)
            monkeypatch.setenv('RAG_TEST_POSTGRES_PROFILE', restore_profile)
            restored = load_managed_postgres()
            postgres_tool(restore_target[0], 'pg_restore', [
                '--exit-on-error', '--single-transaction', '--no-owner', '--no-acl',
                '--role', restored.username, '-d', restored.database,
            ], dump)
            restart(restore_env, [], 'missing-old')
            restart(restore_env, [new_file], 'wrong-old')
            restart(restore_env, [backup_file], 'read-old')


class Interrupted(Exception):
    pass


async def worker(operation, paths):
    if os.environ.get('KS_RAG_RUN_S012') != '1' or os.environ.get('RAG_TEST_MODE') != '1':
        raise RuntimeError('requires managed test slot')
    ids = {'read-old': (OLD,), 'read-new': (NEW,), 'missing-old': (), 'wrong-old': (OLD,)}
    custody = Custody(dict(zip(ids.get(operation, (OLD, NEW)), paths, strict=True)))
    engine = load_managed_postgres().engine()
    try:
        if operation == 'interrupt':
            async with transaction(engine) as conn:
                assert await rotate(conn, REFS[0], custody)
            try:
                async with transaction(engine) as conn:
                    assert await rotate(conn, REFS[1], custody)
                    raise Interrupted  # Failure after UPDATE, before commit.
            except Interrupted:
                return
        async with transaction(engine) as conn:
            before = [await read(conn, ref) for ref in REFS]
            if operation == 'read-old':
                missing = replace(REFS[0], version=3)
                with pytest.raises(CustodyError, match='^credential envelope unavailable$'):
                    await read(conn, missing)  # No fallback to either stored version.
            if operation in {'missing-old', 'wrong-old'}:
                expected = 'credential key unavailable' if operation == 'missing-old' else 'credential authentication failed'
                for ref, env in zip(REFS, before, strict=True):
                    with pytest.raises(CustodyError, match=f'^{expected}$'):
                        custody.open(ref, env)
                return
            expected_ids = {
                'read-old': [OLD, OLD], 'resume': [NEW, OLD],
                'read-new': [NEW, NEW], 'repeat': [NEW, NEW],
            }
            assert [env.key_id for env in before] == expected_ids[operation]
            for ref, env, value in zip(REFS, before, VALUES, strict=True):
                require_value(custody.open(ref, env), value)
            if operation in {'resume', 'repeat'}:
                assert [await rotate(conn, ref, custody) for ref in REFS] == [False, operation == 'resume']
                after = [await read(conn, ref) for ref in REFS]
                assert [env.key_id for env in after] == [NEW, NEW]
                # Already migrated envelopes are not rewritten.
                assert after[0] == before[0]
                assert (after[1] == before[1]) == (operation == 'repeat')
    finally:
        await dispose(engine)


if __name__ == '__main__':
    try:
        asyncio.run(worker(sys.argv[1], [Path(path) for path in sys.argv[2:]]))
    except (Exception, pytest.fail.Exception) as error:
        sys.exit(f'custody error: {type(error).__name__}')
    print('custody worker passed')
