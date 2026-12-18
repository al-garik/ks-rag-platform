"""One-time account entry using the existing identity transaction and KDF authority.

New multi-actor writes hold the persisted installation fence, then account rows
(in ID order), team, and proof/session rows, with the clock sampled after waits.
S03 account status/role and team eligibility commands must take the same fence.
"""

import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import text

from . import crypto, pressure
from .service import Denied, ExpiredFreshness, ExpiredProof, ExpiredSession, Identity, Throttled

class AlreadyIssued(Exception):
    """The retained issuance ID has already committed; never replay its bearer."""


RECOVERY_REASONS = ("credential-lost", "credential-compromised")


@dataclass(frozen=True)
class EntryProof:
    id: uuid.UUID
    expires_at: datetime
    proof: str = field(repr=False)


def eligible(account, role):
    return (account is not None and account.active and account.platform_role == role
            and crypto.approved_phc(account.phc))


class AccountEntry:
    def __init__(self, identity: Identity):
        self.identity = identity

    @staticmethod
    async def lock_team(connection, team_id):
        if team_id is not None and await connection.scalar(text(
            "SELECT active FROM identity_team WHERE id = :id FOR UPDATE"
        ), {"id": team_id}) is not True:
            raise Denied

    @staticmethod
    def require_initialized(install):
        if install.initialized_at is None or install.runtime_fence is None:
            raise Denied

    async def precheck(self, purpose, source, submitted):
        # Unknown, closed and expired digests do not receive a native permit
        # or consume a genuine proof's budget. Check known deadlines against
        # the persisted clock; never disclose username or proof status.
        async with self.identity.db() as connection:
            install = await self.identity.installation(connection)
            self.require_initialized(install)
            proof = await self.proof(connection, purpose, digest=submitted) if submitted is not None else None
            if proof is not None and proof.closed_as is None and proof.expires_at > (await self.identity.tick(connection)).now:
                return
            retry = await pressure.reserve(connection, "invalid-proof", install.pressure_key, source, "!")
        if retry:
            raise Throttled(retry)
        raise Denied

    async def admit(self, lane, source, login):
        async with self.identity.db() as connection:
            install = await self.identity.installation(connection)
            self.require_initialized(install)
            retry = await pressure.reserve(connection, lane, install.pressure_key, source, login)
        if retry:
            raise Throttled(retry)

    async def admin(self, connection, key, csrf, *, fresh):
        row, tick = await self.identity.current(connection, key)
        self.identity.synchronize(row, csrf)
        if row.platform_role != "admin":
            raise Denied
        if fresh and row.fresh_until <= tick.now:
            raise ExpiredFreshness
        return row, tick.now

    @staticmethod
    def session_deadlines(row, *, fresh):
        deadlines = [(min(row.absolute_until, row.idle_until), ExpiredSession)]
        if fresh:
            deadlines.append((row.fresh_until, ExpiredFreshness))
        return deadlines

    @staticmethod
    async def mint(connection, purpose, now, lifetime, *, issuer=None, target=None, role=None, team=None, bound_login=None, proof_id=None):
        proof_id = proof_id or uuid.uuid4()
        expiry = now + timedelta(seconds=lifetime)
        for _ in range(3):
            raw = crypto.new_token()
            inserted = await connection.scalar(text("""
                INSERT INTO identity_entry_proof(id, purpose, digest, issuer_id, target_id, assigned_role,
                                                 team_id, bound_login, issued_at, expires_at)
                VALUES (:id, :purpose, :digest, :issuer, :target, :role, :team, :login, :now, :expiry)
                ON CONFLICT(digest) DO NOTHING RETURNING id
            """), dict(id=proof_id, purpose=purpose, digest=crypto.digest(raw, purpose), issuer=issuer,
                       target=target, role=role, team=team, login=bound_login, now=now, expiry=expiry))
            if inserted is not None:
                return EntryProof(proof_id, expiry, raw)
        raise crypto.Unavailable

    async def issue_invitation(self, key, csrf, *, role, team=None, bound_login=None, lifetime=None, proof_id=None):
        if role not in {"admin", "user"}:
            raise Denied
        bound = crypto.canonical_login(bound_login) if bound_login is not None else None
        privileged = role == "admin"
        ceiling = 3600 if privileged else 604800
        lifetime = lifetime if lifetime is not None else (3600 if privileged else 86400)
        if type(lifetime) is not int or not 900 <= lifetime <= ceiling or (privileged and bound is None):
            raise Denied
        identity = self.identity
        async with identity.db() as connection:
            install = await identity.installation(connection, lock=True, initialized=True)
            await identity.lock_accounts(connection, await identity.session_actor(connection, key))
            await self.lock_team(connection, team)
            issuer, now = await self.admin(connection, key, csrf, fresh=privileged)
            await self.require_new_id(connection, proof_id)
            async with identity.finish_before(connection, *self.session_deadlines(issuer, fresh=privileged)):
                retry = await pressure.reserve(connection, "issue", install.pressure_key, "account", str(issuer.id))
                if not retry:
                    issued = await self.mint(connection, "invite", now, lifetime, issuer=issuer.id, role=role,
                                             team=team, bound_login=bound, proof_id=proof_id)
                    await identity.audit(connection, install.id, "invite-issue", "account", "invite-request", actor=issuer.id,
                                         proof_id=issued.id, role=role, team=team, bound_login=bound)
        if retry:
            raise Throttled(retry)
        return issued

    async def revoke_invitation(self, key, csrf, proof_id):
        await self.revoke(key, csrf, "invite", proof_id)

    async def revoke_recovery(self, key, csrf, proof_id):
        await self.revoke(key, csrf, "recovery", proof_id)

    async def revoke(self, key, csrf, purpose, proof_id):
        identity = self.identity
        async with identity.db() as connection:
            install = await identity.installation(connection, lock=True, initialized=True)
            actor = await identity.session_actor(connection, key)
            proof = await self.proof(connection, purpose, proof_id=proof_id)
            target = proof.target_id if proof else None
            await identity.lock_accounts(connection, *(item for item in (actor, target) if item is not None))
            proof = await self.proof(connection, purpose, proof_id=proof_id, lock=True)
            issuer, now = await self.admin(connection, key, csrf, fresh=purpose == "recovery")
            if proof is None or proof.closed_as is not None:
                raise Denied
            if purpose == "recovery" and (proof.issuer_id is None or not eligible(
                await identity.credential(connection, actor=target), "user"
            )):
                raise Denied
            if proof.expires_at <= now:
                raise ExpiredProof
            async with identity.finish_before(connection, (proof.expires_at, ExpiredProof),
                                              *self.session_deadlines(issuer, fresh=purpose == "recovery")):
                await self.close(connection, proof.id, "revoked")
                await identity.audit(connection, install.id, purpose + "-revoke", "account", "revoke-proof",
                                     actor=issuer.id, target=target, proof_id=proof.id)

    @staticmethod
    async def require_new_id(connection, proof_id):
        # Under the shared issuance fence; operator issuance also holds it.
        if proof_id is not None and await connection.scalar(text(
            """SELECT EXISTS (SELECT 1 FROM identity_entry_proof WHERE id = :id)
                    OR EXISTS (SELECT 1 FROM identity_audit WHERE proof_id = :id)"""
        ), {"id": proof_id}):
            raise AlreadyIssued

    async def issue_recovery(self, key, csrf, target, *, proof_id=None):
        identity = self.identity
        async with identity.db() as connection:
            install = await identity.installation(connection, lock=True, initialized=True)
            await identity.lock_accounts(connection, await identity.session_actor(connection, key), target)
            issuer, now = await self.admin(connection, key, csrf, fresh=True)
            if not eligible(await identity.credential(connection, actor=target), "user"):
                raise Denied
            await self.require_new_id(connection, proof_id)
            async with identity.finish_before(connection, *self.session_deadlines(issuer, fresh=True)):
                retry = await pressure.reserve(connection, "issue", install.pressure_key, "account", str(issuer.id))
                if not retry:
                    issued = await self.new_recovery(connection, install.id, target, now, issuer=issuer.id, proof_id=proof_id)
        if retry:
            raise Throttled(retry)
        return issued

    async def operator_recovery(self, installation, operation, target, reason):
        self.check_operation(operation, reason, RECOVERY_REASONS)
        identity = self.identity
        async with identity.db() as connection:
            install = await self.operator_target(connection, installation)
            if await self.receipt(connection, operation, "recovery-issue", reason, target=target):
                return None
            await identity.lock_accounts(connection, target)
            if not eligible(await identity.credential(connection, actor=target), "admin"):
                raise Denied
            now = (await identity.tick(connection)).now
            retry = await pressure.reserve(connection, "issue", install.pressure_key, "operator", str(os.getuid()))
            if not retry:
                issued = await self.new_recovery(connection, install.id, target, now, operation=operation, reason=reason)
                await self.record_operator(connection, install.id, operation, "recovery-issue", target, reason)
        if retry:
            raise Throttled(retry)
        return issued

    async def new_recovery(self, connection, installation, target, now, *, issuer=None, operation=None, reason="recovery-request", proof_id=None):
        await connection.execute(text("""
            UPDATE identity_entry_proof SET closed_as = 'revoked'
            WHERE purpose = 'recovery' AND target_id = :target AND closed_as IS NULL
        """), {"target": target})
        issued = await self.mint(connection, "recovery", now, self.identity.times.recovery, issuer=issuer, target=target, proof_id=proof_id)
        await self.identity.audit(connection, installation, "recovery-issue", "operator" if issuer is None else "account",
                                  reason, actor=issuer, operator=os.getuid() if issuer is None else None,
                                  operation=operation, target=target, proof_id=issued.id)
        return issued

    @staticmethod
    async def proof(connection, purpose, *, digest=None, proof_id=None, lock=False):
        clause = "digest = :key" if digest is not None else "id = :key"
        query = text("""
            SELECT id, issuer_id, target_id, assigned_role, team_id, bound_login, expires_at, closed_as
            FROM identity_entry_proof WHERE purpose = :purpose AND
        """ + clause + (" FOR UPDATE" if lock else ""))
        return (await connection.execute(query, {"purpose": purpose, "key": digest if digest is not None else proof_id})).one_or_none()

    @staticmethod
    async def close(connection, proof_id, outcome):
        await connection.execute(text("UPDATE identity_entry_proof SET closed_as = :outcome WHERE id = :id"),
                                 {"id": proof_id, "outcome": outcome})

    async def redeem_invitation(self, source, login, password, proof):
        await self.redeem("invite", source, login, password, proof)

    async def redeem_recovery(self, source, login, password, proof):
        await self.redeem("recovery", source, login, password, proof)

    async def redeem(self, purpose, source, login, password, raw):
        identity = self.identity
        submitted = crypto.digest(raw, purpose) if crypto.valid_token(raw) else None
        await self.precheck(purpose, source, submitted)
        async with identity.slot() as slot:
            await self.admit(purpose, source, login)
            phc = await slot.run(crypto.HASHER.hash, password)
        async with identity.db() as connection:
            install = await identity.installation(connection, lock=True)
            self.require_initialized(install)
            proof = await self.proof(connection, purpose, digest=submitted)
            if proof is None or proof.closed_as is not None:
                raise Denied
            await identity.lock_accounts(connection, *(account for account in (proof.issuer_id, proof.target_id) if account))
            await self.lock_team(connection, proof.team_id)
            proof = await self.proof(connection, purpose, digest=submitted, lock=True)
            if proof is None or proof.closed_as is not None:
                raise Denied
            if proof.issuer_id is not None and not eligible(await identity.credential(connection, actor=proof.issuer_id), "admin"):
                raise Denied
            now = (await identity.tick(connection)).now
            if proof.expires_at <= now:
                raise ExpiredProof
            async with identity.finish_before(connection, (proof.expires_at, ExpiredProof)):
                if purpose == "invite":
                    if proof.bound_login is not None and proof.bound_login != login:
                        raise Denied
                    target = await self.create_account(connection, login, proof.assigned_role, phc, team=proof.team_id)
                    await self.close(connection, proof.id, "redeemed")
                else:
                    target = proof.target_id
                    account = await identity.credential(connection, actor=target)
                    if not eligible(account, "user" if proof.issuer_id is not None else "admin") or account.login != login:
                        raise Denied
                    await self.close(connection, proof.id, "redeemed")
                    await identity.replace_credential(connection, target, phc, now)
                await identity.audit(connection, install.id, purpose + "-redeem", "proof", "proof-redeemed",
                                     target=target, proof_id=proof.id)

    @staticmethod
    async def create_account(connection, login, role, phc, *, team=None):
        actor = uuid.uuid4()
        authority = {"actor": actor, "login": login, "role": role, "phc": phc, "team": team}
        if await connection.scalar(text("""
            INSERT INTO identity_account(id, login, platform_role) VALUES (:actor, :login, :role)
            ON CONFLICT(login) DO NOTHING RETURNING id
        """), authority) is None:
            raise Denied
        await connection.execute(text("INSERT INTO identity_credential(account_id, phc) VALUES (:actor, :phc)"), authority)
        if team is not None:
            await connection.execute(text("INSERT INTO identity_membership(team_id, account_id) VALUES (:team, :actor)"), authority)
        return actor

    @staticmethod
    def check_operation(operation, reason, reasons):
        if not isinstance(operation, uuid.UUID) or operation.version != 4 or reason not in reasons:
            raise Denied

    async def operator_target(self, connection, installation):
        install = await self.identity.installation(connection, lock=True, initialized=True)
        if install.id != installation or install.runtime_fence is None:
            raise Denied
        await self.identity.claim(connection, install)  # Reject inconsistent initialized/bootstrap state.
        # The original setup account cannot legitimately disappear, and its
        # one initialization receipt is not subject to routine audit pruning.
        # Do not backfill a missing historical receipt from a restored marker.
        witnessed = await connection.scalar(text("""
            SELECT count(*) = 1 FROM identity_audit h JOIN identity_account a ON a.id = h.actor_id
            WHERE h.installation_id = :installation AND h.action = 'setup' AND h.actor_class = 'proof'
                AND h.reason = 'proof-redeemed' AND h.operation_id IS NOT NULL AND h.outcome = 'committed'
        """), {"installation": install.id})
        if not witnessed:
            raise crypto.Unavailable
        return install

    @staticmethod
    async def receipt(connection, operation, action, reason, *, target=None, bound_login=None):
        row = (await connection.execute(text("""
            SELECT r.action, r.operator_uid, r.reason, r.target_id, a.login
            FROM identity_operator_receipt r JOIN identity_account a ON a.id = r.target_id
            WHERE r.operation_id = :op
        """), {"op": operation})).one_or_none()
        if row is not None:
            if (row.action != action or row.operator_uid != os.getuid() or row.reason != reason
                    or (target is not None and row.target_id != target) or (bound_login is not None and row.login != bound_login)):
                raise Denied
        elif await connection.scalar(text("SELECT EXISTS (SELECT 1 FROM identity_audit WHERE operation_id = :op)"), {"op": operation}):
            raise Denied
        return row

    @staticmethod
    async def record_operator(connection, installation, operation, action, target, reason):
        await connection.execute(text("""
            INSERT INTO identity_operator_receipt(operation_id, installation_id, target_id, operator_uid, action, reason)
            VALUES (:operation, :installation, :target, :uid, :action, :reason)
        """), dict(operation=operation, installation=installation, target=target, uid=os.getuid(), action=action, reason=reason))

    @staticmethod
    async def active_admins(connection):
        return (await connection.execute(text("""
            SELECT a.id, a.login, c.phc FROM identity_account a LEFT JOIN identity_credential c ON c.account_id = a.id
            WHERE a.active AND a.platform_role = 'admin' ORDER BY a.id
        """))).all()

    async def operator_admins(self, installation):
        async with self.identity.db() as connection:
            await self.operator_target(connection, installation)
            return [(row.id, row.login) for row in await self.active_admins(connection) if crypto.approved_phc(row.phc)]

    async def repair_administration(self, installation, operation, reason, login, password):
        self.check_operation(operation, reason, ("no-eligible-admin",))
        login = crypto.canonical_login(login)
        identity = self.identity
        with identity.budget.isolated_repair():
            async with identity.db() as connection:
                await self.operator_target(connection, installation)
                receipt = await self.receipt(connection, operation, "repair-admin", reason, bound_login=login)
                if receipt is not None:
                    return receipt.target_id
                if any(crypto.approved_phc(row.phc) for row in await self.active_admins(connection)):
                    raise Denied
            async with identity.slot() as slot:
                phc = await slot.run(crypto.HASHER.hash, password)
            async with identity.db() as connection:
                install = await self.operator_target(connection, installation)
                if any(crypto.approved_phc(row.phc) for row in await self.active_admins(connection)):
                    raise Denied
                await identity.tick(connection)
                await connection.execute(text("""
                    DELETE FROM identity_session USING identity_account
                    WHERE account_id = identity_account.id AND platform_role = 'admin'
                """))
                await connection.execute(text("""
                    UPDATE identity_entry_proof p SET closed_as = 'revoked'
                    FROM identity_account a WHERE a.platform_role = 'admin' AND p.closed_as IS NULL
                        AND (a.id = p.target_id OR a.id = p.issuer_id)
                """))
                actor = await self.create_account(connection, login, "admin", phc)
                await self.record_operator(connection, install.id, operation, "repair-admin", actor, reason)
                await identity.audit(connection, install.id, "repair-admin", "operator", reason,
                                     operator=os.getuid(), operation=operation, target=actor, bound_login=login)
            return actor
