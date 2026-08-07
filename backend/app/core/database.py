from functools import lru_cache

from supabase import Client, create_client

from app.core.auth import get_tenant_id
from app.core.config import settings

__all__ = ["get_supabase_client", "get_tenant_id", "supabase_row", "supabase_rows"]


def supabase_row(result) -> dict | None:
    """Return a single row from a Supabase execute() result, or None."""
    if result is None:
        return None
    data = getattr(result, "data", None)
    if data is None:
        return None
    if isinstance(data, list):
        return data[0] if data else None
    return data


def supabase_rows(result) -> list:
    """Return rows from a Supabase execute() result."""
    if result is None:
        return []
    return getattr(result, "data", None) or []


@lru_cache
def get_supabase_client() -> Client | None:
    url = settings.supabase_url
    key = settings.supabase_service_role_key
    if not url or not key:
        return None
    if "your-project" in url or key.startswith("your-"):
        return None
    return create_client(url, key)
