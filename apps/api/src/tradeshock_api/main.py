"""FastAPI application factory, middleware, error handlers, and /api/v1 routes."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_agent_runtime.embeddings import build_embedding_backend
from tradeshock_api.auth import LocalAuthProvider
from tradeshock_api.deps import (
    get_auth_context,
    get_db_handle,
    get_db_session,
    get_settings,
    require_min_role,
)
from tradeshock_api.observability import (
    configure_observability,
    correlation_id_var,
    get_logger,
    get_tracer,
    tenant_id_var,
)
from tradeshock_api.routes_connectors import router as connectors_router
from tradeshock_api.routes_context import router as context_router
from tradeshock_api.routes_lifecycle import router as lifecycle_router
from tradeshock_api.routes_ml import router as ml_router
from tradeshock_api.routes_monitoring import router as monitoring_router
from tradeshock_api.routes_reports import router as reports_router
from tradeshock_api.routes_supply_chain import router as supply_chain_router
from tradeshock_contracts.api import (
    AuthSessionResponse,
    ErrorResponse,
    HealthComponent,
    HealthResponse,
    LoginRequest,
    RegisterTenantRequest,
    RoleSummary,
    UserResponse,
)
from tradeshock_contracts.config import AppSettings, load_settings
from tradeshock_database.rate_limit import consume_rate_limit
from tradeshock_database.session import (
    DatabaseHandle,
    check_database_readiness,
    create_database_handle,
)
from tradeshock_domain.auth import AuthContext, Role, SessionTokenPair
from tradeshock_domain.errors import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationError,
)

logger = get_logger("tradeshock.api")
tracer = get_tracer("tradeshock.api")

RoleLiteral = Literal["owner", "admin", "analyst", "viewer"]


def _set_session_cookie(response: Response, settings: AppSettings, pair: SessionTokenPair) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=pair.session_token,
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
        max_age=settings.session_ttl_seconds,
        path="/",
    )


def _to_session_response(pair: SessionTokenPair) -> AuthSessionResponse:
    role_val: RoleLiteral = pair.user.membership.role.value
    return AuthSessionResponse(
        user=UserResponse(
            user_id=pair.user.user_id,
            email=pair.user.email,
            display_name=pair.user.display_name,
            tenant_id=pair.user.membership.tenant_id,
            tenant_name=pair.user.membership.tenant_name,
            role=role_val,
        ),
        access_token=pair.access_token,
        access_expires_at=pair.access_expires_at,
        session_expires_at=pair.session_expires_at,
    )


def _build_api_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1")

    @router.get("/health/live", response_model=HealthResponse, tags=["health"])
    async def health_live(
        settings: Annotated[AppSettings, Depends(get_settings)],
    ) -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=settings.service_name,
            environment=settings.environment.value,
            components=[],
        )

    @router.get("/health/ready", response_model=HealthResponse, tags=["health"])
    async def health_ready(
        response: Response,
        settings: Annotated[AppSettings, Depends(get_settings)],
        db_handle: Annotated[DatabaseHandle, Depends(get_db_handle)],
    ) -> HealthResponse:
        healthy, latency_ms, detail = await check_database_readiness(
            db_handle,
            timeout_seconds=settings.db_connect_timeout_seconds,
        )
        db_component = HealthComponent(
            name="database",
            status="healthy" if healthy else "unhealthy",
            latency_ms=latency_ms,
            detail=detail,
        )
        if not healthy:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return HealthResponse(
                status="unavailable",
                service=settings.service_name,
                environment=settings.environment.value,
                components=[db_component],
            )
        return HealthResponse(
            status="ok",
            service=settings.service_name,
            environment=settings.environment.value,
            components=[db_component],
        )

    @router.post(
        "/auth/register",
        response_model=AuthSessionResponse,
        status_code=status.HTTP_201_CREATED,
        tags=["auth"],
    )
    async def register_tenant(
        body: RegisterTenantRequest,
        request: Request,
        response: Response,
        settings: Annotated[AppSettings, Depends(get_settings)],
        session: Annotated[AsyncSession, Depends(get_db_session)],
    ) -> AuthSessionResponse:
        provider = LocalAuthProvider(session, settings)
        pair = await provider.register_tenant_owner(
            tenant_name=body.tenant_name,
            tenant_slug=body.tenant_slug,
            email=str(body.email),
            display_name=body.display_name,
            password=body.password,
            correlation_id=correlation_id_var.get(),
            ip_address=request.client.host if request.client else None,
        )
        _set_session_cookie(response, settings, pair)
        return _to_session_response(pair)

    @router.post("/auth/login", response_model=AuthSessionResponse, tags=["auth"])
    async def login(
        body: LoginRequest,
        request: Request,
        response: Response,
        settings: Annotated[AppSettings, Depends(get_settings)],
        session: Annotated[AsyncSession, Depends(get_db_session)],
    ) -> AuthSessionResponse:
        provider = LocalAuthProvider(session, settings)
        pair = await provider.authenticate_password(
            email=str(body.email),
            password=body.password,
            correlation_id=correlation_id_var.get(),
            ip_address=request.client.host if request.client else None,
        )
        _set_session_cookie(response, settings, pair)
        return _to_session_response(pair)

    @router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT, tags=["auth"])
    async def logout(
        response: Response,
        settings: Annotated[AppSettings, Depends(get_settings)],
        ctx: Annotated[AuthContext, Depends(get_auth_context)],
        session: Annotated[AsyncSession, Depends(get_db_session)],
    ) -> Response:
        provider = LocalAuthProvider(session, settings)
        await provider.revoke_session(
            session_id=ctx.session_id,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user_id,
            correlation_id=ctx.correlation_id,
        )
        response.delete_cookie(key=settings.session_cookie_name, path="/")
        response.status_code = status.HTTP_204_NO_CONTENT
        return response

    @router.get("/auth/me", response_model=UserResponse, tags=["auth"])
    async def current_user(
        ctx: Annotated[AuthContext, Depends(get_auth_context)],
    ) -> UserResponse:
        role_val: RoleLiteral = ctx.role.value
        return UserResponse(
            user_id=ctx.user_id,
            email=ctx.email,
            display_name=ctx.display_name or ctx.email.split("@", 1)[0],
            tenant_id=ctx.tenant_id,
            tenant_name=ctx.tenant_name,
            role=role_val,
        )

    @router.get("/auth/admin-check", response_model=RoleSummary, tags=["auth"])
    async def admin_check(
        ctx: Annotated[AuthContext, Depends(require_min_role(Role.ADMIN))],
    ) -> RoleSummary:
        return RoleSummary(
            tenant_id=ctx.tenant_id,
            role=ctx.role.value,
            message="Admin permission verified.",
        )

    return router


def _register_error_handlers(app: FastAPI) -> None:
    def _error_response(status_code: int, exc: DomainError) -> JSONResponse:
        payload = ErrorResponse(
            error_code=exc.code,
            message=exc.message,
            correlation_id=correlation_id_var.get(),
        )
        return JSONResponse(status_code=status_code, content=payload.model_dump())

    @app.exception_handler(AuthenticationError)
    async def handle_auth(_req: Request, exc: AuthenticationError) -> JSONResponse:
        return _error_response(status.HTTP_401_UNAUTHORIZED, exc)

    @app.exception_handler(AuthorizationError)
    async def handle_authz(_req: Request, exc: AuthorizationError) -> JSONResponse:
        return _error_response(status.HTTP_403_FORBIDDEN, exc)

    @app.exception_handler(NotFoundError)
    async def handle_not_found(_req: Request, exc: NotFoundError) -> JSONResponse:
        return _error_response(status.HTTP_404_NOT_FOUND, exc)

    @app.exception_handler(ConflictError)
    async def handle_conflict(_req: Request, exc: ConflictError) -> JSONResponse:
        return _error_response(status.HTTP_409_CONFLICT, exc)

    @app.exception_handler(ValidationError)
    async def handle_validation(_req: Request, exc: ValidationError) -> JSONResponse:
        return _error_response(status.HTTP_400_BAD_REQUEST, exc)

    @app.exception_handler(Exception)
    async def handle_unhandled(_req: Request, _exc: Exception) -> JSONResponse:
        logger.error("unhandled_exception")
        payload = ErrorResponse(
            error_code="internal_error",
            message="An unexpected error occurred.",
            correlation_id=correlation_id_var.get(),
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(),
        )


def create_app(
    *,
    settings: AppSettings | None = None,
    db_handle: DatabaseHandle | None = None,
) -> FastAPI:
    """Create and configure the TradeShock FastAPI application."""
    cfg = settings or load_settings()
    configure_observability(cfg)
    owned_db = db_handle is None
    handle = db_handle or create_database_handle(
        cfg.async_database_url,
        echo=cfg.db_echo,
        connect_timeout_seconds=cfg.db_connect_timeout_seconds,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info("api_starting", service=cfg.service_name, environment=cfg.environment.value)
        try:
            yield
        finally:
            if owned_db:
                await handle.dispose()
            logger.info("api_stopped", service=cfg.service_name)

    application = FastAPI(
        title="TradeShock API",
        version="0.1.0",
        description="Proactive supply-chain disruption decision intelligence API",
        lifespan=lifespan,
    )
    application.state.settings = cfg
    application.state.db_handle = handle
    application.state.embedding_backend = build_embedding_backend(cfg)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Correlation-ID", "Idempotency-Key"],
    )

    auth_buckets: dict[str, deque[float]] = defaultdict(deque)
    max_auth_attempts = 30
    auth_window_seconds = 60.0

    def _allow_in_memory(bucket_key: str) -> bool:
        now_mono = time.monotonic()
        bucket = auth_buckets[bucket_key]
        while bucket and now_mono - bucket[0] > auth_window_seconds:
            bucket.popleft()
        if len(bucket) >= max_auth_attempts:
            return False
        bucket.append(now_mono)
        return True

    @application.middleware("http")
    async def correlation_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming_id = request.headers.get("X-Correlation-ID", "").strip()
        corr_id = incoming_id[:128] if incoming_id else str(uuid4())
        corr_token = correlation_id_var.set(corr_id)
        tenant_token = tenant_id_var.set(None)
        try:
            if request.url.path in {"/api/v1/auth/login", "/api/v1/auth/register"}:
                client_ip = request.client.host if request.client else "unknown"
                bucket_key = f"{client_ip}:{request.url.path}"
                allowed = True
                if cfg.async_database_url.startswith("postgresql"):
                    try:
                        async with handle.session_factory() as rl_session:
                            allowed = await consume_rate_limit(
                                rl_session,
                                bucket_key=bucket_key,
                                max_attempts=max_auth_attempts,
                                window_seconds=int(auth_window_seconds),
                            )
                    except Exception:
                        logger.warning("rate_limit_db_fallback", bucket_key=bucket_key)
                        allowed = _allow_in_memory(bucket_key)
                else:
                    allowed = _allow_in_memory(bucket_key)
                if not allowed:
                    err_body = ErrorResponse(
                        error_code="rate_limited",
                        message="Too many authentication attempts. Retry shortly.",
                        correlation_id=corr_id,
                    )
                    resp_429 = JSONResponse(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        content=err_body.model_dump(),
                    )
                    resp_429.headers["X-Correlation-ID"] = corr_id
                    resp_429.headers["X-Content-Type-Options"] = "nosniff"
                    return resp_429

            with tracer.start_as_current_span(f"{request.method} {request.url.path}"):
                response = await call_next(request)
                response.headers["X-Correlation-ID"] = corr_id
                response.headers["X-Content-Type-Options"] = "nosniff"
                response.headers["X-Frame-Options"] = "DENY"
                response.headers["Referrer-Policy"] = "no-referrer"
                response.headers["Cache-Control"] = "no-store"
                response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
                if cfg.environment.value == "production":
                    response.headers["Strict-Transport-Security"] = (
                        "max-age=31536000; includeSubDomains"
                    )
                logger.info(
                    "http_request",
                    method=request.method,
                    path=request.url.path,
                    status_code=response.status_code,
                )
                return response
        finally:
            correlation_id_var.reset(corr_token)
            tenant_id_var.reset(tenant_token)

    _register_error_handlers(application)
    application.include_router(_build_api_router())
    application.include_router(supply_chain_router)
    application.include_router(context_router)
    application.include_router(connectors_router)
    application.include_router(monitoring_router)
    application.include_router(ml_router)
    application.include_router(reports_router)
    application.include_router(lifecycle_router)
    return application


app = create_app()
