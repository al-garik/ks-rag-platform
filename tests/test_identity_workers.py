"""Actual Uvicorn processes, one fixed inherited test listener, and real PostgreSQL."""

import asyncio
import math
import os
import random
import signal
import socket
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text

from backend.app.identity.crypto import HASHER, password_bytes
from scripts import dev
from test_identity_postgres import (HEADERS, ORIGIN, PASSWORD, PREFIX, arm, initialized, rig, setup_fields, sql, target)  # noqa: F401

pytestmark = pytest.mark.skipif(os.environ.get('KS_RAG_RUN_S012') != '1', reason='requires managed test slot')
ADDRESS = 'http://127.0.0.1:8081'
MIB = 1024**2


@contextmanager
def listener():
    dev.check_port(8081, '127.0.0.1')
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(('127.0.0.1', 8081))
        sock.listen(128)
        yield sock


@contextmanager
def worker(target, sock, path, *, group='first', workers=1, fault=None, tls=None, proxy=False, registry=None):
    env = {**dev.postgres_environment(True, target[2], target[3]), 'S021_TEST_RUNTIME': str(target[1]),
           'S021_TEST_ROLLOUT': group, 'PYTHONPATH': str(dev.ROOT)}
    if fault:
        env['S021_TEST_FAULT'] = fault
    if registry is not None:
        env['S021_TEST_WORKER_REGISTRY'] = str(registry)
    cmd = [sys.executable, '-m', 'uvicorn', 's021_identity_worker:factory', '--app-dir', 'tests', '--factory',
           '--fd', str(sock.fileno()), '--workers', str(workers), '--no-access-log', '--no-proxy-headers']
    if tls:
        env['S021_TEST_TRANSPORT'] = 'tls'
        key, cert = tls
        cmd.extend(['--ssl-keyfile', str(key), '--ssl-certfile', str(cert)])
    if proxy:
        env['S021_TEST_TRANSPORT'] = 'proxy'
    with path.open('wb') as log:
        process = subprocess.Popen(cmd, cwd=dev.ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log,
                                   stderr=subprocess.STDOUT, pass_fds=(sock.fileno(),), start_new_session=True)
        try:
            yield process
        finally:
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)  # Own freshly launched test group only.
                process.wait(timeout=5)


def browser():
    return httpx.AsyncClient(base_url=ADDRESS, timeout=5, trust_env=False,
                             limits=httpx.Limits(max_connections=40, max_keepalive_connections=0))


async def ready(http, *, rollout='first'):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            answer = await http.get('/api/readyz', timeout=.4)
            if answer.status_code == 200 and answer.headers.get('x-fixture-rollout') == rollout:
                return
        except httpx.RequestError:
            pass
        await asyncio.sleep(.035)
    pytest.fail('real test worker did not report readiness', pytrace=False)


def test_killed_setup_recovers_before_commit_and_reconciles_after_commit(target, tmp_path):
    async def run():
        async with rig(target) as (service, _, app), browser() as http:
            install, proof = await arm(service)
            op = uuid.uuid4()
            # Same request ID is safe after explicit reconciliation, never inferred from missing HTTP ACK.
            payload = setup_fields(proof, operation=op)
            headers = {**HEADERS, 'Host': '127.0.0.1:5174'}
            with listener() as sock:
                for phase, exit_code, rows in [('before', 41, 0), ('after', 42, 1)]:
                    with worker(target, sock, tmp_path/f'{phase}.log', fault=phase) as process:
                        await ready(http)
                        with pytest.raises(httpx.RemoteProtocolError):
                            await http.post(PREFIX+'/setup', json=payload, headers=headers)
                        assert await asyncio.to_thread(process.wait, 6) == exit_code
                    assert await sql(service, 'SELECT count(*) FROM identity_account') == [(rows,)]
                    assert await sql(service, 'SELECT count(*) FROM identity_credential') == [(rows,)]
                    assert await sql(service, 'SELECT count(*) FROM identity_bootstrap') == [(1-rows,)]
                    assert await service.operator_status(op) == (install, ('setup', 'committed') if rows else None)
                with worker(target, sock, tmp_path/'restart.log'):
                    await ready(http)
                    retry = await http.post(PREFIX+'/setup', json=payload, headers=headers)
                    assert retry.status_code == 400 and 'set-cookie' not in retry.headers
                    assert (await http.get(PREFIX+'/account', headers={'Host': '127.0.0.1:5174'})).status_code == 401
                    valid = await http.post(PREFIX+'/login', json={'login':'admin-01','password':PASSWORD}, headers=headers)
                    assert valid.status_code == 200
    asyncio.run(run())


