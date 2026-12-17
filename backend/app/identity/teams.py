"""Team administration on the existing identity, roster and invitation authority."""

import unicodedata
import uuid

from sqlalchemy import text

from . import crypto
from .admin import AdminUsers, PAGE_SIZE
from .entry import AccountEntry
from .profile import BIDI_CONTROLS

ACTIONS = {"rename", "enable", "disable", "add", "remove"}
AUDIT_ACTIONS = "'team-create', 'team-rename', 'team-enable', 'team-disable', 'member-add', 'member-remove'"


class UnknownTeam(Exception):
    pass


class TeamChanged(Exception):
    pass


class IneligibleMember(Exception):
    pass


def safe_text(value, limit):
    if len(value) > limit or any(unicodedata.category(char) in {"Cc", "Cs", "Zl", "Zp"}
                                 or char in BIDI_CONTROLS for char in value):
        raise crypto.Invalid
    return unicodedata.normalize("NFC", value.strip())


def team_name(value):
    name = safe_text(value, 128)
    if not name or len(name) > 128:
        raise crypto.Invalid
    return name


def projection(row):
    return {"id": str(row.id), "name": row.name, "active": row.active, "version": str(row.version),
            "member_count": row.member_count}


TEAM_FIELDS = """
    SELECT t.id, t.name, t.active, t.version,
        (SELECT count(*) FROM identity_membership m WHERE m.team_id = t.id) AS member_count
    FROM identity_team t
"""


