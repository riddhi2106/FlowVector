from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    currency: str = Field(default="USD", max_length=3)
    description: str | None = None


class ProjectSummary(BaseModel):
    project_id: UUID
    name: str
    currency: str
    description: str | None = None
    document_count: int = 0
    extraction_count: int = 0
    created_at: datetime


class ProjectListResponse(BaseModel):
    projects: list[ProjectSummary]
    active_project_id: UUID | None = None
