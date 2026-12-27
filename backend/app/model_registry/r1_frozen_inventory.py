"""Frozen preview inventory and two dialect appends for revision 021."""

import json
from hashlib import sha256

from sqlalchemy import text


# Immutable 020 and 021 dialect identities (operation strings, not SDK metadata).
ROUTES = {
    ('bearer', 'chat'): ('LiteLLM chat', ('openai-compatible-chat-completions', 1, 'chat/completions'), None),
    ('bearer', 'dense_embedding'): ('LiteLLM dense', ('openai-compatible-embeddings', 1, 'embeddings'), None),
    ('bearer', 'rerank'): ('LiteLLM rerank', ('cohere-v2-rerank', 1, 'rerank'), ('litellm-rerank', 1, 'rerank')),
    ('none', 'dense_embedding'): ('TEI dense', ('openai-compatible-embeddings', 1, 'embeddings'), None),
    ('none', 'learned_sparse_embedding'): ('TEI SPLADE', ('tei-embed-sparse', 1, 'embed_sparse'), None),
    ('none', 'rerank'): ('TEI rerank', ('cohere-v2-rerank', 1, 'rerank'), ('tei-native-rerank', 1, 'rerank')),
}


class DeploymentCheckDenied(Exception):
    """The saved inventory no longer matches the deployed proof scope."""


_CURRENT = text('''
    SELECT b.id AS binding_id, b.version AS binding_version, b.enabled, b.hard_blocked,
           br.operation, br.adapter_id, br.adapter_version, br.path, br.settings, br.legacy_deployment_id,
           m.id AS model_id, m.version AS model_version, mr.provider_model_id, mr.model_revision,
           e.id AS endpoint_id, e.version AS endpoint_version, e.trust_revoked, e.quarantined,
           er.config, er.credential_version, c.state AS credential_state,
           er.pool_id AS route_pool_id, rp.enabled AS route_pool_enabled,
           br.pool_id AS binding_pool_id, bp.enabled AS binding_pool_enabled,
           c.state AS active_credential
    FROM model_binding b JOIN model_binding_revision br USING (id, version)
    JOIN model_registration m ON m.id=b.model_id
    JOIN model_registration_revision mr ON (mr.id, mr.version)=(m.id, m.version)
    JOIN model_endpoint e ON e.id=br.endpoint_id
    JOIN model_endpoint_revision er ON (er.endpoint_id, er.version)=(e.id, e.version)
    LEFT JOIN model_endpoint_credential c
        ON (c.endpoint_id, c.version)=(er.endpoint_id, er.credential_version) AND c.format=1
    LEFT JOIN model_capacity_pool rp ON rp.id=er.pool_id
    LEFT JOIN model_capacity_pool bp ON bp.id=br.pool_id
    WHERE b.id=:binding_id
''')


