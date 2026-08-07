from datetime import date, datetime
from typing import Any
from uuid import UUID

from app.models.extraction_schemas import CashFlowEvent, DocumentType, ExtractionRunStatus
from app.services.extraction_local_store import LocalExtractionRun
from app.services.extraction_store import get_document


def _parse_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value).strip()[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _base_event(
    *,
    run: LocalExtractionRun,
    event_date: date,
    amount: float,
    description: str,
    category: str,
) -> CashFlowEvent:
    doc = get_document(run.document_id)
    return CashFlowEvent(
        event_date=event_date,
        amount=amount,
        description=description,
        category=category,
        document_type=run.document_type or run.detected_type or DocumentType.OTHER,
        source_run_id=run.id,
        source_filename=doc.filename if doc else None,
    )


def _invoice_events(run: LocalExtractionRun, data: dict[str, Any]) -> list[CashFlowEvent]:
    total = _float(data.get("total"))
    if total is None:
        return []

    meta = data.get("_meta") or {}
    direction = meta.get("flow_direction", "payable")
    signed = total if direction == "receivable" else -abs(total)

    event_date = (
        _parse_date(data.get("invoice_date"))
        or _parse_date(data.get("due_date"))
        or run.completed_at.date()
        if run.completed_at
        else date.today()
    )
    vendor = data.get("vendor_name") or "Invoice"
    inv_num = data.get("invoice_number")
    desc = f"{vendor}" + (f" #{inv_num}" if inv_num else "")
    category = "accounts_receivable" if direction == "receivable" else "accounts_payable"

    return [_base_event(run=run, event_date=event_date, amount=signed, description=desc, category=category)]


def _receipt_events(run: LocalExtractionRun, data: dict[str, Any]) -> list[CashFlowEvent]:
    total = _float(data.get("total"))
    if total is None:
        return []
    event_date = _parse_date(data.get("receipt_date")) or (
        run.completed_at.date() if run.completed_at else date.today()
    )
    merchant = data.get("merchant") or "Receipt"
    return [
        _base_event(
            run=run,
            event_date=event_date,
            amount=-abs(total),
            description=merchant,
            category="operating_expense",
        )
    ]


def _bank_statement_events(run: LocalExtractionRun, data: dict[str, Any]) -> list[CashFlowEvent]:
    events: list[CashFlowEvent] = []
    for txn in data.get("transactions") or []:
        amount = _float(txn.get("amount"))
        if amount is None or amount == 0:
            continue
        event_date = _parse_date(txn.get("transaction_date")) or (
            _parse_date(data.get("period_end")) or date.today()
        )
        desc = txn.get("description") or "Bank transaction"
        category = "deposit" if amount > 0 else "withdrawal"
        events.append(
            _base_event(
                run=run,
                event_date=event_date,
                amount=amount,
                description=desc,
                category=category,
            )
        )
    return events


def _contract_events(run: LocalExtractionRun, data: dict[str, Any]) -> list[CashFlowEvent]:
    """Contracts don't create cash events unless payment terms mention amounts — skip for now."""
    return []


def normalize_extraction_to_events(run: LocalExtractionRun) -> list[CashFlowEvent]:
    if run.status != ExtractionRunStatus.COMPLETED or not run.extracted_data:
        return []

    doc_type = run.document_type or run.detected_type
    data = run.extracted_data

    if doc_type == DocumentType.INVOICE:
        return _invoice_events(run, data)
    if doc_type == DocumentType.RECEIPT:
        return _receipt_events(run, data)
    if doc_type == DocumentType.BANK_STATEMENT:
        return _bank_statement_events(run, data)
    if doc_type == DocumentType.CONTRACT:
        return _contract_events(run, data)

    return []


def events_to_transactions(events: list[CashFlowEvent]) -> list[dict]:
    return [
        {
            "transaction_date": e.event_date.isoformat(),
            "description": e.description,
            "amount": e.amount,
            "category": e.category,
            "document_type": e.document_type.value,
            "source_run_id": str(e.source_run_id),
            "is_duplicate": False,
        }
        for e in events
    ]


def _bank_run_has_transactions(run: LocalExtractionRun) -> bool:
    if run.status != ExtractionRunStatus.COMPLETED or not run.extracted_data:
        return False
    doc_type = run.document_type or run.detected_type
    if doc_type != DocumentType.BANK_STATEMENT:
        return False
    return bool((run.extracted_data or {}).get("transactions"))


def select_events_for_analysis(
    runs: list[LocalExtractionRun],
    all_events: list[CashFlowEvent],
) -> list[CashFlowEvent]:
    """Prefer bank statement transactions to avoid double-counting invoices/receipts."""
    bank_run_ids = {run.id for run in runs if _bank_run_has_transactions(run)}
    if bank_run_ids:
        return [e for e in all_events if e.source_run_id in bank_run_ids]
    return all_events


def extract_latest_closing_balance(runs: list[LocalExtractionRun]) -> tuple[float | None, bool]:
    """Return the most recent closing balance from bank statements, if available."""
    best: tuple[date, float] | None = None
    has_bank = False

    for run in runs:
        if run.status != ExtractionRunStatus.COMPLETED or not run.extracted_data:
            continue
        doc_type = run.document_type or run.detected_type
        if doc_type != DocumentType.BANK_STATEMENT:
            continue
        has_bank = True
        data = run.extracted_data
        closing = _float(data.get("closing_balance"))
        if closing is None:
            continue
        period_end = _parse_date(data.get("period_end")) or (
            run.completed_at.date() if run.completed_at else date.today()
        )
        if best is None or period_end > best[0]:
            best = (period_end, closing)

    if best:
        return best[1], True
    return None, has_bank
