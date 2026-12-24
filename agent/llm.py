from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph

from agent.config import AgentSettings, get_agent_settings


class LLMConfigurationError(ValueError):
    """Raised when the configured LLM provider is missing credentials or invalid."""


def create_chat_model(settings: AgentSettings | None = None) -> BaseChatModel:
    """Instantiate the configured async-capable LangChain chat model."""
    cfg = settings or get_agent_settings()
    api_key = cfg.llm_api_key.strip()
    if not api_key:
        raise LLMConfigurationError(
            f"LLM_API_KEY is required to initialize provider '{cfg.llm_provider}'."
        )

    model_name = cfg.resolved_model_name()
    if cfg.llm_provider == "gemini":
        return ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=api_key,
            temperature=cfg.llm_temperature,
        )
    if cfg.llm_provider == "groq":
        return ChatGroq(
            model=model_name,
            api_key=api_key,
            temperature=cfg.llm_temperature,
        )
    raise LLMConfigurationError(f"Unsupported LLM provider: {cfg.llm_provider!r}")


def build_basic_async_graph(model: BaseChatModel) -> CompiledStateGraph:
    """Build a minimal async LangGraph workflow for verifying LLM connectivity."""

    async def call_model(state: MessagesState) -> dict[str, list]:
        response = await model.ainvoke(state["messages"])
        return {"messages": [response]}

    builder = StateGraph(MessagesState)
    builder.add_node("assistant", call_model)
    builder.add_edge(START, "assistant")
    builder.add_edge("assistant", END)
    return builder.compile()
