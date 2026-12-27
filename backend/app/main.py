import asyncio
import hashlib
import logging
import os
import secrets
import time
from collections import deque
from contextlib import asynccontextmanager, nullcontext
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError
from swagger_ui_bundle import swagger_ui_path
from starlette.exceptions import HTTPException as StarletteError

from .advanced import router as advanced_tools
from .planning import router as planning_tools
from .guidance import router as guidance_router
from .hosted_profiles import router as hosted_model_router
from .finance_versions import prune_versions
from .account_controls import account_controls_router
from .api_docs import install_docs
from .documents import documents_router
from .pricing import pricing_router
from .assistant import assistant_router
from .impact import impact_router
from .support import support_router
from .model_profiles import profiles_router
from .calendar_planning import calendar_router
from .dashboard import dashboard_router
from .families import family_router
from .family_dashboard import family_dashboard_router
from .family_planning import planning_router
from .forecast import forecast_router
from .inventory import inventory_router
from .local_retention import database_lock, maintain, prune_audit
from . import hosted_retention
from .storage import PASSWORDS, begin_write, configured_database, engine_for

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


def create_app(path, *, static_dir=None, throttle_limit=5, clock=time.time, preview_origin=None, local_retention=False):
    hosted = isinstance(path, URL)
    if hosted:
        origin = urlsplit(preview_origin or "")
        if (origin.scheme != "https" or not origin.hostname or origin.username is not None
                or origin.path or origin.query or origin.fragment):
            raise ValueError("PostgreSQL deployment requires an HTTPS FINLIFE_PUBLIC_ORIGIN")
    local_retention = local_retention and preview_origin is None and not hosted
    managed = hosted and bool(os.getenv("FINLIFE_DELETION_DSN"))
    engine = engine_for(path)
    dummy_hash = PASSWORDS.hash(secrets.token_urlsafe(32))
    events = deque(maxlen=100)
    cookie_name = "__Host-finlife_preview" if preview_origin else COOKIE

    def write_session_cookie(response, token, max_age):
        response.set_cookie(
            cookie_name, token, max_age=max_age, httponly=True,
            secure=bool(preview_origin), samesite="none" if preview_origin and not hosted else "strict",
        )
        if preview_origin and not hosted:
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
                    await asyncio.to_thread(prune_versions, engine, int(clock()))
                    if managed:
                        with engine.begin() as db:
                            prune_audit(db, int(clock()))
                    if local_retention:
                        await asyncio.to_thread(maintain, path, int(clock()))
                except (OSError, SQLAlchemyError):
                    LOGGER.warning("Local retention maintenance failed and will retry")

    @asynccontextmanager
    async def lifespan(_app):
        if hosted:
            await asyncio.to_thread(hosted_retention.startup, engine)
        with (nullcontext() if hosted else database_lock(path)):
            if local_retention:
                await asyncio.to_thread(maintain, path, int(clock()))
            await asyncio.to_thread(prune_versions, engine, int(clock()))
            stop = asyncio.Event()
            task = asyncio.create_task(maintain_periodically(stop))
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
        title="FinLife M1 and M2 API", version="1.0.0",
        description="Use a synthetic account on this origin. Sign in with POST /api/v1/auth/session. "
                    "For protected writes copy csrf_token from GET /api/v1/me into X-CSRF-Token. "
                    "Amounts suffixed _paise are integer paise. Dates use YYYY-MM-DD.", lifespan=lifespan,
        openapi_url="/api/openapi.json", docs_url=None, redoc_url=None,
    )

    # The offline Swagger UI supports OpenAPI 3.0.
    app.openapi_version = "3.0.3"

    @app.get("/api/docs", include_in_schema=False)
    def swagger_docs():
        return get_swagger_ui_html(
            openapi_url=app.openapi_url,
            title="FinLife M1 and M2 API",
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
        try:
            if managed:
                await asyncio.to_thread(hosted_retention.guard, engine)
            response = await call_next(request)
        except Exception:
            response = error(request, 503)
        if request.url.path.startswith("/api/"):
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
                "DO UPDATE SET count = login_attempt.count + 1 RETURNING count",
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
            begin_write(connection)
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
    app.include_router(account_controls_router(engine, identity, clock, preview_origin, path, clear_deleted_session, local_retention, managed))
    app.include_router(planning_router(engine, identity, clock, preview_origin))
    app.include_router(inventory_router(engine, identity, clock, preview_origin))
    app.include_router(calendar_router(engine, identity, clock, preview_origin))
    app.include_router(forecast_router(engine, identity, clock, preview_origin))
    app.include_router(guidance_router(engine, identity, clock, preview_origin))
    app.include_router(advanced_tools(engine, identity, clock, preview_origin))
    app.include_router(planning_tools(engine, identity, clock, preview_origin))
    app.include_router(dashboard_router(engine, identity, clock))
    app.include_router(documents_router(engine, identity, clock, preview_origin))
    app.include_router(pricing_router(engine, identity, clock, preview_origin))
    app.include_router(assistant_router(engine, identity, clock, preview_origin))
    app.include_router(impact_router(engine, identity, clock, preview_origin))
    app.include_router(support_router(engine, identity, clock, preview_origin, events))
    app.include_router(hosted_model_router(engine, identity, preview_origin))
    app.include_router(profiles_router(engine, identity, clock, preview_origin))
    install_docs(app, cookie_name, ERRORS)

    if static_dir and static_dir.is_dir():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
    return app


def configured_path():
    return configured_database()


def local_app():
    preview_origin = os.environ.get("FINLIFE_PUBLIC_ORIGIN") or os.environ.get("FINLIFE_PREVIEW_ORIGIN")
    return create_app(
        configured_path(),
        static_dir=Path(__file__).resolve().parents[2] / "frontend" / "dist",
        preview_origin=preview_origin,
        local_retention=not preview_origin,
    )
