"""Unified data access: Supabase when configured, in-memory local store otherwise."""

from datetime import date, datetime
from uuid import UUID

from app.core.database import get_supabase_client, get_tenant_id
from app.core.state_machine import AnalysisRunStatus
from app.services.local_store import (
    LocalAnalysisRun,
    LocalSnapshot,
    get_analysis_run as local_get_analysis_run,
    get_latest_completed_run as local_get_latest_completed_run,
    list_analysis_runs as local_list_analysis_runs,
    get_snapshot as local_get_snapshot,
    get_transactions_for_snapshot as local_get_transactions,
    save_analysis_run as local_save_analysis_run,
    save_ingest_result,
)


def _parse_date(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(value[:10])


def _row_to_snapshot(row: dict) -> LocalSnapshot:
    return LocalSnapshot(
        id=UUID(row["id"]),
        tenant_id=UUID(row["tenant_id"]),
        source=row["source"],
        transaction_count=row["transaction_count"],
        date_range_start=_parse_date(row.get("date_range_start")),
        date_range_end=_parse_date(row.get("date_range_end")),
        quality_score=float(row["quality_score"]) if row.get("quality_score") is not None else 0.0,
        metadata=row.get("metadata") or {},
    )


def _row_to_analysis_run(row: dict) -> LocalAnalysisRun:
    return LocalAnalysisRun(
        id=UUID(row["id"]),
        tenant_id=UUID(row["tenant_id"]),
        snapshot_id=UUID(row["snapshot_id"]),
        status=AnalysisRunStatus(row["status"]),
        model_versions=row.get("model_versions") or {},
        metrics=row.get("metrics"),
        forecast=row.get("forecast"),
        anomalies=row.get("anomalies"),
        recurring_expenses=row.get("recurring_expenses"),
        narrative=row.get("narrative"),
        narrative_validated=row.get("narrative_validated"),
        validation_errors=row.get("validation_errors"),
        error_message=row.get("error_message"),
        started_at=datetime.fromisoformat(row["started_at"].replace("Z", "+00:00"))
        if row.get("started_at")
        else datetime.utcnow(),
        completed_at=datetime.fromisoformat(row["completed_at"].replace("Z", "+00:00"))
        if row.get("completed_at")
        else None,
    )


def _supabase_snapshot(snapshot_id: UUID) -> LocalSnapshot | None:
    client = get_supabase_client()
    if not client:
        return None

    result = (
        client.table("data_snapshots")
        .select("*")
        .eq("id", str(snapshot_id))
        .eq("tenant_id", str(get_tenant_id()))
        .maybe_single()
        .execute()
    )
    if not result.data:
        return None
    return _row_to_snapshot(result.data)


def _supabase_transactions(snapshot_id: UUID) -> list[dict]:
    client = get_supabase_client()
    if not client:
        return []

    result = (
        client.table("transactions")
        .select("transaction_date, description, amount, is_duplicate")
        .eq("raw_payload_id", str(snapshot_id))
        .eq("tenant_id", str(get_tenant_id()))
        .execute()
    )
    return result.data or []


def _supabase_analysis_run(run_id: UUID) -> LocalAnalysisRun | None:
    client = get_supabase_client()
    if not client:
        return None

    result = (
        client.table("analysis_runs")
        .select("*")
        .eq("id", str(run_id))
        .eq("tenant_id", str(get_tenant_id()))
        .maybe_single()
        .execute()
    )
    if not result.data:
        return None
    return _row_to_analysis_run(result.data)


def _supabase_latest_completed_run(tenant_id: UUID) -> LocalAnalysisRun | None:
    client = get_supabase_client()
    if not client:
        return None

    result = (
        client.table("analysis_runs")
        .select("*")
        .eq("tenant_id", str(tenant_id))
        .eq("status", AnalysisRunStatus.COMPLETED.value)
        .order("completed_at", desc=True)
        .limit(1)
        .execute()
    )
    if not result.data:
        return None
    return _row_to_analysis_run(result.data[0])


def _supabase_list_analysis_runs(tenant_id: UUID, limit: int) -> list[LocalAnalysisRun]:
    client = get_supabase_client()
    if not client:
        return []

    result = (
        client.table("analysis_runs")
        .select("*")
        .eq("tenant_id", str(tenant_id))
        .order("started_at", desc=True)
        .limit(limit)
        .execute()
    )
    return [_row_to_analysis_run(row) for row in (result.data or [])]


def get_snapshot(snapshot_id: UUID) -> LocalSnapshot | None:
    if get_supabase_client():
        remote = _supabase_snapshot(snapshot_id)
        if remote:
            return remote
    return local_get_snapshot(snapshot_id)


def get_transactions_for_snapshot(snapshot_id: UUID) -> list[dict]:
    if get_supabase_client():
        remote = _supabase_transactions(snapshot_id)
        if remote:
            return remote
    return local_get_transactions(snapshot_id)


def save_analysis_run(run: LocalAnalysisRun) -> None:
    local_save_analysis_run(run)


def persist_analysis_run(run: LocalAnalysisRun) -> None:
    """Write completed or failed run to Supabase."""
    local_save_analysis_run(run)
    client = get_supabase_client()
    if not client:
        return

    payload = {
        "id": str(run.id),
        "tenant_id": str(run.tenant_id),
        "snapshot_id": str(run.snapshot_id),
        "status": run.status.value,
        "model_versions": run.model_versions,
        "metrics": run.metrics,
        "forecast": run.forecast,
        "anomalies": run.anomalies,
        "recurring_expenses": run.recurring_expenses,
        "narrative": run.narrative,
        "narrative_validated": run.narrative_validated,
        "validation_errors": run.validation_errors,
        "error_message": run.error_message,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }
    client.table("analysis_runs").upsert(payload, on_conflict="id").execute()


def get_analysis_run(run_id: UUID) -> LocalAnalysisRun | None:
    if get_supabase_client():
        return _supabase_analysis_run(run_id)
    run = local_get_analysis_run(run_id)
    if run and run.tenant_id == get_tenant_id():
        return run
    return None


def get_latest_completed_run(tenant_id: UUID) -> LocalAnalysisRun | None:
    if get_supabase_client():
        return _supabase_latest_completed_run(tenant_id)
    return local_get_latest_completed_run(tenant_id)


def list_analysis_runs(tenant_id: UUID, limit: int = 50) -> list[LocalAnalysisRun]:
    if get_supabase_client():
        return _supabase_list_analysis_runs(tenant_id, limit)
    return local_list_analysis_runs(tenant_id, limit)


__all__ = [
    "save_ingest_result",
    "get_snapshot",
    "get_transactions_for_snapshot",
    "save_analysis_run",
    "persist_analysis_run",
    "get_analysis_run",
    "get_latest_completed_run",
    "list_analysis_runs",
]
