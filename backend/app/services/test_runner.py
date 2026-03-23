# backend/app/services/test_runner.py
from __future__ import annotations

import ast
import re
from typing import Any, Dict, List, Optional, Tuple

from ..config import settings
from ..models import (
    FunctionNode,
    TestCase,
    TestCaseResult,
    TestRunResult,
    TesterNode,
    TesterNodeStatus,
)
from .compare import deep_equal, exception_matches
from .sandbox_runner import run_one_test_in_subprocess


class UnsafeCodeError(Exception):
    """Raised when generated code violates basic safety constraints."""


def _basic_safety_check(code: str) -> None:
    """
    Very lightweight AST-based safety check for demo usage.
    Blocks some high-risk imports. This is NOT a full sandbox.
    """
    tree = ast.parse(code)
    banned_imports = {"os", "sys", "subprocess", "socket", "requests", "httpx"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in banned_imports:
                    raise UnsafeCodeError(f"Banned import: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.module.split(".")[0] in banned_imports:
                raise UnsafeCodeError(f"Banned import: {node.module}")


def _extract_expected_exception(expected_output: Any) -> Optional[Dict[str, Any]]:
    """
    Backward-compatible extractor.

    Supports BOTH formats:
    A) Preferred (new):
       test_case.expected_exception exists (handled elsewhere)
    B) Legacy (your current generated tests):
       expected_output = {"exception": {"type": "...", "message_contains": "..."}}
    """
    if isinstance(expected_output, dict):
        exc = expected_output.get("exception")
        if isinstance(exc, dict) and isinstance(exc.get("type"), str):
            return exc
    return None


# --------------------------
# Enhanced comparison helpers
# --------------------------

_TRACEBACK_RE = re.compile(r"(?s)\nTraceback \(most recent call last\):.*$")
_FILELINE_RE = re.compile(r'  File ".*?", line \d+, in .*?\n', re.MULTILINE)


def _stringify(x: Any) -> str:
    return "" if x is None else str(x)


def _strip_traceback_noise(s: str) -> str:
    """Normalize error text so tracebacks don't cause mismatches."""
    if not s:
        return ""
    s = s.replace("\r\n", "\n")
    s = _TRACEBACK_RE.sub("", s)
    s = _FILELINE_RE.sub("", s)
    return s.strip()


def _extract_exception_type_and_message(err_text: str) -> Tuple[Optional[str], str]:
    """
    From strings like:
      'ZeroDivisionError: division by zero\\nTraceback...'
      'SyntaxError: invalid syntax ...\\nTraceback...'
    Return (type, message).
    """
    cleaned = _strip_traceback_noise(_stringify(err_text))
    if not cleaned:
        return None, ""

    first_line = next((ln.strip() for ln in cleaned.split("\n") if ln.strip()), "")
    m = re.match(r"^([A-Za-z_]\w*)(?::\s*(.*))?$", first_line)
    if m:
        exc_type = m.group(1)
        msg = (m.group(2) or "").strip()
        return exc_type, msg

    return None, first_line


def _get_structured_error_text(value: Any) -> Optional[str]:
    """
    If function returns a structured error like:
      {"result": {"success": False, "error_message": "..."}}
    extract that error_message.
    """
    if not isinstance(value, dict):
        return None
    res = value.get("result")
    if not isinstance(res, dict):
        return None
    if res.get("success") is False and "error_message" in res:
        return _stringify(res.get("error_message"))
    return None


def _match_error_message(expected_err: Any, actual_err: Any) -> bool:
    """
    Lenient matching:
      - strips traceback noise from actual
      - if expected is just 'SyntaxError' -> match exception type
      - if expected contains ':' -> allow startswith or contains in cleaned text
      - else -> substring match in cleaned text
    """
    if expected_err is None:
        return actual_err is None

    exp = _stringify(expected_err).strip()
    act_raw = _stringify(actual_err)
    act_clean = _strip_traceback_noise(act_raw)

    if exp == "" and act_clean == "":
        return True

    act_type, act_msg = _extract_exception_type_and_message(act_raw)

    # Expected is just an exception class name
    if re.match(r"^[A-Za-z_]\w*$", exp):
        if act_type == exp:
            return True
        return exp in act_clean  # fallback contains

    # Expected looks like "TypeError: message"
    if ":" in exp:
        return act_clean.startswith(exp) or (exp in act_clean)

    # Otherwise substring match
    return (exp in act_clean) or (exp in act_msg)


def _enhanced_compare(actual: Any, expected: Any) -> Tuple[bool, Optional[str]]:
    """
    Adds special handling for outputs shaped like:
      {"result": {"success": bool, "error_message": ...}}

    Falls back to deep_equal otherwise.
    """
    # Handle structured result comparisons
    if isinstance(actual, dict) and isinstance(expected, dict):
        a_res = actual.get("result")
        e_res = expected.get("result")
        if isinstance(a_res, dict) and isinstance(e_res, dict) and "success" in e_res:
            # success must match
            if a_res.get("success") != e_res.get("success"):
                return False, "Output mismatch"

            # error_message compared leniently
            if "error_message" in e_res:
                if not _match_error_message(e_res.get("error_message"), a_res.get("error_message")):
                    return False, "Output mismatch"

            # If they provided other keys under result, compare them deeply (excluding error_message)
            # so we don't accidentally ignore real mismatches.
            e_res_other = {k: v for k, v in e_res.items() if k != "error_message"}
            a_res_other = {k: v for k, v in a_res.items() if k != "error_message"}

            if not deep_equal(a_res_other, e_res_other):
                return False, "Output mismatch"

            # If expected has other top-level keys (besides result), compare them too.
            e_other = {k: v for k, v in expected.items() if k != "result"}
            a_other = {k: v for k, v in actual.items() if k != "result"}
            if not deep_equal(a_other, e_other):
                return False, "Output mismatch"

            return True, None

    # Default strict compare
    if deep_equal(actual, expected):
        return True, None
    return False, "Output mismatch"


def run_tests(function_node: FunctionNode, tester_node: TesterNode) -> TesterNode:
    """
    Executes tester_node.generated_test_cases against function_node.generated_code.

    - Runs each test in a separate subprocess with a timeout.
    - Supports:
      * normal output tests (deep equality + enhanced structured error matching)
      * exception expectation tests (type + optional message_contains)
      * exception expectations satisfied by returned structured error outputs
    """
    if not function_node.generated_code:
        raise ValueError("Function node code not generated")

    if not tester_node.generated_test_cases:
        raise ValueError("No test cases found. Generate tests first.")

    # Basic safety check
    _basic_safety_check(function_node.generated_code)

    results: List[TestCaseResult] = []
    passed = 0
    failed = 0

    for tc in tester_node.generated_test_cases:
        expected_exc = _extract_expected_exception(tc.expected_output)

        try:
            r = run_one_test_in_subprocess(
                code=function_node.generated_code,
                function_name=function_node.function_name,
                test_input=tc.input,
                timeout_seconds=settings.test_timeout_seconds,
            )
        except Exception as e:  # safety net
            results.append(
                TestCaseResult(
                    test_case_id=tc.id,
                    status="failed",
                    actual_output=None,
                    expected_output=tc.expected_output,
                    error=f"Runner failure: {type(e).__name__}: {e}",
                )
            )
            failed += 1
            continue

        # --- Case 1: test expects an exception ---
        if expected_exc is not None:
            if r.get("ok") is False:
                err_text = r.get("error", "")
                if exception_matches(err_text, expected_exc):
                    results.append(
                        TestCaseResult(
                            test_case_id=tc.id,
                            status="passed",
                            actual_output=None,
                            expected_output=tc.expected_output,
                            error=None,
                        )
                    )
                    passed += 1
                else:
                    results.append(
                        TestCaseResult(
                            test_case_id=tc.id,
                            status="failed",
                            actual_output=None,
                            expected_output=tc.expected_output,
                            error=f"Exception mismatch: {err_text}",
                        )
                    )
                    failed += 1
            else:
                # Got output but expected exception.
                # NEW: Accept structured error outputs as satisfying exception expectations.
                actual_value = r.get("value")
                structured_err = _get_structured_error_text(actual_value)
                if structured_err is not None and exception_matches(structured_err, expected_exc):
                    results.append(
                        TestCaseResult(
                            test_case_id=tc.id,
                            status="passed",
                            actual_output=None,
                            expected_output=tc.expected_output,
                            error=None,
                        )
                    )
                    passed += 1
                else:
                    results.append(
                        TestCaseResult(
                            test_case_id=tc.id,
                            status="failed",
                            actual_output=actual_value,
                            expected_output=tc.expected_output,
                            error="Expected exception but function returned output",
                        )
                    )
                    failed += 1

            continue

        # --- Case 2: normal expected output ---
        if r.get("ok") is True:
            actual = r.get("value")
            ok, reason = _enhanced_compare(actual, tc.expected_output)
            if ok:
                results.append(
                    TestCaseResult(
                        test_case_id=tc.id,
                        status="passed",
                        actual_output=actual,
                        expected_output=tc.expected_output,
                        error=None,
                    )
                )
                passed += 1
            else:
                results.append(
                    TestCaseResult(
                        test_case_id=tc.id,
                        status="failed",
                        actual_output=actual,
                        expected_output=tc.expected_output,
                        error=reason or "Output mismatch",
                    )
                )
                failed += 1
        else:
            # Function threw but test expected output
            results.append(
                TestCaseResult(
                    test_case_id=tc.id,
                    status="failed",
                    actual_output=None,
                    expected_output=tc.expected_output,
                    error=r.get("error", "Unknown error"),
                )
            )
            failed += 1

    total = len(tester_node.generated_test_cases)
    summary = "All tests passed" if failed == 0 else f"{failed} test(s) failed out of {total}"

    tester_node.last_run_result = TestRunResult(
        total=total,
        passed=passed,
        failed=failed,
        results=results,
        summary=summary,
    )
    # Update status based on test results
    if failed == 0:
        tester_node.status = TesterNodeStatus.COMPLETED
    else:
        tester_node.status = TesterNodeStatus.FAILED_TESTS
    return tester_node