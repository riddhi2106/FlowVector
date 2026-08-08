import { useCallback, useState } from "react";
import { useNavigate } from "react-router-dom";
import { uploadDocument, type DocumentType } from "../api/client";
import { useProject } from "../context/ProjectContext";

const DOCUMENT_TYPES: { value: DocumentType | ""; label: string }[] = [
  { value: "", label: "Auto-detect" },
  { value: "invoice", label: "Invoice" },
  { value: "resume", label: "Resume" },
  { value: "contract", label: "Contract" },
  { value: "receipt", label: "Receipt" },
  { value: "bank_statement", label: "Bank statement" },
];

const ACCEPT = ".pdf,.png,.jpg,.jpeg,.webp,.tif,.tiff";
const ALLOWED_EXT = new Set(["pdf", "png", "jpg", "jpeg", "webp", "tif", "tiff"]);

function isAllowedFile(file: File): boolean {
  const ext = file.name.split(".").pop()?.toLowerCase() ?? "";
  return ALLOWED_EXT.has(ext);
}

type UploadResult = {
  filename: string;
  ok: boolean;
  runId?: string;
  message: string;
};

export default function Extract() {
  const navigate = useNavigate();
  const { activeProject } = useProject();
  const [files, setFiles] = useState<File[]>([]);
  const [docType, setDocType] = useState<DocumentType | "">("");
  const [step, setStep] = useState<"upload" | "running" | "done">("upload");
  const [status, setStatus] = useState("");
  const [progress, setProgress] = useState({ done: 0, total: 0 });
  const [results, setResults] = useState<UploadResult[]>([]);
  const [error, setError] = useState<string | null>(null);

  const addFiles = useCallback((incoming: FileList | File[]) => {
    const next = Array.from(incoming).filter(isAllowedFile);
    if (!next.length) return;
    setFiles((prev) => {
      const names = new Set(prev.map((f) => `${f.name}:${f.size}`));
      const merged = [...prev];
      for (const file of next) {
        const key = `${file.name}:${file.size}`;
        if (!names.has(key)) {
          names.add(key);
          merged.push(file);
        }
      }
      return merged;
    });
  }, []);

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      if (e.dataTransfer.files?.length) addFiles(e.dataTransfer.files);
    },
    [addFiles],
  );

  function removeFile(index: number) {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  }

  async function handleExtract() {
    if (!files.length || !activeProject) return;
    setStep("running");
    setError(null);
    setResults([]);
    setProgress({ done: 0, total: files.length });

    const outcomes: UploadResult[] = new Array(files.length);
    let completed = 0;
    const concurrency = Math.min(3, files.length);
    let nextIndex = 0;

    async function worker() {
      while (true) {
        const i = nextIndex++;
        if (i >= files.length) return;
        const file = files[i];
        setStatus(`Extracting ${completed + 1}/${files.length}… (${file.name})`);
        try {
          const result = await uploadDocument(
            file,
            activeProject!.project_id,
            docType || undefined,
          );
          outcomes[i] = {
            filename: file.name,
            ok: Boolean(result.extraction_run_id),
            runId: result.extraction_run_id ?? undefined,
            message: result.message,
          };
        } catch (e) {
          outcomes[i] = {
            filename: file.name,
            ok: false,
            message: e instanceof Error ? e.message : "Extraction failed",
          };
        }
        completed += 1;
        setProgress({ done: completed, total: files.length });
        setResults(outcomes.filter(Boolean));
      }
    }

    await Promise.all(Array.from({ length: concurrency }, () => worker()));

    setStep("done");
    const firstOk = outcomes.find((r) => r?.ok && r.runId);
    if (firstOk?.runId && outcomes.every((r) => r?.ok)) {
      setStatus("All extractions complete!");
      setTimeout(() => navigate(`/extractions/${firstOk.runId}`), 900);
    } else if (firstOk?.runId) {
      setStatus("Finished with some failures — opening first successful result.");
      setTimeout(() => navigate(`/extractions/${firstOk.runId}`), 1200);
    } else {
      setError(outcomes.map((r) => `${r.filename}: ${r.message}`).join("\n"));
      setStep("upload");
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Extract documents</h1>
        <p className="mt-2 text-sm text-slate-400">
          Upload one or many invoices, receipts, bank statements, contracts, or resumes.
          Cash-flow direction is detected automatically. Matching invoices are deduplicated
          against bank lines on the Cash Flow tab.
        </p>
      </div>

      {step === "running" ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-12 text-center">
          <div className="mx-auto mb-4 h-8 w-8 animate-spin rounded-full border-2 border-brand-500 border-t-transparent" />
          <p className="text-slate-300">{status}</p>
          <p className="mt-2 text-sm text-slate-500">
            {progress.done}/{progress.total} complete
          </p>
          {results.length > 0 && (
            <ul className="mt-6 max-h-48 space-y-1 overflow-y-auto text-left text-sm">
              {results.map((r) => (
                <li key={r.filename} className={r.ok ? "text-emerald-400" : "text-red-400"}>
                  {r.ok ? "✓" : "✗"} {r.filename}
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : (
        <>
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={onDrop}
            className="rounded-xl border-2 border-dashed border-slate-700 bg-slate-900/50 p-12 text-center transition hover:border-brand-600"
          >
            <input
              type="file"
              accept={ACCEPT}
              id="doc-upload"
              multiple
              className="hidden"
              onChange={(e) => {
                if (e.target.files?.length) addFiles(e.target.files);
                e.target.value = "";
              }}
            />
            <label htmlFor="doc-upload" className="cursor-pointer">
              <p className="text-lg font-medium text-slate-200">
                {files.length
                  ? `${files.length} file${files.length === 1 ? "" : "s"} selected`
                  : "Drop PDFs or images here"}
              </p>
              <p className="mt-2 text-sm text-slate-500">
                Multi-select supported · Uploading to: {activeProject?.name ?? "select a project"}
              </p>
            </label>
          </div>

          {files.length > 0 && (
            <ul className="space-y-2 rounded-xl border border-slate-800 bg-slate-900 p-4">
              {files.map((file, index) => (
                <li
                  key={`${file.name}-${file.size}-${index}`}
                  className="flex items-center justify-between gap-3 text-sm"
                >
                  <span className="truncate text-slate-200">{file.name}</span>
                  <button
                    type="button"
                    onClick={() => removeFile(index)}
                    className="shrink-0 text-slate-500 hover:text-red-400"
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          )}

          <div>
            <label className="block text-sm font-medium text-slate-300">Document type (optional)</label>
            <select
              value={docType}
              onChange={(e) => setDocType(e.target.value as DocumentType | "")}
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm focus:border-brand-500 focus:outline-none"
            >
              {DOCUMENT_TYPES.map((t) => (
                <option key={t.value || "auto"} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
            <p className="mt-2 text-xs text-slate-500">
              Leave as Auto-detect — invoices are classified as payable or receivable from document
              content (no manual inflow/outflow needed).
            </p>
          </div>

          {error && (
            <div className="whitespace-pre-wrap rounded-lg border border-red-900/50 bg-red-950/30 p-4 text-sm text-red-300">
              {error}
            </div>
          )}

          <button
            type="button"
            disabled={!files.length || !activeProject}
            onClick={handleExtract}
            className="w-full rounded-lg bg-brand-600 py-3 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
          >
            Extract {files.length > 1 ? `${files.length} documents` : "structured data"}
          </button>
        </>
      )}
    </div>
  );
}
