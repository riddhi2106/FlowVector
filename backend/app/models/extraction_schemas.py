from datetime import date, datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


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


class InvoiceLineItem(BaseModel):
    description: str
    quantity: float | None = None
    unit_price: float | None = None
    amount: float


class InvoiceData(BaseModel):
    vendor_name: str | None = None
    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str = "USD"
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    bill_to: str | None = None
    line_items: list[InvoiceLineItem] = Field(default_factory=list)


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


class ContractData(BaseModel):
    title: str | None = None
    parties: list[ContractParty] = Field(default_factory=list)
    effective_date: date | None = None
    expiration_date: date | None = None
    governing_law: str | None = None
    payment_terms: str | None = None
    key_clauses: list[str] = Field(default_factory=list)


class ReceiptLineItem(BaseModel):
    description: str
    amount: float | None = None


class ReceiptData(BaseModel):
    merchant: str | None = None
    receipt_date: date | None = None
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    payment_method: str | None = None
    line_items: list[ReceiptLineItem] = Field(default_factory=list)


class BankTransaction(BaseModel):
    transaction_date: date | None = None
    description: str
    amount: float
    balance: float | None = None


class BankStatementData(BaseModel):
    account_name: str | None = None
    institution: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    opening_balance: float | None = None
    closing_balance: float | None = None
    transactions: list[BankTransaction] = Field(default_factory=list)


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
