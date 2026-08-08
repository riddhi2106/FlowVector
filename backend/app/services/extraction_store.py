"""Unified document/extraction persistence: Supabase when configured, in-memory otherwise."""

from datetime import datetime
from uuid import UUID

from app.core.config import settings
from app.core.database import get_supabase_client, get_tenant_id, supabase_row, supabase_rows
from app.core.sanitize import sanitize_for_postgres
from app.models.extraction_schemas import DocumentType, ExtractionRunStatus, coerce_float
from app.services.extraction_local_store import (
    LocalDocument,
    LocalExtractionRun,
    delete_document as local_delete_document,
    delete_extraction_run as local_delete_extraction_run,
    get_document as local_get_document,
    get_extraction_run as local_get_extraction_run,
    list_extraction_runs as local_list_extraction_runs,
    save_document as local_save_document,
    save_extraction_run as local_save_extraction_run,
)


def _row_to_document(row: dict) -> LocalDocument:
    return LocalDocument(
        id=UUID(row["id"]),
        tenant_id=UUID(row["tenant_id"]),
        project_id=UUID(row["project_id"]) if row.get("project_id") else None,
        filename=row["filename"],
        mime_type=row["mime_type"],
        file_size=row.get("file_size", 0),
        page_count=row.get("page_count"),
        storage_path=row.get("storage_path"),
        extracted_text=row.get("extracted_text"),
        created_at=datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
        if row.get("created_at")
        else datetime.utcnow(),
    )


def _row_to_extraction_run(row: dict) -> LocalExtractionRun:
    return LocalExtractionRun(
        id=UUID(row["id"]),
        tenant_id=UUID(row["tenant_id"]),
        project_id=UUID(row["project_id"]) if row.get("project_id") else None,
        document_id=UUID(row["document_id"]),
        status=ExtractionRunStatus(row["status"]),
        document_type=DocumentType(row["document_type"]) if row.get("document_type") else None,
        detected_type=DocumentType(row["detected_type"]) if row.get("detected_type") else None,
        type_confidence=coerce_float(row.get("type_confidence")),
        schema_version=row.get("schema_version", "1.0.0"),
        extracted_data=row.get("extracted_data"),
        field_confidence=row.get("field_confidence"),
        validation_errors=row.get("validation_errors"),
        extraction_validated=row.get("extraction_validated"),
        error_message=row.get("error_message"),
        started_at=datetime.fromisoformat(row["started_at"].replace("Z", "+00:00"))
        if row.get("started_at")
        else datetime.utcnow(),
        completed_at=datetime.fromisoformat(row["completed_at"].replace("Z", "+00:00"))
        if row.get("completed_at")
        else None,
    )


def persist_document(doc: LocalDocument) -> None:
    local_save_document(doc)
    client = get_supabase_client()
    if not client:
        return

    payload = sanitize_for_postgres({
        "id": str(doc.id),
        "tenant_id": str(doc.tenant_id),
        **({"project_id": str(doc.project_id)} if doc.project_id else {}),
        "filename": doc.filename,
        "mime_type": doc.mime_type,
        "file_size": doc.file_size,
        "page_count": doc.page_count,
        "storage_path": doc.storage_path,
        "extracted_text": doc.extracted_text,
    })
    client.table("documents").upsert(payload, on_conflict="id").execute()


def upload_raw_document(doc_id: UUID, tenant_id: UUID, filename: str, content: bytes) -> str | None:
    client = get_supabase_client()
    if not client:
        return None

    path = f"{tenant_id}/documents/{doc_id}/{filename}"
    client.storage.from_(settings.supabase_storage_bucket).upload(
        path,
        content,
        file_options={"content-type": "application/octet-stream", "upsert": "true"},
    )
    return path


def download_raw_document(storage_path: str) -> bytes | None:
    client = get_supabase_client()
    if not client or not storage_path:
        return None
    try:
        return client.storage.from_(settings.supabase_storage_bucket).download(storage_path)
    except Exception:
        return None


def get_document(document_id: UUID) -> LocalDocument | None:
    local_doc = local_get_document(document_id)
    tenant_id = get_tenant_id()

    if get_supabase_client():
        client = get_supabase_client()
        result = (
            client.table("documents")
            .select("*")
            .eq("id", str(document_id))
            .eq("tenant_id", str(tenant_id))
            .maybe_single()
            .execute()
        )
        row = supabase_row(result)
        if row:
            doc = _row_to_document(row)
            if doc.tenant_id != tenant_id:
                return None
            if local_doc and local_doc.raw_content:
                doc.raw_content = local_doc.raw_content
            elif doc.storage_path and not doc.raw_content:
                downloaded = download_raw_document(doc.storage_path)
                if downloaded:
                    doc.raw_content = downloaded
            return doc

    if local_doc and local_doc.tenant_id == tenant_id:
        return local_doc
    return None


