# /// script
# requires-python = "==3.12.16"
# dependencies = ["argon2-cffi==25.1.0", "argon2-cffi-bindings==26.2.0", "cffi==2.1.1", "pycparser==3.12"]
# ///
"""S01.3 isolated identity and public-corpus primitives, not product code."""

import argparse
import base64
import binascii
import hashlib
import math
import re
import resource
import secrets
import sqlite3
import tempfile
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
from pathlib import Path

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



def decode_bearer(token):
    if len(token) != 43 or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        return None
    decoded = base64.b64decode(token + "=", altchars=b"-_", validate=True)
    if len(decoded) != 32 or base64.urlsafe_b64encode(decoded).decode() != token + "=":
        return None
    return decoded


def verify_proof(purpose, token, stored):
    return decode_bearer(token) is not None and secrets.compare_digest(opaque_hash(purpose, token), stored)


def tail(samples):
    return sorted(samples)[math.ceil(len(samples) * 0.95) - 1]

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
        require(decode_bearer(t) is not None, "generated bearer round trip")
        require(t not in tokens, "sample collision")
        tokens.add(t)
    t, other = list(tokens)[:2]
    # Zero bytes encode as all A; last-char B/C/D alias those bytes with nonzero pad bits.
    valid = "A" * 43
    invalid = ("", valid[:-1], valid + "A", valid + "=", valid[:-1] + "=",
               "+" + valid[1:], "/" + valid[1:], "Ａ" + valid[1:],
               valid[:-1] + "!", " " + valid[1:], valid + " ", valid[:-1] + "\n",
               valid + "\r\n", valid[:-1] + "\x00", *(valid[:-1] + c for c in "BCD"))
    stored = opaque_hash(b"session", valid)
    require(verify_proof(b"session", valid, stored), "known canonical proof")
    for i, bad in enumerate(invalid):
        require(decode_bearer(bad) is None and not verify_proof(b"session", bad, stored), f"invalid bearer vector {i}")
    for issued in purposes:
        issued_hash = opaque_hash(issued, t)
        for checked in purposes:
            require(verify_proof(checked, t, issued_hash) is (issued == checked), "issuer/consumer separation")
        require(not verify_proof(issued, other, issued_hash), "wrong bearer digest")
    print(f"PASS: {len(cases)} login vectors, 10000 canonical samples, {len(invalid)} bearer negatives and 25 purpose checks")


def admit_phc(record):
    if len(record) > 160:
        return False
    shape = re.fullmatch(r"\$argon2id\$v=19\$m=65536,t=3,p=4\$([A-Za-z0-9+/]{22})\$([A-Za-z0-9+/]{43})", record)
    if not shape:
        return False
    for encoded, size in zip(shape.groups(), (16, 32)):
        try:
            raw = base64.b64decode(encoded + "=" * (-len(encoded) % 4), validate=True)
        except binascii.Error:
            return False
        if len(raw) != size or base64.b64encode(raw).decode().rstrip("=") != encoded:
            return False
    return True


def verify_phc_admission(record):
    header, salt, tag = record.rsplit("$", 2)
    index = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/".index(tag[-1])
    noncanonical = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"[index + 1]
    invalid = ("bad", record + "\n", "x" * 500, record.replace("argon2id", "argon2i"),
               record.replace("v=19", "v=16"), record.replace("65536", "2147483647"),
               record.replace("t=3", "t=0003"), record.replace("t=3", "t=5000"),
               record.replace("p=4", "p=1024"), record.replace("p=4", "p=0"),
               f"{header}${salt[:-1]}${tag}", f"{header}${salt}$*{tag[1:]}",
               f"{header}${salt}${tag[:-1]}{noncanonical}")
    dispatched = []
    for candidate in (*invalid, record):
        if admit_phc(candidate):
            dispatched.append(candidate)  # No native call here, even on regression.
    require(dispatched == [record], "only approved PHC can dispatch")
    print(f"PASS: PHC dispatch gate rejected {len(invalid)} malformed or unsupported profiles")


def verify_passwords():
    hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, salt_len=16, hash_len=32, type=Type.ID)
    password = unicodedata.normalize("NFC", "  Синтетическии\u0306 cafe\u0301 example  ")
    record = hasher.hash(password)
    verify_phc_admission(record)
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


