import re

from app.models.extraction_schemas import DocumentType

TYPE_KEYWORDS: dict[DocumentType, list[str]] = {
    DocumentType.INVOICE: [
        "invoice",
        "bill to",
        "amount due",
        "subtotal",
        "tax",
        "invoice #",
        "invoice number",
        "remit to",
        "payment due",
    ],
    DocumentType.RESUME: [
        "resume",
        "curriculum vitae",
        "cv",
        "experience",
        "education",
        "skills",
        "employment history",
        "professional summary",
    ],
    DocumentType.CONTRACT: [
        "agreement",
        "contract",
        "party",
        "whereas",
        "terms and conditions",
        "effective date",
        "governing law",
        "hereby",
        "indemnif",
    ],
    DocumentType.RECEIPT: [
        "receipt",
        "thank you for your purchase",
        "transaction",
        "paid",
        "change due",
        "subtotal",
    ],
    DocumentType.BANK_STATEMENT: [
        "account statement",
        "opening balance",
        "closing balance",
        "statement period",
        "beginning balance",
        "ending balance",
    ],
}


def classify_document(text: str, hint: DocumentType | None = None) -> tuple[DocumentType, float]:
    if hint and hint != DocumentType.OTHER:
        return hint, 0.95

    normalized = re.sub(r"\s+", " ", text.lower())
    scores: dict[DocumentType, float] = {}

    for doc_type, keywords in TYPE_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in normalized)
        scores[doc_type] = hits / max(len(keywords), 1)

    best_type = max(scores, key=scores.get)
    best_score = scores[best_type]

    if best_score < 0.15:
        return DocumentType.OTHER, round(best_score, 2)

    confidence = min(0.99, 0.5 + best_score)
    return best_type, round(confidence, 2)
