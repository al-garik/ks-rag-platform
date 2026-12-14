"""Test-only worker fixture; never imported by the application or preview launcher."""

import os
from pathlib import Path

from starlette.requests import Request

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

    app = create_app(identity_loader=settings)

    @app.middleware('http')
    async def identify_fixture_worker(request: Request, call_next):
        response = await call_next(request)
        response.headers['x-fixture-worker'] = str(os.getpid())
        response.headers['x-fixture-rollout'] = os.environ['S021_TEST_ROLLOUT']
        return response

    return app
