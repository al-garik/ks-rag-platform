"""Destination and forwarding policy for the managed model transport."""

import asyncio
import ipaddress as ip
import socket
from dataclasses import dataclass, field
from enum import StrEnum
from urllib.parse import urlsplit

from pydantic import SecretStr

from ..model_adapters.wire import AdapterError, AuthMode, Failure
from . import custody
from .resolution import RevisionRef

Address = ip.IPv4Address | ip.IPv6Address
Network = ip.IPv4Network | ip.IPv6Network
_LOCAL = tuple(map(ip.ip_network, ('127.0.0.0/8', '10.0.0.0/8', '172.16.0.0/12',
                                   '192.168.0.0/16', '::1/128', 'fc00::/7')))
_EXTERNAL_V6 = ip.ip_network('2000::/3')
_SPECIAL_V6 = tuple(map(ip.ip_network, ('2001::/23', '2002::/16', '3fff::/20')))
_SPECIAL_V4 = tuple(map(ip.ip_network, ('192.0.0.0/24', '192.88.99.0/24')))
_MAX_ANSWERS = 32
_HEADER_BYTES = 16 * 1024
_HEADER_COUNT = 64
_READ_BYTES = 8 * 1024
_FRAMING_BYTES = 128 * 1024


class Traffic(StrEnum):
    SYNTHETIC = 'synthetic'
    PUBLIC = 'public'
    CONFIDENTIAL = 'confidential'


class Forwarding(StrEnum):
    LOCAL_ONLY = 'local-only'  # Trusted operator attestation, not a network inference.
    EXTERNAL = 'external'


@dataclass(frozen=True, slots=True)
class Audience:
    endpoint: RevisionRef
    base_url: str
    trust: str
    auth: AuthMode


@dataclass(frozen=True, slots=True)
class EgressApproval:
    """Independent, trusted operator policy; never derive from a pin or user input."""

    audience: Audience
    networks: tuple[Network, ...]
    forwarding: Forwarding


@dataclass(frozen=True, slots=True)
class AudienceCredential:
    """Provided by trusted custody code, with metadata from the credential's own record."""

    audience: Audience
    ref: custody.CredentialRef
    secret: SecretStr = field(repr=False)


def _address_allowed(address: Address, approval: EgressApproval) -> bool:
    if not any(address in network for network in approval.networks):
        return False
    if approval.audience.trust == 'local':
        return any(address in network for network in _LOCAL)
    if approval.audience.trust != 'external' or not address.is_global or address.is_multicast:
        return False
    if address.version == 4:
        return not any(address in network for network in _SPECIAL_V4)
    return address in _EXTERNAL_V6 and not any(address in network for network in _SPECIAL_V6)


def literal_destination_allowed(approval: EgressApproval) -> bool:
    # DNS names still require independent resolution/address checks at send time.
    host = urlsplit(approval.audience.base_url).hostname
    try:
        address = ip.ip_address(host)
    except ValueError:
        return True
    return _address_allowed(address, approval)


async def _resolve(host: str, port: int) -> tuple[Address, ...]:
    try:
        return (ip.ip_address(host),)
    except ValueError:
        pass
    # Use the system resolver without asyncio's hostname/address debug logger.
    rows = await asyncio.to_thread(socket.getaddrinfo, host, port, type=socket.SOCK_STREAM,
                                   proto=socket.IPPROTO_TCP)
    if not 1 <= len(rows) <= _MAX_ANSWERS:
        raise AdapterError(Failure.EGRESS_DENIED)
    addresses = []
    for family, _, _, _, sockaddr in rows:
        if (family not in (socket.AF_INET, socket.AF_INET6) or sockaddr[1] != port
                or (family == socket.AF_INET6 and (sockaddr[2:] != (0, 0) or '%' in sockaddr[0]))):
            raise AdapterError(Failure.EGRESS_DENIED)
        addresses.append(ip.ip_address(sockaddr[0]))
    return tuple(addresses)


def forwarding_allowed(trust: str, forwarding: Forwarding, traffic: Traffic) -> bool:
    return ((trust == 'local' and forwarding is Forwarding.LOCAL_ONLY)
            or (trust == 'external' and forwarding is Forwarding.EXTERNAL and traffic is not Traffic.CONFIDENTIAL))
