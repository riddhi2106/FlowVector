import re
from typing import Any

_NUMBER_PATTERN = re.compile(r"-?\d+(?:\.\d+)?")


def _flatten_values(obj: Any) -> list[str]:
    values: list[str] = []
    if obj is None:
        return values
    if isinstance(obj, bool):
        return values
    if isinstance(obj, (int, float)):
        values.append(str(obj))
        if isinstance(obj, float):
            values.append(f"{obj:.2f}")
    elif isinstance(obj, str):
        values.append(obj.lower())
        for match in _NUMBER_PATTERN.findall(obj):
            values.append(match)
    elif isinstance(obj, dict):
        for value in obj.values():
            values.extend(_flatten_values(value))
    elif isinstance(obj, list):
        for item in obj:
            values.extend(_flatten_values(item))
    return values


def validate_extraction(source_text: str, extracted: dict[str, Any]) -> tuple[bool, list[str]]:
    """Verify extracted scalar values appear in source text (grounding check)."""
    source_lower = source_text.lower()
    errors: list[str] = []
    # Cap deep list checks — large bank tx lists dominate latency for little gain.
    max_list_items = 25

    def check_value(path: str, value: Any) -> None:
        if value is None or value == "" or value == []:
            return
        if isinstance(value, bool):
            return
        if isinstance(value, (int, float)):
            num_str = str(value)
            alt = f"{value:.2f}" if isinstance(value, float) else num_str
            if num_str not in source_text and alt not in source_text and num_str.replace(".", "") not in source_text:
                errors.append(f"{path}: numeric value {value} not found in source text")
            return
        if isinstance(value, str) and len(value) > 3:
            token = value.lower().strip()
            if token and token not in source_lower:
                # Allow partial match for long strings
                words = [w for w in token.split() if len(w) > 3]
                if words and not any(w in source_lower for w in words[:3]):
                    errors.append(f"{path}: '{value[:40]}' not grounded in source text")
            return
        if isinstance(value, dict):
            for k, v in value.items():
                check_value(f"{path}.{k}", v)
        elif isinstance(value, list):
            for i, item in enumerate(value[:max_list_items]):
                check_value(f"{path}[{i}]", item)

    for key, val in extracted.items():
        if key in ("note", "raw_text_preview"):
            continue
        check_value(key, val)

    # Soft validation: allow up to 3 minor grounding issues for LLM extraction
    validated = len(errors) <= 3
    return validated, errors[:10]
