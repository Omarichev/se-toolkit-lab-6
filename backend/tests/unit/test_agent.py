"""Regression tests for agent.py CLI."""

import json
import subprocess


def test_agent_outputs_required_fields() -> None:
    """Test that agent.py outputs valid JSON with answer and tool_calls fields."""
    result = subprocess.run(
        ["uv", "run", "agent.py", "What is 2+2?"],
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, f"agent.py failed: {result.stderr}"

    output = json.loads(result.stdout)

    assert "answer" in output, "Output missing 'answer' field"
    assert "tool_calls" in output, "Output missing 'tool_calls' field"
    assert isinstance(output["tool_calls"], list), "'tool_calls' must be a list"
