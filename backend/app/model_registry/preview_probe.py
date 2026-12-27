"""One-shot, operator-scoped verification through the actual preview Gateway."""

import asyncio
import json
import os
import re
import stat

from sqlalchemy import text

from .deployment_check import FrozenPreview


async def frozen_results(state, fingerprint):
    async with state.service.db() as db:
        installation = await db.scalar(text('SELECT id FROM identity_installation WHERE singleton'))
    proof = FrozenPreview(installation, fingerprint)
    async for role, result in state.model_gateway.verify_frozen_preview(proof):
        verified = result.get('verified', result.get('dimension') is not None or bool(result.get('sparse_entries')))
        yield {'route': role, 'result': 'verified' if verified else 'unexpected-result', **result}
        if not verified:
            return


async def startup_probe(state):
    path = os.environ.get('RAG_R1_SERVING_CHECK')
    if not path:
        return
    fingerprint = os.environ.get('RAG_R1_SERVING_FINGERPRINT', '')
    if (state is None or state.policy.profile != 'managed-dev' or state.model_gateway is None
            or re.fullmatch(r'[0-9a-f]{64}', fingerprint) is None):
        raise RuntimeError('preview probe requires the managed serving application')
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(directory)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise RuntimeError('preview probe directory is not private')
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        try:
            fd = os.open('claimed', flags, 0o600, dir_fd=directory)
        except FileExistsError:
            # No second process can pass startup or replay a partly sent probe.
            raise RuntimeError('preview probe already claimed') from None
        os.close(fd)
        results = []
        blocked = None
        try:
            async with asyncio.timeout(120):
                async for result in frozen_results(state, fingerprint):
                    results.append(result)
        except Exception as error:
            blocked = type(error).__name__
        confirmed = len(results) == 6 and all(item['result'] == 'verified' for item in results) and blocked is None
        fd = os.open('result.tmp', flags, 0o600, dir_fd=directory)
        with os.fdopen(fd, 'w', encoding='utf-8') as receipt:
            json.dump({'pid': os.getpid(), 'verified': confirmed, 'routes': results, 'blocked': blocked}, receipt)
        os.rename('result.tmp', 'result.json', src_dir_fd=directory, dst_dir_fd=directory)
        if not confirmed:
            raise RuntimeError('serving worker failed the managed route check')
    finally:
        os.close(directory)
