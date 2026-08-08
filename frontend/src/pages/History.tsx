import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  clearProjectExtractions,
  deleteExtraction,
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
    CREATED: "bg-slate-800 text-slate-300 border-slate-700",
    EXTRACTING_TEXT: "bg-sky-950/40 text-sky-300 border-sky-900/50",
    CLASSIFYING: "bg-sky-950/40 text-sky-300 border-sky-900/50",
    EXTRACTING: "bg-sky-950/40 text-sky-300 border-sky-900/50",
    VALIDATING: "bg-sky-950/40 text-sky-300 border-sky-900/50",
  };
  const labels: Record<string, string> = {
    CREATED: "QUEUED",
    EXTRACTING_TEXT: "READING",
    CLASSIFYING: "CLASSIFYING",
    EXTRACTING: "EXTRACTING",
    VALIDATING: "VALIDATING",
  };
  return (
    <span
      className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium ${
        styles[status] ?? "bg-slate-800 text-slate-300 border-slate-700"
      }`}
    >
      {(labels[status] ?? status).replace(/_/g, " ")}
    </span>
  );
}

export default function History() {
  const { activeProject, loading: projectLoading } = useProject();
  const [runs, setRuns] = useState<ExtractionRunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [clearing, setClearing] = useState(false);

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

  async function handleDelete(run: ExtractionRunSummary) {
    const label = run.filename ?? "this upload";
    if (!window.confirm(`Remove “${label}”? This cannot be undone.`)) return;
    setDeleting(run.run_id);
    setError(null);
    try {
      await deleteExtraction(run.run_id);
      setRuns((prev) => prev.filter((r) => r.run_id !== run.run_id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Delete failed");
    } finally {
      setDeleting(null);
    }
  }

  async function handleClearAll() {
    if (!activeProject) return;
    if (
      !window.confirm(
        `Remove all ${runs.length} upload${runs.length === 1 ? "" : "s"} from this project? This cannot be undone.`,
      )
    ) {
      return;
    }
    setClearing(true);
    setError(null);
    try {
      await clearProjectExtractions(activeProject.project_id);
      setRuns([]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Clear failed");
    } finally {
      setClearing(false);
    }
  }

  if (projectLoading || loading) return <p className="text-slate-400">Loading history…</p>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Extraction history</h1>
          <p className="mt-1 text-sm text-slate-400">
            All document extractions for this project. Remove wrong uploads to start again.
          </p>
        </div>
        {runs.length > 0 && (
          <button
            type="button"
            disabled={clearing || !!deleting}
            onClick={handleClearAll}
            className="rounded-lg border border-red-900/60 bg-red-950/30 px-4 py-2 text-sm font-medium text-red-300 hover:bg-red-950/50 disabled:opacity-50"
          >
            {clearing ? "Clearing…" : "Clear all uploads"}
          </button>
        )}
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
            to="/app/extract"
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
                          to={`/app/extractions/${run.run_id}`}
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
                      <button
                        type="button"
                        disabled={deleting === run.run_id || clearing}
                        onClick={() => handleDelete(run)}
                        className="rounded-lg px-3 py-1.5 text-xs font-medium text-red-300 hover:bg-red-950/40 disabled:opacity-50"
                      >
                        {deleting === run.run_id ? "Removing…" : "Remove"}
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
