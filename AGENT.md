# Agent Architecture

## Overview

This agent is a CLI tool that connects to an LLM (Qwen 3.5 Plus) and answers questions. It forms the foundation for the agentic system that will be extended with tools in Tasks 2-3.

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
{"answer": "The LLM's response", "tool_calls": []}
```

- `answer`: The text response from the LLM
- `tool_calls`: Empty array (will be populated in Task 2 when tools are added)

All debug/progress output goes to stderr.

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐     ┌──────────┐
│ CLI Input   │ ──> │ Load Config  │ ──> │ Call LLM    │ ──> │ JSON Out │
│ (question)  │     │ (.env file)  │     │ (HTTP POST) │     │ (stdout) │
└─────────────┘     └──────────────┘     └─────────────┘     └──────────┘
```

### Components

1. **`load_env()`**: Reads `.env.agent.secret` and sets environment variables
2. **`call_llm(question)`**: Sends HTTP POST to LLM API, parses response
3. **`main()`**: Entry point, handles CLI args, orchestrates flow

### Dependencies

- `httpx`: HTTP client for API calls
- `sys`: Command-line argument parsing
- `json`: JSON serialization
- `os`: Environment variable access

## Configuration

Environment variables (from `.env.agent.secret`):

| Variable | Description |
|----------|-------------|
| `LLM_API_KEY` | API key for authentication |
| `LLM_API_BASE` | Base URL of LLM API (e.g., `http://vm-ip:port/v1`) |
| `LLM_MODEL` | Model name (e.g., `coder-model`) |
