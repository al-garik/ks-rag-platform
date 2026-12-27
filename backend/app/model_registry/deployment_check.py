"""Ordinary managed pin resolution for the exact authorized preview scope."""

from dataclasses import dataclass
from uuid import UUID

from . import resolution
from .r1_frozen_inventory import DeploymentCheckDenied, inspect


@dataclass(frozen=True, slots=True)
class FrozenPreview:
    installation: UUID
    fingerprint: str

    async def pins(self, db, installation):
        if installation != self.installation:
            raise DeploymentCheckDenied('preview-installation-changed')
        rows, _ = await db.run_sync(inspect, installation, self.fingerprint, before_conversion=False)
        pins = {}
        for role, (frozen, _) in rows.items():
            row = (await db.execute(resolution._CURRENT, {'binding_id': frozen.binding_id})).one_or_none()
            choice = resolution.SavedRevisions(frozen.binding_version,
                resolution._revision(frozen.model_id, frozen.model_version),
                resolution._revision(frozen.endpoint_id, frozen.endpoint_version))
            operation = resolution.Operation(frozen.operation)
            pins[role] = resolution._pin(row, operation, None, choice,
                inspect_embedding=operation in resolution.EMBEDDINGS)
        return pins