def resident_bytes(pid):
    try:
        for line in Path(f'/proc/{pid}/status').read_text().splitlines():
            if line.startswith('VmRSS:'):
                return int(line.split()[1])*1024
    except FileNotFoundError:
        pass
    return 0


def flock_owners(directory):
    # Hold counts are measured independently of the app using this fixture's local file identities.
    files = set()
    for path in directory.glob('identity-kdf-v1-*.lock'):
        info = path.stat()
        files.add((os.major(info.st_dev), os.minor(info.st_dev), info.st_ino))
    owners = []
    for line in Path('/proc/locks').read_text().splitlines():
        parts = line.split()
        if len(parts) != 8 or parts[1] != 'FLOCK' or parts[3] != 'WRITE':
            continue
        major, minor, inode = parts[5].split(':')
        if (int(major,16), int(minor,16), int(inode)) in files:
            owners.append(int(parts[4]))
    return owners


def p95(values):
    return sorted(values)[math.ceil(len(values)*.95)-1]


def test_actual_workers_nat_burst_rollout_budget_and_redaction(target, tmp_path, capsys):
    async def run():
        async with rig(target) as (service, asgi, _), browser() as http:
            await initialized(service, asgi)
            phc = await asyncio.to_thread(HASHER.hash, password_bytes(PASSWORD, setting=True))
            # Technical accounts, independent database fixture. No registration or test route.
            users = [f'employee-{i:02}' for i in range(20)]
            async with service.engine.begin() as conn:
                await conn.execute(text("INSERT INTO identity_account(id, login, platform_role) VALUES (:id,:login,'user')"),
                                   identities := [{'id': uuid.uuid4(), 'login': user} for user in users])
                await conn.execute(text('INSERT INTO identity_credential(account_id, phc) VALUES (:id, :phc)'),
                                   [{'id': actor['id'], 'phc': phc} for actor in identities])
            headers = {**HEADERS, 'Host': '127.0.0.1:5174'}
            canary = uuid.uuid4().hex
            start_marker = httpx.AsyncClient(base_url=ADDRESS, timeout=3, trust_env=False)
            metrics = {'peak': 0, 'rss': 0, 'worker_rss': 0}
            seen = set()
            registry = tmp_path / 'worker-pids'
            expected = set()
            rollout_groups = set()
            async def monitor():
                while True:
                    pids = flock_owners(target[1])
                    metrics['peak'] = max(metrics['peak'], len(pids))
                    assert set(pids) <= expected
                    rss = [resident_bytes(pid) for pid in expected]
                    assert len(rss) == 4 and all(rss), 'all four live worker processes must be sampled'
                    metrics['rss'] = max(metrics['rss'], sum(rss))
                    metrics['worker_rss'] = max([metrics['worker_rss'], *rss])
                    await asyncio.sleep(.008)
            rng = random.Random(358)
            async def attempt(user):
                # Separate client/cookie jar per browser. All requests have one observed source.
                async with browser() as member:
                    deadline = time.monotonic()+29
                    while time.monotonic() < deadline:
                        started = time.monotonic()
                        result = await member.post(PREFIX+'/login', json={'login':user,'password':PASSWORD}, headers=headers)
                        elapsed = time.monotonic()-started
                        rollout_groups.add(result.headers['x-fixture-rollout'])
                        seen.add(int(result.headers['x-fixture-worker']))
                        if result.status_code == 200:
                            assert result.json()['account']['login'] == user
                            observed = await member.get(PREFIX+'/account', headers={'Host':'127.0.0.1:5174'})
                            assert observed.status_code == 200 and observed.json()['account']['login'] == user
                            return elapsed
                        assert result.status_code == 429 and result.headers['retry-after'] == '1'
                        assert 'set-cookie' not in result.headers
                        await asyncio.sleep(1 + rng.uniform(.02,.35))
                pytest.fail('bounded same-source retry deadline elapsed', pytrace=False)
            with listener() as sock, worker(target, sock, tmp_path/'first.log', workers=2, registry=registry) as first:
                await ready(http)
                # Warm pool and verify a positive control before the distinct-user wave.
                async with browser() as warm:
                    r = await warm.post(PREFIX+'/login', json={'login':'admin-01','password':PASSWORD}, headers=headers)
                    assert r.status_code == 200
                with worker(target, sock, tmp_path/'next.log', group='next', workers=2, registry=registry) as next_group:
                    await ready(http, rollout='next')
                    deadline = time.monotonic() + 5
                    while time.monotonic() < deadline:
                        rows = [tuple(map(int, row.split())) for row in registry.read_text().splitlines()]
                        first_pids = {pid for parent, pid in rows if parent == first.pid}
                        next_pids = {pid for parent, pid in rows if parent == next_group.pid}
                        if len(first_pids) == len(next_pids) == 2:
                            break
                        await asyncio.sleep(.02)
                    expected = first_pids | next_pids
                    assert len(expected) == 4 and all(resident_bytes(pid) for pid in expected)
                    async with start_marker as marker:
                        bad = await marker.post(PREFIX+'/login?proof='+canary, content=canary,
                                                headers={**headers, 'Authorization':canary, 'Cookie':canary, 'X-KSRAG-CSRF':canary})
                        assert bad.status_code == 403 and canary not in bad.text
                    task = asyncio.create_task(monitor())
                    started = time.monotonic()
                    try:
                        all_attempts = asyncio.gather(*(attempt(user) for user in users))
                        await asyncio.sleep(.03)
                        assert (await http.get('/api/healthz', timeout=.7)).status_code == 200
                        elapsed = await all_attempts
                    finally:
                        task.cancel()
                        with pytest.raises(asyncio.CancelledError):
                            await task
                    completion = time.monotonic()-started
                    assert completion <= 30 and p95(elapsed) <= 1
                    assert rollout_groups == {'first','next'} and seen <= expected
                    assert metrics['peak'] == 4 and 0 < metrics['rss'] <= 1024*MIB
                    invalid_latency = {name: [] for name in ('admin-01', 'unknown-demo')}
                    # Compare the real paths on one warmed keep-alive worker.
                    # Cross-worker/rollout memory and latency were exercised above.
                    async with httpx.AsyncClient(base_url=ADDRESS, timeout=5, trust_env=False,
                                                 limits=httpx.Limits(max_connections=1)) as candidate:
                        warmed = await candidate.post(PREFIX+'/login', json={'login': 'timing-warmup', 'password': 'synthetic wrong'},
                                                      headers=headers)
                        assert warmed.status_code == 401
                        worker_id = warmed.headers['x-fixture-worker']
                        for _ in range(5):
                            for name in invalid_latency:
                                for count in range(3):
                                    started = time.monotonic()
                                    r = await candidate.post(PREFIX+'/login', json={'login': name, 'password': 'synthetic wrong'},
                                                             headers=headers)
                                    duration = time.monotonic() - started
                                    if r.status_code != 429:
                                        break
                                    await asyncio.sleep(1.05)
                                assert r.status_code == 401 and r.json() == {'status': 'invalid-credentials'}
                                assert 'set-cookie' not in r.headers and r.headers['x-fixture-worker'] == worker_id
                                invalid_latency[name].append(duration)
                    known = p95(invalid_latency['admin-01'])
                    unknown = p95(invalid_latency['unknown-demo'])
                    assert abs(known-unknown) <= .25
                    print(f'S02.1 invalid n=5/group known p95={known:.3f}s unknown p95={unknown:.3f}s')
                    print(f'S02.1 NAT n=20 total={completion:.3f}s warm p95={p95(elapsed):.3f}s '
                          f'rss_workers={len(expected)} request_workers={len(seen)} peak_slots={metrics["peak"]} peak_total_rss={metrics["rss"]/MIB:.1f}MiB '
                          f'peak_worker_rss={metrics["worker_rss"]/MIB:.1f}MiB')
            for path in [tmp_path/'first.log', tmp_path/'next.log']:
                log = path.read_text()
                if any(secret in log for secret in (canary, PASSWORD)):
                    pytest.fail('protected material in real worker logs', pytrace=False)
    asyncio.run(run())
    results = capsys.readouterr().out
    with capsys.disabled():
        print(results.strip())


