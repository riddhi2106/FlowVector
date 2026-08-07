"""Match invoice/receipt events to bank statement lines to avoid double-counting."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.extraction_schemas import CashFlowEvent, DocumentType

AMOUNT_TOLERANCE = 0.02
DATE_WINDOW_DAYS = 21
EXACT_DATE_WINDOW_DAYS = 3

BANK_TYPE = DocumentType.BANK_STATEMENT
DOCUMENT_TYPES = frozenset({DocumentType.INVOICE, DocumentType.RECEIPT})


@dataclass
class DeduplicationSummary:
    bank_events: int
    document_events: int
    other_events: int
    duplicates_removed: int
    unmatched_documents: int

    def as_dict(self) -> dict:
        return {
            "bank_events": self.bank_events,
            "document_events": self.document_events,
            "other_events": self.other_events,
            "duplicates_removed": self.duplicates_removed,
            "unmatched_documents": self.unmatched_documents,
        }


def _amounts_match(a: float, b: float) -> bool:
    if (a > 0) != (b > 0):
        return False
    return abs(abs(a) - abs(b)) <= max(AMOUNT_TOLERANCE, abs(a) * 0.001)


def _dates_within(d1, d2, days: int = DATE_WINDOW_DAYS) -> bool:
    return abs((d1 - d2).days) <= days


def _significant_tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) >= 3}


def _description_overlap(doc_description: str, bank_description: str) -> bool:
    doc_tokens = _significant_tokens(doc_description)
    if not doc_tokens:
        return False
    bank_text = bank_description.lower()
    return any(token in bank_text for token in doc_tokens)


def _match_score(doc: CashFlowEvent, bank: CashFlowEvent) -> int:
    if not _amounts_match(doc.amount, bank.amount):
        return 0
    if not _dates_within(doc.event_date, bank.event_date):
        return 0

    score = 0
    if _description_overlap(doc.description, bank.description):
        score += 100
    day_gap = abs((doc.event_date - bank.event_date).days)
    if day_gap <= EXACT_DATE_WINDOW_DAYS:
        score += 50
    elif day_gap <= 7:
        score += 20
    return score


def _find_bank_match(
    doc_event: CashFlowEvent,
    bank_events: list[CashFlowEvent],
    used_bank: set[int],
) -> CashFlowEvent | None:
    candidates: list[tuple[int, int, CashFlowEvent]] = []

    for i, bank in enumerate(bank_events):
        if i in used_bank:
            continue
        score = _match_score(doc_event, bank)
        if score > 0:
            candidates.append((score, i, bank))

    if not candidates:
        for i, bank in enumerate(bank_events):
            if i in used_bank:
                continue
            if not _amounts_match(doc_event.amount, bank.amount):
                continue
            if abs((doc_event.event_date - bank.event_date).days) <= EXACT_DATE_WINDOW_DAYS:
                candidates.append((40, i, bank))

    if not candidates:
        return None

    _, idx, bank = max(candidates, key=lambda item: item[0])
    used_bank.add(idx)
    return bank


def deduplicate_events(events: list[CashFlowEvent]) -> tuple[list[CashFlowEvent], DeduplicationSummary]:
    """Mark invoice/receipt events that already appear on bank statements."""
    bank_events = [e for e in events if e.document_type == BANK_TYPE]
    doc_events = [e for e in events if e.document_type in DOCUMENT_TYPES]
    other_events = [e for e in events if e.document_type not in DOCUMENT_TYPES | {BANK_TYPE}]

    if not bank_events:
        return events, DeduplicationSummary(
            bank_events=0,
            document_events=len(doc_events),
            other_events=len(other_events),
            duplicates_removed=0,
            unmatched_documents=len(doc_events),
        )

    used_bank: set[int] = set()
    duplicates_removed = 0
    deduped: list[CashFlowEvent] = []

    for event in events:
        if event.document_type == BANK_TYPE:
            deduped.append(event.model_copy(update={"is_duplicate": False, "duplicate_matched_to": None}))
            continue

        if event.document_type not in DOCUMENT_TYPES:
            deduped.append(event.model_copy(update={"is_duplicate": False, "duplicate_matched_to": None}))
            continue

        match = _find_bank_match(event, bank_events, used_bank)
        if match:
            duplicates_removed += 1
            deduped.append(
                event.model_copy(
                    update={
                        "is_duplicate": True,
                        "duplicate_matched_to": match.description,
                    }
                )
            )
        else:
            deduped.append(event.model_copy(update={"is_duplicate": False, "duplicate_matched_to": None}))

    unmatched_documents = len(doc_events) - duplicates_removed
    return deduped, DeduplicationSummary(
        bank_events=len(bank_events),
        document_events=len(doc_events),
        other_events=len(other_events),
        duplicates_removed=duplicates_removed,
        unmatched_documents=unmatched_documents,
    )
