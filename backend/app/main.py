import asyncio
import hashlib
import logging
import os
import secrets
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from swagger_ui_bundle import swagger_ui_path
from starlette.exceptions import HTTPException as StarletteError

from .account_controls import account_controls_router
from .calendar_planning import calendar_router
from .dashboard import dashboard_router
from .families import family_router
from .family_dashboard import family_dashboard_router
from .family_planning import planning_router
from .forecast import forecast_router
from .inventory import inventory_router
from .local_retention import database_lock, maintain
from .storage import PASSWORDS, engine_for

COOKIE = "finlife_session"
SESSION_SECONDS = 8 * 3600
LOGGER = logging.getLogger("uvicorn.error")
ERRORS = {401: "Authentication required", 403: "Request denied", 404: "Resource unavailable",
          409: "Request conflicts with current state", 422: "Invalid input", 429: "Try again later", 503: "Service unavailable"}


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


def create_app(path, *, static_dir=None, throttle_limit=5, clock=time.time, preview_origin=None,
               local_retention=False, gateway_secret=None):
    if gateway_secret is not None:
        origin = urlsplit(preview_origin or "")
        if (len(gateway_secret) < 32 or origin.scheme != "https" or not origin.hostname
                or origin.username or origin.password or origin.path or origin.query or origin.fragment):
            raise ValueError("A protected gateway requires a strong secret and the exact HTTPS frontend origin")
    local_retention = local_retention and preview_origin is None
    engine = engine_for(path)
    dummy_hash = PASSWORDS.hash(secrets.token_urlsafe(32))
    events = deque(maxlen=100)
    cookie_name = "__Host-finlife" if gateway_secret else "__Host-finlife_preview" if preview_origin else COOKIE

    def write_session_cookie(response, token, max_age):
        response.set_cookie(
            cookie_name, token, max_age=max_age, httponly=True,
            secure=bool(preview_origin), samesite="none" if preview_origin and not gateway_secret else "strict",
        )
        if preview_origin and not gateway_secret:
            # Python 3.12 does not expose Partitioned through http.cookies.
            response.headers["Set-Cookie"] += "; Partitioned"


    def clear_deleted_session(account_id):
        retained = [entry for entry in events if entry[0] != account_id]
        events.clear()
        events.extend(retained)
        response = Response(status_code=204)
        write_session_cookie(response, "", 0)
        return response

    async def maintain_periodically(stop):
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), timeout=3600)
            except TimeoutError:
                try:
                    await asyncio.to_thread(maintain, path, int(clock()))
                except (OSError, SQLAlchemyError):
                    LOGGER.warning("Local retention maintenance failed and will retry")

    @asynccontextmanager
    async def lifespan(_app):
        with database_lock(path):
            if local_retention:
                await asyncio.to_thread(maintain, path, int(clock()))
            stop = asyncio.Event()
            task = asyncio.create_task(maintain_periodically(stop)) if local_retention else None
            try:
                yield
            finally:
                stop.set()
                try:
                    if task is not None:
                        await task
                finally:
                    engine.dispose()

    app = FastAPI(
        title="FinLife Foundation", version="0.1.0", lifespan=lifespan,
        openapi_url="/api/openapi.json", docs_url=None, redoc_url=None,
    )

    # The M0 schema uses OpenAPI 3.0 constructs supported by the bundled UI.
    app.openapi_version = "3.0.3"

    @app.get("/api/docs", include_in_schema=False)
    def swagger_docs():
        return get_swagger_ui_html(
            openapi_url=app.openapi_url,
            title="FinLife Foundation API",
            swagger_js_url="/api/docs-assets/swagger-ui-bundle.js",
            swagger_css_url="/api/docs-assets/swagger-ui.css",
            swagger_favicon_url="/api/docs-assets/favicon-32x32.png",
            swagger_ui_parameters={"validatorUrl": None},
        )

    @app.get("/docs", include_in_schema=False)
    def redirect_docs():
        return RedirectResponse("/api/docs")

    app.mount("/api/docs-assets", StaticFiles(directory=swagger_ui_path), name="swagger-assets")

    def error(request, status):
        return JSONResponse(status_code=status, content={
            "code": f"http_{status}", "message": ERRORS.get(status, "Request failed"),
            "request_id": request.state.request_id,
        })

    @app.exception_handler(StarletteError)
    async def http_error(request, exc):
        return error(request, exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, _exc):
        return error(request, 422)

    @app.middleware("http")
    async def diagnostics(request, call_next):
        request.state.request_id = secrets.token_hex(12)
        api_request = request.url.path.startswith("/api/")
        if (gateway_secret and api_request and request.url.path != "/api/v1/health"
                and not secrets.compare_digest(
                    request.headers.get("x-finlife-gateway", "").encode(), gateway_secret.encode(),
                )):
            response = error(request, 403)
        else:
            try:
                response = await call_next(request)
            except Exception:
                response = error(request, 503)
        if api_request:
            if request.scope.get("route"):
                route = request.scope["route"].path
            else:
                route = "unmatched"
            entry = {"request_id": request.state.request_id, "operation": route,
                     "status": response.status_code}
            LOGGER.info("foundation request %s", entry)
            actor = getattr(request.state, "actor", None)
            if actor and not (route == "/api/v1/me/deletion-request/execute" and response.status_code == 204):
                events.append((actor, entry))
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    def identity(request: Request):
        token = request.cookies.get(cookie_name)
        if not token:
            raise HTTPException(401)
        with engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT account.id, username, csrf FROM session JOIN account "
                "ON account.id = session.account_id WHERE digest = ? AND expires > ?",
                (digest(token), int(clock())),
            ).first()
        if row is None:
            raise HTTPException(401)
        request.state.actor = row.id
        return {"id": row.id, "username": row.username, "csrf_token": row.csrf}

    @app.get("/api/v1/health")
    def health():
        try:
            with engine.connect() as connection:
                connection.exec_driver_sql("SELECT id FROM account LIMIT 1")
        except SQLAlchemyError:
            raise HTTPException(503) from None
        return {"status": "ok"}

    @app.post("/api/v1/auth/session")
    def login(credentials: Credentials, response: Response, request: Request):
        origin = request.headers.get("origin")
        expected_origin = preview_origin or str(request.base_url).rstrip("/")
        if (origin or preview_origin) and origin != expected_origin:
            raise HTTPException(403)
        username = credentials.username.strip().casefold()
        now = int(clock())
        key = digest(username)
        with engine.begin() as connection:
            connection.exec_driver_sql("DELETE FROM login_attempt WHERE expires <= ?", (now,))
            attempt = connection.exec_driver_sql(
                "INSERT INTO login_attempt VALUES (?, 1, ?) ON CONFLICT(key) "
                "DO UPDATE SET count = count + 1 RETURNING count",
                (key, now + 60),
            ).scalar_one()
            account = connection.exec_driver_sql(
                "SELECT * FROM account WHERE username = ? AND id NOT IN (SELECT account_id FROM former_member)", (username,),
            ).first()
        if attempt > throttle_limit:
            raise HTTPException(429)
        if not PASSWORDS.verify(credentials.password, account.password_hash if account else dummy_hash) or account is None:
            raise HTTPException(401)
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            if connection.exec_driver_sql("SELECT 1 FROM account WHERE id = ?", (account.id,)).first() is None:
                raise HTTPException(401)
            connection.exec_driver_sql("DELETE FROM login_attempt WHERE key = ?", (key,))
            connection.exec_driver_sql("DELETE FROM session WHERE expires <= ?", (now,))
            previous = request.cookies.get(cookie_name)
            if previous:
                connection.exec_driver_sql("DELETE FROM session WHERE digest = ?", (digest(previous),))
            connection.exec_driver_sql("INSERT INTO session VALUES (?, ?, ?, ?)",
                                       (digest(token), account.id, csrf, now + SESSION_SECONDS))
        write_session_cookie(response, token, SESSION_SECONDS)
        return {"id": account.id, "username": username, "csrf_token": csrf}

    @app.get("/api/v1/me")
    def me(request: Request):
        return identity(request)

    @app.delete("/api/v1/auth/session", status_code=204)
    def logout(request: Request, csrf_token: str = Header(default="", alias="X-CSRF-Token")):
        user = identity(request)
        if gateway_secret and request.headers.get("origin") != preview_origin:
            raise HTTPException(403)
        if not secrets.compare_digest(csrf_token.encode(),
                                      user["csrf_token"].encode()):
            raise HTTPException(403)
        with engine.begin() as connection:
            connection.exec_driver_sql("DELETE FROM session WHERE digest = ?",
                                       (digest(request.cookies[cookie_name]),))
        response = Response(status_code=204)
        write_session_cookie(response, "", 0)
        return response

    @app.get("/api/v1/synthetic/{owner_id}")
    def synthetic(owner_id: str, request: Request):
        if identity(request)["id"] != owner_id:
            raise HTTPException(404)
        return {"label": "Protected synthetic record"}

    @app.get("/api/v1/me/activity")
    def activity(request: Request):
        user = identity(request)
        return [entry for owner, entry in tuple(events) if owner == user["id"]]

    app.include_router(family_router(engine, identity, clock, preview_origin))
    app.include_router(family_dashboard_router(engine, identity, clock))
    app.include_router(account_controls_router(engine, identity, clock, preview_origin, path, clear_deleted_session, local_retention))
    app.include_router(planning_router(engine, identity, clock, preview_origin))
    app.include_router(inventory_router(engine, identity, clock, preview_origin))
    app.include_router(calendar_router(engine, identity, clock, preview_origin))
    app.include_router(forecast_router(engine, identity, clock, preview_origin))
    app.include_router(dashboard_router(engine, identity, clock))

    if static_dir and static_dir.is_dir():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
    return app


def configured_path():
    return Path(os.environ.get("FINLIFE_DB", "local/finlife.sqlite"))


def local_app():
    preview_origin = os.environ.get("FINLIFE_PREVIEW_ORIGIN")
    return create_app(
        configured_path(),
        static_dir=Path(__file__).resolve().parents[2] / "frontend" / "dist",
        preview_origin=preview_origin,
        gateway_secret=os.environ.get("FINLIFE_GATEWAY_SECRET"),
        local_retention=not preview_origin,
    )