def inspect(db, installation, fingerprint, *, before_conversion, predecessor=False):
    bindings = db.execute(text('SELECT id FROM model_binding LIMIT 7')).scalars().all()
    if len(bindings) != len(ROUTES):
        raise DeploymentCheckDenied('preview-binding-count-changed')
    scope, pins = {}, {}
    for binding in bindings:
        row = db.execute(_CURRENT, {'binding_id': binding}).one_or_none()
        if row is None:
            raise DeploymentCheckDenied('preview-binding-changed')
        route = ROUTES.get((row.config['auth'], row.operation))
        if route is None:
            raise DeploymentCheckDenied('preview-operation-changed')
        role, legacy, managed = route
        actual = (row.adapter_id, row.adapter_version, row.path)
        target = managed or legacy
        if (role in scope or row.enabled or row.hard_blocked or row.quarantined or row.trust_revoked
                or row.config.get('trust') != 'local' or actual != (legacy if before_conversion else target)
                or row.legacy_deployment_id is not None
                or (row.route_pool_id is not None and row.route_pool_enabled is not True)
                or (row.binding_pool_id is not None and row.binding_pool_enabled is not True)
                or (row.config['auth'] == 'bearer' and row.credential_state != 'current')
                or (row.config['auth'] == 'none' and row.credential_version is not None)):
            raise DeploymentCheckDenied('preview-binding-ineligible')
        if predecessor:
            policy = db.execute(text('''SELECT a.approval_id AS policy_id, a.endpoint_version AS imported_revision,
                a.networks FROM model_egress_approval a
                JOIN model_endpoint_revision r ON (r.endpoint_id,r.version)=(a.endpoint_id,a.endpoint_version)
                WHERE a.endpoint_id=:endpoint AND a.endpoint_version=:version AND a.trust='local'
                  AND a.forwarding='local-only' AND (a.base_url,a.trust,a.auth) =
                      (r.config->>'base_url', r.config->>'trust', r.config->>'auth')'''),
                {'endpoint': row.endpoint_id, 'version': row.endpoint_version}).one_or_none()
        else:
            policy = db.execute(text('''SELECT p.policy_id,p.imported_revision FROM model_connection_policy p
                JOIN model_egress_approval a ON (a.endpoint_id,a.endpoint_version)=(p.endpoint_id,p.imported_revision)
                WHERE p.endpoint_id=:endpoint AND p.trust='local' AND p.forwarding='local-only'
                  AND (p.policy_id,p.base_url,p.trust,p.auth,p.forwarding,p.networks) =
                      (a.approval_id,a.base_url,a.trust,a.auth,a.forwarding,a.networks)'''),
                {'endpoint': row.endpoint_id}).one_or_none()
        if policy is None or policy.imported_revision != row.endpoint_version:
            raise DeploymentCheckDenied('preview-approval-changed')
        original_version = row.binding_version
        if managed is not None and not before_conversion:
            original_version = db.scalar(text('''SELECT r1_dialect_from_version FROM model_binding_revision
                WHERE id=:binding AND version=:version'''), {'binding': binding, 'version': row.binding_version})
            if original_version != row.binding_version - 1:
                raise DeploymentCheckDenied('preview-binding-not-corrected')
        scope[role] = [row.endpoint_id, row.endpoint_version, row.model_id, row.model_version,
                       binding, original_version, row.provider_model_id, row.credential_version, policy.policy_id]
        pins[role] = row, managed
    if len({record[0] for record in scope.values()}) != 4 or len({record[0] for role, record in scope.items()
            if role.startswith('LiteLLM ')}) != 1:
        raise DeploymentCheckDenied('preview-endpoint-count-changed')
    observed = sha256(json.dumps([installation, scope], sort_keys=True, default=str).encode()).hexdigest()
    if fingerprint is not None and observed != fingerprint:
        raise DeploymentCheckDenied('preview-inventory-changed')
    return pins, observed


def check_predecessor(db, fingerprint=None):
    if db.scalar(text('SELECT version_num FROM alembic_version')) != 's045d_resource_capacity':
        raise DeploymentCheckDenied('unexpected-preview-revision')
    installation = db.scalar(text('SELECT id FROM identity_installation WHERE singleton'))
    return inspect(db, installation, fingerprint, before_conversion=True, predecessor=True)[1]


def correct_frozen_preview(db, fingerprint):
    # Hold the installation lock in the already migration-fenced transaction.
    installation = db.scalar(text('SELECT id FROM identity_installation WHERE singleton FOR UPDATE'))
    if installation is None:
        raise DeploymentCheckDenied('preview-installation-missing')
    pins, _ = inspect(db, installation, fingerprint, before_conversion=True)
    for row, dialect in pins.values():
        if dialect is None:
            continue
        adapter, revision, path = dialect
        values = dict(binding=row.binding_id, old=row.binding_version, adapter=adapter, revision=revision, path=path)
        inserted = db.execute(text('''INSERT INTO model_binding_revision
            (id,version,actor_id,endpoint_id,operation,adapter_id,adapter_version,path,settings,
             legacy_deployment_id,pool_id,r1_dialect_from_version)
            SELECT id,version+1,actor_id,endpoint_id,operation,:adapter,:revision,:path,settings,
                   legacy_deployment_id,pool_id,version
            FROM model_binding_revision WHERE id=:binding AND version=:old'''), values)
        changed = db.execute(text('''UPDATE model_binding SET version=version+1
            WHERE id=:binding AND version=:old'''), values)
        if inserted.rowcount != 1 or changed.rowcount != 1:
            raise DeploymentCheckDenied('preview-binding-changed')
    inspect(db, installation, fingerprint, before_conversion=False)
