import { supabase, authEnabled } from "../lib/supabase";

export class AuthRequiredError extends Error {
  constructor(message = "Authentication required") {
    super(message);
    this.name = "AuthRequiredError";
  }
}

async function authHeaders(): Promise<HeadersInit> {
  if (!authEnabled || !supabase) return {};
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export type AnalysisRunStatus =
  | "CREATED"
  | "VALIDATING_DATA"
  | "RUNNING_ANALYSIS"
  | "VALIDATING_RESULTS"
  | "GENERATING_INSIGHTS"
  | "COMPLETED"
  | "FAILED";

export interface IngestResponse {
  snapshot_id: string;
  transaction_count: number;
  date_range_start: string | null;
  date_range_end: string | null;
  quality_score: number;
  duplicates_found: number;
  message: string;
}

export interface AnalysisRunResponse {
  run_id: string;
  status: AnalysisRunStatus;
  message: string;
}

export interface AnalysisRunSummary {
  run_id: string;
  snapshot_id: string;
  status: AnalysisRunStatus;
  source: string | null;
  transaction_count: number | null;
  date_range_start: string | null;
  date_range_end: string | null;
  quality_score: number | null;
  cash_position: number | null;
  runway_days: number | null;
  narrative_validated: boolean | null;
  started_at: string;
  completed_at: string | null;
}

export interface DashboardSummary {
  run_id: string | null;
  status: AnalysisRunStatus | null;
  metrics: Record<string, number | null> | null;
  forecast: {
    horizons?: Record<
      string,
      {
        projected_net: number;
        projected_balance: number;
        confidence_low: number;
        confidence_high: number;
      }
    >;
    daily_series?: { date: string; amount: number }[];
    baseline_date?: string;
  } | null;
  anomalies: { date: string; description: string; amount: number; reason: string }[] | null;
  recurring_expenses: {
    merchant: string;
    avg_amount: number;
    frequency_days: number;
    occurrences: number;
  }[] | null;
  narrative: string | null;
  narrative_validated: boolean | null;
  completed_at: string | null;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (res.status === 401) {
    if (authEnabled) {
      window.location.href = "/login";
    }
    throw new AuthRequiredError();
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed (${res.status})`);
  }
  return res.json();
}

export async function ingestCsv(
  file: File,
  accountName: string,
  mapping?: { date: string; description: string; amount: string },
): Promise<IngestResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("account_name", accountName);
  if (mapping) {
    form.append("date_column", mapping.date);
    form.append("description_column", mapping.description);
    form.append("amount_column", mapping.amount);
  }
  const res = await fetch("/api/v1/ingest", {
    method: "POST",
    headers: await authHeaders(),
    body: form,
  });
  return handleResponse<IngestResponse>(res);
}

export async function runAnalysis(snapshotId: string): Promise<AnalysisRunResponse> {
  const res = await fetch("/api/v1/analysis/run", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(await authHeaders()) },
    body: JSON.stringify({ snapshot_id: snapshotId }),
  });
  return handleResponse<AnalysisRunResponse>(res);
}

export async function fetchDashboardSummary(runId?: string): Promise<DashboardSummary> {
  const query = runId ? `?run_id=${encodeURIComponent(runId)}` : "";
  const res = await fetch(`/api/v1/dashboard/summary${query}`, {
    headers: await authHeaders(),
  });
  return handleResponse<DashboardSummary>(res);
}

export async function fetchAnalysisRuns(limit = 50): Promise<AnalysisRunSummary[]> {
  const res = await fetch(`/api/v1/analysis/runs?limit=${limit}`, {
    headers: await authHeaders(),
  });
  const body = await handleResponse<{ runs: AnalysisRunSummary[] }>(res);
  return body.runs;
}

export async function downloadAnalysisExport(runId: string, format: "csv" | "json"): Promise<void> {
  const res = await fetch(`/api/v1/analysis/${runId}/export?format=${format}`, {
    headers: await authHeaders(),
  });
  if (res.status === 401) {
    if (authEnabled) window.location.href = "/login";
    throw new AuthRequiredError();
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Export failed (${res.status})`);
  }

  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const match = disposition.match(/filename="([^"]+)"/);
  const filename = match?.[1] ?? `flowvector-audit-${runId.slice(0, 8)}.${format}`;

  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export async function fetchPlaidLinkToken(): Promise<string> {
  const res = await fetch("/api/v1/plaid/link-token", { headers: await authHeaders() });
  const body = await handleResponse<{ link_token: string }>(res);
  return body.link_token;
}

export async function exchangePlaidToken(
  publicToken: string,
  accountName: string,
): Promise<void> {
  const res = await fetch("/api/v1/plaid/exchange", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(await authHeaders()) },
    body: JSON.stringify({ public_token: publicToken, account_name: accountName }),
  });
  await handleResponse(res);
}

export async function syncPlaid(runAnalysis = true): Promise<{ snapshot_id: string }> {
  const res = await fetch("/api/v1/plaid/sync", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(await authHeaders()) },
    body: JSON.stringify({ run_analysis: runAnalysis }),
  });
  const body = await handleResponse<{
    ingest: IngestResponse;
    analysis: AnalysisRunResponse | null;
  }>(res);
  if (body.analysis?.status === "FAILED") {
    throw new Error(body.analysis.message);
  }
  return { snapshot_id: body.ingest.snapshot_id };
}

export async function plaidSandboxDemo(): Promise<void> {
  const res = await fetch("/api/v1/plaid/sandbox/demo", {
    method: "POST",
    headers: await authHeaders(),
  });
  const body = await handleResponse<{
    ingest: IngestResponse;
    analysis: AnalysisRunResponse | null;
  }>(res);
  if (body.analysis?.status === "FAILED") {
    throw new Error(body.analysis.message);
  }
}