@contextmanager
def frontend(path):
    dev.check_port(5174, '127.0.0.1')
    env = dev.app_environment(True)
    command = ['npm', 'run', 'dev:test', '--', '--host', '127.0.0.1', '--port', '5174', '--strictPort']
    with path.open('wb') as log:
        process = subprocess.Popen(command, cwd=dev.ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            yield process
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)


def test_real_chromium_identity_through_managed_vite_proxy(target, tmp_path):
    import json
    import shutil

    if shutil.which('chromium') is None:
        pytest.skip('installed Chromium required for real browser verification')

    async def run():
        async with rig(target) as (service, _, app), browser() as http:
            _, proof = await arm(service)
            canary = uuid.uuid4().hex
            with listener() as sock, worker(target, sock, tmp_path/'server.log'), frontend(tmp_path/'vite.log'):
                await ready(http)
                async with httpx.AsyncClient(base_url=ORIGIN, trust_env=False, timeout=1) as via_proxy:
                    deadline = time.monotonic() + 8
                    while time.monotonic() < deadline:
                        try:
                            if (await via_proxy.get('/api/readyz')).status_code == 200:
                                break
                        except httpx.RequestError:
                            pass
                        await asyncio.sleep(.075)
                    else:
                        pytest.fail('isolated frontend unavailable', pytrace=False)
                    rejected = await via_proxy.get(PREFIX+'/account?proof='+canary)
                    assert rejected.status_code == 403 and canary not in rejected.text
                    ambiguous = await via_proxy.get(PREFIX+'/account', headers=[('Cookie','a=1'), ('Cookie','b=2')])
                    assert ambiguous.status_code == 403  # Tested before Node header coalescing.
                profile = tmp_path/'chromium'
                data = json.dumps({'setup':setup_fields(proof), 'profile':str(profile),
                                   'login':{'login':'Admin-01','password':PASSWORD}})
                run = await asyncio.to_thread(subprocess.run, ['node', 'tests/s021_browser_probe.mjs'], input=data,
                                              text=True, capture_output=True, timeout=30, cwd=dev.ROOT)
                if run.returncode != 0:
                    stages = ('launch', 'navigate', 'identity flow', 'cookie flags', 'durable logout')
                    stage = next((name for name in stages if run.stderr.strip().endswith('at '+name)), 'browser process')
                    pytest.fail(f'Chromium identity probe failed at {stage}', pytrace=False)
                assert await sql(service, "SELECT action FROM identity_audit ORDER BY id") == [
                    ('arm',), ('setup',), ('login',), ('reauthenticate',), ('logout',)]
            for path in [tmp_path/'server.log', tmp_path/'vite.log']:
                log = path.read_text()
                if any(value in log for value in (canary, proof, PASSWORD)):
                    pytest.fail('protected material in real browser proxy or worker logs', pytrace=False)
    asyncio.run(run())