def read_shard(path):
    prefix = path.stem
    if not re.fullmatch(r"[0-9A-F]{5}", prefix) or path.stat().st_size > 2_000_000:
        raise ValueError("unexpected shard name or size")
    rows = []
    for line in path.read_text(encoding="ascii").splitlines():
        row = re.fullmatch(r"([0-9A-F]{35}):([1-9][0-9]{0,11})", line)
        if row is None:
            raise ValueError("bad range row")
        rows.append((bytes.fromhex(prefix + row[1]), int(row[2])))
    if not rows or len({key for key, _ in rows}) != len(rows):
        raise ValueError("empty or duplicate range rows")
    return rows


def verify_blocklist(folder, expected, threshold):
    prefixes = ("00000", "54321", "FFFFF")  # Fixed before looking at any value.
    rows = [row for prefix in prefixes for row in read_shard(folder / (prefix + ".range"))]
    retained = [key for key, count in rows if count >= threshold]
    below = next(key for key, count in rows if count < threshold)
    require(len(retained) == expected and expected > 0, "public shard count oracle")
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        bad = directory / "00000.range"
        bad.write_text("malformed\n", encoding="ascii")
        for candidate in (bad, directory / "FFFFF.range"):
            try:
                read_shard(candidate)
            except (OSError, ValueError):
                pass
            else:
                require(False, "missing or malformed shard must fail")
        db = directory / "lookup.sqlite"
        with sqlite3.connect(db, autocommit=True) as builder:
            builder.execute("CREATE TABLE deny (digest BLOB PRIMARY KEY) WITHOUT ROWID")
            builder.execute("BEGIN")
            builder.executemany("INSERT INTO deny VALUES (?)", ((k,) for k in sorted(retained)))
            builder.execute("COMMIT")
        builder.close()
        with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as conn:
            def hit(digest):
                return conn.execute("SELECT 1 FROM deny WHERE digest = ?", (digest,)).fetchone() is not None

            require(hit(retained[0]) and not hit(below), "above/below-threshold local lookup")
            samples = []
            for i in range(2_000):
                key = retained[i % len(retained)] if i % 2 == 0 else below
                start = time.perf_counter()
                require(hit(key) == (i % 2 == 0), "timed lookup correctness")
                samples.append((time.perf_counter() - start) * 1_000)
            require(tail(samples) <= 10, "local lookup p95 screening bound")
        conn.close()
        synthetic = "  café синтетический  "

        def lookup_digest(value):
            # SHA-1 is the public corpus's index format, not a credential hash.
            return hashlib.sha1(unicodedata.normalize("NFC", value).encode("utf-8"), usedforsecurity=False).digest()

        decomposed = unicodedata.normalize("NFD", synthetic)
        expected_digest = hashlib.sha1(synthetic.encode("utf-8"), usedforsecurity=False).digest()
        require(decomposed != synthetic and lookup_digest(decomposed) == expected_digest, "NFC equivalence")
        require(lookup_digest(synthetic.strip()) != lookup_digest(synthetic), "preserve spaces")
        print(f"PASS: {len(rows)} public corpus rows, {len(retained)} retained at threshold {threshold}; "
              f"SQLite {db.stat().st_size} bytes, 2000 local lookups p95={tail(samples):.3f} ms; NFC and invalid source checks")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--blocklist-fixture", type=Path)
    cli.add_argument("--expect-retained", type=int)
    cli.add_argument("--min-count", type=int, choices=(100, 1000), default=1000)
    args = cli.parse_args()
    if (args.blocklist_fixture is None) != (args.expect_retained is None):
        cli.error("supply the fixture directory and independent retained-row count together")
    if args.blocklist_fixture is not None:
        verify_blocklist(args.blocklist_fixture, args.expect_retained, args.min_count)
        raise SystemExit(0)
    print(", ".join(f"{dep} {version(dep)}" for dep in ("argon2-cffi", "argon2-cffi-bindings", "cffi", "pycparser")))
    verify_identifiers_and_tokens()
    verify_passwords()
