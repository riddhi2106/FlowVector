from uuid import UUID

from app.core.database import get_supabase_client
from app.services.local_store import (
    get_plaid_access_token as local_get_plaid_access_token,
    save_plaid_access_token as local_save_plaid_access_token,
)


def save_plaid_access_token(
    *,
    tenant_id: UUID,
    access_token: str,
    item_id: str,
    account_name: str,
) -> None:
    local_save_plaid_access_token(
        tenant_id=tenant_id,
        access_token=access_token,
        item_id=item_id,
        account_name=account_name,
    )

    client = get_supabase_client()
    if not client:
        return

    client.table("plaid_connections").upsert(
        {
            "tenant_id": str(tenant_id),
            "item_id": item_id,
            "access_token": access_token,
            "account_name": account_name,
        },
        on_conflict="tenant_id",
    ).execute()


def get_plaid_access_token(tenant_id: UUID) -> dict | None:
    client = get_supabase_client()
    if client:
        result = (
            client.table("plaid_connections")
            .select("access_token, item_id, account_name")
            .eq("tenant_id", str(tenant_id))
            .maybe_single()
            .execute()
        )
        if result.data:
            return result.data

    return local_get_plaid_access_token(tenant_id)
