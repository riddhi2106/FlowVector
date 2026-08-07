import json
from uuid import UUID

import pandas as pd

from app.core.auth import get_tenant_id
from app.models.schemas import IngestResponse
from app.services.ledger import persist_normalized_ledger
from app.services.plaid_store import get_plaid_access_token, save_plaid_access_token
from app.services.plaid_service import (
    PlaidNotConfiguredError,
    create_sandbox_public_token,
    exchange_public_token,
    fetch_all_transactions,
    fire_transactions_sync_webhook,
    seed_sandbox_transactions,
)


def _plaid_to_canonical(transactions: list[dict]) -> pd.DataFrame:
    """Map Plaid transactions to canonical ledger (positive=inflow, negative=outflow)."""
    records = []
    for txn in transactions:
        plaid_amount = float(txn.get("amount", 0))
        records.append(
            {
                "transaction_date": txn.get("date"),
                "description": txn.get("name") or txn.get("merchant_name") or "Plaid transaction",
                "amount": -plaid_amount,
                "external_id": txn.get("transaction_id") or txn.get("pending_transaction_id"),
            }
        )

    df = pd.DataFrame(records)
    if df.empty:
        return df

    df["transaction_date"] = pd.to_datetime(df["transaction_date"]).dt.date
    df["amount"] = pd.to_numeric(df["amount"])
    df["description"] = df["description"].astype(str).str.strip()
    df = df.dropna(subset=["transaction_date", "amount", "external_id"])
    return df


def store_public_token(public_token: str, account_name: str, project_id: UUID) -> dict[str, str]:
    access_token, item_id = exchange_public_token(public_token)
    tenant_id = get_tenant_id()
    save_plaid_access_token(
        tenant_id=tenant_id,
        project_id=project_id,
        access_token=access_token,
        item_id=item_id,
        account_name=account_name,
    )
    return {"item_id": item_id, "message": "Plaid account linked successfully."}


def sync_plaid_transactions(project_id: UUID, account_name: str | None = None) -> IngestResponse:
    tenant_id = get_tenant_id()
    link = get_plaid_access_token(tenant_id, project_id)
    if not link:
        raise ValueError("No Plaid account linked. Connect via Plaid Link or sandbox demo first.")

    name = account_name or link.get("account_name") or "Plaid Account"
    raw_transactions = fetch_all_transactions(link["access_token"])
    normalized = _plaid_to_canonical(raw_transactions)

    if normalized.empty:
        raise ValueError("Plaid returned no transactions for this account.")

    return persist_normalized_ledger(
        normalized=normalized,
        account_name=name,
        source="plaid",
        provider="plaid",
        external_account_id=link.get("item_id"),
        raw_payload=json.dumps(raw_transactions, default=str).encode(),
        filename="plaid_transactions.json",
        metadata_extra={"item_id": link.get("item_id"), "provider": "plaid"},
    )


def sandbox_demo_sync(account_name: str = "Plaid Sandbox Checking", project_id: UUID | None = None) -> IngestResponse:
    if project_id is None:
        raise ValueError("project_id is required")
    public_token = create_sandbox_public_token()
    store_public_token(public_token, account_name, project_id)
    link = get_plaid_access_token(get_tenant_id(), project_id)
    if not link:
        raise ValueError("Failed to store Plaid sandbox connection.")
    seed_sandbox_transactions(link["access_token"])
    fire_transactions_sync_webhook(link["access_token"])
    return sync_plaid_transactions(project_id, account_name)
