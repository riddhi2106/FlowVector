import hashlib
from datetime import date

import pandas as pd


def transaction_hash(row: pd.Series) -> str:
    payload = f"{row['transaction_date']}|{row['description']}|{row['amount']:.2f}"
    return hashlib.sha256(payload.encode()).hexdigest()[:32]


def compute_quality_score(df: pd.DataFrame, duplicate_count: int) -> float:
    if df.empty:
        return 0.0
    valid_dates = df["transaction_date"].notna().mean()
    valid_amounts = df["amount"].notna().mean()
    valid_descriptions = (df["description"].str.len() > 0).mean()
    duplicate_penalty = min(duplicate_count / max(len(df), 1), 1.0)
    base = (valid_dates + valid_amounts + valid_descriptions) / 3
    return round(max(0.0, (base * 100) - (duplicate_penalty * 20)), 2)


def detect_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    df = df.copy()
    df["external_id"] = df.apply(transaction_hash, axis=1)
    duplicate_mask = df.duplicated(subset=["external_id"], keep="first")
    duplicate_count = int(duplicate_mask.sum())
    df["is_duplicate"] = duplicate_mask
    return df, duplicate_count


def detect_missing_periods(dates: pd.Series) -> list[str]:
    if dates.empty:
        return []
    sorted_dates = sorted(dates.dropna().unique())
    gaps: list[str] = []
    for i in range(1, len(sorted_dates)):
        delta = (sorted_dates[i] - sorted_dates[i - 1]).days
        if delta > 7:
            gaps.append(f"{sorted_dates[i - 1]} to {sorted_dates[i]} ({delta} days)")
    return gaps
