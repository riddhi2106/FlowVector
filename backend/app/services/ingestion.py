import io

import pandas as pd
from fastapi import UploadFile

from app.models.schemas import ColumnMapping, IngestResponse
from app.services.ledger import persist_normalized_ledger


STANDARD_COLUMNS = ColumnMapping(date="Date", description="Description", amount="Amount")


def _normalize_dataframe(df: pd.DataFrame, mapping: ColumnMapping) -> pd.DataFrame:
    rename_map = {
        mapping.date: "transaction_date",
        mapping.description: "description",
        mapping.amount: "amount",
    }
    missing = [src for src in rename_map if src not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    normalized = df.rename(columns=rename_map)[list(rename_map.values())].copy()
    normalized["transaction_date"] = pd.to_datetime(
        normalized["transaction_date"], errors="coerce"
    ).dt.date
    normalized["description"] = normalized["description"].astype(str).str.strip()
    normalized["amount"] = pd.to_numeric(normalized["amount"], errors="coerce")

    normalized = normalized.dropna(subset=["transaction_date", "amount"])
    return normalized


async def ingest_csv(
    file: UploadFile,
    account_name: str,
    column_mapping: ColumnMapping | None = None,
) -> IngestResponse:
    mapping = column_mapping or STANDARD_COLUMNS
    content = await file.read()
    df = pd.read_csv(io.BytesIO(content))
    normalized = _normalize_dataframe(df, mapping)

    return persist_normalized_ledger(
        normalized=normalized,
        account_name=account_name,
        source="csv",
        provider="csv",
        raw_payload=content,
        filename=file.filename or "upload.csv",
    )
