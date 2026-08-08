from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response

from app.core.auth import get_tenant_id
from app.models.extraction_schemas import (
    CashFlowAnalysisResponse,
    DocumentType,
    DocumentUploadResponse,
    ExtractionDashboardSummary,
    ExtractionRunDetail,
    ExtractionRunListResponse,
    ExtractionRunResponse,
    PlaidExchangeRequest,
    PlaidExchangeResponse,
    PlaidLinkTokenResponse,
    PlaidStatusResponse,
    PlaidSyncRequest,
    PlaidSyncResult,
)
from app.models.project_schemas import ProjectCreate, ProjectListResponse, ProjectSummary
from app.services.cash_flow_service import run_cash_flow_analysis
from app.services.extraction_export import export_as_csv, export_as_json
from app.services.extraction_pipeline import (
    clear_project_history,
    delete_run,
    enqueue_document_upload,
    get_dashboard_summary,
    get_run_detail,
    list_run_history,
    process_extraction_job,
    run_extraction_pipeline,
)
from app.services.project_service import create_user_project, list_user_projects
from app.services.plaid_cash_flow_service import (
    create_project_link_token,
    get_plaid_status,
    link_plaid_account,
    sandbox_demo_sync,
    sync_project_plaid,
)
from app.services.plaid_service import PlaidNotConfiguredError
from app.core.config import settings

router = APIRouter(prefix="/api/v1")

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}


def _parse_project_id(project_id: str) -> UUID:
    try:
        return UUID(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid project_id") from exc


@router.get("/projects", response_model=ProjectListResponse)
async def get_projects() -> ProjectListResponse:
    try:
        return list_user_projects()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load projects: {exc}") from exc


@router.post("/projects", response_model=ProjectSummary)
async def create_project(body: ProjectCreate) -> ProjectSummary:
    try:
        return create_user_project(body)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/documents/upload", response_model=DocumentUploadResponse)
async def upload_document_endpoint(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    project_id: str = Form(...),
    document_type: str | None = Form(default=None),
    flow_direction: str | None = Form(default=None),
) -> DocumentUploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")
    ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Supported formats: PDF, PNG, JPG, WEBP, TIFF.",
        )

    hint = None
    if document_type:
        try:
            hint = DocumentType(document_type)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid document_type: {document_type}") from exc

    if flow_direction and flow_direction not in ("payable", "receivable"):
        raise HTTPException(status_code=400, detail="flow_direction must be payable or receivable")

    try:
        result = await enqueue_document_upload(
            file,
            _parse_project_id(project_id),
            hint,
            flow_direction=flow_direction,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if result.extraction_run_id:
        background_tasks.add_task(
            process_extraction_job,
            result.extraction_run_id,
            get_tenant_id(),
            hint,
            flow_direction,
        )
    return result


@router.post("/extractions/run", response_model=ExtractionRunResponse)
async def rerun_extraction(
    document_id: str = Form(...),
    document_type: str | None = Form(default=None),
) -> ExtractionRunResponse:
    hint = DocumentType(document_type) if document_type else None
    try:
        return await run_extraction_pipeline(UUID(document_id), hint)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/extractions", response_model=ExtractionRunListResponse)
async def list_extractions(
    project_id: str = Query(...),
    limit: int = Query(default=50, ge=1, le=200),
) -> ExtractionRunListResponse:
    return list_run_history(limit=limit, project_id=_parse_project_id(project_id))


@router.delete("/extractions")
async def clear_extractions(project_id: str = Query(...)) -> dict:
    deleted = clear_project_history(_parse_project_id(project_id))
    return {"deleted": deleted}


@router.get("/extractions/{run_id}", response_model=ExtractionRunDetail)
async def get_extraction(run_id: str) -> ExtractionRunDetail:
    detail = get_run_detail(UUID(run_id))
    if not detail:
        raise HTTPException(status_code=404, detail="Extraction run not found.")
    return detail


@router.delete("/extractions/{run_id}")
async def delete_extraction(run_id: str) -> dict:
    if not delete_run(UUID(run_id)):
        raise HTTPException(status_code=404, detail="Extraction run not found.")
    return {"deleted": True, "run_id": run_id}


@router.get("/extractions/{run_id}/export")
async def export_extraction(
    run_id: str,
    format: str = Query(default="json", pattern="^(json|csv)$"),
) -> Response:
    try:
        if format == "csv":
            content = export_as_csv(UUID(run_id))
            media_type = "text/csv"
            filename = f"flowvector-extraction-{run_id[:8]}.csv"
        else:
            content = export_as_json(UUID(run_id))
            media_type = "application/json"
            filename = f"flowvector-extraction-{run_id[:8]}.json"
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/dashboard/summary", response_model=ExtractionDashboardSummary)
async def dashboard_summary(project_id: str = Query(...)) -> ExtractionDashboardSummary:
    return get_dashboard_summary(project_id=_parse_project_id(project_id))


@router.get("/cashflow/analysis", response_model=CashFlowAnalysisResponse)
async def cashflow_analysis(project_id: str = Query(...)) -> CashFlowAnalysisResponse:
    return await run_cash_flow_analysis(_parse_project_id(project_id))


@router.get("/plaid/status", response_model=PlaidStatusResponse)
async def plaid_status(project_id: str = Query(...)) -> PlaidStatusResponse:
    return get_plaid_status(_parse_project_id(project_id))


@router.get("/plaid/link-token", response_model=PlaidLinkTokenResponse)
async def plaid_link_token(project_id: str = Query(...)) -> PlaidLinkTokenResponse:
    try:
        token = create_project_link_token(_parse_project_id(project_id))
        return PlaidLinkTokenResponse(link_token=token)
    except PlaidNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/plaid/exchange", response_model=PlaidExchangeResponse)
async def plaid_exchange(request: PlaidExchangeRequest) -> PlaidExchangeResponse:
    try:
        result = link_plaid_account(request.project_id, request.public_token, request.account_name)
        return PlaidExchangeResponse(item_id=result["item_id"], message=result["message"])
    except PlaidNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/plaid/sync", response_model=PlaidSyncResult)
async def plaid_sync(request: PlaidSyncRequest) -> PlaidSyncResult:
    try:
        return sync_project_plaid(request.project_id, request.account_name)
    except PlaidNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/plaid/sandbox/demo", response_model=PlaidSyncResult)
async def plaid_sandbox_demo(project_id: str = Query(...)) -> PlaidSyncResult:
    if settings.plaid_env != "sandbox":
        raise HTTPException(status_code=400, detail="Sandbox demo requires PLAID_ENV=sandbox.")
    try:
        return sandbox_demo_sync(_parse_project_id(project_id))
    except PlaidNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
