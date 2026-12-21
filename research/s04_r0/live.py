"""Read-only S04-R0 diagnostic. Not imported by the application.

Uses the managed loaders and existing persisted local egress approvals, and sends
only fixed probes through the current destination-pinned connector. Does not use
or mutate a browser session, write test evidence into the registry, apply migrations,
settle reservations, or discover hosts. No SDK or HTTP debug logging.
"""

import argparse
import asyncio
import fcntl
import json
import logging
import math
import os
import stat
import time
from hashlib import sha256
from contextlib import asynccontextmanager

import httpx
import openai
from anyio import CapacityLimiter
from sqlalchemy import text

from backend.app.model_adapters import adapters as a
from backend.app.model_adapters.operations import Operation, Candidate, RerankRequest
from backend.app.model_adapters.wire import AdapterError, read_json
from backend.app.model_registry import custody, gateway, gateway_ledger, resolution
from backend.app.model_registry.egress import EgressConnector, Traffic, Forwarding, literal_destination_allowed
from backend.app.postgres import load_managed_postgres
from scripts import dev


SAMPLES = ['Saturn has prominent rings.', 'A bicycle has two wheels.']
MESSAGES = [{'role': 'user', 'content': 'Reply with the single word Saturn.'}]
ROLES = {
    ('bearer', 'chat'): 'LiteLLM chat', ('bearer', 'dense_embedding'): 'LiteLLM dense',
    ('bearer', 'rerank'): 'LiteLLM rerank', ('none', 'dense_embedding'): 'TEI dense',
    ('none', 'learned_sparse_embedding'): 'TEI SPLADE', ('none', 'rerank'): 'TEI rerank',
}
EXPECTED = {
    'LiteLLM chat': a.OPENAI_CHAT, 'LiteLLM dense': a.OPENAI_DENSE, 'LiteLLM rerank': a.COHERE_RERANK,
    'TEI dense': a.OPENAI_DENSE, 'TEI SPLADE': a.TEI_SPARSE, 'TEI rerank': a.COHERE_RERANK,
}


class DiagnosticBlocked(Exception):
    pass


def require(condition, code):
    if not condition:
        raise DiagnosticBlocked(code)


@asynccontextmanager
async def read_only(engine):
    async with engine.begin() as db:
        await db.execute(text('SET TRANSACTION READ ONLY'))
        yield db


async def saved(engine):
    async with read_only(engine) as db:
        revision = await db.scalar(text('SELECT version_num FROM alembic_version'))
        require(revision in {'s045d_activation_evidence', 's045d_resource_capacity'}, 'unexpected-preview-revision')
        print(json.dumps({'preview_schema': revision}), flush=True)
        installation = await db.scalar(text('SELECT id FROM identity_installation WHERE singleton'))
        bindings = (await db.execute(text('SELECT id FROM model_binding'))).scalars().all()
        require(len(bindings) == len(ROLES), 'unexpected-binding-count')
        rows = [(await db.execute(resolution._CURRENT, {'binding_id': binding})).one() for binding in bindings]
        found = {ROLES.get((row.config['auth'], row.operation)): row for row in rows}
        require(set(found) == set(EXPECTED), 'unexpected-operation-inventory')
        require(len({row.endpoint_id for row in rows}) == 4 and
                len({row.endpoint_id for row in rows if row.config['auth'] == 'bearer'}) == 1,
                'unexpected-endpoint-inventory')
        # Only a one-way fingerprint of non-secret exact identities and policy revisions is persisted.
        scope = {}
        for role, row in found.items():
            approval, _ = await gateway._approval(db, pin_for(row, EXPECTED[role]))
            revision_state = await db.scalar(text("""SELECT approval_id FROM model_egress_approval
                WHERE endpoint_id=:id AND endpoint_version=:version"""), {'id': row.endpoint_id, 'version': row.endpoint_version})
            require(approval.forwarding == Forwarding.LOCAL_ONLY and literal_destination_allowed(approval),
                    'saved-approval-ineligible')
            scope[role] = [row.endpoint_id, row.endpoint_version, row.model_id, row.model_version,
                           row.binding_id, row.binding_version, row.provider_model_id, row.credential_version, revision_state]
        fingerprint = sha256(json.dumps([installation, scope], sort_keys=True, default=str).encode()).hexdigest()
        return found, fingerprint


