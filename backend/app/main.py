from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1.extraction_routes import router
from app.core.auth import auth_middleware
from app.core.config import settings
from app.core.supabase_health import check_supabase
from app.mcp.server import mcp_http_app
from app.services.llm_service import active_llm_provider, is_google_llm_configured

STATIC_ROOT = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(
    title="FlowVector API",
    description="Document intelligence platform — extract structured data from PDFs and images",
    version="0.1.0",
)

# Auth runs after CORS (last added = outermost). CORS must answer OPTIONS before auth.
app.add_middleware(BaseHTTPMiddleware, dispatch=auth_middleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.mount("/mcp", mcp_http_app)


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "environment": settings.environment,
        "llm_provider": active_llm_provider(),
        "gemma_model": settings.gemma_model if is_google_llm_configured() else settings.ollama_model,
        "mcp_endpoint": "/mcp",
        "frontend": STATIC_ROOT.is_dir(),
    }


@app.get("/health/supabase")
async def health_supabase() -> dict:
    return check_supabase()


def _mount_frontend() -> None:
    if not STATIC_ROOT.is_dir():
        @app.get("/", include_in_schema=False)
        async def api_root() -> dict:
            return {
                "service": "FlowVector API",
                "docs": "/docs",
                "health": "/health",
                "api": "/api/v1",
                "hint": "Host the React app on Vercel; set BACKEND_URL or VITE_API_URL to this host.",
            }
        return

    assets_dir = STATIC_ROOT / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    async def serve_index() -> FileResponse:
        return FileResponse(STATIC_ROOT / "index.html")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str) -> FileResponse:
        blocked_prefixes = ("api/", "mcp/", "health", "docs", "openapi.json", "redoc")
        if full_path.startswith(blocked_prefixes) or full_path in blocked_prefixes:
            raise HTTPException(status_code=404, detail="Not found")
        candidate = STATIC_ROOT / full_path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(STATIC_ROOT / "index.html")


_mount_frontend()
