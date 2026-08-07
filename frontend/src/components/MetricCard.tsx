interface MetricCardProps {
  label: string;
  value: string;
  sub?: string;
  accent?: "default" | "warning" | "positive";
}

const accentStyles = {
  default: "border-slate-800 bg-slate-900",
  warning: "border-amber-900/50 bg-amber-950/30",
  positive: "border-emerald-900/50 bg-emerald-950/30",
};

export default function MetricCard({ label, value, sub, accent = "default" }: MetricCardProps) {
  return (
    <div className={`rounded-xl border p-5 ${accentStyles[accent]}`}>
      <p className="text-sm font-medium text-slate-400">{label}</p>
      <p className="mt-1 text-2xl font-semibold tracking-tight">{value}</p>
      {sub && <p className="mt-1 text-xs text-slate-500">{sub}</p>}
    </div>
  );
}
