"""Browser identity and account administration API."""

import asyncio
import json
import logging
import uuid
from dataclasses import asdict
from functools import partial
from time import monotonic

from fastapi import APIRouter, Request
from starlette.datastructures import MutableHeaders
from starlette.requests import ClientDisconnect
from starlette.responses import JSONResponse, Response

from ..model_adapters.operations import Operation
from ..model_registry.development_plan import inspect_plan
from ..model_registry.gateway import AdminSession, GatewayDenied, Probe
from ..model_registry.resolution import RevisionRef
from ..model_registry.custody import CustodyError
from ..model_registry.endpoints import EndpointCapacityOccupied, EndpointChanged, EndpointCredentialConflict, EndpointMissing, EndpointPoolUnavailable
from ..model_registry.models import ModelConfigConflict
from ..model_registry.pools import PoolChanged, PoolMissing, VERSION_MAX, pool_text
from . import admin, crypto, link_admin, profile, teams
from .entry import AlreadyIssued
from .service import Denied, ExpiredFreshness, IncorrectPassword, NotAuthenticated, Session, Throttled
from .transport import BadTransport, header

router = APIRouter(prefix="/api/identity")
MAX_BODY_BYTES = 4096
MAX_INFLIGHT = 64
ENTRY_ACTIONS = {"register", "recover"}
SAFE_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff"}


