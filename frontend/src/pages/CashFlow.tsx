import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchCashFlowAnalysis, type CashFlowAnalysis } from "../api/client";
import ForecastChart from "../components/ForecastChart";
import MonthlyForecastChart from "../components/MonthlyForecastChart";
import PlaidConnect from "../components/PlaidConnect";
import { useProject } from "../context/ProjectContext";
import { formatMoney } from "../lib/formatMoney";

const INSIGHT_STYLES: Record<string, string> = {
  critical: "border-red-800/60 bg-red-950/30 text-red-200",
  warning: "border-amber-800/60 bg-amber-950/30 text-amber-200",
  positive: "border-emerald-800/60 bg-emerald-950/30 text-emerald-200",
  info: "border-slate-700 bg-slate-800/50 text-slate-300",
};

const ACTION_STYLES: Record<string, string> = {
  critical: "border-red-800/60 bg-red-950/25",
  high: "border-amber-800/60 bg-amber-950/20",
  medium: "border-slate-700 bg-slate-900",
  low: "border-slate-800 bg-slate-900/80",
};

const ACTION_BADGE: Record<string, string> = {
  critical: "bg-red-950/60 text-red-300 border-red-900/50",
  high: "bg-amber-950/50 text-amber-300 border-amber-900/40",
  medium: "bg-slate-800 text-slate-300 border-slate-700",
  low: "bg-emerald-950/40 text-emerald-300 border-emerald-900/40",
};

