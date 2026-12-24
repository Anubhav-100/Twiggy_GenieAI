from __future__ import annotations

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage

from agent.config import AgentSettings
from agent.llm import LLMConfigurationError, build_basic_async_graph, create_chat_model


def test_agent_settings_defaults_and_resolution() -> None:
    """Verify AgentSettings default values and URL/model resolution."""
    settings = AgentSettings(_env_file=None)
    assert settings.llm_provider == "gemini"
    assert settings.resolved_model_name() == "gemini-2.5-flash"
    assert settings.resolved_commerce_url() == "http://127.0.0.1:8000"
    assert settings.resolved_mcp_url() == "http://127.0.0.1:8001/mcp"

    groq_settings = AgentSettings(_env_file=None, llm_provider="groq")
    assert groq_settings.resolved_model_name() == "llama-3.3-70b-versatile"


def test_create_chat_model_requires_key_and_supports_providers() -> None:
    """Verify provider factory validates API key and initializes Gemini/Groq clients."""
    with pytest.raises(LLMConfigurationError):
        create_chat_model(AgentSettings(_env_file=None, llm_api_key=""))

    gemini_model = create_chat_model(
        AgentSettings(_env_file=None, llm_provider="gemini", llm_api_key="test-key")
    )
    assert gemini_model.model == "gemini-2.5-flash"

    groq_model = create_chat_model(
        AgentSettings(_env_file=None, llm_provider="groq", llm_api_key="test-key")
    )
    assert groq_model.model_name == "llama-3.3-70b-versatile"


@pytest.mark.asyncio
async def test_basic_async_graph_ainvoke_and_astream() -> None:
    """Verify async LangGraph execution via both ainvoke() and astream()."""
    fake_model = GenericFakeChatModel(
        messages=iter(
            [
                AIMessage(content="Hello from Genie!"),
                AIMessage(content="Streaming ready."),
            ]
        )
    )
    graph = build_basic_async_graph(fake_model)

    result = await graph.ainvoke({"messages": [HumanMessage(content="Hi Genie")]})
    assert result["messages"][-1].content == "Hello from Genie!"

    chunks = []
    async for event in graph.astream(
        {"messages": [HumanMessage(content="Check stream")]},
        stream_mode="updates",
    ):
        chunks.append(event)

    assert len(chunks) == 1
    assert chunks[0]["assistant"]["messages"][-1].content == "Streaming ready."
