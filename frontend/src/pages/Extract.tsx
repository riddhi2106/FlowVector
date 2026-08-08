import { useCallback, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  fetchExtractionDetail,
  uploadDocument,
  type DocumentType,
  type ExtractionRunStatus,
} from "../api/client";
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
const POLL_MS = 1200;
const TERMINAL = new Set<ExtractionRunStatus>(["COMPLETED", "FAILED"]);

const STAGE_LABEL: Record<ExtractionRunStatus, string> = {
  CREATED: "Queued",
  EXTRACTING_TEXT: "Reading document",
  CLASSIFYING: "Detecting type",
  EXTRACTING: "Extracting fields",
  VALIDATING: "Validating",
  COMPLETED: "Done",
  FAILED: "Failed",
};

const STAGE_PCT: Record<ExtractionRunStatus, number> = {
  CREATED: 8,
  EXTRACTING_TEXT: 28,
  CLASSIFYING: 45,
  EXTRACTING: 72,
  VALIDATING: 90,
  COMPLETED: 100,
  FAILED: 100,
};

function isAllowedFile(file: File): boolean {
  const ext = file.name.split(".").pop()?.toLowerCase() ?? "";
  return ALLOWED_EXT.has(ext);
}

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

type JobRow = {
  filename: string;
  runId?: string;
  status: ExtractionRunStatus | "UPLOADING" | "UPLOAD_FAILED";
  message: string;
};

