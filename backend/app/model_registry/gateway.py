"""One managed invocation boundary for exact saved model bindings."""

import asyncio
import ipaddress
import json
from contextlib import asynccontextmanager
from functools import partial
from dataclasses import dataclass, field
from uuid import UUID

import httpx
from pydantic import SecretStr, ValidationError
from sqlalchemy import text

from ..identity.entry import AccountEntry
from ..identity.service import Denied, ExpiredFreshness
from ..model_adapters import AdapterError, Failure
from ..model_adapters.adapters import (
    ANTHROPIC_CHAT, AZURE_CHAT, AZURE_DENSE, GEMINI_CHAT, GEMINI_DENSE, OPENAI_CHAT, OPENAI_DENSE,
    OPENAI_MODEL_LIST, TEI_INFO, TEI_RERANK, TEI_SPARSE, _dense_result,
)
from ..model_adapters import anthropic_native, gemini_native, native_dialects, openai_native
from ..model_adapters.operations import Candidate, DenseRequest, Operation, RerankRequest, SparseRequest
from . import capacity, custody
from .deployment_check import DeploymentCheckDenied, FrozenPreview
from .egress import Audience, AudienceCredential, EgressApproval, Forwarding, Traffic, forwarding_allowed, literal_destination_allowed
from .managed_transport import ManagedHTTPClient, ManagedTransport, managed_tls_context, private_provider_logs
from .models import manifest_for
from .resolution import AdminCandidate, BindingResolver, Rejection, ResolutionRejected, RevisionRef


_CHAT_PROBE_TOKENS = 512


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
class _UserExecution:
    digest: bytes = field(repr=False)
    binding: UUID


@dataclass(frozen=True, slots=True)
class ManagedModel:
    """Trusted consumer handle; current actor and saved binding are checked every turn."""

    _gateway: 'ModelGateway' = field(repr=False)
    _execution: _UserExecution = field(repr=False)

    def chat_turn(self, *, stream=False):
        return self._gateway._openai_chat_turn(self._execution, stream=stream)

    def anthropic_turn(self, *, stream=False):
        return self._gateway._anthropic_turn(self._execution, stream=stream)

    def gemini_turn(self, *, stream=False):
        return self._gateway._gemini_turn(self._execution, stream=stream)

    async def compatible_models(self):
        """One optional native catalogue page through an OpenAI-compatible chat binding."""
        return await self._gateway._compatible_models(self._execution)

    async def tei_info(self, operation):
        """Read metadata for a saved native sparse/rerank TEI binding."""
        return await self._gateway._tei_info(self._execution, operation)

    async def dense(self, texts: tuple[str, ...], *, input_kind='query'):
        return await self._gateway._embed_dense(self._execution, texts, input_kind=input_kind)

    async def sparse(self, texts: tuple[str, ...], *, input_kind='query'):
        return await self._gateway._embed_sparse(self._execution, texts, input_kind=input_kind)

    async def rerank(self, candidates: tuple[Candidate, ...], query: str, *, top_n=None):
        return await self._gateway._rerank(self._execution, candidates, query, top_n=top_n)


@dataclass(frozen=True, slots=True)
class NativeOpenAITurn:
    model: str
    client: openai_native.ChatClient
    max_output_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class NativeAnthropicTurn:
    model: str
    client: anthropic_native.MessagesClient
    max_output_tokens: int


class GatewayDenied(Exception):
    pass


class _Refusal(Exception):
    pass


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
            or not forwarding_allowed(pin.connection.trust, approval.forwarding, traffic)):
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


def _empty_request(body, *, pin):
    if body:
        raise AdapterError(Failure.INVALID_REQUEST)


