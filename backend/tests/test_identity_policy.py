import asyncio
import re
from ipaddress import ip_address
from unittest.mock import Mock

import pytest
from starlette.requests import Request

from backend.app.identity import crypto
from backend.app.identity.transport import BadTransport, BrowserPolicy, load_identity_settings


@pytest.mark.parametrize('bad', ['ab', '-abc', 'abc_', 'a/b', '\nabc', 'abc ', 'Ａbc', 'аbc', 'ab' + 'x'*63])
def test_login_rejects_before_canonicalization(bad):
    with pytest.raises(crypto.Invalid):
        crypto.canonical_login(bad)


def test_password_and_token_contract():
    assert crypto.canonical_login('Ab..__09-Z') == 'ab..__09-z'
    assert crypto.password_bytes(' pass\u0301phrase with space ', setting=True) == ' pasśphrase with space '.encode()
    assert crypto.password_bytes('🙂'*128, setting=True) == ('🙂'*128).encode()
    assert crypto.password_bytes('too short', setting=False) == b'too short'
    for bad in ['x'*14, '🙂'*129, '\ud800'*20, '🙂'*257]:
        with pytest.raises(crypto.Invalid):
            crypto.password_bytes(bad, setting=True)
    token = crypto.new_token()
    assert crypto.valid_token(token) and crypto.digest(token, 'session') != crypto.digest(token, 'bootstrap')
    for bad in [token+'=', token+'\n', token[:-1], 'A'*42+'B', 'A'*42+'+']:
        assert not crypto.valid_token(bad)


def test_bad_phc_dispatches_only_common_dummy(monkeypatch):
    good = crypto.HASHER.hash(b'synthetic')
    assert crypto.approved_phc(good)
    spy = Mock(return_value=True)
    monkeypatch.setattr(crypto, 'HASHER', Mock(verify=spy))
    for invalid in [None, 'garbage', good.replace('65536', '655360000'), good.replace('p=4', 'p=1'),
                    good.replace('v=19', 'v=16'), good.replace('argon2id', 'argon2i'), good[:-1] + 'B',
                    re.sub(r'([A-Za-z0-9+/])\$[^$]+$', lambda m: 'B' + m[0][1:], good), good+'='*161]:
        assert not crypto.verify(invalid, b'x')
        assert spy.call_args.args[0] == crypto.DUMMY
    assert crypto.verify(good, b'x')
    assert spy.call_args.args[0] == good


@pytest.mark.parametrize('origin', ['', 'http://example.test', 'https://Example.test', 'https://example.test/',
                                    'https://example.test:443', 'https://example.test?x', 'https://other@example.test',
                                    'https://example.test:0', 'https://2130706433', 'https://0x7f.1'])
def test_production_origin_is_explicit_and_canonical(origin):
    with pytest.raises(ValueError):
        BrowserPolicy('production', origin)


def request(headers=(), *, source='192.0.2.1', scheme='https', method='POST'):
    return Request({'type': 'http', 'client': (source, 1234), 'scheme': scheme, 'method': method,
                    'path': '/api/identity/login', 'query_string': b'', 'headers': [
                        (b'host', b'example.test'), (b'origin', b'https://example.test'),
                        (b'content-type', b'application/json'), (b'x-ksrag-request', b'identity'), *headers]})


def test_only_trusted_peer_can_assert_https_and_source():
    policy = BrowserPolicy('production', 'https://example.test', '192.0.2.8')
    forwarded = [(b'x-forwarded-for', b'::ffff:192.0.2.73'), (b'x-forwarded-proto', b'https')]
    direct = BrowserPolicy('production', 'https://example.test')
    assert direct.request_source(request(forwarded)) == '192.0.2.1'
    with pytest.raises(BadTransport):
        policy.request_source(request(forwarded))
    assert policy.request_source(request(forwarded, source='192.0.2.8', scheme='http')) == '192.0.2.73'
    with pytest.raises(BadTransport):
        policy.request_source(request(forwarded, scheme='http'))
    for bad in [[], forwarded + [(b'x-forwarded-for', b'192.0.2.1')],
                [(b'x-forwarded-for', b'198.51.100.1, 192.0.2.8'), forwarded[1]],
                forwarded + [(b'forwarded', b'for=192.0.2.3')],
                [(b'x-forwarded-for', b'no-ip'), forwarded[1]],
                [forwarded[0], (b'x-forwarded-proto', b'http')]]:
        with pytest.raises(BadTransport):
            policy.request_source(request(bad, source='192.0.2.8', scheme='http'))
    assert ip_address(direct.request_source(request(source='2001:0db8::1'))).compressed == '2001:db8::1'


