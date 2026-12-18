"""Installation-local model registry: capacity pool configuration only."""

import unicodedata
import uuid
from dataclasses import asdict, dataclass

from sqlalchemy import text

from ..identity import crypto
from ..identity.admin import AdminUsers
from ..identity.entry import AccountEntry
from ..identity.profile import BIDI_CONTROLS

CAP_MAX = 2_147_483_647  # PostgreSQL integer; a representational bound, not a throughput estimate.
VERSION_MAX = 2**63 - 1
PAGE_SIZE = 20
FIELDS = "id, name, description, concurrency_cap, enabled, version"


class PoolChanged(Exception):
    pass


class PoolMissing(Exception):
    pass


def pool_text(value, limit, *, required=False):
    if (not isinstance(value, str) or len(value) > limit or any(
            unicodedata.category(char) in {"Cc", "Cs", "Zl", "Zp"} or char in BIDI_CONTROLS for char in value)):
        raise crypto.Invalid
    value = unicodedata.normalize("NFC", value.strip())
    if len(value) > limit or (required and not value):
        raise crypto.Invalid
    return value


@dataclass(frozen=True)
class PoolValues:
    name: str
    description: str
    concurrency_cap: int
    enabled: bool

    @classmethod
    def parse(cls, values):
        cap, enabled = values["concurrency_cap"], values["enabled"]
        if type(cap) is not int or not 1 <= cap <= CAP_MAX or type(enabled) is not bool:
            raise crypto.Invalid
        return cls(pool_text(values["name"], 128, required=True), pool_text(values["description"], 512), cap, enabled)


def projection(row):
    return {**row._mapping, "id": str(row.id), "version": str(row.version)}


class ModelRegistry:
    def __init__(self, entry: AccountEntry):
        self.entry = entry
        self.identity = entry.identity

    async def list_pools(self, connection, _install, actor, *, after, csrf):
        AdminUsers.require_admin(actor)
        self.identity.synchronize(actor, csrf)
        rows = (await connection.execute(text(f"""
            SELECT page.*, (SELECT count(*) FROM model_endpoint e JOIN model_endpoint_revision r
                             ON (r.endpoint_id,r.version)=(e.id,e.version)
                             WHERE r.pool_id=page.id) AS endpoint_count
            FROM (SELECT {FIELDS} FROM model_capacity_pool
                  WHERE CAST(:id AS uuid) IS NULL OR (name, id) > (:name, :id)
                  ORDER BY name, id LIMIT :limit) AS page
            ORDER BY page.name, page.id
        """), {"id": after[1], "name": after[0], "limit": PAGE_SIZE + 1})).all()
        last = rows[PAGE_SIZE-1] if len(rows) > PAGE_SIZE else None
        return {"pools": [projection(row) for row in rows[:PAGE_SIZE]],
                "next": {"name": last.name, "id": str(last.id)} if last else None}

    async def save_pool(self, key, csrf, values, *, pool=None, expected=None):
        identity = self.identity
        async with identity.db() as connection:
            await identity.installation(connection, lock=True, initialized=True)
            actor, _ = await self.entry.admin(connection, key, csrf, fresh=True)
            desired = PoolValues.parse(values)
            params = {**asdict(desired), "id": pool or uuid.uuid4(), "actor": actor.id, "expected": expected}
            async with identity.finish_before(connection, *self.entry.session_deadlines(actor, fresh=True)):
                if pool is None:
                    version = await connection.scalar(text("""
                        INSERT INTO model_capacity_pool (id, name, description, concurrency_cap, enabled, version)
                        VALUES (:id, :name, :description, :concurrency_cap, :enabled, 1) RETURNING version
                    """), params)
                else:
                    version = await connection.scalar(text("""
                        UPDATE model_capacity_pool SET name = :name, description = :description,
                            concurrency_cap = :concurrency_cap, enabled = :enabled, version = version + 1
                        WHERE id = :id AND version = :expected RETURNING version
                    """), params)
                    if version is None:
                        if not await connection.scalar(text("SELECT EXISTS (SELECT 1 FROM model_capacity_pool WHERE id = :id)"), params):
                            raise PoolMissing
                        raise PoolChanged
                await connection.execute(text("""
                    INSERT INTO model_capacity_pool_audit
                        (pool_id, version, actor_id, name, description, concurrency_cap, enabled)
                    VALUES (:id, :version, :actor, :name, :description, :concurrency_cap, :enabled)
                """), {**params, "version": version})
        return params["id"]
