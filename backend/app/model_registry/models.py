"""Configuration only: no transport, execution eligibility or capacity allocation."""

import json
import unicodedata
import uuid
from typing import Annotated, Literal

from pydantic import Field, ValidationError
from sqlalchemy import text

from ..identity import crypto
from ..identity.admin import AdminUsers
from ..identity.profile import BIDI_CONTROLS
from ..model_adapters import MANIFESTS
from ..model_adapters.operations import ContractValue, DenseSpaceSettings, Identity, Operation, SparseSpaceSettings
from .endpoints import base_prefix, canonical_id
from .capacity import active_physical_lease
from .runtime_migration import R1_SCHEMA
from .pools import PAGE_SIZE, VERSION_MAX, pool_text


class ModelConfigConflict(Exception):
    def __init__(self, reason, status=409):
        self.reason, self.status = reason, status
        super().__init__(reason)


class ChatSettings(ContractValue):
    max_output_tokens: Annotated[int, Field(gt=0, le=32768)]
    context_tokens: Annotated[int, Field(gt=0, le=2**53 - 1)] | None = None
    vision: bool = False
    tool_calls: bool = False


class DenseSettings(ContractValue):
    # Configuration settings cannot be used as an executable space without a version.
    space: DenseSpaceSettings
    send_dimensions: bool = False


class DenseCandidateSpace(DenseSpaceSettings):
    preprocessing: Identity | None = None
    dimension: Annotated[int, Field(gt=0, le=8192)] | None = None
    metric: Literal['cosine', 'dot', 'euclidean'] | None = None
    normalization: Literal['none', 'unit'] | None = None


class DenseCandidateSettings(DenseSettings):
    space: DenseCandidateSpace


class SparseCandidateSettings(SparseSpaceSettings):
    encoding: Identity | None = None
    preprocessing: Identity | None = None
    vocabulary_size: Annotated[int, Field(gt=0, le=2**32)] | None = None


class RerankSettings(ContractValue):
    top_n: Annotated[int, Field(gt=0, le=32)]
    max_tokens_per_doc: Annotated[int, Field(gt=0, le=2**53 - 1)] | None = None


def exact_identity(value, *, optional=False):
    if optional and value is None:
        return None
    if (type(value) is not str or not 1 <= len(value) <= 256 or value != value.strip()
            or any(unicodedata.category(c) in {'Cc', 'Cs', 'Zl', 'Zp'} or c in BIDI_CONTROLS for c in value)):
        raise crypto.Invalid
    return value  # No case folding, Unicode normalization, alias rewriting or trimming.


def operation_settings(manifest, supplied, *, allow_incomplete=False):
    try:
        if manifest.operation == Operation.CHAT:
            value = ChatSettings.model_validate(supplied)
            if value.context_tokens is not None and value.max_output_tokens > value.context_tokens:
                raise crypto.Invalid
            if ((value.vision and 'inline_image' not in manifest.features)
                    or (value.tool_calls and not {'tool_calls', 'tool_result_text'} <= manifest.features)):
                raise ModelConfigConflict('binding-incompatible')
            return value.model_dump()
        if manifest.operation in {Operation.DENSE, Operation.SPARSE}:
            space = supplied if manifest.operation == Operation.SPARSE else supplied.get('space')
            if type(space) is not dict or 'model_revision' in space:
                raise crypto.Invalid
            exact_identity(space.get('preprocessing'), optional=allow_incomplete)
            if manifest.operation == Operation.SPARSE:
                exact_identity(space.get('encoding'), optional=allow_incomplete)
            else:
                for field in ('query_prefix', 'document_prefix'):
                    prefix = space.get(field, '')
                    # Prefixes are literal (including significant trailing whitespace).
                    if type(prefix) is not str or any(c == '\x00' or unicodedata.category(c) == 'Cs' for c in prefix):
                        raise crypto.Invalid
            if manifest.operation == Operation.DENSE:
                value = (DenseCandidateSettings if allow_incomplete else DenseSettings).model_validate(supplied)
                if value.send_dimensions and value.space.dimension is None:
                    raise crypto.Invalid
                return value.model_dump()
            return (SparseCandidateSettings if allow_incomplete else SparseSpaceSettings).model_validate(supplied).model_dump()
        settings = RerankSettings.model_validate(supplied)
        if manifest.id == 'tei-native-rerank' and settings.max_tokens_per_doc is not None:
            raise ModelConfigConflict('binding-incompatible')
        return settings.model_dump()
    except ValidationError:
        raise crypto.Invalid from None


