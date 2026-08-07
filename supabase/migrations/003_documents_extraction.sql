-- FlowVector: Document extraction schema (pivot from ledger-first to document intelligence)

CREATE TYPE document_type AS ENUM (
    'invoice',
    'resume',
    'contract',
    'receipt',
    'bank_statement',
    'other'
);

CREATE TYPE extraction_run_status AS ENUM (
    'CREATED',
    'EXTRACTING_TEXT',
    'CLASSIFYING',
    'EXTRACTING',
    'VALIDATING',
    'COMPLETED',
    'FAILED'
);

CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    filename TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    file_size INTEGER NOT NULL DEFAULT 0,
    page_count INTEGER,
    storage_path TEXT,
    extracted_text TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS extraction_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    status extraction_run_status NOT NULL DEFAULT 'CREATED',
    document_type document_type,
    detected_type document_type,
    type_confidence NUMERIC(5, 2),
    schema_version TEXT NOT NULL DEFAULT '1.0.0',
    extracted_data JSONB,
    field_confidence JSONB,
    validation_errors JSONB,
    extraction_validated BOOLEAN,
    error_message TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_documents_tenant_created
    ON documents (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_extraction_runs_tenant_created
    ON extraction_runs (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_extraction_runs_document
    ON extraction_runs (document_id);

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE extraction_runs ENABLE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_isolation ON documents
    FOR ALL USING (tenant_id = auth.uid());

CREATE POLICY extraction_runs_tenant_isolation ON extraction_runs
    FOR ALL USING (tenant_id = auth.uid());
