"""Authorized local deployment account only. Never callable over HTTP."""

import argparse
import asyncio
import getpass
import os
import sys
import uuid
import warnings
from datetime import datetime, timezone

from ..postgres import dispose, load_managed_postgres
from ..schema import migration_config, schema_head
from . import crypto
from .entry import RECOVERY_REASONS, AccountEntry
from .service import Denied, Identity, Throttled
from .transport import load_identity_settings


def repair_input(installation):
    if input("Confirm the installation UUID: ") != str(installation):
        raise Denied
    raw_login = input("Unique login for the new repair administrator: ")
    login = crypto.canonical_login(raw_login)
    if input(f"Confirm new administrator login ({login}): ") != login:
        raise Denied
    # getpass must not fall back to an echoing prompt.
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = crypto.password_bytes(getpass.getpass("New administrator password: "), setting=True)
        confirmation = crypto.password_bytes(getpass.getpass("Confirm password: "), setting=True)
    if password != confirmation:
        raise Denied
    return login, password


async def operate(args, *, identity_loader=load_identity_settings, settings_loader=load_managed_postgres):
    # Use the same verified deployment-loader boundary as the browser app.
    policy, directory, times = identity_loader()
    settings = settings_loader()
    budget = crypto.NativeBudget(directory)
    engine = settings.engine(migration=True)
    identity = Identity(engine, schema_head(migration_config()), budget, times)
    entry = AccountEntry(identity)
    try:
        if args.action == "status":
            installation, status = await identity.operator_status(args.operation)
            print(f"Installation {installation}: {status or 'no committed receipt for this operation in retained audit'}")
        elif args.action == "admins":
            for actor, login in await entry.operator_admins(args.installation):
                print(f"{actor}  {login}")
        elif args.action == "arm":
            proof = await identity.arm(args.installation, args.operation, args.reason)
            if proof is not None:
                print(f"Setup operation armed. One-time proof: {proof}", flush=True)
            else:
                print("The arm operation already committed; the proof cannot be re-delivered.")
        elif args.action == "recover-admin":
            issued = await entry.operator_recovery(args.installation, args.operation, args.account, args.reason)
            if issued is None:
                print("The recovery issuance already committed; the proof cannot be re-delivered.")
            else:
                print(f"Deliver privately: {policy.origin}/recover#proof={issued.proof}", flush=True)
        elif args.action == "repair-admin":
            login, password = repair_input(args.installation)
            actor = await entry.repair_administration(args.installation, args.operation, args.reason, login, password)
            print(f"Administration repaired. Account ID: {actor}. No browser session created.")
        else:
            sessions, audits = await identity.prune(args.installation)
            print(f"Pruned {sessions} expired sessions and {audits} out-of-retention audit records; expired proofs checked.")
    finally:
        try:
            await budget.close()
        finally:
            await dispose(engine)


def diagnostic(args, outcome, detail):
    print(f"Identity operator at={datetime.now(timezone.utc).isoformat()} uid={os.getuid()} "
          f"action={args.action} installation={getattr(args, 'installation', None)} "
          f"account={getattr(args, 'account', None)} operation={getattr(args, 'operation', None)} "
          f"reason={getattr(args, 'reason', None)} outcome={outcome}: {detail}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status").add_argument("--operation", type=uuid.UUID)
    for name in ("admins", "prune"):
        sub.add_parser(name).add_argument("--installation", type=uuid.UUID, required=True)
    for name, reasons in (("arm", ("initial-setup", "replace-proof")), ("recover-admin", RECOVERY_REASONS),
                          ("repair-admin", ("no-eligible-admin",))):
        command = sub.add_parser(name)
        command.add_argument("--installation", type=uuid.UUID, required=True)
        command.add_argument("--operation", type=uuid.UUID, required=True)
        command.add_argument("--reason", choices=reasons, required=True)
        if name == "recover-admin":
            command.add_argument("--account", type=uuid.UUID, required=True)
    args = parser.parse_args()
    if args.action in {"arm", "admins", "recover-admin", "repair-admin"} and not (sys.stdin.isatty() and sys.stdout.isatty()):
        diagnostic(args, "refused", "this action requires an interactive operator terminal")
        return 1
    if getattr(args, "operation", None) is not None and args.operation.version != 4:
        diagnostic(args, "refused", "this action requires a UUIDv4 operation ID")
        return 1
    try:
        asyncio.run(operate(args))
    except (Denied, Throttled, crypto.Invalid, getpass.GetPassWarning, EOFError):
        diagnostic(args, "refused", "check the local installation and reconcile the operation before retrying")
        return 1
    except (crypto.Unavailable, OSError, RuntimeError, KeyboardInterrupt):
        diagnostic(args, "unconfirmed", "reconcile operation status before retrying")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
