# app/config.py (example)
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    llm_provider: str = "local"

    openai_api_key: str | None = None
    openai_model: str | None = None
    test_timeout_seconds: int = 5
    local_llm_base_url: str = "http://localhost:11434/v1"
    local_llm_api_key: str = "ollama"
    local_llm_model: str = "qwen2.5-coder:7b-instruct"

    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()