/** Format amounts using the project's document currency (no FX conversion). */
export function formatMoney(
  value: number | null | undefined,
  currency = "USD",
  options?: { maximumFractionDigits?: number },
): string {
  if (value == null || Number.isNaN(value)) return "—";
  const code = (currency || "USD").toUpperCase();
  try {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency: code,
      maximumFractionDigits: options?.maximumFractionDigits ?? 0,
    }).format(value);
  } catch {
    return `${code} ${value.toLocaleString(undefined, {
      maximumFractionDigits: options?.maximumFractionDigits ?? 0,
    })}`;
  }
}
