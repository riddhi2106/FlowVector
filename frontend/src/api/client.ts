import { supabase, authEnabled } from "../lib/supabase";

/** Empty in dev (Vite proxy) or on Vercel (serverless /api proxy). Set VITE_API_URL only for direct cross-origin calls. */
const API_BASE = normalizeApiBase(import.meta.env.VITE_API_URL ?? "");

function normalizeApiBase(base: string): string {
  const trimmed = base.trim().replace(/\/$/, "");
  if (!trimmed) return "";
  if (trimmed.endsWith("/api/v1")) return trimmed.slice(0, -"/api/v1".length);
  if (trimmed.endsWith("/api")) return trimmed.slice(0, -"/api".length);
  return trimmed;
}

function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

export class AuthRequiredError extends Error {
  constructor(message = "Authentication required") {
    super(message);
    this.name = "AuthRequiredError";
  }
}

async function authHeaders(): Promise<HeadersInit> {
  if (!authEnabled || !supabase) return {};
  const {
    data: { session },
    error,
  } = await supabase.auth.getSession();
  if (error || !session?.access_token) return {};
  const expiresAt = session.expires_at ?? 0;
  if (expiresAt * 1000 < Date.now() + 60_000) {
    const { data: refreshed } = await supabase.auth.refreshSession();
    const token = refreshed.session?.access_token ?? session.access_token;
    return { Authorization: `Bearer ${token}` };
  }
  return { Authorization: `Bearer ${session.access_token}` };
}

export type DocumentType =
  | "invoice"
  | "resume"
  | "contract"
  | "receipt"
  | "bank_statement"
  | "other";

export type ExtractionRunStatus =
  | "CREATED"
  | "EXTRACTING_TEXT"
  | "CLASSIFYING"
  | "EXTRACTING"
  | "VALIDATING"
  | "COMPLETED"
  | "FAILED";

export interface DocumentUploadResponse {
  document_id: string;
  extraction_run_id: string | null;
  filename: string;
  mime_type: string;
  page_count: number | null;
  message: string;
  status?: ExtractionRunStatus;
}

export interface ExtractionRunSummary {
  run_id: string;
  document_id: string;
  filename: string | null;
  status: ExtractionRunStatus;
  document_type: DocumentType | null;
  detected_type: DocumentType | null;
  type_confidence: number | null;
  extraction_validated: boolean | null;
  started_at: string;
  completed_at: string | null;
}

export interface ExtractionRunDetail {
  run_id: string;
  document_id: string;
  filename: string | null;
  mime_type: string | null;
  status: ExtractionRunStatus;
  document_type: DocumentType | null;
  detected_type: DocumentType | null;
  type_confidence: number | null;
  schema_version: string;
  extracted_data: Record<string, unknown> | null;
  field_confidence: Record<string, number> | null;
  validation_errors: string[] | null;
  extraction_validated: boolean | null;
  error_message: string | null;
  extracted_text_preview: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface ProjectSummary {
  project_id: string;
  name: string;
  currency: string;
  description: string | null;
  document_count: number;
  extraction_count: number;
  created_at: string;
}

export interface ExtractionDashboardSummary {
  project_id: string | null;
  total_documents: number;
  total_extractions: number;
  completed_count: number;
  failed_count: number;
  by_type: Record<string, number>;
  recent_runs: ExtractionRunSummary[];
}

export interface CashFlowEvent {
  event_date: string;
  amount: number;
  description: string;
  category: string;
  document_type: DocumentType;
  source_run_id: string;
  source_filename: string | null;
  is_duplicate?: boolean;
  duplicate_matched_to?: string | null;
}

export interface CashFlowAnalysis {
  project_id: string;
  currency: string;
  metrics: Record<string, number | string | null>;
  inflows: CashFlowEvent[];
  outflows: CashFlowEvent[];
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
  };
  monthly_forecast: {
    historical?: {
      month: string;
      net_cash_flow: number;
      inflows: number;
      outflows: number;
    }[];
    predictions?: {
      month: string;
      projected_net: number;
      projected_balance: number;
      confidence_low: number;
      confidence_high: number;
    }[];
    method?: string;
    message?: string;
  };
  data_quality: {
    level: "insufficient" | "limited" | "moderate" | "good";
    score: number;
    transaction_count: number;
    months_of_history: number;
    has_bank_statement: boolean;
    bank_balance_available: boolean;
    runway_reliable: boolean;
    forecast_reliable: boolean;
    recommendations: string[];
  };
  insights: { type: string; title: string; message: string }[];
  actions?: {
    id: string;
    priority: number;
    severity: "critical" | "high" | "medium" | "low" | string;
    category: string;
    title: string;
    action: string;
    rationale: string;
    metric_refs: string[];
  }[];
  deduplication: {
    bank_events: number;
    document_events: number;
    other_events: number;
    duplicates_removed: number;
    unmatched_documents: number;
  };
  anomalies: { date: string; description: string; amount: number; reason: string }[];
  recurring_expenses: {
    merchant: string;
    avg_amount: number;
    frequency_days: number;
    occurrences: number;
  }[];
  documents_processed: number;
  events_collected: number;
  by_document_type: Record<string, number>;
  narrative: string | null;
}

