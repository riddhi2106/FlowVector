-- FlowVector: Canonical Ledger + AnalysisRun schema
-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ---------------------------------------------------------------------------
-- Accounts
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    name TEXT NOT NULL,
    account_type TEXT NOT NULL DEFAULT 'checking',
    currency TEXT NOT NULL DEFAULT 'USD',
    external_id TEXT,
    provider TEXT NOT NULL DEFAULT 'csv',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, external_id, provider)
);

-- ---------------------------------------------------------------------------
-- Balances (point-in-time snapshots)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS balances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    account_id UUID NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    balance_date DATE NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (account_id, balance_date)
);

-- ---------------------------------------------------------------------------
-- Transactions (Canonical Ledger)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    account_id UUID NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    transaction_date DATE NOT NULL,
    description TEXT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD',
    category TEXT,
    merchant TEXT,
    external_id TEXT,
    source TEXT NOT NULL DEFAULT 'csv',
    raw_payload_id UUID,
    is_duplicate BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, account_id, external_id, source)
);

CREATE INDEX IF NOT EXISTS idx_transactions_tenant_date
    ON transactions (tenant_id, transaction_date DESC);

CREATE INDEX IF NOT EXISTS idx_transactions_account_date
    ON transactions (account_id, transaction_date DESC);

-- ---------------------------------------------------------------------------
-- Data snapshots (immutable ingestion batches)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS data_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    source TEXT NOT NULL,
    storage_path TEXT,
    transaction_count INTEGER NOT NULL DEFAULT 0,
    date_range_start DATE,
    date_range_end DATE,
    quality_score NUMERIC(5, 2),
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Analysis runs (immutable results)
-- ---------------------------------------------------------------------------
CREATE TYPE analysis_run_status AS ENUM (
    'CREATED',
    'VALIDATING_DATA',
    'RUNNING_ANALYSIS',
    'VALIDATING_RESULTS',
    'GENERATING_INSIGHTS',
    'COMPLETED',
    'FAILED'
);

CREATE TABLE IF NOT EXISTS analysis_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    snapshot_id UUID NOT NULL REFERENCES data_snapshots(id),
    status analysis_run_status NOT NULL DEFAULT 'CREATED',
    model_versions JSONB NOT NULL DEFAULT '{}',
    metrics JSONB,
    forecast JSONB,
    anomalies JSONB,
    recurring_expenses JSONB,
    narrative TEXT,
    narrative_validated BOOLEAN,
    validation_errors JSONB,
    error_message TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_analysis_runs_tenant_created
    ON analysis_runs (tenant_id, created_at DESC);

-- ---------------------------------------------------------------------------
-- Row-Level Security
-- ---------------------------------------------------------------------------
ALTER TABLE accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE balances ENABLE ROW LEVEL SECURITY;
ALTER TABLE transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE data_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE analysis_runs ENABLE ROW LEVEL SECURITY;

-- Tenant isolation: auth.uid() maps to tenant_id for prototype single-user-per-tenant
CREATE POLICY accounts_tenant_isolation ON accounts
    FOR ALL USING (tenant_id = auth.uid());

CREATE POLICY balances_tenant_isolation ON balances
    FOR ALL USING (tenant_id = auth.uid());

CREATE POLICY transactions_tenant_isolation ON transactions
    FOR ALL USING (tenant_id = auth.uid());

CREATE POLICY snapshots_tenant_isolation ON data_snapshots
    FOR ALL USING (tenant_id = auth.uid());

CREATE POLICY analysis_runs_tenant_isolation ON analysis_runs
    FOR ALL USING (tenant_id = auth.uid());
