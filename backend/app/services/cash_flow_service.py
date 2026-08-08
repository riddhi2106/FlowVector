"""Aggregate extracted documents into cash-flow analysis."""

from collections import Counter
import asyncio
import re
import time
from uuid import UUID

from app.core.auth import get_tenant_id
from app.engines.analysis import run_deterministic_analysis
from app.engines.action_playbook import generate_cash_actions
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

# Models sometimes regurgitate prompt scaffolding instead of writing the summary.
_INSTRUCTION_ECHO = re.compile(
    r"(?im)^\s*(?:\*|-|\d+[.)])?\s*"
    r"(?:role|audience|task|format|tone|constraints?|capacity\s*&\s*role)\s*:"
)

# project_id -> (fingerprint, expires_at, response)
_analysis_cache: dict[str, tuple[str, float, CashFlowAnalysisResponse]] = {}
_CACHE_TTL_SEC = 45.0
_NARRATIVE_TIMEOUT_SEC = 8.0


def _is_instruction_echo(text: str) -> bool:
    hits = _INSTRUCTION_ECHO.findall(text)
    return len(hits) >= 2


def _runs_fingerprint(runs) -> str:
    parts = []
    for run in runs:
        completed = run.completed_at.isoformat() if run.completed_at else ""
        parts.append(f"{run.id}:{run.status}:{completed}")
    return "|".join(parts) if parts else "empty"

def _fallback_narrative(
    *,
    documents_processed: int,
    event_count: int,
    metrics: dict,
    data_quality: dict,
    insights: list[dict],
    monthly_forecast: dict,
    currency: str,
) -> str:
    from app.core.money_format import format_money

    money = lambda n: format_money(n, currency)
    runway = metrics.get("runway_months")
    runway_txt = f"{runway} months" if runway is not None else "N/A"
    bullets = [
        f"Cash position is {money(metrics.get('cash_position', 0))} "
        f"({metrics.get('cash_position_source', 'unknown')}) across "
        f"{documents_processed} documents and {event_count} cash events.",
        f"Monthly burn is {money(metrics.get('burn_rate_monthly', 0))}; "
        f"avg monthly net is {money(metrics.get('avg_monthly_net', 0))}; "
        f"runway is {runway_txt}.",
        f"Data quality is {data_quality.get('level')} "
        f"(score {data_quality.get('score')}/100).",
    ]
    for insight in insights[:2]:
        msg = insight.get("message") or insight.get("title")
        if msg:
            bullets.append(str(msg))
    preds = (monthly_forecast.get("predictions") or [])[:1]
    if preds:
        p = preds[0]
        bullets.append(
            f"Next month ({p['month']}): projected net {money(p['projected_net'])}, "
            f"balance {money(p['projected_balance'])}."
        )
    return "\n".join(f"• {b}" for b in bullets[:5])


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
    fallback = _fallback_narrative(
        documents_processed=documents_processed,
        event_count=event_count,
        metrics=metrics,
        data_quality=data_quality,
        insights=insights,
        monthly_forecast=monthly_forecast,
        currency=currency,
    )
    # Skip LLM when there's little to summarize — fallback is instant and accurate.
    if event_count == 0 or (data_quality.get("level") == "insufficient" and documents_processed == 0):
        return fallback

    from app.core.money_format import format_money

    money = lambda n: format_money(n, currency)
    preds = monthly_forecast.get("predictions") or []
    pred_summary = [
        f"{p['month']}: net {money(p['projected_net'])}, balance {money(p['projected_balance'])}"
        for p in preds[:3]
    ]
    insight_lines = "\n".join(f"- {i['title']}: {i['message']}" for i in insights[:4])
    forecast_lines = "\n".join(f"- {line}" for line in pred_summary) or "- Not enough history yet"

    prompt = f"""Cash-flow facts ({currency} — do not convert):
- Documents analyzed: {documents_processed}
- Cash events: {event_count}
- Data quality: {data_quality.get('level')} (score {data_quality.get('score')}/100)
- Cash position: {money(metrics.get('cash_position', 0))} ({metrics.get('cash_position_source', 'unknown')})
- Monthly burn: {money(metrics.get('burn_rate_monthly', 0))}
- Runway: {metrics.get('runway_months') or 'N/A'} months
- Avg monthly net: {money(metrics.get('avg_monthly_net', 0))}
Key insights:
{insight_lines or '- None'}
3-month forecast:
{forecast_lines}

Write 3-5 plain-language bullet points for a small business owner about this cash-flow outlook.
Rules: use only the numbers above; keep amounts in {currency} (lakhs/crores for large INR); be direct and actionable.
Output ONLY the bullet points — no Role, Audience, Task, Format, Tone, Constraints, or other headings."""

    try:
        text = await asyncio.wait_for(
            generate_text(prompt, max_output_tokens=512),
            timeout=_NARRATIVE_TIMEOUT_SEC,
        )
    except (asyncio.TimeoutError, Exception):
        return fallback

    if not text or _is_instruction_echo(text):
        return fallback
    return text


async def run_cash_flow_analysis(project_id: UUID) -> CashFlowAnalysisResponse:
    project = require_project(project_id)
    tenant_id = get_tenant_id()
    runs = list_extraction_runs(tenant_id, limit=200, project_id=project_id)
    fingerprint = _runs_fingerprint(runs)
    cache_key = str(project_id)
    cached = _analysis_cache.get(cache_key)
    if cached and cached[0] == fingerprint and cached[1] > time.monotonic():
        return cached[2]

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

    dedup_dict = dedup_summary.as_dict()
    actions = generate_cash_actions(
        metrics=metrics,
        data_quality=data_quality,
        monthly_forecast=monthly_forecast,
        recurring=recurring,
        anomalies=anomalies,
        outflows=outflows,
        inflows=inflows,
        deduplication=dedup_dict,
        currency=currency,
    )

    response = CashFlowAnalysisResponse(
        project_id=project_id,
        currency=currency,
        metrics=metrics,
        inflows=inflows[:50],
        outflows=outflows[:50],
        forecast=forecast,
        monthly_forecast=monthly_forecast,
        data_quality=data_quality,
        insights=insights,
        deduplication=dedup_dict,
        anomalies=anomalies,
        recurring_expenses=recurring,
        actions=actions,
        documents_processed=docs_processed,
        events_collected=len(analysis_events),
        by_document_type=dict(by_type),
        narrative=narrative,
    )
    _analysis_cache[cache_key] = (fingerprint, time.monotonic() + _CACHE_TTL_SEC, response)
    return response
