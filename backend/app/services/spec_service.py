from __future__ import annotations

import json

from ..llm.prompts import SPEC_SYSTEM_PROMPT
from ..llm.service import get_llm_provider
from ..models import FunctionNode, FunctionNodeStatus


def normalize_function_spec(node: FunctionNode) -> FunctionNode:
    provider = get_llm_provider()
    user_prompt = json.dumps(
        {
            "function_name": node.function_name,
            "user_description": node.user_description,
            "input_schema": node.input_schema,
            "output_schema": node.output_schema,
            "constraints": node.constraints.model_dump(),
        },
        indent=2,
    )
    spec = provider.generate_json(system_prompt=SPEC_SYSTEM_PROMPT, user_prompt=user_prompt)
    node.normalized_spec = spec
    node.status = FunctionNodeStatus.SPEC_READY
    return node