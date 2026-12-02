"""
CarbonWise AI - Application Configuration
Loads from .env via pydantic-settings.
MOCK_MODE is only True when OPENROUTER_API_KEY is genuinely absent.
Setting MOCK_MODE=false in environment always wins.
"""
import os
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    openrouter_api_key: str = Field(default="", alias="OPENROUTER_API_KEY")
    tavily_api_key: str = Field(default="", alias="TAVILY_API_KEY")
    langchain_api_key: str = Field(default="", alias="LANGCHAIN_API_KEY")
    langchain_tracing_v2: str = Field(default="false", alias="LANGCHAIN_TRACING_V2")
    langchain_project: str = Field(default="carbonwise-ai", alias="LANGCHAIN_PROJECT")
    database_url: str = Field(default="sqlite:///./carbonwise.db", alias="DATABASE_URL")
    mock_mode: bool = Field(default=False, alias="MOCK_MODE")
    llm_model: str = Field(default="openai/gpt-4o-mini", alias="LLM_MODEL")
    llm_base_url: str = Field(default="https://openrouter.ai/api/v1", alias="LLM_BASE_URL")

    model_config = {
        "env_file": os.path.join(os.path.dirname(__file__), "..", ".env"),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
        "populate_by_name": True,
    }

    @property
    def is_mock_mode(self) -> bool:
        """
        True ONLY when the OpenRouter API key is genuinely missing.
        An explicit MOCK_MODE=true in env still activates mock.
        But MOCK_MODE=false (or unset) with a valid key → real LLM.
        """
        if self.mock_mode:
            return True
        if not self.openrouter_api_key or self.openrouter_api_key.startswith("your_"):
            return True
        return False

    @property
    def tavily_available(self) -> bool:
        return bool(self.tavily_api_key and not self.tavily_api_key.startswith("your_"))

    @property
    def langsmith_available(self) -> bool:
        return (
            bool(self.langchain_api_key)
            and not self.langchain_api_key.startswith("your_")
            and self.langchain_tracing_v2.lower() == "true"
        )

    def llm_connection_status(self) -> dict:
        """Returns connection test result — never logs the actual key."""
        if self.is_mock_mode:
            reason = (
                "MOCK_MODE=true" if self.mock_mode
                else "OPENROUTER_API_KEY not configured"
            )
            return {"status": "MOCK", "reason": reason}
        try:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                model=self.llm_model,
                api_key=self.openrouter_api_key,
                base_url=self.llm_base_url,
                max_tokens=5,
                temperature=0,
            )
            resp = llm.invoke("ping")
            return {"status": "CONNECTED", "model": self.llm_model, "response": resp.content[:20]}
        except Exception as exc:
            return {"status": "FAILED", "reason": str(exc)[:200]}


settings = Settings()

# Propagate LangSmith vars
if settings.langsmith_available:
    os.environ.setdefault("LANGCHAIN_API_KEY", settings.langchain_api_key)
    os.environ.setdefault("LANGCHAIN_TRACING_V2", settings.langchain_tracing_v2)
    os.environ.setdefault("LANGCHAIN_PROJECT", settings.langchain_project)
