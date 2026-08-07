from uuid import UUID

from app.core.database import get_supabase_client, supabase_row
from app.services.local_store import (
    get_plaid_access_token as local_get_plaid_access_token,
    save_plaid_access_token as local_save_plaid_access_token,
)


def save_plaid_access_token(
    *,
    tenant_id: UUID,
    project_id: UUID,
    access_token: str,
    item_id: str,
    account_name: str,
) -> None:
    local_save_plaid_access_token(
        tenant_id=tenant_id,
        project_id=project_id,
        access_token=access_token,
        item_id=item_id,
        account_name=account_name,
    )

    client = get_supabase_client()
    if not client:
        return

    try:
        client.table("plaid_connections").upsert(
            {
                "tenant_id": str(tenant_id),
                "project_id": str(project_id),
                "item_id": item_id,
                "access_token": access_token,
                "account_name": account_name,
            },
            on_conflict="tenant_id,project_id",
        ).execute()
    except Exception:
        # Local store already saved; Supabase may need migration 005_plaid_projects.sql.
        pass


def get_plaid_access_token(tenant_id: UUID, project_id: UUID) -> dict | None:
    client = get_supabase_client()
    if client:
        try:
            result = (
                client.table("plaid_connections")
                .select("access_token, item_id, account_name, project_id, updated_at")
                .eq("tenant_id", str(tenant_id))
                .eq("project_id", str(project_id))
                .maybe_single()
                .execute()
            )
            row = supabase_row(result)
            if row:
                return row
        except Exception:
            # Table/column missing (migration not run) or transient Supabase error — use local store.
            pass

    return local_get_plaid_access_token(tenant_id, project_id)