class IdentityHeaders:
    """Set headers without buffering the account handoff in another task."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/identity/"):
            return await self.app(scope, receive, send)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(SAFE_HEADERS)
            await send(message)

        await self.app(scope, receive, send_with_headers)


class AccountResponse(Response):
    """Authorize through the final, small ASGI response handoff, not route return."""

    def __init__(self, identity, key, *, read=None, status=200, not_after=None, fenced=False):
        super().__init__()
        self.identity = identity
        self.key = key
        self.read = read
        self.status = status
        self.not_after = not_after
        self.fenced = fenced or not_after is not None

    async def read_with_status(self, connection, install, actor):
        try:
            return self.status, await self.read(connection, install, actor)
        except teams.UnknownTeam:
            return 404, {"status": "team-not-found"}
        except teams.TeamChanged:
            return 409, {"status": "team-changed"}

    async def __call__(self, scope, receive, send):
        started = complete = False

        async def handoff(value, deadline):
            async def guarded_send(message):
                nonlocal started, complete
                # The timeout covers suspended sends; this synchronous guard
                # also covers a late task resumption or a non-yielding send.
                if monotonic() >= deadline:
                    raise crypto.Unavailable
                await send(message)
                if message["type"] == "http.response.start":
                    started = True
                elif message["type"] == "http.response.body" and not message.get("more_body"):
                    complete = True

            async with asyncio.timeout(max(0, deadline - monotonic())):
                status, payload = value if self.read else (200, projection(value))
                await JSONResponse(payload, status_code=status, headers=SAFE_HEADERS)(scope, receive, guarded_send)

        if self.identity.inflight >= MAX_INFLIGHT:
            return await failure(429, "try-again", retry=1)(scope, receive, send)
        self.identity.inflight += 1
        try:
            if self.read is None:
                await self.identity.service.observe(self.key, handoff)
            else:
                options = {"fenced": self.fenced, "not_after": self.not_after}
                await self.identity.service.observe(self.key, handoff, read=self.read_with_status, **options)
        except NotAuthenticated:
            await failure(401, "not-authenticated")(scope, receive, send)
        except Denied:
            await failure(403, "invalid-request")(scope, receive, send)
        except admin.UnknownAccount:
            await failure(404, "user-not-found")(scope, receive, send)
        except (crypto.Unavailable, OSError):
            if complete:
                # Already handed to the server under ordered authority. A
                # subsequent connection cleanup error cannot retract the bytes.
                return
            if started:
                # Never attempt a second response or release a buffered body.
                raise
            await failure(503, "temporarily-unavailable")(scope, receive, send)
        finally:
            self.identity.inflight -= 1


def failure(status, code, *, retry=None):
    headers = dict(SAFE_HEADERS)
    if retry:
        headers["Retry-After"] = str(retry)
    return JSONResponse({"status": code}, status_code=status, headers=headers)


def projection(session: Session, *, include_profile: bool = True):
    account = {"id": str(session.actor), "login": session.login, "role": session.role}
    if include_profile:
        account["profile"] = asdict(session.profile)
    return {"account": account, "session": {"fresh": session.fresh, "csrf": session.csrf}}


def fields(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError
        result[key] = value
    return result


async def read_json(request: Request, names: set[str], *, nullable: frozenset[str] = frozenset(),
                    types: dict[str, type] | None = None, optional: frozenset[str] = frozenset(), limit: int = MAX_BODY_BYTES):
    body = bytearray()
    size = header(request, b"content-length", limit=8)
    if size is not None and (not size.isdecimal() or int(size) > limit):
        raise crypto.Invalid
    try:
        async with asyncio.timeout(2):
            async for chunk in request.stream():
                if len(body) + len(chunk) > limit:
                    raise crypto.Invalid
                body.extend(chunk)
        result = json.loads(body.decode("utf-8"), object_pairs_hook=fields)
    except (ValueError, RecursionError, TimeoutError, ClientDisconnect):
        raise crypto.Invalid from None
    if (not isinstance(result, dict) or not names <= result.keys() <= names | optional
            or any(type(value) is not (types or {}).get(key, str) and not (key in nullable and value is None)
                   for key, value in result.items())):
        raise crypto.Invalid
    return result


def snapshot(policy, issued):
    # Only the guarded account observation hands off profile data.
    response = JSONResponse(projection(issued.session, include_profile=False), headers=SAFE_HEADERS)
    response.set_cookie(policy.cookie, issued.cookie, secure=policy.secure, httponly=True, samesite="lax", path="/")
    return response


def account_id(value: str) -> uuid.UUID:
    try:
        target = uuid.UUID(value)
        if str(target) != value:
            raise ValueError
        return target
    except ValueError:
        raise crypto.Invalid from None


def read_version(value):
    if not (0 < len(value) <= 19 and value.isascii() and value.isdecimal() and str(int(value)) == value):
        raise crypto.Invalid
    return value


MODEL_FIELDS = ("name", "provider_model_id", "model_revision")
BINDING_FIELDS = ("operation", "adapter_id", "adapter_version", "path", "settings", "pool_id", "endpoint_id")
BINDING_TYPES = {"adapter_version": int, "settings": dict}
MODEL_CONFIG_FIELDS = {
    "models": (MODEL_FIELDS, {}),
    "bindings": (BINDING_FIELDS + ("model_version",), BINDING_TYPES),
    "register": (MODEL_FIELDS + BINDING_FIELDS, BINDING_TYPES),
}


def registry_version(value):
    version = int(read_version(value))
    if not 1 <= version <= VERSION_MAX:
        raise crypto.Invalid
    return version


async def admin_receipt(_connection, _install, actor, *, payload):
    # The command committed before this read; only current admin authority may receive its result.
    admin.AdminUsers.require_admin(actor)
    return payload


async def verification_receipt(_connection, _install, actor, *, service, csrf, command):
    admin.AdminUsers.require_admin(actor)
    service.synchronize(actor, csrf)
    return {"command": command}


async def dispatch(request: Request, action: str, *, user_id: str | None = None,
                   team_id: str | None = None, team_command: str | None = None,
                   purpose: str | None = None, link_command: str | None = None, pool_id: str | None = None,
                   endpoint_id: str | None = None, config_kind: str | None = None,
                   config_id: str | None = None, model_id: str | None = None) -> Response:
    identity = getattr(request.app.state, "identity", None)
    if identity is None:
        return failure(503, "temporarily-unavailable")
    policy, service = identity.policy, identity.service
    if identity.inflight >= MAX_INFLIGHT:
        return failure(429, "try-again", retry=1)
    identity.inflight += 1
    try:
        source = policy.request_source(request)
        key = policy.session_key(request)
        if action == "setup":
            payload = await read_json(request, {"login", "password", "proof", "operation_id"})
            login = crypto.canonical_login(payload["login"])
            password = crypto.password_bytes(payload["password"], setting=True)
            try:
                operation = uuid.UUID(payload["operation_id"])
                if operation.version != 4 or str(operation) != payload["operation_id"]:
                    raise ValueError
            except ValueError:
                raise crypto.Invalid from None
            await service.setup(source, login, password, payload["proof"], operation)
            return Response(status_code=204, headers=SAFE_HEADERS)
        if action == "login":
            payload = await read_json(request, {"login", "password"})
            try:
                login = crypto.canonical_login(payload["login"])
            except crypto.Invalid:
                login = "!"
            try:
                password = crypto.password_bytes(payload["password"], setting=False)
            except crypto.Invalid:
                password = None
            return snapshot(policy, await service.login(source, login, password, key))
        if action in ENTRY_ACTIONS:
            payload = await read_json(request, {"login", "password", "proof"})
            login = crypto.canonical_login(payload["login"])
            password = crypto.password_bytes(payload["password"], setting=True)
            redeem = identity.entry.redeem_invitation if action == "register" else identity.entry.redeem_recovery
            await redeem(source, login, password, payload["proof"])
            return Response(status_code=204, headers=SAFE_HEADERS)
        if key is None:
            raise NotAuthenticated
        if action == "account":
            return AccountResponse(identity, key)
        if action == "admin-detail":
            return AccountResponse(identity, key, read=partial(identity.admin.detail, target=account_id(user_id)))
        if action == "team-detail":
            return AccountResponse(identity, key, read=partial(identity.teams.detail, team=account_id(team_id)))
        csrf = header(request, b"x-ksrag-csrf", limit=128)
        if not crypto.valid_token(csrf):
            raise Denied
        if action == "reauthenticate":
            payload = await read_json(request, {"password"})
            try:
                password = crypto.password_bytes(payload["password"], setting=False)
            except crypto.Invalid:
                password = None
            return snapshot(policy, await service.reauthenticate(source, key, csrf, password))
        response = Response(status_code=204, headers=SAFE_HEADERS)
        if action == "admin-search":
            values = await read_json(request, {"search", "after", "role", "state"})
            spec = admin.search_spec(values)
            return AccountResponse(identity, key, read=partial(identity.admin.list_users, spec=spec, csrf=csrf))
        if action == "team-search":
            values = await read_json(request, {"search", "after_name", "after_id"})
            name = values["after_name"]
            after = account_id(values["after_id"]) if values["after_id"] else None
            # Use the exact stored name in the cursor, including legacy names.
            if len(name) > 128 or bool(name) != bool(after) or any(c == "\x00" or 0xD800 <= ord(c) <= 0xDFFF for c in name):
                raise crypto.Invalid
            return AccountResponse(identity, key, read=partial(identity.teams.list_teams,
                search=teams.safe_text(values["search"], 128), after_name=name, after_id=after, csrf=csrf))
        if action in {"team-members", "team-candidates"}:
            values = await read_json(request, {"search", "after"})
            after = values["after"]
            if after and crypto.canonical_login(after) != after:
                raise crypto.Invalid
            return AccountResponse(identity, key, read=partial(identity.teams.people,
                team=account_id(team_id), search=teams.safe_text(values["search"], 128), after=after,
                candidates=action == "team-candidates", csrf=csrf))
        if action == "admin-links":
            entry = identity.entry
            if link_command == "targets" and purpose == "recovery":
                values = await read_json(request, {"search", "after"})
                spec = admin.search_spec({**values, "role": "user", "state": "active"})
                return AccountResponse(identity, key, read=partial(link_admin.recovery_targets, entry, spec=spec, csrf=csrf))
            if link_command == "list":
                values = await read_json(request, {"state", "after"})
                if values["state"] not in {"", "pending", "accepted", "expired", "revoked"}:
                    raise crypto.Invalid
                after = account_id(values["after"]) if values["after"] else None
                return AccountResponse(identity, key, read=partial(link_admin.page, entry, purpose=purpose,
                    state=values["state"], after=after, csrf=csrf))
            if link_command in {"history", "status", "revoke"}:
                values = await read_json(request, {"id"})
                proof_id = account_id(values["id"])
                if link_command == "history":
                    return AccountResponse(identity, key, read=partial(link_admin.history, entry, purpose=purpose,
                        proof_id=proof_id, csrf=csrf))
                if link_command == "status":
                    return AccountResponse(identity, key, read=partial(link_admin.reconciliation, entry, purpose=purpose,
                        proof_id=proof_id, csrf=csrf))
                await entry.revoke(key, csrf, purpose, proof_id)
                return response
            if link_command != "issue":
                raise crypto.Invalid
            fields = {"role", "team", "login", "minutes"} if purpose == "invite" else {"target"}
            values = await read_json(request, fields | {"id"})
            proof_id = account_id(values["id"])
            if proof_id.version != 4:
                raise crypto.Invalid
            if purpose == "invite":
                minutes = values["minutes"]
                if not (1 <= len(minutes) <= 5 and minutes.isascii() and minutes.isdecimal()):
                    raise crypto.Invalid
                issued = await entry.issue_invitation(key, csrf, role=values["role"],
                    team=account_id(values["team"]) if values["team"] else None, bound_login=values["login"] or None,
                    lifetime=60 * int(minutes), proof_id=proof_id)
                fresh = values["role"] == "admin"
            else:
                issued = await entry.issue_recovery(key, csrf, account_id(values["target"]), proof_id=proof_id)
                fresh = True
            return AccountResponse(identity, key, status=201, not_after=issued.expires_at,
                read=partial(link_admin.receipt, entry, purpose=purpose, issued=issued, csrf=csrf, fresh=fresh))
        if action == "model-verification-development-plan":
            await read_json(request, set())
            if policy.profile != 'managed-dev':
                return failure(404, 'not-found')
            return AccountResponse(identity, key, fenced=True,
                read=partial(inspect_plan, gateway=identity.model_gateway, session=AdminSession(key, csrf)))
        if action in {"model-verification-read", "model-verification-prepare", "model-verification-test", "model-verification-reconcile", "model-verification-activate"}:
            preparing = action == "model-verification-prepare"
            recovering = action == "model-verification-reconcile"
            testing = action == "model-verification-test"
            binding_fields = {"binding_id", "binding_version", "model_id", "model_version", "operation"}
            values = await read_json(request, {"endpoint_id", "endpoint_version"} |
                                     ({"action_id"} if preparing or testing or recovering else set()) | ({"previous"} if preparing else set()),
                                     optional=frozenset(binding_fields | ({"probe"} if preparing or testing else set())))
            selected_fields = binding_fields.intersection(values)
            if selected_fields and selected_fields != binding_fields:
                raise crypto.Invalid

            def revision(prefix):
                return RevisionRef(id=account_id(values[prefix + "_id"]), version=registry_version(values[prefix + "_version"]))

            endpoint, binding, model = revision("endpoint"), None, None
            operation = None
            if selected_fields:
                binding, model = revision("binding"), revision("model")
                try:
                    operation = Operation(values["operation"])
                except ValueError:
                    raise crypto.Invalid from None
            probe = values.get('probe')
            if probe is not None:
                if type(probe) is not str or probe not in ({'vision', 'tool-call', 'tool-result', 'embedding-shape'} if binding else {'discover', 'tei-info'}):
                    raise crypto.Invalid
                probe = Probe(probe)
            session = AdminSession(key, csrf)
            selection = dict(endpoint=endpoint, binding=binding, model=model, operation=operation)
            if action == "model-verification-activate":
                if binding is None:
                    raise crypto.Invalid
                receipt = await identity.model_gateway.activate_inspector(session, **selection)
                return AccountResponse(identity, key, read=partial(verification_receipt, service=service, csrf=csrf, command=receipt))
            if preparing or testing or recovering:
                operation_id = account_id(values["action_id"])
                if operation_id.version != 4:
                    raise crypto.Invalid
                if preparing:
                    previous = account_id(values["previous"]) if values["previous"] else None
                    receipt = await identity.model_gateway.prepare_inspector(operation_id, previous, session, probe=probe, **selection)
                elif recovering:
                    receipt = await identity.model_gateway.reconcile_inspector(operation_id, session, **selection)
                else:
                    receipt = await identity.model_gateway.run_inspector(operation_id, session, probe=probe, **selection)
                return AccountResponse(identity, key, read=partial(verification_receipt, service=service, csrf=csrf, command=receipt))
            return AccountResponse(identity, key, fenced=True,
                                   read=partial(identity.model_gateway.inspector, session=session, **selection))
        if action == "model-config-list":
            if config_kind not in {"models", "bindings", "adapters", "endpoint-bindings"}:
                raise crypto.Invalid
            values = await read_json(request, {"after_id"}, optional=frozenset({"scope"}) if config_kind == "models" else frozenset({"model_id"}) if config_kind == "endpoint-bindings" else frozenset())
            after, scope = values["after_id"], model_id or endpoint_id or values.get("scope")
            if config_kind in {"bindings", "endpoint-bindings"} and not scope:
                raise crypto.Invalid
            return AccountResponse(identity, key, read=partial(identity.models.list, kind=config_kind,
                after=account_id(after) if after else None, scope=account_id(scope) if scope else None, csrf=csrf,
                model_filter=account_id(values["model_id"]) if "model_id" in values else None))
        if action == "model-config-save":
            if config_kind not in MODEL_CONFIG_FIELDS or (config_kind == "bindings") != (model_id is not None):
                raise crypto.Invalid
            names, types = MODEL_CONFIG_FIELDS[config_kind]
            values = await read_json(request, set(names) | ({"version"} if config_id else set()), types=types,
                                     nullable=frozenset({"model_revision"}), limit=8192)
            version = registry_version(values.pop("version")) if config_id else None
            registration_version = registry_version(values.pop("model_version")) if model_id else None
            saved = await identity.models.save(key, csrf, config_kind, values,
                identifier=account_id(config_id) if config_id else None, expected=version,
                model=account_id(model_id) if model_id else None, model_expected=registration_version)
            if config_id:
                return response
            return AccountResponse(identity, key, status=201, read=partial(admin_receipt, payload={"id": str(saved)}))
        if action == "endpoints-list":
            values = await read_json(request, {"after_id"}, optional=frozenset({"pool_id", "endpoint_id"}))
            cursor, pool, endpoint = values["after_id"], values.get("pool_id"), values.get("endpoint_id")
            return AccountResponse(identity, key, read=partial(identity.endpoints.list,
                after=account_id(cursor) if cursor else None, pool=account_id(pool) if pool else None,
                endpoint=account_id(endpoint) if endpoint else None, csrf=csrf))
        if action in {"endpoint-create", "endpoint-edit"}:
            editing = action == "endpoint-edit"
            names = {"name", "base_url", "trust", "auth", "pool_id", "concurrency_cap", "queue_ms",
                     "transport_ms", "rate_per_minute", "retries", "credential_action", "secret"}
            values = await read_json(request, names | ({"version"} if editing else set()),
                                     types=dict.fromkeys(("concurrency_cap", "queue_ms", "transport_ms", "rate_per_minute", "retries"), int),
                                     nullable=frozenset({"rate_per_minute"}), limit=8192)
            version = int(read_version(values.pop("version"))) if editing else None
            if version is not None and not 1 <= version <= VERSION_MAX:
                raise crypto.Invalid
            endpoint = await identity.endpoints.save(key, csrf, values,
                endpoint=account_id(endpoint_id) if editing else None, expected=version)
            if editing:
                return response
            return AccountResponse(identity, key, status=201, read=partial(admin_receipt, payload={"id": str(endpoint)}))
        if action == "pools-list":
            cursor = await read_json(request, {"after_name", "after_id"})
            name, after = cursor["after_name"], cursor["after_id"]
            if bool(name) != bool(after):
                raise crypto.Invalid
            keyset = (pool_text(name, 128, required=True), account_id(after)) if after else (None, None)
            return AccountResponse(identity, key, read=partial(identity.registry.list_pools, after=keyset, csrf=csrf))
        if action in {"pool-create", "pool-edit"}:
            editing = action == "pool-edit"
            names = {"name", "description", "concurrency_cap", "enabled"}
            values = await read_json(request, names | ({"version"} if editing else set()),
                                     types={"concurrency_cap": int, "enabled": bool})
            version = int(read_version(values["version"])) if editing else None
            if version is not None and not 1 <= version <= VERSION_MAX:
                raise crypto.Invalid
            pool = await identity.registry.save_pool(key, csrf, values,
                                                     pool=account_id(pool_id) if editing else None, expected=version)
            if editing:
                return response
            return AccountResponse(identity, key, status=201, read=partial(admin_receipt, payload={"id": str(pool)}))
        if action == "team-create":
            values = await read_json(request, {"name"})
            team = await identity.teams.create(key, csrf, teams.team_name(values["name"]))
            return AccountResponse(identity, key, status=201, read=partial(admin_receipt, payload={"id": str(team)}))
        if action == "team-command":
            if team_command not in teams.ACTIONS:
                raise crypto.Invalid
            extra = {"name"} if team_command == "rename" else {"member"} if team_command in {"add", "remove"} else set()
            values = await read_json(request, {"version"} | extra)
            await identity.teams.command(key, csrf, account_id(team_id), team_command, read_version(values["version"]),
                name=teams.team_name(values["name"]) if "name" in extra else None,
                member=account_id(values["member"]) if "member" in extra else None)
        elif action == "admin-command":
            payload = await read_json(request, {"command", "version"})
            await identity.admin.command(key, csrf, account_id(user_id), payload["command"], read_version(payload["version"]))
        elif action == "profile":
            payload = await read_json(request, profile.FIELDS, nullable=frozenset({"contact_email"}))
            await service.update_profile(key, csrf, payload)
        elif action == "change-password":
            payload = await read_json(request, {"current_password", "new_password"})
            try:
                current = crypto.password_bytes(payload["current_password"], setting=False)
            except crypto.Invalid:
                current = None
            await service.change_password(source, key, csrf, current, crypto.password_bytes(payload["new_password"], setting=True))
        else:
            await read_json(request, set())
            if action == "logout":
                await service.logout(key, csrf)
            else:
                await service.touch(key, csrf)
        if action in {"logout", "change-password"}:
            response.delete_cookie(policy.cookie, secure=policy.secure, httponly=True, samesite="lax", path="/")
        return response
    except BadTransport:
        return failure(403, "invalid-request")
    except profile.InvalidProfile as exc:
        return failure(400, "invalid-profile-" + exc.field_name)
    except crypto.Invalid:
        if action in ENTRY_ACTIONS:
            return failure(400, "entry-unavailable")
        return failure(400 if action != "login" else 401, "invalid-request" if action != "login" else "invalid-credentials")
    except NotAuthenticated:
        return failure(401, "invalid-credentials" if action in {"login", "reauthenticate"} else "not-authenticated")
    except IncorrectPassword:
        return failure(400, "incorrect-current-password")
    except ExpiredFreshness:
        return failure(403, "fresh-password-required")
    except admin.UnknownAccount:
        return failure(404, "user-not-found")
    except admin.AccountChanged:
        return failure(409, "account-changed")
    except ModelConfigConflict as exc:
        return AccountResponse(identity, key, status=exc.status, read=partial(admin_receipt, payload={"status": exc.reason}))
    except (EndpointMissing, EndpointChanged, EndpointCapacityOccupied, EndpointPoolUnavailable, EndpointCredentialConflict, CustodyError) as exc:
        code, reason = {
            EndpointMissing: (404, "endpoint-not-found"), EndpointChanged: (409, "endpoint-changed"),
            EndpointCapacityOccupied: (409, "endpoint-capacity-occupied"),
            EndpointPoolUnavailable: (409, "endpoint-pool-unavailable"),
            EndpointCredentialConflict: (409, "endpoint-credential-conflict"),
            CustodyError: (503, "endpoint-custody-unavailable"),
        }[type(exc)]
        return AccountResponse(identity, key, status=code, read=partial(admin_receipt, payload={"status": reason}))
    except PoolMissing:
        return AccountResponse(identity, key, status=404, read=partial(admin_receipt, payload={"status": "pool-not-found"}))
    except PoolChanged:
        return AccountResponse(identity, key, status=409, read=partial(admin_receipt, payload={"status": "pool-changed"}))
    except teams.UnknownTeam:
        return AccountResponse(identity, key, status=404, read=partial(admin_receipt, payload={"status": "team-not-found"}))
    except teams.TeamChanged:
        return AccountResponse(identity, key, status=409, read=partial(admin_receipt, payload={"status": "team-changed"}))
    except teams.IneligibleMember:
        return AccountResponse(identity, key, status=409, read=partial(admin_receipt, payload={"status": "member-ineligible"}))
    except AlreadyIssued:
        return AccountResponse(identity, key, status=409, read=partial(admin_receipt, payload={"status": "already-issued"}))
    except admin.LastAdministrator:
        return failure(409, "last-administrator")
    except (Denied, GatewayDenied):
        if action in ENTRY_ACTIONS:
            return failure(400, "entry-unavailable")
        return failure(400 if action == "setup" else 403, "invalid-request")
    except Throttled as exc:
        return failure(429, "try-again", retry=exc.retry)
    except crypto.Unavailable:
        return failure(503, "temporarily-unavailable")
    except Exception:
        # Request or native/driver exception context can contain protected values.
        logging.getLogger(__name__).error("identity request failed unexpectedly")
        return failure(503, "temporarily-unavailable")
    finally:
        identity.inflight -= 1


@router.post("/setup")
async def setup(request: Request):
    return await dispatch(request, "setup")


@router.post("/login")
async def login(request: Request):
    return await dispatch(request, "login")


@router.get("/account")
async def account(request: Request):
    return await dispatch(request, "account")


@router.post("/activity")
async def activity(request: Request):
    return await dispatch(request, "activity")


@router.post("/logout")
async def logout(request: Request):
    return await dispatch(request, "logout")


@router.post("/reauthenticate")
async def reauthenticate(request: Request):
    return await dispatch(request, "reauthenticate")


@router.post("/register")
async def register(request: Request):
    return await dispatch(request, "register")


@router.post("/recover")
async def recover(request: Request):
    return await dispatch(request, "recover")


@router.post("/change-password")
async def change_password(request: Request):
    return await dispatch(request, "change-password")


@router.post("/profile")
async def update_profile(request: Request):
    return await dispatch(request, "profile")


@router.post("/admin/users")
async def admin_search(request: Request):
    return await dispatch(request, "admin-search")


@router.get("/admin/users/{user_id}")
async def admin_detail(request: Request, user_id: str):
    return await dispatch(request, "admin-detail", user_id=user_id)


@router.post("/admin/users/{user_id}")
async def admin_command(request: Request, user_id: str):
    return await dispatch(request, "admin-command", user_id=user_id)


@router.post("/admin/teams/search")
async def team_search(request: Request):
    return await dispatch(request, "team-search")


@router.post("/admin/teams")
async def team_create(request: Request):
    return await dispatch(request, "team-create")


@router.get("/admin/teams/{team_id}")
async def team_detail(request: Request, team_id: str):
    return await dispatch(request, "team-detail", team_id=team_id)


@router.post("/admin/teams/{team_id}/members")
async def team_members(request: Request, team_id: str):
    return await dispatch(request, "team-members", team_id=team_id)


@router.post("/admin/teams/{team_id}/candidates")
async def team_candidates(request: Request, team_id: str):
    return await dispatch(request, "team-candidates", team_id=team_id)


@router.post("/admin/teams/{team_id}/commands/{command}")
async def team_command(request: Request, team_id: str, command: str):
    return await dispatch(request, "team-command", team_id=team_id, team_command=command)


@router.post("/admin/invitations/{command}")
async def admin_invitations(request: Request, command: str):
    return await dispatch(request, "admin-links", purpose="invite", link_command=command)


@router.post("/admin/recovery/{command}")
async def admin_recovery(request: Request, command: str):
    return await dispatch(request, "admin-links", purpose="recovery", link_command=command)


@router.post("/admin/model-services/pools/list")
async def pool_list(request: Request):
    return await dispatch(request, "pools-list")


@router.post("/admin/model-services/pools", status_code=201)
async def pool_create(request: Request):
    return await dispatch(request, "pool-create")


@router.post("/admin/model-services/pools/{pool_id}", status_code=204)
async def pool_edit(request: Request, pool_id: str):
    return await dispatch(request, "pool-edit", pool_id=pool_id)


@router.post("/admin/model-services/verification/read")
async def model_verification_read(request: Request):
    return await dispatch(request, "model-verification-read")


@router.post("/admin/model-services/verification/prepare")
async def model_verification_prepare(request: Request):
    return await dispatch(request, "model-verification-prepare")


@router.post("/admin/model-services/verification/test")
async def model_verification_test(request: Request):
    return await dispatch(request, "model-verification-test")


@router.post("/admin/model-services/verification/reconcile")
async def model_verification_reconcile(request: Request):
    return await dispatch(request, "model-verification-reconcile")


@router.post("/admin/model-services/verification/development-plan")
async def model_verification_development_plan(request: Request):
    return await dispatch(request, "model-verification-development-plan")


@router.post("/admin/model-services/verification/activate")
async def model_verification_activate(request: Request):
    return await dispatch(request, "model-verification-activate")


@router.post("/admin/model-services/endpoints/list")
async def endpoint_list(request: Request):
    return await dispatch(request, "endpoints-list")


@router.post("/admin/model-services/endpoints", status_code=201)
async def endpoint_create(request: Request):
    return await dispatch(request, "endpoint-create")


@router.post("/admin/model-services/endpoints/{endpoint_id}", status_code=204)
async def endpoint_edit(request: Request, endpoint_id: str):
    return await dispatch(request, "endpoint-edit", endpoint_id=endpoint_id)


@router.post("/admin/model-services/config/models/list")
async def model_config_list(request: Request):
    return await dispatch(request, "model-config-list", config_kind="models")


@router.post("/admin/model-services/config/adapters/list")
async def model_adapters_list(request: Request):
    return await dispatch(request, "model-config-list", config_kind="adapters")


@router.post("/admin/model-services/config/models/{model_id}/bindings/list")
async def model_bindings_list(request: Request, model_id: str):
    return await dispatch(request, "model-config-list", config_kind="bindings", model_id=model_id)


@router.post("/admin/model-services/config/endpoints/{endpoint_id}/bindings/list")
async def endpoint_bindings_list(request: Request, endpoint_id: str):
    return await dispatch(request, "model-config-list", config_kind="endpoint-bindings", endpoint_id=endpoint_id)


@router.post("/admin/model-services/config/register", status_code=201)
async def model_config_register(request: Request):
    return await dispatch(request, "model-config-save", config_kind="register")


@router.post("/admin/model-services/config/models/{config_id}", status_code=204)
async def model_config_save(request: Request, config_id: str):
    return await dispatch(request, "model-config-save", config_kind="models", config_id=config_id)


@router.post("/admin/model-services/config/models/{model_id}/bindings", status_code=201)
@router.post("/admin/model-services/config/models/{model_id}/bindings/{config_id}", status_code=204)
async def model_binding_save(request: Request, model_id: str, config_id: str | None = None):
    return await dispatch(request, "model-config-save", config_kind="bindings", config_id=config_id, model_id=model_id)
