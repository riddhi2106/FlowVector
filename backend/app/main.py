from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1.extraction_routes import router
from app.core.auth import auth_middleware
from app.core.config import settings
from app.core.supabase_health import check_supabase
from app.mcp.server import mcp_http_app
from app.services.llm_service import active_llm_provider, is_google_llm_configured

app = FastAPI(
    title="FlowVector API",
    description="Document intelligence platform — extract structured data from PDFs and images",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(BaseHTTPMiddleware, dispatch=auth_middleware)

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
    }


@app.get("/health/supabase")
async def health_supabase() -> dict:
    return check_supabase()
