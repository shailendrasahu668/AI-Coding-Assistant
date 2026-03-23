from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class NodeType(str, Enum):
    FUNCTION = "function"
    TESTER = "tester"


class FunctionNodeStatus(str, Enum):
    DRAFT = "draft"
    SPEC_READY = "spec_ready"
    CODE_GENERATED = "code_generated"
    TESTED = "tested"
    FAILED_TESTS = "failed_tests"


class TesterNodeStatus(str, Enum):
    IDLE = "idle"
    TEST_CASES_READY = "test_cases_ready"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED_TESTS = "failed_tests"


class FunctionConstraints(BaseModel):
    python_version: str = "3.11"
    pure_function: bool = True
    external_libs: bool = False
    type_hints: bool = True
    docstring: bool = True


class FunctionNode(BaseModel):
    id: str
    type: NodeType = NodeType.FUNCTION
    name: str
    function_name: str
    user_description: str
    input_schema: dict[str, str] = Field(default_factory=dict)
    output_schema: dict[str, str] = Field(default_factory=dict)
    constraints: FunctionConstraints = Field(default_factory=FunctionConstraints)

    normalized_spec: dict[str, Any] | None = None
    generated_code: str | None = None
    status: FunctionNodeStatus = FunctionNodeStatus.DRAFT


class ExpectedException(BaseModel):
    type: str
    message_contains: str | None = None

class TestCase(BaseModel):
    id: str
    description: str
    input: dict[str, Any]
    expected_output: Any | None = None
    expected_exception: ExpectedException | None = None
    category: str = "happy_path"


class TestCaseResult(BaseModel):
    test_case_id: str
    status: str
    actual_output: Any | None = None
    expected_output: Any | None = None
    error: str | None = None


class TestRunResult(BaseModel):
    total: int
    passed: int
    failed: int
    results: list[TestCaseResult]
    summary: str

class TesterNode(BaseModel):
    id: str
    type: NodeType = NodeType.TESTER
    name: str = "Tester"
    target_node_id: str
    generated_test_cases: list[TestCase] = Field(default_factory=list)
    last_run_result: TestRunResult | None = None
    status: TesterNodeStatus = TesterNodeStatus.IDLE