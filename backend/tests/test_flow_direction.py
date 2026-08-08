from datetime import date

from app.extractors.document_extractors import resolve_invoice_direction
from app.models.extraction_schemas import BankStatementData, BankTransaction
from app.services.cash_flow_normalizer import _signed_bank_amount


def test_debit_is_outflow_credit_is_inflow():
    assert _signed_bank_amount({"debit": "45,000", "credit": ""}) == -45000
    assert _signed_bank_amount({"debit": None, "credit": "10,000"}) == 10000
    assert _signed_bank_amount({"amount": -500, "debit": None, "credit": None}) == -500


def test_bank_transaction_prefers_debit_over_amount():
    txn = BankTransaction.model_validate(
        {
            "description": "Office rent",
            "amount": 45000,  # wrong sign from LLM
            "debit": "45000",
            "credit": "",
        }
    )
    assert txn.amount == -45000


def test_bank_statement_flips_signs_to_match_balances():
    data = BankStatementData.model_validate(
        {
            "opening_balance": 100000,
            "closing_balance": 80000,  # net -20000
            "transactions": [
                {"description": "Rent", "amount": 20000},  # wrongly positive
            ],
        }
    )
    assert data.transactions[0].amount == -20000


def test_vendor_bill_defaults_payable():
    text = "Invoice Remit to Acme Cloud. Amount due. Pay to the order of Acme."
    assert resolve_invoice_direction(text, {"vendor_name": "Acme", "flow_direction": "receivable"}) == "payable"


def test_sales_invoice_is_receivable():
    text = "Sales invoice issued to customer. Amount receivable. Please remit payment to us."
    assert resolve_invoice_direction(text, {"flow_direction": "payable"}) == "receivable"
