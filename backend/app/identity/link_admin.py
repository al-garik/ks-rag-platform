"""Bounded admin projections over entry proofs. No digest is selected."""

from sqlalchemy import text

from . import crypto
from .admin import AdminUsers
from .service import Denied

PAGE_SIZE = 20
STATE = """CASE p.closed_as WHEN 'redeemed' THEN 'accepted' WHEN 'revoked' THEN 'revoked'
              ELSE CASE WHEN p.expires_at <= c.observed_at THEN 'expired' ELSE 'pending' END END"""
VISIBLE = "p.purpose = :purpose AND p.issuer_id IS NOT NULL"


def record(row):
    return {"id": str(row.id), "state": row.state, "role": row.assigned_role, "team": row.team, "team_id": str(row.team_id) if row.team_id else None,
            "login": row.login, "issuer": row.issuer, "issued_at": row.issued_at.isoformat(),
            "expires_at": row.expires_at.isoformat()}


RECORDS = f"""
    SELECT p.id, p.assigned_role, p.team_id, t.name AS team, COALESCE(p.bound_login, target.login) AS login,
        issuer.login AS issuer, p.issued_at, p.expires_at, {STATE} AS state
    FROM identity_entry_proof p CROSS JOIN identity_clock c
    JOIN identity_account issuer ON issuer.id = p.issuer_id
    LEFT JOIN identity_account target ON target.id = p.target_id
    LEFT JOIN identity_team t ON t.id = p.team_id
"""


async def reconciliation(entry, connection, _install, actor, *, purpose, proof_id, csrf):
    AdminUsers.require_admin(actor)
    entry.identity.synchronize(actor, csrf)
    row = (await connection.execute(text(RECORDS + f"""
        WHERE {VISIBLE} AND p.id = :id AND p.issuer_id = :actor
    """), {"purpose": purpose, "id": proof_id, "actor": actor.id})).one_or_none()
    return {"link": record(row) if row is not None else None}


async def page(entry, connection, _install, actor, *, purpose, state, after, csrf):
    AdminUsers.require_admin(actor)
    entry.identity.synchronize(actor, csrf)
    rows = (await connection.execute(text(RECORDS + f"""
        WHERE {VISIBLE} AND (:state = '' OR ({STATE}) = :state)
          AND (CAST(:after AS uuid) IS NULL OR (p.issued_at, p.id) < (
              SELECT issued_at, id FROM identity_entry_proof WHERE id = :after
          ))
        ORDER BY p.issued_at DESC, p.id DESC LIMIT :limit
    """), {"purpose": purpose, "state": state, "after": after, "limit": PAGE_SIZE + 1})).all()
    return {"links": [record(row) for row in rows[:PAGE_SIZE]],
            "next": str(rows[PAGE_SIZE - 1].id) if len(rows) > PAGE_SIZE else None}


async def recovery_targets(entry, connection, _install, actor, *, spec, csrf):
    AdminUsers.require_admin(actor)
    entry.identity.synchronize(actor, csrf)
    rows = (await connection.execute(text("""
        SELECT a.id, a.login, p.display_name, c.phc
        FROM identity_account a JOIN identity_credential c ON c.account_id = a.id
        LEFT JOIN identity_profile p ON p.account_id = a.id
        WHERE a.active AND a.platform_role = 'user' AND a.login > :after
          AND (:search = '' OR strpos(a.login, lower(:search)) > 0 OR strpos(lower(p.display_name), lower(:search)) > 0)
        ORDER BY a.login LIMIT :limit
    """), {"search": spec["search"], "after": spec["after"], "limit": PAGE_SIZE + 1})).all()
    return {"targets": [{"id": str(row.id), "login": row.login, "display_name": row.display_name or ""}
                        for row in rows[:PAGE_SIZE] if crypto.approved_phc(row.phc)],
            "next": rows[PAGE_SIZE - 1].login if len(rows) > PAGE_SIZE else None}


async def history(entry, connection, install, actor, *, purpose, proof_id, csrf):
    AdminUsers.require_admin(actor)
    entry.identity.synchronize(actor, csrf)
    params = {"purpose": purpose, "id": proof_id, "installation": install.id}
    if not await connection.scalar(text(f"SELECT EXISTS (SELECT 1 FROM identity_entry_proof p WHERE {VISIBLE} AND p.id = :id)"), params):
        raise Denied
    rows = (await connection.execute(text("""
        SELECT h.action, h.outcome, h.occurred_at, issuer.login AS actor, target.login AS target,
            h.assigned_role, h.bound_login, h.team_id, t.name AS team
        FROM identity_audit h LEFT JOIN identity_account issuer ON issuer.id = h.actor_id
        LEFT JOIN identity_account target ON target.id = h.target_id
        LEFT JOIN identity_team t ON t.id = h.team_id
        WHERE h.installation_id = :installation AND h.proof_id = :id
        ORDER BY h.id DESC LIMIT 20
    """), params)).all()
    return {"events": [{"action": row.action, "outcome": row.outcome, "actor": row.actor, "target": row.target,
                        "role": row.assigned_role, "login": row.bound_login, "team": row.team, "team_id": str(row.team_id) if row.team_id else None,
                        "at": row.occurred_at.isoformat()} for row in rows]}


async def receipt(entry, connection, install, actor, *, purpose, issued, csrf, fresh):
    AdminUsers.require_admin(actor)
    entry.identity.synchronize(actor, csrf)
    entry.require_initialized(install)
    # The caller holds the installation fence through delivery. A later
    # revoke, redemption, issuer/target change or replacement cannot overtake it.
    available = await connection.scalar(text("""
        SELECT EXISTS (SELECT 1 FROM identity_entry_proof p CROSS JOIN identity_clock c
            WHERE p.id = :id AND p.purpose = :purpose AND p.issuer_id = :issuer
              AND p.closed_as IS NULL AND p.expires_at > c.observed_at
              AND (NOT :fresh OR :fresh_until > c.observed_at))
    """), {"id": issued.id, "purpose": purpose, "issuer": actor.id,
           "fresh": fresh, "fresh_until": actor.fresh_until})
    if not available:
        raise crypto.Unavailable
    return {"id": str(issued.id), "expires_at": issued.expires_at.isoformat(), "proof": issued.proof}
