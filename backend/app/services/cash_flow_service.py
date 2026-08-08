"""Aggregate extracted documents into cash-flow analysis."""

from collections import Counter
from uuid import UUID

from app.core.auth import get_tenant_id
from app.engines.analysis import run_deterministic_analysis
from app.engines.prediction_engine import run_prediction_analysis
from app.models.extraction_schemas import CashFlowAnalysisResponse, CashFlowEvent, ExtractionRunStatus
from app.services.llm_service import generate_text
from app.services.cash_flow_dedup import deduplicate_events
from app.services.cash_flow_normalizer import (
    events_to_transactions,
    extract_latest_closing_balance,
    normalize_extraction_to_events,
    resolve_display_currency,
)
from app.services.extraction_store import list_extraction_runs
from app.services.project_service import require_project


async def _generate_narrative(
    *,
    documents_processed: int,
    event_count: int,
    metrics: dict,
    data_quality: dict,
    insights: list[dict],
    monthly_forecast: dict,
    currency: str = "USD",
) -> str | None:
    from app.core.money_format import format_money

    money = lambda n: format_money(n, currency)
    preds = monthly_forecast.get("predictions") or []
    pred_summary = [
        f"{p['month']}: net {money(p['projected_net'])}, balance {money(p['projected_balance'])}"
        for p in preds[:3]
    ]

    prompt = f"""You are a financial analyst advising a small business owner.
Summarize the cash-flow outlook in 3-5 bullet points. Be direct and actionable.
Use ONLY the numbers provided — do not invent figures.
Report all amounts exactly as given in {currency}. For INR use lakhs/crores wording if amounts are large; for USD use millions/billions. Do not convert currencies.

Documents analyzed: {documents_processed}
Cash events: {event_count}
Data quality: {data_quality.get('level')} (score {data_quality.get('score')}/100)
Cash position: {money(metrics.get('cash_position', 0))} ({metrics.get('cash_position_source', 'unknown')})
Monthly burn: {money(metrics.get('burn_rate_monthly', 0))}
Runway: {metrics.get('runway_months') or 'N/A'} months
Avg monthly net: {money(metrics.get('avg_monthly_net', 0))}

Key insights:
{chr(10).join(f"- {i['title']}: {i['message']}" for i in insights[:4])}

3-month forecast:
{chr(10).join(f"- {line}" for line in pred_summary) or "Not enough history yet"}

Write a plain-language summary for the business owner:"""

    return await generate_text(prompt)


async def run_cash_flow_analysis(project_id: UUID) -> CashFlowAnalysisResponse:
    project = require_project(project_id)
    tenant_id = get_tenant_id()
    runs = list_extraction_runs(tenant_id, limit=200, project_id=project_id)
    currency = resolve_display_currency(runs, getattr(project, "currency", "USD"))

    all_events: list[CashFlowEvent] = []
    by_type: Counter[str] = Counter()
    docs_processed = 0

    for run in runs:
        if run.status != ExtractionRunStatus.COMPLETED:
            continue
        docs_processed += 1
        dtype = run.document_type or run.detected_type
        if dtype:
            by_type[dtype.value] += 1
        all_events.extend(normalize_extraction_to_events(run))

    all_events, dedup_summary = deduplicate_events(all_events)
    analysis_events = [e for e in all_events if not e.is_duplicate]
    inflows = [e for e in analysis_events if e.amount > 0]
    outflows = [e for e in analysis_events if e.amount < 0]

    inflows.sort(key=lambda e: e.event_date, reverse=True)
    outflows.sort(key=lambda e: e.event_date, reverse=True)

    transactions = events_to_transactions(all_events)
    active_transactions = [t for t in transactions if not t.get("is_duplicate")]
    cash_anchor, has_bank = extract_latest_closing_balance(runs)
    bank_balance_available = cash_anchor is not None

    if active_transactions:
        prediction = run_prediction_analysis(
            active_transactions,
            cash_anchor=cash_anchor,
            has_bank_statement=has_bank,
            bank_balance_available=bank_balance_available,
            currency=currency,
        )
        metrics = prediction["metrics"]
        monthly_forecast = prediction["monthly_forecast"]
        data_quality = prediction["data_quality"]
        insights = prediction["insights"]
        anomalies = prediction["anomalies"]
        recurring = prediction["recurring_expenses"]

        daily_result = run_deterministic_analysis(active_transactions)
        forecast = daily_result["forecast"]

        if dedup_summary.duplicates_removed > 0:
            insights.insert(
                0,
                {
                    "type": "info",
                    "title": "Duplicates removed",
                    "message": (
                        f"{dedup_summary.duplicates_removed} invoice/receipt "
                        f"{'entry' if dedup_summary.duplicates_removed == 1 else 'entries'} "
                        "matched bank statement lines (or duplicate uploads) and were excluded from totals."
                    ),
                },
            )
    else:
        metrics = {
            "cash_position": 0,
            "cash_position_source": "unknown",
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
        forecast = {"horizons": {}, "daily_series": []}
        monthly_forecast = {"historical": [], "predictions": [], "method": "none"}
        data_quality = {
            "level": "insufficient",
            "score": 0,
            "transaction_count": 0,
            "months_of_history": 0,
            "has_bank_statement": False,
            "bank_balance_available": False,
            "runway_reliable": False,
            "forecast_reliable": False,
            "recommendations": ["Upload bank statements and invoices to begin analysis."],
        }
        insights = []
        anomalies = []
        recurring = []

    narrative = await _generate_narrative(
        documents_processed=docs_processed,
        event_count=len(analysis_events),
        metrics=metrics,
        data_quality=data_quality,
        insights=insights,
        monthly_forecast=monthly_forecast,
        currency=currency,
    )

    return CashFlowAnalysisResponse(
        project_id=project_id,
        currency=currency,
        metrics=metrics,
        inflows=inflows[:50],
        outflows=outflows[:50],
        forecast=forecast,
        monthly_forecast=monthly_forecast,
        data_quality=data_quality,
        insights=insights,
        deduplication=dedup_summary.as_dict(),
        anomalies=anomalies,
        recurring_expenses=recurring,
        documents_processed=docs_processed,
        events_collected=len(analysis_events),
        by_document_type=dict(by_type),
        narrative=narrative,
    )