class ModelGateway:
    def __init__(self, entry: AccountEntry, keys: custody.OperatorKeys, *, managed_capacity: capacity.CapacityQueue):
        self._entry = entry
        self._identity = entry.identity
        self._keys = keys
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

    def bind_user(self, session_digest: bytes, binding: UUID) -> ManagedModel:
        """Core supplies an authenticated session and the binding selected for a plugin.

        Browser handlers validate transport/origin at entry. Neither CSRF nor
        raw session material is passed to the plugin. No browser route accepts
        a serialized execution context. Durable jobs will supply their own
        current authority at this boundary, not a long-lived browser token.
        """
        if type(session_digest) is not bytes or len(session_digest) != 32 or type(binding) is not UUID:
            raise GatewayDenied('forbidden')
        return ManagedModel(self, _UserExecution(session_digest, binding))

    @asynccontextmanager
    async def _execution_authority(self, execution, *, synthetic):
        if synthetic and type(execution) is FrozenPreview:
            async with self._identity.db() as db:
                install = await self._identity.installation(db, lock=True, initialized=True)
                if install.id != execution.installation:
                    raise DeploymentCheckDenied('preview-installation-changed')
                # Separate queue pressure identity; this grants no UI role.
                yield db, install.id
            return
        if synthetic:
            async with self._admin(execution) as (db, _, actor, _):
                yield db, actor.id
            return
        if type(execution) is not _UserExecution:
            raise GatewayDenied('forbidden')
        try:
            async with self._identity.db() as db:
                await self._identity.installation(db, lock=True, initialized=True)
                actor, _ = await self._identity.current(db, execution.digest)
                async with self._identity.finish_before(db, *self._entry.session_deadlines(actor, fresh=False)):
                    yield db, actor.id
        except Denied:
            raise GatewayDenied('forbidden') from None

    async def _authorize_delivery(self, execution, pin, *, synthetic=False, selection=None):
        # Delivery does not claim another lease or authorize another send.
        try:
            async with self._execution_authority(execution, synthetic=synthetic) as (db, _):
                current = await self._managed_pin(db, execution, pin.operation, selection, synthetic)
                if (current.endpoint.id != pin.endpoint.id or current.credential != pin.credential
                        or current.adapter != pin.adapter or current.provider_model_id != pin.provider_model_id
                        or current.model_revision != pin.model_revision
                        or (current.connection.base_url, current.connection.trust, current.connection.auth)
                            != (pin.connection.base_url, pin.connection.trust, pin.connection.auth)):
                    raise GatewayDenied('forbidden')
                await _managed_policy(db, current, Traffic.SYNTHETIC if synthetic else Traffic.CONFIDENTIAL)
        except (ResolutionRejected, _Refusal):
            raise GatewayDenied('forbidden') from None

    @staticmethod
    async def _managed_pin(db, execution, operation, selection, synthetic):
        if synthetic and type(execution) is FrozenPreview:
            for pin in (await execution.pins(db, execution.installation)).values():
                if (pin.endpoint, pin.binding, pin.model, pin.operation) == (
                        selection.endpoint, selection.binding, selection.model, operation):
                    return pin
            raise DeploymentCheckDenied('preview-selection-changed')
        if synthetic:
            if selection.operation != operation:
                raise GatewayDenied('invalid-selection')
            selected = AdminCandidate(selection.binding.version, selection.model, selection.endpoint,
                                      execution.digest, execution.csrf)
            return await BindingResolver.candidate_pin(db, selection.binding.id, operation, selected,
                inspect_embedding=operation in (Operation.DENSE, Operation.SPARSE))
        return await BindingResolver.runtime_pin(db, binding=execution.binding, operation=operation)

    @asynccontextmanager
    async def _managed_attempt(self, execution, operation, *, manifest, validator, stream=False, terminal=None,
                               synthetic=False, selection=None, response_validator=None, target_path=None, method='POST'):
        """One operation scope; policy and DB ordering stay outside provider drivers."""
        loop = asyncio.get_running_loop()
        queue_started = loop.time()
        traffic = Traffic.SYNTHETIC if synthetic else Traffic.CONFIDENTIAL
        async with self._execution_authority(execution, synthetic=synthetic) as (db, actor_id):
            pin = await self._managed_pin(db, execution, operation, selection, synthetic)
            current = manifest_for(pin.adapter.id, pin.adapter.version, pin.operation, pin.adapter.path)
            supported = manifest if type(manifest) is tuple else (manifest,)
            if (current not in supported or pin.connection.auth not in current.auth_modes
                    or (synthetic and pin.connection.trust != 'local')):
                raise AdapterError(Failure.UNSUPPORTED)
            manifest = current
            policy = await _managed_policy(db, pin, traffic)
            credential = await _credential(db, pin, self._keys)
            keys = capacity.scope_keys(pin.endpoint.id, pin.model.id, pin.pool_ids)
            resources = frozenset(await capacity.configured_caps(db, keys))

        lease = await self._managed_capacity.acquire(tuple(resources), actor=actor_id,
            queue_deadline=queue_started + pin.connection.queue_ms / 1000, execute_ms=pin.connection.transport_ms)
        deadline = lease.deadline if lease else loop.time() + pin.connection.transport_ms / 1000
        transport = None
        failure_code = None
        try:
            async def fence(address, *, final):
                if address is not None and not final:
                    return True  # Numeric peer is still checked by the transport, with no second lookup.
                async with self._execution_authority(execution, synthetic=synthetic) as (db, current_actor):
                    if (current_actor != actor_id or await self._managed_pin(db, execution, operation, selection, synthetic) != pin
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
                        rate_key = f'rate:{pin.endpoint.id}'
                        if rate_key in resources and not await capacity.spend_rate(db, lease, rate_key):
                            return False
                    # The async context must exit successfully (including commit)
                    # before this result can authorize the first write.
                return True

            retries = 0

            async def retry_unsent():
                nonlocal retries, lease
                if retries >= pin.connection.retries:
                    return False
                backoff = .1 * 2 ** retries
                if loop.time() + backoff >= deadline:
                    return False
                retries += 1
                if lease is not None:
                    if not await self._managed_capacity.release_known(lease):
                        return False
                    lease = None
                await asyncio.sleep(backoff)
                now = loop.time()
                execute_ms = int((deadline - now) * 1000)
                if execute_ms <= 0:
                    return False
                lease = await self._managed_capacity.acquire(tuple(resources), actor=actor_id,
                    queue_deadline=min(deadline, now + pin.connection.queue_ms / 1000), execute_ms=execute_ms,
                    retry_until=deadline)
                return True

            azure = manifest in (AZURE_CHAT, AZURE_DENSE)
            query = '?' + openai_native.azure_query(pin) if azure else ''
            headers = ()
            if credential is not None:
                value = credential.secret.get_secret_value().encode('ascii')
                if pin.connection.auth == 'bearer':
                    headers = ((b'authorization', b'Bearer ' + value),)
                elif pin.connection.auth == 'azure_key' and azure:
                    headers = ((b'api-key', value),)
                elif pin.connection.auth == 'gemini_key' and manifest in (GEMINI_CHAT, GEMINI_DENSE):
                    headers = ((b'x-goog-api-key', value),)
                elif pin.connection.auth == 'anthropic_key' and manifest == ANTHROPIC_CHAT:
                    headers = ((b'x-api-key', value), (b'anthropic-version', b'2023-06-01'))
                else:
                    raise AdapterError(Failure.UNSUPPORTED)
            elif pin.connection.auth != 'none' or manifest == ANTHROPIC_CHAT:
                raise AdapterError(Failure.UNSUPPORTED)
            path = manifest.path if target_path is None else target_path(pin)
            target = httpx.URL(pin.connection.base_url + '/' + path + query)
            transport = ManagedTransport(target=target, method=method, tls=managed_tls_context(), approval=policy[1],
                deadline=deadline, fence=fence, validate=partial(validator, pin=pin), owned_headers=headers,
                stream=stream, terminal=terminal, retry_unsent=retry_unsent if pin.connection.retries else None)
            async with ManagedHTTPClient(transport, check_status=True, response_validator=response_validator,
                    authorize_response=partial(self._authorize_delivery, execution, pin, synthetic=synthetic, selection=selection)
                        if manifest == ANTHROPIC_CHAT and not stream else None) as client:
                if loop.time() >= deadline:
                    raise AdapterError(Failure.TIMEOUT)
                async with asyncio.timeout_at(deadline):
                    with private_provider_logs():
                        yield pin, client
        except TimeoutError:
            failure_code = Failure.TIMEOUT
        except ValidationError:
            failure_code = Failure.INVALID_REQUEST
        finally:
            # Clean HTTP completion (and a terminal event for streaming success)
            # releases even when later SDK/semantic validation rejects the result.
            # An interrupted or uncertain response retains finite expiry.
            if lease is not None and (transport is None or not transport.started or transport.known_terminal):
                await self._managed_capacity.release_known(lease)
        if failure_code is not None:
            raise AdapterError(failure_code)

    async def probe_openai_chat(self, session: AdminSession, selection: ModelSelection):
        """Core-owned synthetic input; callers cannot classify their own messages as a probe."""
        async with self._openai_chat_turn(session, synthetic=True, selection=selection) as turn:
            result = await turn.client.chat.completions.create(model=turn.model,
                max_completion_tokens=min(turn.max_output_tokens, _CHAT_PROBE_TOKENS),
                messages=[{'role': 'user', 'content': 'This is a connection check. Reply with the word Saturn.'}])
            choice = result.choices[0]
            return choice.finish_reason == 'stop' and (choice.message.content or '').strip().rstrip('.').lower() == 'saturn'

    async def verify_frozen_preview(self, proof: FrozenPreview):
        """Verify only the existing locally authorized installation inventory."""
        if type(proof) is not FrozenPreview:
            raise DeploymentCheckDenied('invalid-preview-proof')
        async with self._execution_authority(proof, synthetic=True) as (db, installation):
            pins = await proof.pins(db, installation)
        for role, pin in pins.items():
            choice = ModelSelection(pin.binding, pin.model, pin.endpoint, pin.operation)
            try:
                result = await self.probe_binding(proof, choice)
            except (AdapterError, capacity.CapacityError) as error:
                result = {'verified': False, 'failure': error.code.value}
            except (_Refusal, GatewayDenied):
                result = {'verified': False, 'failure': Failure.EGRESS_DENIED.value}
            yield role, result

    async def probe_binding(self, execution, selection: ModelSelection):
        """Use a fixed non-corpus sample against one exact saved binding."""
        operation = selection.operation
        if operation is Operation.CHAT:
            return {'verified': await self.probe_openai_chat(execution, selection)}
        if operation in (Operation.DENSE, Operation.SPARSE):
            def validate(body, *, pin):
                native_dialects.exact_payload(body, expected=native_dialects.shape_payload(pin)[1])

            manifest = OPENAI_DENSE if operation is Operation.DENSE else TEI_SPARSE
            async with self._managed_attempt(execution, operation, manifest=manifest, validator=validate,
                                             synthetic=True, selection=selection) as (pin, client):
                shape = await native_dialects.inspect_shape(client, pin)
                await self._authorize_delivery(execution, pin, synthetic=True, selection=selection)
                return shape
        if operation is Operation.RERANK:
            candidates = (Candidate(id='first', text='A bicycle has two wheels.'),
                          Candidate(id='second', text='Saturn has prominent rings.'))
            result = await self._rerank(execution, candidates, 'Which planet has rings?',
                                        synthetic=True, selection=selection)
            return {'verified': result.candidates[0].id == 'second'}
        raise AdapterError(Failure.UNSUPPORTED)

    @asynccontextmanager
    async def _openai_chat_turn(self, execution, *, stream=False, synthetic=False, selection=None):
        import openai

        def validate(body, *, pin):
            openai_native.chat_request(body, model=pin.provider_model_id, settings=pin.settings, stream=stream)

        error = None
        try:
            async with self._managed_attempt(execution, Operation.CHAT, manifest=OPENAI_CHAT if synthetic else (OPENAI_CHAT, AZURE_CHAT), validator=validate,
                    stream=stream, terminal=openai_native.ChatTerminal() if stream else None, synthetic=synthetic, selection=selection,
                    response_validator=None if stream else openai_native.chat_response) as (pin, client):
                lifetime = openai_native.ChatLifetime(client.deadline,
                    partial(self._authorize_delivery, execution, pin, synthetic=synthetic, selection=selection))
                sdk = openai_native.chat_client(pin.connection.base_url, client, lifetime, azure=pin.adapter.id == AZURE_CHAT.id)
                try:
                    yield NativeOpenAITurn(pin.provider_model_id, sdk, pin.settings.max_output_tokens)
                finally:
                    lifetime.close()
        except (openai.OpenAIError, ValidationError, TimeoutError) as failure:
            error = openai_native.safe_failure(failure)
        if error is not None:
            raise AdapterError(error)

    @asynccontextmanager
    async def _anthropic_turn(self, execution, *, stream=False):
        import anthropic

        code = None
        try:
            async with self._managed_attempt(execution, Operation.CHAT, manifest=ANTHROPIC_CHAT,
                    validator=partial(anthropic_native.validate_request, stream=stream), stream=stream,
                    terminal=anthropic_native.MessagesTerminal() if stream else None,
                    response_validator=None if stream else anthropic_native.validate_response) as (pin, client):
                lifetime = openai_native.ChatLifetime(client.deadline,
                    partial(self._authorize_delivery, execution, pin))
                try:
                    native = anthropic_native.sdk_client(pin.connection.base_url, client, lifetime)
                    yield NativeAnthropicTurn(pin.provider_model_id, native, pin.settings.max_output_tokens)
                finally:
                    lifetime.close()
        except (anthropic.APIError, ValidationError):
            code = Failure.PROTOCOL
        if code is not None:
            raise AdapterError(code)

    @asynccontextmanager
    async def _gemini_turn(self, execution, *, stream=False):
        async with self._managed_attempt(execution, Operation.CHAT, manifest=GEMINI_CHAT,
                validator=gemini_native.validate_chat, stream=stream,
                target_path=partial(gemini_native.target, stream=stream)) as (pin, client):
            lifetime = openai_native.ChatLifetime(client.deadline,
                partial(self._authorize_delivery, execution, pin))
            try:
                with gemini_native.models(pin.connection.base_url, client) as models:
                    yield gemini_native.Chat(models, lifetime, model=pin.provider_model_id, stream=stream)
            finally:
                lifetime.close()

    async def _compatible_models(self, execution):
        import openai

        try:
            async with self._managed_attempt(execution, Operation.CHAT, manifest=OPENAI_CHAT,
                    validator=_empty_request, target_path=lambda _: OPENAI_MODEL_LIST.path, method='GET') as (pin, client):
                page = await openai_native.sdk_client(pin.connection.base_url, client).models.list()
                if len(page.data) > 4096 or any(type(item.id) is not str or not 1 <= len(item.id) <= 256 for item in page.data):
                    raise AdapterError(Failure.PROTOCOL)
                await self._authorize_delivery(execution, pin)
                return tuple(page.data)
        except (openai.OpenAIError, ValidationError, TimeoutError) as failure:
            code = openai_native.safe_failure(failure)
        raise AdapterError(code)

    async def _tei_info(self, execution, operation):
        if operation not in (Operation.SPARSE, Operation.RERANK):
            raise AdapterError(Failure.UNSUPPORTED)
        async with self._managed_attempt(execution, operation, manifest=(TEI_SPARSE, TEI_RERANK),
                validator=_empty_request, target_path=lambda _: TEI_INFO.path, method='GET') as (pin, client):
            info = await native_dialects.inspect_tei(client, pin.connection)
            await self._authorize_delivery(execution, pin)
            return info

    async def _embed_dense(self, execution, texts: tuple[str, ...], *, input_kind='query'):
        """Return a typed indexed batch for the exact saved representation space."""
        import openai

        def request_for(pin):
            return DenseRequest(model=pin.provider_model_id, space=pin.settings.space, input_kind=input_kind,
                                texts=texts, send_dimensions=pin.settings.send_dimensions)

        def validate(body, *, pin):
            if pin.adapter.id == GEMINI_DENSE.id:
                native_dialects.exact_payload(body, expected=gemini_native.dense_payload(pin, request_for(pin))[1])
            else:
                openai_native.dense_request(body, model=pin.provider_model_id, settings=pin.settings)

        def target(pin):
            return gemini_native.target(pin, stream=False) if pin.adapter.id == GEMINI_DENSE.id else pin.adapter.path

        error = None
        try:
            async with self._managed_attempt(execution, Operation.DENSE, manifest=(OPENAI_DENSE, AZURE_DENSE, GEMINI_DENSE),
                    validator=validate, target_path=target) as (pin, client):
                request = request_for(pin)
                if pin.adapter.id == GEMINI_DENSE.id:
                    typed = await gemini_native.embed(client, pin, request)
                else:
                    prefix = request.space.query_prefix if input_kind == 'query' else request.space.document_prefix
                    options = {'dimensions': request.space.dimension} if request.send_dimensions else {}
                    result = await openai_native.sdk_client(pin.connection.base_url, client,
                        azure=pin.adapter.id == AZURE_DENSE.id).embeddings.create(
                        model=request.model, input=[prefix + item for item in request.texts], encoding_format='float', **options)
                    typed = _dense_result(request, result.model_dump())
                await self._authorize_delivery(execution, pin)
                return typed
        except (openai.OpenAIError, ValidationError, TimeoutError) as failure:
            error = openai_native.safe_failure(failure)
        raise AdapterError(error)

    async def _embed_sparse(self, execution, texts: tuple[str, ...], *,
                           input_kind='query'):
        def request_for(pin):
            return native_dialects.sparse_payload(pin, texts, input_kind)

        def validate(body, *, pin):
            native_dialects.exact_payload(body, expected=request_for(pin)[1])

        async with self._managed_attempt(execution, Operation.SPARSE, manifest=TEI_SPARSE, validator=validate) as (pin, client):
            request, body = request_for(pin)
            data = await native_dialects.post(client, pin.connection.base_url, pin.adapter.path, body)
            typed = native_dialects.sparse_result(request, data)
            await self._authorize_delivery(execution, pin)
            return typed

    async def _rerank(self, execution, candidates: tuple[Candidate, ...],
                     query: str, *, top_n=None, synthetic=False, selection=None):
        def request_for(pin):
            manifest = manifest_for(pin.adapter.id, pin.adapter.version, pin.operation, pin.adapter.path)
            request, body = native_dialects.rerank_payload(pin, manifest, candidates, query, top_n)
            return manifest, request, body

        def validate(body, *, pin):
            native_dialects.exact_payload(body, expected=request_for(pin)[2])

        async with self._managed_attempt(execution, Operation.RERANK, manifest=native_dialects.RERANK,
                                         validator=validate, synthetic=synthetic, selection=selection) as (pin, client):
            manifest, request, body = request_for(pin)
            if manifest == native_dialects.COHERE_RERANK:
                from ..model_adapters import cohere_native

                data = await cohere_native.rerank(client, pin, body)
            else:
                data = await native_dialects.post(client, pin.connection.base_url, pin.adapter.path, body)
            typed = native_dialects.rerank_result(request, manifest, data)
            await self._authorize_delivery(execution, pin, synthetic=synthetic, selection=selection)
            return typed
