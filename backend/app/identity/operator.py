"""Authorized local deployment account only. Never callable over HTTP."""

import argparse
import asyncio
import os
import sys
import uuid

from ..postgres import dispose, load_managed_postgres
from ..schema import migration_config, schema_head
from .crypto import NativeBudget, Unavailable
from .service import Denied, Identity, Throttled
from .transport import load_identity_settings


async def operate(args):
    _, directory, times = load_identity_settings()
    settings = load_managed_postgres()
    budget = NativeBudget(directory)
    engine = settings.engine(migration=True)
    identity = Identity(engine, schema_head(migration_config()), budget, times)
    try:
        if args.action == "status":
            installation, status = await identity.operator_status(args.operation)
            print(f"Installation {installation}: {status or 'no committed receipt for this operation'}")
        elif args.action == "arm":
            proof = await identity.arm(args.installation, args.operation, args.reason)
            if proof is not None:
                # Intentionally delivered only to the controlling, interactive terminal.
                print(f"Setup operation armed. One-time proof: {proof}", flush=True)
            else:
                print("The arm operation already committed; the proof cannot be re-delivered.")
        else:
            sessions, audits = await identity.prune(args.installation)
            print(f"Pruned {sessions} expired sessions and {audits} out-of-retention audit records.")
    finally:
        try:
            await budget.close()
        finally:
            await dispose(engine)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status").add_argument("--operation", type=uuid.UUID)
    arm = sub.add_parser("arm")
    arm.add_argument("--installation", type=uuid.UUID, required=True)
    arm.add_argument("--operation", type=uuid.UUID, required=True)
    arm.add_argument("--reason", choices=("initial-setup", "replace-proof"), required=True)
    sub.add_parser("prune").add_argument("--installation", type=uuid.UUID, required=True)
    args = parser.parse_args()
    if args.action == "arm" and not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("Arming requires an interactive operator terminal; no changes made.", file=sys.stderr)
        return 1
    if args.action == "arm" and args.operation.version != 4:
        print("Arming requires a new UUIDv4 operation ID.", file=sys.stderr)
        return 1
    try:
        asyncio.run(operate(args))
    except (Denied, Throttled, Unavailable, OSError, RuntimeError, KeyboardInterrupt):
        print(f"Identity operator uid={os.getuid()} action={args.action} target={getattr(args, 'installation', None)} "
              f"operation={getattr(args, 'operation', None)} reason={getattr(args, 'reason', None)} "
              "refused or unconfirmed; reconcile operation status.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
