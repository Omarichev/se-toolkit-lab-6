# Agent Architecture

## Overview

This agent is a CLI tool that connects to an LLM (Qwen 3.5 Plus) with function calling capabilities. It implements an agentic loop that can discover wiki files, read their contents, and answer questions with proper source citations.

## LLM Provider

- **Provider**: Qwen Code API (self-hosted on VM)
- **Model**: `coder-model` (Qwen 3.5 Plus)
- **API**: OpenAI-compatible `/v1/chat/completions` endpoint

## How to Run

```bash
# Set up environment (one time)
cp .env.agent.example .env.agent.secret
# Edit .env.agent.secret with your LLM credentials

# Run the agent
uv run agent.py "Your question here"
```

## Output Format

The agent outputs a single JSON line to stdout:

```json
{
  "answer": "The LLM's response",
  "source": "wiki/git-workflow.md#resolving-merge-conflicts",
  "tool_calls": [
    {"tool": "list_files", "args": {"path": "wiki"}, "result": "git-workflow.md\n..."},
    {"tool": "read_file", "args": {"path": "wiki/git-workflow.md"}, "result": "..."}
  ]
}
```

- `answer`: The text response from the LLM
- `source`: Reference to the wiki file and section (e.g., `wiki/file.md#section`)
- `tool_calls`: Array of all tool calls made, each with `tool`, `args`, and `result`

All debug/progress output goes to stderr.

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐     ┌──────────┐
│ CLI Input   │ ──> │ Load Config  │ ──> │ Agentic     │ ──> │ JSON Out │
│ (question)  │     │ (.env file)  │     │ Loop        │     │ (stdout) │
└─────────────┘     └──────────────┘     └─────────────┘     └──────────┘
                                          │
                    ┌─────────────────────┼─────────────────────┐
                    ▼                     ▼                     ▼
             ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
             │ System Prompt│    │ Tool Schemas │    │ LLM API Call │
             └──────────────┘    └──────────────┘    └──────────────┘
                    │                     │                     │
                    └─────────────────────┴─────────────────────┘
                                          │
                    ┌─────────────────────┼─────────────────────┐
                    ▼                     ▼                     ▼
             ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
             │ read_file    │    │ list_files   │    │ Max 10 calls │
             └──────────────┘    └──────────────┘    └──────────────┘
```

### Agentic Loop

1. **Send question to LLM** with system prompt and tool schemas
2. **Check response**:
   - If `tool_calls` present → execute each tool, append results as `tool` messages, repeat
   - If no `tool_calls` → LLM provided final answer, extract and return
3. **Limit**: Maximum 10 tool calls per question

### Components

1. **`load_env()`**: Reads `.env.agent.secret` and sets environment variables
2. **`validate_path(path)`**: Ensures paths are within project directory (security)
3. **`read_file(path)`**: Reads file contents with path validation
4. **`list_files(path)`**: Lists directory contents with path validation
5. **`call_llm(messages, tools)`**: Sends HTTP POST to LLM API with function calling
6. **`execute_tool(tool_call)`**: Executes a tool and returns the result
7. **`run_agentic_loop(question)`**: Main loop orchestrating LLM calls and tool execution
8. **`main()`**: Entry point, handles CLI args

### Tool Schemas

Tools are defined as OpenAI-compatible function schemas:

```json
{
  "type": "function",
  "function": {
    "name": "read_file",
    "description": "Read the contents of a file",
    "parameters": {
      "type": "object",
      "properties": {
        "path": {"type": "string", "description": "Relative path from project root"}
      },
      "required": ["path"]
    }
  }
}
```

### Security

Path validation prevents directory traversal attacks:
- All paths are resolved to absolute paths
- Checked against project root using `Path.relative_to()`
- Paths outside project directory are rejected

### System Prompt Strategy

The system prompt instructs the LLM to:
1. Use `list_files` to discover relevant files in `wiki/`
2. Use `read_file` to read file contents
3. Find the answer and provide a source reference
4. Format: `filepath.md#section-name`

## Configuration

Environment variables (from `.env.agent.secret`):

| Variable | Description |
|----------|-------------|
| `LLM_API_KEY` | API key for authentication |
| `LLM_API_BASE` | Base URL of LLM API (e.g., `http://vm-ip:port/v1`) |
| `LLM_MODEL` | Model name (e.g., `coder-model`) |

## Dependencies

- `httpx`: HTTP client for API calls
- `sys`: Command-line argument parsing
- `json`: JSON serialization
- `os`: Environment variable access
- `pathlib`: Path manipulation and security validation
