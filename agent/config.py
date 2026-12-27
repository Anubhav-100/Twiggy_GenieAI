from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_COMMERCE_API_URL = "http://127.0.0.1:8000"
DEFAULT_MCP_SERVER_URL = "http://127.0.0.1:8001/mcp"


class AgentSettings(BaseSettings):
    """Configuration for the Genie LangGraph agent loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: Literal["gemini", "groq"] = "gemini"
    llm_model: str = ""
    llm_api_key: str = ""
    llm_temperature: float = 0.0

    commerce_api_base_url: str = ""
    mcp_server_url: str = ""
    agent_checkpoint_db: str = "twiggy_agent_checkpoints.db"
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:3000,http://127.0.0.1:3000"
    )

    langsmith_api_key: str = ""
    langsmith_tracing: bool = False
    langsmith_project: str = "twiggy-genie"

    def resolved_model_name(self) -> str:
        """Return configured model name or a sensible provider default."""
        if self.llm_model.strip():
            return self.llm_model.strip()
        if self.llm_provider == "gemini":
            return "gemini-2.5-flash"
        return "llama-3.3-70b-versatile"

    def resolved_commerce_url(self) -> str:
        """Return normalized Commerce API base URL."""
        return (self.commerce_api_base_url.strip() or DEFAULT_COMMERCE_API_URL).rstrip("/")

    def resolved_mcp_url(self) -> str:
        """Return normalized MCP Streamable HTTP endpoint URL."""
        return self.mcp_server_url.strip() or DEFAULT_MCP_SERVER_URL


@lru_cache
def get_agent_settings() -> AgentSettings:
    """Return a cached AgentSettings instance."""
    return AgentSettings()


def configure_langsmith(settings: AgentSettings | None = None) -> bool:
    """Export LangSmith settings to os.environ so LangGraph/LangChain tracers pick them up."""
    cfg = settings or get_agent_settings()
    if cfg.langsmith_tracing and cfg.langsmith_api_key.strip():
        api_key = cfg.langsmith_api_key.strip()
        project = cfg.langsmith_project.strip() or "twiggy-genie"
        os.environ.setdefault("LANGSMITH_TRACING", "true")
        os.environ.setdefault("LANGSMITH_API_KEY", api_key)
        os.environ.setdefault("LANGSMITH_PROJECT", project)
        os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
        os.environ.setdefault("LANGCHAIN_API_KEY", api_key)
        os.environ.setdefault("LANGCHAIN_PROJECT", project)
        return True
    return False
