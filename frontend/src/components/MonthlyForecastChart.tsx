import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface MonthlyPoint {
  month: string;
  net_cash_flow?: number;
  projected_net?: number;
  projected_balance?: number;
  confidence_low?: number;
  confidence_high?: number;
  isForecast?: boolean;
}

interface MonthlyForecastChartProps {
  monthlyForecast: {
    historical?: {
      month: string;
      net_cash_flow: number;
      inflows: number;
      outflows: number;
    }[];
    predictions?: {
      month: string;
      projected_net: number;
      projected_balance: number;
      confidence_low: number;
      confidence_high: number;
    }[];
    method?: string;
    message?: string;
  };
  forecastReliable?: boolean;
}

function formatCurrency(n: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(n);
}

export default function MonthlyForecastChart({
  monthlyForecast,
  forecastReliable = true,
}: MonthlyForecastChartProps) {
  const historical = monthlyForecast.historical ?? [];
  const predictions = monthlyForecast.predictions ?? [];

  const chartData: MonthlyPoint[] = [
    ...historical.map((h) => ({
      month: h.month.slice(0, 7),
      net_cash_flow: h.net_cash_flow,
      isForecast: false,
    })),
    ...predictions.map((p) => ({
      month: p.month,
      projected_net: p.projected_net,
      projected_balance: p.projected_balance,
      confidence_low: p.confidence_low,
      confidence_high: p.confidence_high,
      isForecast: true,
    })),
  ];

  const nextMonth = predictions[0];

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold">Monthly forecast</h2>
          <p className="text-sm text-slate-400">
            {forecastReliable
              ? "6-month projection based on historical trends"
              : "Add more months of data for reliable predictions"}
          </p>
        </div>
        {nextMonth && (
          <div className="text-right text-sm">
            <p className="text-slate-400">Next month projected balance</p>
            <p className="font-semibold text-brand-500">
              {formatCurrency(nextMonth.projected_balance)}
            </p>
            <p className="text-xs text-slate-500">
              Net {formatCurrency(nextMonth.projected_net)}
            </p>
          </div>
        )}
      </div>

      {chartData.length === 0 ? (
        <p className="py-12 text-center text-slate-500">
          {monthlyForecast.message ??
            "Upload 2+ months of bank statements to enable monthly predictions."}
        </p>
      ) : (
        <ResponsiveContainer width="100%" height={300}>
          <ComposedChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis dataKey="month" tick={{ fill: "#94a3b8", fontSize: 12 }} />
            <YAxis tick={{ fill: "#94a3b8", fontSize: 12 }} tickFormatter={(v) => `$${v / 1000}k`} />
            <Tooltip
              contentStyle={{
                background: "#0f172a",
                border: "1px solid #334155",
                borderRadius: "8px",
              }}
              formatter={(value: number, name: string) => {
                const labels: Record<string, string> = {
                  net_cash_flow: "Actual net",
                  projected_net: "Projected net",
                  projected_balance: "Projected balance",
                };
                return [formatCurrency(value), labels[name] ?? name];
              }}
            />
            <Legend />
            <Bar dataKey="net_cash_flow" name="Actual net" fill="#14b8a6" radius={[4, 4, 0, 0]} />
            <Bar dataKey="projected_net" name="Projected net" fill="#6366f1" radius={[4, 4, 0, 0]} />
            <Line
              type="monotone"
              dataKey="projected_balance"
              name="Projected balance"
              stroke="#f59e0b"
              strokeWidth={2}
              dot={{ r: 3 }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      )}

      {predictions.length > 0 && (
        <div className="mt-6 grid gap-3 border-t border-slate-800 pt-6 sm:grid-cols-3">
          {predictions.slice(0, 3).map((p) => (
            <div key={p.month} className="rounded-lg bg-slate-800/50 p-3 text-center">
              <p className="text-xs uppercase tracking-wide text-slate-500">{p.month}</p>
              <p className="mt-1 font-medium">{formatCurrency(p.projected_balance)}</p>
              <p className="text-xs text-slate-500">Net {formatCurrency(p.projected_net)}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
