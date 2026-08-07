"""Project persistence: Supabase when configured, in-memory otherwise."""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from app.core.database import get_supabase_client, get_tenant_id, supabase_row, supabase_rows
from app.services.extraction_local_store import LocalDocument, LocalExtractionRun, _store as extraction_store

_project_store: dict[str, dict] = {"projects": {}}


@dataclass
class LocalProject:
    id: UUID
    tenant_id: UUID
    name: str
    currency: str = "USD"
    description: str | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)


def _row_to_project(row: dict) -> LocalProject:
    return LocalProject(
        id=UUID(row["id"]),
        tenant_id=UUID(row["tenant_id"]),
        name=row["name"],
        currency=row.get("currency", "USD"),
        description=row.get("description"),
        created_at=datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
        if row.get("created_at")
        else datetime.utcnow(),
    )


def list_projects(tenant_id: UUID) -> list[LocalProject]:
    if get_supabase_client():
        client = get_supabase_client()
        result = (
            client.table("projects")
            .select("*")
            .eq("tenant_id", str(tenant_id))
            .order("created_at", desc=False)
            .execute()
        )
        return [_row_to_project(row) for row in supabase_rows(result)]

    projects: dict = _project_store["projects"]
    return sorted(
        [p for p in projects.values() if p.tenant_id == tenant_id],
        key=lambda p: p.created_at,
    )


def get_project(project_id: UUID) -> LocalProject | None:
    tenant_id = get_tenant_id()
    if get_supabase_client():
        client = get_supabase_client()
        result = (
            client.table("projects")
            .select("*")
            .eq("id", str(project_id))
            .eq("tenant_id", str(tenant_id))
            .maybe_single()
            .execute()
        )
        row = supabase_row(result)
        if row:
            return _row_to_project(row)
        return None

    project = _project_store["projects"].get(str(project_id))
    if project and project.tenant_id == tenant_id:
        return project
    return None


def create_project(
    tenant_id: UUID,
    name: str,
    currency: str = "USD",
    description: str | None = None,
) -> LocalProject:
    project = LocalProject(
        id=uuid4(),
        tenant_id=tenant_id,
        name=name.strip(),
        currency=currency.upper(),
        description=description,
    )

    if get_supabase_client():
        client = get_supabase_client()
        client.table("projects").insert({
            "id": str(project.id),
            "tenant_id": str(project.tenant_id),
            "name": project.name,
            "currency": project.currency,
            "description": project.description,
        }).execute()
    else:
        _project_store["projects"][str(project.id)] = project

    return project


def ensure_default_project(tenant_id: UUID) -> LocalProject:
    existing = list_projects(tenant_id)
    if existing:
        return existing[0]
    return create_project(tenant_id, name="Default Business")


def count_project_extractions(tenant_id: UUID, project_id: UUID) -> int:
    if get_supabase_client():
        client = get_supabase_client()
        result = (
            client.table("extraction_runs")
            .select("id", count="exact")
            .eq("tenant_id", str(tenant_id))
            .eq("project_id", str(project_id))
            .execute()
        )
        return result.count or 0

    runs: dict = extraction_store["extraction_runs"]
    return sum(
        1
        for r in runs.values()
        if isinstance(r, LocalExtractionRun)
        and r.tenant_id == tenant_id
        and r.project_id == project_id
    )


def count_project_documents(tenant_id: UUID, project_id: UUID) -> int:
    if get_supabase_client():
        client = get_supabase_client()
        result = (
            client.table("documents")
            .select("id", count="exact")
            .eq("tenant_id", str(tenant_id))
            .eq("project_id", str(project_id))
            .execute()
        )
        return result.count or 0

    docs: dict = extraction_store["documents"]
    return sum(
        1
        for d in docs.values()
        if isinstance(d, LocalDocument) and d.tenant_id == tenant_id and d.project_id == project_id
    )
