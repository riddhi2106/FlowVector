from datetime import datetime
from uuid import UUID, uuid4

import httpx

from app.core.auth import get_tenant_id
from app.core.config import settings
from app.core.state_machine import AnalysisRunStatus, can_transition
from app.engines.analysis import run_deterministic_analysis
from app.models.schemas import AnalysisRunDetail, AnalysisRunListResponse, AnalysisRunResponse, AnalysisRunSummary, DashboardSummary
from app.services.data_store import (
    get_analysis_run,
    get_latest_completed_run,
    get_snapshot,
    get_transactions_for_snapshot,
    list_analysis_runs,
    persist_analysis_run,
    save_analysis_run,
)
from app.services.local_store import LocalAnalysisRun
from app.services.narrative_validator import validate_narrative
from app.services.pii_redaction import redact_analysis_for_llm, unredact_text

CRISPE_PROMPT_TEMPLATE = """You are a senior financial analyst. Your role is to summarize structured analysis results for a business owner.

You are provided with a JSON object containing: 1) Cash metrics, 2) Forecasts, 3) Anomalies. Do not use external data.

Summarize the cash-flow health. Highlight the runway and any critical anomalies. Use bullet points.

Professional, concise, and objective. Avoid providing prescriptive financial advice.

{quality_warning}

Analysis results:
{analysis_json}

Write a plain-language summary:"""


async def _generate_narrative(analysis: dict, quality_score: float) -> tuple[str | None, dict | None]:
    quality_warning = ""
    if quality_score < 70:
        quality_warning = "IMPORTANT: Data quality score is below 70%. Start with a data-quality warning."

    redacted_analysis, pii_session = redact_analysis_for_llm(analysis)

    prompt = CRISPE_PROMPT_TEMPLATE.format(
        quality_warning=quality_warning,
        analysis_json=str(redacted_analysis),
    )

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{settings.ollama_base_url}/api/generate",
                json={"model": settings.ollama_model, "prompt": prompt, "stream": False},
            )
            response.raise_for_status()
            narrative = response.json().get("response", "").strip()
            if narrative and pii_session:
                narrative = unredact_text(
                    narrative,
                    pii_session.get("key"),
                    pii_session.get("provider", "none"),
                )
            return narrative, pii_session
    except (httpx.HTTPError, httpx.ConnectError):
        return None, pii_session


async def run_analysis_pipeline(snapshot_id: UUID) -> AnalysisRunResponse:
    tenant_id = get_tenant_id()
    run_id = uuid4()
    run = LocalAnalysisRun(
        id=run_id,
        tenant_id=tenant_id,
        snapshot_id=snapshot_id,
        status=AnalysisRunStatus.CREATED,
        model_versions={},
    )
    save_analysis_run(run)

    def advance(status: AnalysisRunStatus) -> None:
        if not can_transition(run.status, status):
            raise ValueError(f"Invalid transition {run.status} -> {status}")
        run.status = status
        save_analysis_run(run)

    try:
        advance(AnalysisRunStatus.VALIDATING_DATA)
        snapshot = get_snapshot(snapshot_id)
        if not snapshot:
            raise ValueError(f"Snapshot {snapshot_id} not found")

        transactions = get_transactions_for_snapshot(snapshot_id)
        if not transactions:
            raise ValueError("No transactions found for snapshot")

        advance(AnalysisRunStatus.RUNNING_ANALYSIS)
        results = run_deterministic_analysis(transactions)
        run.metrics = results["metrics"]
        run.forecast = results["forecast"]
        run.anomalies = results["anomalies"]
        run.recurring_expenses = results["recurring_expenses"]
        run.model_versions = results["model_versions"]
        save_analysis_run(run)

        advance(AnalysisRunStatus.VALIDATING_RESULTS)

        advance(AnalysisRunStatus.GENERATING_INSIGHTS)
        analysis_payload = {
            "metrics": run.metrics,
            "forecast": run.forecast,
            "anomalies": run.anomalies,
            "recurring_expenses": run.recurring_expenses,
        }
        narrative, _pii_session = await _generate_narrative(analysis_payload, snapshot.quality_score)

        if narrative:
            validated, errors = validate_narrative(
                narrative,
                {
                    "metrics": run.metrics,
                    "forecast": run.forecast,
                    "anomalies": run.anomalies,
                    "recurring_expenses": run.recurring_expenses,
                    "quality_score": snapshot.quality_score,
                },
            )
            run.narrative = narrative
            run.narrative_validated = validated
            run.validation_errors = errors if errors else None

        advance(AnalysisRunStatus.COMPLETED)
        run.completed_at = datetime.utcnow()
        persist_analysis_run(run)

        return AnalysisRunResponse(
            run_id=run_id,
            status=run.status,
            message="Analysis pipeline completed successfully.",
        )
    except Exception as exc:
        run.status = AnalysisRunStatus.FAILED
        run.error_message = str(exc)
        run.completed_at = datetime.utcnow()
        persist_analysis_run(run)
        return AnalysisRunResponse(
            run_id=run_id,
            status=run.status,
            message=f"Analysis failed: {exc}",
        )