def test_production_tls_and_trusted_ingress_on_actual_sockets(target, tmp_path):
    import shutil
    import ssl

    if shutil.which('openssl') is None:
        pytest.skip('OpenSSL required for a disposable trusted TLS certificate')

    async def run():
        async with rig(target) as (service, asgi, _):
            await initialized(service, asgi)
            key, cert = tmp_path/'tls-key.pem', tmp_path/'tls-cert.pem'
            generated = subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                                        '-keyout', str(key), '-out', str(cert), '-subj', '/CN=127.0.0.1',
                                        '-addext', 'subjectAltName=IP:127.0.0.1'], stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=7)
            assert generated.returncode == 0 and key.stat().st_mode & 0o077 == 0
            context = ssl.create_default_context(cafile=str(cert))
            credentials = {'login':'admin-01', 'password':PASSWORD}
            https_origin = 'https://127.0.0.1:8081'
            with listener() as sock:
                with worker(target, sock, tmp_path/'tls.log', tls=(key,cert)):
                    async with httpx.AsyncClient(base_url=https_origin, verify=context, trust_env=False) as tls:
                        await ready(tls)
                        r = await tls.post(PREFIX+'/login', json=credentials, headers={**HEADERS, 'Origin':https_origin})
                        assert r.status_code == 200 and 'Secure' in r.headers['set-cookie']
                        assert r.headers['set-cookie'].startswith('__Host-ksrag-session=')
                        assert (await tls.get(PREFIX+'/account')).status_code == 200
                with worker(target, sock, tmp_path/'proxy.log', proxy=True):
                    async with browser() as trusted:
                        await ready(trusted)
                        headers = {**HEADERS, 'Host':'identity.test', 'Origin':'https://identity.test',
                                   'X-Forwarded-Proto':'https', 'X-Forwarded-For':'198.51.100.27'}
                        for altered in [{**headers, 'X-Forwarded-For':'198.51.100.27, 192.0.2.3'},
                                        {**headers, 'X-Forwarded-Proto':'http'}, {**headers, 'Forwarded':'for=198.51.100.27'}]:
                            assert (await trusted.post(PREFIX+'/login', json=credentials, headers=altered)).status_code == 403
                        r = await trusted.post(PREFIX+'/login', json=credentials, headers=headers)
                        assert r.status_code == 200 and 'Secure' in r.headers['set-cookie']
                        async with httpx.AsyncClient(base_url=ADDRESS,
                                                     transport=httpx.AsyncHTTPTransport(local_address='127.0.0.2')) as spoof:
                            forbidden = await spoof.post(PREFIX+'/login', json=credentials, headers=headers)
                            assert forbidden.status_code == 403 and 'set-cookie' not in forbidden.headers
    asyncio.run(run())
