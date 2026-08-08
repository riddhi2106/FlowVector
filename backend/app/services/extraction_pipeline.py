from datetime import datetime
from uuid import UUID, uuid4
import asyncio

from fastapi import UploadFile

from app.core.auth import get_tenant_id, tenant_id_ctx
from app.extractors.document_extractors import extract_by_type
from app.models.extraction_schemas import (
    DocumentType,
    DocumentUploadResponse,
    ExtractionDashboardSummary,
    ExtractionRunDetail,
    ExtractionRunListResponse,
    ExtractionRunResponse,
    ExtractionRunStatus,
    ExtractionRunSummary,
)
from app.services.document_classifier import classify_document
from app.services.document_text import SUPPORTED_MIME_TYPES, extract_document_text, guess_mime
from app.services.extraction_local_store import LocalDocument, LocalExtractionRun
from app.services.extraction_store import (
    delete_extraction_run_and_document,
    delete_project_extractions,
    get_document,
    get_extraction_run,
    list_extraction_runs,
    persist_document,
    persist_extraction_run,
    upload_raw_document,
)
from app.services.extraction_validator import validate_extraction
from app.core.sanitize import sanitize_for_postgres, sanitize_text

from app.services.project_service import require_project


SCHEMA_VERSION = "1.0.0"

# Cap concurrent OCR/LLM jobs on a single API instance.
_extraction_sem = asyncio.Semaphore(3)


async def enqueue_document_upload(
    file: UploadFile,
    project_id: UUID,
    document_type_hint: DocumentType | None = None,
    flow_direction: str | None = None,
) -> DocumentUploadResponse:
    """Persist the file and create a CREATED run. Extraction runs in the background."""
    if not file.filename:
        raise ValueError("Filename is required.")

    require_project(project_id)

    content = await file.read()
    if not content:
        raise ValueError("Empty file.")

    mime_type = guess_mime(file.filename, file.content_type)
    if mime_type not in SUPPORTED_MIME_TYPES:
        raise ValueError("Unsupported file type. Supported: PDF, PNG, JPG, WEBP, TIFF.")

    tenant_id = get_tenant_id()
    doc_id = uuid4()
    storage_path = upload_raw_document(doc_id, tenant_id, file.filename, content)

    doc = LocalDocument(
        id=doc_id,
        tenant_id=tenant_id,
        project_id=project_id,
        filename=file.filename,
        mime_type=mime_type,
        file_size=len(content),
        page_count=None,
        storage_path=storage_path,
        extracted_text=None,
        raw_content=content,
    )
    persist_document(doc)

    run_id = uuid4()
    run = LocalExtractionRun(
        id=run_id,
        tenant_id=tenant_id,
        project_id=project_id,
        document_id=doc_id,
        status=ExtractionRunStatus.CREATED,
        document_type=document_type_hint,
    )
    persist_extraction_run(run)

    return DocumentUploadResponse(
        document_id=doc_id,
        extraction_run_id=run_id,
        filename=file.filename,
        mime_type=mime_type,
        page_count=None,
        status=ExtractionRunStatus.CREATED,
        message="Upload accepted — extraction queued.",
    )


async def process_extraction_job(
    run_id: UUID,
    tenant_id: UUID,
    document_type_hint: DocumentType | None = None,
    flow_direction: str | None = None,
) -> None:
    """Background worker entrypoint. Restores tenant context for the job."""
    token = tenant_id_ctx.set(tenant_id)
    try:
        async with _extraction_sem:
            await run_extraction_pipeline(
                document_id=None,
                document_type_hint=document_type_hint,
                flow_direction=flow_direction,
                run_id=run_id,
            )
    finally:
        tenant_id_ctx.reset(token)


# Back-compat alias used by older call sites
async def upload_document(
    file: UploadFile,
    project_id: UUID,
    document_type_hint: DocumentType | None = None,
    flow_direction: str | None = None,
) -> DocumentUploadResponse:
    return await enqueue_document_upload(
        file, project_id, document_type_hint, flow_direction
    )


