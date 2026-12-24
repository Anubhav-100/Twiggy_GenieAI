from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from agent.config import get_agent_settings
from agent.nodes.workflow import make_assistant_node, make_tools_node, route_after_assistant
from agent.state.schema import AgentState


@asynccontextmanager
async def create_async_checkpointer(
    db_path: str | None = None,
) -> AsyncIterator[AsyncSqliteSaver]:
    """Open an async SQLite checkpointer for thread-scoped conversation memory."""
    target = db_path or get_agent_settings().agent_checkpoint_db
    async with AsyncSqliteSaver.from_conn_string(target) as saver:
        yield saver


def build_genie_graph(
    model: BaseChatModel,
    tools: Sequence[BaseTool],
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """Build and compile the async Genie LangGraph StateGraph."""
    builder = StateGraph(AgentState)
    builder.add_node("assistant", make_assistant_node(model, tools))
    builder.add_node("tools", make_tools_node(tools))

    builder.add_edge(START, "assistant")
    builder.add_conditional_edges(
        "assistant",
        route_after_assistant,
        {"tools": "tools", "__end__": END},
    )
    builder.add_edge("tools", "assistant")

    return builder.compile(checkpointer=checkpointer)
