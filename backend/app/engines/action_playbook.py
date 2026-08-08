"""Cash Operating Guide — ranked actions grounded only in verified analysis metrics."""

from __future__ import annotations

from typing import Any


def generate_cash_actions(
    *,
    metrics: dict[str, Any],
    data_quality: dict[str, Any],
    monthly_forecast: dict[str, Any],
    recurring: list[dict[str, Any]],
    anomalies: list[dict[str, Any]],
    outflows: list[Any],
    inflows: list[Any],
    deduplication: dict[str, Any],
    currency: str = "USD",
) -> list[dict[str, Any]]:
    """Return priority-sorted action cards. No invented numbers — cite metrics only."""
    from app.core.money_format import format_money

    money = lambda n: format_money(float(n or 0), currency)
    actions: list[dict[str, Any]] = []

    def add(
        *,
        action_id: str,
        priority: int,
        severity: str,
        category: str,
        title: str,
        action: str,
        rationale: str,
        metric_refs: list[str],
    ) -> None:
        actions.append(
            {
                "id": action_id,
                "priority": priority,
                "severity": severity,
                "category": category,
                "title": title,
                "action": action,
                "rationale": rationale,
                "metric_refs": metric_refs,
            }
        )

    level = data_quality.get("level") or "insufficient"
    runway_days = metrics.get("runway_days")
    runway_months = metrics.get("runway_months")
    burn = float(metrics.get("burn_rate_monthly") or 0)
    avg_net = float(metrics.get("avg_monthly_net") or 0)
    cash = float(metrics.get("cash_position") or 0)
    runway_reliable = bool(data_quality.get("runway_reliable"))

    if level == "insufficient" or int(data_quality.get("transaction_count") or 0) == 0:
        add(
            action_id="upload_more_data",
            priority=1,
            severity="high",
            category="data",
            title="Build a usable cash picture",
            action=(
                "Upload at least one recent bank statement plus open invoices/receipts, "
                "then refresh Cash Flow."
            ),
            rationale="There is not enough transaction history to recommend cost or collection moves yet.",
            metric_refs=[
                f"data_quality={level}",
                f"transaction_count={data_quality.get('transaction_count', 0)}",
            ],
        )
        return actions

    if not data_quality.get("has_bank_statement") or not runway_reliable:
        add(
            action_id="add_bank_closing_balance",
            priority=2,
            severity="high",
            category="data",
            title="Anchor cash with a bank statement",
            action=(
                "Upload a bank statement that includes opening/closing balance so runway "
                "and shortfall actions are trustworthy."
            ),
            rationale="Without a bank closing balance, cash position and runway are estimates only.",
            metric_refs=[
                f"has_bank_statement={bool(data_quality.get('has_bank_statement'))}",
                f"runway_reliable={runway_reliable}",
                f"cash_position={money(cash)}",
            ],
        )

    if runway_reliable and runway_days is not None and runway_days < 90:
        add(
            action_id="protect_runway",
            priority=1,
            severity="critical",
            category="liquidity",
            title="Protect cash for the next 90 days",
            action=(
                "Freeze non-essential spend this week, chase the largest unpaid customer invoices, "
                "and delay discretionary vendor payments that are not payroll/rent/loan EMI."
            ),
            rationale=(
                f"At ~{money(burn)}/mo burn, cash lasts about {int(runway_days)} days "
                f"({runway_months} months)."
            ),
            metric_refs=[
                f"runway_days={runway_days}",
                f"runway_months={runway_months}",
                f"burn_rate_monthly={money(burn)}",
                f"cash_position={money(cash)}",
            ],
        )
    elif runway_reliable and runway_days is not None and runway_days < 180:
        add(
            action_id="rebuild_buffer",
            priority=3,
            severity="high",
            category="liquidity",
            title="Rebuild toward a 6-month cash buffer",
            action=(
                "Set a weekly cash review, pause new hires/tools until runway is above 6 months, "
                "and pull forward any receivable collections you can accelerate."
            ),
            rationale=f"Runway is about {runway_months} months — below a common 6-month safety buffer.",
            metric_refs=[
                f"runway_days={runway_days}",
                f"runway_months={runway_months}",
                f"burn_rate_monthly={money(burn)}",
            ],
        )

    preds = monthly_forecast.get("predictions") or []
    if len(preds) >= 2:
        dip = next((p for p in preds if float(p.get("projected_balance") or 0) < 0), None)
        if dip:
            add(
                action_id="avoid_forecast_shortfall",
                priority=1,
                severity="critical",
                category="forecast",
                title=f"Prevent projected shortfall by {dip.get('month')}",
                action=(
                    "Cut or defer variable costs before that month, and prioritise collecting "
                    "open receivables so the projected balance does not go negative."
                ),
                rationale=(
                    f"Forecast shows balance {money(dip.get('projected_balance'))} "
                    f"in {dip.get('month')} (net {money(dip.get('projected_net'))})."
                ),
                metric_refs=[
                    f"projected_balance[{dip.get('month')}]={money(dip.get('projected_balance'))}",
                    f"projected_net[{dip.get('month')}]={money(dip.get('projected_net'))}",
                ],
            )
        elif len(preds) >= 3:
            third = preds[2]
            if float(third.get("projected_net") or 0) < avg_net * 0.7 and avg_net != 0:
                add(
                    action_id="arrest_declining_trend",
                    priority=4,
                    severity="medium",
                    category="forecast",
                    title="Arrest the declining net-cash trend",
                    action=(
                        "Compare the next 90 days of known bills to last quarter’s average net; "
                        "cut the weakest recurring costs first."
                    ),
                    rationale=(
                        f"3-month outlook net ({money(third.get('projected_net'))}) is below "
                        f"recent average net ({money(avg_net)})."
                    ),
                    metric_refs=[
                        f"projected_net[{third.get('month')}]={money(third.get('projected_net'))}",
                        f"avg_monthly_net={money(avg_net)}",
                    ],
                )

    if avg_net < 0:
        top_out = sorted(
            [e for e in outflows if getattr(e, "amount", 0) < 0],
            key=lambda e: abs(float(e.amount)),
            reverse=True,
        )[:3]
        names = ", ".join(
            (getattr(e, "description", None) or "outflow")[:40] for e in top_out
        ) or "largest outflows"
        add(
            action_id="stop_monthly_bleed",
            priority=2,
            severity="critical",
            category="costs",
            title="Stop the monthly cash bleed",
            action=(
                f"Review and renegotiate or pause the largest outflows ({names}). "
                "Do not add new fixed costs until average monthly net is positive."
            ),
            rationale=f"Average monthly net is {money(avg_net)} — cash is shrinking each month.",
            metric_refs=[
                f"avg_monthly_net={money(avg_net)}",
                f"avg_monthly_outflow={money(metrics.get('avg_monthly_outflow'))}",
                f"avg_monthly_inflow={money(metrics.get('avg_monthly_inflow'))}",
            ],
        )

    if recurring:
        top = recurring[0]
        merchant = top.get("merchant") or "Top vendor"
        avg_amt = float(top.get("avg_amount") or 0)
        freq = int(top.get("frequency_days") or 30)
        monthly_equiv = avg_amt * (30 / max(freq, 1))
        outflow_base = float(metrics.get("avg_monthly_outflow") or 0) or 1.0
        share = monthly_equiv / outflow_base
        if share >= 0.15 or avg_amt > 0:
            add(
                action_id="review_top_recurring",
                priority=5 if (runway_days or 999) >= 90 else 3,
                severity="medium" if share < 0.25 else "high",
                category="costs",
                title=f"Challenge recurring spend: {merchant}",
                action=(
                    f"Confirm {merchant} is still essential; cancel, downgrade, or renegotiate "
                    f"before the next cycle (~every {freq} days)."
                ),
                rationale=(
                    f"{merchant} averages {money(avg_amt)} every {freq} days "
                    f"(~{money(monthly_equiv)}/mo equivalent)."
                ),
                metric_refs=[
                    f"recurring[0].merchant={merchant}",
                    f"recurring[0].avg_amount={money(avg_amt)}",
                    f"recurring[0].frequency_days={freq}",
                ],
            )

    unmatched = int(deduplication.get("unmatched_documents") or 0)
    if unmatched > 0:
        add(
            action_id="collect_or_reconcile_invoices",
            priority=4,
            severity="medium",
            category="collections",
            title="Chase or reconcile open document amounts",
            action=(
                "Review unmatched invoices/receipts: collect anything still unpaid, "
                "and mark duplicates against the bank so cash totals stay clean."
            ),
            rationale=(
                f"{unmatched} document "
                f"{'entry' if unmatched == 1 else 'entries'} did not match bank lines "
                "and still affect the cash picture."
            ),
            metric_refs=[
                f"unmatched_documents={unmatched}",
                f"duplicates_removed={deduplication.get('duplicates_removed', 0)}",
            ],
        )

    if anomalies:
        a = anomalies[0]
        add(
            action_id="investigate_anomaly",
            priority=6,
            severity="medium",
            category="costs",
            title="Investigate unusual cash movement",
            action=(
                f"Verify the transaction on {a.get('date')}: "
                f"{(a.get('description') or 'unusual item')[:60]} "
                f"({money(a.get('amount'))}) — confirm it is expected or reverse/recover if not."
            ),
            rationale=str(a.get("reason") or "Flagged as an anomaly versus recent patterns."),
            metric_refs=[
                f"anomaly.date={a.get('date')}",
                f"anomaly.amount={money(a.get('amount'))}",
            ],
        )

    receivable_like = [
        e
        for e in inflows
        if str(getattr(e, "category", "")).lower() in ("invoice", "receivable", "sales")
        or "invoice" in str(getattr(e, "description", "")).lower()
    ]
    if receivable_like and runway_reliable and runway_days is not None and runway_days < 180:
        top_in = max(receivable_like, key=lambda e: float(getattr(e, "amount", 0) or 0))
        add(
            action_id="accelerate_collections",
            priority=3,
            severity="high",
            category="collections",
            title="Accelerate customer collections",
            action=(
                f"Prioritise collecting "
                f"{(getattr(top_in, 'description', None) or 'top receivable')[:50]} "
                f"({money(getattr(top_in, 'amount', 0))}) before adding new spend."
            ),
            rationale="Inflows from documents exist while runway is still below a comfortable buffer.",
            metric_refs=[
                f"runway_days={runway_days}",
                f"top_inflow={money(getattr(top_in, 'amount', 0))}",
            ],
        )

    if (
        runway_reliable
        and runway_days is not None
        and runway_days >= 180
        and avg_net >= 0
        and level in ("moderate", "good")
    ):
        add(
            action_id="maintain_discipline",
            priority=8,
            severity="low",
            category="liquidity",
            title="Keep the buffer — spend with a cash gate",
            action=(
                "Keep a written rule: no new fixed monthly cost unless runway stays above 6 months "
                "after the spend."
            ),
            rationale=(
                f"Runway looks healthy (~{runway_months} months) with non-negative average net "
                f"({money(avg_net)})."
            ),
            metric_refs=[
                f"runway_months={runway_months}",
                f"avg_monthly_net={money(avg_net)}",
                f"data_quality={level}",
            ],
        )

    if int(data_quality.get("score") or 0) < 60 and level != "insufficient":
        add(
            action_id="improve_data_quality",
            priority=7,
            severity="medium",
            category="data",
            title="Improve data quality for sharper guidance",
            action=(
                "Add another month of bank history and clear wrong uploads from History "
                "so actions are based on cleaner totals."
            ),
            rationale=f"Data quality score is {data_quality.get('score')}/100 ({level}).",
            metric_refs=[
                f"data_quality.score={data_quality.get('score')}",
                f"months_of_history={data_quality.get('months_of_history')}",
            ],
        )

    actions.sort(key=lambda a: (a["priority"], a["id"]))
    # Deduplicate by id, keep best priority
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for item in actions:
        if item["id"] in seen:
            continue
        seen.add(item["id"])
        unique.append(item)
    return unique[:6]
