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
