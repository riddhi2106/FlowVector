import re
from typing import Any

from app.services.llm_service import generate_json
from app.models.extraction_schemas import (
    BankStatementData,
    ContractData,
    DocumentType,
    InvoiceData,
    ReceiptData,
    ResumeData,
    coerce_float,
    sanitize_llm_payload,
)


async def _llm_extract(prompt: str) -> dict[str, Any] | None:
    raw = await generate_json(prompt)
    if not raw:
        return None
    return sanitize_llm_payload(raw)


def _regex_invoice_fields(text: str) -> dict[str, Any]:
    data: dict[str, Any] = {}
    patterns = {
        "invoice_number": [
            r"(?:invoice\s*(?:#|no\.?|number)[:\s]*)([A-Z0-9\-]+)",
            r"(?:inv[\s#:]*)([A-Z0-9\-]+)",
        ],
        "total": [
            r"(?:total\s*(?:due|amount)?)[:\s]*\$?\s*([\d,]+\.?\d*)",
            r"(?:amount\s*due)[:\s]*\$?\s*([\d,]+\.?\d*)",
        ],
        "subtotal": [r"(?:subtotal)[:\s]*\$?\s*([\d,]+\.?\d*)"],
        "tax": [r"(?:tax)[:\s]*\$?\s*([\d,]+\.?\d*)"],
    }
    for field, field_patterns in patterns.items():
        for pattern in field_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = match.group(1).replace(",", "")
                if field == "invoice_number":
                    data[field] = value
                else:
                    parsed = coerce_float(value)
                    if parsed is not None:
                        data[field] = parsed
                break
    return data


async def extract_invoice(text: str) -> tuple[InvoiceData, dict[str, float]]:
    regex_data = _regex_invoice_fields(text)
    prompt = f"""Extract invoice fields from the document text below.
Return JSON only with this structure:
{{
  "vendor_name": string or null,
  "invoice_number": string or null,
  "invoice_date": "YYYY-MM-DD" or null,
  "due_date": "YYYY-MM-DD" or null,
  "currency": "INR" or "USD" or other ISO 4217 code found in the document (never invent),
  "flow_direction": "payable" or "receivable",
  "subtotal": number or null,
  "tax": number or null,
  "total": number or null,
  "bill_to": string or null,
  "line_items": [{{"description": string, "quantity": number or null, "unit_price": number or null, "amount": number}}]
}}
flow_direction (critical — cash-flow sign depends on this):
- "payable" = vendor/supplier BILL the business must PAY (money OUT / outflow). Typical labels: Bill To = the business, Remit To / Pay To = vendor, Amount Due to vendor.
- "receivable" = sales invoice the business ISSUED to a customer (money IN / inflow). Typical: From/Seller = the business, Bill To = customer, "Please pay us".
When unsure, choose "payable" (most uploaded PDFs are bills the business pays).
Use only values present in the text. Do not invent numbers. Prefer currency symbols/codes in the document (₹/INR, $/USD, etc.).

Document text:
{text[:12000]}
"""
    llm_data = await _llm_extract(prompt) or {}
    merged = {**llm_data, **{k: v for k, v in regex_data.items() if v is not None}}
    merged["flow_direction"] = resolve_invoice_direction(text, merged)
    invoice = InvoiceData.model_validate(merged)
    confidence = {k: 0.85 if v is not None else 0.0 for k, v in invoice.model_dump().items()}
    return invoice, confidence


def _direction_score(text: str, data: dict[str, Any]) -> tuple[int, int]:
    """Return (payable_score, receivable_score) from document cues."""
    lower = text.lower()
    payable = 0
    receivable = 0

    payable_signals = (
        ("remit payment to", 3),
        ("remit to", 3),
        ("make payment to", 3),
        ("pay to the order", 3),
        ("supplier invoice", 3),
        ("vendor invoice", 3),
        ("amount payable", 2),
        ("please pay", 1),
        ("payment instructions", 1),
        ("wire to", 2),
        ("bank details for payment", 2),
    )
    receivable_signals = (
        ("payment due from", 3),
        ("amount receivable", 3),
        ("please remit payment to us", 3),
        ("kindly pay us", 3),
        ("invoice issued to", 3),
        ("bill to customer", 2),
        ("customer invoice", 3),
        ("sales invoice", 3),
        ("receivable", 2),
    )

    for phrase, weight in payable_signals:
        if phrase in lower:
            payable += weight
    for phrase, weight in receivable_signals:
        if phrase in lower:
            receivable += weight

    # "Amount due" alone is weak — common on both sides
    if "amount due" in lower and receivable == 0:
        payable += 1

    vendor = str(data.get("vendor_name") or "").lower()
    bill_to = str(data.get("bill_to") or "").lower()
    if vendor and bill_to and vendor != bill_to:
        # If bill_to looks like a person/company being billed and vendor is different,
        # still ambiguous; slight payable bias for vendor bills.
        payable += 1

    return payable, receivable


def resolve_invoice_direction(text: str, data: dict[str, Any]) -> str:
    """
    Decide payable vs receivable using heuristics first; LLM only as tie-breaker.
    Default: payable (outflow) — safer for SMB bill uploads.
    """
    payable, receivable = _direction_score(text, data)
    llm_dir = str(data.get("flow_direction") or "").strip().lower()

    if payable >= receivable + 2:
        return "payable"
    if receivable >= payable + 2:
        return "receivable"
    if llm_dir in ("payable", "receivable") and abs(payable - receivable) <= 1:
        return llm_dir
    if receivable > payable:
        return "receivable"
    return "payable"


