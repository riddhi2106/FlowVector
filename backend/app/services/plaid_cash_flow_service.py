"""Sync Plaid transactions into project cash-flow analysis (bank-statement format)."""

from __future__ import annotations

from datetime import date, datetime
from uuid import NAMESPACE_DNS, UUID, uuid5

from app.core.auth import get_tenant_id
from app.core.config import settings
from app.models.extraction_schemas import DocumentType, ExtractionRunStatus, PlaidStatusResponse, PlaidSyncResult
from app.services.extraction_local_store import LocalDocument, LocalExtractionRun
from app.services.extraction_store import get_extraction_run, list_extraction_runs, persist_document, persist_extraction_run
from app.services.plaid_service import (
    PlaidNotConfiguredError,
    create_link_token,
    create_sandbox_public_token,
    exchange_public_token,
    fetch_all_transactions,
    fire_transactions_sync_webhook,
    seed_sandbox_transactions,
)
from app.services.plaid_store import get_plaid_access_token, save_plaid_access_token
from app.services.project_service import require_project


def _plaid_document_id(tenant_id: UUID, project_id: UUID) -> UUID:
    return uuid5(NAMESPACE_DNS, f"flowvector.plaid.{tenant_id}.{project_id}.document")


def _plaid_run_id(tenant_id: UUID, project_id: UUID) -> UUID:
    return uuid5(NAMESPACE_DNS, f"flowvector.plaid.{tenant_id}.{project_id}.run")


def _coerce_date(value) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _plaid_transactions_to_bank_data(
    *,
    transactions: list[dict],
    account_name: str,
    item_id: str,
) -> dict:
    records = []
    for txn in transactions:
        plaid_amount = float(txn.get("amount", 0))
        txn_date = _coerce_date(txn.get("date"))
        if not txn_date:
            continue
        records.append(
            {
                "transaction_date": txn_date.isoformat(),
                "description": txn.get("name") or txn.get("merchant_name") or "Plaid transaction",
                "amount": -plaid_amount,
                "external_id": txn.get("transaction_id") or txn.get("pending_transaction_id"),
            }
        )

    dates = [_coerce_date(r["transaction_date"]) for r in records if r.get("transaction_date")]
    dates = [d for d in dates if d is not None]
    period_start = min(dates).isoformat() if dates else None
    period_end = max(dates).isoformat() if dates else None

    return {
        "account_name": account_name,
        "institution": "Plaid",
        "period_start": period_start,
        "period_end": period_end,
        "opening_balance": None,
        "closing_balance": None,
        "transactions": records,
        "_meta": {
            "source": "plaid",
            "item_id": item_id,
            "synced_at": datetime.utcnow().isoformat(),
            "transaction_count": len(records),
        },
    }


def _find_plaid_run(tenant_id: UUID, project_id: UUID) -> LocalExtractionRun | None:
    run_id = _plaid_run_id(tenant_id, project_id)
    existing = get_extraction_run(run_id)
    if existing:
        return existing

    for run in list_extraction_runs(tenant_id, limit=200, project_id=project_id):
        meta = (run.extracted_data or {}).get("_meta") or {}
        if meta.get("source") == "plaid":
            return run
    return None


def get_plaid_status(project_id: UUID) -> PlaidStatusResponse:
    require_project(project_id)
    tenant_id = get_tenant_id()
    link = get_plaid_access_token(tenant_id, project_id)

    if not link:
        return PlaidStatusResponse(
            project_id=project_id,
            connected=False,
            configured=_is_plaid_configured(),
            sandbox_available=settings.plaid_env == "sandbox",
        )

    plaid_run = _find_plaid_run(tenant_id, project_id)
    meta = (plaid_run.extracted_data or {}).get("_meta") if plaid_run and plaid_run.extracted_data else {}
    synced_at = meta.get("synced_at")
    transaction_count = meta.get("transaction_count")

    return PlaidStatusResponse(
        project_id=project_id,
        connected=True,
        configured=True,
        sandbox_available=settings.plaid_env == "sandbox",
        account_name=link.get("account_name"),
        item_id=link.get("item_id"),
        last_synced_at=datetime.fromisoformat(synced_at) if synced_at else None,
        transaction_count=int(transaction_count) if transaction_count is not None else None,
    )


