"""The serving proof is private, bounded and never replayed by another worker."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from backend.app.model_registry import preview_probe


@pytest.mark.parametrize('complete', [True, False])
def test_preview_startup_cannot_replay_or_pass_on_claimed_probe(tmp_path, monkeypatch, complete):
    async def run():
        tmp_path.chmod(0o700)
        state = SimpleNamespace(policy=SimpleNamespace(profile='managed-dev'), model_gateway=object())
        monkeypatch.setenv('RAG_R1_SERVING_CHECK', str(tmp_path))
        monkeypatch.setenv('RAG_R1_SERVING_FINGERPRINT', 'f' * 64)
        calls = []

        async def results(app_state, fingerprint):
            assert app_state is state and fingerprint == 'f' * 64
            calls.append(True)
            for i in range(6 if complete else 3):
                yield {'route': str(i), 'result': 'verified'}

        monkeypatch.setattr(preview_probe, 'frozen_results', results)
        if complete:
            await preview_probe.startup_probe(state)
        else:
            with pytest.raises(RuntimeError, match='serving worker failed'):
                await preview_probe.startup_probe(state)
        evidence = json.loads((tmp_path / 'result.json').read_text())
        assert evidence['verified'] is complete
        with pytest.raises(RuntimeError, match='already claimed'):
            await preview_probe.startup_probe(state)
        assert calls == [True]
        assert json.loads((tmp_path / 'result.json').read_text()) == evidence

    asyncio.run(run())