function FlowList({
  title,
  events,
  variant,
  currency,
}: {
  title: string;
  events: CashFlowAnalysis["inflows"];
  variant: "inflow" | "outflow";
  currency: string;
}) {
  const color = variant === "inflow" ? "text-emerald-400" : "text-red-400";
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
      <h2 className="mb-4 text-lg font-semibold">{title}</h2>
      {!events.length ? (
        <p className="text-sm text-slate-500">No {variant}s from extracted documents yet.</p>
      ) : (
        <ul className="max-h-80 space-y-3 overflow-y-auto">
          {events.map((e, i) => (
            <li key={i} className="flex items-start justify-between gap-4 text-sm">
              <div className="min-w-0">
                <p className="truncate text-slate-200">{e.description}</p>
                <p className="text-xs text-slate-500">
                  {e.event_date} · {e.category.replace(/_/g, " ")}
                  {e.source_filename && ` · ${e.source_filename}`}
                </p>
              </div>
              <span className={`shrink-0 font-medium ${color}`}>
                {formatMoney(Math.abs(e.amount), currency)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function DataQualityBanner({
  dq,
  dedup,
}: {
  dq: CashFlowAnalysis["data_quality"];
  dedup?: CashFlowAnalysis["deduplication"];
}) {
  const levelColors: Record<string, string> = {
    insufficient: "border-red-800/50 bg-red-950/20",
    limited: "border-amber-800/50 bg-amber-950/20",
    moderate: "border-blue-800/50 bg-blue-950/20",
    good: "border-emerald-800/50 bg-emerald-950/20",
  };

  return (
    <div className={`rounded-xl border p-5 ${levelColors[dq.level] ?? levelColors.limited}`}>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-slate-200">
            Data quality: <span className="capitalize">{dq.level}</span>
            <span className="ml-2 text-slate-400">({dq.score}/100)</span>
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {dq.transaction_count} transactions · {dq.months_of_history} months of history
            {dq.has_bank_statement ? " · bank statements included" : " · no bank statements"}
          </p>
        </div>
        {!dq.runway_reliable && (
          <span className="rounded-full bg-slate-800 px-3 py-1 text-xs text-slate-300">
            Runway requires bank closing balance
          </span>
        )}
      </div>
      {dq.recommendations.length > 0 && (
        <ul className="mt-3 space-y-1 text-sm text-slate-400">
          {dq.recommendations.map((r, i) => (
            <li key={i}>• {r}</li>
          ))}
        </ul>
      )}
      {dedup && dedup.duplicates_removed > 0 && (
        <p className="mt-3 text-sm text-slate-300">
          {dedup.duplicates_removed} invoice/receipt{" "}
          {dedup.duplicates_removed === 1 ? "entry" : "entries"} matched bank lines and were
          excluded from totals. {dedup.unmatched_documents} document{" "}
          {dedup.unmatched_documents === 1 ? "entry" : "entries"} kept as unmatched.
        </p>
      )}
    </div>
  );
}

export default function CashFlow() {
  const { activeProject, loading: projectLoading } = useProject();
  const [data, setData] = useState<CashFlowAnalysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    if (!activeProject) {
      setLoading(false);
      return;
    }
    setLoading(true);
    fetchCashFlowAnalysis(activeProject.project_id)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [activeProject?.project_id, refreshKey]);

  if (projectLoading || loading) {
    return <p className="text-slate-400">Analyzing collected documents…</p>;
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-900/50 bg-red-950/30 p-6 text-red-300">
        Failed to load cash flow analysis: {error}
      </div>
    );
  }

  if (!data?.events_collected) {
    return (
      <div className="space-y-6">
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-12 text-center">
          <h1 className="text-2xl font-semibold">No cash flow data yet</h1>
          <p className="mt-2 text-slate-400">
            Connect a bank account via Plaid or upload invoices, receipts, and bank statements.
          </p>
          <Link
            to="/app/extract"
            className="mt-6 inline-block rounded-lg bg-brand-600 px-6 py-3 text-sm font-medium text-white hover:bg-brand-700"
          >
            Extract documents
          </Link>
        </div>
        {activeProject && (
          <PlaidConnect
            projectId={activeProject.project_id}
            onSynced={() => setRefreshKey((k) => k + 1)}
          />
        )}
      </div>
    );
  }

  const m = data.metrics;
  const dq = data.data_quality;
  const currency = data.currency || activeProject?.currency || "USD";
  const money = (n: number | null | undefined) => formatMoney(n, currency);
  const runwayDisplay =
    dq.runway_reliable && m.runway_months != null
      ? `${m.runway_months} mo`
      : dq.runway_reliable && m.runway_days != null
        ? `${m.runway_days} days`
        : "—";

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Cash flow analysis</h1>
          <p className="mt-1 text-sm text-slate-400">
            {data.documents_processed} documents · {data.events_collected} cash events · {currency}
          </p>
        </div>
        <Link
          to="/app/extract"
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
        >
          + Add documents
        </Link>
      </div>

      {dq && <DataQualityBanner dq={dq} dedup={data.deduplication} />}

      {activeProject && (
        <PlaidConnect
          projectId={activeProject.project_id}
          onSynced={() => setRefreshKey((k) => k + 1)}
        />
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <MetricCard
          label="Cash position"
          value={money(m.cash_position as number)}
          sub={
            m.cash_position_source === "bank_statement"
              ? "From bank statement"
              : "Estimated"
          }
        />
        <MetricCard label="Net cash flow" value={money(m.net_cash_flow as number)} />
        <MetricCard label="Total inflows" value={money(m.total_inflows as number)} accent="positive" />
        <MetricCard label="Total outflows" value={money(m.total_outflows as number)} accent="warning" />
        <MetricCard
          label="Runway"
          value={runwayDisplay}
          sub={
            m.burn_rate_monthly
              ? `Burn ~${money(m.burn_rate_monthly as number)}/mo`
              : undefined
          }
        />
      </div>

      {(data.actions?.length ?? 0) > 0 && (
        <div className="space-y-3">
          <div>
            <h2 className="text-lg font-semibold">Cash operating guide</h2>
            <p className="mt-1 text-sm text-slate-400">
              Ranked moves to protect cash — each action cites verified metrics (not freeform AI advice).
            </p>
          </div>
          <ol className="space-y-3">
            {data.actions!.map((item, index) => (
              <li
                key={item.id}
                className={`rounded-xl border p-5 ${ACTION_STYLES[item.severity] ?? ACTION_STYLES.medium}`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-xs uppercase tracking-wide text-slate-500">
                      #{index + 1} · {item.category}
                    </p>
                    <p className="mt-1 text-base font-semibold text-slate-100">{item.title}</p>
                  </div>
                  <span
                    className={`shrink-0 rounded-md border px-2.5 py-0.5 text-xs font-medium ${
                      ACTION_BADGE[item.severity] ?? ACTION_BADGE.medium
                    }`}
                  >
                    {item.severity}
                  </span>
                </div>
                <p className="mt-3 text-sm font-medium text-brand-400">Do this: {item.action}</p>
                <p className="mt-2 text-sm text-slate-400">{item.rationale}</p>
                {item.metric_refs?.length > 0 && (
                  <p className="mt-3 font-mono text-[11px] leading-relaxed text-slate-500">
                    Based on: {item.metric_refs.join(" · ")}
                  </p>
                )}
              </li>
            ))}
          </ol>
        </div>
      )}

      {data.insights.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-lg font-semibold">Smart insights</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {data.insights.map((insight, i) => (
              <div
                key={i}
                className={`rounded-lg border p-4 ${INSIGHT_STYLES[insight.type] ?? INSIGHT_STYLES.info}`}
              >
                <p className="font-medium">{insight.title}</p>
                <p className="mt-1 text-sm opacity-90">{insight.message}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {data.narrative && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
          <h2 className="mb-3 text-lg font-semibold">AI summary</h2>
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-300">{data.narrative}</p>
        </div>
      )}

      <MonthlyForecastChart
        monthlyForecast={data.monthly_forecast ?? {}}
        forecastReliable={dq?.forecast_reliable}
        currency={currency}
      />

      <ForecastChart forecast={data.forecast} currency={currency} />

      <div className="grid gap-6 lg:grid-cols-2">
        <FlowList title="Inflows" events={data.inflows} variant="inflow" currency={currency} />
        <FlowList title="Outflows" events={data.outflows} variant="outflow" currency={currency} />
      </div>

      {data.recurring_expenses.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
          <h2 className="mb-4 text-lg font-semibold">Recurring outflows</h2>
          <ul className="space-y-2">
            {data.recurring_expenses.slice(0, 5).map((r, i) => (
              <li key={i} className="flex justify-between text-sm">
                <span className="text-slate-300">{r.merchant}</span>
                <span className="text-slate-400">
                  {money(r.avg_amount)} / {Math.round(r.frequency_days)}d
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function MetricCard({
  label,
  value,
  sub,
  accent = "default",
}: {
  label: string;
  value: string;
  sub?: string;
  accent?: "default" | "positive" | "warning";
}) {
  const colors = {
    default: "text-slate-100",
    positive: "text-emerald-400",
    warning: "text-amber-400",
  };
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
      <p className="text-xs uppercase tracking-wide text-slate-500">{label}</p>
      <p className={`mt-2 text-2xl font-bold ${colors[accent]}`}>{value}</p>
      {sub && <p className="mt-1 text-xs text-slate-500">{sub}</p>}
    </div>
  );
}
