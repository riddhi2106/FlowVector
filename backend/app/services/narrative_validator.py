import re

# Skip list ordinals and bare small integers commonly used as bullet numbers.
_ORDINAL_PATTERN = re.compile(r"(?:^|\n)\s*\d+[.)]\s")
_NUMBER_PATTERN = re.compile(r"-?\d+(?:\.\d+)?")


def _add_number_variants(value: float, allowed: set[float]) -> None:
    allowed.add(value)
    allowed.add(abs(value))
    for decimals in (0, 1, 2):
        allowed.add(round(value, decimals))
        allowed.add(round(abs(value), decimals))


def collect_allowed_numbers(obj: object, allowed: set[float] | None = None) -> set[float]:
    """Recursively collect numeric values from analysis output with rounding variants."""
    if allowed is None:
        allowed = set()

    if isinstance(obj, bool):
        return allowed
    if isinstance(obj, (int, float)):
        _add_number_variants(float(obj), allowed)
    elif isinstance(obj, str):
        for match in _NUMBER_PATTERN.findall(obj):
            _add_number_variants(float(match), allowed)
    elif isinstance(obj, dict):
        for value in obj.values():
            collect_allowed_numbers(value, allowed)
    elif isinstance(obj, list):
        for item in obj:
            collect_allowed_numbers(item, allowed)

    return allowed


def _narrative_numbers(narrative: str) -> list[float]:
    numbers: list[float] = []
    for match in _NUMBER_PATTERN.findall(narrative):
        start = narrative.find(match)
        prefix = narrative[max(0, start - 4) : start + len(match) + 1]
        if _ORDINAL_PATTERN.search(prefix):
            continue
        numbers.append(float(match))
    return numbers


def _matches_allowed(value: float, allowed: set[float]) -> bool:
    if value == 0:
        return True
    for candidate in allowed:
        if candidate == 0:
            continue
        tolerance = max(1.0, abs(candidate) * 0.02)
        if abs(value - candidate) <= tolerance:
            return True
        if abs(abs(value) - abs(candidate)) <= tolerance:
            return True
    return False


def validate_narrative(narrative: str, analysis: dict) -> tuple[bool, list[str]]:
    """Factual Validator (FR-4.2): narrative numbers must trace to analysis data."""
    allowed = collect_allowed_numbers(analysis)
    errors: list[str] = []

    for number in _narrative_numbers(narrative):
        if not _matches_allowed(number, allowed):
            errors.append(f"Unverified number in narrative: {number}")

    return len(errors) == 0, errors
