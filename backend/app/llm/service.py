from __future__ import annotations

from ..config import settings
from .base import LLMProvider
from .openai_provider import OpenAIProvider
from .local_provider import LocalOpenAICompatibleProvider


def get_llm_provider() -> LLMProvider:
    if settings.llm_provider == "openai":
        return OpenAIProvider()
    if settings.llm_provider in ("local", "ollama", "lmstudio", "vllm"):
        return LocalOpenAICompatibleProvider()
    raise RuntimeError(f"Unsupported provider for now: {settings.llm_provider}")