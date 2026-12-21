"""Sole server-side path for durable, bounded candidate verification.

No background scheduler. A caller submits an idempotent action and may drive its
queued operation explicitly. A committed send fence can never be driven again.
"""

import asyncio
from base64 import b64decode
import ipaddress
import json
from contextlib import asynccontextmanager, nullcontext
from functools import partial
from dataclasses import dataclass, field
from datetime import timedelta
from enum import StrEnum
from uuid import UUID, uuid4

import httpx
from pydantic import SecretStr, ValidationError
from sqlalchemy import text

from ..identity import crypto
from ..identity.admin import AdminUsers
from ..identity.entry import AccountEntry
from ..identity.service import Denied, ExpiredFreshness
from ..model_adapters import AdapterError, Failure, invoke, stream_chat
from ..model_adapters.adapters import (OPENAI_CHAT, OPENAI_DENSE, TEI_SPARSE, _dense_result, inspect_embedding,
                                        inspect_tei, verify_model_list)
from ..model_adapters import native_dialects, openai_native
from ..model_adapters.operations import (AssistantMessage, Candidate, ChatComplete, ChatRequest, DenseRequest,
                                         InlineImage, ObjectShape, Operation, RerankRequest, SparseRequest, Tool,
                                         ToolCall, ToolResult, UserMessage)
from . import capacity, custody, gateway_ledger as ledger
from .egress import Audience, AudienceCredential, EgressApproval, EgressConnector, Forwarding, Traffic, forwarding_allowed, literal_destination_allowed
from .local_recovery import LocalRecovery, RecoveryUnavailable
from .managed_transport import ManagedHTTPClient, ManagedTransport, managed_tls_context, private_provider_logs
from .models import exact_identity, manifest_for
from .resolution import AdminCandidate, BindingPin, BindingResolver, ControlPlanePin, EmbeddingInspectionPin, Rejection, ResolutionRejected, RevisionRef


class Probe(StrEnum):
    BASIC = 'basic'
    STREAM = 'stream'
    MODEL_LIST = 'model-list'
    DISCOVER = 'discover'
    VISION = 'vision'
    TOOL_CALL = 'tool-call'
    TOOL_RESULT = 'tool-result'
    TEI_INFO = 'tei-info'
    EMBEDDING_SHAPE = 'embedding-shape'


_CONTROL_PROBES = {Probe.MODEL_LIST, Probe.DISCOVER, Probe.TEI_INFO}
_BINDING_PROBES = {Probe.BASIC, Probe.VISION, Probe.TOOL_CALL, Probe.TOOL_RESULT, Probe.EMBEDDING_SHAPE}
_TOOL_PROBES = {Probe.TOOL_CALL, Probe.TOOL_RESULT}
_CATALOG_LIMIT = 64
_CHAT_PROBE_TOKENS = 512
_VERIFY_TOOL = Tool(name='verification_lookup', description='Return the code for the synthetic verification.',
                    arguments=ObjectShape(fields=(('item', 'string'),)))
_VERIFY_ARGUMENTS = {'item': 'test-item'}
_ANSWER_CODE = '6721'
# Generated 32×32 blue PNG; no upload, external fetch or private input.
_BLUE_IMAGE = InlineImage(media_type='image/png', data=b64decode('iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAAJklEQVR4nO3NsQkAAAjAsP7/tF7hIASyp5pjAoFAIBAIBAKB4EmwOkv8Lm7+zY4AAAAASUVORK5CYII='))


@dataclass(frozen=True, slots=True)
class AdminSession:
    digest: bytes = field(repr=False)
    csrf: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class ModelSelection:
    binding: RevisionRef
    model: RevisionRef
    endpoint: RevisionRef
    operation: Operation


