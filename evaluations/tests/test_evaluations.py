from __future__ import annotations

import pytest

from evaluations.runner import run_evaluation


@pytest.mark.asyncio
async def test_evaluation_runner_executes_subset_cleanly() -> None:
    """Verify the async evaluation runner executes intents end-to-end and returns metrics."""
    report = await run_evaluation(limit=5, output_path=None)
    assert report["executed"] == 5
    assert report["total_constraint_violations"] == 0
    assert report["average_tool_calls"] > 0
    assert report["latency_ms"]["mean"] > 0
