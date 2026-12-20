"""Issue setup through the real service on the managed disposable E2E database only."""

import asyncio
import json
import os
import secrets
import shutil
import sys
import uuid
from pathlib import Path

from sqlalchemy import text

# This script can only use the isolated profile provisioned by scripts/dev.py test-e2e.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.identity.crypto import NativeBudget, digest, password_bytes  # noqa: E402
from backend.app.identity.entry import AccountEntry  # noqa: E402
from backend.app.identity.service import Identity  # noqa: E402
from backend.app.identity.transport import load_identity_settings  # noqa: E402
from backend.app.model_registry.local_recovery import LocalRecovery, lookup  # noqa: E402
from backend.app.postgres import dispose, load_managed_postgres  # noqa: E402
from backend.app.schema import migration_config, schema_head  # noqa: E402

ORIGIN = "http://127.0.0.1:5174"


async def run():
    policy, directory, times = load_identity_settings()
    if policy.profile != "managed-test" or policy.origin != ORIGIN or not os.environ.get("RAG_TEST_POSTGRES_PROFILE"):
        raise RuntimeError("requires the isolated managed Workbench slot")
    chromium = shutil.which("chromium")
    if not chromium:
        raise RuntimeError("Chromium is required")
    engine = load_managed_postgres().engine(migration=True)
    budget = NativeBudget(directory)
    provider = None
    provider_requests = []
    provider_errors = []
    fault = False
    upstream_release = asyncio.Event()
    upstream_ceased = asyncio.Event()

    async def verify_wire(reader, writer):
        try:
            # The operator journey can spend several seconds in browser layout,
            # accessibility and refusal checks after the App times out first.
            # Keep the controlled worker alive until explicit cessation evidence.
            async with asyncio.timeout(30):
                raw = await reader.readuntil(b"\r\n\r\n")
                first, *headers = raw.decode("ascii").strip().split("\r\n")
                fields = dict(line.lower().split(": ", 1) for line in headers)
                body = await reader.readexactly(int(fields["content-length"]))
                assert "authorization" not in fields
                if first == "GET /synthetic/v1/models HTTP/1.1":
                    assert not body
                    if fault:
                        provider_requests.append('timed-out-connection')
                        # Complete upstream only when told; the App can time out first.
                        await upstream_release.wait()
                        upstream_ceased.set()
                        return
                    provider_requests.append("connection")
                    payload = {"object": "list", "data": [
                        {"id": "Fixture/Chat:Exact", "ignored": "synthetic-not-browser-data"},
                        {"id": "Fixture/Other:Exact"}, {"id": "Fixture/Chat:Exact"}]}
                elif first == "GET /synthetic/info HTTP/1.1":
                    assert not body
                    provider_requests.append('tei-info')
                    payload = dict(model_id='Fixture/SPLADE', model_sha='test-checkpoint', max_input_length=512,
                                   model_type={'embedding': {'pooling': 'splade'}}, ignored='synthetic-not-browser-data')
                elif first == "POST /synthetic/embed_sparse HTTP/1.1":
                    assert json.loads(body) == {'inputs': ['Synthetic verification sample about Saturn.'], 'truncate': False}
                    provider_requests.append('sparse-shape')
                    payload = [[{'index': 987654, 'value': 0.125}]]
                else:
                    assert first == "POST /synthetic/v1/chat/completions HTTP/1.1"
                    data = json.loads(body)
                    assert data["model"] == "Fixture/Chat:Exact" and data["max_completion_tokens"] == 512
                    messages = data['messages']
                    finish = 'stop'
                    message = dict(role='assistant', content='synthetic-not-browser-data')
                    if messages[-1]['role'] == 'tool':
                        assert messages[-1]['content'] == '6721' and data['tools']
                        provider_requests.append('tool-result')
                        message['content'] = '6721'
                    elif data.get('tools'):
                        assert data['tools'][0]['function']['name'] == 'verification_lookup'
                        provider_requests.append('tool-call')
                        finish = 'tool_calls'
                        message.update(content=None, tool_calls=[dict(id='fixture_call', type='function', function=dict(
                            name='verification_lookup', arguments='{"item":"test-item"}'))])
                    elif type(messages[0]['content']) is list:
                        assert messages[0]['content'][1]['image_url']['url'].startswith('data:image/png;base64,')
                        provider_requests.append('vision')
                        message['content'] = 'Blue'
                    else:
                        assert messages == [{"role": "user", "content": "Reply with a short verification response."}]
                        provider_requests.append('chat')
                    payload = dict(object='chat.completion', choices=[dict(index=0, finish_reason=finish, message=message)])
                response = json.dumps(payload).encode()
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: "
                             + str(len(response)).encode() + b"\r\n\r\n" + response)
                await writer.drain()
        except asyncio.IncompleteReadError as exc:
            if exc.partial:
                provider_errors.append(True)
        except Exception:
            provider_errors.append(True)
        finally:
            writer.close()
            await writer.wait_closed()

    try:
        identity = Identity(engine, schema_head(migration_config()), budget, times)
        installation, status = await identity.operator_status()
        if status != "uninitialized":
            raise RuntimeError("fixture must start uninitialized")
        proof = await identity.arm(installation, uuid.uuid4(), "initial-setup")
        password = secrets.token_urlsafe(24) + " é У  "
        credential = secrets.token_urlsafe(27) if "--endpoints-only" in sys.argv else None
        protected = [proof, password] + ([credential] if credential else [])
        if "--verification-only" in sys.argv:
            provider = await asyncio.start_server(verify_wire, "127.0.0.1", 0)
        base_url = f"http://127.0.0.1:{provider.sockets[0].getsockname()[1]}/synthetic/v1" if provider else None
        entry = AccountEntry(identity)
        admin = None
        child = await asyncio.create_subprocess_exec(
            "node", "frontend/tests/e2e/workbench.mjs", *sys.argv[1:], stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, env={**os.environ, "DEBUG": ""},
        )
        try:
            child.stdin.write((json.dumps(dict(proof=proof, password=password, chromium=chromium, credential=credential, verification_base_url=base_url)) + "\n").encode())
            await child.stdin.drain()
            async for line in child.stdout:
                if line == b"expire-session\n":
                    # Nothing runs against preview: this fault changes only the disposable test DB.
                    async with engine.begin() as conn:
                        result = await conn.execute(text("UPDATE identity_session SET idle_until=clock_timestamp()-interval '1 second'"))
                        if result.rowcount != 1:
                            raise RuntimeError("expected one session to expire")
                    child.stdin.write(b"expired\n")
                    await child.stdin.drain()
                elif line in {b"approve-verification-fixture\n", b"approve-native-fixture\n"} and provider is not None:
                    route_url = base_url if line == b"approve-verification-fixture\n" else base_url.removesuffix("/v1")
                    async with engine.begin() as conn:
                        result = await conn.execute(text("""INSERT INTO model_egress_approval
                            (endpoint_id, endpoint_version, base_url, trust, auth, forwarding, networks, local_recovery_required)
                            SELECT endpoint_id, version, :url, 'local', 'none', 'local-only', ARRAY['127.0.0.1/32'::cidr], true
                            FROM model_endpoint_revision WHERE config->>'base_url'=:url AND version=1"""), {"url": route_url})
                        assert result.rowcount == 1
                    child.stdin.write(b'{"approved":true}\n')
                    await child.stdin.drain()
                elif line == b"timeout-verification-fixture\n" and provider is not None:
                    fault = True
                    child.stdin.write(b'{"armed":true}\n')
                    await child.stdin.drain()
                elif line == b"stage-recovery-fixture\n" and provider is not None:
                    async with engine.begin() as conn:
                        operation = await conn.scalar(text("""SELECT id FROM model_gateway_operation
                            WHERE code='timeout' AND completed_at IS NULL"""))
                    target = await lookup(engine, operation)
                    upstream_release.set()
                    await asyncio.wait_for(upstream_ceased.wait(), 2)
                    recovery = LocalRecovery(Path(os.environ['KS_RAG_GATEWAY_RECOVERY_DIR']))
                    recovery.attest(target, lambda: 'fixture/wire-ceased')
                    child.stdin.write(b'{"staged":true}\n')
                    await child.stdin.drain()
                elif line == b"observe-verification-fixture\n" and provider is not None:
                    assert not provider_errors
                    child.stdin.write((json.dumps(provider_requests) + "\n").encode())
                    await child.stdin.drain()
                elif line == b"seed-workbench-users\n":
                    # No credentials or application fixture routes; these accounts only exercise
                    # the real paginated directory in this already verified disposable database.
                    async with engine.begin() as conn:
                        await conn.execute(text("""
                            INSERT INTO identity_account (id, login, platform_role)
                            SELECT gen_random_uuid(), 'spatial-member-' || lpad(n::text, 2, '0'), 'user'
                            FROM generate_series(1, 26) AS n
                        """))
                    child.stdin.write(b'{"added":26}\n')
                    await child.stdin.drain()
                elif line == b"expire-admin-freshness\n":
                    # Test-only fault; the real password and reauthentication service are used in the browser.
                    async with engine.begin() as conn:
                        result = await conn.execute(text("""
                            UPDATE identity_session s SET fresh_until=clock_timestamp()-interval '1 second'
                            FROM identity_account a WHERE a.id=s.account_id AND a.login='review-operator-01'
                        """))
                        if result.rowcount < 1:
                            raise RuntimeError("expected an administrator session to expire freshness")
                    child.stdin.write(b"{\"expired\":true}\n")
                    await child.stdin.drain()
                elif line in {b"invite-ordinary\n", b"invite-other\n", b"recover-ordinary\n"}:
                    if admin is None:
                        admin = await identity.login("192.0.2.21", "review-operator-01", password_bytes(password, setting=False), None)
                        protected.extend((admin.cookie, admin.session.csrf))
                    key = digest(admin.cookie, "session")
                    if line == b"recover-ordinary\n":
                        async with identity.db() as conn:
                            actor = await identity.credential(conn, login="review-member-01")
                        issued = await entry.issue_recovery(key, admin.session.csrf, actor.id)
                    else:
                        name = "review-member-01" if line == b"invite-ordinary\n" else "review-member-02"
                        issued = await entry.issue_invitation(key, admin.session.csrf, role="user", bound_login=name)
                    synthetic_password = secrets.token_urlsafe(24) + " é У  "
                    protected.extend((issued.proof, synthetic_password))
                    child.stdin.write((json.dumps(dict(proof=issued.proof, password=synthetic_password)) + "\n").encode())
                    await child.stdin.drain()
                else:
                    raise RuntimeError("unknown Workbench fixture command")
            status = await child.wait()
            if status:
                return status
            for name in ("test_frontend.log", "test_backend.log"):
                log = directory / "logs" / name
                if log.is_file() and any(value in log.read_text() for value in protected):
                    raise RuntimeError("protected test input appeared in a managed log")
            return 0
        finally:
            if child.returncode is None:
                child.terminate()
                await child.wait()
    finally:
        if provider:
            provider.close()
            await provider.wait_closed()
        await budget.close()
        await dispose(engine)


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(run()))
    except Exception:
        # Do not let a driver or transport diagnostic echo fixture values.
        sys.exit("Workbench fixture failed; check managed slot, dependencies and browser result.")
