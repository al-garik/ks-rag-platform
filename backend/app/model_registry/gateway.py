"""Sole server-side path for durable, bounded candidate verification.

No background scheduler. A caller submits an idempotent action and may drive its
queued operation explicitly. A committed send fence can never be driven again.
"""

import asyncio
import ipaddress
import json
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import timedelta
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import SecretStr, ValidationError
from sqlalchemy import text

from ..identity import crypto
from ..identity.entry import AccountEntry
from ..identity.service import Denied
from ..model_adapters import AdapterError, Failure, invoke, stream_chat
from ..model_adapters.adapters import verify_model_list
from ..model_adapters.operations import (Candidate, ChatComplete, ChatRequest, DenseRequest, Operation, RerankRequest,
                                         SparseRequest, UserMessage)
from . import custody, gateway_ledger as ledger
from .egress import Audience, AudienceCredential, EgressApproval, EgressConnector, Forwarding, Traffic
from .models import manifest_for
from .resolution import AdminCandidate, BindingPin, BindingResolver, ControlPlanePin, Rejection, ResolutionRejected, RevisionRef


class Probe(StrEnum):
    BASIC = 'basic'
    STREAM = 'stream'
    MODEL_LIST = 'model-list'


@dataclass(frozen=True, slots=True)
class AdminSession:
    digest: bytes = field(repr=False)
    csrf: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Verification:
    operation_id: UUID
    state: str
    attempt_id: UUID | None
    code: str | None
    cancel_requested: bool


class GatewayDenied(Exception):
    """No operation metadata is exposed on an authority denial."""


class _Refusal(Exception):
    pass


class Reconciliation(StrEnum):
    TERMINATION = 'confirmed-termination'
    RESET = 'operator-reset'


@dataclass(frozen=True, slots=True)
class UnresolvedAttempt:
    operation_id: UUID
    attempt_id: UUID
    sender_id: UUID
    endpoint: RevisionRef


@dataclass(frozen=True, slots=True)
class VerifiedTermination:
    """Only a trusted deployment verifier may issue this assertion."""
    attempt: UnresolvedAttempt
    evidence_id: UUID
    resolution: Reconciliation


async def _approval(db, pin):
    params = dict(id=pin.endpoint.id, version=pin.endpoint.version)
    row = (await db.execute(text('''SELECT approval_id, base_url, trust, auth, forwarding, networks
        FROM model_egress_approval WHERE endpoint_id=:id AND endpoint_version=:version'''), params)).one_or_none()
    if row is None:
        raise _Refusal(Failure.EGRESS_DENIED)
    try:
        approval = EgressApproval(Audience(pin.endpoint, row.base_url, row.trust, row.auth),
                                  tuple(ipaddress.ip_network(n) for n in row.networks), Forwarding(row.forwarding))
    except (ValueError, TypeError):
        raise _Refusal(Failure.EGRESS_DENIED) from None
    if approval.audience != Audience(pin.endpoint, pin.connection.base_url, pin.connection.trust, pin.connection.auth):
        raise _Refusal(Failure.EGRESS_DENIED)
    snapshot = dict(id=str(row.approval_id), base_url=row.base_url, trust=row.trust, auth=row.auth,
                    forwarding=row.forwarding, networks=[str(network) for network in approval.networks])
    return approval, snapshot


async def _credential(db, pin, keys):
    if pin.credential is None:
        return None
    ref = pin.credential
    # The credential is created by a replace action at its originating endpoint
    # revision. A later endpoint revision can retain that credential version;
    # validate against the *origin* audience, not the later revision's assertion.
    row = (await db.execute(text('''SELECT c.key_id, c.nonce, c.ciphertext, er.config
        FROM model_endpoint_credential c JOIN model_endpoint_revision er ON
            (er.endpoint_id, er.version, er.credential_version)=(c.endpoint_id, c.version, c.version)
        WHERE c.endpoint_id=:id AND c.version=:version AND c.state='current' AND c.format=1'''),
        dict(id=ref.identity, version=ref.version))).one_or_none()
    if row is None:
        raise _Refusal(Rejection.CREDENTIAL_UNAVAILABLE)
    try:
        audience = Audience(pin.endpoint, row.config['base_url'], row.config['trust'], row.config['auth'])
        if audience != Audience(pin.endpoint, pin.connection.base_url, pin.connection.trust, pin.connection.auth):
            raise custody.CustodyError('credential audience unavailable')
        envelope = custody.Envelope(UUID(bytes=row.key_id.bytes), row.nonce, row.ciphertext)
        key = keys.for_key(envelope.key_id).open(ref, envelope).decode('ascii')
        if not 1 <= len(key) <= 1024 or any(not 33 <= ord(c) <= 126 for c in key):
            raise custody.CustodyError('credential unavailable')
        return AudienceCredential(audience, ref, SecretStr(key))
    except (custody.CustodyError, KeyError, TypeError, UnicodeError):
        raise _Refusal(Rejection.CREDENTIAL_UNAVAILABLE) from None