async def run_extraction_pipeline(
    document_id: UUID | None = None,
    document_type_hint: DocumentType | None = None,
    file_content: bytes | None = None,
    flow_direction: str | None = None,
    run_id: UUID | None = None,
) -> ExtractionRunResponse:
    tenant_id = get_tenant_id()

    if run_id is not None:
        run = get_extraction_run(run_id)
        if not run or run.tenant_id != tenant_id:
            raise ValueError("Extraction run not found.")
        doc = get_document(run.document_id)
        if not doc or doc.tenant_id != tenant_id:
            raise ValueError("Document not found.")
        document_id = run.document_id
        if document_type_hint is None:
            document_type_hint = run.document_type
    else:
        if document_id is None:
            raise ValueError("document_id or run_id is required.")
        doc = get_document(document_id)
        if not doc or doc.tenant_id != tenant_id:
            raise ValueError("Document not found.")
        run_id = uuid4()
        run = LocalExtractionRun(
            id=run_id,
            tenant_id=tenant_id,
            project_id=doc.project_id,
            document_id=document_id,
            status=ExtractionRunStatus.CREATED,
            document_type=document_type_hint,
        )
        persist_extraction_run(run)

    def advance(status: ExtractionRunStatus) -> None:
        run.status = status
        # Persist each stage so the UI can poll progress via Supabase/local store.
        persist_extraction_run(run)

    try:
        advance(ExtractionRunStatus.EXTRACTING_TEXT)
        content = file_content or doc.raw_content
        if not content:
            raise ValueError("Document content not available for extraction.")

        # OCR/PDF parsing is CPU-bound — keep the event loop free for parallel uploads.
        text, page_count = await asyncio.to_thread(extract_document_text, content, doc.mime_type)
        doc.extracted_text = sanitize_text(text)
        doc.page_count = page_count
        persist_document(doc)

        advance(ExtractionRunStatus.CLASSIFYING)
        detected_type, confidence = classify_document(text, document_type_hint)
        run.detected_type = detected_type
        run.type_confidence = confidence
        run.document_type = document_type_hint or detected_type
        persist_extraction_run(run)

        advance(ExtractionRunStatus.EXTRACTING)
        extracted, field_confidence = await extract_by_type(run.document_type, text)
        if flow_direction in ("payable", "receivable"):
            extracted = {**extracted, "_meta": {"flow_direction": flow_direction}}
        run.extracted_data = sanitize_for_postgres(extracted)
        run.field_confidence = field_confidence
        persist_extraction_run(run)

        advance(ExtractionRunStatus.VALIDATING)
        validated, errors = validate_extraction(text, extracted)
        run.extraction_validated = validated
        run.validation_errors = errors if errors else None

        advance(ExtractionRunStatus.COMPLETED)
        run.completed_at = datetime.utcnow()
        persist_extraction_run(run)

        return ExtractionRunResponse(
            run_id=run.id,
            document_id=document_id,
            status=run.status,
            document_type=run.document_type,
            message="Extraction completed successfully.",
        )
    except Exception as exc:
        run.status = ExtractionRunStatus.FAILED
        run.error_message = sanitize_text(str(exc))
        run.completed_at = datetime.utcnow()
        persist_extraction_run(run)
        return ExtractionRunResponse(
            run_id=run.id,
            document_id=document_id,
            status=run.status,
            document_type=run.document_type,
            message=f"Extraction failed: {exc}",
        )


def _run_to_summary(run: LocalExtractionRun) -> ExtractionRunSummary:
    doc = get_document(run.document_id)
    return ExtractionRunSummary(
        run_id=run.id,
        document_id=run.document_id,
        filename=doc.filename if doc else None,
        status=run.status,
        document_type=run.document_type,
        detected_type=run.detected_type,
        type_confidence=run.type_confidence,
        extraction_validated=run.extraction_validated,
        started_at=run.started_at,
        completed_at=run.completed_at,
    )


def list_run_history(limit: int = 50, project_id: UUID | None = None) -> ExtractionRunListResponse:
    if project_id:
        require_project(project_id)
    tenant_id = get_tenant_id()
    runs = list_extraction_runs(tenant_id, limit=limit, project_id=project_id)
    return ExtractionRunListResponse(runs=[_run_to_summary(r) for r in runs])


def delete_run(run_id: UUID) -> bool:
    return delete_extraction_run_and_document(run_id)


def clear_project_history(project_id: UUID) -> int:
    require_project(project_id)
    return delete_project_extractions(project_id)


def get_run_detail(run_id: UUID) -> ExtractionRunDetail | None:
    run = get_extraction_run(run_id)
    if not run:
        return None
    doc = get_document(run.document_id)
    preview = (doc.extracted_text[:500] + "…") if doc and doc.extracted_text and len(doc.extracted_text) > 500 else (doc.extracted_text if doc else None)
    return ExtractionRunDetail(
        run_id=run.id,
        document_id=run.document_id,
        filename=doc.filename if doc else None,
        mime_type=doc.mime_type if doc else None,
        status=run.status,
        document_type=run.document_type,
        detected_type=run.detected_type,
        type_confidence=run.type_confidence,
        schema_version=run.schema_version,
        extracted_data=run.extracted_data,
        field_confidence=run.field_confidence,
        validation_errors=run.validation_errors,
        extraction_validated=run.extraction_validated,
        error_message=run.error_message,
        extracted_text_preview=preview,
        started_at=run.started_at,
        completed_at=run.completed_at,
    )


def get_dashboard_summary(project_id: UUID | None = None) -> ExtractionDashboardSummary:
    if project_id:
        require_project(project_id)
    tenant_id = get_tenant_id()
    runs = list_extraction_runs(tenant_id, limit=100, project_id=project_id)
    by_type: dict[str, int] = {}
    completed = failed = 0
    for run in runs:
        if run.status == ExtractionRunStatus.COMPLETED:
            completed += 1
        elif run.status == ExtractionRunStatus.FAILED:
            failed += 1
        dtype = (run.document_type or run.detected_type)
        if dtype:
            by_type[dtype.value] = by_type.get(dtype.value, 0) + 1

    return ExtractionDashboardSummary(
        project_id=project_id,
        total_extractions=len(runs),
        total_documents=len({r.document_id for r in runs}),
        completed_count=completed,
        failed_count=failed,
        by_type=by_type,
        recent_runs=[_run_to_summary(r) for r in runs[:10]],
    )
