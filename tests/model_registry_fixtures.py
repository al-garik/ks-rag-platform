"""Seed saved revision and approval fixtures without invoking a sender."""

from uuid import UUID

from backend.app.model_adapters.operations import Operation
from backend.app.model_registry.resolution import RevisionRef
from test_binding_resolution_postgres import registered
from test_identity_postgres import sql
from test_model_endpoints_postgres import SENTINEL, save as save_endpoint


class RegistryFixture:
    def __init__(self, service, browser, csrf, port):
        self.service, self.browser, self.csrf, self.port = service, browser, csrf, port

    async def db(self, statement, params=None):
        return await sql(self.service, statement, params)

    async def approve(self, selection, *, scope='127.0.0.1/32', forwarding='local-only', url=None, recovery=False):
        await self.db('''INSERT INTO model_egress_approval
            (endpoint_id, endpoint_version, base_url, trust, auth, forwarding, networks, local_recovery_required)
            SELECT endpoint_id, version, COALESCE(:url, config->>'base_url'), config->>'trust', config->>'auth',
                   :forwarding, ARRAY[CAST(:scope AS cidr)], :recovery
            FROM model_endpoint_revision WHERE (endpoint_id,version)=(:id,:version)
            ON CONFLICT (endpoint_id,endpoint_version) DO UPDATE SET
                networks=excluded.networks, forwarding=excluded.forwarding, base_url=excluded.base_url,
                local_recovery_required=excluded.local_recovery_required''',
            dict(id=selection.id, version=selection.version, scope=scope, forwarding=forwarding, url=url, recovery=recovery))

    async def endpoint(self, route='proxy', route_pool=None, cap=8, *, approval=True, endpoint=None,
                       version=1, queue_ms=60000, transport_ms=25000, native=False, api_path='/v1', **changes):
        is_keyed = route == 'keyed'
        auth = changes.pop('auth', 'bearer' if is_keyed else 'none')
        if is_keyed and endpoint is None:
            changes = {'credential_action': 'replace', 'secret': SENTINEL, **changes}
        response = await save_endpoint(self.browser, self.csrf, endpoint, str(version - 1),
                                       name='Synthetic ' + route, base_url=f'http://127.0.0.1:{self.port}/{route}' + ('' if native else api_path),
                                       pool_id=str(route_pool or ''), concurrency_cap=cap, queue_ms=queue_ms,
                                       transport_ms=transport_ms, auth=auth, **changes)
        assert response.status_code == (201 if endpoint is None else 204), response.status_code
        eid = UUID(response.json()['id']) if endpoint is None else endpoint
        selection = RevisionRef(id=eid, version=version)
        if approval:
            await self.approve(selection)
        return selection

    async def bind(self, endpoint, model, additional=None, **changes):
        mid, bid = await registered(self.browser, self.csrf, str(endpoint.id), additional or '', provider_model_id=model, **changes)
        return dict(endpoint=endpoint, binding=RevisionRef(id=bid, version=1),
                    model=RevisionRef(id=mid, version=1), operation=Operation(changes['contract'][0]) if 'contract' in changes else Operation.CHAT)
