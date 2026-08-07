"""Shared canonical ledger persistence for CSV and Plaid ingestion."""

import json
from datetime import date
from uuid import UUID, uuid4

import pandas as pd

from app.core.config import settings
from app.core.database import get_supabase_client, get_tenant_id
from app.models.schemas import IngestResponse
from app.services.normalization import compute_quality_score, detect_duplicates, detect_missing_periods, transaction_hash


def normalized_from_records(records: list[dict]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=["transaction_date", "description", "amount", "external_id", "is_duplicate"])
    df = pd.DataFrame(records)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"]).dt.date
    df["amount"] = pd.to_numeric(df["amount"])
    df["description"] = df["description"].astype(str).str.strip()
    if "external_id" not in df.columns:
        df["external_id"] = df.apply(transaction_hash, axis=1)
    if "is_duplicate" not in df.columns:
        df["is_duplicate"] = False
    return df


def persist_normalized_ledger(
    *,
    normalized: pd.DataFrame,
    account_name: str,
    source: str,
    provider: str,
    account_id: UUID | None = None,
    external_account_id: str | None = None,
    raw_payload: bytes | None = None,
    filename: str | None = None,
    metadata_extra: dict | None = None,
) -> IngestResponse:
    normalized, duplicate_count = detect_duplicates(normalized)

    tenant_id = get_tenant_id()
    snapshot_id = uuid4()
    account_id = account_id or uuid4()

    date_start: date | None = normalized["transaction_date"].min() if not normalized.empty else None
    date_end: date | None = normalized["transaction_date"].max() if not normalized.empty else None
    quality_score = compute_quality_score(normalized, duplicate_count)
    gaps = detect_missing_periods(normalized["transaction_date"])
    metadata = {"gaps": gaps, "duplicates_found": duplicate_count, **(metadata_extra or {})}
    if filename:
        metadata["filename"] = filename

    client = get_supabase_client()
    if client:
        storage_path = None
        if raw_payload is not None:
            storage_path = f"{tenant_id}/{snapshot_id}/{filename or f'{source}.json'}"
            content_type = "text/csv" if (filename or "").endswith(".csv") else "application/json"
            try:
                client.storage.from_(settings.supabase_storage_bucket).upload(
                    storage_path,
                    raw_payload,
                    {"content-type": content_type},
                )
            except Exception:
                storage_path = None

        client.table("accounts").upsert(
            {
                "id": str(account_id),
                "tenant_id": str(tenant_id),
                "name": account_name,
                "provider": provider,
                "external_id": external_account_id or str(account_id),
            },
            on_conflict="tenant_id,external_id,provider",
        ).execute()

        rows = [
            {
                "tenant_id": str(tenant_id),
                "account_id": str(account_id),
                "transaction_date": row["transaction_date"].isoformat(),
                "description": row["description"],
                "amount": float(row["amount"]),
                "external_id": row["external_id"],
                "source": source,
                "raw_payload_id": str(snapshot_id),
                "is_duplicate": bool(row["is_duplicate"]),
            }
            for _, row in normalized.iterrows()
        ]
        if rows:
            client.table("transactions").upsert(
                rows, on_conflict="tenant_id,account_id,external_id,source"
            ).execute()

        client.table("data_snapshots").insert(
            {
                "id": str(snapshot_id),
                "tenant_id": str(tenant_id),
                "source": source,
                "storage_path": storage_path,
                "transaction_count": len(normalized),
                "date_range_start": date_start.isoformat() if date_start else None,
                "date_range_end": date_end.isoformat() if date_end else None,
                "quality_score": quality_score,
                "metadata": metadata,
            }
        ).execute()

        from app.services.local_store import save_ingest_result

        save_ingest_result(
            snapshot_id=snapshot_id,
            tenant_id=tenant_id,
            account_id=account_id,
            account_name=account_name,
            normalized=normalized,
            quality_score=quality_score,
            gaps=gaps,
            duplicate_count=duplicate_count,
            filename=filename or f"{source}.json",
            raw_content=raw_payload or json.dumps(metadata).encode(),
            source=source,
        )
    else:
        from app.services.local_store import save_ingest_result

        save_ingest_result(
            snapshot_id=snapshot_id,
            tenant_id=tenant_id,
            account_id=account_id,
            account_name=account_name,
            normalized=normalized,
            quality_score=quality_score,
            gaps=gaps,
            duplicate_count=duplicate_count,
            filename=filename or f"{source}.json",
            raw_content=raw_payload or json.dumps(metadata).encode(),
            source=source,
        )

    message = (
        "Plaid transactions synced into canonical ledger."
        if source == "plaid"
        else "CSV ingested and normalized into canonical ledger."
    )

    return IngestResponse(
        snapshot_id=snapshot_id,
        transaction_count=len(normalized),
        date_range_start=date_start,
        date_range_end=date_end,
        quality_score=quality_score,
        duplicates_found=duplicate_count,
        message=message,
    )
