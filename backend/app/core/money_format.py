"""Currency-aware amount formatting for insights and narratives (no FX conversion)."""

from __future__ import annotations

CURRENCY_SYMBOLS = {
    "USD": "$",
    "INR": "₹",
    "EUR": "€",
    "GBP": "£",
}


def _symbol(currency: str) -> str:
    code = (currency or "USD").upper()
    return CURRENCY_SYMBOLS.get(code, f"{code} ")


def format_money(amount: float | int | None, currency: str = "USD", *, compact: bool = True) -> str:
    """
    Format an amount in the document's currency.

    INR uses Indian scales (lakh / crore).
    USD (and similar) use million / billion when compact.
    """
    if amount is None:
        return "—"
    try:
        value = float(amount)
    except (TypeError, ValueError):
        return "—"

    code = (currency or "USD").upper()
    sign = "-" if value < 0 else ""
    abs_value = abs(value)
    symbol = _symbol(code)

    if code == "INR":
        return f"{sign}{_format_inr(abs_value, symbol, compact=compact)}"
    return f"{sign}{_format_western(abs_value, symbol, compact=compact)}"


def _format_inr(abs_value: float, symbol: str, *, compact: bool) -> str:
    if compact and abs_value >= 10_000_000:  # 1 crore
        return f"{symbol}{abs_value / 10_000_000:.2f} Cr".replace(".00 Cr", " Cr")
    if compact and abs_value >= 100_000:  # 1 lakh
        return f"{symbol}{abs_value / 100_000:.2f} L".replace(".00 L", " L")
    return f"{symbol}{_indian_grouping(abs_value)}"


def _format_western(abs_value: float, symbol: str, *, compact: bool) -> str:
    if compact and abs_value >= 1_000_000_000:
        return f"{symbol}{abs_value / 1_000_000_000:.2f}B".replace(".00B", "B")
    if compact and abs_value >= 1_000_000:
        return f"{symbol}{abs_value / 1_000_000:.2f}M".replace(".00M", "M")
    if compact and abs_value >= 10_000:
        return f"{symbol}{abs_value:,.0f}"
    if abs_value >= 100 or abs_value == int(abs_value):
        return f"{symbol}{abs_value:,.0f}"
    return f"{symbol}{abs_value:,.2f}"


def _indian_grouping(abs_value: float) -> str:
    """Format with Indian thousand separators (e.g. 12,34,567)."""
    whole = int(round(abs_value))
    text = str(whole)
    if len(text) <= 3:
        return text
    last3 = text[-3:]
    rest = text[:-3]
    parts: list[str] = []
    while rest:
        parts.append(rest[-2:])
        rest = rest[:-2]
    return ",".join([*reversed(parts), last3])
