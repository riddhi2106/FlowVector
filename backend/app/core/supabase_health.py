from app.core.config import settings
from app.core.database import get_supabase_client

REQUIRED_TABLES = (
    "accounts",
    "transactions",
    "data_snapshots",
    "analysis_runs",
    "plaid_connections",
)


def check_supabase() -> dict:
    if not settings.supabase_url or not settings.supabase_service_role_key:
        return {"configured": False, "connected": False, "message": "Supabase env vars missing"}

    if "your-project" in settings.supabase_url or settings.supabase_service_role_key.startswith("your-"):
        return {
            "configured": False,
            "connected": False,
            "message": "Placeholder Supabase credentials detected — update .env with real values",
        }

    client = get_supabase_client()
    if not client:
        return {"configured": True, "connected": False, "message": "Failed to create Supabase client"}

    tables: dict[str, str] = {}
    for table in REQUIRED_TABLES:
        try:
            client.table(table).select("*", count="exact").limit(1).execute()
            tables[table] = "ok"
        except Exception as exc:
            tables[table] = str(exc)[:120]

    bucket_status = "unknown"
    try:
        client.storage.get_bucket(settings.supabase_storage_bucket)
        bucket_status = "ok"
    except Exception as exc:
        bucket_status = f"missing or inaccessible: {str(exc)[:120]}"

    connected = all(status == "ok" for status in tables.values()) and bucket_status == "ok"
    return {
        "configured": True,
        "connected": connected,
        "tables": tables,
        "storage_bucket": settings.supabase_storage_bucket,
        "bucket_status": bucket_status,
        "message": "Supabase ready" if connected else "Supabase reachable but setup incomplete",
    }
