from functools import lru_cache

from supabase import Client, create_client

from app.core.auth import get_tenant_id
from app.core.config import settings

__all__ = ["get_supabase_client", "get_tenant_id"]


@lru_cache
def get_supabase_client() -> Client | None:
    url = settings.supabase_url
    key = settings.supabase_service_role_key
    if not url or not key:
        return None
    if "your-project" in url or key.startswith("your-"):
        return None
    return create_client(url, key)
