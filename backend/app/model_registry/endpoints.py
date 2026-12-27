"""Versioned endpoint configuration. This module cannot initiate provider traffic."""

import ipaddress
import json
import re
import uuid
from dataclasses import asdict, dataclass
from urllib.parse import urlsplit

from sqlalchemy import text

from ..identity import crypto
from ..identity.admin import AdminUsers
from ..identity.service import ExpiredFreshness
from ..model_adapters.wire import AuthMode
from .custody import CredentialRef, CustodyError, Envelope
from .capacity import active_physical_lease
from .runtime_migration import R1_SCHEMA
from .pools import CAP_MAX, PAGE_SIZE, VERSION_MAX, pool_text


class EndpointMissing(Exception):
    pass


class EndpointChanged(Exception):
    pass


class EndpointPoolUnavailable(Exception):
    pass


class EndpointCapacityOccupied(Exception):
    pass


class EndpointCredentialConflict(Exception):
    pass


def canonical_id(value):
    if type(value) is not str:
        raise crypto.Invalid
    try:
        key = uuid.UUID(value)
        if str(key) == value:
            return key
    except ValueError:
        pass
    raise crypto.Invalid


_LABEL = r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?'
_PREFIX = r'(?:/[a-zA-Z0-9_-]+)*/?'
_AUTHORITY = re.compile(r'(\[[0-9a-fA-F:.]+\]|[^\[\]:]+)(?::([0-9]{1,5}))?')


def base_prefix(value: str, trust: str) -> str:
    # Reject syntax before urlsplit normalizes it. DNS and network claims are out of scope.
    if (len(value) > 1024 or not value.startswith(('http://', 'https://'))
            or any(not 33 <= ord(c) <= 126 or c in '\\%?#@' for c in value)):
        raise crypto.Invalid
    try:
        url = urlsplit(value)
        authority = _AUTHORITY.fullmatch(url.netloc)
        if (not authority or not re.fullmatch(_PREFIX, url.path)
                or (trust == 'external' and url.scheme != 'https')):
            raise ValueError
        host, port = authority.groups()
        if port and (not 1 <= int(port) <= 65535 or str(int(port)) != port):
            raise ValueError
        if host.startswith('['):
            host = f'[{ipaddress.IPv6Address(host[1:-1])}]'
        else:
            try:
                host = str(ipaddress.IPv4Address(host))
            except ValueError:
                labels = host.split('.')
                if (len(host) > 253 or not all(re.fullmatch(_LABEL, label) for label in labels)
                        or re.fullmatch(r'(?:[0-9]+|0[xX][0-9a-fA-F]+)', labels[-1])):
                    raise ValueError
                host = host.lower()
        default = '443' if url.scheme == 'https' else '80'
        return f'{url.scheme}://{host}{":" + port if port and port != default else ""}{url.path.rstrip("/")}'
    except ValueError:
        raise crypto.Invalid from None


@dataclass(frozen=True)
class EndpointConfig:
    name: str
    base_url: str
    trust: str
    auth: AuthMode
    queue_ms: int
    transport_ms: int
    rate_per_minute: int | None
    retries: int

    @classmethod
    def parse(cls, values):
        auth, trust = values['auth'], values['trust']
        if trust not in ('local', 'external') or auth not in ('none', 'bearer', 'anthropic_key', 'azure_key', 'gemini_key'):
            raise crypto.Invalid
        queue, transport, rate, retries = (values[n] for n in ('queue_ms', 'transport_ms', 'rate_per_minute', 'retries'))
        if (any(type(value) is not int for value in (queue, transport, retries))
                or (rate is not None and type(rate) is not int)
                or not 1 <= queue <= 300_000 or not 1 <= transport <= 900_000 or not 0 <= retries <= 3
                or rate is not None and not 1 <= rate <= 1_000_000):
            raise crypto.Invalid
        return cls(pool_text(values['name'], 128, required=True), base_prefix(values['base_url'], trust), trust,
                   auth, queue, transport, rate, retries)


AUDIENCE = ('base_url', 'trust', 'auth')


def credential_edit(values):
    action, secret = values['credential_action'], values.pop('secret')
    if action not in ('unchanged', 'replace', 'remove'):
        raise crypto.Invalid
    if action == 'replace':
        if not 1 <= len(secret) <= 1024 or any(not 33 <= ord(c) <= 126 for c in secret):
            raise crypto.Invalid
        return action, secret.encode('ascii')
    if secret:
        raise crypto.Invalid
    return action, None


