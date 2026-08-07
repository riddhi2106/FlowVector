-- FlowVector: Projects (businesses/ventures) within a tenant

CREATE TABLE IF NOT EXISTS projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    name TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD',
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, name)
);

ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS project_id UUID REFERENCES projects(id) ON DELETE CASCADE;

ALTER TABLE extraction_runs
    ADD COLUMN IF NOT EXISTS project_id UUID REFERENCES projects(id) ON DELETE CASCADE;

CREATE INDEX IF NOT EXISTS idx_projects_tenant
    ON projects (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_documents_project
    ON documents (project_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_extraction_runs_project
    ON extraction_runs (project_id, started_at DESC);

ALTER TABLE projects ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS projects_tenant_isolation ON projects;
CREATE POLICY projects_tenant_isolation ON projects
    FOR ALL USING (tenant_id = auth.uid());

-- Re-assert document/extraction policies include project scope via tenant
-- (project_id validated in application layer)