def embedding_settings_incomplete(operation, settings):
    if operation == Operation.DENSE:
        space = settings['space']
        return any(space.get(key) is None for key in ('preprocessing', 'dimension', 'metric', 'normalization'))
    if operation == Operation.SPARSE:
        return any(settings.get(key) is None for key in ('encoding', 'preprocessing', 'vocabulary_size'))
    return False


def manifest_for(adapter_id, adapter_version, operation, path):
    return next((m for m in MANIFESTS if (m.id, m.version, m.operation, m.path) ==
                 (adapter_id, adapter_version, operation, path)), None)


def compatible(manifest, endpoint):
    # Manifests fix the exact relative suffix. Arbitrary valid API prefixes (including proxy prefixes)
    # are explicit connection settings, not inferred provider routes. No URL lookup or I/O.
    if manifest is None or endpoint.get('auth') not in manifest.auth_modes:
        return False
    try:
        return base_prefix(endpoint['base_url'], endpoint['trust']) == endpoint['base_url']
    except crypto.Invalid:
        return False


# These are fixed internal table/column sets, never input SQL identifiers.
TABLES = {'models': ('model_registration', ('name', 'provider_model_id', 'model_revision')),
          'bindings': ('model_binding', ('endpoint_id', 'pool_id', 'operation', 'adapter_id',
                                         'adapter_version', 'path', 'settings'))}

EMBEDDINGS = {Operation.DENSE, Operation.SPARSE}


def ref(identifier, name, **values):
    return {'id': str(identifier), 'name': name, **values}


