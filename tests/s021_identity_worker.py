"""Test-only worker fixture; never imported by the application or preview launcher."""

import os
from pathlib import Path

from starlette.datastructures import MutableHeaders

from backend.app.identity.service import Identity, Lifetimes
from backend.app.identity.transport import BrowserPolicy
from backend.app.main import create_app


def factory():
    mode = os.environ.get('S021_TEST_FAULT')
    if mode == 'before':
        audit = Identity.audit

        async def crash_before(connection, install, action, actor_class, reason, **kwargs):
            await audit(connection, install, action, actor_class, reason, **kwargs)
            if action == 'setup':
                os._exit(41)

        Identity.audit = staticmethod(crash_before)
    if mode == 'after':
        setup = Identity.setup

        async def crash_after(self, *args):
            await setup(self, *args)
            os._exit(42)

        Identity.setup = crash_after

    def settings():
        mode = os.environ.get('S021_TEST_TRANSPORT')
        if mode == 'tls':
            policy = BrowserPolicy('production', 'https://127.0.0.1:8081')
        elif mode == 'proxy':
            policy = BrowserPolicy('production', 'https://identity.test', '127.0.0.1')
        else:
            policy = BrowserPolicy('managed-test', 'http://127.0.0.1:5174')
        return policy, Path(os.environ['S021_TEST_RUNTIME']), Lifetimes()

    if registry := os.environ.get('S021_TEST_WORKER_REGISTRY'):
        fd = os.open(registry, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, f'{os.getppid()} {os.getpid()}\n'.encode('ascii'))
        finally:
            os.close(fd)

    app = create_app(identity_loader=settings)

    class FixtureIdentity:
        def __init__(self, app):
            self.app = app

        async def __call__(self, scope, receive, send):
            async def identify(message):
                if message['type'] == 'http.response.start':
                    headers = MutableHeaders(scope=message)
                    headers['x-fixture-worker'] = str(os.getpid())
                    headers['x-fixture-rollout'] = os.environ['S021_TEST_ROLLOUT']
                await send(message)
            await self.app(scope, receive, identify)

    app.add_middleware(FixtureIdentity)
    return app