class EndpointRegistry:
    def __init__(self, entry, keys):
        self.entry = entry
        self.identity = entry.identity
        self.keys = keys

    async def list(self, connection, _install, actor, *, after, csrf, pool=None, endpoint=None):
        AdminUsers.require_admin(actor)
        self.identity.synchronize(actor, csrf)
        rows = (await connection.execute(text('''
            SELECT e.id, e.version, CAST(r.config AS text) AS config, r.concurrency_cap, r.pool_id, p.name AS pool_name,
                   p.enabled AS pool_enabled, r.credential_version IS NOT NULL AS credential_configured
            FROM model_endpoint e JOIN model_endpoint_revision r ON (r.endpoint_id,r.version)=(e.id,e.version)
            LEFT JOIN model_capacity_pool p ON p.id=r.pool_id
            WHERE (CAST(:after AS uuid) IS NULL OR e.id > :after)
              AND (CAST(:pool AS uuid) IS NULL OR r.pool_id = :pool)
              AND (CAST(:endpoint AS uuid) IS NULL OR e.id = :endpoint)
            ORDER BY e.id LIMIT :limit
        '''), {'after': after, 'pool': pool, 'endpoint': endpoint, 'limit': PAGE_SIZE + 1})).all()
        return {'credential_storage_available': self.keys.can_store(), 'next': str(rows[PAGE_SIZE-1].id) if len(rows) > PAGE_SIZE else None,
                'endpoints': [{**{k: v for k, v in json.loads(r.config).items() if k != 'operations'}, 'id': str(r.id), 'version': str(r.version),
                               'concurrency_cap': r.concurrency_cap, 'credential_configured': r.credential_configured,
                               'pool': {'id': str(r.pool_id), 'name': r.pool_name, 'enabled': r.pool_enabled}
                               if r.pool_id is not None else None} for r in rows[:PAGE_SIZE]]}

    async def save(self, key, csrf, values, *, endpoint=None, expected=None):
        async with self.identity.db() as connection:
            await self.identity.installation(connection, lock=True, initialized=True)
            actor, now = await self.entry.admin(connection, key, csrf, fresh=False)
            config = json.loads(json.dumps(asdict(EndpointConfig.parse(values))))
            cap = values['concurrency_cap']
            if not 1 <= cap <= CAP_MAX:
                raise crypto.Invalid
            pool = canonical_id(values['pool_id']) if values['pool_id'] else None
            action, secret = credential_edit(values)
            identifier = endpoint or uuid.uuid4()
            previous = None
            if endpoint is not None:
                previous = (await connection.execute(text('''
                    SELECT e.version, CAST(r.config AS text) AS config, r.pool_id, r.credential_version
                    FROM model_endpoint e JOIN model_endpoint_revision r ON (r.endpoint_id,r.version)=(e.id,e.version)
                    WHERE e.id=:id FOR UPDATE OF e
                '''), {'id': endpoint})).one_or_none()
                if previous is None:
                    raise EndpointMissing
                if previous.version != expected or previous.version >= VERSION_MAX:
                    raise EndpointChanged
            fresh = action != 'unchanged'
            if fresh and actor.fresh_until <= now:
                raise ExpiredFreshness
            async with self.identity.finish_before(connection, *self.entry.session_deadlines(actor, fresh=fresh)):
                if previous is not None:
                    old_url = json.loads(previous.config)['base_url']
                    if (self.identity.revision == R1_SCHEMA
                            and (pool != previous.pool_id or old_url != config['base_url']) and await active_physical_lease(
                            connection, (identifier,), (previous.pool_id, pool))):
                        raise EndpointCapacityOccupied
                if pool is not None and (previous is None or pool != previous.pool_id):
                    enabled = await connection.scalar(text('SELECT enabled FROM model_capacity_pool WHERE id=:id FOR SHARE'), {'id': pool})
                    if enabled is not True:
                        raise EndpointPoolUnavailable
                version = previous.version + 1 if previous else 1
                params = {'id': identifier, 'version': version, 'actor': actor.id, 'config': json.dumps(config),
                          'cap': cap, 'pool': pool, 'action': action}
                if previous is None:
                    await connection.execute(text('INSERT INTO model_endpoint (id, version) VALUES (:id, :version)'), params)
                credential = await self.change_credential(connection, identifier, version, previous, config, action, secret)
                await connection.execute(text('''
                    INSERT INTO model_endpoint_revision (endpoint_id, version, actor_id, pool_id, concurrency_cap,
                                                         credential_version, credential_action, config)
                    VALUES (:id, :version, :actor, :pool, :cap, :credential, :action, CAST(:config AS jsonb))
                '''), {**params, 'credential': credential})
                if previous is not None:
                    await connection.execute(text('UPDATE model_endpoint SET version=:version WHERE id=:id'), params)
                    await connection.execute(text('''UPDATE model_binding b SET enabled=false FROM model_binding_revision r
                        WHERE b.enabled AND b.id=r.id AND b.version=r.version AND r.endpoint_id=:id'''), params)
        return identifier

    async def change_credential(self, connection, identifier, version, previous, config, action, secret):
        current = previous.credential_version if previous else None
        keyed = config['auth'] != 'none'
        if (action == 'replace' and not keyed or action == 'remove' and current is None
                or action == 'unchanged' and not keyed and current is not None):
            raise EndpointCredentialConflict
        if current is not None and action == 'unchanged':
            old = json.loads(previous.config)
            if any(old[k] != config[k] for k in AUDIENCE):
                raise EndpointCredentialConflict
        if current is not None:
            row = (await connection.execute(text('''
                SELECT key_id, nonce, ciphertext FROM model_endpoint_credential
                WHERE endpoint_id=:id AND version=:version AND state='current' AND format=1 FOR UPDATE
            '''), {'id': identifier, 'version': current})).one_or_none()
            if row is None:
                raise CustodyError('credential unavailable')
            # Revocation must remain possible while the key is missing or damaged.
            if action != 'remove':
                self.keys.authenticate(CredentialRef(identifier, current), Envelope(uuid.UUID(bytes=row.key_id.bytes), row.nonce, row.ciphertext))
            if action != 'unchanged':
                await connection.execute(text('''
                    UPDATE model_endpoint_credential SET state=:state WHERE endpoint_id=:id AND version=:version
                '''), {'id': identifier, 'version': current, 'state': 'revoked' if action == 'remove' else 'superseded'})
        if action == 'remove':
            return None
        if action == 'unchanged':
            return current
        envelope = self.keys.seal(CredentialRef(identifier, version), secret)
        await connection.execute(text('''
            INSERT INTO model_endpoint_credential (endpoint_id, version, state, format, key_id, nonce, ciphertext)
            VALUES (:id, :version, 'current', 1, :key_id, :nonce, :ciphertext)
        '''), {'id': identifier, 'version': version, 'key_id': envelope.key_id,
               'nonce': envelope.nonce, 'ciphertext': envelope.ciphertext})
        return version
