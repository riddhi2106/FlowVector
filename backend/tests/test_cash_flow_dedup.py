from datetime import date
from uuid import uuid4

from app.models.extraction_schemas import CashFlowEvent, DocumentType
from app.services.cash_flow_dedup import deduplicate_events


def _event(
    *,
    doc_type: DocumentType,
    event_date: date,
    amount: float,
    description: str,
) -> CashFlowEvent:
    return CashFlowEvent(
        event_date=event_date,
        amount=amount,
        description=description,
        category="test",
        document_type=doc_type,
        source_run_id=uuid4(),
    )


def test_matches_invoice_to_bank_line_by_amount_date_and_vendor():
    bank = _event(
        doc_type=DocumentType.BANK_STATEMENT,
        event_date=date(2024, 1, 15),
        amount=-568.85,
        description="Acme Cloud INV-1847",
    )
    invoice = _event(
        doc_type=DocumentType.INVOICE,
        event_date=date(2024, 1, 15),
        amount=-568.85,
        description="Acme Cloud #INV-1847",
    )

    deduped, summary = deduplicate_events([bank, invoice])

    assert summary.duplicates_removed == 1
    assert deduped[0].is_duplicate is False
    assert deduped[1].is_duplicate is True
    assert deduped[1].duplicate_matched_to == "Acme Cloud INV-1847"


def test_matches_receipt_to_bank_line():
    bank = _event(
        doc_type=DocumentType.BANK_STATEMENT,
        event_date=date(2024, 1, 22),
        amount=-137.95,
        description="Staples office supplies",
    )
    receipt = _event(
        doc_type=DocumentType.RECEIPT,
        event_date=date(2024, 1, 22),
        amount=-137.95,
        description="Staples Store #4421",
    )

    deduped, summary = deduplicate_events([bank, receipt])

    assert summary.duplicates_removed == 1
    assert deduped[1].is_duplicate is True


def test_keeps_unmatched_invoice_outside_bank_period():
    bank = _event(
        doc_type=DocumentType.BANK_STATEMENT,
        event_date=date(2024, 1, 15),
        amount=-568.85,
        description="Acme Cloud INV-1847",
    )
    future_invoice = _event(
        doc_type=DocumentType.INVOICE,
        event_date=date(2024, 2, 8),
        amount=-345.0,
        description="Gusto Payroll Services",
    )

    deduped, summary = deduplicate_events([bank, future_invoice])

    assert summary.duplicates_removed == 0
    assert summary.unmatched_documents == 1
    assert deduped[1].is_duplicate is False


def test_no_bank_statements_leaves_documents_unchanged():
    invoice = _event(
        doc_type=DocumentType.INVOICE,
        event_date=date(2024, 1, 15),
        amount=-568.85,
        description="Acme Cloud",
    )

    deduped, summary = deduplicate_events([invoice])

    assert summary.duplicates_removed == 0
    assert deduped[0].is_duplicate is False


def test_does_not_match_opposite_sign_amounts():
    bank = _event(
        doc_type=DocumentType.BANK_STATEMENT,
        event_date=date(2024, 1, 15),
        amount=568.85,
        description="Refund Acme Cloud",
    )
    invoice = _event(
        doc_type=DocumentType.INVOICE,
        event_date=date(2024, 1, 15),
        amount=-568.85,
        description="Acme Cloud",
    )

    deduped, summary = deduplicate_events([bank, invoice])

    assert summary.duplicates_removed == 0
    assert deduped[1].is_duplicate is False


def test_invoice_ref_match_against_bank():
    bank = _event(
        doc_type=DocumentType.BANK_STATEMENT,
        event_date=date(2024, 1, 18),
        amount=-568.85,
        description="NEFT ACME CLOUD INV-1847",
    )
    invoice = _event(
        doc_type=DocumentType.INVOICE,
        event_date=date(2024, 1, 15),
        amount=-568.85,
        description="Acme Cloud #INV-1847",
    )

    _, summary = deduplicate_events([bank, invoice])
    assert summary.duplicates_removed == 1


def test_duplicate_invoice_uploads_deduped():
    first = _event(
        doc_type=DocumentType.INVOICE,
        event_date=date(2024, 2, 1),
        amount=-1200,
        description="Vendor Co #INV-99",
    )
    second = _event(
        doc_type=DocumentType.INVOICE,
        event_date=date(2024, 2, 1),
        amount=-1200,
        description="Vendor Co #INV-99",
    )
    _, summary = deduplicate_events([first, second])
    assert summary.duplicates_removed == 1
