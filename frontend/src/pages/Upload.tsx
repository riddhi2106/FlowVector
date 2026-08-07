import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ingestCsv, runAnalysis } from "../api/client";
import PlaidConnect from "../components/PlaidConnect";

type Step = "upload" | "mapping" | "running" | "done";

export default function Upload() {
  const navigate = useNavigate();
  const [step, setStep] = useState<Step>("upload");
  const [file, setFile] = useState<File | null>(null);
  const [accountName, setAccountName] = useState("Business Checking");
  const [columns, setColumns] = useState<string[]>([]);
  const [mapping, setMapping] = useState({ date: "", description: "", amount: "" });
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState("");

  function handleFileSelect(selected: File) {
    setFile(selected);
    setError(null);
    const reader = new FileReader();
    reader.onload = (e) => {
      const text = e.target?.result as string;
      const header = text.split("\n")[0];
      const cols = header.split(",").map((c) => c.trim().replace(/^"|"$/g, ""));
      setColumns(cols);
      setMapping({
        date: cols.find((c) => /date/i.test(c)) ?? cols[0] ?? "",
        description: cols.find((c) => /desc|memo|detail/i.test(c)) ?? cols[1] ?? "",
        amount: cols.find((c) => /amount|value/i.test(c)) ?? cols[2] ?? "",
      });
    };
    reader.readAsText(selected.slice(0, 4096));
  }

  async function handleIngest(useMapping: boolean) {
    if (!file) return;
    setStep("running");
    setError(null);
    setStatus("Uploading and normalizing CSV…");

    try {
      const ingest = await ingestCsv(
        file,
        accountName,
        useMapping ? mapping : undefined,
      );
      setStatus(`Ingested ${ingest.transaction_count} transactions. Running analysis…`);

      setStatus("Running deterministic engines and generating AI summary (may take up to 60s)…");

      const analysis = await runAnalysis(ingest.snapshot_id);
      if (analysis.status === "FAILED") {
        throw new Error(analysis.message);
      }

      setStep("done");
      setStatus("Analysis complete!");
      setTimeout(() => navigate("/"), 1500);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      setStep(columns.length ? "mapping" : "upload");
    }
  }

  return (
    <div className="mx-auto max-w-xl">
      <h1 className="text-2xl font-bold tracking-tight">Upload bank statement</h1>
      <p className="mt-2 text-slate-400">
        Upload a CSV with Date, Description, and Amount columns — or connect a bank via Plaid.
      </p>

      <div className="mt-8">
        <PlaidConnect
          onComplete={() => {
            setStep("done");
            setStatus("Plaid sync and analysis complete!");
            setTimeout(() => navigate("/"), 1500);
          }}
          onError={(msg) => setError(msg)}
          onRunning={(msg) => {
            setStep("running");
            setError(null);
            setStatus(msg);
          }}
        />
      </div>

      <div className="my-8 flex items-center gap-4">
        <div className="h-px flex-1 bg-slate-800" />
        <span className="text-xs uppercase tracking-wide text-slate-500">or upload CSV</span>
        <div className="h-px flex-1 bg-slate-800" />
      </div>

      {step === "upload" && (
        <div className="space-y-6">
          <div>
            <label className="block text-sm font-medium text-slate-300">Account name</label>
            <input
              type="text"
              value={accountName}
              onChange={(e) => setAccountName(e.target.value)}
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm focus:border-brand-500 focus:outline-none"
            />
          </div>

          <label className="flex cursor-pointer flex-col items-center rounded-xl border-2 border-dashed border-slate-700 bg-slate-900/50 px-6 py-12 transition hover:border-brand-600">
            <span className="text-sm font-medium text-slate-300">
              {file ? file.name : "Choose CSV file"}
            </span>
            <span className="mt-1 text-xs text-slate-500">or drag and drop</span>
            <input
              type="file"
              accept=".csv"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleFileSelect(f);
              }}
            />
          </label>

          {file && (
            <button
              onClick={() => setStep("mapping")}
              className="w-full rounded-lg bg-brand-600 py-3 text-sm font-medium text-white hover:bg-brand-700"
            >
              Continue
            </button>
          )}
        </div>
      )}

      {step === "mapping" && (
        <div className="mt-8 space-y-6">
          <p className="text-sm text-slate-400">Map your CSV columns to the required fields.</p>
          {(["date", "description", "amount"] as const).map((field) => (
            <div key={field}>
              <label className="block text-sm font-medium capitalize text-slate-300">{field}</label>
              <select
                value={mapping[field]}
                onChange={(e) => setMapping({ ...mapping, [field]: e.target.value })}
                className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm focus:border-brand-500 focus:outline-none"
              >
                {columns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          ))}
          <div className="flex gap-3">
            <button
              onClick={() => setStep("upload")}
              className="flex-1 rounded-lg border border-slate-700 py-3 text-sm font-medium text-slate-300 hover:bg-slate-800"
            >
              Back
            </button>
            <button
              onClick={() => handleIngest(true)}
              className="flex-1 rounded-lg bg-brand-600 py-3 text-sm font-medium text-white hover:bg-brand-700"
            >
              Ingest &amp; analyze
            </button>
          </div>
        </div>
      )}

      {step === "running" && (
        <div className="mt-12 text-center">
          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-2 border-brand-500 border-t-transparent" />
          <p className="mt-4 text-slate-300">{status}</p>
          <p className="mt-2 text-xs text-slate-500">Keep this tab open while Gemma generates the summary.</p>
        </div>
      )}

      {step === "done" && (
        <div className="mt-12 text-center">
          <p className="text-lg font-medium text-emerald-400">{status}</p>
          <p className="mt-2 text-sm text-slate-400">Redirecting to dashboard…</p>
        </div>
      )}

      {error && (
        <div className="mt-6 rounded-lg border border-red-900/50 bg-red-950/30 p-4 text-sm text-red-300">
          {error}
        </div>
      )}
    </div>
  );
}
