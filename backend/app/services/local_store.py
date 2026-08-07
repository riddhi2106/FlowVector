"""In-memory store for local development when Supabase is not configured."""

from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import UUID

import pandas as pd

from app.core.state_machine import AnalysisRunStatus


@dataclass
class LocalAccount:
    id: UUID
    tenant_id: UUID
    name: str


@dataclass
class LocalSnapshot:
    id: UUID
    tenant_id: UUID
    source: str
    transaction_count: int
    date_range_start: date | None
    date_range_end: date | None
    quality_score: float
    metadata: dict


@dataclass
class LocalAnalysisRun:
    id: UUID
    tenant_id: UUID
    snapshot_id: UUID
    status: AnalysisRunStatus
    model_versions: dict
    metrics: dict | None = None
    forecast: dict | None = None
    anomalies: list | None = None
    recurring_expenses: list | None = None
    narrative: str | None = None
    narrative_validated: bool | None = None
    validation_errors: list | None = None
    error_message: str | None = None
    started_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None


_store: dict[str, object] = {
    "accounts": {},
    "transactions": {},
    "snapshots": {},
    "analysis_runs": {},
    "plaid_links": {},
}


def save_ingest_result(
    *,
    snapshot_id: UUID,
    tenant_id: UUID,
    account_id: UUID,
    account_name: str,
    normalized: pd.DataFrame,
    quality_score: float,
    gaps: list[str],
    duplicate_count: int,
    filename: str,
    raw_content: bytes,
    source: str = "csv",
) -> None:
    accounts: dict = _store["accounts"]  # type: ignore[assignment]
    transactions: dict = _store["transactions"]  # type: ignore[assignment]
    snapshots: dict = _store["snapshots"]  # type: ignore[assignment]

    accounts[str(account_id)] = LocalAccount(id=account_id, tenant_id=tenant_id, name=account_name)
    transactions[str(snapshot_id)] = normalized.to_dict(orient="records")

    date_start = normalized["transaction_date"].min() if not normalized.empty else None
    date_end = normalized["transaction_date"].max() if not normalized.empty else None

    snapshots[str(snapshot_id)] = LocalSnapshot(
        id=snapshot_id,
        tenant_id=tenant_id,
        source=source,
        transaction_count=len(normalized),
        date_range_start=date_start,
        date_range_end=date_end,
        quality_score=quality_score,
        metadata={"gaps": gaps, "duplicates_found": duplicate_count, "filename": filename},
    )
    _store[f"raw:{snapshot_id}"] = raw_content


def get_snapshot(snapshot_id: UUID) -> LocalSnapshot | None:
    snapshots: dict = _store["snapshots"]  # type: ignore[assignment]
    return snapshots.get(str(snapshot_id))


def get_transactions_for_snapshot(snapshot_id: UUID) -> list[dict]:
    transactions: dict = _store["transactions"]  # type: ignore[assignment]
    return transactions.get(str(snapshot_id), [])


def save_analysis_run(run: LocalAnalysisRun) -> None:
    runs: dict = _store["analysis_runs"]  # type: ignore[assignment]
    runs[str(run.id)] = run


def get_analysis_run(run_id: UUID) -> LocalAnalysisRun | None:
    runs: dict = _store["analysis_runs"]  # type: ignore[assignment]
    return runs.get(str(run_id))


def get_latest_completed_run(tenant_id: UUID) -> LocalAnalysisRun | None:
    runs: dict = _store["analysis_runs"]  # type: ignore[assignment]
    completed = [
        r
        for r in runs.values()
        if isinstance(r, LocalAnalysisRun)
        and r.tenant_id == tenant_id
        and r.status == AnalysisRunStatus.COMPLETED
    ]
    if not completed:
        return None
    return max(completed, key=lambda r: r.completed_at or r.started_at)


def list_analysis_runs(tenant_id: UUID, limit: int = 50) -> list[LocalAnalysisRun]:
    runs: dict = _store["analysis_runs"]  # type: ignore[assignment]
    tenant_runs = [
        r
        for r in runs.values()
        if isinstance(r, LocalAnalysisRun) and r.tenant_id == tenant_id
    ]
    tenant_runs.sort(key=lambda r: r.started_at, reverse=True)
    return tenant_runs[:limit]


def save_plaid_access_token(
    *,
    tenant_id: UUID,
    project_id: UUID,
    access_token: str,
    item_id: str,
    account_name: str,
) -> None:
    links: dict = _store["plaid_links"]  # type: ignore[assignment]
    links[f"{tenant_id}:{project_id}"] = {
        "access_token": access_token,
        "item_id": item_id,
        "account_name": account_name,
        "project_id": str(project_id),
    }


def get_plaid_access_token(tenant_id: UUID, project_id: UUID) -> dict | None:
    links: dict = _store["plaid_links"]  # type: ignore[assignment]
    return links.get(f"{tenant_id}:{project_id}")
