from app.models.extraction_schemas import BankStatementData, BankTransaction, coerce_float


def test_sanitize_llm_payload_blank_strings():
    from app.models.extraction_schemas import sanitize_llm_payload

    assert sanitize_llm_payload({"amount": "", "debit": "1,000"}) == {
        "amount": None,
        "debit": "1,000",
    }


    assert coerce_float("") is None
    assert coerce_float("  ") is None


def test_coerce_float_indian_format():
    assert coerce_float("45,000.00") == 45000.0
    assert coerce_float("INR 356,924.00") == 356924.0


def test_bank_transaction_from_debit_column():
    txn = BankTransaction.model_validate(
        {
            "transaction_date": "2026-08-01",
            "description": "Office rent",
            "amount": "",
            "debit": "45,000.00",
            "credit": "",
            "balance": "311,924.00",
        }
    )
    assert txn.amount == -45000.0


def test_bank_statement_skips_invalid_rows():
    data = BankStatementData.model_validate(
        {
            "closing_balance": "250,425.99",
            "transactions": [
                {"description": "Office rent", "debit": "12,500.00"},
                {"description": "bad row", "amount": "", "debit": "", "credit": ""},
            ],
        }
    )
    assert len(data.transactions) == 1
    assert data.transactions[0].amount == -12500.0
