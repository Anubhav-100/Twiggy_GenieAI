from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import StructuredTool
from pydantic import BaseModel

from agent.graph.builder import build_genie_graph, create_async_checkpointer


class ScriptedChatModel(BaseChatModel):
    """Deterministic async chat model supporting bind_tools for workflow tests."""

    responses: list[AIMessage]
    cursor: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted-test-chat"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any):
        return self

    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs) -> ChatResult:
        msg = self.responses[self.cursor]
        self.cursor += 1
        return ChatResult(generations=[ChatGeneration(message=msg)])

    async def _agenerate(
        self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs
    ) -> ChatResult:
        return self._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


class _DummySearchArgs(BaseModel):
    city: str


@pytest.mark.asyncio
async def test_graph_tool_routing_state_updates_and_checkpoint_memory(tmp_path: Path) -> None:
    """Verify tool routing, structured state updates, astream(), and AsyncSqliteSaver memory."""

    async def fake_search(city: str) -> str:
        return json.dumps(
            {
                "restaurants": [{"id": "R001", "name": "Dosa Hub", "city": city}],
                "total": 1,
            }
        )

    search_tool = StructuredTool.from_function(
        coroutine=fake_search,
        name="search_restaurants",
        description="Search restaurants by city.",
        args_schema=_DummySearchArgs,
    )

    model = ScriptedChatModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "call_1",
                        "name": "search_restaurants",
                        "args": {"city": "Bengaluru"},
                    }
                ],
            ),
            AIMessage(content="I found Dosa Hub (R001) in Bengaluru!"),
            AIMessage(content="Your previous search found Dosa Hub in Bengaluru."),
        ]
    )

    db_file = str(tmp_path / "checkpoints.db")
    async with create_async_checkpointer(db_file) as checkpointer:
        graph = build_genie_graph(model=model, tools=[search_tool], checkpointer=checkpointer)
        config = {"configurable": {"thread_id": "thread-1"}}

        # Turn 1 via ainvoke
        result_1 = await graph.ainvoke(
            {
                "messages": [HumanMessage(content="Find food in Bengaluru")],
                "user_profile": {"city": "Bengaluru", "diet": "veg", "allergens": []},
            },
            config=config,
        )
        assert result_1["messages"][-1].content == "I found Dosa Hub (R001) in Bengaluru!"
        assert len(result_1["candidate_restaurants"]) == 1
        assert result_1["tool_trace"][0]["tool"] == "search_restaurants"
        assert result_1["tool_trace"][0]["status"] == "success"

        # Turn 2 via astream verifying checkpointer persisted Turn 1
        streamed_nodes: list[str] = []
        async for update in graph.astream(
            {"messages": [HumanMessage(content="Remind me what you found?")]},
            config=config,
            stream_mode="updates",
        ):
            streamed_nodes.extend(update.keys())

        assert streamed_nodes == ["assistant"]
        snapshot = await graph.aget_state(config)
        assert len(snapshot.values["messages"]) >= 4
        assert snapshot.values["messages"][-1].content == "Your previous search found Dosa Hub in Bengaluru."
