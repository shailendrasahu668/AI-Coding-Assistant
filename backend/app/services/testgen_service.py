from __future__ import annotations

import json
import uuid
from typing import Any

from ..llm.prompts import TESTGEN_SYSTEM_PROMPT
from ..llm.service import get_llm_provider
from ..models import FunctionNode, TestCase, TesterNode, TesterNodeStatus


def generate_tests_for_node(function_node: FunctionNode, tester_node: TesterNode) -> TesterNode:
    if not function_node.normalized_spec:
        raise ValueError("Function node normalized_spec missing")

    provider = get_llm_provider()

    # Single source of truth: normalized_spec
    payload: dict[str, Any] = {"normalized_spec": function_node.normalized_spec}

    # Optional: include generated code to prevent impossible expectations (local LLMs drift less)
    if getattr(function_node, "generated_code", None):
        payload["generated_code"] = function_node.generated_code

    result = provider.generate_json(
        system_prompt=TESTGEN_SYSTEM_PROMPT,
        user_prompt=json.dumps(payload, indent=2),
    )

    raw_cases = result.get("test_cases")
    if not isinstance(raw_cases, list):
        raise ValueError("LLM test output must include a list field 'test_cases'")

    parsed_cases: list[TestCase] = []
    errors: list[str] = []

    for i, c in enumerate(raw_cases):
        if not isinstance(c, dict):
            errors.append(f"test_cases[{i}] is not an object")
            continue

        desc = c.get("description") or c.get("name") or c.get("title")
        if not desc:
            errors.append(f"test_cases[{i}] missing 'description'")
            continue

        if "input" not in c:
            errors.append(f"test_cases[{i}] missing 'input'")
            continue

        # ---- Normalize nulls: treat explicit null as "not provided" ----
        # This prevents failures like expected_exception=null being treated as an exception test.
        if c.get("expected_exception") is None:
            c.pop("expected_exception", None)
        if c.get("expected_output") is None:
            c.pop("expected_output", None)

        has_expected_output = "expected_output" in c
        has_expected_exception = "expected_exception" in c

        if not has_expected_output and not has_expected_exception:
            errors.append(f"test_cases[{i}] missing 'expected_output' or 'expected_exception'")
            continue

        # ---- Normalize legacy format: expected_output = {"exception": {...}} ----
        expected_output: Any = c.get("expected_output", None)
        if (
            isinstance(expected_output, dict)
            and "exception" in expected_output
            and not has_expected_exception
        ):
            c["expected_exception"] = expected_output.get("exception")
            has_expected_exception = True
            has_expected_output = False
            expected_output = None

        # If both are present, prefer exception (but enforce correctness)
        if has_expected_exception:
            exc = c.get("expected_exception")

            # Repair: expected_exception: "TypeError" -> {"type": "TypeError"}
            if isinstance(exc, str):
                exc = {"type": exc}
                c["expected_exception"] = exc

            if not isinstance(exc, dict) or not isinstance(exc.get("type"), str):
                errors.append(f"test_cases[{i}] invalid expected_exception (must be object with 'type')")
                continue
            
            # Validate that exception type is a valid Python exception
            exc_type = exc.get("type")
            try:
                # Check if it's a builtin exception or valid exception class
                if not hasattr(__builtins__, exc_type) if isinstance(__builtins__, dict) else not hasattr(__builtins__.__class__, exc_type):
                    # Allow common exception names even if not directly accessible
                    common_exceptions = {
                        "Exception", "ValueError", "TypeError", "KeyError", "IndexError",
                        "AttributeError", "ZeroDivisionError", "RuntimeError", "NotImplementedError",
                        "IOError", "OSError", "FileNotFoundError", "NameError", "SyntaxError",
                        "IndentationError", "TabError", "SystemError", "ReferenceError", "MemoryError",
                        "AssertionError", "StopIteration", "GeneratorExit", "ImportError", "ModuleNotFoundError"
                    }
                    if exc_type not in common_exceptions:
                        errors.append(f"test_cases[{i}] invalid exception type '{exc_type}'")
                        continue
            except Exception:
                pass

            # For exception tests, store in internal wrapper format for compatibility
            expected_output = {"exception": exc}
        else:
            # Output test: expected_output must exist
            expected_output = c.get("expected_output")
            if expected_output is None:
                errors.append(f"test_cases[{i}] expected_output must not be null for output tests")
                continue

        category = c.get("category", "happy_path")
        if isinstance(category, str):
            category = category.strip() or "happy_path"
        else:
            category = "happy_path"

        parsed_cases.append(
            TestCase(
                id=c.get("id") or f"tc_{uuid.uuid4().hex[:8]}",
                description=str(desc),
                input=c["input"],
                expected_output=expected_output,
                category=category,
            )
        )

    if errors:
        raise ValueError(
            "Invalid test case format from LLM: "
            + "; ".join(errors[:8])
            + f" | Raw keys: {list(result.keys())}"
        )

    tester_node.generated_test_cases = parsed_cases
    tester_node.status = TesterNodeStatus.TEST_CASES_READY
    return tester_node