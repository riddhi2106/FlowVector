/** Currency-aware amount formatting (no FX conversion). */

const SYMBOLS: Record<string, string> = {
  USD: "$",
  INR: "₹",
  EUR: "€",
  GBP: "£",
};

function indianGrouping(whole: number): string {
  const text = String(Math.round(Math.abs(whole)));
  if (text.length <= 3) return text;
  const last3 = text.slice(-3);
  let rest = text.slice(0, -3);
  const parts: string[] = [];
  while (rest.length > 0) {
    parts.unshift(rest.slice(-2));
    rest = rest.slice(0, -2);
  }
  return [...parts, last3].join(",");
}

function formatInr(absValue: number, symbol: string, compact: boolean): string {
  if (compact && absValue >= 10_000_000) {
    const n = absValue / 10_000_000;
    return `${symbol}${n % 1 === 0 ? n.toFixed(0) : n.toFixed(2)} Cr`;
  }
  if (compact && absValue >= 100_000) {
    const n = absValue / 100_000;
    return `${symbol}${n % 1 === 0 ? n.toFixed(0) : n.toFixed(2)} L`;
  }
  return `${symbol}${indianGrouping(absValue)}`;
}

function formatWestern(absValue: number, symbol: string, compact: boolean): string {
  if (compact && absValue >= 1_000_000_000) {
    const n = absValue / 1_000_000_000;
    return `${symbol}${n % 1 === 0 ? n.toFixed(0) : n.toFixed(2)}B`;
  }
  if (compact && absValue >= 1_000_000) {
    const n = absValue / 1_000_000;
    return `${symbol}${n % 1 === 0 ? n.toFixed(0) : n.toFixed(2)}M`;
  }
  return `${symbol}${Math.round(absValue).toLocaleString("en-US")}`;
}

/**
 * Format amounts using the document currency.
 * INR → lakhs / crores; USD → millions / billions when compact.
 */
export function formatMoney(
  value: number | null | undefined,
  currency = "USD",
  options?: { maximumFractionDigits?: number; compact?: boolean },
): string {
  if (value == null || Number.isNaN(value)) return "—";
  const code = (currency || "USD").toUpperCase();
  const compact = options?.compact ?? true;
  const sign = value < 0 ? "-" : "";
  const absValue = Math.abs(value);
  const symbol = SYMBOLS[code] ?? `${code} `;

  if (code === "INR") {
    return `${sign}${formatInr(absValue, symbol, compact)}`;
  }
  return `${sign}${formatWestern(absValue, symbol, compact)}`;
}
