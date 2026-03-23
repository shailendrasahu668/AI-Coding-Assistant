from __future__ import annotations

import json

from ..llm.prompts import CODEGEN_SYSTEM_PROMPT
from ..llm.service import get_llm_provider
from ..models import FunctionNode, FunctionNodeStatus

import re

_CODE_FENCE_RE = re.compile(r"```(?:python|py)?\s*([\s\S]*?)\s*```", re.IGNORECASE)

def _extract_code(text: str) -> str:
    m = _CODE_FENCE_RE.search(text or "")
    return (m.group(1) if m else (text or "")).strip()

def generate_code_for_function_node(node: FunctionNode) -> FunctionNode:
    if not node.normalized_spec:
        raise ValueError("Normalize spec before code generation")
    provider = get_llm_provider()
    user_prompt = json.dumps(node.normalized_spec, indent=2)
    code = provider.generate_text(system_prompt=CODEGEN_SYSTEM_PROMPT, user_prompt=user_prompt)
    node.generated_code = _extract_code(code)
    node.status = FunctionNodeStatus.CODE_GENERATED
    return node