def _is_plaid_configured() -> bool:
    return bool(settings.plaid_client_id and settings.plaid_secret)


def create_project_link_token(project_id: UUID) -> str:
    require_project(project_id)
    tenant_id = get_tenant_id()
    return create_link_token(client_user_id=f"{tenant_id}:{project_id}")


def link_plaid_account(project_id: UUID, public_token: str, account_name: str) -> dict[str, str]:
    require_project(project_id)
    access_token, item_id = exchange_public_token(public_token)
    tenant_id = get_tenant_id()
    save_plaid_access_token(
        tenant_id=tenant_id,
        project_id=project_id,
        access_token=access_token,
        item_id=item_id,
        account_name=account_name,
    )
    return {"item_id": item_id, "message": "Bank account linked successfully."}


def sync_project_plaid(project_id: UUID, account_name: str | None = None) -> PlaidSyncResult:
    require_project(project_id)
    tenant_id = get_tenant_id()
    link = get_plaid_access_token(tenant_id, project_id)
    if not link:
        raise ValueError("No bank account linked for this project. Connect via Plaid Link first.")

    name = account_name or link.get("account_name") or "Plaid Account"
    raw_transactions = fetch_all_transactions(link["access_token"])
    if not raw_transactions:
        raise ValueError("Plaid returned no transactions for this account.")

    extracted_data = _plaid_transactions_to_bank_data(
        transactions=raw_transactions,
        account_name=name,
        item_id=link["item_id"],
    )

    doc_id = _plaid_document_id(tenant_id, project_id)
    run_id = _plaid_run_id(tenant_id, project_id)
    now = datetime.utcnow()

    document = LocalDocument(
        id=doc_id,
        tenant_id=tenant_id,
        project_id=project_id,
        filename=f"Plaid — {name}",
        mime_type="application/json",
        file_size=0,
        page_count=None,
        storage_path=None,
        extracted_text=None,
        created_at=now,
    )
    persist_document(document)

    run = LocalExtractionRun(
        id=run_id,
        tenant_id=tenant_id,
        project_id=project_id,
        document_id=doc_id,
        status=ExtractionRunStatus.COMPLETED,
        document_type=DocumentType.BANK_STATEMENT,
        detected_type=DocumentType.BANK_STATEMENT,
        type_confidence=1.0,
        schema_version="1.0.0",
        extracted_data=extracted_data,
        field_confidence=None,
        validation_errors=None,
        extraction_validated=True,
        error_message=None,
        started_at=now,
        completed_at=now,
    )
    persist_extraction_run(run)

    count = extracted_data["_meta"]["transaction_count"]
    return PlaidSyncResult(
        project_id=project_id,
        transaction_count=count,
        message=f"Synced {count} transactions from Plaid.",
        extraction_run_id=run_id,
    )


def sandbox_demo_sync(project_id: UUID, account_name: str = "Plaid Sandbox Checking") -> PlaidSyncResult:
    if settings.plaid_env != "sandbox":
        raise ValueError("Sandbox demo is only available when PLAID_ENV=sandbox.")

    require_project(project_id)
    public_token = create_sandbox_public_token()
    link_plaid_account(project_id, public_token, account_name)

    tenant_id = get_tenant_id()
    link = get_plaid_access_token(tenant_id, project_id)
    if not link:
        raise ValueError("Failed to store Plaid sandbox connection.")

    seed_sandbox_transactions(link["access_token"])
    fire_transactions_sync_webhook(link["access_token"])
    return sync_project_plaid(project_id, account_name)