def _pin(row):
    pin_type = ControlPlanePin if row.probe == Probe.MODEL_LIST else BindingPin
    try:
        return pin_type.model_validate_json(row.pin)
    except ValidationError:
        raise _Refusal(Rejection.INVALID_SETTINGS) from None


def _selection(pin, session):
    return AdminCandidate(pin.binding.version, pin.model, pin.endpoint, session.digest, session.csrf)


def _view(row, *, queued_code=None):
    state = 'settled' if row.completed_at is not None else 'unresolved' if row.attempt_id else 'queued'
    return Verification(row.id, state, row.attempt_id, row.code or queued_code, row.cancel_requested)


def _request(pin):
    question = 'Reply with a short verification response.'
    if pin.operation is Operation.CHAT:
        return ChatRequest(model=pin.provider_model_id, messages=(UserMessage(text=question),),
                           max_output_tokens=min(32, pin.settings.max_output_tokens))
    if pin.operation is Operation.DENSE:
        return DenseRequest(model=pin.provider_model_id, space=pin.settings.space, input_kind='query',
                            texts=(question,), send_dimensions=pin.settings.send_dimensions)
    if pin.operation is Operation.SPARSE:
        return SparseRequest(space=pin.settings, input_kind='query', texts=(question,))
    return RerankRequest(model=pin.provider_model_id, query='verification', top_n=1,
                         candidates=(Candidate(id='verification', text=question),),
                         max_tokens_per_doc=pin.settings.max_tokens_per_doc)