def save_extraction_run(run: LocalExtractionRun) -> None:
    local_save_extraction_run(run)


def persist_extraction_run(run: LocalExtractionRun) -> None:
    local_save_extraction_run(run)
    client = get_supabase_client()
    if not client:
        return

    payload = sanitize_for_postgres({
        "id": str(run.id),
        "tenant_id": str(run.tenant_id),
        **({"project_id": str(run.project_id)} if run.project_id else {}),
        "document_id": str(run.document_id),
        "status": run.status.value,
        "document_type": run.document_type.value if run.document_type else None,
        "detected_type": run.detected_type.value if run.detected_type else None,
        "type_confidence": run.type_confidence,
        "schema_version": run.schema_version,
        "extracted_data": run.extracted_data,
        "field_confidence": run.field_confidence,
        "validation_errors": run.validation_errors,
        "extraction_validated": run.extraction_validated,
        "error_message": run.error_message,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    })
    client.table("extraction_runs").upsert(payload, on_conflict="id").execute()


def get_extraction_run(run_id: UUID) -> LocalExtractionRun | None:
    tenant_id = get_tenant_id()
    # Prefer local copy first — background workers update it every stage on this instance.
    local = local_get_extraction_run(run_id)
    if local and local.tenant_id == tenant_id:
        return local

    if get_supabase_client():
        client = get_supabase_client()
        result = (
            client.table("extraction_runs")
            .select("*")
            .eq("id", str(run_id))
            .eq("tenant_id", str(tenant_id))
            .maybe_single()
            .execute()
        )
        row = supabase_row(result)
        if row:
            return _row_to_extraction_run(row)
    return None


def list_extraction_runs(
    tenant_id: UUID, limit: int = 50, project_id: UUID | None = None
) -> list[LocalExtractionRun]:
    if get_supabase_client():
        client = get_supabase_client()
        query = (
            client.table("extraction_runs")
            .select("*")
            .eq("tenant_id", str(tenant_id))
            .order("started_at", desc=True)
            .limit(limit)
        )
        if project_id:
            query = query.eq("project_id", str(project_id))
        result = query.execute()
        return [_row_to_extraction_run(row) for row in supabase_rows(result)]
    return local_list_extraction_runs(tenant_id, limit, project_id)


def delete_extraction_run_and_document(run_id: UUID) -> bool:
    """Delete an extraction run and its source document (tenant-scoped)."""
    tenant_id = get_tenant_id()
    run = get_extraction_run(run_id)
    if not run or run.tenant_id != tenant_id:
        return False

    document_id = run.document_id
    doc = get_document(document_id)

    client = get_supabase_client()
    if client:
        client.table("extraction_runs").delete().eq("id", str(run_id)).eq(
            "tenant_id", str(tenant_id)
        ).execute()

        # Only delete the document if no other extraction runs reference it
        other = (
            client.table("extraction_runs")
            .select("id")
            .eq("document_id", str(document_id))
            .eq("tenant_id", str(tenant_id))
            .limit(1)
            .execute()
        )
        if not supabase_rows(other):
            if doc and doc.storage_path:
                try:
                    client.storage.from_(settings.supabase_storage_bucket).remove([doc.storage_path])
                except Exception:
                    pass
            client.table("documents").delete().eq("id", str(document_id)).eq(
                "tenant_id", str(tenant_id)
            ).execute()

    local_delete_extraction_run(run_id)
    # Local: remove document if no other local runs reference it
    remaining = [
        r
        for r in local_list_extraction_runs(tenant_id, limit=500)
        if r.document_id == document_id
    ]
    if not remaining:
        local_delete_document(document_id)
    return True


def delete_project_extractions(project_id: UUID) -> int:
    """Delete all extraction runs (and orphaned documents) for a project. Returns count deleted."""
    tenant_id = get_tenant_id()
    runs = list_extraction_runs(tenant_id, limit=500, project_id=project_id)
    deleted = 0
    for run in runs:
        if delete_extraction_run_and_document(run.id):
            deleted += 1
    return deleted
