from datetime import date

from app.models.extraction_schemas import InvoiceData, coerce_date


def test_coerce_date_day_month_year():
    assert coerce_date("06 Jul 2026") == date(2026, 7, 6)
    assert coerce_date("20 Jul 2026") == date(2026, 7, 20)


def test_coerce_date_iso():
    assert coerce_date("2026-07-06") == date(2026, 7, 6)


def test_invoice_accepts_natural_language_dates():
    invoice = InvoiceData.model_validate(
        {
            "vendor_name": "Acme",
            "invoice_date": "06 Jul 2026",
            "due_date": "20 Jul 2026",
            "total": "1,250.00",
        }
    )
    assert invoice.invoice_date == date(2026, 7, 6)
    assert invoice.due_date == date(2026, 7, 20)
    assert invoice.total == 1250.0
