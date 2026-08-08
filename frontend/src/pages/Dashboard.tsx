import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchDashboardSummary, type ExtractionDashboardSummary } from "../api/client";
import { useProject } from "../context/ProjectContext";

function typeLabel(t: string) {
  return t.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export default function Dashboard() {
  const { activeProject, loading: projectLoading } = useProject();
  const [data, setData] = useState<ExtractionDashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeProject) {
      setLoading(false);
      return;
    }
    setLoading(true);
    fetchDashboardSummary(activeProject.project_id)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [activeProject?.project_id]);

  if (projectLoading || loading) return <p className="text-slate-400">Loading dashboard…</p>;

  if (error) {
    return (
      <div className="rounded-xl border border-red-900/50 bg-red-950/30 p-6 text-red-300">
        Failed to load dashboard: {error}
      </div>
    );
  }

  if (!data?.total_extractions) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900 p-12 text-center">
        <h1 className="text-2xl font-semibold">No documents yet</h1>
        <p className="mt-2 text-slate-400">
          Upload a PDF or image — invoice, resume, contract — to extract structured data.
        </p>
        <Link
          to="/app/extract"
          className="mt-6 inline-block rounded-lg bg-brand-600 px-6 py-3 text-sm font-medium text-white hover:bg-brand-700"
        >
          Extract document
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Document intelligence</h1>
          <p className="mt-1 text-sm text-slate-400">
            Structured extraction from PDFs and images
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            to="/app/cashflow"
            className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800"
          >
            Cash flow
          </Link>
          <Link
            to="/app/extract"
            className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
          >
            + Extract
          </Link>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Documents" value={data.total_documents} />
        <StatCard label="Extractions" value={data.total_extractions} />
        <StatCard label="Completed" value={data.completed_count} accent="positive" />
        <StatCard label="Failed" value={data.failed_count} accent={data.failed_count ? "warning" : "default"} />
      </div>

      {Object.keys(data.by_type).length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
          <h2 className="mb-4 text-lg font-semibold">By document type</h2>
          <div className="flex flex-wrap gap-3">
            {Object.entries(data.by_type).map(([type, count]) => (
              <span
                key={type}
                className="rounded-full border border-slate-700 bg-slate-800 px-4 py-1.5 text-sm text-slate-300"
              >
                {typeLabel(type)}: {count}
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Recent extractions</h2>
          <Link to="/app/history" className="text-sm text-brand-400 hover:text-brand-300">
            View all →
          </Link>
        </div>
        <ul className="divide-y divide-slate-800">
          {data.recent_runs.map((run) => (
            <li key={run.run_id} className="flex items-center justify-between py-3">
              <div>
                <p className="font-medium text-slate-200">{run.filename ?? "Document"}</p>
                <p className="text-sm text-slate-500">
                  {typeLabel(run.document_type ?? run.detected_type ?? "other")} ·{" "}
                  {new Date(run.completed_at ?? run.started_at).toLocaleString()}
                </p>
              </div>
              {run.status === "COMPLETED" ? (
                <Link
                  to={`/app/extractions/${run.run_id}`}
                  className="text-sm text-brand-400 hover:text-brand-300"
                >
                  View
                </Link>
              ) : (
                <span className="text-xs text-slate-500">{run.status}</span>
              )}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  accent = "default",
}: {
  label: string;
  value: number;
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
    </div>
  );
}