class AdminTeams:
    def __init__(self, entry: AccountEntry):
        self.entry = entry
        self.identity = entry.identity

    async def list_teams(self, connection, _install, actor, *, search, after_name, after_id, csrf):
        AdminUsers.require_admin(actor)
        self.identity.synchronize(actor, csrf)
        rows = (await connection.execute(text(TEAM_FIELDS + """
            WHERE (:search = '' OR strpos(lower(t.name), lower(:search)) > 0)
              AND (CAST(:after_id AS uuid) IS NULL OR (t.name, t.id) > (:after_name, :after_id))
            ORDER BY t.name, t.id LIMIT :limit
        """), {"search": search, "after_name": after_name, "after_id": after_id, "limit": PAGE_SIZE + 1})).all()
        last = rows[PAGE_SIZE-1] if len(rows) > PAGE_SIZE else None
        return {"teams": [projection(row) for row in rows[:PAGE_SIZE]],
                "next": {"name": last.name, "id": str(last.id)} if last else None}

    async def detail(self, connection, install, actor, *, team):
        AdminUsers.require_admin(actor)
        row = (await connection.execute(text(TEAM_FIELDS + " WHERE t.id = :team"), {"team": team})).one_or_none()
        if row is None:
            raise UnknownTeam
        audit = (await connection.execute(text(f"""
            SELECT h.id, h.action, h.occurred_at, a.login AS actor, member.login AS member
            FROM identity_audit h JOIN identity_account a ON a.id = h.actor_id
            LEFT JOIN identity_account member ON member.id = h.target_id
            WHERE h.installation_id = :installation AND h.team_id = :team AND h.action IN ({AUDIT_ACTIONS})
            ORDER BY h.id DESC LIMIT :limit
        """), {"installation": install.id, "team": team, "limit": PAGE_SIZE})).all()
        return {"team": projection(row), "audit": [
            {"id": str(item.id), "action": item.action, "actor": item.actor, "member": item.member,
             "at": item.occurred_at.isoformat()} for item in audit
        ]}

    async def people(self, connection, _install, actor, *, team, search, after, candidates, csrf):
        AdminUsers.require_admin(actor)
        self.identity.synchronize(actor, csrf)
        active = await connection.scalar(text("SELECT active FROM identity_team WHERE id = :team"), {"team": team})
        if active is None:
            raise UnknownTeam
        if candidates and not active:
            raise TeamChanged
        # No contact details, credentials or other team relationships are needed in this workspace.
        scope = ("a.active AND NOT EXISTS (SELECT 1 FROM identity_membership m WHERE m.team_id = :team AND m.account_id = a.id)"
                 if candidates else
                 "EXISTS (SELECT 1 FROM identity_membership m WHERE m.team_id = :team AND m.account_id = a.id)")
        rows = (await connection.execute(text(f"""
            SELECT a.id, a.login, a.active, COALESCE(p.display_name, '') AS display_name
            FROM identity_account a LEFT JOIN identity_profile p ON p.account_id = a.id
            WHERE {scope} AND a.login > :after AND (:search = '' OR strpos(a.login, lower(:search)) > 0
                OR strpos(lower(p.display_name), lower(:search)) > 0)
            ORDER BY a.login LIMIT :limit
        """), {"team": team, "search": search, "after": after, "limit": PAGE_SIZE + 1})).all()
        return {"people": [{"id": str(row.id), "login": row.login, "active": row.active, "display_name": row.display_name}
                           for row in rows[:PAGE_SIZE]],
                "next": rows[PAGE_SIZE-1].login if len(rows) > PAGE_SIZE else None}

    async def create(self, key, csrf, name):
        identity = self.identity
        team = uuid.uuid4()
        async with identity.db() as connection:
            install = await identity.installation(connection, lock=True, initialized=True)
            actor, _ = await self.entry.admin(connection, key, csrf, fresh=True)
            async with identity.finish_before(connection, *self.entry.session_deadlines(actor, fresh=True)):
                await connection.execute(text("INSERT INTO identity_team (id, name) VALUES (:team, :name)"),
                                         {"team": team, "name": name})
                await identity.audit(connection, install.id, "team-create", "account", "admin-request", actor=actor.id, team=team)
        return team

    async def command(self, key, csrf, team, command, version, *, name=None, member=None):
        identity = self.identity
        async with identity.db() as connection:
            install = await identity.installation(connection, lock=True, initialized=True)
            presenter = await identity.session_actor(connection, key)
            await identity.lock_accounts(connection, presenter, *(() if member is None else (member,)))
            current = (await connection.execute(text("""
                SELECT name, active, version FROM identity_team WHERE id = :team FOR UPDATE
            """), {"team": team})).one_or_none()
            # Authorize before exposing any target state. Account/team locks precede the session/clock.
            actor, _ = await self.entry.admin(connection, key, csrf, fresh=True)
            if current is None:
                raise UnknownTeam
            if str(current.version) != version:
                raise TeamChanged
            params = {"team": team, "member": member}
            async with identity.finish_before(connection, *self.entry.session_deadlines(actor, fresh=True)):
                if command in {"add", "remove"}:
                    if command == "add":
                        if not current.active:
                            raise TeamChanged
                        active = await connection.scalar(text("SELECT active FROM identity_account WHERE id = :member"), params)
                        if active is not True:
                            raise IneligibleMember
                        changed = await connection.scalar(text("""
                            INSERT INTO identity_membership(team_id, account_id) VALUES (:team, :member)
                            ON CONFLICT DO NOTHING RETURNING account_id
                        """), params)
                    else:
                        changed = await connection.scalar(text("""
                            DELETE FROM identity_membership WHERE team_id = :team AND account_id = :member RETURNING account_id
                        """), params)
                    if changed is None:
                        raise TeamChanged
                    action = "member-" + command
                else:
                    next_name = name if command == "rename" else current.name
                    next_active = current.active if command == "rename" else command == "enable"
                    if (next_name, next_active) == (current.name, current.active):
                        raise TeamChanged
                    # The accepted team-disable trigger closes any open assigned proof in this same commit.
                    await connection.execute(text("""
                        UPDATE identity_team SET name = :name, active = :active, version = version + 1 WHERE id = :team
                    """), {**params, "name": next_name, "active": next_active})
                    action = "team-" + command
                await identity.audit(connection, install.id, action, "account", "admin-request",
                                     actor=actor.id, target=member, team=team)
