from datetime import date, datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d %b %Y",
    "%d %B %Y",
    "%d-%b-%Y",
    "%d-%B-%Y",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%m/%d/%Y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%Y/%m/%d",
    "%d.%m.%Y",
)


def coerce_float(value: Any) -> float | None:
    """Parse LLM/OCR numeric strings; empty or junk → None."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = (
            value.replace(",", "")
            .replace("₹", "")
            .replace("INR", "")
            .replace("$", "")
            .strip()
        )
        if not text or text in ("-", "—", "–", "N/A", "n/a", "null", "None"):
            return None
        try:
            return float(text)
        except ValueError:
            return None
    return None


def coerce_date(value: Any) -> date | None:
    """Parse LLM date strings like '06 Jul 2026' or ISO dates; empty/junk → None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or text.lower() in ("null", "none", "n/a", "-"):
        return None
    # Prefer ISO first
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        pass
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def sanitize_llm_payload(obj: Any) -> Any:
    """Normalize LLM JSON: blank strings → None (avoids float('') validation errors)."""
    if isinstance(obj, dict):
        return {key: sanitize_llm_payload(value) for key, value in obj.items()}
    if isinstance(obj, list):
        return [sanitize_llm_payload(item) for item in obj]
    if isinstance(obj, str):
        stripped = obj.strip()
        if not stripped or stripped.lower() in ("null", "none", "n/a", "-"):
            return None
    return obj


class ExtractionModel(BaseModel):
    """Base for LLM-parsed document schemas — sanitizes blank strings before validation."""

    @model_validator(mode="before")
    @classmethod
    def _sanitize_llm_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            return sanitize_llm_payload(data)
        return data


class DocumentType(str, Enum):
    INVOICE = "invoice"
    RESUME = "resume"
    CONTRACT = "contract"
    RECEIPT = "receipt"
    BANK_STATEMENT = "bank_statement"
    OTHER = "other"


class ExtractionRunStatus(str, Enum):
    CREATED = "CREATED"
    EXTRACTING_TEXT = "EXTRACTING_TEXT"
    CLASSIFYING = "CLASSIFYING"
    EXTRACTING = "EXTRACTING"
    VALIDATING = "VALIDATING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class InvoiceLineItem(ExtractionModel):
    description: str = ""
    quantity: float | None = None
    unit_price: float | None = None
    amount: float | None = None

    @field_validator("quantity", "unit_price", "amount", mode="before")
    @classmethod
    def _coerce_numeric(cls, value: Any) -> float | None:
        return coerce_float(value)