class ModelGateway:
    def __init__(self, entry: AccountEntry, keys: custody.OperatorKeys, *, connector: EgressConnector | None = None,
                 termination_verifier=None):
        self._entry = entry
        self._identity = entry.identity
        self._keys = keys
        self._resolver = BindingResolver(entry)
        self._connector = connector
        # Trusted deployment dependency only. Never accept proof directly from an admin request.
        self._verify_termination = termination_verifier
        self._sender_id = uuid4()

    @asynccontextmanager
    async def _admin(self, session, *, fresh=False):
        if type(session) is not AdminSession or type(session.digest) is not bytes or len(session.digest) != 32:
            raise GatewayDenied('forbidden')
        try:
            async with self._identity.db() as db:
                install = await self._identity.installation(db, lock=True, initialized=True)
                actor, now = await self._entry.admin(db, session.digest, session.csrf, fresh=fresh)
                async with self._identity.finish_before(db, *self._entry.session_deadlines(actor, fresh=fresh)):
                    yield db, install, actor, now
        except Denied:
            raise GatewayDenied('forbidden') from None

    @staticmethod
    async def _owned(db, actor, operation_id):
        row = await ledger.operation(db, operation_id)
        if row is None or row.actor_id != actor.id:
            raise GatewayDenied('operation-unavailable')
        return row

    async def submit(self, operation_id: UUID, session: AdminSession, *, endpoint: RevisionRef,
                     binding: RevisionRef | None = None, model: RevisionRef | None = None,
                     operation: Operation | None = None, probe: Probe = Probe.BASIC) -> Verification:
        if (type(operation_id) is not UUID or type(endpoint) is not RevisionRef or type(probe) is not Probe
                or (probe is Probe.MODEL_LIST and any(v is not None for v in (binding, model, operation)))
                or (probe is not Probe.MODEL_LIST and (type(binding) is not RevisionRef or type(model) is not RevisionRef
                    or type(operation) is not Operation or (probe is Probe.STREAM and operation is not Operation.CHAT)))):
            raise GatewayDenied('invalid-selection')
        async with self._admin(session) as (db, _, actor, now):
            row = await ledger.operation(db, operation_id)
            if row is not None:
                if row.actor_id != actor.id:
                    raise GatewayDenied('operation-unavailable')
                pin = _pin(row)
                if (row.probe != probe or pin.endpoint != endpoint or (isinstance(pin, BindingPin) and
                        (pin.binding, pin.model, pin.operation) != (binding, model, operation))):
                    raise GatewayDenied('operation-conflict')
            else:
                if probe is Probe.MODEL_LIST:
                    pin = await self._resolver.control_plane_pin(db, endpoint)
                else:
                    selection = AdminCandidate(binding.version, model, endpoint, session.digest, session.csrf)
                    pin = await self._resolver.candidate_pin(db, binding.id, operation, selection)
                try:
                    _, approval = await _approval(db, pin)
                except _Refusal as exc:
                    raise GatewayDenied(str(exc)) from None
                await ledger.create(db, operation_id, actor.id, pin, json.dumps(approval), probe,
                                    now + timedelta(milliseconds=pin.connection.queue_ms))
                row = await ledger.operation(db, operation_id)
            return _view(row)

    async def status(self, operation_id: UUID, session: AdminSession) -> Verification:
        async with self._admin(session) as (db, _, actor, _):
            return _view(await self._owned(db, actor, operation_id))

    async def cancel(self, operation_id: UUID, session: AdminSession) -> Verification:
        async with self._admin(session) as (db, _, actor, _):
            await ledger.cancel(db, await self._owned(db, actor, operation_id))
            return _view(await self._owned(db, actor, operation_id))

    async def _check(self, db, install, row, pin, session):
        if row.attempt_id or row.completed_at is not None:
            raise _Refusal('already-driven')
        if row.expires_at <= await self._identity.database_time(db):
            raise _Refusal('queue-expired')
        try:
            current = (await self._resolver.candidate_pin(db, pin.binding.id, pin.operation, _selection(pin, session))
                       if isinstance(pin, BindingPin) else await self._resolver.control_plane_pin(db, pin.endpoint))
        except ResolutionRejected as exc:
            raise _Refusal(exc.reason) from None
        if current != pin:
            raise _Refusal(Rejection.CHANGED)
        approval, snapshot = await _approval(db, pin)
        if snapshot != row.approval:
            raise _Refusal(Failure.EGRESS_DENIED)
        credential = await _credential(db, pin, self._keys)
        cap = await ledger.capacity(db, install.id, pin)
        if cap is not True:
            raise _Refusal('capacity-unavailable' if cap is None else 'at-capacity')
        # An operational rate limit is not a concurrency cap. Fail closed rather
        # than ignoring a saved rate policy; retries are always disabled here.
        if pin.connection.rate_per_minute is not None:
            raise _Refusal('rate-policy-unsupported')
        return approval, credential

    async def _receipt(self, operation_id, attempt_id, code, *, terminal):
        async with self._identity.db() as db:
            await self._identity.installation(db, lock=True, initialized=True)
            if terminal:
                await ledger.finish(db, operation_id, attempt_id, code)
            else:
                await ledger.note_uncertain(db, operation_id, attempt_id, code)

    async def run(self, operation_id: UUID, session: AdminSession) -> Verification:
        """Drive only the original queued effect; a busy call remains queued until its deadline."""
        attempt_id = None
        refusal = None
        owned = False
        try:
            async with self._admin(session) as (db, install, actor, _):
                row = await self._owned(db, actor, operation_id)
                owned = True
                if row.attempt_id or row.completed_at is not None:
                    return _view(row)
                pin = _pin(row)
                approval, credential = await self._check(db, install, row, pin, session)
                probe = Probe(row.probe)

            async def fence(_pin_value, _traffic, _policy, _address, *, send=False):
                nonlocal attempt_id, refusal
                try:
                    async with self._admin(session) as (db, install, actor, _):
                        row = await self._owned(db, actor, operation_id)
                        current_approval, current_credential = await self._check(db, install, row, pin, session)
                        if current_approval != approval or current_credential != credential:
                            raise _Refusal(Failure.EGRESS_DENIED)
                        if send:
                            # Set before commit: losing its acknowledgement never
                            # permits a write or release. Only returning True does.
                            attempt_id = uuid4()
                            if not await ledger.authorize(db, install.id, pin, operation_id, attempt_id, self._sender_id):
                                raise _Refusal('queue-expired')
                            # This includes time blocked on inserting any charge.
                            # The exception escapes the transaction, rolling back all writes.
                            if row.expires_at <= await self._identity.database_time(db):
                                raise _Refusal('queue-expired')
                    return True
                except _Refusal as exc:
                    refusal = str(exc)
                    if refusal == 'queue-expired':
                        attempt_id = None
                except GatewayDenied:
                    refusal = 'forbidden'
                except crypto.Unavailable:
                    refusal = 'ledger-unavailable'
                return False

            async def before_send(*args):
                return await fence(*args, send=True)

            connector = self._connector if self._connector is not None else EgressConnector()
            attempt = connector.attempt(pin, traffic=Traffic.SYNTHETIC, approval=approval,
                                              credential=credential, authorize=fence, before_send=before_send)
            filtered = False
            async with asyncio.timeout(30):
                if probe is Probe.MODEL_LIST:
                    await verify_model_list(attempt)
                else:
                    manifest = manifest_for(pin.adapter.id, pin.adapter.version, pin.operation, pin.adapter.path)
                    request = _request(pin)
                    if probe is Probe.STREAM:
                        completed = False
                        async with stream_chat(manifest, request, attempt) as stream:
                            async for event in stream:
                                if isinstance(event, ChatComplete):
                                    completed = True
                                    filtered = event.result.finish == 'filtered'
                        if not completed:
                            raise AdapterError(Failure.INCOMPLETE_STREAM)
                    else:
                        result = await invoke(manifest, request, attempt)
                        filtered = pin.operation is Operation.CHAT and result.finish == 'filtered'
        except (_Refusal, AdapterError, TimeoutError, ValidationError) as exc:
            if not owned:
                raise
            code = refusal or (str(exc) if isinstance(exc, (_Refusal, AdapterError)) else
                               Failure.TIMEOUT if isinstance(exc, TimeoutError) else Failure.INVALID_REQUEST)
            if code not in {'already-driven', 'at-capacity', 'forbidden', 'ledger-unavailable'}:
                await self._receipt(operation_id, attempt_id, code, terminal=attempt_id is None)
            return await self._status(operation_id, session, code)
        else:
            if attempt_id is None:
                raise crypto.Unavailable
            # Only a successfully parsed complete operation (or dialect-specific
            # streaming terminal) establishes termination. No raw provider data.
            await self._receipt(operation_id, attempt_id, 'provider-filtered' if filtered else 'verified', terminal=True)
            return await self.status(operation_id, session)

    async def _status(self, operation_id, session, queued_code):
        async with self._admin(session) as (db, _, actor, _):
            row = await self._owned(db, actor, operation_id)
            return _view(row, queued_code=queued_code if row.attempt_id is None and row.completed_at is None else None)

    async def reconcile(self, operation_id: UUID, attempt_id: UUID, session: AdminSession) -> bool:
        """A fresh admin can request reconciliation, never assert its own proof.

        The verifier independently establishes both no continuing provider work and
        no possible future handoff by this exact sender. No DB locks during verification.
        """
        if self._verify_termination is None:
            return False
        async with self._admin(session, fresh=True) as (db, _, _, _):
            row = await ledger.operation(db, operation_id)
            if row is None or row.attempt_id != attempt_id or row.completed_at is not None:
                return False
            target = UnresolvedAttempt(operation_id, attempt_id, row.sender_id, _pin(row).endpoint)
        try:
            async with asyncio.timeout(10):
                proof = await self._verify_termination(target)
        except TimeoutError:
            return False
        if (type(proof) is not VerifiedTermination or proof.attempt != target or type(proof.evidence_id) is not UUID
                or type(proof.resolution) is not Reconciliation):
            return False
        async with self._admin(session, fresh=True) as (db, _, actor, _):
            row = await ledger.operation(db, operation_id)
            if row is None or row.attempt_id != attempt_id or row.completed_at is not None or row.sender_id != target.sender_id:
                return False
            inserted = await db.scalar(text('''INSERT INTO model_gateway_reconciliation
                (attempt_id, operator_id, evidence_id, resolution) VALUES (:attempt, :actor, :evidence, :resolution)
                ON CONFLICT DO NOTHING RETURNING attempt_id'''), dict(attempt=attempt_id, actor=actor.id,
                evidence=proof.evidence_id, resolution=proof.resolution))
            return inserted is not None and await ledger.finish(db, operation_id, attempt_id, proof.resolution)
