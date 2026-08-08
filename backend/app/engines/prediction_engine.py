"""Smart cash-flow predictions: monthly forecast, runway, data quality, insights."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd

PREDICTION_MODEL_VERSION = "2.0.0"

MIN_EVENTS_LIMITED = 5
MIN_EVENTS_GOOD = 15
MIN_DAYS_LIMITED = 14
MIN_DAYS_GOOD = 60


def _to_dataframe(transactions: list[dict]) -> pd.DataFrame:
    if not transactions:
        return pd.DataFrame(columns=["transaction_date", "description", "amount"])
    df = pd.DataFrame(transactions)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    df["amount"] = pd.to_numeric(df["amount"])
    return df.sort_values("transaction_date")


def assess_data_quality(
    transactions: list[dict],
    *,
    has_bank_statement: bool,
    bank_balance_available: bool,
    months_of_history: float,
) -> dict[str, Any]:
    count = len(transactions)
    if count == 0:
        level = "insufficient"
        score = 0
    elif count < MIN_EVENTS_LIMITED or months_of_history < 0.5:
        level = "insufficient"
        score = 25
    elif not has_bank_statement and count < MIN_EVENTS_GOOD:
        level = "limited"
        score = 45
    elif has_bank_statement and bank_balance_available and months_of_history >= 2:
        level = "good"
        score = 85
    elif has_bank_statement or months_of_history >= 1:
        level = "moderate"
        score = 65
    else:
        level = "limited"
        score = 40

    recommendations: list[str] = []
    if not has_bank_statement:
        recommendations.append("Upload at least one bank statement for accurate cash position and runway.")
    if months_of_history < 2:
        recommendations.append("Add 2–3 months of statements for reliable monthly predictions.")
    if count < MIN_EVENTS_GOOD:
        recommendations.append("More transactions improve forecast confidence — upload additional statements or receipts.")
    if not bank_balance_available and has_bank_statement:
        recommendations.append("Ensure bank statements include opening/closing balances.")

    return {
        "level": level,
        "score": score,
        "transaction_count": count,
        "months_of_history": round(months_of_history, 1),
        "has_bank_statement": has_bank_statement,
        "bank_balance_available": bank_balance_available,
        "runway_reliable": level in ("moderate", "good") and bank_balance_available,
        "forecast_reliable": level in ("moderate", "good") and months_of_history >= 1,
        "recommendations": recommendations,
    }


def _months_span(df: pd.DataFrame) -> float:
    if df.empty:
        return 0.0
    span = (df["transaction_date"].max() - df["transaction_date"].min()).days
    return max(span / 30.44, 1 / 30.44 if len(df) else 0)


def compute_enhanced_metrics(
    transactions: list[dict],
    *,
    cash_anchor: float | None,
    lookback_days: int = 90,
) -> dict[str, Any]:
    df = _to_dataframe(transactions)
    if df.empty:
        return {
            "cash_position": cash_anchor or 0,
            "cash_position_source": "bank_statement" if cash_anchor else "unknown",
            "total_inflows": 0,
            "total_outflows": 0,
            "net_cash_flow": 0,
            "burn_rate_daily": 0,
            "burn_rate_monthly": 0,
            "runway_days": None,
            "runway_months": None,
            "transaction_count": 0,
            "avg_monthly_inflow": 0,
            "avg_monthly_outflow": 0,
            "avg_monthly_net": 0,
        }

    cutoff = df["transaction_date"].max() - pd.Timedelta(days=lookback_days)
    recent = df[df["transaction_date"] >= cutoff]

    total_inflows = float(df[df["amount"] > 0]["amount"].sum())
    total_outflows = float(df[df["amount"] < 0]["amount"].sum())
    net = total_inflows + total_outflows

    recent_daily = recent.groupby(recent["transaction_date"].dt.date)["amount"].sum()
    burn_daily = float(abs(recent_daily[recent_daily < 0].mean())) if (recent_daily < 0).any() else 0.0

    if cash_anchor is not None:
        cash_position = cash_anchor
        cash_source = "bank_statement"
    else:
        cash_position = float(net)
        cash_source = "estimated_from_transactions"

    runway_days = int(cash_position / burn_daily) if burn_daily > 0 and cash_position > 0 else None
    runway_months = round(runway_days / 30.44, 1) if runway_days else None

    monthly = df.assign(month=df["transaction_date"].dt.to_period("M")).groupby("month")["amount"].sum()
    inflow_m = float(monthly[monthly > 0].mean()) if (monthly > 0).any() else 0.0
    outflow_m = float(monthly[monthly < 0].mean()) if (monthly < 0).any() else 0.0

    return {
        "cash_position": round(cash_position, 2),
        "cash_position_source": cash_source,
        "total_inflows": round(total_inflows, 2),
        "total_outflows": round(total_outflows, 2),
        "net_cash_flow": round(net, 2),
        "burn_rate_daily": round(burn_daily, 2),
        "burn_rate_monthly": round(burn_daily * 30.44, 2),
        "runway_days": runway_days,
        "runway_months": runway_months,
        "transaction_count": int(len(df)),
        "avg_monthly_inflow": round(inflow_m, 2),
        "avg_monthly_outflow": round(outflow_m, 2),
        "avg_monthly_net": round(float(monthly.mean()) if len(monthly) else 0, 2),
        "lookback_days": lookback_days,
    }


def compute_monthly_forecast(
    transactions: list[dict],
    *,
    cash_anchor: float | None,
    months_ahead: int = 6,
) -> dict[str, Any]:
    df = _to_dataframe(transactions)
    if df.empty:
        return {"historical": [], "predictions": [], "method": "none"}

    monthly = (
        df.assign(month=df["transaction_date"].dt.to_period("M"))
        .groupby("month")["amount"]
        .sum()
        .sort_index()
    )

    historical = [
        {
            "month": str(period),
            "net_cash_flow": round(float(amount), 2),
            "inflows": round(float(df[(df["transaction_date"].dt.to_period("M") == period) & (df["amount"] > 0)]["amount"].sum()), 2),
            "outflows": round(float(df[(df["transaction_date"].dt.to_period("M") == period) & (df["amount"] < 0)]["amount"].sum()), 2),
        }
        for period, amount in monthly.items()
    ]

    if len(monthly) < 2:
        return {
            "historical": historical,
            "predictions": [],
            "method": "insufficient_history",
            "message": "Need at least 2 months of data for monthly predictions.",
        }

    y = monthly.values.astype(float)
    x = np.arange(len(y))
    coeffs = np.polyfit(x, y, deg=min(1, len(y) - 1))
    trend = np.poly1d(coeffs)
    residuals = y - trend(x)
    std = float(np.std(residuals)) if len(residuals) > 1 else abs(float(y.std()))

    last_period = monthly.index[-1]
    balance = cash_anchor if cash_anchor is not None else float(monthly.cumsum().iloc[-1])

    predictions = []
    for i in range(1, months_ahead + 1):
        future_idx = len(y) - 1 + i
        projected_net = float(trend(future_idx))
        balance = balance + projected_net
        month_label = (last_period + i).strftime("%Y-%m")
        predictions.append({
            "month": month_label,
            "projected_net": round(projected_net, 2),
            "projected_balance": round(balance, 2),
            "confidence_low": round(balance - 1.96 * std * i, 2),
            "confidence_high": round(balance + 1.96 * std * i, 2),
        })

    return {
        "historical": historical,
        "predictions": predictions,
        "method": "linear_trend_monthly",
        "baseline_month": str(last_period),
    }


def generate_insights(
    metrics: dict[str, Any],
    monthly_forecast: dict[str, Any],
    data_quality: dict[str, Any],
    recurring: list[dict],
    *,
    currency: str = "USD",
) -> list[dict[str, str]]:
    from app.core.money_format import format_money

    insights: list[dict[str, str]] = []
    money = lambda n: format_money(n, currency)

    if data_quality["level"] == "insufficient":
        insights.append({
            "type": "warning",
            "title": "Insufficient data",
            "message": "Upload bank statements covering 2+ months before trusting runway or forecasts.",
        })
        return insights

    if metrics.get("runway_days") is not None and data_quality.get("runway_reliable"):
        days = metrics["runway_days"]
        if days < 90:
            insights.append({
                "type": "critical",
                "title": "Low runway",
                "message": (
                    f"At current burn (~{money(metrics.get('burn_rate_monthly', 0))}/mo), "
                    f"cash lasts about {days} days."
                ),
            })
        elif days < 180:
            insights.append({
                "type": "warning",
                "title": "Runway under 6 months",
                "message": f"Approximately {metrics.get('runway_months', 0)} months of runway at trailing burn rate.",
            })
        else:
            insights.append({
                "type": "positive",
                "title": "Healthy runway",
                "message": f"About {metrics.get('runway_months', 0)} months runway at current burn.",
            })
    elif not data_quality.get("runway_reliable"):
        insights.append({
            "type": "info",
            "title": "Runway not shown",
            "message": "Upload a bank statement with closing balance for an accurate runway estimate.",
        })

    preds = monthly_forecast.get("predictions") or []
    if len(preds) >= 3:
        third = preds[2]
        if third["projected_balance"] < 0:
            insights.append({
                "type": "critical",
                "title": "Projected cash shortfall",
                "message": f"Trend suggests negative balance by {third['month']} if patterns continue.",
            })
        elif third["projected_net"] < metrics.get("avg_monthly_net", 0) * 0.7:
            insights.append({
                "type": "warning",
                "title": "Declining cash flow trend",
                "message": (
                    f"3-month outlook ({money(third['projected_net'])} net) is below recent average."
                ),
            })

    if recurring:
        top = recurring[0]
        insights.append({
            "type": "info",
            "title": "Largest recurring cost",
            "message": (
                f"{top['merchant']} ~{money(top['avg_amount'])} every "
                f"{int(top['frequency_days'])} days."
            ),
        })

    if metrics.get("avg_monthly_net", 0) > 0:
        insights.append({
            "type": "positive",
            "title": "Positive monthly trend",
            "message": f"Average monthly net cash flow: {money(metrics['avg_monthly_net'])}.",
        })

    return insights[:6]


def run_prediction_analysis(
    transactions: list[dict],
    *,
    cash_anchor: float | None,
    has_bank_statement: bool,
    bank_balance_available: bool,
    currency: str = "USD",
) -> dict[str, Any]:
    df = _to_dataframe(transactions)
    months = _months_span(df)

    data_quality = assess_data_quality(
        transactions,
        has_bank_statement=has_bank_statement,
        bank_balance_available=bank_balance_available,
        months_of_history=months,
    )
    metrics = compute_enhanced_metrics(transactions, cash_anchor=cash_anchor)
    monthly_forecast = compute_monthly_forecast(transactions, cash_anchor=cash_anchor)

    from app.engines.analysis import detect_anomalies, detect_recurring_expenses

    if "is_duplicate" not in df.columns:
        df = df.copy()
        df["is_duplicate"] = False

    anomalies = detect_anomalies(df) if len(df) >= 10 else []
    recurring = detect_recurring_expenses(df)

    insights = generate_insights(
        metrics, monthly_forecast, data_quality, recurring, currency=currency
    )

    return {
        "model_version": PREDICTION_MODEL_VERSION,
        "metrics": metrics,
        "monthly_forecast": monthly_forecast,
        "data_quality": data_quality,
        "insights": insights,
        "anomalies": anomalies,
        "recurring_expenses": recurring,
    }
