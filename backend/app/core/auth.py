import base64
import json
from contextvars import ContextVar
from uuid import UUID

from fastapi import HTTPException
from starlette.requests import Request

from app.core.config import settings

DEV_TENANT_ID = UUID("00000000-0000-0000-0000-000000000001")

tenant_id_ctx: ContextVar[UUID | None] = ContextVar("tenant_id", default=None)

PUBLIC_PATHS = {"/health", "/health/supabase", "/docs", "/openapi.json", "/redoc"}


def is_auth_configured() -> bool:
    url = settings.supabase_url
    key = settings.supabase_anon_key
    if not url or not key:
        return False
    if "your-project" in url or key.startswith("your-"):
        return False
    return True


def get_tenant_id() -> UUID:
    tenant_id = tenant_id_ctx.get()
    if tenant_id is not None:
        return tenant_id
    if not is_auth_configured() and settings.environment == "development":
        return DEV_TENANT_ID
    raise HTTPException(status_code=401, detail="Not authenticated")


def _decode_jwt_sub(token: str) -> UUID:
    payload_segment = token.split(".")[1]
    padding = "=" * (-len(payload_segment) % 4)
    payload = json.loads(base64.urlsafe_b64decode(payload_segment + padding))
    return UUID(payload["sub"])


def resolve_tenant_from_token(token: str) -> UUID:
    try:
        if settings.supabase_url and settings.supabase_anon_key:
            from supabase import create_client

            client = create_client(settings.supabase_url, settings.supabase_anon_key)
            response = client.auth.get_user(token)
            if not response or not response.user:
                raise HTTPException(status_code=401, detail="Invalid token")
            return UUID(response.user.id)

        if settings.environment == "development":
            return _decode_jwt_sub(token)

        raise HTTPException(status_code=401, detail="Authentication not configured")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid token") from exc


async def auth_middleware(request: Request, call_next):
    # CORS preflight must pass through without a Bearer token
    if request.method == "OPTIONS":
        return await call_next(request)

    path = request.url.path
    if path in PUBLIC_PATHS or path.startswith("/health") or path.startswith("/mcp"):
        if path.startswith("/mcp") and is_auth_configured():
            from app.core.config import settings as app_settings

            if app_settings.mcp_tenant_id:
                tenant_id_ctx.set(UUID(app_settings.mcp_tenant_id))
            else:
                tenant_id_ctx.set(DEV_TENANT_ID)
        return await call_next(request)

    # SPA + static assets (production: frontend served from same origin)
    if request.method in ("GET", "HEAD") and not path.startswith("/api/"):
        return await call_next(request)

    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[7:]
        try:
            tenant_id_ctx.set(resolve_tenant_from_token(token))
        except HTTPException as exc:
            from starlette.responses import JSONResponse

            return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    elif is_auth_configured():
        return await _unauthorized_response()
    elif settings.environment == "development":
        tenant_id_ctx.set(DEV_TENANT_ID)
    else:
        return await _unauthorized_response()

    return await call_next(request)


async def _unauthorized_response():
    from starlette.responses import JSONResponse

    return JSONResponse(status_code=401, content={"detail": "Authentication required"})
