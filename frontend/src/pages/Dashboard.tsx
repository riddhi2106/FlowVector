import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  downloadAnalysisExport,
  fetchDashboardSummary,
  type DashboardSummary,
} from "../api/client";
import AlertBanner from "../components/AlertBanner";
import ForecastChart from "../components/ForecastChart";
import MetricCard from "../components/MetricCard";
import NarrativePanel from "../components/NarrativePanel";

function formatCurrency(n: number | null | undefined) {
  if (n == null) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(n);
}

export default function Dashboard() {
  const [searchParams] = useSearchParams();
  const runId = searchParams.get("run_id") ?? undefined;
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    fetchDashboardSummary(runId)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [runId]);

  async function handleExport(format: "csv" | "json") {
    if (!data?.run_id) return;
    setExporting(format);
    try {
      await downloadAnalysisExport(data.run_id, format);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed");
    } finally {
      setExporting(null);
    }
  }

  if (loading) {
    return <p className="text-slate-400">Loading dashboard…</p>;
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-900/50 bg-red-950/30 p-6 text-red-300">
        Failed to load dashboard: {error}
      </div>
    );
  }

  if (!data?.run_id || !data.metrics) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900 p-12 text-center">
        <h1 className="text-2xl font-semibold">No analysis yet</h1>
        <p className="mt-2 text-slate-400">
          Upload a bank statement CSV to run your first cash-flow analysis.
        </p>
        <Link
          to="/upload"
          className="mt-6 inline-block rounded-lg bg-brand-600 px-6 py-3 text-sm font-medium text-white hover:bg-brand-700"
        >
          Upload CSV
        </Link>
      </div>
    );
  }

  const m = data.metrics;
  const runway = m.runway_days;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Cash-flow dashboard</h1>
          {data.completed_at && (
            <p className="mt-1 text-sm text-slate-400">
              {runId ? "Viewing run from" : "Last analysis:"}{" "}
              {new Date(data.completed_at).toLocaleString()}
            </p>
          )}
          {runId && (
            <Link to="/" className="mt-2 inline-block text-sm text-brand-400 hover:text-brand-300">
              ← Back to latest
            </Link>
          )}
        </div>
        {data.run_id && (
          <div className="flex gap-2">
            <button
              type="button"
              disabled={exporting === "csv"}
              onClick={() => handleExport("csv")}
              className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50"
            >
              Export CSV
            </button>
            <button
              type="button"
              disabled={exporting === "json"}
              onClick={() => handleExport("json")}
              className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50"
            >
              Export JSON
            </button>
            <Link
              to="/history"
              className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800"
            >
              All runs
            </Link>
          </div>
        )}
      </div>

      <AlertBanner
        runwayDays={runway}
        anomalyCount={data.anomalies?.length ?? 0}
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Cash position" value={formatCurrency(m.cash_position)} />
        <MetricCard
          label="Burn rate"
          value={`${formatCurrency(m.burn_rate_daily)}/day`}
          accent={m.burn_rate_daily ? "warning" : "default"}
        />
        <MetricCard
          label="Runway"
          value={runway != null ? `${runway} days` : "—"}
          accent={runway != null && runway < 90 ? "warning" : "default"}
        />
        <MetricCard
          label="Net cash flow"
          value={formatCurrency(m.net_cash_flow)}
          accent={(m.net_cash_flow ?? 0) >= 0 ? "positive" : "warning"}
        />
      </div>

      {data.forecast && <ForecastChart forecast={data.forecast} />}

      <div className="grid gap-6 lg:grid-cols-2">
        <NarrativePanel narrative={data.narrative} validated={data.narrative_validated} />

        <div className="space-y-6">
          <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
            <h2 className="mb-4 text-lg font-semibold">Anomalies</h2>
            {!data.anomalies?.length ? (
              <p className="text-sm text-slate-500">No unusual transactions detected.</p>
            ) : (
              <ul className="space-y-3">
                {data.anomalies.slice(0, 5).map((a, i) => (
                  <li key={i} className="flex justify-between text-sm">
                    <span className="text-slate-300">
                      {a.date} · {a.description.slice(0, 40)}
                    </span>
                    <span className="font-medium text-amber-400">{formatCurrency(a.amount)}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
            <h2 className="mb-4 text-lg font-semibold">Recurring expenses</h2>
            {!data.recurring_expenses?.length ? (
              <p className="text-sm text-slate-500">No recurring patterns found.</p>
            ) : (
              <ul className="space-y-3">
                {data.recurring_expenses.slice(0, 5).map((r, i) => (
                  <li key={i} className="flex justify-between text-sm">
                    <span className="text-slate-300">{r.merchant}</span>
                    <span className="text-slate-400">
                      {formatCurrency(r.avg_amount)} / {Math.round(r.frequency_days)}d
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
