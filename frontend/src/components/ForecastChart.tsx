import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatMoney } from "../lib/formatMoney";

interface ForecastChartProps {
  forecast: {
    horizons?: Record<
      string,
      {
        projected_net: number;
        projected_balance: number;
        confidence_low: number;
        confidence_high: number;
      }
    >;
    daily_series?: { date: string; amount: number }[];
  };
  currency?: string;
}

export default function ForecastChart({ forecast, currency = "USD" }: ForecastChartProps) {
  const daily = forecast.daily_series ?? [];
  const h90 = forecast.horizons?.["90"];
  const money = (n: number) => formatMoney(n, currency);

  const chartData = daily.map((d) => ({
    date: d.date.slice(5),
    amount: d.amount,
  }));

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold">Cash flow predictor</h2>
          <p className="text-sm text-slate-400">Based on collected document data · {currency}</p>
        </div>
        {h90 && (
          <div className="text-right text-sm">
            <p className="text-slate-400">90-day projected balance</p>
            <p className="font-semibold text-brand-500">{money(h90.projected_balance)}</p>
            <p className="text-xs text-slate-500">
              {money(h90.confidence_low)} – {money(h90.confidence_high)}
            </p>
          </div>
        )}
      </div>

      {chartData.length === 0 ? (
        <p className="py-12 text-center text-slate-500">
          Upload bank statements, invoices, or receipts to build a forecast.
        </p>
      ) : (
        <ResponsiveContainer width="100%" height={280}>
          <ComposedChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis dataKey="date" tick={{ fill: "#94a3b8", fontSize: 12 }} />
            <YAxis
              tick={{ fill: "#94a3b8", fontSize: 12 }}
              tickFormatter={(v) => formatMoney(Number(v), currency)}
            />
            <Tooltip
              contentStyle={{
                background: "#0f172a",
                border: "1px solid #334155",
                borderRadius: "8px",
              }}
              formatter={(value: number) => [money(value), "Net flow"]}
            />
            <Area type="monotone" dataKey="amount" fill="#14b8a633" stroke="none" />
            <Line type="monotone" dataKey="amount" stroke="#14b8a6" strokeWidth={2} dot={false} />
          </ComposedChart>
        </ResponsiveContainer>
      )}

      {forecast.horizons && (
        <div className="mt-6 grid grid-cols-3 gap-4 border-t border-slate-800 pt-6">
          {(["30", "60", "90"] as const).map((h) => {
            const horizon = forecast.horizons?.[h];
            if (!horizon) return null;
            return (
              <div key={h} className="text-center">
                <p className="text-xs uppercase tracking-wide text-slate-500">{h}-day</p>
                <p className="mt-1 font-medium">{money(horizon.projected_balance)}</p>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
