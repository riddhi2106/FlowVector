from datetime import date, timedelta
from uuid import uuid4

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression

MODEL_VERSIONS = {
    "metrics_engine": "1.0.0",
    "forecast_engine": "1.0.0",
    "anomaly_engine": "1.0.0",
    "recurring_engine": "1.0.0",
}


def _to_dataframe(transactions: list[dict]) -> pd.DataFrame:
    if not transactions:
        return pd.DataFrame(columns=["transaction_date", "description", "amount", "is_duplicate"])
    df = pd.DataFrame(transactions)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"]).dt.date
    df["amount"] = pd.to_numeric(df["amount"])
    return df


def compute_metrics(df: pd.DataFrame) -> dict:
    active = df[~df.get("is_duplicate", False)] if not df.empty else df
    inflows = active[active["amount"] > 0]["amount"].sum()
    outflows = active[active["amount"] < 0]["amount"].sum()
    net = float(inflows + outflows)
    cash_position = float(net)

    daily_net = (
        active.groupby("transaction_date")["amount"].sum().sort_index()
        if not active.empty
        else pd.Series(dtype=float)
    )
    burn_rate = float(abs(daily_net[daily_net < 0].mean())) if (daily_net < 0).any() else 0.0
    runway_days = int(cash_position / burn_rate) if burn_rate > 0 else None

    return {
        "cash_position": round(cash_position, 2),
        "total_inflows": round(float(inflows), 2),
        "total_outflows": round(float(outflows), 2),
        "net_cash_flow": round(net, 2),
        "burn_rate_daily": round(burn_rate, 2),
        "runway_days": runway_days,
        "transaction_count": int(len(active)),
    }


def compute_forecast(df: pd.DataFrame, horizons: tuple[int, ...] = (30, 60, 90)) -> dict:
    active = df[~df.get("is_duplicate", False)] if not df.empty else df
    if active.empty:
        return {"horizons": {}, "daily_series": []}

    daily = active.groupby("transaction_date")["amount"].sum().sort_index()
    daily.index = pd.to_datetime(daily.index)
    daily = daily.asfreq("D", fill_value=0.0)

    X = np.arange(len(daily)).reshape(-1, 1)
    y = daily.values
    model = LinearRegression()
    model.fit(X, y)

    last_date = daily.index[-1].date()
    cumulative = float(daily.sum())
    horizons: dict[str, dict] = {}
    for h in (30, 60, 90):
        future_x = np.arange(len(daily), len(daily) + h).reshape(-1, 1)
        projected_daily = model.predict(future_x)
        projected_cumulative = float(projected_daily.sum())
        std = float(np.std(projected_daily))
        horizons[str(h)] = {
            "projected_net": round(projected_cumulative, 2),
            "projected_balance": round(cumulative + projected_cumulative, 2),
            "confidence_low": round(cumulative + projected_cumulative - 1.96 * std * h, 2),
            "confidence_high": round(cumulative + projected_cumulative + 1.96 * std * h, 2),
        }

    series = [
        {"date": d.strftime("%Y-%m-%d"), "amount": round(float(v), 2)}
        for d, v in daily.items()
    ]
    return {"horizons": horizons, "daily_series": series, "baseline_date": last_date.isoformat()}


def detect_anomalies(df: pd.DataFrame) -> list[dict]:
    active = df[~df.get("is_duplicate", False)] if not df.empty else df
    if len(active) < 10:
        return []

    features = active[["amount"]].copy()
    features["abs_amount"] = features["amount"].abs()
    clf = IsolationForest(contamination=0.05, random_state=42)
    preds = clf.fit_predict(features[["amount", "abs_amount"]])

    anomalies = []
    for (_, row), pred in zip(active.iterrows(), preds, strict=False):
        if pred == -1:
            anomalies.append(
                {
                    "date": row["transaction_date"].isoformat()
                    if hasattr(row["transaction_date"], "isoformat")
                    else str(row["transaction_date"]),
                    "description": row["description"],
                    "amount": round(float(row["amount"]), 2),
                    "reason": "unusual_amount",
                }
            )
    return anomalies


def detect_recurring_expenses(df: pd.DataFrame) -> list[dict]:
    active = df[~df.get("is_duplicate", False)] if not df.empty else df
    outflows = active[active["amount"] < 0].copy()
    if outflows.empty:
        return []

    outflows["merchant_key"] = outflows["description"].str.upper().str[:20]
    recurring = []
    for merchant, group in outflows.groupby("merchant_key"):
        if len(group) < 2:
            continue
        amounts = group["amount"].abs()
        if amounts.std() / amounts.mean() > 0.15:
            continue
        dates = pd.to_datetime(group["transaction_date"]).sort_values()
        intervals = dates.diff().dt.days.dropna()
        if intervals.empty or intervals.mean() > 45:
            continue
        recurring.append(
            {
                "merchant": merchant,
                "avg_amount": round(float(amounts.mean()), 2),
                "frequency_days": round(float(intervals.mean()), 1),
                "occurrences": int(len(group)),
            }
        )
    return sorted(recurring, key=lambda x: x["avg_amount"], reverse=True)


def run_deterministic_analysis(transactions: list[dict]) -> dict:
    df = _to_dataframe(transactions)
    return {
        "model_versions": MODEL_VERSIONS,
        "metrics": compute_metrics(df),
        "forecast": compute_forecast(df),
        "anomalies": detect_anomalies(df),
        "recurring_expenses": detect_recurring_expenses(df),
    }
