from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response

from app.core.config import settings
from app.models.schemas import (
    AnalysisRunDetail,
    AnalysisRunListResponse,
    AnalysisRunRequest,
    AnalysisRunResponse,
    ColumnMapping,
    DashboardSummary,
    IngestResponse,
    PlaidExchangeRequest,
    PlaidExchangeResponse,
    PlaidLinkTokenResponse,
    PlaidSyncRequest,
    PlaidSyncResponse,
)
from app.services.analysis_pipeline import (
    get_dashboard_summary,
    get_run_detail,
    list_run_history,
    run_analysis_pipeline,
)
from app.services.export_service import export_as_csv, export_as_json
from app.services.ingestion import ingest_csv
from app.services.plaid_ingestion import sandbox_demo_sync, store_public_token, sync_plaid_transactions
from app.services.plaid_service import PlaidNotConfiguredError, create_link_token
from app.core.auth import get_tenant_id

router = APIRouter(prefix="/api/v1")


@router.post("/ingest", response_model=IngestResponse)
async def ingest(
    file: UploadFile = File(...),
    account_name: str = Form(default="Primary Account"),
    date_column: str | None = Form(default=None),
    description_column: str | None = Form(default=None),
    amount_column: str | None = Form(default=None),
) -> IngestResponse:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported.")

    mapping = None
    if date_column and description_column and amount_column:
        mapping = ColumnMapping(date=date_column, description=description_column, amount=amount_column)

    try:
        return await ingest_csv(file, account_name, mapping)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/plaid/link-token", response_model=PlaidLinkTokenResponse)
async def plaid_link_token() -> PlaidLinkTokenResponse:
    try:
        link_token = create_link_token(str(get_tenant_id()))
        return PlaidLinkTokenResponse(link_token=link_token)
    except PlaidNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/plaid/exchange", response_model=PlaidExchangeResponse)
async def plaid_exchange(request: PlaidExchangeRequest) -> PlaidExchangeResponse:
    try:
        result = store_public_token(request.public_token, request.account_name)
        return PlaidExchangeResponse(item_id=result["item_id"], message=result["message"])
    except PlaidNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/plaid/sync", response_model=PlaidSyncResponse)
async def plaid_sync(request: PlaidSyncRequest) -> PlaidSyncResponse:
    try:
        ingest = sync_plaid_transactions(request.account_name)
        analysis = None
        if request.run_analysis:
            analysis = await run_analysis_pipeline(ingest.snapshot_id)
        return PlaidSyncResponse(ingest=ingest, analysis=analysis)
    except PlaidNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/plaid/sandbox/demo", response_model=PlaidSyncResponse)
async def plaid_sandbox_demo() -> PlaidSyncResponse:
    if settings.plaid_env != "sandbox":
        raise HTTPException(status_code=400, detail="Sandbox demo is only available in sandbox mode.")
    try:
        ingest = sandbox_demo_sync()
        analysis = await run_analysis_pipeline(ingest.snapshot_id)
        return PlaidSyncResponse(ingest=ingest, analysis=analysis)
    except PlaidNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/analysis/run", response_model=AnalysisRunResponse)
async def start_analysis(request: AnalysisRunRequest) -> AnalysisRunResponse:
    return await run_analysis_pipeline(request.snapshot_id)


@router.get("/analysis/runs", response_model=AnalysisRunListResponse)
async def list_analysis_runs(limit: int = Query(default=50, ge=1, le=200)) -> AnalysisRunListResponse:
    return list_run_history(limit=limit)


@router.get("/analysis/{run_id}", response_model=AnalysisRunDetail)
async def get_analysis(run_id: str) -> AnalysisRunDetail:
    detail = get_run_detail(UUID(run_id))
    if not detail:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    return detail


@router.get("/analysis/{run_id}/export")
async def export_analysis(
    run_id: str,
    format: str = Query(default="json", pattern="^(json|csv)$"),
) -> Response:
    try:
        if format == "csv":
            content = export_as_csv(UUID(run_id))
            media_type = "text/csv"
            filename = f"flowvector-audit-{run_id[:8]}.csv"
        else:
            content = export_as_json(UUID(run_id))
            media_type = "application/json"
            filename = f"flowvector-audit-{run_id[:8]}.json"
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/dashboard/summary", response_model=DashboardSummary)
async def dashboard_summary(run_id: str | None = Query(default=None)) -> DashboardSummary:
    parsed_run_id = UUID(run_id) if run_id else None
    return get_dashboard_summary(parsed_run_id)
