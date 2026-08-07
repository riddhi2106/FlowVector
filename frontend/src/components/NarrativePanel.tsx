interface NarrativePanelProps {
  narrative: string | null;
  validated: boolean | null;
}

export default function NarrativePanel({ narrative, validated }: NarrativePanelProps) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-semibold">AI summary</h2>
        {validated !== null && (
          <span
            className={`rounded-full px-3 py-1 text-xs font-medium ${
              validated
                ? "bg-emerald-950 text-emerald-400"
                : "bg-amber-950 text-amber-400"
            }`}
          >
            {validated ? "Fact-checked" : "Unverified numbers"}
          </span>
        )}
      </div>
      {narrative ? (
        <div className="prose prose-invert max-w-none text-sm leading-relaxed text-slate-300 whitespace-pre-wrap">
          {narrative}
        </div>
      ) : (
        <p className="text-sm text-slate-500">
          No narrative generated. Ollama may be offline — metrics and charts are still available.
        </p>
      )}
    </div>
  );
}
