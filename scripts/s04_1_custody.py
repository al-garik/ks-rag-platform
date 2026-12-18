"""S04.1 proof primitive; not imported by the application or a key manager."""

import os
import stat
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

DOMAIN = b"ks-rag/provider-credential/aes256gcm/v1\0"
MAX_SECRET = 16_384  # Proof input bound, not a provider contract.


class CustodyError(Exception):
    """Fixed safe message, with no underlying exception attached."""


@dataclass(frozen=True)
class CredentialRef:
    identity: UUID
    version: int

    def aad(self, key_id: UUID) -> bytes:
        if (type(self.identity) is not UUID or type(key_id) is not UUID
                or type(self.version) is not int or not 1 <= self.version < 2**63):
            raise CustodyError("credential reference is invalid")
        return DOMAIN + self.identity.bytes + self.version.to_bytes(8, "big") + key_id.bytes


@dataclass(frozen=True)
class Envelope:
    key_id: UUID
    nonce: bytes = field(repr=False)
    ciphertext: bytes = field(repr=False)


def load_key(path: Path) -> AESGCM:
    """Read an explicitly mapped file below a trusted operator-controlled directory."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as file:
            info = os.fstat(file.fileno())
            if (stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                    and stat.S_IMODE(info.st_mode) in {0o400, 0o600}):
                raw = file.read(33)
                if len(raw) == 32:
                    return AESGCM(raw)
    except OSError:
        pass
    raise CustodyError("credential key unavailable")


class Custody:
    def __init__(self, files: dict[UUID, Path]):
        self._keys = {key_id: load_key(path) for key_id, path in files.items()}

    def _key(self, key_id: UUID) -> AESGCM:
        key = self._keys.get(key_id)
        if key is None:
            raise CustodyError("credential key unavailable")
        return key

    def seal(self, ref: CredentialRef, key_id: UUID, plaintext: bytes) -> Envelope:
        aad = ref.aad(key_id)
        if type(plaintext) is not bytes or not 1 <= len(plaintext) <= MAX_SECRET:
            raise CustodyError("credential payload is invalid")
        key = self._key(key_id)
        nonce = os.urandom(12)
        return Envelope(key_id, nonce, key.encrypt(nonce, plaintext, aad))

    def open(self, ref: CredentialRef, envelope: Envelope) -> bytes:
        aad = ref.aad(envelope.key_id)
        if (type(envelope.nonce) is not bytes or len(envelope.nonce) != 12
                or type(envelope.ciphertext) is not bytes
                or not 17 <= len(envelope.ciphertext) <= MAX_SECRET + 16):
            raise CustodyError("credential authentication failed")
        key = self._key(envelope.key_id)
        try:
            return key.decrypt(envelope.nonce, envelope.ciphertext, aad)
        except InvalidTag:
            pass
        raise CustodyError("credential authentication failed")
