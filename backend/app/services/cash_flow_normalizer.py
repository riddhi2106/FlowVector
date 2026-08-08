from datetime import date
from typing import Any
from uuid import UUID

from app.models.extraction_schemas import (
    CashFlowEvent,
    DocumentType,
    ExtractionRunStatus,
    coerce_date,
    coerce_float,
)
from app.services.extraction_local_store import LocalExtractionRun
from app.services.extraction_store import get_document


def _parse_date(value: Any) -> date | None:
    return coerce_date(value)


def _float(value: Any) -> float | None:
    return coerce_float(value)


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


def _bank_statement_events(run: LocalExtractionRun, data: dict[str, Any]) -> list[CashFlowEvent]:
    """Bank lines: debit → outflow (negative), credit → inflow (positive)."""
    events: list[CashFlowEvent] = []
    for txn in data.get("transactions") or []:
        amount = _signed_bank_amount(txn)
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


def _signed_bank_amount(txn: dict[str, Any]) -> float | None:
    """Prefer debit/credit columns so LLM sign mistakes on `amount` don't flip inflows/outflows."""
    debit = _float(txn.get("debit"))
    credit = _float(txn.get("credit"))
    amount = _float(txn.get("amount"))

    if debit is not None and debit != 0 and (credit is None or credit == 0):
        return -abs(debit)
    if credit is not None and credit != 0 and (debit is None or debit == 0):
        return abs(credit)
    if debit is not None and credit is not None and debit != 0 and credit != 0:
        return -abs(debit) if abs(debit) >= abs(credit) else abs(credit)
    return amount


def _resolve_invoice_direction(data: dict[str, Any]) -> str:
    """Prefer extracted flow_direction (already heuristic-resolved at extract time)."""
    direction = data.get("flow_direction")
    if direction in ("payable", "receivable"):
        return direction
    meta = data.get("_meta") or {}
    meta_dir = meta.get("flow_direction")
    if meta_dir in ("payable", "receivable"):
        return meta_dir
    return "payable"


def _invoice_events(run: LocalExtractionRun, data: dict[str, Any]) -> list[CashFlowEvent]:
    total = _float(data.get("total"))
    if total is None:
        return []

    direction = _resolve_invoice_direction(data)
    # payable = business pays (outflow / negative); receivable = customer pays us (inflow / positive)
    signed = abs(total) if direction == "receivable" else -abs(total)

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
    """Receipts are purchases the business paid for → always outflow."""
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
            "is_duplicate": e.is_duplicate,
            "duplicate_matched_to": e.duplicate_matched_to,
        }
        for e in events
    ]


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


def resolve_display_currency(runs: list[LocalExtractionRun], project_currency: str = "USD") -> str:
    """Prefer currency from bank statements, then invoices; else project default. No FX conversion."""
    bank_currency: str | None = None
    invoice_currency: str | None = None

    for run in runs:
        if run.status != ExtractionRunStatus.COMPLETED or not run.extracted_data:
            continue
        data = run.extracted_data
        raw = data.get("currency")
        if not raw:
            continue
        code = str(raw).strip().upper()
        if len(code) != 3 or not code.isalpha():
            continue
        doc_type = run.document_type or run.detected_type
        if doc_type == DocumentType.BANK_STATEMENT and not bank_currency:
            bank_currency = code
        elif doc_type == DocumentType.INVOICE and not invoice_currency:
            invoice_currency = code

    return bank_currency or invoice_currency or (project_currency or "USD").upper()