def _infer_invoice_direction(text: str, data: dict[str, Any]) -> str:
    return resolve_invoice_direction(text, data)


async def extract_resume(text: str) -> tuple[ResumeData, dict[str, float]]:
    prompt = f"""Extract resume fields from the document text below.
Return JSON only with this structure:
{{
  "full_name": string or null,
  "email": string or null,
  "phone": string or null,
  "location": string or null,
  "summary": string or null,
  "skills": [string],
  "experience": [{{"company": string, "title": string, "start_date": string, "end_date": string, "description": string}}],
  "education": [{{"institution": string, "degree": string, "graduation_date": string}}]
}}
Use only values present in the text.

Document text:
{text[:12000]}
"""
    llm_data = await _llm_extract(prompt) or {}
    resume = ResumeData.model_validate(llm_data)
    confidence = {k: 0.8 if v else 0.0 for k, v in resume.model_dump().items()}
    return resume, confidence


async def extract_contract(text: str) -> tuple[ContractData, dict[str, float]]:
    prompt = f"""Extract contract fields from the document text below.
Return JSON only with this structure:
{{
  "title": string or null,
  "parties": [{{"name": string, "role": string}}],
  "effective_date": "YYYY-MM-DD" or null,
  "expiration_date": "YYYY-MM-DD" or null,
  "governing_law": string or null,
  "payment_terms": string or null,
  "key_clauses": [string]
}}
Use only values present in the text.

Document text:
{text[:12000]}
"""
    llm_data = await _llm_extract(prompt) or {}
    contract = ContractData.model_validate(llm_data)
    confidence = {k: 0.8 if v else 0.0 for k, v in contract.model_dump().items()}
    return contract, confidence


async def extract_receipt(text: str) -> tuple[ReceiptData, dict[str, float]]:
    prompt = f"""Extract receipt fields from the document text below.
Return JSON only with this structure:
{{
  "merchant": string or null,
  "receipt_date": "YYYY-MM-DD" or null,
  "subtotal": number or null,
  "tax": number or null,
  "total": number or null,
  "payment_method": string or null,
  "line_items": [{{"description": string, "amount": number or null}}]
}}
Use only values present in the text. Do not invent numbers.

Document text:
{text[:12000]}
"""
    llm_data = await _llm_extract(prompt) or {}
    receipt = ReceiptData.model_validate(llm_data)
    confidence = {k: 0.85 if v is not None else 0.0 for k, v in receipt.model_dump().items()}
    return receipt, confidence


async def extract_bank_statement(text: str) -> tuple[BankStatementData, dict[str, float]]:
    prompt = f"""Extract bank statement fields from the document text below.
Return JSON only with this structure:
{{
  "account_name": string or null,
  "institution": string or null,
  "currency": "INR" or "USD" or other ISO 4217 code found in the document,
  "period_start": "YYYY-MM-DD" or null,
  "period_end": "YYYY-MM-DD" or null,
  "opening_balance": number or null,
  "closing_balance": number or null,
  "transactions": [
    {{"transaction_date": "YYYY-MM-DD", "description": string, "amount": null, "debit": number or null, "credit": number or null, "balance": number or null}}
  ]
}}
CRITICAL signing rules for cash flow:
- Prefer Debit and Credit columns when present. Put values in debit OR credit (not both), leave amount null.
- Debit = money OUT (withdrawal) — later treated as negative / outflow
- Credit = money IN (deposit) — later treated as positive / inflow
- Never put a debit amount in the credit field or vice versa.
- If only a single signed amount column exists, set amount (positive=in, negative=out) and leave debit/credit null.
Use null for missing numeric fields — never use empty strings.
Amounts may use commas (e.g. 45,000.00) or INR prefix. Tables may use | or tab-separated columns.
Use only values present in the text. Do not invent numbers.

Document text:
{text[:12000]}
"""
    llm_data = await _llm_extract(prompt) or {}
    try:
        statement = BankStatementData.model_validate(llm_data)
    except Exception as exc:
        raise ValueError(f"Bank statement parsing failed: {exc}") from exc
    confidence = {k: 0.8 if v else 0.0 for k, v in statement.model_dump().items()}
    return statement, confidence


async def extract_by_type(
    doc_type: DocumentType, text: str
) -> tuple[dict[str, Any], dict[str, float]]:
    if doc_type == DocumentType.INVOICE:
        data, confidence = await extract_invoice(text)
    elif doc_type == DocumentType.RESUME:
        data, confidence = await extract_resume(text)
    elif doc_type == DocumentType.CONTRACT:
        data, confidence = await extract_contract(text)
    elif doc_type == DocumentType.RECEIPT:
        data, confidence = await extract_receipt(text)
    elif doc_type == DocumentType.BANK_STATEMENT:
        data, confidence = await extract_bank_statement(text)
    else:
        return {"raw_text_preview": text[:2000], "note": f"No specialized extractor for {doc_type.value}"}, {}

    return data.model_dump(mode="json"), confidence
