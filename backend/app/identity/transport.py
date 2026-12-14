"""Explicit browser origin and observed-peer trust, before any authority lookup."""

import os
import re
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv6Address, ip_address
from pathlib import Path
from urllib.parse import urlsplit

from starlette.requests import Request

from ..postgres import ROOT
from .crypto import Unavailable, digest, valid_token
from .service import Lifetimes

HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.ASCII)


class BadTransport(Exception):
    pass


def canonical_ip(raw: str) -> str:
    if "%" in raw:
        raise ValueError
    addr = ip_address(raw)
    if isinstance(addr, IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    return str(addr)


def origin_parts(origin: str, scheme: str) -> str:
    if not origin.isascii() or not 1 <= len(origin) <= 320:
        raise ValueError
    url = urlsplit(origin)
    host = url.hostname
    if not host or url.scheme != scheme or url.path or url.query or url.fragment or url.username is not None:
        raise ValueError
    try:
        addr = ip_address(host)
    except ValueError:
        if len(host) > 253 or not all(HOST_LABEL.fullmatch(label) for label in host.split(".")):
            raise ValueError from None
        # Reject numeric/special IPv4 spellings interpreted differently by browsers.
        if re.fullmatch(r"(?:[0-9]+|0x[0-9a-f]+)", host.split(".")[-1]):
            raise ValueError from None
        authority = host
    else:
        authority = str(addr) if isinstance(addr, IPv4Address) else f"[{addr.compressed}]"
    port = url.port
    if port == 0:
        raise ValueError
    if port and port != {"http": 80, "https": 443}[scheme]:
        authority += f":{port}"
    if origin != f"{scheme}://{authority}":
        raise ValueError
    return authority


@dataclass(frozen=True)
class BrowserPolicy:
    profile: str
    origin: str
    proxy: str | None = None

    def __post_init__(self):
        if self.profile not in {"production", "managed-dev", "managed-test"}:
            raise ValueError
        origin_parts(self.origin, self.scheme)
        if self.proxy is not None and (not self.secure or canonical_ip(self.proxy) != self.proxy):
            raise ValueError

    @property
    def secure(self):
        return self.profile == "production"

    @property
    def scheme(self):
        return "https" if self.secure else "http"

    @property
    def cookie(self):
        return {"production": "__Host-ksrag-session", "managed-dev": "ksrag-dev-session",
                "managed-test": "ksrag-test-session"}[self.profile]

    def request_source(self, request: Request) -> str:
        if request.scope.get("query_string") or header(request, b"host") != origin_parts(self.origin, self.scheme):
            raise BadTransport
        if request.client is None:
            raise BadTransport
        try:
            observed = canonical_ip(request.client.host)
        except ValueError:
            raise BadTransport from None
        if self.proxy is not None:
            if observed != self.proxy:
                raise BadTransport
            if any(name in {b"forwarded", b"x-forwarded-host", b"x-forwarded-port"}
                   for name, _ in request.scope["headers"]):
                raise BadTransport
            if header(request, b"x-forwarded-proto") != "https":
                raise BadTransport
            try:
                observed = canonical_ip(header(request, b"x-forwarded-for") or "")
            except ValueError:
                raise BadTransport from None
        elif request.scope.get("scheme") != self.scheme:
            raise BadTransport
        origin = header(request, b"origin")
        if origin is not None and origin != self.origin:
            raise BadTransport
        fetch = header(request, b"sec-fetch-site")
        if request.method == "POST":
            if (origin != self.origin or (fetch is not None and fetch != "same-origin")
                    or header(request, b"x-ksrag-request") != "identity"
                    or header(request, b"content-type") != "application/json"):
                raise BadTransport
        elif fetch not in {None, "same-origin", "none"}:
            raise BadTransport
        return observed

    def session_key(self, request: Request) -> bytes | None:
        cookies = header(request, b"cookie", limit=4096)
        if cookies is None:
            return None
        items = [item.strip().partition("=") for item in cookies.split(";")]
        candidates = [value for name, _, value in items if name.strip() == self.cookie]
        if len(candidates) > 1:
            raise BadTransport
        if candidates and valid_token(candidates[0]):
            return digest(candidates[0], "session")
        return None


def header(request: Request, name: bytes, *, limit: int = 384) -> str | None:
    vals = [value for key, value in request.scope["headers"] if key.lower() == name]
    if not vals:
        return None
    if len(vals) != 1 or len(vals[0]) > limit or any(byte < 32 or byte > 126 for byte in vals[0]):
        raise BadTransport
    return vals[0].decode("ascii")


def load_identity_settings() -> tuple[BrowserPolicy, Path, Lifetimes]:
    profile = os.environ.get("RAG_IDENTITY_PROFILE", "")
    origin = os.environ.get("RAG_IDENTITY_ORIGIN", "")
    proxy = os.environ.get("RAG_IDENTITY_PROXY")
    if os.environ.get("RAG_IDENTITY_QUARANTINE") != "0":
        raise Unavailable
    if profile in {"managed-dev", "managed-test"}:
        mode = "1" if profile == "managed-test" else "0"
        if os.environ.get("RAG_DEV_MODE") != "1" or os.environ.get("RAG_TEST_MODE") != mode:
            raise Unavailable
        required_port = 5174 if mode == "1" else 5173
        try:
            if urlsplit(origin).port != required_port or "RAG_IDENTITY_RUNTIME" in os.environ:
                raise Unavailable
        except ValueError:
            raise Unavailable from None
        path = ROOT / ".runtime"
    else:
        if os.environ.get("RAG_DEV_MODE") == "1" or "RAG_TEST_MODE" in os.environ:
            raise Unavailable
        path = Path(os.environ.get("RAG_IDENTITY_RUNTIME", ""))
    try:
        times = Lifetimes(**{
            field: int(os.environ[name]) for field, name in {
                "idle": "RAG_IDENTITY_IDLE_SECONDS", "absolute": "RAG_IDENTITY_ABSOLUTE_SECONDS",
                "fresh": "RAG_IDENTITY_FRESH_SECONDS", "bootstrap": "RAG_IDENTITY_BOOTSTRAP_SECONDS",
                "audit_days": "RAG_IDENTITY_AUDIT_DAYS", "recovery": "RAG_IDENTITY_RECOVERY_SECONDS",
            }.items() if name in os.environ
        })
        return BrowserPolicy(profile, origin, proxy), path, times
    except (ValueError, OverflowError):
        raise Unavailable from None
