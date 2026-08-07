from uuid import UUID

from app.core.auth import get_tenant_id
from app.models.project_schemas import ProjectCreate, ProjectListResponse, ProjectSummary
from app.services.project_store import (
    count_project_documents,
    count_project_extractions,
    create_project,
    ensure_default_project,
    get_project,
    list_projects,
)


def require_project(project_id: UUID):
    project = get_project(project_id)
    if not project:
        raise ValueError("Project not found.")
    return project


def list_user_projects() -> ProjectListResponse:
    tenant_id = get_tenant_id()
    ensure_default_project(tenant_id)
    projects = list_projects(tenant_id)
    summaries = [
        ProjectSummary(
            project_id=p.id,
            name=p.name,
            currency=p.currency,
            description=p.description,
            document_count=count_project_documents(tenant_id, p.id),
            extraction_count=count_project_extractions(tenant_id, p.id),
            created_at=p.created_at,
        )
        for p in projects
    ]
    return ProjectListResponse(projects=summaries)


def create_user_project(body: ProjectCreate) -> ProjectSummary:
    tenant_id = get_tenant_id()
    project = create_project(
        tenant_id,
        name=body.name,
        currency=body.currency,
        description=body.description,
    )
    return ProjectSummary(
        project_id=project.id,
        name=project.name,
        currency=project.currency,
        description=project.description,
        document_count=0,
        extraction_count=0,
        created_at=project.created_at,
    )
