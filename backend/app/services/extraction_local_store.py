"""In-memory store for document extraction when Supabase is not configured."""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from app.models.extraction_schemas import DocumentType, ExtractionRunStatus


@dataclass
class LocalDocument:
    id: UUID
    tenant_id: UUID
    filename: str
    mime_type: str
    file_size: int
    page_count: int | None
    storage_path: str | None
    extracted_text: str | None
    project_id: UUID | None = None
    raw_content: bytes = field(repr=False, default=b"")
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class LocalExtractionRun:
    id: UUID
    tenant_id: UUID
    document_id: UUID
    status: ExtractionRunStatus
    project_id: UUID | None = None
    document_type: DocumentType | None = None
    detected_type: DocumentType | None = None
    type_confidence: float | None = None
    schema_version: str = "1.0.0"
    extracted_data: dict | None = None
    field_confidence: dict | None = None
    validation_errors: list | None = None
    extraction_validated: bool | None = None
    error_message: str | None = None
    started_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None


_store: dict[str, object] = {
    "documents": {},
    "extraction_runs": {},
}


def save_document(doc: LocalDocument) -> None:
    documents: dict = _store["documents"]  # type: ignore[assignment]
    documents[str(doc.id)] = doc


def get_document(document_id: UUID) -> LocalDocument | None:
    documents: dict = _store["documents"]  # type: ignore[assignment]
    return documents.get(str(document_id))


def save_extraction_run(run: LocalExtractionRun) -> None:
    runs: dict = _store["extraction_runs"]  # type: ignore[assignment]
    runs[str(run.id)] = run


def get_extraction_run(run_id: UUID) -> LocalExtractionRun | None:
    runs: dict = _store["extraction_runs"]  # type: ignore[assignment]
    return runs.get(str(run_id))


def list_extraction_runs(
    tenant_id: UUID, limit: int = 50, project_id: UUID | None = None
) -> list[LocalExtractionRun]:
    runs: dict = _store["extraction_runs"]  # type: ignore[assignment]
    tenant_runs = [
        r
        for r in runs.values()
        if isinstance(r, LocalExtractionRun)
        and r.tenant_id == tenant_id
        and (project_id is None or r.project_id == project_id)
    ]
    tenant_runs.sort(key=lambda r: r.started_at, reverse=True)
    return tenant_runs[:limit]


def delete_extraction_run(run_id: UUID) -> LocalExtractionRun | None:
    runs: dict = _store["extraction_runs"]  # type: ignore[assignment]
    return runs.pop(str(run_id), None)


def delete_document(document_id: UUID) -> LocalDocument | None:
    documents: dict = _store["documents"]  # type: ignore[assignment]
    return documents.pop(str(document_id), None)
