import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  downloadAnalysisExport,
  fetchAnalysisRuns,
  type AnalysisRunSummary,
} from "../api/client";

function formatCurrency(n: number | null | undefined) {
  if (n == null) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(n);
}

function statusBadge(status: AnalysisRunSummary["status"]) {
  const styles: Record<string, string> = {
    COMPLETED: "bg-emerald-950/50 text-emerald-300 border-emerald-900/50",
    FAILED: "bg-red-950/50 text-red-300 border-red-900/50",
  };
  const defaultStyle = "bg-slate-800 text-slate-300 border-slate-700";
  return (
    <span
      className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium ${
        styles[status] ?? defaultStyle
      }`}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}

export default function History() {
  const [runs, setRuns] = useState<AnalysisRunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  useEffect(() => {
    fetchAnalysisRuns()
      .then(setRuns)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  async function handleExport(runId: string, format: "csv" | "json") {
    setExporting(`${runId}-${format}`);
    try {
      await downloadAnalysisExport(runId, format);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed");
    } finally {
      setExporting(null);
    }
  }

  if (loading) {
    return <p className="text-slate-400">Loading run history…</p>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Analysis history</h1>
        <p className="mt-1 text-sm text-slate-400">
          Past runs for your account. View results or download an audit export.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-900/50 bg-red-950/30 p-4 text-sm text-red-300">
          {error}
        </div>
      )}

      {!runs.length ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-12 text-center">
          <h2 className="text-lg font-semibold">No runs yet</h2>
          <p className="mt-2 text-sm text-slate-400">
            Upload a CSV or connect Plaid to create your first analysis run.
          </p>
          <Link
            to="/upload"
            className="mt-6 inline-block rounded-lg bg-brand-600 px-6 py-3 text-sm font-medium text-white hover:bg-brand-700"
          >
            Upload data
          </Link>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-800">
          <table className="min-w-full divide-y divide-slate-800">
            <thead className="bg-slate-900/80">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-slate-400">
                  Date
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-slate-400">
                  Source
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-slate-400">
                  Status
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-slate-400">
                  Cash
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-slate-400">
                  Runway
                </th>
                <th className="px-4 py-3 text-right text-xs font-medium uppercase tracking-wide text-slate-400">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 bg-slate-950/50">
              {runs.map((run) => (
                <tr key={run.run_id} className="hover:bg-slate-900/40">
                  <td className="px-4 py-3 text-sm text-slate-300">
                    {new Date(run.completed_at ?? run.started_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-sm text-slate-400">
                    {run.source ?? "—"}
                    {run.transaction_count != null && (
                      <span className="ml-1 text-slate-500">({run.transaction_count} txns)</span>
                    )}
                  </td>
                  <td className="px-4 py-3">{statusBadge(run.status)}</td>
                  <td className="px-4 py-3 text-sm text-slate-300">
                    {formatCurrency(run.cash_position)}
                  </td>
                  <td className="px-4 py-3 text-sm text-slate-300">
                    {run.runway_days != null ? `${Math.round(run.runway_days)} days` : "—"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex items-center justify-end gap-2">
                      {run.status === "COMPLETED" && (
                        <Link
                          to={`/?run_id=${run.run_id}`}
                          className="rounded-lg px-3 py-1.5 text-xs font-medium text-brand-400 hover:bg-slate-800"
                        >
                          View
                        </Link>
                      )}
                      <button
                        type="button"
                        disabled={exporting === `${run.run_id}-csv`}
                        onClick={() => handleExport(run.run_id, "csv")}
                        className="rounded-lg px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-800 disabled:opacity-50"
                      >
                        CSV
                      </button>
                      <button
                        type="button"
                        disabled={exporting === `${run.run_id}-json`}
                        onClick={() => handleExport(run.run_id, "json")}
                        className="rounded-lg px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-800 disabled:opacity-50"
                      >
                        JSON
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