def test_explicit_profiles_no_downgrade(monkeypatch):
    monkeypatch.setenv('RAG_IDENTITY_QUARANTINE', '1')
    with pytest.raises(crypto.Unavailable):
        load_identity_settings()
    monkeypatch.setenv('RAG_IDENTITY_QUARANTINE', '0')
    monkeypatch.setenv('RAG_DEV_MODE', '1')
    monkeypatch.setenv('RAG_TEST_MODE', '1')
    monkeypatch.setenv('RAG_IDENTITY_PROFILE', 'managed-dev')
    monkeypatch.setenv('RAG_IDENTITY_ORIGIN', 'http://127.0.0.1:5174')
    with pytest.raises(crypto.Unavailable):
        load_identity_settings()
    monkeypatch.setenv('RAG_IDENTITY_PROFILE', 'managed-test')
    assert load_identity_settings()[0].cookie == 'ksrag-test-session'
    monkeypatch.setenv('RAG_IDENTITY_ORIGIN', 'http://127.0.0.1:5173')
    with pytest.raises(crypto.Unavailable):
        load_identity_settings()


def test_native_slots_are_shared_between_budgets_and_never_queued(tmp_path):
    runtime = tmp_path / 'identity'
    runtime.mkdir(mode=0o700)

    async def scenario():
        first, second = crypto.NativeBudget(runtime), crypto.NativeBudget(runtime)
        slots = [first.acquire(), second.acquire(), first.acquire(), second.acquire()]
        try:
            assert all(slot for slot in slots)
            assert first.acquire() is second.acquire() is None
            slots.pop().close()
            again = second.acquire()
            assert again is not None
            slots.append(again)
        finally:
            for slot in slots:
                slot.close()
            await first.close()
            await second.close()

    asyncio.run(scenario())


def test_runtime_slot_replacement_invalidates_fingerprint(tmp_path):
    runtime = tmp_path / 'identity'
    runtime.mkdir(mode=0o700)

    async def scenario():
        first = crypto.NativeBudget(runtime)
        claimed = first.acquire()
        original = runtime / 'identity-kdf-v1-0.lock'
        original.rename(runtime / 'retired-slot')
        second = crypto.NativeBudget(runtime)
        try:
            assert first.fence != second.fence
            with pytest.raises(crypto.Unavailable):
                first.acquire()
        finally:
            claimed.close()
            await first.close()
            await second.close()
    asyncio.run(scenario())


def test_failed_submission_never_uses_or_closes_the_released_permit(tmp_path, monkeypatch):
    import threading

    runtime = tmp_path / 'identity'
    runtime.mkdir(mode=0o700)

    async def scenario():
        budget = crypto.NativeBudget(runtime)
        busy, abandoned = budget.acquire(), budget.acquire()
        started, release = threading.Event(), threading.Event()
        called = []

        def occupy():
            started.set()
            assert release.wait(5)

        task = asyncio.create_task(busy.run(occupy))
        try:
            assert await asyncio.to_thread(started.wait, 2)
            # The first native worker is busy. CPython queues the second
            # callable and then fails while starting an additional worker.
            with monkeypatch.context() as m:
                def fail_start(_):
                    raise RuntimeError('synthetic thread-start failure')
                m.setattr(threading.Thread, 'start', fail_start)
                with pytest.raises(crypto.Unavailable):
                    await abandoned.run(lambda: called.append('abandoned'))
            assert budget.executor._work_queue.qsize() == 1
            abandoned.close()
            with pytest.raises(crypto.Unavailable):
                budget.acquire()
            restarted = crypto.NativeBudget(runtime)
            replacement = restarted.acquire()
            assert replacement is not None
            release.set()
            await task
            # A sentinel traverses the actual executor behind the rejected item.
            assert await asyncio.get_running_loop().run_in_executor(budget.executor, lambda: 'drained') == 'drained'
            assert called == []
            import os
            os.fstat(replacement.fd)
            replacement.close()
            await restarted.close()
        finally:
            release.set()
            await task
            await budget.close()

    asyncio.run(scenario())


