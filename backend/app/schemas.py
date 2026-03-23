from typing import Any
from pydantic import BaseModel, Field


class CreateFunctionNodeRequest(BaseModel):
    name: str
    function_name: str
    user_description: str
    input_schema: dict[str, str]
    output_schema: dict[str, str]
    constraints: dict[str, Any] = Field(default_factory=dict)


class CreateTesterNodeRequest(BaseModel):
    target_node_id: str
    name: str = "Tester"


class UpdateNodeRequest(BaseModel):
    name: str | None = None
    user_description: str | None = None
    input_schema: dict[str, str] | None = None
    output_schema: dict[str, str] | None = None


class ProviderConfigRequest(BaseModel):
    provider: str = "openai"
    model: str | None = None