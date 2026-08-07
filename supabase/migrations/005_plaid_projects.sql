-- Scope Plaid connections per project (one bank link per project)
ALTER TABLE plaid_connections
    ADD COLUMN IF NOT EXISTS project_id UUID REFERENCES projects(id) ON DELETE CASCADE;

DROP POLICY IF EXISTS plaid_connections_tenant_isolation ON plaid_connections;

ALTER TABLE plaid_connections DROP CONSTRAINT IF EXISTS plaid_connections_tenant_id_key;

CREATE UNIQUE INDEX IF NOT EXISTS plaid_connections_tenant_project_uidx
    ON plaid_connections (tenant_id, project_id);

CREATE POLICY plaid_connections_tenant_isolation ON plaid_connections
    FOR ALL USING (tenant_id = auth.uid());
