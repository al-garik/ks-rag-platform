"""Read an operator-staged preview test list. No session creation or send authority."""

import json
import os
import stat
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, ValidationError
from sqlalchemy import text

from ..identity.admin import AdminUsers
from ..model_adapters.operations import ContractValue, Operation
from .gateway import GatewayDenied, Probe, _check_probe, _inspector_probe, _Refusal
from .local_recovery import RecoveryUnavailable, _checked
from .resolution import ResolutionRejected, RevisionRef

_FILE = 'live-check-plan.json'
_SIZE = 16384


class Check(ContractValue):
    action_id: UUID
    endpoint: RevisionRef
    binding: RevisionRef | None = None
    model: RevisionRef | None = None
    operation: Operation | None = None
    probe: Literal['discover', 'tei-info', 'embedding-shape', 'vision', 'tool-call', 'tool-result'] | None = None


class Plan(ContractValue):
    steps: Annotated[tuple[Check, ...], Field(min_length=1, max_length=12)]


def load(recovery):
    if recovery is None:
        return None
    try:
        with recovery._directory() as directory:
            fd = os.open(_FILE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            with os.fdopen(fd, 'rb') as file:
                _checked(fd, stat.S_IFREG, 0o600)
                data = file.read(_SIZE + 1)
        if len(data) > _SIZE:
            return None
        plan = Plan.model_validate_json(data)
        if any(step.action_id.version != 4 for step in plan.steps) or len({s.action_id for s in plan.steps}) != len(plan.steps):
            return None
        return plan
    except (OSError, RecoveryUnavailable, ValidationError):
        return None


async def inspect_plan(db, _install, actor, *, gateway, session):
    AdminUsers.require_admin(actor)
    gateway._identity.synchronize(actor, session.csrf)
    plan = load(gateway._local_recovery)
    if plan is None:
        return {'steps': []}
    result = []
    for step in plan.steps:
        row = (await db.execute(text("""SELECT r.config->>'name' AS name, mr.name AS model_name, o.id AS consumed,
            COALESCE(o.actor_id=:actor, false) AS own
            FROM model_endpoint e JOIN model_endpoint_revision r ON (r.endpoint_id,r.version)=(e.id,e.version)
            JOIN model_egress_approval a ON (a.endpoint_id,a.endpoint_version)=(e.id,e.version)
            LEFT JOIN model_binding b ON b.id=:binding AND b.version=:binding_version
            LEFT JOIN model_binding_revision br ON br.id=b.id AND br.version=b.version AND br.endpoint_id=e.id
            LEFT JOIN model_registration m ON m.id=b.model_id AND m.id=:model AND m.version=:model_version
            LEFT JOIN model_registration_revision mr ON (mr.id,mr.version)=(m.id,m.version)
            LEFT JOIN model_gateway_operation o ON o.id=:action
            WHERE e.id=:endpoint AND e.version=:version AND NOT e.trust_revoked AND NOT e.quarantined
              AND a.trust='local' AND a.forwarding='local-only' AND a.local_recovery_required
              AND (CAST(:binding AS uuid) IS NULL OR (br.operation=:operation AND m.id IS NOT NULL))
              AND (o.id IS NULL OR (o.actor_id=:actor AND o.completed_at IS NOT NULL
                   AND o.probe=:probe AND o.pin#>>'{endpoint,id}'=e.id::text AND o.pin#>>'{endpoint,version}'=e.version::text
                   AND (CASE WHEN CAST(:binding AS uuid) IS NULL THEN o.pin->'binding' IS NULL
                        ELSE o.pin#>>'{binding,id}'=b.id::text AND o.pin#>>'{binding,version}'=b.version::text
                         AND o.pin#>>'{model,id}'=m.id::text AND o.pin#>>'{model,version}'=m.version::text END)))"""),
            dict(actor=actor.id, binding=step.binding.id if step.binding else None,
                 binding_version=step.binding.version if step.binding else None, model=step.model.id if step.model else None,
                 model_version=step.model.version if step.model else None, action=step.action_id, endpoint=step.endpoint.id,
                 version=step.endpoint.version, operation=step.operation, probe=step.probe or ('basic' if step.binding else 'model-list')))).one_or_none()
        if row is None:
            return {'steps': []}  # stale scope: never silently shorten a plan
        try:
            probe = _inspector_probe(step.binding, Probe(step.probe) if step.probe else None)
            if any(value is None for value in (step.binding, step.model, step.operation)) and any(
                value is not None for value in (step.binding, step.model, step.operation)
            ):
                return {'steps': []}
            pin = await gateway._resolve_choice(db, session, step.endpoint, step.binding, step.model, step.operation, probe)
            _check_probe(pin, probe)
            await gateway._policy(db, pin)
        except (ResolutionRejected, GatewayDenied, _Refusal):
            return {'steps': []}
        selection = dict(endpoint_id=str(step.endpoint.id), endpoint_version=str(step.endpoint.version))
        if step.binding and step.model and step.operation:
            selection.update(binding_id=str(step.binding.id), binding_version=str(step.binding.version), model_id=str(step.model.id),
                             model_version=str(step.model.version), operation=step.operation.value)
        elif any(value is not None for value in (step.binding, step.model, step.operation)):
            return {'steps': []}
        result.append(dict(id=str(step.action_id), selection=selection, probe=step.probe,
                           target=row.name if not row.model_name else f'{row.name} · {row.model_name}',
                           used=row.consumed is not None, own=row.own))
    return {'steps': result}
