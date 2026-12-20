"""Single-host deployment operator proof, independent of browser authority.

Every protected send holds a shared kernel lock from before its durable fence
until there is no further transport activity. The operator stages evidence only
under its exclusive lock, after upstream cessation has actually been checked.
The lock alone is never evidence of upstream termination.
"""

import argparse
import asyncio
import fcntl
import json
import os
import re
import stat
import sys
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

ENV = 'KS_RAG_GATEWAY_RECOVERY_DIR'
LOCK = 'senders.lock'
MAX_PROOF = 2048
_SOURCE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}', re.ASCII)


class RecoveryUnavailable(Exception):
    pass


def _checked(fd, kind, mode):
    info = os.fstat(fd)
    if (stat.S_IFMT(info.st_mode) != kind or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != mode):
        raise RecoveryUnavailable
    return info


def _identity(info):
    return info.st_dev, info.st_ino


@dataclass(frozen=True, slots=True)
class _Locked:
    directory: int
    identity: str


class LocalRecovery:
    def __init__(self, path: Path):
        if not path.is_absolute():
            raise RecoveryUnavailable
        self.path = path
        self._directory_identity = self._lock_identity = None
        with self._directory() as directory:
            self._directory_identity = _identity(os.fstat(directory))
            with self._open_lock(directory) as lock:
                self._lock_identity = _identity(os.fstat(lock))

    @classmethod
    def from_environment(cls):
        path = os.environ.get(ENV)
        try:
            return cls(Path(path)) if path else None
        except RecoveryUnavailable:
            return None

    @contextmanager
    def _directory(self):
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        except OSError:
            raise RecoveryUnavailable from None
        try:
            info = _checked(fd, stat.S_IFDIR, 0o700)
            if self._directory_identity is not None and _identity(info) != self._directory_identity:
                raise RecoveryUnavailable
            yield fd
        finally:
            os.close(fd)

    @contextmanager
    def _open_lock(self, directory):
        try:
            fd = os.open(LOCK, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        except OSError:
            raise RecoveryUnavailable from None
        try:
            info = _checked(fd, stat.S_IFREG, 0o600)
            if self._lock_identity is not None and _identity(info) != self._lock_identity:
                raise RecoveryUnavailable
            yield fd
        finally:
            os.close(fd)

    @contextmanager
    def _locked(self, kind):
        with self._directory() as directory, self._open_lock(directory) as lock:
            try:
                fcntl.flock(lock, kind | fcntl.LOCK_NB)
            except OSError:
                raise RecoveryUnavailable from None
            device, inode = _identity(os.fstat(lock))
            # Pin the original persistent file, not just its path or this boot.
            # An open file description prevents inode reuse while a sender lives.
            try:
                raw = os.read(lock, 37).decode('ascii')
                stamp = UUID(raw)
                if str(stamp) != raw or stamp.version != 4:
                    raise ValueError
            except (OSError, ValueError, UnicodeError):
                raise RecoveryUnavailable from None
            yield _Locked(directory, f'{stamp}:{device}:{inode}')

    def sending(self):
        return self._locked(fcntl.LOCK_SH)

    def available(self):
        try:
            with self.sending():
                return True
        except RecoveryUnavailable:
            return False

    def verify(self, attempt, approval_id, recovery_lock):
        from .gateway import Reconciliation, VerifiedTermination

        try:
            with self._locked(fcntl.LOCK_EX) as locked:
                if locked.identity != recovery_lock:
                    return None
                fd = os.open(f'{attempt.attempt_id}.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=locked.directory)
                with os.fdopen(fd, 'rb') as file:
                    _checked(fd, stat.S_IFREG, 0o600)
                    raw = file.read(MAX_PROOF + 1)
                if len(raw) > MAX_PROOF:
                    return None
                proof = json.loads(raw)
                expected = _target(attempt.operation_id, attempt.attempt_id, attempt.sender_id,
                                   attempt.endpoint.id, attempt.endpoint.version, approval_id, recovery_lock)
                if (type(proof) is not dict or set(proof) != {*expected, 'evidence_id', 'source'}
                        or any(type(proof[field]) is not type(value) or proof[field] != value for field, value in expected.items())
                        or type(proof['source']) is not str or not _SOURCE.fullmatch(proof['source'])):
                    return None
                evidence = UUID(proof['evidence_id'])
                if evidence.version != 4:
                    return None
                return VerifiedTermination(attempt, evidence, Reconciliation.TERMINATION)
        except (OSError, RecoveryUnavailable, ValueError, TypeError, RecursionError, AttributeError):
            return None

    def attest(self, target, confirm):
        # The trusted operator verifies cessation AFTER obtaining this lock. No
        # old permitted sender can write while the evidence is being established.
        with self._locked(fcntl.LOCK_EX) as locked:
            if locked.identity != target['recovery_lock']:
                raise RecoveryUnavailable
            source = confirm()
            if not _SOURCE.fullmatch(source):
                raise RecoveryUnavailable
            evidence_id = uuid4()
            proof = json.dumps({**target, 'source': source, 'evidence_id': str(evidence_id)}).encode('ascii')
            temporary = f'.proof-{evidence_id}.tmp'
            try:
                fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o600, dir_fd=locked.directory)
            except OSError:
                raise RecoveryUnavailable from None
            try:
                with os.fdopen(fd, 'wb') as file:
                    file.write(proof)
                    file.flush()
                    os.fsync(file.fileno())
                # Publish a complete proof without ever replacing other evidence.
                os.link(temporary, f"{target['attempt_id']}.json", src_dir_fd=locked.directory,
                        dst_dir_fd=locked.directory, follow_symlinks=False)
                os.fsync(locked.directory)
            except OSError:
                raise RecoveryUnavailable from None
            finally:
                with suppress(OSError):
                    os.unlink(temporary, dir_fd=locked.directory)
            return evidence_id


def _target(operation_id, attempt_id, sender_id, endpoint_id, endpoint_version, approval_id, recovery_lock):
    return dict(operation_id=str(operation_id), attempt_id=str(attempt_id), sender_id=str(sender_id),
                endpoint_id=str(endpoint_id), endpoint_version=endpoint_version, approval_id=str(approval_id),
                recovery_lock=recovery_lock)


async def lookup(engine, operation_id):
    from sqlalchemy import text

    from ..postgres import transaction

    async with transaction(engine) as db:
        await db.execute(text('SET TRANSACTION READ ONLY'))
        row = (await db.execute(text("""SELECT id, attempt_id, sender_id, pin#>>'{endpoint,id}',
            CAST(pin#>>'{endpoint,version}' AS bigint), approval->>'id', recovery_lock
            FROM model_gateway_operation
            WHERE id=:id AND completed_at IS NULL AND attempt_id IS NOT NULL AND recovery_lock IS NOT NULL"""),
            {'id': operation_id})).one_or_none()
        return _target(*row) if row else None


async def _lookup_managed(operation_id):
    from ..postgres import dispose, load_managed_postgres

    engine = load_managed_postgres().engine()
    try:
        async with asyncio.timeout(5):
            return await lookup(engine, operation_id)
    finally:
        await dispose(engine)


def main():
    parser = argparse.ArgumentParser(description='Stage exact Gateway termination evidence (read-only lookup; no provider send)')
    parser.add_argument('directory', type=Path)
    parser.add_argument('operation_id', type=UUID)
    args = parser.parse_args()
    if not sys.stdin.isatty():
        parser.exit(1, 'An interactive operator is required.\n')

    def confirm():
        print('Protected senders quiesced on the original lock. Verify the exact route cannot resume this attempt and all upstream work has ceased.')
        print('Include forwarding, model workers and their queues. If uncertain, press Ctrl+C; no capacity is released.')
        return input('Enter the non-secret upstream operator evidence reference only after verification: ').strip()

    try:
        recovery = LocalRecovery(args.directory)
        target = asyncio.run(_lookup_managed(args.operation_id))
        if target is None:
            raise RecoveryUnavailable
        print(f"Endpoint {target['endpoint_id']} revision {target['endpoint_version']}; attempt {target['attempt_id']}.")
        evidence = recovery.attest(target, confirm)
    except (Exception, KeyboardInterrupt):
        parser.exit(1, '\nProof not staged. Do not retry the provider request or release capacity.\n')
    print(f'Evidence staged: {evidence}. Reconcile the original attempt in Workbench; no capacity was released.')


if __name__ == '__main__':
    main()
