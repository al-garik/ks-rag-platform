"""Server-only registry selection. A resolved pin never grants send authority."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import Field, ValidationError
from sqlalchemy import text

from ..identity import crypto
from ..identity.entry import AccountEntry
from ..identity.service import Denied
from ..model_adapters.adapters import OPENAI_MODEL_LIST, TEI_INFO
from ..model_adapters.operations import ContractValue, DenseSpace, Operation, SparseSpace
from .custody import CredentialRef
from .endpoints import EndpointConfig
from .models import (
    EMBEDDINGS, ChatSettings, DenseCandidateSettings, ModelConfigConflict, SparseCandidateSettings, RerankSettings, compatible, exact_identity, manifest_for, operation_settings,
)


class Rejection(StrEnum):
    INVALID_SELECTION = 'invalid-selection'
    UNAVAILABLE = 'registry-unavailable'
    FORBIDDEN = 'candidate-forbidden'
    MISSING = 'binding-missing'
    CHANGED = 'binding-changed'
    OPERATION_MISMATCH = 'operation-mismatch'
    HARD_BLOCKED = 'binding-hard-blocked'
    TRUST_REVOKED = 'endpoint-trust-revoked'
    QUARANTINED = 'endpoint-quarantined'
    CAPACITY_REVIEW = 'capacity-review-required'
    POOL_DISABLED = 'applicable-pool-unavailable'
    INCOMPATIBLE = 'adapter-endpoint-incompatible'
    CREDENTIAL_UNAVAILABLE = 'credential-unavailable'
    EMBEDDING_VERSION_UNKNOWN = 'embedding-version-unknown'
    TEI_PREFIX_UNSUPPORTED = 'tei-prefix-unsupported'
    INVALID_SETTINGS = 'invalid-saved-settings'
    INVALID_OVERRIDE = 'invalid-override'
    DISABLED = 'binding-not-enabled'
    ALREADY_ENABLED = 'candidate-already-enabled'
    UNVERIFIED = 'exact-operation-unverified'


class ResolutionRejected(Exception):
    def __init__(self, reason: Rejection):
        self.reason = reason
        super().__init__(reason.value)


class RevisionRef(ContractValue):
    id: UUID
    version: Annotated[int, Field(gt=0, lt=2**63)]


@dataclass(frozen=True, slots=True)
class AdminCandidate:
    """Explicit saved revisions and current admin session credentials, never part of a pin."""

    expected_binding_version: int
    expected_model: RevisionRef
    expected_endpoint: RevisionRef
    session_digest: bytes = field(repr=False)
    csrf: str = field(repr=False)


class AdapterRef(ContractValue):
    id: str
    version: int
    path: str


class DenseEffectiveSettings(ContractValue):
    space: DenseSpace
    send_dimensions: bool


class EndpointPin(ContractValue):
    endpoint: RevisionRef  # id is also the inherited endpoint capacity key
    pool_ids: tuple[UUID, ...]  # ordered, distinct physical capacity keys, not current caps
    credential: CredentialRef | None
    adapter: AdapterRef
    connection: EndpointConfig


class ControlPlanePin(EndpointPin):
    operation: Literal["openai-model-list", "tei-info"] = "openai-model-list"


class BindingPin(EndpointPin):
    binding: RevisionRef
    model: RevisionRef
    operation: Operation
    provider_model_id: str
    model_revision: str | None
    settings: ChatSettings | DenseEffectiveSettings | SparseSpace | RerankSettings


class EmbeddingInspectionPin(BindingPin):
    # Distinct diagnostic pin: never returned by ordinary resolution.
    operation: Literal[Operation.DENSE, Operation.SPARSE]
    settings: DenseCandidateSettings | SparseCandidateSettings


# READ COMMITTED gives this entire statement one MVCC snapshot. Keep all current
# heads, eligibility and credential metadata in this statement, never a read chain.
_CURRENT = text('''
    SELECT b.id AS binding_id, b.version AS binding_version, b.enabled, b.hard_blocked,
           br.operation, br.adapter_id, br.adapter_version, br.path, br.settings, br.legacy_deployment_id,
           m.id AS model_id, m.version AS model_version, mr.provider_model_id, mr.model_revision,
           e.id AS endpoint_id, e.version AS endpoint_version, e.trust_revoked, e.quarantined,
           er.config, er.credential_version, c.state AS credential_state,
           er.pool_id AS route_pool_id, rp.enabled AS route_pool_enabled,
           br.pool_id AS binding_pool_id, bp.enabled AS binding_pool_enabled,
           v.binding_id IS NOT NULL AS verified
    FROM model_binding b JOIN model_binding_revision br USING (id, version)
    JOIN model_registration m ON m.id=b.model_id
    JOIN model_registration_revision mr ON (mr.id, mr.version)=(m.id, m.version)
    JOIN model_endpoint e ON e.id=br.endpoint_id
    JOIN model_endpoint_revision er ON (er.endpoint_id, er.version)=(e.id, e.version)
    LEFT JOIN model_endpoint_credential c
        ON (c.endpoint_id, c.version)=(er.endpoint_id, er.credential_version) AND c.format=1
    LEFT JOIN model_capacity_pool rp ON rp.id=er.pool_id
    LEFT JOIN model_capacity_pool bp ON bp.id=br.pool_id
    LEFT JOIN model_operation_verification v ON
        (v.binding_id, v.binding_version, v.model_id, v.model_version, v.endpoint_id, v.endpoint_version)
        = (b.id, b.version, m.id, m.version, e.id, e.version)
    WHERE b.id=:binding_id
''')


_CURRENT_ENDPOINT = text('''
    SELECT e.id AS endpoint_id, e.version AS endpoint_version, e.trust_revoked, e.quarantined,
           er.config, er.credential_version, c.state AS credential_state,
           er.pool_id AS route_pool_id, rp.enabled AS route_pool_enabled
    FROM model_endpoint e JOIN model_endpoint_revision er ON (er.endpoint_id, er.version)=(e.id, e.version)
    LEFT JOIN model_endpoint_credential c
        ON (c.endpoint_id, c.version)=(er.endpoint_id, er.credential_version) AND c.format=1
    LEFT JOIN model_capacity_pool rp ON rp.id=er.pool_id
    WHERE e.id=:endpoint_id
''')


def _connection(row, manifest):
    try:
        config = EndpointConfig.parse(row.config)
        if not compatible(manifest, row.config):
            raise crypto.Invalid
    except (crypto.Invalid, KeyError, TypeError, AttributeError):
        raise ResolutionRejected(Rejection.INCOMPATIBLE) from None
    endpoint = _revision(row.endpoint_id, row.endpoint_version)
    credential = None
    if config.auth != 'none':
        if row.credential_version is None or row.credential_state != 'current':
            raise ResolutionRejected(Rejection.CREDENTIAL_UNAVAILABLE)
        credential = CredentialRef(endpoint.id, row.credential_version)
    elif row.credential_version is not None:
        raise ResolutionRejected(Rejection.CREDENTIAL_UNAVAILABLE)
    return endpoint, config, credential


def _settings(manifest, supplied, model_revision, overrides):
    try:
        settings = operation_settings(manifest, supplied)
    except (crypto.Invalid, ModelConfigConflict, ValidationError):
        raise ResolutionRejected(Rejection.INVALID_SETTINGS) from None
    # Saved defaults win unless one explicit request limit narrows the bound.
    # No operation, capability, representation, connection, or credential overrides.
    key = {Operation.CHAT: 'max_output_tokens', Operation.RERANK: 'top_n'}.get(manifest.operation)
    if overrides is not None:
        if type(overrides) is not dict or len(overrides) > 1:
            raise ResolutionRejected(Rejection.INVALID_OVERRIDE)
        if overrides:
            if key is None or key not in overrides or type(value := overrides[key]) is not int or not 1 <= value <= settings[key]:
                raise ResolutionRejected(Rejection.INVALID_OVERRIDE)
            settings[key] = value
    if manifest.operation == Operation.CHAT:
        return ChatSettings.model_validate(settings)
    if manifest.operation == Operation.RERANK:
        return RerankSettings.model_validate(settings)
    if manifest.operation == Operation.DENSE:
        return DenseEffectiveSettings(space=DenseSpace(**settings['space'], model_revision=model_revision),
                                      send_dimensions=settings['send_dimensions'])
    return SparseSpace(**settings, model_revision=model_revision)


def _revision(identity, version):
    return RevisionRef(id=UUID(bytes=identity.bytes), version=version)


def _pin(row, operation, overrides, candidate, *, inspect_embedding=False):
    if row is None:
        raise ResolutionRejected(Rejection.MISSING)
    if candidate is not None and (
        row.binding_version != candidate.expected_binding_version
        or _revision(row.model_id, row.model_version) != candidate.expected_model
        or _revision(row.endpoint_id, row.endpoint_version) != candidate.expected_endpoint
    ):
        raise ResolutionRejected(Rejection.CHANGED)
    if row.operation != operation:
        raise ResolutionRejected(Rejection.OPERATION_MISMATCH)
    if row.hard_blocked:
        raise ResolutionRejected(Rejection.HARD_BLOCKED)
    if row.trust_revoked:
        raise ResolutionRejected(Rejection.TRUST_REVOKED)
    if row.quarantined:
        raise ResolutionRejected(Rejection.QUARANTINED)
    if row.legacy_deployment_id is not None:
        raise ResolutionRejected(Rejection.CAPACITY_REVIEW)
    pools = []
    for pool, enabled in ((row.route_pool_id, row.route_pool_enabled), (row.binding_pool_id, row.binding_pool_enabled)):
        if pool is not None:
            if enabled is not True:
                raise ResolutionRejected(Rejection.POOL_DISABLED)
            if pool not in pools:
                pools.append(UUID(bytes=pool.bytes))
    manifest = manifest_for(row.adapter_id, row.adapter_version, operation, row.path)
    endpoint, config, credential = _connection(row, manifest)
    if candidate is None:
        if not row.enabled:
            raise ResolutionRejected(Rejection.DISABLED)
        if not row.verified:
            raise ResolutionRejected(Rejection.UNVERIFIED)
    elif row.enabled:
        raise ResolutionRejected(Rejection.ALREADY_ENABLED)
    if inspect_embedding and (candidate is None or operation not in EMBEDDINGS or config.trust != 'local'):
        raise ResolutionRejected(Rejection.INCOMPATIBLE)
    if not inspect_embedding and operation in EMBEDDINGS and row.model_revision is None:
        raise ResolutionRejected(Rejection.EMBEDDING_VERSION_UNKNOWN)
    try:
        provider_model_id = exact_identity(row.provider_model_id)
        model_revision = exact_identity(row.model_revision, optional=True)
        pin_type = EmbeddingInspectionPin if inspect_embedding else BindingPin
        if inspect_embedding:
            settings_type = DenseCandidateSettings if operation is Operation.DENSE else SparseCandidateSettings
            settings = settings_type.model_validate(operation_settings(manifest, row.settings, allow_incomplete=True))
        else:
            settings = _settings(manifest, row.settings, model_revision, overrides)
        return pin_type(binding=_revision(row.binding_id, row.binding_version),
                          model=_revision(row.model_id, row.model_version), endpoint=endpoint,
                          pool_ids=tuple(pools), credential=credential, operation=operation,
                          adapter=AdapterRef(id=manifest.id, version=manifest.version, path=manifest.path),
                          connection=config, provider_model_id=provider_model_id, model_revision=model_revision,
                          settings=settings)
    except (crypto.Invalid, ModelConfigConflict, ValidationError):
        raise ResolutionRejected(Rejection.INVALID_SETTINGS) from None


class BindingResolver:
    def __init__(self, entry: AccountEntry):
        self.entry = entry

    @staticmethod
    async def candidate_pin(connection, binding_id, operation, candidate, *, inspect_embedding=False):
        """Use only inside a transaction already holding current admin authority."""
        row = (await connection.execute(_CURRENT, {'binding_id': binding_id})).one_or_none()
        return _pin(row, operation, None, candidate, inspect_embedding=inspect_embedding)

    @staticmethod
    async def runtime_pin(connection, *, binding, model, endpoint, operation):
        """Resolve an enabled caller selection inside the current authority transaction."""
        row = (await connection.execute(_CURRENT, {'binding_id': binding.id})).one_or_none()
        pin = _pin(row, operation, None, None)
        if (pin.binding, pin.model, pin.endpoint) != (binding, model, endpoint):
            raise ResolutionRejected(Rejection.CHANGED)
        return pin

    @staticmethod
    async def control_plane_pin(connection, selection: RevisionRef, *, tei=False):
        """Explicit versioned endpoint selection; no binding or binding pool applies."""
        row = (await connection.execute(_CURRENT_ENDPOINT, {'endpoint_id': selection.id})).one_or_none()
        if row is None:
            raise ResolutionRejected(Rejection.MISSING)
        if row.endpoint_version != selection.version:
            raise ResolutionRejected(Rejection.CHANGED)
        if row.trust_revoked:
            raise ResolutionRejected(Rejection.TRUST_REVOKED)
        if row.quarantined:
            raise ResolutionRejected(Rejection.QUARANTINED)
        if row.route_pool_id is not None and row.route_pool_enabled is not True:
            raise ResolutionRejected(Rejection.POOL_DISABLED)
        manifest = TEI_INFO if tei else OPENAI_MODEL_LIST
        if tei and row.config.get('trust') != 'local':
            raise ResolutionRejected(Rejection.INCOMPATIBLE)
        if tei and urlsplit(row.config.get('base_url', '')).path.endswith('/v1'):
            raise ResolutionRejected(Rejection.TEI_PREFIX_UNSUPPORTED)
        endpoint, config, credential = _connection(row, manifest)
        return ControlPlanePin(endpoint=endpoint, connection=config, credential=credential, operation=manifest.operation,
                               pool_ids=(UUID(bytes=row.route_pool_id.bytes),) if row.route_pool_id else (),
                               adapter=AdapterRef(id=manifest.id, version=manifest.version, path=manifest.path))

    async def resolve(self, binding_id: UUID, operation: Operation, *, overrides: dict | None = None,
                      candidate: AdminCandidate | None = None) -> BindingPin:
        """Read committed current settings; no history fallback, decryption or I/O to providers.

        Ordinary resolution gates the *base* operation, not optional feature use.
        An eventual sender must authorize the actor/operation and exact current refs
        again and enforce current trust, credential custody, feature evidence and caps.
        """
        if type(binding_id) is not UUID or type(operation) is not Operation or (candidate is not None and (
            type(candidate) is not AdminCandidate or type(candidate.expected_binding_version) is not int
            or not 1 <= candidate.expected_binding_version < 2**63
            or type(candidate.expected_model) is not RevisionRef or type(candidate.expected_endpoint) is not RevisionRef
            or type(candidate.session_digest) is not bytes or len(candidate.session_digest) != 32
        )):
            raise ResolutionRejected(Rejection.INVALID_SELECTION)
        identity = self.entry.identity
        try:
            async with identity.db() as connection:
                if candidate is None:
                    row = (await connection.execute(_CURRENT, {'binding_id': binding_id})).one_or_none()
                    return _pin(row, operation, overrides, None)
                await identity.installation(connection, lock=True, initialized=True)
                actor, _ = await self.entry.admin(connection, candidate.session_digest, candidate.csrf, fresh=False)
                async with identity.finish_before(connection, *self.entry.session_deadlines(actor, fresh=False)):
                    row = (await connection.execute(_CURRENT, {'binding_id': binding_id})).one_or_none()
                    return _pin(row, operation, overrides, candidate)
        except Denied:
            raise ResolutionRejected(Rejection.FORBIDDEN) from None
        except crypto.Unavailable:
            raise ResolutionRejected(Rejection.UNAVAILABLE) from None
