from __future__ import annotations

import json
from typing import Any

from openai import OpenAI

from ..config import settings
from .base import LLMProvider


class LocalOpenAICompatibleProvider(LLMProvider):
    """
    Local LLM provider via an OpenAI-compatible server (Ollama / LM Studio / vLLM).
    Implements the same interface as LLMProvider: generate_text + generate_json.
    """

    def __init__(self) -> None:
        self.client = OpenAI(
            api_key=getattr(settings, "local_llm_api_key", "ollama"),
            base_url=getattr(settings, "local_llm_base_url", "http://localhost:11434/v1"),
        )
        self.model = getattr(settings, "local_llm_model", "qwen2.5-coder:7b-instruct")

    def generate_text(self, *, system_prompt: str, user_prompt: str) -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        return resp.choices[0].message.content or ""

    def generate_json(self, *, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """
        Many local servers don't strictly enforce JSON output, so we:
        1) ask for JSON
        2) try json.loads
        3) if it fails, do a repair pass that outputs ONLY JSON.
        """
        content = self._call_json(system_prompt=system_prompt, user_prompt=user_prompt)

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            repair_system = "You output ONLY valid JSON. No markdown. No extra text."
            repair_user = (
                "Convert the following into strictly valid JSON. Output ONLY the JSON object.\n\n"
                f"{content}"
            )
            fixed = self._call_json(system_prompt=repair_system, user_prompt=repair_user)
            return json.loads(fixed)

    def _call_json(self, *, system_prompt: str, user_prompt: str) -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.0,
            # Some local servers honor this, some ignore it — still fine.
            response_format={"type": "json_object"},
        )
        return resp.choices[0].message.content or "{}"