def require_saved_route(row, manifest):
    require((row.adapter_id, row.adapter_version, row.path) == (manifest.id, manifest.version, manifest.path),
            'saved-adapter-changed')
    require(not (row.hard_blocked or row.quarantined or row.trust_revoked) and row.legacy_deployment_id is None,
            'saved-route-ineligible')
    require(row.config['trust'] == 'local' and row.config['rate_per_minute'] is None, 'incompatible-local-policy')
    require(all(pool is None or enabled is True for pool, enabled in ((row.route_pool_id, row.route_pool_enabled),
            (row.binding_pool_id, row.binding_pool_enabled))), 'disabled-pool')


def saved_pin(row, manifest):
    _, connection, credential = resolution._connection(row, manifest)
    return resolution.BindingPin(
        endpoint=resolution._revision(row.endpoint_id, row.endpoint_version),
        binding=resolution._revision(row.binding_id, row.binding_version),
        model=resolution._revision(row.model_id, row.model_version),
        # Diagnostic only: ordinary binding resolution requires a matching activation evidence record; these
        # six configurations predate it. Do not invent a revision/space or use this pin for normal inference.
        operation=manifest.operation, provider_model_id=resolution.exact_identity(row.provider_model_id),
        credential=credential, connection=connection,
        pool_ids=tuple(dict.fromkeys(pool for pool in (row.route_pool_id, row.binding_pool_id) if pool is not None)),
        adapter=adapter_ref(manifest), model_revision=None,
        settings=placeholder_settings(manifest.operation),
    )


def adapter_ref(manifest):
    return resolution.AdapterRef(id=manifest.id, version=manifest.version, path=manifest.path)


def placeholder_settings(operation):
    # Use the existing inspection-pin setting types for incomplete embeddings, not an invented space.
    if operation in (Operation.DENSE, Operation.SPARSE):
        raise AssertionError('embedding pin requires its saved candidate settings')
    if operation == Operation.CHAT:
        return resolution.ChatSettings(max_output_tokens=1024, vision=False, tool_calls=False)
    return resolution.RerankSettings(top_n=2)


def pin_for(row, manifest):
    require_saved_route(row, manifest)
    if manifest.operation not in (Operation.DENSE, Operation.SPARSE):
        return saved_pin(row, manifest)
    # The candidate's identity/revision check is used here with a read-only managed operator context,
    # not a fabricated session or a call to an administrator endpoint.
    return resolution._pin(row, manifest.operation, None, resolution.AdminCandidate(
        row.binding_version, resolution._revision(row.model_id, row.model_version),
        resolution._revision(row.endpoint_id, row.endpoint_version), b'', ''), inspect_embedding=True)


class SdkTransport(httpx.AsyncBaseTransport):
    """SDK HTTP bridge for this test only; never chooses a destination or retries."""
    def __init__(self, base, *, credential, transport_gate=None):
        self.base = base
        self.credential = credential
        self.transport_gate = transport_gate
        self.calls = 0
        self.status = None

    async def handle_async_request(self, request):
        self.calls += 1
        require(self.calls == 1, 'unexpected-second-transport-request')
        if self.transport_gate is not None:
            # This scopes only receipt of the headers. The live stream comparison measures why this is insufficient.
            async with self.transport_gate:
                return await self.send(request)
        return await self.send(request)

    async def send(self, request):
        request.headers.pop('authorization', None)
        # Never forward an SDK/environment auth value. Reconstruct only from current exact audience custody.
        if self.credential is not None:
            request.headers['Authorization'] = f'Bearer {self.credential.secret.get_secret_value()}'
        require(request.headers.get('accept-encoding') == 'identity', 'unexpected-compression')
        response = await self.base.handle_async_request(request)
        self.status = response.status_code
        # Fail before an SDK decompressor can consume an untrusted compressed body.
        if response.headers.get('content-encoding', 'identity').lower() != 'identity':
            await response.aclose()
            raise DiagnosticBlocked('unsupported-content-encoding')
        return response

    async def aclose(self):
        await self.base.aclose()