@dataclass(frozen=True, slots=True)
class NativeOpenAITurn:
    model: str
    client: openai_native.ChatClient
    max_output_tokens: int | None = None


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
    row = (await db.execute(text('''SELECT approval_id, base_url, trust, auth, forwarding, networks, local_recovery_required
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
    if row.local_recovery_required:
        snapshot['local_recovery_required'] = True
    return approval, snapshot


async def _managed_policy(db, pin, traffic):
    row = (await db.execute(text('''SELECT policy_id,base_url,trust,auth,forwarding,networks
        FROM model_connection_policy WHERE endpoint_id=:id'''), {'id': pin.endpoint.id})).one_or_none()
    if row is None:
        raise _Refusal(Failure.EGRESS_DENIED)
    try:
        approval = EgressApproval(Audience(pin.endpoint, row.base_url, row.trust, row.auth),
                                  tuple(ipaddress.ip_network(n) for n in row.networks), Forwarding(row.forwarding))
    except (ValueError, TypeError):
        raise _Refusal(Failure.EGRESS_DENIED) from None
    if (approval.audience != Audience(pin.endpoint, pin.connection.base_url, pin.connection.trust, pin.connection.auth)
            or not approval.networks or not literal_destination_allowed(approval)
            or not forwarding_allowed(pin.connection.trust, approval.forwarding, traffic)
            or pin.connection.rate_per_minute is not None):
        raise _Refusal(Failure.EGRESS_DENIED)
    return row.policy_id, approval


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
    pin_type = (ControlPlanePin if row.probe in _CONTROL_PROBES else
                EmbeddingInspectionPin if row.probe == Probe.EMBEDDING_SHAPE else BindingPin)
    try:
        return pin_type.model_validate_json(row.pin)
    except ValidationError:
        raise _Refusal(Rejection.INVALID_SETTINGS) from None


def _selection(pin, session):
    return AdminCandidate(pin.binding.version, pin.model, pin.endpoint, session.digest, session.csrf)


def _view(row, *, queued_code=None):
    state = 'settled' if row.completed_at is not None else 'unresolved' if row.attempt_id else 'queued'
    return Verification(row.id, state, row.attempt_id, row.code or queued_code, row.cancel_requested)


def _chat_evidence(result, probe=Probe.BASIC):
    if result.finish == 'filtered':
        return 'provider-filtered'
    if result.finish == 'length':
        return 'chat-output-limit'
    if probe is Probe.TOOL_CALL:
        if (result.finish == 'tool_calls' and len(result.calls) == 1
                and result.calls[0].name == _VERIFY_TOOL.name and result.calls[0].arguments == _VERIFY_ARGUMENTS):
            return 'verified'
        return 'tool-call-not-confirmed'
    output = result.text.strip()
    if probe is Probe.TOOL_RESULT:
        return 'verified' if result.finish == 'stop' and output.rstrip('.') == _ANSWER_CODE else 'tool-result-not-confirmed'
    if probe is Probe.VISION:
        return 'verified' if result.finish == 'stop' and output.lower().rstrip('.') == 'blue' else 'vision-not-confirmed'
    return 'verified' if output else 'no-chat-answer'


def _inspector_probe(binding, probe):
    default = Probe.BASIC if binding else Probe.MODEL_LIST
    if probe is None:
        return default
    if probe not in (_BINDING_PROBES if binding else _CONTROL_PROBES):
        raise GatewayDenied('invalid-selection')
    return probe


def _required_probes(pin):
    probes = [Probe.BASIC]
    if pin.operation is Operation.CHAT:
        if pin.settings.vision:
            probes.append(Probe.VISION)
        if pin.settings.tool_calls:
            probes.extend((Probe.TOOL_CALL, Probe.TOOL_RESULT))
    return probes


def _check_probe(pin, probe):
    if probe in _TOOL_PROBES or probe is Probe.VISION:
        if (not isinstance(pin, BindingPin) or pin.operation is not Operation.CHAT
                or not (pin.settings.vision if probe is Probe.VISION else pin.settings.tool_calls)):
            raise _Refusal('feature-not-declared')


def _catalog(identifiers, credential):
    """Store exact registrar-compatible IDs only, never provider metadata."""
    secret = credential.secret.get_secret_value() if credential else None
    eligible = {}
    for value in identifiers:
        try:
            exact_identity(value)
        except crypto.Invalid:
            continue
        if secret and secret in value:
            continue
        eligible[value] = None
        if len(eligible) > _CATALOG_LIMIT:
            break
    return dict(ids=list(eligible)[:_CATALOG_LIMIT], truncated=len(eligible) > _CATALOG_LIMIT)


def _request(pin, probe=Probe.BASIC):
    question = 'Reply with a short verification response.'
    if pin.operation is Operation.CHAT:
        messages = (UserMessage(text=question),)
        tools = ()
        if probe is Probe.VISION:
            messages = (UserMessage(text='Reply with the single word naming the color of the image.', image=_BLUE_IMAGE),)
        elif probe in _TOOL_PROBES:
            messages = (UserMessage(text='Call verification_lookup with item test-item. Reply only with the code it returns.'),)
            tools = (_VERIFY_TOOL,)
            if probe is Probe.TOOL_RESULT:
                # Separate fixture input validates the result message, without
                # ever executing a tool or replaying provider-generated calls.
                messages += (AssistantMessage(calls=(ToolCall(id='verification_call', name=_VERIFY_TOOL.name,
                    arguments=_VERIFY_ARGUMENTS),)), ToolResult(call_id='verification_call', text=_ANSWER_CODE))
        return ChatRequest(model=pin.provider_model_id, messages=messages, tools=tools,
                           max_output_tokens=min(_CHAT_PROBE_TOKENS, pin.settings.max_output_tokens))
    if pin.operation is Operation.DENSE:
        return DenseRequest(model=pin.provider_model_id, space=pin.settings.space, input_kind='query',
                            texts=(question,), send_dimensions=pin.settings.send_dimensions)
    if pin.operation is Operation.SPARSE:
        return SparseRequest(space=pin.settings, input_kind='query', texts=(question,))
    return RerankRequest(model=pin.provider_model_id, query='Which planet has rings?', top_n=min(2, pin.settings.top_n),
                         candidates=(Candidate(id='first', text='A bicycle has two wheels.'),
                                     Candidate(id='second', text='Saturn has prominent rings.')),
                         max_tokens_per_doc=pin.settings.max_tokens_per_doc)


class ModelGateway:
    def __init__(self, entry: AccountEntry, keys: custody.OperatorKeys, *, connector: EgressConnector | None = None,
                 termination_verifier=None, local_recovery: LocalRecovery | None = None,
                 managed_capacity: capacity.CapacityQueue | None = None):
        self._entry = entry
        self._identity = entry.identity
        self._keys = keys
        self._resolver = BindingResolver(entry)
        self._connector = connector
        # Trusted deployment dependency only. Never accept proof directly from an admin request.
        self._verify_termination = termination_verifier
        self._local_recovery = local_recovery
        self._sender_id = uuid4()
        self._inspector_running: set[UUID] = set()
        self._managed_capacity = managed_capacity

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
        except ExpiredFreshness:
            raise
        except Denied:
            raise GatewayDenied('forbidden') from None

    @staticmethod
    async def _managed_pin(db, session, selection, synthetic):
        fields = dict(endpoint=selection.endpoint, binding=selection.binding, model=selection.model,
                      operation=selection.operation)
        if synthetic:
            probe = Probe.EMBEDDING_SHAPE if selection.operation in (Operation.DENSE, Operation.SPARSE) else Probe.BASIC
            return await ModelGateway._resolve_choice(db, session, **fields, probe=probe)
        return await BindingResolver.runtime_pin(db, **fields)

    @asynccontextmanager
    async def _managed_attempt(self, session, selection, *, manifest, validator, stream=False, terminal=None,
                               synthetic=False, response_validator=None):
        """One operation scope; policy and DB ordering stay outside provider drivers."""
        if self._managed_capacity is None:
            raise GatewayDenied('operation-unavailable')
        loop = asyncio.get_running_loop()
        queue_started = loop.time()
        traffic = Traffic.SYNTHETIC if synthetic else Traffic.CONFIDENTIAL
        async with self._admin(session) as (db, _, actor, _):
            pin = await self._managed_pin(db, session, selection, synthetic)
            current = manifest_for(pin.adapter.id, pin.adapter.version, pin.operation, pin.adapter.path)
            supported = manifest if type(manifest) is tuple else (manifest,)
            if current not in supported or (synthetic and pin.connection.trust != 'local'):
                raise AdapterError(Failure.UNSUPPORTED)
            manifest = current
            policy = await _managed_policy(db, pin, traffic)
            credential = await _credential(db, pin, self._keys)
            keys = capacity.scope_keys(pin.endpoint.id, pin.model.id, pin.pool_ids)
            resources = frozenset(await capacity.configured_caps(db, keys))
            actor_id = actor.id

        lease = await self._managed_capacity.acquire(tuple(resources), actor=actor_id,
            queue_deadline=queue_started + pin.connection.queue_ms / 1000, execute_ms=pin.connection.transport_ms)
        deadline = lease.deadline if lease else loop.time() + pin.connection.transport_ms / 1000
        transport = None
        successful_scope = False
        failure_code = None
        try:
            async def fence(address, *, final):
                if address is not None and not final:
                    return True  # Numeric peer is still checked by the transport, with no second lookup.
                async with self._admin(session) as (db, _, actor, _):
                    if (actor.id != actor_id or await self._managed_pin(db, session, selection, synthetic) != pin
                            or await _managed_policy(db, pin, traffic) != policy
                            or await _credential(db, pin, self._keys) != credential):
                        return False
                    if final:
                        if lease is not None:
                            # Schema/install, actor and session precede arbitration.
                            await capacity.fence_transaction(db)
                        # Config writers take the installation lock (including
                        # SQL edits via triggers). Uncapped needs no arbitration;
                        # capped observes current scopes again under both fences.
                        if frozenset(await capacity.configured_caps(db, keys)) != resources:
                            return False
                        if lease is not None and not await capacity.live_lease(db, lease):
                            return False
                    # The async context must exit successfully (including commit)
                    # before this result can authorize the first write.
                return True

            headers = ()
            if credential is not None:
                if pin.connection.auth != 'bearer':
                    raise AdapterError(Failure.UNSUPPORTED)
                headers = ((b'authorization', b'Bearer ' + credential.secret.get_secret_value().encode('ascii')),)
            target = httpx.URL(pin.connection.base_url + '/' + manifest.path)
            transport = ManagedTransport(target=target, method='POST', tls=managed_tls_context(), approval=policy[1],
                deadline=deadline, fence=fence, validate=partial(validator, pin=pin), owned_headers=headers,
                stream=stream, terminal=terminal)
            async with ManagedHTTPClient(transport, check_status=True, response_validator=response_validator) as client:
                if loop.time() >= deadline:
                    raise AdapterError(Failure.TIMEOUT)
                async with asyncio.timeout_at(deadline):
                    with private_provider_logs():
                        yield pin, client
                successful_scope = True
        except TimeoutError:
            failure_code = Failure.TIMEOUT
        except ValidationError:
            failure_code = Failure.INVALID_REQUEST
        finally:
            # Unsent or observed complete results release now; an early close,
            # malformed semantic result, or uncertain send ages out automatically.
            if lease is not None and (transport is None or not transport.started or
                (transport.body_complete and ((successful_scope and transport.status == 200)
                 or transport.status in (400, 401, 403, 404, 429)))):
                await self._managed_capacity.release_known(lease)
        if failure_code is not None:
            raise AdapterError(failure_code)

    def openai_chat_turn(self, session: AdminSession, selection: ModelSelection, *, stream=False):
        """A native client for one authorized Chat Completions turn, not an agent run."""
        return self._openai_chat_turn(session, selection, stream=stream)

    async def probe_openai_chat(self, session: AdminSession, selection: ModelSelection):
        """Core-owned synthetic input; callers cannot classify their own messages as a probe."""
        async with self._openai_chat_turn(session, selection, synthetic=True) as turn:
            result = await turn.client.chat.completions.create(model=turn.model,
                max_completion_tokens=min(turn.max_output_tokens, _CHAT_PROBE_TOKENS),
                messages=[{'role': 'user', 'content': 'This is a connection check. Reply with the word Saturn.'}])
            choice = result.choices[0]
            return choice.finish_reason == 'stop' and (choice.message.content or '').strip().rstrip('.').lower() == 'saturn'

    @asynccontextmanager
    async def _openai_chat_turn(self, session, selection, *, stream=False, synthetic=False):
        import openai

        def validate(body, *, pin):
            openai_native.chat_request(body, model=pin.provider_model_id, settings=pin.settings, stream=stream)

        error = None
        try:
            async with self._managed_attempt(session, selection, manifest=OPENAI_CHAT, validator=validate,
                    stream=stream, terminal=openai_native.ChatTerminal() if stream else None, synthetic=synthetic,
                    response_validator=None if stream else openai_native.chat_response) as (pin, client):
                lifetime = openai_native.ChatLifetime(client.deadline)
                sdk = openai_native.chat_client(pin.connection.base_url, client, lifetime)
                try:
                    yield NativeOpenAITurn(pin.provider_model_id, sdk, pin.settings.max_output_tokens)
                finally:
                    lifetime.close()
        except (openai.OpenAIError, ValidationError, TimeoutError) as failure:
            error = openai_native.safe_failure(failure)
        if error is not None:
            raise AdapterError(error)

    async def embed_openai(self, session: AdminSession, selection: ModelSelection, texts: tuple[str, ...], *,
                           input_kind='query'):
        """Return a typed indexed batch for the exact saved representation space."""
        import openai

        def validate(body, *, pin):
            openai_native.dense_request(body, model=pin.provider_model_id, settings=pin.settings)

        error = None
        try:
            async with self._managed_attempt(session, selection, manifest=OPENAI_DENSE, validator=validate) as (pin, client):
                request = DenseRequest(model=pin.provider_model_id, space=pin.settings.space, input_kind=input_kind,
                                       texts=texts, send_dimensions=pin.settings.send_dimensions)
                prefix = request.space.query_prefix if input_kind == 'query' else request.space.document_prefix
                options = {'dimensions': request.space.dimension} if request.send_dimensions else {}
                result = await openai_native.sdk_client(pin.connection.base_url, client).embeddings.create(
                    model=request.model, input=[prefix + item for item in request.texts], encoding_format='float', **options)
                return _dense_result(request, result.model_dump())
        except (openai.OpenAIError, ValidationError, TimeoutError) as failure:
            error = openai_native.safe_failure(failure)
        raise AdapterError(error)

    async def embed_sparse(self, session: AdminSession, selection: ModelSelection, texts: tuple[str, ...], *,
                           input_kind='query'):
        def request_for(pin):
            return native_dialects.sparse_payload(pin, texts, input_kind)

        def validate(body, *, pin):
            native_dialects.exact_payload(body, expected=request_for(pin)[1])

        async with self._managed_attempt(session, selection, manifest=TEI_SPARSE, validator=validate) as (pin, client):
            request, body = request_for(pin)
            data = await native_dialects.post(client, pin.connection.base_url, pin.adapter.path, body)
            return native_dialects.sparse_result(request, data)

    async def rerank(self, session: AdminSession, selection: ModelSelection, candidates: tuple[Candidate, ...],
                     query: str, *, top_n=None):
        def request_for(pin):
            manifest = manifest_for(pin.adapter.id, pin.adapter.version, pin.operation, pin.adapter.path)
            request, body = native_dialects.rerank_payload(pin, manifest, candidates, query, top_n)
            return manifest, request, body

        def validate(body, *, pin):
            native_dialects.exact_payload(body, expected=request_for(pin)[2])

        async with self._managed_attempt(session, selection, manifest=native_dialects.RERANK,
                                         validator=validate) as (pin, client):
            manifest, request, body = request_for(pin)
            data = await native_dialects.post(client, pin.connection.base_url, pin.adapter.path, body)
            return native_dialects.rerank_result(request, manifest, data)

    @staticmethod
    async def _owned(db, actor, operation_id):
        row = await ledger.operation(db, operation_id)
        if row is None or row.actor_id != actor.id:
            raise GatewayDenied('operation-unavailable')
        return row

    @staticmethod
    async def _resolve_choice(db, session, endpoint, binding, model, operation, probe=None):
        if binding is None:
            return await BindingResolver.control_plane_pin(db, endpoint, tei=probe is Probe.TEI_INFO)
        selection = AdminCandidate(binding.version, model, endpoint, session.digest, session.csrf)
        return await BindingResolver.candidate_pin(db, binding.id, operation, selection,
                                                   inspect_embedding=probe is Probe.EMBEDDING_SHAPE)

    async def _policy(self, db, pin):
        approval, snapshot = await _approval(db, pin)
        credential = await _credential(db, pin, self._keys)
        if not literal_destination_allowed(approval):
            raise _Refusal(Failure.EGRESS_DENIED)
        if not forwarding_allowed(pin.connection.trust, approval.forwarding, Traffic.SYNTHETIC):
            raise _Refusal('forwarding-policy-incompatible')
        if snapshot.get('local_recovery_required') and not (self._local_recovery and self._local_recovery.available()):
            raise _Refusal('local-recovery-unavailable')
        if pin.connection.rate_per_minute is not None:
            raise _Refusal('rate-policy-unsupported')
        return approval, snapshot, credential

    async def _activation_evidence(self, db, actor, pin, approval):
        # The shape sample is not document-side semantic proof; independent
        # tool-call / result fixtures are not a connected roundtrip.
        if pin.operation in {Operation.DENSE, Operation.SPARSE} or pin.operation is Operation.CHAT and pin.settings.tool_calls:
            return None
        if await ledger.binding_has_unsettled_attempt(db, pin.binding.id):
            return None
        return await ledger.activation_evidence(db, actor.id, pin, json.dumps(approval), _required_probes(pin))

    async def activate_inspector(self, session, *, endpoint, binding, model, operation):
        if binding is None:
            raise GatewayDenied('invalid-selection')
        async with self._admin(session) as (db, _, actor, _):
            try:
                pin = await self._resolve_choice(db, session, endpoint, binding, model, operation)
                _, approval, _ = await self._policy(db, pin)
                if await ledger.capacity(db, pin) is None:
                    return 'ineligible'
                evidence = await self._activation_evidence(db, actor, pin, approval)
                if not evidence:
                    return 'ineligible'
                return 'recorded' if await ledger.activate_binding(db, actor.id, pin, evidence) else 'changed'
            except ResolutionRejected as error:
                return 'replay' if error.reason is Rejection.ALREADY_ENABLED else 'ineligible'
            except _Refusal:
                return 'ineligible'

    async def inspector(self, db, _install, actor, *, session, endpoint, binding, model, operation):
        AdminUsers.require_admin(actor)
        self._identity.synchronize(actor, session.csrf)
        reason = None
        retries_ignored = False
        current = None
        approval = None
        try:
            current = await self._resolve_choice(db, session, endpoint, binding, model, operation)
            retries_ignored = current.connection.retries > 0
            _, approval, _ = await self._policy(db, current)
            if await ledger.capacity(db, current) is None:
                raise _Refusal('capacity-unavailable')
        except (ResolutionRejected, _Refusal) as exc:
            reason = str(exc)
        tei = None
        tei_approval = None
        tei_reason = None
        if binding is None:
            try:
                tei = await self._resolve_choice(db, session, endpoint, binding, model, operation, Probe.TEI_INFO)
                _, tei_approval, _ = await self._policy(db, tei)
                if await ledger.capacity(db, tei) is None:
                    raise _Refusal('capacity-unavailable')
            except (ResolutionRejected, _Refusal) as exc:
                tei_reason = str(exc)
        shape = None
        shape_approval = None
        shape_reason = None
        if binding and operation in {Operation.DENSE, Operation.SPARSE}:
            try:
                shape = await self._resolve_choice(db, session, endpoint, binding, model, operation, Probe.EMBEDDING_SHAPE)
                _, shape_approval, _ = await self._policy(db, shape)
                if await ledger.capacity(db, shape) is None:
                    raise _Refusal('capacity-unavailable')
            except (ResolutionRejected, _Refusal) as exc:
                shape_reason = str(exc)
        rows = await ledger.recent(db, actor.id, endpoint.id, binding and binding.id)
        now = await self._identity.database_time(db)
        results = []
        catalog = None
        discovery_seen = False
        inspection = None
        inspection_seen = False
        shape_result = None
        shape_seen = False
        for row in rows:
            pin = _pin(row)
            if row.completed_at is not None:
                state, code = 'settled', row.code
            elif row.attempt_id is None and row.expires_at <= now:
                state, code = 'settled', 'queue-expired'
            elif row.attempt_id is not None and (row.code or row.id not in self._inspector_running):
                state, code = 'unresolved', row.code
            elif row.code == 'drive-started' or row.id in self._inspector_running:
                state, code = 'pending', None
            else:
                state, code = 'prepared', None
            recovery = bool(state == 'unresolved' and row.approval.get('local_recovery_required'))
            current_match = ((tei == pin and tei_approval == row.approval) if row.probe == Probe.TEI_INFO else
                             (shape == pin and shape_approval == row.approval) if row.probe == Probe.EMBEDDING_SHAPE else
                             (current == pin and approval == row.approval))
            applicable = reason is None and current_match
            at = (row.completed_at or row.submitted_at).isoformat()
            if row.probe == Probe.DISCOVER and applicable and not discovery_seen:
                discovery_seen = True
                if row.catalog is not None and code == 'verified' and state == 'settled':
                    catalog = dict(id=str(row.id), **row.catalog)
            if row.probe == Probe.TEI_INFO and tei_reason is None and current_match and not inspection_seen:
                inspection_seen = True
                if row.tei_metadata is not None and code == 'verified' and state == 'settled':
                    inspection = dict(id=str(row.id), **row.tei_metadata)
            if row.probe == Probe.EMBEDDING_SHAPE and shape_reason is None and current_match and not shape_seen:
                shape_seen = True
                if row.embedding_shape is not None and code == 'verified' and state == 'settled':
                    shape_result = dict(id=str(row.id), **row.embedding_shape)
            results.append(dict(id=str(row.id), state=state, code=code, recovery=recovery, probe=row.probe, at=at,
                                current=current_match,
                                revisions=dict(endpoint=str(pin.endpoint.version),
                                               model=str(pin.model.version) if isinstance(pin, BindingPin) else None,
                                               binding=str(pin.binding.version) if isinstance(pin, BindingPin) else None)))
        ready = bool(binding and reason is None and await self._activation_evidence(db, actor, current, approval))
        return dict(ready=ready, reason=reason, retries_ignored=retries_ignored, results=results, catalog=catalog,
                    tei_reason=tei_reason, inspection=inspection, shape_reason=shape_reason, shape=shape_result)

    @staticmethod
    def _matching(row, actor, probe, endpoint, binding, model, operation):
        if row.actor_id != actor.id:
            raise GatewayDenied('operation-unavailable')
        pin = _pin(row)
        return (row.probe == probe and pin.endpoint == endpoint and (not isinstance(pin, BindingPin) or
                (pin.binding, pin.model, pin.operation) == (binding, model, operation)))

    async def prepare_inspector(self, action, previous, session, *, endpoint, binding, model, operation, probe=None):
        # Register an intent without sending. The browser only requests the
        # one-shot drive after this preparation is acknowledged.
        probe = _inspector_probe(binding, probe)
        async with self._admin(session) as (db, _, actor, now):
            existing = await ledger.operation(db, action)
            if existing is not None:
                return ('replay' if self._matching(existing, actor, probe, endpoint, binding, model, operation)
                        else 'conflict')
            latest = await ledger.recent(db, actor.id, endpoint.id, binding and binding.id, limit=1)
            latest = latest[0] if latest else None
            if previous != (latest.id if latest else None):
                return 'changed'
            if latest and latest.completed_at is None and (latest.attempt_id is not None or latest.expires_at > now):
                return 'in-progress'
            try:
                pin = await self._resolve_choice(db, session, endpoint, binding, model, operation, probe)
                _check_probe(pin, probe)
                _, approval, _ = await self._policy(db, pin)
                if await ledger.capacity(db, pin) is None:
                    return 'ineligible'
            except (ResolutionRejected, _Refusal):
                return 'ineligible'
            await ledger.create(db, action, actor.id, pin, json.dumps(approval), probe,
                                now + timedelta(milliseconds=pin.connection.queue_ms), code='inspector-prepared')
            return 'prepared'

    async def run_inspector(self, action, session, *, endpoint, binding, model, operation, probe=None):
        probe = _inspector_probe(binding, probe)
        async with self._admin(session) as (db, _, actor, _):
            row = await self._owned(db, actor, action)
            if not self._matching(row, actor, probe, endpoint, binding, model, operation):
                return 'conflict'
            if not await ledger.claim_inspector(db, action):
                return 'replay'
        self._inspector_running.add(action)
        try:
            await self.run(action, session, refuse_at_capacity=True)
        finally:
            self._inspector_running.discard(action)
        return 'recorded'

    async def submit(self, operation_id: UUID, session: AdminSession, *, endpoint: RevisionRef,
                     binding: RevisionRef | None = None, model: RevisionRef | None = None,
                     operation: Operation | None = None, probe: Probe = Probe.BASIC) -> Verification:
        if (type(operation_id) is not UUID or type(endpoint) is not RevisionRef or type(probe) is not Probe
                or (probe in _CONTROL_PROBES and any(v is not None for v in (binding, model, operation)))
                or (probe not in _CONTROL_PROBES and (type(binding) is not RevisionRef or type(model) is not RevisionRef
                    or type(operation) is not Operation or (probe is Probe.STREAM and operation is not Operation.CHAT)))):
            raise GatewayDenied('invalid-selection')
        async with self._admin(session) as (db, _, actor, now):
            row = await ledger.operation(db, operation_id)
            if row is not None:
                if not self._matching(row, actor, probe, endpoint, binding, model, operation):
                    raise GatewayDenied('operation-conflict')
            else:
                if probe in _CONTROL_PROBES:
                    pin = await self._resolver.control_plane_pin(db, endpoint, tei=probe is Probe.TEI_INFO)
                else:
                    selection = AdminCandidate(binding.version, model, endpoint, session.digest, session.csrf)
                    pin = await self._resolver.candidate_pin(db, binding.id, operation, selection,
                                                             inspect_embedding=probe is Probe.EMBEDDING_SHAPE)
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

    async def _check(self, db, row, pin, session):
        if row.attempt_id or row.completed_at is not None:
            raise _Refusal('already-driven')
        if row.expires_at <= await self._identity.database_time(db):
            raise _Refusal('queue-expired')
        try:
            current = (await self._resolver.candidate_pin(db, pin.binding.id, pin.operation, _selection(pin, session),
                                                          inspect_embedding=row.probe == Probe.EMBEDDING_SHAPE)
                       if isinstance(pin, BindingPin) else await self._resolver.control_plane_pin(db, pin.endpoint, tei=row.probe == Probe.TEI_INFO))
        except ResolutionRejected as exc:
            raise _Refusal(exc.reason) from None
        if current != pin:
            raise _Refusal(Rejection.CHANGED)
        _check_probe(pin, Probe(row.probe))
        approval, snapshot, credential = await self._policy(db, pin)
        if snapshot != row.approval:
            raise _Refusal(Failure.EGRESS_DENIED)
        cap = await ledger.capacity(db, pin)
        if cap is not True:
            raise _Refusal('capacity-unavailable' if cap is None else 'at-capacity')
        return approval, credential, snapshot

    async def _receipt(self, operation_id, attempt_id, code, *, terminal, catalog=None, tei_metadata=None, embedding_shape=None):
        async with self._identity.db() as db:
            await self._identity.installation(db, lock=True, initialized=True)
            if terminal:
                await ledger.finish(db, operation_id, attempt_id, code, catalog=catalog, tei_metadata=tei_metadata, embedding_shape=embedding_shape)
            else:
                await ledger.note_uncertain(db, operation_id, attempt_id, code)

    async def run(self, operation_id: UUID, session: AdminSession, *, refuse_at_capacity=False) -> Verification:
        """Drive only the original queued effect; a busy call remains queued until its deadline."""
        if self._managed_capacity is not None:
            raise GatewayDenied('superseded-operation')
        attempt_id = None
        refusal = None
        owned = False
        try:
            async with self._admin(session) as (db, _, actor, _):
                row = await self._owned(db, actor, operation_id)
                owned = True
                if row.attempt_id or row.completed_at is not None:
                    return _view(row)
                pin = _pin(row)
                approval, credential, snapshot = await self._check(db, row, pin, session)
                probe = Probe(row.probe)

            async def fence(_pin_value, _traffic, _policy, _address, *, send=False):
                nonlocal attempt_id, refusal
                try:
                    async with self._admin(session) as (db, _, actor, _):
                        row = await self._owned(db, actor, operation_id)
                        current_approval, current_credential, _ = await self._check(db, row, pin, session)
                        if current_approval != approval or current_credential != credential:
                            raise _Refusal(Failure.EGRESS_DENIED)
                        if send:
                            # Set before commit: losing its acknowledgement never
                            # permits a write or release. Only returning True does.
                            attempt_id = uuid4()
                            if not await ledger.authorize(db, pin, operation_id, attempt_id, self._sender_id,
                                                          recovery_lock=locked.identity if locked else None):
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

            guard = self._local_recovery.sending() if snapshot.get('local_recovery_required') else nullcontext()
            catalog = None
            tei_metadata = None
            embedding_shape = None
            with guard as locked:
                connector = self._connector if self._connector is not None else EgressConnector()
                attempt = connector.attempt(pin, traffic=Traffic.SYNTHETIC, approval=approval,
                                                  credential=credential, authorize=fence, before_send=before_send)
                terminal_code = 'verified'
                async with asyncio.timeout(30):
                    if probe is Probe.TEI_INFO:
                        info = await inspect_tei(attempt)
                        try:
                            identifier = exact_identity(info.model_id)
                        except crypto.Invalid:
                            terminal_code = 'tei-id-unusable'
                        else:
                            try:
                                revision = exact_identity(info.model_revision, optional=True)
                            except crypto.Invalid:
                                revision = None
                            tei_metadata = json.dumps(dict(model_id=identifier, model_revision=revision, operation=info.operation,
                                                           max_input_length=info.max_input_length), ensure_ascii=False)
                    elif probe in _CONTROL_PROBES:
                        identifiers = await verify_model_list(attempt)
                        if probe is Probe.DISCOVER:
                            catalog = json.dumps(_catalog(identifiers, credential), ensure_ascii=False)
                    else:
                        manifest = manifest_for(pin.adapter.id, pin.adapter.version, pin.operation, pin.adapter.path)
                        if probe is Probe.EMBEDDING_SHAPE:
                            settings = pin.settings
                            options = (dict(query_prefix=settings.space.query_prefix,
                                            dimensions=settings.space.dimension if settings.send_dimensions else None)
                                       if pin.operation is Operation.DENSE else dict(query_prompt=settings.query_prompt))
                            observed = await inspect_embedding(manifest, attempt, model=pin.provider_model_id, **options)
                            embedding_shape = json.dumps(observed)
                        elif probe is Probe.STREAM:
                            request = _request(pin, probe)
                            completed = False
                            async with stream_chat(manifest, request, attempt) as stream:
                                async for event in stream:
                                    if isinstance(event, ChatComplete):
                                        completed = True
                                        terminal_code = _chat_evidence(event.result)
                            if not completed:
                                raise AdapterError(Failure.INCOMPLETE_STREAM)
                        else:
                            result = await invoke(manifest, _request(pin, probe), attempt)
                            if pin.operation is Operation.CHAT:
                                terminal_code = _chat_evidence(result, probe)
        except (_Refusal, AdapterError, TimeoutError, ValidationError, RecoveryUnavailable) as exc:
            if not owned:
                raise
            code = refusal or (str(exc) if isinstance(exc, (_Refusal, AdapterError)) else
                               Failure.TIMEOUT if isinstance(exc, TimeoutError) else
                               'local-recovery-unavailable' if isinstance(exc, RecoveryUnavailable) else Failure.INVALID_REQUEST)
            if code not in {'already-driven', 'forbidden', 'ledger-unavailable'} and (code != 'at-capacity' or refuse_at_capacity):
                await self._receipt(operation_id, attempt_id, code, terminal=attempt_id is None)
            return await self._status(operation_id, session, code)
        else:
            if attempt_id is None:
                raise crypto.Unavailable
            # Only a successfully parsed complete operation (or dialect-specific
            # streaming terminal) establishes termination. No raw provider data.
            metadata = ({'catalog': catalog} if catalog is not None else {'tei_metadata': tei_metadata} if tei_metadata is not None else
                        {'embedding_shape': embedding_shape} if embedding_shape is not None else {})
            await self._receipt(operation_id, attempt_id, terminal_code, terminal=True, **metadata)
            return await self.status(operation_id, session)

    async def _status(self, operation_id, session, queued_code):
        async with self._admin(session) as (db, _, actor, _):
            row = await self._owned(db, actor, operation_id)
            return _view(row, queued_code=queued_code if row.attempt_id is None and row.completed_at is None else None)

    async def reconcile_inspector(self, operation_id, session, *, endpoint, binding, model, operation):
        async with self._admin(session, fresh=True) as (db, _, actor, _):
            row = await self._owned(db, actor, operation_id)
            probes = _BINDING_PROBES if binding else _CONTROL_PROBES
            pin = _pin(row)
            # Close historical uncertainty even after an endpoint or binding edit.
            # Scope by stable inspector identity; never apply old proof to a new attempt.
            if row.probe not in probes or (pin.binding.id != binding.id if binding else pin.endpoint.id != endpoint.id):
                return 'conflict'
            attempt = row.attempt_id
        return 'recorded' if attempt and await self.reconcile(operation_id, attempt, session) else 'proof-unavailable'

    async def reconcile(self, operation_id: UUID, attempt_id: UUID, session: AdminSession) -> bool:
        """Fresh administration plus an independent exact-attempt proof."""
        async with self._admin(session, fresh=True) as (db, _, _, _):
            row = await ledger.operation(db, operation_id)
            if row is None or row.attempt_id != attempt_id or row.completed_at is not None:
                return False
            target = UnresolvedAttempt(operation_id, attempt_id, row.sender_id, _pin(row).endpoint)
            local = row.approval.get('local_recovery_required') is True
            approval_id = UUID(row.approval['id']) if local else None
            recovery_lock = row.recovery_lock
        if local:
            proof = self._local_recovery.verify(target, approval_id, recovery_lock) if self._local_recovery else None
        elif self._verify_termination:
            try:
                async with asyncio.timeout(10):
                    proof = await self._verify_termination(target)
            except TimeoutError:
                return False
        else:
            return False
        if (type(proof) is not VerifiedTermination or proof.attempt != target or type(proof.evidence_id) is not UUID
                or type(proof.resolution) is not Reconciliation):
            return False
        async with self._admin(session, fresh=True) as (db, _, actor, _):
            row = await ledger.operation(db, operation_id)
            if (row is None or row.attempt_id != attempt_id or row.completed_at is not None
                    or row.sender_id != target.sender_id or row.recovery_lock != recovery_lock
                    or (local and row.approval['id'] != str(approval_id))):
                return False
            inserted = await db.scalar(text('''INSERT INTO model_gateway_reconciliation
                (attempt_id, operator_id, evidence_id, resolution) VALUES (:attempt, :actor, :evidence, :resolution)
                ON CONFLICT DO NOTHING RETURNING attempt_id'''), dict(attempt=attempt_id, actor=actor.id,
                evidence=proof.evidence_id, resolution=proof.resolution))
            return inserted is not None and await ledger.finish(db, operation_id, attempt_id, proof.resolution)