def test_first_thread_failure_retains_no_inputs_and_bounds_repeated_submits(tmp_path, monkeypatch):
    import gc
    import threading
    import weakref

    class Input:
        pass

    async def scenario():
        budget = crypto.NativeBudget(tmp_path)
        slots = [budget.acquire() for _ in range(2)]
        try:
            caller = Input()
            ref = weakref.ref(caller)
            with monkeypatch.context() as m:
                def fail_start(_):
                    raise RuntimeError('synthetic thread-start failure')
                m.setattr(threading.Thread, 'start', fail_start)
                with pytest.raises(crypto.Unavailable):
                    await slots[0].run(lambda _: pytest.fail('must not dispatch'), caller)
                del caller
                for _ in range(12):
                    with pytest.raises(crypto.Unavailable):
                        budget.acquire()
                    with pytest.raises(crypto.Unavailable):
                        await slots[1].run(lambda: pytest.fail('must not enqueue'))
                gc.collect()
                assert ref() is None and budget.executor._work_queue.qsize() == 1
        finally:
            for slot in slots:
                slot.close()
            await budget.close()
        fresh = crypto.NativeBudget(tmp_path)
        slot = fresh.acquire()
        assert await slot.run(lambda: 'dispatched') == 'dispatched'
        await fresh.close()
    asyncio.run(scenario())


@pytest.mark.parametrize('budget', [0.001, 0.05])
def test_account_body_is_not_sent_if_synchronous_handoff_runs_late(monkeypatch, budget):
    import time
    import uuid
    from types import SimpleNamespace
    from backend.app.identity import api
    from backend.app.identity.service import Session

    async def scenario():
        stamp = time.monotonic()

        async def observe(key, handoff):
            await handoff(Session(uuid.uuid4(), 'admin-fixture', 'admin', True, crypto.new_token()), stamp + budget)

        async def send(message):
            nonlocal stamp
            types.append(message['type'])
            stamp += budget + 0.001  # No scheduling yield before body send.

        types = []
        monkeypatch.setattr(api, 'monotonic', lambda: stamp)
        identity = SimpleNamespace(service=SimpleNamespace(observe=observe), inflight=0)
        with pytest.raises(crypto.Unavailable):
            await api.AccountResponse(identity, b'fixture')({'type': 'http'}, None, send)
        assert types == ['http.response.start'] and identity.inflight == 0
    asyncio.run(scenario())


def test_account_handoff_timeout_cancels_suspended_body_send():
    import time
    import uuid
    from types import SimpleNamespace
    from backend.app.identity import api
    from backend.app.identity.service import Session

    async def scenario():
        cancelled = asyncio.Event()
        messages = []

        async def observe(_, handoff):
            await handoff(Session(uuid.uuid4(), 'admin-fixture', 'admin', True, crypto.new_token()),
                          time.monotonic() + 0.05)

        async def send(message):
            if message['type'] == 'http.response.body':
                try:
                    await asyncio.Event().wait()
                finally:
                    cancelled.set()
            messages.append(message['type'])

        identity = SimpleNamespace(service=SimpleNamespace(observe=observe), inflight=0)
        async def measure():
            with pytest.raises(TimeoutError):
                await api.AccountResponse(identity, b'fixture')({'type': 'http'}, None, send)
        await asyncio.wait_for(measure(), 1)
        assert cancelled.is_set() and messages == ['http.response.start'] and identity.inflight == 0

    asyncio.run(scenario())
