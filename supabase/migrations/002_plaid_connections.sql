-- Plaid connection tokens (service-role access only in prototype)
CREATE TABLE IF NOT EXISTS plaid_connections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL UNIQUE,
    item_id TEXT NOT NULL,
    access_token TEXT NOT NULL,
    account_name TEXT NOT NULL DEFAULT 'Plaid Account',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE plaid_connections ENABLE ROW LEVEL SECURITY;

CREATE POLICY plaid_connections_tenant_isolation ON plaid_connections
    FOR ALL USING (tenant_id = auth.uid());
