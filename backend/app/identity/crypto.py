"""Strict transport encodings and the only supported credential profile."""

import asyncio
import base64
import fcntl
import hashlib
import os
import re
import secrets
import stat
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError, VerifyMismatchError

LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{1,62}[A-Za-z0-9]", re.ASCII)
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}", re.ASCII)
PHC = re.compile(r"\$argon2id\$v=19\$m=65536,t=3,p=4\$([A-Za-z0-9+/]{22})\$([A-Za-z0-9+/]{43})", re.ASCII)
HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, salt_len=16, hash_len=32, type=Type.ID)
# An approved-profile synthetic record with an intentionally nonverifying tag. Not an account credential.
DUMMY = "$argon2id$v=19$m=65536,t=3,p=4$" + "A" * 22 + "$" + "A" * 43
SLOTS = 4


class Invalid(ValueError):
    pass


class Unavailable(RuntimeError):
    pass


def canonical_login(raw: object) -> str:
    if not isinstance(raw, str) or not LOGIN.fullmatch(raw):
        raise Invalid
    return raw.lower()


def password_bytes(raw: object, *, setting: bool) -> bytes:
    if not isinstance(raw, str) or len(raw) > 1024:
        raise Invalid
    try:
        if len(raw.encode("utf-8")) > 1024:
            raise Invalid
        normalized = unicodedata.normalize("NFC", raw)
        if setting and not 15 <= len(normalized) <= 128:
            raise Invalid
        return normalized.encode("utf-8")
    except UnicodeError:
        raise Invalid from None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def valid_token(raw: object) -> bool:
    # 32 bytes => last base64 sextet has two zero pad bits.
    return isinstance(raw, str) and TOKEN.fullmatch(raw) is not None and raw[-1] in "AEIMQUYcgkosw048"


def digest(raw: str, purpose: str) -> bytes:
    if not valid_token(raw):
        raise Invalid
    return hashlib.sha256(f"ks-rag/identity/v1/{purpose}/".encode("ascii") + raw.encode("ascii")).digest()


def approved_phc(record: object) -> bool:
    if not isinstance(record, str) or len(record) > 160:
        return False
    match = PHC.fullmatch(record)
    if match is None:
        return False
    for encoded, size in zip(match.groups(), (16, 32), strict=True):
        decoded = base64.b64decode(encoded + "=" * (-len(encoded) % 4), validate=True)
        if len(decoded) != size or base64.b64encode(decoded).decode("ascii").rstrip("=") != encoded:
            return False
    return True


def verify(record: str | None, password: bytes) -> bool:
    valid = approved_phc(record)
    try:
        result = HASHER.verify(record if valid else DUMMY, password)
    except VerifyMismatchError:
        return False
    except VerificationError:
        raise Unavailable from None
    return valid and result


def verify_and_hash(record: str | None, password: bytes | None, replacement: bytes) -> str | None:
    if verify(record, password if password is not None else b""):
        return HASHER.hash(replacement)
    return None


def checked_directory(path: Path) -> int:
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise Unavailable
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    info = os.fstat(fd)
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        os.close(fd)
        raise Unavailable
    return fd


class NativeSlot:
    def __init__(self, fd: int, budget: "NativeBudget"):
        self.fd = fd
        self.budget = budget

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    async def run(self, function, *args):
        fd = self.fd
        gate = threading.Lock()
        inputs = (function, args)
        accepted = False

        def work():
            # CPython may enqueue even if starting a worker raises. A rejected
            # callable must neither hash nor touch the request-owned descriptor.
            with gate:
                if not accepted:
                    return
                call, arguments = inputs
            try:
                return call(*arguments)
            finally:
                os.close(fd)

        with gate:
            if self.budget.submission_failed:
                raise Unavailable
            try:
                future = asyncio.get_running_loop().run_in_executor(self.budget.executor, work)
            except BaseException as exc:
                # Drop credential-bearing inputs immediately and cap this
                # executor at one abandoned queue entry until worker restart.
                inputs = None
                self.budget.submission_failed = True
                if not isinstance(exc, Exception):
                    raise
                raise Unavailable from None
            self.fd = None
            accepted = True

        def observe(done):
            if not done.cancelled():
                done.exception()

        future.add_done_callback(observe)
        return await asyncio.shield(future)


class NativeBudget:
    """Four no-wait Linux flock slots across all local workers and rollouts."""

    def __init__(self, path: Path, *, browser: bool = False):
        self.dir_fd = checked_directory(path)
        info = os.fstat(self.dir_fd)
        try:
            if browser:
                fcntl.flock(self.dir_fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            self.slots = tuple(self.identify(number) for number in range(SLOTS))
            self.fence = ":".join(str(item) for item in (info.st_dev, info.st_ino, *self.slots))
            self.executor = ThreadPoolExecutor(max_workers=SLOTS, thread_name_prefix="identity-kdf")
            self.submission_failed = False
        except BaseException:
            os.close(self.dir_fd)
            raise

    @contextmanager
    def isolated_repair(self):
        # A separate file description cannot upgrade a running app's shared
        # lease, even within the same process. Hold across native work/commit.
        fd = os.open(".", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC, dir_fd=self.dir_fd)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Unavailable from None
            yield
        finally:
            os.close(fd)

    def open(self, number: int) -> tuple[int, int]:
        fd = os.open(f"identity-kdf-v1-{number}.lock",
                     os.O_CREAT | os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
                     0o600, dir_fd=self.dir_fd)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
                raise Unavailable
            return fd, info.st_ino
        except BaseException:
            os.close(fd)
            raise

    def identify(self, number: int) -> int:
        fd, inode = self.open(number)
        os.close(fd)
        return inode

    def acquire(self) -> NativeSlot | None:
        if self.submission_failed:
            raise Unavailable
        for number, expected in enumerate(self.slots):
            fd, inode = self.open(number)
            try:
                if inode != expected:
                    raise Unavailable
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
            except BaseException:
                os.close(fd)
                raise
            else:
                return NativeSlot(fd, self)
        return None

    async def close(self):
        await asyncio.to_thread(self.executor.shutdown, wait=True)
        os.close(self.dir_fd)
