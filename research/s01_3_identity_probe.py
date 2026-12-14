# /// script
# requires-python = "==3.12.16"
# dependencies = ["argon2-cffi==25.1.0", "argon2-cffi-bindings==26.2.0", "cffi==2.1.1", "pycparser==3.12"]
# ///
"""S01.3 synthetic primitives only. Not a product identity implementation."""

import base64
import hashlib
import math
import re
import resource
import secrets
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version

from argon2 import PasswordHasher, Type, extract_parameters
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError


def require(condition, label):
    if not condition:
        raise SystemExit(f"FAIL: {label}")


def login_key(raw):
    if not raw.isascii() or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{1,62}[a-zA-Z0-9]", raw):
        return None
    return raw.lower()


def opaque_hash(purpose, token):
    # Fixed disjoint namespaces, not a MAC or a password hash. Bearers have 256 random bits.
    return hashlib.sha256(b"ks-rag:identity:v1:" + purpose + b":" + token.encode("ascii")).digest()


def verify_identifiers_and_tokens():
    cases = (
        ("AJ7", "aj7"), ("ALEx-01", "alex-01"), ("alex-01", "alex-01"),
        ("007", "007"), ("alex_01.dev", "alex_01.dev"), ("Z" * 64, "z" * 64),
        ("ab", None), ("x" * 65, None), (" alex", None), ("alex ", None),
        ("alex\n", None), ("alex\x00", None), ("alex\u200b", None), (".alex", None),
        ("alex_", None), ("al/ex", None), ("Key", None), ("аlex", None), ("Ａlex", None),
        ("cafe\u0301", None), ("café", None),
    )
    for i, (raw, expected) in enumerate(cases):
        require(login_key(raw) == expected, f"identifier vector {i}")
    tokens = set()
    purposes = (b"session", b"invite", b"bootstrap", b"recovery", b"csrf")
    for _ in range(10_000):
        t = secrets.token_urlsafe(32)
        require(re.fullmatch(r"[A-Za-z0-9_-]{43}", t) is not None, "bearer format")
        raw = base64.urlsafe_b64decode(t + "=")
        require(len(raw) == 32 and base64.urlsafe_b64encode(raw).decode() == t + "=", "bearer canonical round trip")
        require(t not in tokens, "sample collision")
        tokens.add(t)
    t, other = list(tokens)[:2]
    digests = {opaque_hash(p, t) for p in purposes}
    require(len(digests) == len(purposes), "purpose-separated hash")
    require(secrets.compare_digest(opaque_hash(b"session", t), opaque_hash(b"session", t)), "matching digest")
    require(not secrets.compare_digest(opaque_hash(b"session", t), opaque_hash(b"session", other)), "wrong bearer digest")
    print(f"PASS: {len(cases)} login vectors and 10000 canonical unique sample tokens; 5 separated purposes")


def verify_passwords():
    hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, salt_len=16, hash_len=32, type=Type.ID)
    password = unicodedata.normalize("NFC", "  Синтетическии\u0306 cafe\u0301 example  ")
    record = hasher.hash(password)
    params = extract_parameters(record)
    require((params.type, params.version, params.memory_cost, params.time_cost, params.parallelism,
             params.salt_len, params.hash_len) == (Type.ID, 19, 65536, 3, 4, 16, 32), "PHC params")
    require(record != hasher.hash(password), "different salts")
    require(not hasher.check_needs_rehash(record), "candidate is current")
    require(hasher.verify(record, unicodedata.normalize("NFC", unicodedata.normalize("NFD", password))), "NFC equivalence")
    for bad in ("wrong password", password.strip(), password.lower()):
        try:
            hasher.verify(record, bad)
        except VerifyMismatchError:
            continue
        require(False, "wrong password must fail")
    try:
        hasher.verify("not-a-PHC-string", password)
    except (InvalidHashError, VerificationError):
        pass
    else:
        require(False, "malformed PHC must fail")
    weaker = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, type=Type.ID).hash(password)
    require(hasher.check_needs_rehash(weaker) and hasher.verify(weaker, password), "weaker legacy candidate detected")

    def timed():
        start = time.perf_counter()
        require(hasher.verify(record, password), "timed verify correctness")
        return (time.perf_counter() - start) * 1_000

    def tail(samples):
        return sorted(samples)[math.ceil(len(samples) * 0.95) - 1]

    serial = [timed() for _ in range(12)]
    concurrent = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for _ in range(3):
            gate = threading.Barrier(4, timeout=5)

            def synchronized():
                gate.wait()
                return timed()

            futures = [pool.submit(synchronized) for _ in range(4)]
            concurrent.extend(future.result(timeout=10) for future in futures)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024  # Linux KiB -> MiB
    print(f"Argon2 verify screening: serial n=12 p95={tail(serial):.1f} ms; 4 callers n=12 p95={tail(concurrent):.1f} ms; peak RSS={peak:.1f} MiB")
    require(tail(serial) <= 500 and tail(concurrent) <= 1000 and peak < 384, "predeclared screening envelope")
    print("PASS: Argon2id PHC correctness, Unicode preservation, rehash detection, and screening envelope")


if __name__ == "__main__":
    print(", ".join(f"{dep} {version(dep)}" for dep in ("argon2-cffi", "argon2-cffi-bindings", "cffi", "pycparser")))
    verify_identifiers_and_tokens()
    verify_passwords()