class ProbeRunner:
    def __init__(self, engine, keys):
        self.engine = engine
        self.keys = keys
        self.connector = EgressConnector()
        self.gate = CapacityLimiter(1)

    @asynccontextmanager
    async def attempt(self, row, pin, *, stream=False, maintained=False, transport_gate=None, metrics=None):
        metrics = {} if metrics is None else metrics

        async def policy(db):
            fresh = (await db.execute(resolution._CURRENT, {'binding_id': row.binding_id})).one_or_none()
            require(fresh == row, 'saved-route-changed')
            approval, _ = await gateway._approval(db, pin)
            require(approval.forwarding == Forwarding.LOCAL_ONLY and literal_destination_allowed(approval),
                    'saved-approval-ineligible')
            require(await gateway_ledger.capacity(db, pin) is True, 'legacy-scope-busy-or-unavailable')
            return approval, await gateway._credential(db, pin, self.keys)

        async with read_only(self.engine) as db:
            approval, credential = await policy(db)

        async def fence(*_):
            try:
                async with read_only(self.engine) as db:
                    require((await policy(db)) == (approval, credential), 'saved-policy-changed')
            except (DiagnosticBlocked, gateway._Refusal, resolution.ResolutionRejected) as exc:
                metrics['denied'] = safe_failure(exc)
                return False
            return True

        async def send(*args):
            if not await fence(*args):
                return False
            metrics['authorized'] = metrics.get('authorized', 0) + 1
            return metrics['authorized'] == 1

        attempt = self.connector.attempt(pin, traffic=Traffic.SYNTHETIC, approval=approval,
                                         credential=credential, authorize=fence, before_send=send)
        if maintained:
            from research.s04_r0.transport import MaintainedTransport
            attempt._transport = MaintainedTransport(attempt._transport, stream=stream)
        bridge = SdkTransport(attempt._transport, credential=credential, transport_gate=transport_gate)
        metrics['bridge'] = bridge
        async with asyncio.timeout(min(35, pin.connection.transport_ms / 1000)):
            yield attempt, bridge, credential

    async def run(self, row, pin, tag, body):
        started = time.monotonic()
        metrics = {}
        try:
            async with self.attempt(row, pin, metrics=metrics,
                    transport_gate=self.gate if tag.endswith('/transport-stream') else None) as (attempt, bridge, credential):
                summary = await body(attempt, bridge, credential, pin, self.gate)
            result = {'outcome': 'OBSERVED', **summary}
        except (DiagnosticBlocked, AdapterError, gateway._Refusal, resolution.ResolutionRejected,
                openai.OpenAIError, TimeoutError, ValueError, TypeError) as exc:
            result = {'outcome': 'FAILED' if metrics.get('authorized') else 'BLOCKED',
                      'code': metrics.get('denied') or safe_failure(exc)}
        bridge = metrics.get('bridge')
        print(json.dumps({'probe': tag, **result, 'admitted_send': metrics.get('authorized', 0),
                          'http': bridge.status if bridge else None,
                          'seconds': round(time.monotonic() - started, 2)}), flush=True)


def safe_failure(exc):
    if isinstance(exc, (DiagnosticBlocked, gateway._Refusal, AdapterError)):
        return str(exc)
    if isinstance(exc, resolution.ResolutionRejected):
        return exc.reason.value
    if isinstance(exc, openai.APIStatusError):
        return f'provider_http_{exc.status_code}'
    return type(exc).__name__


@asynccontextmanager
async def sdk(bridge, credential, pin):
    # Keyless SDK construction needs a non-secret placeholder; the transport strips it before egress.
    # Use only the authorized credential isolated in the diagnostic process; never print SDK exceptions.
    key = credential.secret.get_secret_value() if credential else 'r0-keyless-placeholder'
    async with httpx.AsyncClient(transport=bridge, trust_env=False, follow_redirects=False,
                                 headers={'Accept-Encoding': 'identity'}) as client:
        yield openai.AsyncOpenAI(base_url=pin.connection.base_url, api_key=key, max_retries=0, http_client=client)


def discover_for(saved_ids):
    async def run(attempt, *_):
        ids = await a.verify_model_list(attempt)
        return {'catalog_nonempty': bool(ids), 'saved_ids_in_catalog': sum(identity in ids for identity in saved_ids)}
    return run