class InvoiceData(ExtractionModel):
    vendor_name: str | None = None
    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str | None = None
    flow_direction: str | None = None  # payable | receivable — inferred from document
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    bill_to: str | None = None
    line_items: list[InvoiceLineItem] = Field(default_factory=list)

    @field_validator("invoice_date", "due_date", mode="before")
    @classmethod
    def _coerce_dates(cls, value: Any) -> date | None:
        return coerce_date(value)

    @field_validator("subtotal", "tax", "total", mode="before")
    @classmethod
    def _coerce_numeric(cls, value: Any) -> float | None:
        return coerce_float(value)

    @field_validator("currency", mode="before")
    @classmethod
    def _normalize_currency(cls, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip().upper()
        if not text or text in ("NULL", "NONE", "N/A", "-"):
            return None
        aliases = {"RS": "INR", "₹": "INR", "RUPEES": "INR", "DOLLAR": "USD", "DOLLARS": "USD"}
        text = aliases.get(text, text)
        if len(text) == 3 and text.isalpha():
            return text
        return None

    @field_validator("flow_direction", mode="before")
    @classmethod
    def _normalize_direction(cls, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip().lower()
        if text in ("payable", "receivable"):
            return text
        return None

    @field_validator("line_items", mode="before")
    @classmethod
    def _filter_line_items(cls, value: Any) -> list[Any]:
        if not isinstance(value, list):
            return []
        kept: list[Any] = []
        for item in value:
            if not isinstance(item, dict):
                continue
            try:
                kept.append(InvoiceLineItem.model_validate(item).model_dump(mode="json"))
            except Exception:
                continue
        return kept


class ResumeExperience(BaseModel):
    company: str | None = None
    title: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    description: str | None = None


class ResumeEducation(BaseModel):
    institution: str | None = None
    degree: str | None = None
    graduation_date: str | None = None


class ResumeData(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience: list[ResumeExperience] = Field(default_factory=list)
    education: list[ResumeEducation] = Field(default_factory=list)


class ContractParty(BaseModel):
    name: str
    role: str | None = None


class ContractData(ExtractionModel):
    title: str | None = None
    parties: list[ContractParty] = Field(default_factory=list)
    effective_date: date | None = None
    expiration_date: date | None = None
    governing_law: str | None = None
    payment_terms: str | None = None
    key_clauses: list[str] = Field(default_factory=list)

    @field_validator("effective_date", "expiration_date", mode="before")
    @classmethod
    def _coerce_dates(cls, value: Any) -> date | None:
        return coerce_date(value)


class ReceiptLineItem(ExtractionModel):
    description: str = ""
    amount: float | None = None

    @field_validator("amount", mode="before")
    @classmethod
    def _coerce_amount(cls, value: Any) -> float | None:
        return coerce_float(value)


class ReceiptData(ExtractionModel):
    merchant: str | None = None
    receipt_date: date | None = None
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    payment_method: str | None = None
    line_items: list[ReceiptLineItem] = Field(default_factory=list)

    @field_validator("receipt_date", mode="before")
    @classmethod
    def _coerce_dates(cls, value: Any) -> date | None:
        return coerce_date(value)

    @field_validator("subtotal", "tax", "total", mode="before")
    @classmethod
    def _coerce_numeric(cls, value: Any) -> float | None:
        return coerce_float(value)


class BankTransaction(ExtractionModel):
    transaction_date: date | None = None
    description: str = ""
    amount: float | None = None
    debit: float | None = None
    credit: float | None = None
    balance: float | None = None

    @field_validator("transaction_date", mode="before")
    @classmethod
    def _coerce_dates(cls, value: Any) -> date | None:
        return coerce_date(value)

    @field_validator("amount", "debit", "credit", "balance", mode="before")
    @classmethod
    def _coerce_numeric(cls, value: Any) -> float | None:
        return coerce_float(value)

    @model_validator(mode="after")
    def _resolve_amount(self) -> "BankTransaction":
        debit = abs(self.debit) if self.debit is not None else None
        credit = abs(self.credit) if self.credit is not None else None

        # Debit/Credit columns are authoritative for Indian and most bank statements.
        if debit and credit:
            # Prefer the non-zero column; if both set, take the larger as the movement.
            if debit >= credit:
                amount = -debit
            else:
                amount = credit
        elif debit:
            amount = -debit
        elif credit:
            amount = credit
        elif self.amount is not None:
            amount = self.amount
        else:
            raise ValueError("transaction amount is required")

        self.amount = amount
        if not self.description:
            self.description = "Bank transaction"
        return self


class BankStatementData(ExtractionModel):
    account_name: str | None = None
    institution: str | None = None
    currency: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    opening_balance: float | None = None
    closing_balance: float | None = None
    transactions: list[BankTransaction] = Field(default_factory=list)

    @field_validator("period_start", "period_end", mode="before")
    @classmethod
    def _coerce_dates(cls, value: Any) -> date | None:
        return coerce_date(value)

    @field_validator("opening_balance", "closing_balance", mode="before")
    @classmethod
    def _coerce_balance(cls, value: Any) -> float | None:
        return coerce_float(value)

    @field_validator("currency", mode="before")
    @classmethod
    def _normalize_currency(cls, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip().upper()
        if not text or text in ("NULL", "NONE", "N/A", "-"):
            return None
        aliases = {"RS": "INR", "₹": "INR", "RUPEES": "INR", "DOLLAR": "USD", "DOLLARS": "USD"}
        text = aliases.get(text, text)
        if len(text) == 3 and text.isalpha():
            return text
        return None

    @model_validator(mode="after")
    def _correct_transaction_signs(self) -> "BankStatementData":
        """If opening/closing balances exist, flip all txns when that better explains the change."""
        if (
            self.opening_balance is None
            or self.closing_balance is None
            or not self.transactions
        ):
            return self

        expected_net = self.closing_balance - self.opening_balance
        actual_net = sum(t.amount or 0 for t in self.transactions)
        flipped_net = -actual_net

        # Prefer the orientation that matches the balance change.
        if abs(flipped_net - expected_net) + 1 < abs(actual_net - expected_net):
            for txn in self.transactions:
                if txn.amount is not None:
                    txn.amount = -txn.amount
        return self

    @field_validator("transactions", mode="before")
    @classmethod
    def _coerce_transactions(cls, value: Any) -> list[Any]:
        if not value:
            return []
        if not isinstance(value, list):
            return []
        kept: list[Any] = []
        for item in value:
            if not isinstance(item, dict):
                continue
            try:
                kept.append(BankTransaction.model_validate(item).model_dump(mode="json"))
            except Exception:
                continue
        return kept


class CashFlowEvent(BaseModel):
    event_date: date
    amount: float
    description: str
    category: str
    document_type: DocumentType
    source_run_id: UUID
    source_filename: str | None = None
    is_duplicate: bool = False
    duplicate_matched_to: str | None = None


class CashFlowAnalysisResponse(BaseModel):
    project_id: UUID
    currency: str = "USD"
    metrics: dict[str, Any]
    inflows: list[CashFlowEvent]
    outflows: list[CashFlowEvent]
    forecast: dict[str, Any]
    monthly_forecast: dict[str, Any] = Field(default_factory=dict)
    data_quality: dict[str, Any] = Field(default_factory=dict)
    insights: list[dict[str, str]] = Field(default_factory=list)
    deduplication: dict[str, int] = Field(default_factory=dict)
    anomalies: list[dict[str, Any]]
    recurring_expenses: list[dict[str, Any]]
    actions: list[dict[str, Any]] = Field(default_factory=list)
    documents_processed: int
    events_collected: int
    by_document_type: dict[str, int] = Field(default_factory=dict)
    narrative: str | None = None


class DocumentUploadResponse(BaseModel):
    document_id: UUID
    extraction_run_id: UUID | None = None
    filename: str
    mime_type: str
    page_count: int | None
    message: str
    status: ExtractionRunStatus = ExtractionRunStatus.CREATED


class ExtractionRunResponse(BaseModel):
    run_id: UUID
    document_id: UUID
    status: ExtractionRunStatus
    document_type: DocumentType | None = None
    message: str


class ExtractionRunSummary(BaseModel):
    run_id: UUID
    document_id: UUID
    filename: str | None = None
    status: ExtractionRunStatus
    document_type: DocumentType | None = None
    detected_type: DocumentType | None = None
    type_confidence: float | None = None
    extraction_validated: bool | None = None
    started_at: datetime
    completed_at: datetime | None = None


class ExtractionRunListResponse(BaseModel):
    runs: list[ExtractionRunSummary]


class ExtractionRunDetail(BaseModel):
    run_id: UUID
    document_id: UUID
    filename: str | None = None
    mime_type: str | None = None
    status: ExtractionRunStatus
    document_type: DocumentType | None = None
    detected_type: DocumentType | None = None
    type_confidence: float | None = None
    schema_version: str
    extracted_data: dict[str, Any] | None = None
    field_confidence: dict[str, float] | None = None
    validation_errors: list[str] | None = None
    extraction_validated: bool | None = None
    error_message: str | None = None
    extracted_text_preview: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class ExtractionDashboardSummary(BaseModel):
    project_id: UUID | None = None
    total_documents: int = 0
    total_extractions: int = 0
    completed_count: int = 0
    failed_count: int = 0
    by_type: dict[str, int] = Field(default_factory=dict)
    recent_runs: list[ExtractionRunSummary] = Field(default_factory=list)


class PlaidLinkTokenResponse(BaseModel):
    link_token: str


class PlaidExchangeRequest(BaseModel):
    project_id: UUID
    public_token: str
    account_name: str = "Business Checking"


class PlaidExchangeResponse(BaseModel):
    item_id: str
    message: str


class PlaidSyncRequest(BaseModel):
    project_id: UUID
    account_name: str | None = None


class PlaidSyncResult(BaseModel):
    project_id: UUID
    transaction_count: int
    message: str
    extraction_run_id: UUID


class PlaidStatusResponse(BaseModel):
    project_id: UUID
    connected: bool
    configured: bool = True
    sandbox_available: bool = False
    account_name: str | None = None
    item_id: str | None = None
    last_synced_at: datetime | None = None
    transaction_count: int | None = None
