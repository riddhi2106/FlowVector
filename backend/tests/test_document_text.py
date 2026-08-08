from app.services.document_text import _format_table, text_quality_score


def test_text_quality_score_empty():
    assert text_quality_score("") == 0.0


def test_text_quality_score_garbled_vs_clean():
    garbled = "0 01 Aug Office rent - ... @@@"
    clean = "01 Aug 2026 Office rent - Indiranagar  45,000.00  311,924.00"
    assert text_quality_score(clean) > text_quality_score(garbled)


def test_format_table_joins_columns():
    table = [
        ["Date", "Description", "Debit", "Credit", "Balance"],
        ["01 Aug", "Office rent", "45,000.00", "", "311,924.00"],
    ]
    formatted = _format_table(table)
    assert "Date | Description" in formatted
    assert "Office rent" in formatted
