from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.state_machine import AnalysisRunStatus


class ColumnMapping(BaseModel):
    date: str
    description: str
    amount: str


class IngestRequest(BaseModel):
    account_name: str = "Primary Account"
    column_mapping: ColumnMapping | None = None


class IngestResponse(BaseModel):
    snapshot_id: UUID
    transaction_count: int
    date_range_start: date | None
    date_range_end: date | None
    quality_score: float
    duplicates_found: int
    message: str


class PlaidLinkTokenResponse(BaseModel):
    link_token: str


class PlaidExchangeRequest(BaseModel):
    public_token: str
    account_name: str = "Plaid Account"


class PlaidSyncRequest(BaseModel):
    account_name: str | None = None
    run_analysis: bool = False


class PlaidExchangeResponse(BaseModel):
    item_id: str
    message: str


class AnalysisRunRequest(BaseModel):
    snapshot_id: UUID


class AnalysisRunResponse(BaseModel):
    run_id: UUID
    status: AnalysisRunStatus
    message: str


class PlaidSyncResponse(BaseModel):
    ingest: IngestResponse
    analysis: AnalysisRunResponse | None = None


class DashboardSummary(BaseModel):
    run_id: UUID | None = None
    status: AnalysisRunStatus | None = None
    metrics: dict[str, Any] | None = None
    forecast: dict[str, Any] | None = None
    anomalies: list[dict[str, Any]] | None = None
    recurring_expenses: list[dict[str, Any]] | None = None
    narrative: str | None = None
    narrative_validated: bool | None = None
    completed_at: datetime | None = None


class AnalysisRunDetail(BaseModel):
    run_id: UUID
    snapshot_id: UUID
    status: AnalysisRunStatus
    model_versions: dict[str, str] = Field(default_factory=dict)
    metrics: dict[str, Any] | None = None
    forecast: dict[str, Any] | None = None
    anomalies: list[dict[str, Any]] | None = None
    recurring_expenses: list[dict[str, Any]] | None = None
    narrative: str | None = None
    narrative_validated: bool | None = None
    validation_errors: list[str] | None = None
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class AnalysisRunSummary(BaseModel):
    run_id: UUID
    snapshot_id: UUID
    status: AnalysisRunStatus
    source: str | None = None
    transaction_count: int | None = None
    date_range_start: date | None = None
    date_range_end: date | None = None
    quality_score: float | None = None
    cash_position: float | None = None
    runway_days: float | None = None
    narrative_validated: bool | None = None
    started_at: datetime
    completed_at: datetime | None = None


class AnalysisRunListResponse(BaseModel):
    runs: list[AnalysisRunSummary]
