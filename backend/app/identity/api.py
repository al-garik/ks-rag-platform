"""Browser identity API; issuance and administrative management are service-only."""

import asyncio
import json
import logging
import uuid
from time import monotonic

from fastapi import APIRouter, Request
from starlette.datastructures import MutableHeaders
from starlette.requests import ClientDisconnect
from starlette.responses import JSONResponse, Response

from . import crypto
from .service import Denied, IncorrectPassword, NotAuthenticated, Session, Throttled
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

    def __init__(self, identity, key):
        super().__init__()
        self.identity = identity
        self.key = key

    async def __call__(self, scope, receive, send):
        started = complete = False

        async def handoff(session, deadline):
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
                await JSONResponse(projection(session), headers=SAFE_HEADERS)(scope, receive, guarded_send)

        if self.identity.inflight >= MAX_INFLIGHT:
            return await failure(429, "try-again", retry=1)(scope, receive, send)
        self.identity.inflight += 1
        try:
            await self.identity.service.observe(self.key, handoff)
        except NotAuthenticated:
            await failure(401, "not-authenticated")(scope, receive, send)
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


def projection(session: Session):
    return {"account": {"id": str(session.actor), "login": session.login, "role": session.role},
            "session": {"fresh": session.fresh, "csrf": session.csrf}}


def fields(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError
        result[key] = value
    return result


async def read_json(request: Request, names: set[str]):
    body = bytearray()
    size = header(request, b"content-length", limit=8)
    if size is not None and (not size.isdecimal() or int(size) > MAX_BODY_BYTES):
        raise crypto.Invalid
    try:
        async with asyncio.timeout(2):
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_BODY_BYTES:
                    raise crypto.Invalid
                body.extend(chunk)
        result = json.loads(body.decode("utf-8"), object_pairs_hook=fields)
    except (ValueError, RecursionError, TimeoutError, ClientDisconnect):
        raise crypto.Invalid from None
    if not isinstance(result, dict) or result.keys() != names or any(not isinstance(value, str) for value in result.values()):
        raise crypto.Invalid
    return result


def snapshot(policy, issued):
    response = JSONResponse(projection(issued.session), headers=SAFE_HEADERS)
    response.set_cookie(policy.cookie, issued.cookie, secure=policy.secure, httponly=True, samesite="lax", path="/")
    return response


async def dispatch(request: Request, action: str) -> Response:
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
        if action == "change-password":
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
    except crypto.Invalid:
        if action in ENTRY_ACTIONS:
            return failure(400, "entry-unavailable")
        return failure(400 if action != "login" else 401, "invalid-request" if action != "login" else "invalid-credentials")
    except NotAuthenticated:
        return failure(401, "invalid-credentials" if action in {"login", "reauthenticate"} else "not-authenticated")
    except IncorrectPassword:
        return failure(400, "incorrect-current-password")
    except Denied:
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
