interface AlertBannerProps {
  runwayDays: number | null | undefined;
  anomalyCount: number;
  qualityScore?: number | null;
}

export default function AlertBanner({ runwayDays, anomalyCount, qualityScore }: AlertBannerProps) {
  const alerts: { level: "critical" | "warning" | "info"; message: string }[] = [];

  if (runwayDays != null && runwayDays < 30) {
    alerts.push({
      level: "critical",
      message: `Critical: projected runway is ${runwayDays} days. Review burn rate and upcoming outflows.`,
    });
  } else if (runwayDays != null && runwayDays < 90) {
    alerts.push({
      level: "warning",
      message: `Warning: runway is ${runwayDays} days — below the 90-day comfort threshold.`,
    });
  }

  if (anomalyCount > 0) {
    alerts.push({
      level: "warning",
      message: `${anomalyCount} unusual transaction${anomalyCount === 1 ? "" : "s"} detected.`,
    });
  }

  if (qualityScore != null && qualityScore < 70) {
    alerts.push({
      level: "info",
      message: `Data quality score is ${qualityScore}% — results may be less reliable.`,
    });
  }

  if (alerts.length === 0) return null;

  const styles = {
    critical: "border-red-900/50 bg-red-950/40 text-red-200",
    warning: "border-amber-900/50 bg-amber-950/40 text-amber-200",
    info: "border-slate-700 bg-slate-900 text-slate-300",
  };

  return (
    <div className="space-y-3">
      {alerts.map((alert, i) => (
        <div key={i} className={`rounded-xl border px-4 py-3 text-sm ${styles[alert.level]}`}>
          {alert.message}
        </div>
      ))}
    </div>
  );
}