def get_run_detail(run_id: UUID) -> AnalysisRunDetail | None:
    run = get_analysis_run(run_id)
    if not run or run.tenant_id != get_tenant_id():
        return None
    return _run_to_detail(run)


def _run_to_detail(run: LocalAnalysisRun) -> AnalysisRunDetail:
    return AnalysisRunDetail(
        run_id=run.id,
        snapshot_id=run.snapshot_id,
        status=run.status,
        model_versions=run.model_versions,
        metrics=run.metrics,
        forecast=run.forecast,
        anomalies=run.anomalies,
        recurring_expenses=run.recurring_expenses,
        narrative=run.narrative,
        narrative_validated=run.narrative_validated,
        validation_errors=run.validation_errors,
        error_message=run.error_message,
        started_at=run.started_at,
        completed_at=run.completed_at,
    )


def _run_to_summary(run: LocalAnalysisRun) -> AnalysisRunSummary:
    snapshot = get_snapshot(run.snapshot_id)
    metrics = run.metrics or {}
    return AnalysisRunSummary(
        run_id=run.id,
        snapshot_id=run.snapshot_id,
        status=run.status,
        source=snapshot.source if snapshot else None,
        transaction_count=snapshot.transaction_count if snapshot else None,
        date_range_start=snapshot.date_range_start if snapshot else None,
        date_range_end=snapshot.date_range_end if snapshot else None,
        quality_score=snapshot.quality_score if snapshot else None,
        cash_position=metrics.get("cash_position"),
        runway_days=metrics.get("runway_days"),
        narrative_validated=run.narrative_validated,
        started_at=run.started_at,
        completed_at=run.completed_at,
    )


def list_run_history(limit: int = 50) -> AnalysisRunListResponse:
    tenant_id = get_tenant_id()
    runs = list_analysis_runs(tenant_id, limit=limit)
    return AnalysisRunListResponse(runs=[_run_to_summary(run) for run in runs])


def get_dashboard_summary(run_id: UUID | None = None) -> DashboardSummary:
    tenant_id = get_tenant_id()
    if run_id:
        run = get_analysis_run(run_id)
        if not run or run.tenant_id != tenant_id:
            return DashboardSummary()
    else:
        run = get_latest_completed_run(tenant_id)
    if not run:
        return DashboardSummary()
    return DashboardSummary(
        run_id=run.id,
        status=run.status,
        metrics=run.metrics,
        forecast=run.forecast,
        anomalies=run.anomalies,
        recurring_expenses=run.recurring_expenses,
        narrative=run.narrative,
        narrative_validated=run.narrative_validated,
        completed_at=run.completed_at,
    )
