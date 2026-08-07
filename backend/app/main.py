from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1.extraction_routes import router
from app.core.auth import auth_middleware
from app.core.config import settings
from app.core.supabase_health import check_supabase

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


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.environment}


@app.get("/health/supabase")
async def health_supabase() -> dict:
    return check_supabase()
