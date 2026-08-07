import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  downloadExtractionExport,
  fetchExtractions,
  type ExtractionRunSummary,
} from "../api/client";
import { useProject } from "../context/ProjectContext";

function typeLabel(t: string | null) {
  if (!t) return "—";
  return t.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function statusBadge(status: ExtractionRunSummary["status"]) {
  const styles: Record<string, string> = {
    COMPLETED: "bg-emerald-950/50 text-emerald-300 border-emerald-900/50",
    FAILED: "bg-red-950/50 text-red-300 border-red-900/50",
  };
  return (
    <span
      className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium ${
        styles[status] ?? "bg-slate-800 text-slate-300 border-slate-700"
      }`}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}

export default function History() {
  const { activeProject, loading: projectLoading } = useProject();
  const [runs, setRuns] = useState<ExtractionRunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  useEffect(() => {
    if (!activeProject) {
      setLoading(false);
      return;
    }
    setLoading(true);
    fetchExtractions(activeProject.project_id)
      .then(setRuns)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [activeProject?.project_id]);

  async function handleExport(runId: string, format: "csv" | "json") {
    setExporting(`${runId}-${format}`);
    try {
      await downloadExtractionExport(runId, format);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed");
    } finally {
      setExporting(null);
    }
  }

  if (projectLoading || loading) return <p className="text-slate-400">Loading history…</p>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Extraction history</h1>
        <p className="mt-1 text-sm text-slate-400">All document extractions for your account.</p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-900/50 bg-red-950/30 p-4 text-sm text-red-300">
          {error}
        </div>
      )}

      {!runs.length ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-12 text-center">
          <h2 className="text-lg font-semibold">No extractions yet</h2>
          <Link
            to="/extract"
            className="mt-6 inline-block rounded-lg bg-brand-600 px-6 py-3 text-sm font-medium text-white hover:bg-brand-700"
          >
            Extract a document
          </Link>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-800">
          <table className="min-w-full divide-y divide-slate-800">
            <thead className="bg-slate-900/80">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase text-slate-400">File</th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase text-slate-400">Type</th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase text-slate-400">Status</th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase text-slate-400">Validated</th>
                <th className="px-4 py-3 text-right text-xs font-medium uppercase text-slate-400">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 bg-slate-950/50">
              {runs.map((run) => (
                <tr key={run.run_id} className="hover:bg-slate-900/40">
                  <td className="px-4 py-3 text-sm text-slate-300">
                    {run.filename ?? "Document"}
                    <p className="text-xs text-slate-500">
                      {new Date(run.completed_at ?? run.started_at).toLocaleString()}
                    </p>
                  </td>
                  <td className="px-4 py-3 text-sm text-slate-400">
                    {typeLabel(run.document_type ?? run.detected_type)}
                  </td>
                  <td className="px-4 py-3">{statusBadge(run.status)}</td>
                  <td className="px-4 py-3 text-sm">
                    {run.extraction_validated === true && (
                      <span className="text-emerald-400">Yes</span>
                    )}
                    {run.extraction_validated === false && (
                      <span className="text-amber-400">Review</span>
                    )}
                    {run.extraction_validated == null && <span className="text-slate-500">—</span>}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex justify-end gap-2">
                      {run.status === "COMPLETED" && (
                        <Link
                          to={`/extractions/${run.run_id}`}
                          className="rounded-lg px-3 py-1.5 text-xs font-medium text-brand-400 hover:bg-slate-800"
                        >
                          View
                        </Link>
                      )}
                      <button
                        type="button"
                        disabled={exporting === `${run.run_id}-json`}
                        onClick={() => handleExport(run.run_id, "json")}
                        className="rounded-lg px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800 disabled:opacity-50"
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