def stream_with(wrapper):
    async def run(_, bridge, credential, pin, gate):
        async def consume():
            async with sdk(bridge, credential, pin) as client:
                stream = await client.chat.completions.create(model=pin.provider_model_id, messages=MESSAGES,
                    max_completion_tokens=1024, stream=True, extra_headers={'Accept': 'text/event-stream'})
                visible, reasons, held = [], set(), set()
                async with stream:
                    async for chunk in stream:
                        held.add(gate.borrowed_tokens)
                        for choice in chunk.choices:
                            visible.append(choice.delta.content or '')
                            if choice.finish_reason:
                                reasons.add(choice.finish_reason)
                require('Saturn' in ''.join(visible), 'no-expected-visible-text')
                require('stop' in reasons, 'no-normal-finish-reason')
                return {'expected_visible_text': True, 'borrowed_during_chunks': sorted(held)}
        if wrapper:
            async with gate:
                summary = await consume()
        else:
            summary = await consume()
        return {**summary, 'borrowed_after_close': gate.borrowed_tokens}
    return run


def chat(kind):
    async def run(_, bridge, credential, pin, gate):
        async with gate, sdk(bridge, credential, pin) as client:
            args = dict(messages=MESSAGES, max_completion_tokens=1024)
            if kind == 'vision':
                from base64 import b64encode
                image = b64encode(gateway._BLUE_IMAGE.data).decode('ascii')
                args['messages'] = [{'role': 'user', 'content': [{'type': 'text', 'text': 'Name the color of this image.'},
                    {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{image}'}}]}]
            elif kind == 'structured':
                args['messages'] = [{'role': 'user', 'content': 'Return planet Saturn in the requested schema.'}]
                args['response_format'] = {'type': 'json_schema', 'json_schema': {'name': 'planet', 'strict': True,
                    'schema': {'type': 'object', 'properties': {'name': {'type': 'string'}},
                               'required': ['name'], 'additionalProperties': False}}}
            elif kind == 'tool-call':
                args['messages'] = [{'role': 'user', 'content': 'Call the lookup tool for Saturn.'}]
                args['tools'] = [{'type': 'function', 'function': {'name': 'lookup', 'description': 'Look up a planet',
                    'parameters': {'type': 'object', 'properties': {'planet': {'type': 'string'}}, 'required': ['planet']}}}]
            elif kind == 'tool-result':
                args['messages'] = [*MESSAGES, {'role': 'assistant', 'tool_calls': [{'id': 'r0_tool', 'type': 'function',
                    'function': {'name': 'lookup', 'arguments': '{"planet":"Saturn"}'}}]},
                    {'role': 'tool', 'tool_call_id': 'r0_tool', 'content': 'The answer is RINGS-207. Reply with this code.'}]
                args['messages'][0] = {'role': 'user', 'content': 'Use the lookup tool and reply with the code it gives you.'}
            choices = (await client.chat.completions.create(model=pin.provider_model_id, **args)).choices
        require(len(choices) == 1, 'unexpected-choice-count')
        msg = choices[0].message
        rendered = msg.content or ''
        if kind == 'tool-call':
            require(len(msg.tool_calls or []) == 1, 'expected-one-tool-call')
            call = msg.tool_calls[0]
            require(call.type == 'function' and bool(call.id) and call.function.name == 'lookup' and
                    json.loads(call.function.arguments) == {'planet': 'Saturn'}, 'unexpected-tool-call')
        elif kind == 'structured':
            require(json.loads(rendered) == {'name': 'Saturn'}, 'unexpected-structured-result')
        else:
            expected = {'basic': 'saturn', 'vision': 'blue', 'tool-result': 'rings-207'}[kind]
            require(expected in rendered.lower(), 'expected-content-absent')
        return {'matched_synthetic_oracle': True}
    return run


async def langchain_stream(_, bridge, credential, pin, gate):
    from langchain_openai import ChatOpenAI

    async with gate, sdk(bridge, credential, pin) as client:
        model = ChatOpenAI(model=pin.provider_model_id, max_tokens=1024, max_retries=0,
                           streaming=True, use_responses_api=False, root_async_client=client,
                           async_client=client.chat.completions, root_client=object(), client=object())
        visible = []
        async for chunk in model.astream([('human', MESSAGES[0]['content'])],
                                         extra_headers={'Accept': 'text/event-stream'}):
            require(gate.borrowed_tokens == 1, 'stream-lost-admission')
            visible.append(chunk.text)
    require('Saturn' in ''.join(visible), 'no-expected-visible-text')
    return {'expected_visible_text': True, 'borrowed_after_close': gate.borrowed_tokens}


async def inspect_rerank(attempt, _, _credential, pin, gate):
    payload = {'model': pin.provider_model_id, 'query': 'Which planet has rings?',
               'top_n': 2, 'documents': list(reversed(SAMPLES))}
    async with gate, attempt.response(path=a.COHERE_RERANK.path, auth_modes=a.COHERE_RERANK.auth_modes, payload=payload) as response:
        data = await read_json(response)
    rows = data.get('results') if isinstance(data, dict) else data
    report = {'top_level': 'object' if isinstance(data, dict) else 'list' if isinstance(data, list) else 'other'}
    report['known_fields'] = [key for key in ('results', 'data', 'meta', 'model', 'object') if isinstance(data, dict) and key in data]
    if report['known_fields'] and not isinstance(rows, list) and isinstance(data.get('data'), list):
        rows = data['data']
    if isinstance(rows, list):
        report['result_count'] = len(rows)
        report['row_fields'] = [key for key in ('index', 'score', 'relevance_score', 'document', 'text')
                                if rows and isinstance(rows[0], dict) and key in rows[0]]
        if report['row_fields'] and all(isinstance(row, dict) for row in rows):
            report['expected_candidate_indices'] = [row.get('index') for row in rows] == [1, 0]
            for field in ('score', 'relevance_score'):
                scores = [row.get(field) for row in rows]
                if scores and all(type(score) in (float, int) and math.isfinite(score) for score in scores):
                    report[field + '_in_unit_interval'] = all(0 <= score <= 1 for score in scores)
                    report[field + '_descending'] = scores == sorted(scores, reverse=True)
    return report


async def dense(_, bridge, credential, pin, gate):
    samples = [pin.settings.space.query_prefix + SAMPLES[0], pin.settings.space.document_prefix + SAMPLES[1]]
    options = dict(dimensions=pin.settings.space.dimension) if pin.settings.send_dimensions else {}
    async with gate, sdk(bridge, credential, pin) as client:
        rows = (await client.embeddings.create(model=pin.provider_model_id, input=samples, encoding_format='float', **options)).data
    dims = {len(row.embedding) for row in rows}
    require(sorted(row.index for row in rows) == [0, 1] and len(dims) == 1 and
            0 < next(iter(dims)) <= 8192 and all(math.isfinite(x) for r in rows for x in r.embedding), 'invalid-dense-shape')
    return {'batch': len(rows), 'dimension': dims.pop(),
            'unit_norm_observed': all(math.isclose(math.hypot(*r.embedding), 1.0, rel_tol=1e-4) for r in rows)}


async def metadata(attempt, *_):
    info = await a.inspect_tei(attempt)
    return {'operation': info.operation, 'revision_supplied': bool(info.model_revision), 'input_limit': info.max_input_length}


async def sparse(attempt, _, _credential, pin, gate):
    payload = {'inputs': SAMPLES, 'truncate': False}
    if pin.settings.query_prompt is not None:
        payload['prompt_name'] = pin.settings.query_prompt
    async with gate, attempt.response(path=a.TEI_SPARSE.path, auth_modes=a.TEI_SPARSE.auth_modes, payload=payload) as response:
        rows = await read_json(response)
    require(isinstance(rows, list) and len(rows) == 2, 'invalid-sparse-batch')
    for vector in rows:
        require(isinstance(vector, list) and 0 < len(vector) <= 8192 and all(isinstance(item, dict) and
                type(item.get('index')) is int and 0 <= item['index'] < 2**32 and
                type(item.get('value')) in (int, float) and math.isfinite(item['value']) for item in vector), 'invalid-sparse-shape')
        require(len({item['index'] for item in vector}) == len(vector), 'duplicate-sparse-index')
    return {'batch': len(rows), 'nonzero_entries': [len(vector) for vector in rows]}


def rerank(manifest):
    async def run(attempt, _bridge, _credential, pin, gate):
        request = RerankRequest(model=pin.provider_model_id, query='Which planet has rings?',
            candidates=tuple(Candidate(id=str(i), text=value) for i, value in enumerate(reversed(SAMPLES))), top_n=2)
        async with gate:
            result = await a.invoke(manifest, request, attempt)
        require(tuple(row.id for row in result.candidates) == ('1', '0'), 'unexpected-rerank-order')
        return {'expected_candidate_mapping': True, 'results': len(result.candidates)}
    return run


def control(pin, manifest):
    return resolution.ControlPlanePin(endpoint=pin.endpoint, connection=pin.connection,
        credential=pin.credential, operation=manifest.operation, adapter=adapter_ref(manifest), pool_ids=pin.pool_ids)


def compare_or_freeze(fingerprint, freeze):
    p = dev.RUNTIME / 's04-r0-live-inventory.fingerprint'
    flags = os.O_NOFOLLOW | os.O_NONBLOCK
    if freeze:
        with os.fdopen(os.open(p, flags | os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w', encoding='ascii') as f:
            f.write(fingerprint)
        print(json.dumps({'inventory': 'pinned-locally', 'sent': 0}), flush=True)
    else:
        with os.fdopen(os.open(p, flags | os.O_RDONLY), 'r', encoding='ascii') as f:
            info = os.fstat(f.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o600,
                    'invalid-inventory-file')
            require(f.read(65) == fingerprint, 'saved-inventory-changed')


async def main(only, case, freeze):
    target = dev.managed_postgres(dev.DEV_PROJECT)
    clean = dev.postgres_environment(False, target)
    os.environ.clear()
    os.environ.update(clean, LANGCHAIN_TRACING_V2='false', LANGSMITH_TRACING='false', LANGSMITH_TRACING_V2='false',
                      OTEL_SDK_DISABLED='true')
    # The preexisting custody/DB loaders consume credentials only inside the probe process.
    os.environ.update(dev.preview_custody_environment())
    engine = load_managed_postgres().engine(pool_size=1)
    try:
        rows, fingerprint = await saved(engine)
        compare_or_freeze(fingerprint, freeze)
        if freeze:
            return
        runner = ProbeRunner(engine, custody.OperatorKeys.from_environment())
        for role, manifest in EXPECTED.items():
            if only and role != only:
                continue
            row = rows[role]
            pin = pin_for(row, manifest)
            if role == 'LiteLLM chat':
                ids = {rows[r].provider_model_id for r in EXPECTED if r.startswith('LiteLLM')}
                probes = [('discovery', control(pin, a.OPENAI_MODEL_LIST), discover_for(ids)),
                          ('basic', pin, chat('basic')), ('wrapper-stream', pin, stream_with(True)),
                          ('transport-stream', pin, stream_with(False)), ('structured', pin, chat('structured'))]
                if case == 'langchain-stream':
                    probes = [('langchain-stream', pin, langchain_stream)]
                for feature, cases in [('vision', ('vision',)), ('tool_calls', ('tool-call', 'tool-result'))]:
                    if row.settings.get(feature):
                        probes.extend((name, pin, chat(name)) for name in cases)
            elif manifest == a.OPENAI_DENSE:
                probes = [('typed-dense', pin, dense)]
            elif manifest == a.TEI_SPARSE:
                probes = [('info', control(pin, a.TEI_INFO), metadata), ('typed-sparse', pin, sparse)]
            elif role == 'TEI rerank':
                probes = [('info', control(pin, a.TEI_INFO), metadata),
                          ('native-rerank', pin.model_copy(update={'adapter': adapter_ref(a.TEI_RERANK)}), rerank(a.TEI_RERANK))]
            else:
                probes = ([('rerank-shape', pin, inspect_rerank)] if case == 'rerank-shape' else
                          [('cohere-shaped-rerank', pin, rerank(manifest))])
            for name, selected, call in probes:
                if not case or name == case:
                    await runner.run(row, selected, f'{role}/{name}', call)
    finally:
        await engine.dispose()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--send', action='store_true', help='send only to the already pinned exact local inventory')
    mode.add_argument('--freeze-current-inventory', action='store_true',
                      help='pin the exact six known owner-authorized saved records, read-only and no provider send')
    parser.add_argument('--only', choices=ROLES.values())
    parser.add_argument('--case', choices=('discovery', 'basic', 'wrapper-stream', 'transport-stream', 'structured',
        'vision', 'tool-call', 'tool-result', 'typed-dense', 'info', 'typed-sparse', 'native-rerank', 'cohere-shaped-rerank', 'langchain-stream', 'rerank-shape'))
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        fd = os.open(dev.RUNTIME / 's04-r0-live.lock', os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
        with os.fdopen(fd, 'rb'):
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            asyncio.run(main(args.only, args.case, args.freeze_current_inventory))
    except (Exception, KeyboardInterrupt) as exc:
        # Do not let SQL, provider errors, keys, or Pydantic diagnostics reach output.
        print(json.dumps({'outcome': 'BLOCKED', 'code': safe_failure(exc)}), flush=True)
        raise SystemExit(1) from None