export default function Extract() {
  const navigate = useNavigate();
  const { activeProject } = useProject();
  const [files, setFiles] = useState<File[]>([]);
  const [docType, setDocType] = useState<DocumentType | "">("");
  const [step, setStep] = useState<"upload" | "running" | "done">("upload");
  const [jobs, setJobs] = useState<JobRow[]>([]);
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

  function patchJob(index: number, patch: Partial<JobRow>) {
    setJobs((prev) => prev.map((job, i) => (i === index ? { ...job, ...patch } : job)));
  }

  async function pollUntilDone(runId: string, index: number): Promise<ExtractionRunStatus> {
    for (;;) {
      const detail = await fetchExtractionDetail(runId);
      patchJob(index, {
        status: detail.status,
        message:
          detail.status === "FAILED"
            ? detail.error_message || "Extraction failed"
            : STAGE_LABEL[detail.status],
      });
      if (TERMINAL.has(detail.status)) return detail.status;
      await sleep(POLL_MS);
    }
  }

  async function handleExtract() {
    if (!files.length || !activeProject) return;
    setStep("running");
    setError(null);
    setJobs(
      files.map((file) => ({
        filename: file.name,
        status: "UPLOADING",
        message: "Uploading…",
      })),
    );

    const outcomes: JobRow[] = files.map((file) => ({
      filename: file.name,
      status: "UPLOADING" as const,
      message: "Uploading…",
    }));

    // Fast parallel uploads — extraction continues in the background on the API.
    const concurrency = Math.min(5, files.length);
    let nextIndex = 0;

    async function uploadWorker() {
      while (true) {
        const i = nextIndex++;
        if (i >= files.length) return;
        const file = files[i];
        try {
          const result = await uploadDocument(
            file,
            activeProject!.project_id,
            docType || undefined,
          );
          if (!result.extraction_run_id) {
            outcomes[i] = {
              filename: file.name,
              status: "UPLOAD_FAILED",
              message: result.message || "Upload failed",
            };
            patchJob(i, outcomes[i]);
            continue;
          }
          outcomes[i] = {
            filename: file.name,
            runId: result.extraction_run_id,
            status: result.status ?? "CREATED",
            message: STAGE_LABEL[result.status ?? "CREATED"],
          };
          patchJob(i, outcomes[i]);
          const finalStatus = await pollUntilDone(result.extraction_run_id, i);
          outcomes[i] = {
            ...outcomes[i],
            status: finalStatus,
            message:
              finalStatus === "FAILED"
                ? outcomes[i].message || "Extraction failed"
                : STAGE_LABEL[finalStatus],
          };
        } catch (e) {
          outcomes[i] = {
            filename: file.name,
            status: "UPLOAD_FAILED",
            message: e instanceof Error ? e.message : "Upload failed",
          };
          patchJob(i, outcomes[i]);
        }
      }
    }

    await Promise.all(Array.from({ length: concurrency }, () => uploadWorker()));

    setJobs([...outcomes]);
    setStep("done");
    const firstOk = outcomes.find((r) => r.status === "COMPLETED" && r.runId);
    const allOk = outcomes.every((r) => r.status === "COMPLETED");
    if (firstOk?.runId && allOk) {
      setTimeout(() => navigate(`/app/extractions/${firstOk.runId}`), 700);
    } else if (firstOk?.runId) {
      setTimeout(() => navigate(`/app/extractions/${firstOk.runId}`), 1000);
    } else {
      setError(outcomes.map((r) => `${r.filename}: ${r.message}`).join("\n"));
      setStep("upload");
    }
  }

  const doneCount = jobs.filter((j) => j.status === "COMPLETED" || j.status === "FAILED" || j.status === "UPLOAD_FAILED").length;
  const overallPct =
    jobs.length === 0
      ? 0
      : Math.round(
          jobs.reduce((sum, job) => {
            if (job.status === "UPLOADING") return sum + 4;
            if (job.status === "UPLOAD_FAILED") return sum + 100;
            return sum + STAGE_PCT[job.status as ExtractionRunStatus];
          }, 0) / jobs.length,
        );

  return (
    <div className="mx-auto max-w-2xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Extract documents</h1>
        <p className="mt-2 text-sm text-slate-400">
          Upload one or many invoices, receipts, bank statements, contracts, or resumes.
          Files are accepted immediately; extraction runs in the background with live progress.
        </p>
      </div>

      {step === "running" || (step === "done" && jobs.length > 0 && !error) ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-8">
          <div className="mb-6 text-center">
            {step === "running" && (
              <div className="mx-auto mb-4 h-8 w-8 animate-spin rounded-full border-2 border-brand-500 border-t-transparent" />
            )}
            <p className="text-slate-200">
              {step === "running" ? "Extracting in the background…" : "All jobs finished"}
            </p>
            <p className="mt-1 text-sm text-slate-500">
              {doneCount}/{jobs.length} finished · {overallPct}%
            </p>
            <div className="mx-auto mt-4 h-2 max-w-md overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-brand-500 transition-all duration-500"
                style={{ width: `${overallPct}%` }}
              />
            </div>
          </div>

          <ul className="space-y-3">
            {jobs.map((job) => {
              const pct =
                job.status === "UPLOADING"
                  ? 4
                  : job.status === "UPLOAD_FAILED"
                    ? 100
                    : STAGE_PCT[job.status as ExtractionRunStatus];
              const failed = job.status === "FAILED" || job.status === "UPLOAD_FAILED";
              const done = job.status === "COMPLETED";
              return (
                <li
                  key={`${job.filename}-${job.runId ?? "pending"}`}
                  className="rounded-lg border border-slate-800 bg-slate-950/50 p-3"
                >
                  <div className="flex items-start justify-between gap-3 text-sm">
                    <div className="min-w-0">
                      <p className="truncate font-medium text-slate-200">{job.filename}</p>
                      <p
                        className={`mt-0.5 text-xs ${
                          failed ? "text-red-400" : done ? "text-emerald-400" : "text-slate-400"
                        }`}
                      >
                        {job.message}
                      </p>
                    </div>
                    <span className="shrink-0 text-xs text-slate-500">{pct}%</span>
                  </div>
                  <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-800">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${
                        failed ? "bg-red-500" : done ? "bg-emerald-500" : "bg-brand-500"
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </li>
              );
            })}
          </ul>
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
