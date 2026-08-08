import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  downloadExtractionExport,
  fetchExtractionDetail,
  type ExtractionRunDetail,
} from "../api/client";

function typeLabel(t: string | null) {
  if (!t) return "—";
  return t.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function DataTree({ data, prefix = "" }: { data: unknown; prefix?: string }) {
  if (data === null || data === undefined) return null;
  if (typeof data !== "object") {
    return (
      <div className="flex gap-2 py-1 text-sm">
        <span className="min-w-[140px] text-slate-500">{prefix}</span>
        <span className="text-slate-200">{String(data)}</span>
      </div>
    );
  }
  if (Array.isArray(data)) {
    return (
      <div className="space-y-2 pl-4">
        {data.map((item, i) => (
          <div key={i} className="rounded-lg border border-slate-800 bg-slate-950/50 p-3">
            <p className="mb-2 text-xs font-medium uppercase text-slate-500">Item {i + 1}</p>
            <DataTree data={item} />
          </div>
        ))}
      </div>
    );
  }
  return (
    <div className="space-y-1">
      {Object.entries(data as Record<string, unknown>).map(([key, value]) => (
        <div key={prefix + key}>
          {typeof value === "object" && value !== null ? (
            <div className="mt-2">
              <p className="text-sm font-medium text-slate-400">{key}</p>
              <DataTree data={value} prefix={key + "."} />
            </div>
          ) : (
            <DataTree data={value} prefix={key} />
          )}
        </div>
      ))}
    </div>
  );
}

export default function ExtractionDetail() {
  const { runId } = useParams<{ runId: string }>();
  const [data, setData] = useState<ExtractionRunDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  useEffect(() => {
    if (!runId) return;
    fetchExtractionDetail(runId)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [runId]);

  async function handleExport(format: "csv" | "json") {
    if (!runId) return;
    setExporting(format);
    try {
      await downloadExtractionExport(runId, format);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed");
    } finally {
      setExporting(null);
    }
  }

  if (loading) return <p className="text-slate-400">Loading extraction…</p>;
  if (error || !data) {
    return (
      <div className="rounded-xl border border-red-900/50 bg-red-950/30 p-6 text-red-300">
        {error ?? "Extraction not found"}
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link to="/app/history" className="text-sm text-brand-400 hover:text-brand-300">
            ← History
          </Link>
          <h1 className="mt-2 text-2xl font-bold tracking-tight">{data.filename ?? "Document"}</h1>
          <p className="mt-1 text-sm text-slate-400">
            {typeLabel(data.document_type ?? data.detected_type)}
            {data.type_confidence != null && ` · ${Math.round(data.type_confidence * 100)}% confidence`}
            {data.completed_at && ` · ${new Date(data.completed_at).toLocaleString()}`}
          </p>
        </div>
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
        </div>
      </div>

      {data.status === "FAILED" && (
        <div className="rounded-xl border border-red-900/50 bg-red-950/30 p-4 text-red-300">
          {data.error_message ?? "Extraction failed"}
        </div>
      )}

      {data.extraction_validated === false && data.validation_errors?.length ? (
        <div className="rounded-xl border border-amber-900/50 bg-amber-950/20 p-4">
          <p className="text-sm font-medium text-amber-300">Validation warnings — review before use</p>
          <ul className="mt-2 list-inside list-disc text-sm text-amber-200/80">
            {data.validation_errors.map((e, i) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
      ) : data.extraction_validated ? (
        <div className="rounded-xl border border-emerald-900/50 bg-emerald-950/20 px-4 py-3 text-sm text-emerald-300">
          Extracted fields grounded in source document text
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
          <h2 className="mb-4 text-lg font-semibold">Extracted data</h2>
          {data.extracted_data ? (
            <DataTree data={data.extracted_data} />
          ) : (
            <p className="text-sm text-slate-500">No structured data extracted.</p>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
          <h2 className="mb-4 text-lg font-semibold">Source text preview</h2>
          <pre className="max-h-96 overflow-auto whitespace-pre-wrap text-xs text-slate-400">
            {data.extracted_text_preview ?? "No text extracted."}
          </pre>
        </div>
      </div>
    </div>
  );
}
