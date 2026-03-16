"""Regression tests for agent.py CLI with tools."""

import json
import subprocess


def test_agent_outputs_required_fields() -> None:
    """Test that agent.py outputs valid JSON with answer, source, and tool_calls fields."""
    result = subprocess.run(
        ["uv", "run", "agent.py", "What is 2+2?"],
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, f"agent.py failed: {result.stderr}"

    output = json.loads(result.stdout)

    assert "answer" in output, "Output missing 'answer' field"
    assert "source" in output, "Output missing 'source' field"
    assert "tool_calls" in output, "Output missing 'tool_calls' field"
    assert isinstance(output["tool_calls"], list), "'tool_calls' must be a list"


def test_agent_uses_read_file_for_wiki_question() -> None:
    """Test that agent uses read_file tool when asked about wiki content."""
    result = subprocess.run(
        ["uv", "run", "agent.py", "How do you resolve a merge conflict?"],
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, f"agent.py failed: {result.stderr}"

    output = json.loads(result.stdout)

    # Check that tool_calls contains read_file
    tools_used = [call["tool"] for call in output.get("tool_calls", [])]
    assert "read_file" in tools_used, "Expected read_file to be called"

    # Check that source references git-vscode.md (contains merge conflict resolution info)
    source = output.get("source", "")
    assert "git-vscode.md" in source.lower() or "git.md" in source.lower(), \
        f"Expected source to reference git-vscode.md or git.md, got: {source}"


def test_agent_uses_list_files_for_directory_question() -> None:
    """Test that agent uses list_files tool when asked about directory contents."""
    result = subprocess.run(
        ["uv", "run", "agent.py", "What files are in the wiki?"],
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, f"agent.py failed: {result.stderr}"

    output = json.loads(result.stdout)

    # Check that tool_calls contains list_files
    tools_used = [call["tool"] for call in output.get("tool_calls", [])]
    assert "list_files" in tools_used, "Expected list_files to be called"


def test_agent_uses_read_file_for_source_code_question() -> None:
    """Test that agent uses read_file tool when asked about the backend framework."""
    result = subprocess.run(
        ["uv", "run", "agent.py", "What Python web framework does this project's backend use?"],
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, f"agent.py failed: {result.stderr}"

    output = json.loads(result.stdout)

    # Check that tool_calls contains read_file
    tools_used = [call["tool"] for call in output.get("tool_calls", [])]
    assert "read_file" in tools_used, "Expected read_file to be called for source code question"

    # Check that answer mentions FastAPI
    answer = output.get("answer", "").lower()
    assert "fastapi" in answer, f"Expected answer to mention FastAPI, got: {output.get('answer')}"


def test_agent_uses_query_api_for_data_question() -> None:
    """Test that agent uses query_api tool when asked about database contents."""
    result = subprocess.run(
        ["uv", "run", "agent.py", "How many items are currently stored in the database?"],
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, f"agent.py failed: {result.stderr}"

    output = json.loads(result.stdout)

    # Check that tool_calls contains query_api
    tools_used = [call["tool"] for call in output.get("tool_calls", [])]
    assert "query_api" in tools_used, "Expected query_api to be called for data question"

    # Check that answer contains a number
    import re
    answer = output.get("answer", "")
    numbers = re.findall(r"\d+", answer)
    assert len(numbers) > 0, f"Expected answer to contain a number, got: {answer}"
