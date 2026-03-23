from __future__ import annotations
from typing import Any

def deep_equal(a: Any, b: Any) -> bool:
    # exact match for JSON-like structures
    if type(a) != type(b):
        return False
    if isinstance(a, dict):
        if a.keys() != b.keys():
            return False
        return all(deep_equal(a[k], b[k]) for k in a.keys())
    if isinstance(a, list):
        if len(a) != len(b):
            return False
        return all(deep_equal(x, y) for x, y in zip(a, b))
    return a == b


def exception_matches(error_text: str, expected: dict[str, Any]) -> bool:
    """
    error_text example: "TypeError: Invalid type for x: expected int, got bool"
    expected: {"type": "TypeError", "message_contains": "..."}
    """
    exp_type = expected.get("type")
    msg_contains = expected.get("message_contains")

    if exp_type:
        if not error_text.startswith(f"{exp_type}:"):
            return False

    if msg_contains:
        if msg_contains not in error_text:
            return False

    return True