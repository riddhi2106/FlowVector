from typing import Any


def sanitize_text(value: str | None) -> str | None:
    """PostgreSQL TEXT columns cannot store null bytes (\\u0000)."""
    if value is None:
        return None
    return value.replace("\x00", "")


def sanitize_for_postgres(value: Any) -> Any:
    """Recursively strip null bytes from strings in nested structures."""
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, dict):
        return {k: sanitize_for_postgres(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_for_postgres(item) for item in value]
    return value
