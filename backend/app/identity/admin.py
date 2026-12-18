"""S03.1 administration over the existing installation and session authority."""

import unicodedata

from sqlalchemy import text

from . import crypto
from .entry import AccountEntry
from .profile import BIDI_CONTROLS, Profile
from .service import Denied

PAGE_SIZE = 20
COMMANDS = {"make-admin", "make-user", "disable", "enable", "revoke-sessions"}


class UnknownAccount(Exception):
    pass


class AccountChanged(Exception):
    pass


class LastAdministrator(Exception):
    pass


ACCOUNT_FIELDS = """
    SELECT a.id, a.login, a.platform_role, a.active, a.auth_epoch,
        p.display_name, p.contact_email, p.avatar_icon, p.avatar_color
    FROM identity_account a LEFT JOIN identity_profile p ON p.account_id = a.id
"""


def projection(row, *, detail=False):
    profile = Profile.from_row(row)
    result = {"id": str(row.id), "login": row.login, "role": row.platform_role, "active": row.active,
              "profile": {"display_name": profile.display_name, "avatar_icon": profile.avatar_icon,
                          "avatar_color": profile.avatar_color}}
    if detail:
        result["profile"]["contact_email"] = profile.contact_email
        result["version"] = str(row.auth_epoch)
    return result


def search_spec(values):
    query = values["search"]
    if (len(query) > 254 or any(unicodedata.category(char) in {"Cc", "Cs", "Zl", "Zp"}
                                or char in BIDI_CONTROLS for char in query)):
        raise crypto.Invalid
    role, state, after = values["role"], values["state"], values["after"]
    if role not in {"", "user", "admin"} or state not in {"", "active", "disabled"}:
        raise crypto.Invalid
    if after and crypto.canonical_login(after) != after:
        raise crypto.Invalid
    return {"search": unicodedata.normalize("NFC", query.strip()), "after": after,
            "role": role, "state": None if not state else state == "active"}


class AdminUsers:
    def __init__(self, entry: AccountEntry):
        self.entry = entry
        self.identity = entry.identity

    @staticmethod
    def require_admin(actor):
        if actor.platform_role != "admin":
            raise Denied

    async def list_users(self, connection, _install, actor, *, spec, csrf):
        self.require_admin(actor)
        self.identity.synchronize(actor, csrf)
        # strpos treats the search term literally (including %, _ and backslash).
        rows = (await connection.execute(text(ACCOUNT_FIELDS + """
            WHERE a.login > :after AND (:role = '' OR a.platform_role = :role)
              AND (CAST(:state AS boolean) IS NULL OR a.active = :state)
              AND (:search = '' OR strpos(a.login, lower(:search)) > 0
                   OR strpos(lower(p.display_name), lower(:search)) > 0
                   OR strpos(lower(p.contact_email), lower(:search)) > 0)
            ORDER BY a.login LIMIT :limit
        """), {**spec, "limit": PAGE_SIZE + 1})).all()
        return {"users": [projection(row) for row in rows[:PAGE_SIZE]],
                "next": rows[PAGE_SIZE-1].login if len(rows) > PAGE_SIZE else None}

    async def detail(self, connection, install, actor, *, target):
        self.require_admin(actor)
        row = (await connection.execute(text(ACCOUNT_FIELDS + " WHERE a.id = :target"), {"target": target})).one_or_none()
        if row is None:
            raise UnknownAccount
        # Only S03.1 account-management audit is exposed here, never proofs or session identifiers.
        audit = (await connection.execute(text("""
            SELECT h.action, h.assigned_role, h.occurred_at, a.login
            FROM identity_audit h JOIN identity_account a ON a.id = h.actor_id
            WHERE h.installation_id = :installation AND h.target_id = :target
                AND h.action IN ('role-change', 'account-disable', 'account-enable', 'sessions-revoke')
            ORDER BY h.id DESC LIMIT :limit
        """), {"installation": install.id, "target": target, "limit": PAGE_SIZE})).all()
        memberships = (await connection.execute(text("""
            SELECT t.id, t.name, t.active FROM identity_team t
            JOIN identity_membership m ON m.team_id = t.id
            WHERE m.account_id = :target ORDER BY t.name, t.id
        """), {"target": target})).all()
        return {"user": projection(row, detail=True),
                "teams": [{"id": str(team.id), "name": team.name, "active": team.active} for team in memberships],
                "audit": [
            {"action": item.action, "role": item.assigned_role, "actor": item.login, "at": item.occurred_at.isoformat()}
            for item in audit
        ]}

    async def command(self, key, csrf, target, command, version):
        if command not in COMMANDS:
            raise crypto.Invalid
        identity = self.identity
        async with identity.db() as connection:
            install = await identity.installation(connection, lock=True, initialized=True)
            await identity.lock_accounts(connection, await identity.session_actor(connection, key), target)
            actor, _ = await self.entry.admin(connection, key, csrf, fresh=True)
            account = await identity.credential(connection, actor=target)
            if account is None:
                raise UnknownAccount
            if str(account.auth_epoch) != version:
                raise AccountChanged
            role = None
            async with identity.finish_before(connection, *self.entry.session_deadlines(actor, fresh=True)):
                if command == "revoke-sessions":
                    # Nothing about eligibility, proofs or durable authority changes here.
                    await connection.execute(text("DELETE FROM identity_session WHERE account_id = :id"), {"id": target})
                    action = "sessions-revoke"
                else:
                    next_role = {"make-admin": "admin", "make-user": "user"}.get(command, account.platform_role)
                    next_active = (command == "enable") if command in {"enable", "disable"} else account.active
                    if (next_role, next_active) == (account.platform_role, account.active):
                        raise AccountChanged
                    # Role/state and credential transitions share the installation fence. Other
                    # accounts' eligibility is stable until we commit/roll back; use the same
                    # credential admissibility check as local zero-eligible-admin repair.
                    if not (next_active and next_role == "admin" and crypto.approved_phc(account.phc)) and not any(
                        row.id != target and crypto.approved_phc(row.phc) for row in await self.entry.active_admins(connection)
                    ):
                        raise LastAdministrator
                    await connection.execute(text("""
                        UPDATE identity_account SET platform_role = :role, active = :active WHERE id = :id
                    """), {"id": target, "role": next_role, "active": next_active})
                    if command in {"enable", "disable"}:
                        action = "account-" + command
                    else:
                        action, role = "role-change", next_role
                await identity.audit(connection, install.id, action, "account", "admin-request",
                                     actor=actor.id, target=target, role=role)