async function handleUnauthorized(): Promise<never> {
  if (authEnabled && supabase) {
    await supabase.auth.signOut();
    if (window.location.pathname !== "/login") {
      window.location.replace("/login");
    }
  }
  throw new AuthRequiredError();
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (res.status === 401) {
    return handleUnauthorized();
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = body.detail ?? `Request failed (${res.status})`;
    if (res.status === 404 && detail === "Not Found") {
      throw new Error(
        `${detail} — check VITE_API_URL / BACKEND_URL on Vercel points to your Render API (not the Vercel site URL).`,
      );
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.json();
}

export async function fetchProjects(): Promise<ProjectSummary[]> {
  const res = await fetch(apiUrl("/api/v1/projects"), { headers: await authHeaders() });
  const body = await handleResponse<{ projects: ProjectSummary[] }>(res);
  return body.projects;
}

export async function createProject(name: string): Promise<ProjectSummary> {
  const res = await fetch(apiUrl("/api/v1/projects"), {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(await authHeaders()) },
    body: JSON.stringify({ name }),
  });
  return handleResponse<ProjectSummary>(res);
}

export async function uploadDocument(
  file: File,
  projectId: string,
  documentType?: DocumentType,
): Promise<DocumentUploadResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("project_id", projectId);
  if (documentType) form.append("document_type", documentType);
  const res = await fetch(apiUrl("/api/v1/documents/upload"), {
    method: "POST",
    headers: await authHeaders(),
    body: form,
  });
  return handleResponse<DocumentUploadResponse>(res);
}

export async function fetchExtractionDetail(runId: string): Promise<ExtractionRunDetail> {
  const res = await fetch(apiUrl(`/api/v1/extractions/${runId}`), { headers: await authHeaders() });
  return handleResponse<ExtractionRunDetail>(res);
}

export async function fetchExtractions(projectId: string, limit = 50): Promise<ExtractionRunSummary[]> {
  const res = await fetch(
    apiUrl(`/api/v1/extractions?project_id=${encodeURIComponent(projectId)}&limit=${limit}`),
    { headers: await authHeaders() },
  );
  const body = await handleResponse<{ runs: ExtractionRunSummary[] }>(res);
  return body.runs;
}

export async function deleteExtraction(runId: string): Promise<void> {
  const res = await fetch(apiUrl(`/api/v1/extractions/${runId}`), {
    method: "DELETE",
    headers: await authHeaders(),
  });
  await handleResponse(res);
}

export async function clearProjectExtractions(projectId: string): Promise<{ deleted: number }> {
  const res = await fetch(
    apiUrl(`/api/v1/extractions?project_id=${encodeURIComponent(projectId)}`),
    { method: "DELETE", headers: await authHeaders() },
  );
  return handleResponse<{ deleted: number }>(res);
}

export async function fetchDashboardSummary(projectId: string): Promise<ExtractionDashboardSummary> {
  const res = await fetch(
    apiUrl(`/api/v1/dashboard/summary?project_id=${encodeURIComponent(projectId)}`),
    { headers: await authHeaders() },
  );
  return handleResponse<ExtractionDashboardSummary>(res);
}

export async function fetchCashFlowAnalysis(projectId: string): Promise<CashFlowAnalysis> {
  const res = await fetch(
    apiUrl(`/api/v1/cashflow/analysis?project_id=${encodeURIComponent(projectId)}`),
    { headers: await authHeaders() },
  );
  return handleResponse<CashFlowAnalysis>(res);
}

export interface PlaidStatus {
  project_id: string;
  connected: boolean;
  configured: boolean;
  sandbox_available: boolean;
  account_name: string | null;
  item_id: string | null;
  last_synced_at: string | null;
  transaction_count: number | null;
}

export async function fetchPlaidStatus(projectId: string): Promise<PlaidStatus> {
  const res = await fetch(
    apiUrl(`/api/v1/plaid/status?project_id=${encodeURIComponent(projectId)}`),
    { headers: await authHeaders() },
  );
  return handleResponse<PlaidStatus>(res);
}

export async function fetchPlaidLinkToken(projectId: string): Promise<{ link_token: string }> {
  const res = await fetch(
    apiUrl(`/api/v1/plaid/link-token?project_id=${encodeURIComponent(projectId)}`),
    { headers: await authHeaders() },
  );
  return handleResponse<{ link_token: string }>(res);
}

export async function exchangePlaidToken(
  projectId: string,
  publicToken: string,
  accountName: string,
): Promise<{ item_id: string; message: string }> {
  const res = await fetch(apiUrl("/api/v1/plaid/exchange"), {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(await authHeaders()) },
    body: JSON.stringify({
      project_id: projectId,
      public_token: publicToken,
      account_name: accountName,
    }),
  });
  return handleResponse(res);
}

export async function syncPlaid(
  projectId: string,
  accountName?: string,
): Promise<{ transaction_count: number; message: string }> {
  const res = await fetch(apiUrl("/api/v1/plaid/sync"), {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(await authHeaders()) },
    body: JSON.stringify({ project_id: projectId, account_name: accountName }),
  });
  return handleResponse(res);
}

export async function syncPlaidSandboxDemo(
  projectId: string,
): Promise<{ transaction_count: number; message: string }> {
  const res = await fetch(
    apiUrl(`/api/v1/plaid/sandbox/demo?project_id=${encodeURIComponent(projectId)}`),
    { method: "POST", headers: await authHeaders() },
  );
  return handleResponse(res);
}

export async function downloadExtractionExport(runId: string, format: "csv" | "json"): Promise<void> {
  const res = await fetch(apiUrl(`/api/v1/extractions/${runId}/export?format=${format}`), {
    headers: await authHeaders(),
  });
  if (res.status === 401) {
    return handleUnauthorized();
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Export failed (${res.status})`);
  }
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const match = disposition.match(/filename="([^"]+)"/);
  const filename = match?.[1] ?? `flowvector-extraction-${runId.slice(0, 8)}.${format}`;
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}