class ModelConfiguration:
    def __init__(self, entry):
        self.entry = entry
        self.identity = entry.identity

    async def list(self, connection, _install, actor, *, kind, after, scope, csrf, model_filter=None):
        AdminUsers.require_admin(actor)
        self.identity.synchronize(actor, csrf)
        if kind == 'adapters':
            return {'adapters': [{'id': m.id, 'version': m.version, 'operation': m.operation, 'path': m.path,
                                  'auth_modes': m.auth_modes, 'features': sorted(m.features)} for m in MANIFESTS]}
        endpoint_scope = kind == 'endpoint-bindings'
        if endpoint_scope:
            kind = 'bindings'
        table, _ = TABLES[kind]
        if kind == 'bindings':
            extra = ''', CAST(er.config AS text) AS endpoint_config, er.pool_id AS route_pool_id,
                rp.name AS route_pool_name, rp.enabled AS route_pool_enabled, er.concurrency_cap, e.version AS endpoint_version,
                p.name AS pool_name, p.enabled AS pool_enabled, mr.model_revision'''
            joins = '''JOIN model_endpoint e ON e.id=r.endpoint_id
                JOIN model_endpoint_revision er ON (er.endpoint_id, er.version)=(e.id, e.version)
                JOIN model_registration m ON m.id=h.model_id
                JOIN model_registration_revision mr ON (mr.id, mr.version)=(m.id, m.version)
                LEFT JOIN model_capacity_pool p ON p.id=r.pool_id
                LEFT JOIN model_capacity_pool rp ON rp.id=er.pool_id'''
            scope_filter = 'AND r.endpoint_id=:scope' if endpoint_scope else 'AND h.model_id=:scope'
            if endpoint_scope:
                extra += ', m.id AS registration_id, m.version AS registration_version, mr.name AS model_name, mr.provider_model_id'
                scope_filter += ' AND (CAST(:model_filter AS uuid) IS NULL OR m.id=:model_filter)'
        else:
            extra = ''', ARRAY(SELECT DISTINCT br.operation FROM model_binding b JOIN model_binding_revision br USING (id, version)
                WHERE b.model_id=h.id ORDER BY br.operation) AS operations'''
            joins = ''
            scope_filter = 'AND (CAST(:scope AS uuid) IS NULL OR h.id=:scope)'
        rows = (await connection.execute(text(f'''
            SELECT r.*{extra} FROM {table} h JOIN {table}_revision r USING (id, version)
            {joins} WHERE (CAST(:after AS uuid) IS NULL OR h.id>:after) {scope_filter}
            ORDER BY h.id LIMIT :limit
        '''), {'after': after, 'scope': scope, 'limit': PAGE_SIZE + 1, **({'model_filter': model_filter} if endpoint_scope else {})})).all()
        return {'items': [({**self.project(kind, row), 'model': dict(id=str(row.registration_id), version=str(row.registration_version),
                            name=row.model_name, provider_model_id=row.provider_model_id, model_revision=row.model_revision)} if endpoint_scope else self.project(kind, row))
                          for row in rows[:PAGE_SIZE]],
                'next': str(rows[PAGE_SIZE-1].id) if len(rows) > PAGE_SIZE else None}

    @staticmethod
    def project(kind, row):
        value = {'id': str(row.id), 'version': str(row.version)}
        if kind == 'models':
            return {**value, 'name': row.name, 'provider_model_id': row.provider_model_id,
                    'model_revision': row.model_revision, 'operations': row.operations,
                    'has_embeddings': any(operation in EMBEDDINGS for operation in row.operations)}
        pool = ref(row.pool_id, row.pool_name, enabled=row.pool_enabled) if row.pool_id is not None else None
        endpoint = json.loads(row.endpoint_config)
        route_pool = (ref(row.route_pool_id, row.route_pool_name, enabled=row.route_pool_enabled)
                      if row.route_pool_id is not None else None)
        manifest = manifest_for(row.adapter_id, row.adapter_version, row.operation, row.path)
        state = ('capacity-review' if row.legacy_deployment_id is not None else
                 'reference-unavailable' if (pool and not pool['enabled']) or (route_pool and not route_pool['enabled']) else
                 'incompatible' if not compatible(manifest, endpoint) else
                 'embedding-settings-incomplete' if embedding_settings_incomplete(row.operation, row.settings) else
                 'embedding-version-unknown' if row.operation in EMBEDDINGS and row.model_revision is None else 'configured')
        return {**value, 'operation': row.operation, 'adapter_id': row.adapter_id, 'adapter_version': row.adapter_version,
                'path': row.path, 'settings': row.settings, 'state': state, 'pool': pool,
                'endpoint': ref(row.endpoint_id, endpoint['name'], base_url=endpoint['base_url'], auth=endpoint['auth'],
                                concurrency_cap=row.concurrency_cap, pool=route_pool, version=str(row.endpoint_version))}

    async def save(self, key, csrf, kind, supplied, *, identifier=None, expected=None,
                   model=None, model_expected=None):
        async with self.identity.db() as connection:
            await self.identity.installation(connection, lock=True, initialized=True)
            actor, _ = await self.entry.admin(connection, key, csrf, fresh=False)
            async with self.identity.finish_before(connection, *self.entry.session_deadlines(actor, fresh=False)):
                if kind == 'register':
                    # Validate both first, then write both heads and their audit in one transaction.
                    fields = TABLES['models'][1]
                    registration = self.model_values({field: supplied[field] for field in fields})
                    binding = await self.binding_values(connection, {k: v for k, v in supplied.items() if k not in fields})
                    created = await self.write(connection, actor.id, 'models', registration)
                    await self.write(connection, actor.id, 'bindings', binding, model=created)
                    return created
                if identifier is not None:
                    table, _ = TABLES[kind]
                    where = ' AND model_id=:model' if kind == 'bindings' else ''
                    version = await connection.scalar(text(f'SELECT version FROM {table} WHERE id=:id{where} FOR UPDATE'),
                                                      {'id': identifier, 'model': model})
                    if version is None:
                        raise ModelConfigConflict('model-config-missing', 404)
                    if version != expected or version >= VERSION_MAX:
                        raise ModelConfigConflict('model-config-changed')
                if kind == 'models':
                    values = self.model_values(supplied)
                else:
                    version = await connection.scalar(text('SELECT version FROM model_registration WHERE id=:id'), {'id': model})
                    if version is None:
                        raise ModelConfigConflict('binding-reference-unavailable')
                    if version != model_expected:
                        raise ModelConfigConflict('model-config-changed')
                    values = await self.binding_values(connection, supplied)
                    if identifier is not None:
                        old = (await connection.execute(text('''SELECT endpoint_id, pool_id
                            FROM model_binding_revision WHERE id=:id AND version=:version'''),
                            {'id': identifier, 'version': expected})).one()
                        new = (values['endpoint_id'], values['pool_id'])
                        if (self.identity.revision == R1_SCHEMA and tuple(old) != new
                                and await active_physical_lease(connection, (old.endpoint_id, new[0]), (old.pool_id, new[1]))):
                            raise ModelConfigConflict('binding-capacity-occupied')
                return await self.write(connection, actor.id, kind, values, identifier, expected, model)

    @staticmethod
    async def write(connection, actor, kind, values, identifier=None, expected=None, model=None):
        table, columns = TABLES[kind]
        identifier = identifier or uuid.uuid4()
        params = {**values, 'id': identifier, 'version': expected + 1 if expected is not None else 1,
                  'actor': actor, 'model': model}
        if expected is None:
            head_cols, head_vals = (', model_id', ', :model') if kind == 'bindings' else ('', '')
            await connection.execute(text(f'INSERT INTO {table} (id, version{head_cols}) VALUES (:id, :version{head_vals})'), params)
        placeholders = ', '.join('CAST(:settings AS jsonb)' if c == 'settings' else f':{c}' for c in columns)
        await connection.execute(text(f'''INSERT INTO {table}_revision (id, version, actor_id, {', '.join(columns)})
            VALUES (:id, :version, :actor, {placeholders})'''), params)
        if expected is not None:
            change = 'version=:version, enabled=false' if kind == 'bindings' else 'version=:version'
            await connection.execute(text(f'UPDATE {table} SET {change} WHERE id=:id'), params)
            if kind == 'models':
                await connection.execute(text('UPDATE model_binding SET enabled=false WHERE model_id=:id AND enabled'), params)
        return identifier

    @staticmethod
    def model_values(supplied):
        return {'name': pool_text(supplied['name'], 128, required=True),
                'provider_model_id': exact_identity(supplied['provider_model_id']),
                'model_revision': exact_identity(supplied['model_revision'], optional=True)}

    @staticmethod
    async def binding_values(connection, supplied):
        endpoint = canonical_id(supplied['endpoint_id'])
        pool = canonical_id(supplied['pool_id']) if supplied['pool_id'] else None
        route = (await connection.execute(text('''
            SELECT CAST(r.config AS text) AS config, r.pool_id, p.enabled AS pool_enabled
            FROM model_endpoint e JOIN model_endpoint_revision r ON (r.endpoint_id,r.version)=(e.id,e.version)
            LEFT JOIN model_capacity_pool p ON p.id=r.pool_id WHERE e.id=:id
        '''), {'id': endpoint})).one_or_none()
        if route is None or route.pool_id is not None and not route.pool_enabled:
            raise ModelConfigConflict('binding-reference-unavailable')
        if pool is not None and await connection.scalar(text(
                'SELECT enabled FROM model_capacity_pool WHERE id=:id'), {'id': pool}) is not True:
            raise ModelConfigConflict('binding-pool-unavailable')
        manifest = manifest_for(*(supplied[k] for k in ('adapter_id', 'adapter_version', 'operation', 'path')))
        if not compatible(manifest, json.loads(route.config)):
            raise ModelConfigConflict('binding-incompatible')
        settings = operation_settings(manifest, supplied['settings'], allow_incomplete=True)
        return {**supplied, 'endpoint_id': endpoint, 'pool_id': pool, 'settings': json.dumps(settings)}
