import copy
import re
from dataclasses import dataclass

from app.core.config import settings

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
ACCOUNT_PATTERN = re.compile(r"\b(?:\d[ -]?){8,}\d\b")
CARD_PATTERN = re.compile(r"\b(?:\d[ -]?){13,19}\b")

SENSITIVE_STRING_FIELDS = {"description", "merchant", "name", "merchant_name"}


@dataclass
class RedactionResult:
    text: str
    key: str | None = None
    provider: str = "none"


def _local_redact(text: str) -> str:
    redacted = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", text)
    redacted = SSN_PATTERN.sub("[REDACTED_SSN]", redacted)
    redacted = CARD_PATTERN.sub("[REDACTED_ACCOUNT]", redacted)
    redacted = ACCOUNT_PATTERN.sub("[REDACTED_ACCOUNT]", redacted)
    return redacted


def redact_text(text: str) -> RedactionResult:
    if not text:
        return RedactionResult(text=text, provider="none")

    if settings.enkrypt_api_key:
        try:
            from enkryptai_sdk import GuardrailsClient

            client = GuardrailsClient(
                api_key=settings.enkrypt_api_key,
                base_url=settings.enkrypt_base_url,
            )
            response = client.pii(text=text, mode="request")
            return RedactionResult(
                text=response.text,
                key=getattr(response, "key", None),
                provider="enkrypt",
            )
        except Exception:
            pass

    return RedactionResult(text=_local_redact(text), provider="local")


def unredact_text(text: str, key: str | None, provider: str) -> str:
    if provider != "enkrypt" or not key or not settings.enkrypt_api_key:
        return text

    try:
        from enkryptai_sdk import GuardrailsClient

        client = GuardrailsClient(
            api_key=settings.enkrypt_api_key,
            base_url=settings.enkrypt_base_url,
        )
        response = client.pii(text=text, mode="response", key=key)
        return response.text
    except Exception:
        return text


def redact_analysis_for_llm(analysis: dict) -> tuple[dict, dict | None]:
    """Redact PII in string fields before sending analysis to the LLM."""
    redacted = copy.deepcopy(analysis)
    session: dict | None = None

    def walk(obj: object) -> None:
        nonlocal session
        if isinstance(obj, dict):
            for key, value in obj.items():
                if isinstance(value, str) and key in SENSITIVE_STRING_FIELDS:
                    result = redact_text(value)
                    obj[key] = result.text
                    if result.key:
                        session = {"key": result.key, "provider": result.provider}
                else:
                    walk(value)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    walk(redacted)
    return redacted, session
