"""Remove protected attributes before assessment (pipeline step 2, CP-9, PM-6).

Done in code, not by asking the LLM to ignore them. The caller logs the
returned list so the removal can be demonstrated (Circular 2025/02 C-4).
"""

from collections.abc import Mapping

PROTECTED_ATTRIBUTES = frozenset({"gender", "religion", "marital_status", "nationality"})


def strip_protected_attributes(record: Mapping[str, object]) -> tuple[dict[str, object], list[str]]:
    """Return a copy of `record` without protected fields, and the names removed.

    Keys are matched case-insensitively and with spaces or hyphens treated as
    underscores, so "Marital Status" or "marital-status" are caught too.
    """
    kept: dict[str, object] = {}
    removed: list[str] = []
    for key, value in record.items():
        normalised = key.strip().lower().replace(" ", "_").replace("-", "_")
        if normalised in PROTECTED_ATTRIBUTES:
            removed.append(normalised)
        else:
            kept[key] = value
    return kept, sorted(removed)
