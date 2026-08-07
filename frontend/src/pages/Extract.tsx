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

export default function Extract() {
  const navigate = useNavigate();
  const { activeProject } = useProject();
  const [file, setFile] = useState<File | null>(null);
  const [docType, setDocType] = useState<DocumentType | "">("");
  const [flowDirection, setFlowDirection] = useState<"payable" | "receivable" | "">("payable");
  const [step, setStep] = useState<"upload" | "running" | "done">("upload");
  const [status, setStatus] = useState("");
  const [error, setError] = useState<string | null>(null);

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    const f = e.dataTransfer.files[0];
    if (f) setFile(f);
  }, []);

  async function handleExtract() {
    if (!file || !activeProject) return;
    setStep("running");
    setError(null);
    setStatus("Uploading and extracting text…");

    try {
      setStatus("Classifying document and extracting structured fields (may take up to 90s)…");
      const result = await uploadDocument(
        file,
        activeProject.project_id,
        docType || undefined,
        docType === "invoice" ? flowDirection || "payable" : undefined,
      );
      if (!result.extraction_run_id) {
        throw new Error(result.message);
      }
      setStep("done");
      setStatus("Extraction complete!");
      setTimeout(() => navigate(`/extractions/${result.extraction_run_id}`), 800);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Extraction failed");
      setStep("upload");
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Extract document</h1>
        <p className="mt-2 text-sm text-slate-400">
          Upload invoices, receipts, bank statements, contracts, or resumes. Cash-flow documents
          feed the analysis on the Cash Flow tab.
        </p>
      </div>

      {step === "running" ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-12 text-center">
          <div className="mx-auto mb-4 h-8 w-8 animate-spin rounded-full border-2 border-brand-500 border-t-transparent" />
          <p className="text-slate-300">{status}</p>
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
              className="hidden"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
            <label htmlFor="doc-upload" className="cursor-pointer">
              <p className="text-lg font-medium text-slate-200">
            {file ? file.name : "Drop a PDF or image here"}
          </p>
          <p className="mt-2 text-sm text-slate-500">
            Uploading to: {activeProject?.name ?? "select a project"}
          </p>
            </label>
          </div>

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
          </div>

          {(docType === "invoice" || docType === "") && (
            <div>
              <label className="block text-sm font-medium text-slate-300">
                Invoice direction (if invoice)
              </label>
              <select
                value={flowDirection}
                onChange={(e) => setFlowDirection(e.target.value as "payable" | "receivable")}
                className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm focus:border-brand-500 focus:outline-none"
              >
                <option value="payable">Bill you received (outflow — you pay vendor)</option>
                <option value="receivable">Invoice you sent (inflow — customer pays you)</option>
              </select>
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-red-900/50 bg-red-950/30 p-4 text-sm text-red-300">
              {error}
            </div>
          )}

          <button
            type="button"
            disabled={!file || !activeProject}
            onClick={handleExtract}
            className="w-full rounded-lg bg-brand-600 py-3 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
          >
            Extract structured data
          </button>
        </>
      )}
    </div>
  );
}
