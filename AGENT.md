# Agent Architecture

## Overview

This agent is a CLI tool that connects to an LLM (Qwen 3.5 Plus) with function calling capabilities. It implements an agentic loop that can discover wiki files, read their contents, query the backend API, and answer questions with proper source citations.

The agent supports three tools:
1. **list_files** - List files in a directory
2. **read_file** - Read file contents from the project repository
3. **query_api** - Call the backend API to fetch live data

## LLM Provider

- **Provider**: Qwen Code API (self-hosted on VM)
- **Model**: `coder-model` (Qwen 3.5 Plus)
- **API**: OpenAI-compatible `/v1/chat/completions` endpoint

## How to Run

```bash
# Set up environment (one time)
cp .env.agent.example .env.agent.secret
cp .env.docker.example .env.docker.secret
# Edit both files with your credentials

# Run the agent
uv run agent.py "Your question here"
```

## Output Format

The agent outputs a single JSON line to stdout:

```json
{
  "answer": "The LLM's response",
  "source": "wiki/git-workflow.md#section-name",
  "tool_calls": [
    {"tool": "list_files", "args": {"path": "wiki"}, "result": "git-workflow.md\n..."},
    {"tool": "read_file", "args": {"path": "wiki/git-workflow.md"}, "result": "..."},
    {"tool": "query_api", "args": {"method": "GET", "path": "/items/"}, "result": "{\"status_code\": 200, \"body\": {...}}"}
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
│ (question)  │     │ (.env files) │     │ Loop        │     │ (stdout) │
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
             │ read_file    │    │ list_files   │    │ query_api    │
             │ list_files   │    │ read_file    │    │ (backend)    │
             │ query_api    │    │              │    │              │
             └──────────────┘    └──────────────┘    └──────────────┘
```

### Agentic Loop

1. **Send question to LLM** with system prompt and all tool schemas
2. **Check response**:
   - If `tool_calls` present → execute each tool, append results as `tool` messages, repeat
   - If no `tool_calls` → LLM provided final answer, extract and return
3. **Limit**: Maximum 10 tool calls per question

### Components

1. **`load_env()`**: Reads `.env.agent.secret` and `.env.docker.secret`, sets environment variables
2. **`validate_path(path)`**: Ensures paths are within project directory (security)
3. **`read_file(path)`**: Reads file contents with path validation
4. **`list_files(path)`**: Lists directory contents with path validation
5. **`query_api(method, path, body)`**: Makes HTTP request to backend API with authentication
6. **`call_llm(messages, tools)`**: Sends HTTP POST to LLM API with function calling
7. **`execute_tool(tool_call)`**: Executes a tool and returns the result
8. **`run_agentic_loop(question)`**: Main loop orchestrating LLM calls and tool execution
9. **`main()`**: Entry point, handles CLI args

## Tool Schemas

### read_file

Read contents of a file from the project repository.

```json
{
  "name": "read_file",
  "description": "Read the contents of a file from the project repository",
  "parameters": {
    "path": {"type": "string", "description": "Relative path from project root"}
  }
}
```

### list_files

List files and directories in a given path.

```json
{
  "name": "list_files",
  "description": "List files and directories in a given path",
  "parameters": {
    "path": {"type": "string", "description": "Relative directory path from project root"}
  }
}
```

### query_api

Call the backend API to fetch data or perform operations.

```json
{
  "name": "query_api",
  "description": "Call the backend API to fetch data or perform operations. Use for questions about database contents, API behavior, status codes, or runtime system state.",
  "parameters": {
    "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"]},
    "path": {"type": "string", "description": "API endpoint path, e.g., '/items/', '/analytics/completion-rate'"},
    "body": {"type": "string", "description": "Optional JSON request body for POST/PUT/PATCH requests"}
  }
}
```

## Tool Selection Strategy

The system prompt guides the LLM on when to use each tool:

| Question Type | Tool to Use | Example |
|--------------|-------------|---------|
| Wiki/documentation | `list_files` → `read_file` | "What steps protect a branch?" |
| Source code | `read_file` | "What framework does the backend use?" |
| Config files | `read_file` | "How does docker-compose configure the network?" |
| Database contents | `query_api` | "How many items are in the database?" |
| API behavior | `query_api` | "What status code does /items/ return?" |
| Runtime analytics | `query_api` | "What is the completion rate for lab-01?" |
| Bug diagnosis | `query_api` → `read_file` | "Why does /analytics/completion-rate crash?" |

## query_api Tool Details

### Authentication

The `query_api` tool authenticates with the backend using `LMS_API_KEY`:
- Read from `.env.docker.secret` (or environment variable)
- Included in request headers as `Authorization: Bearer <LMS_API_KEY>`
- This is **different** from `LLM_API_KEY` which authenticates with the LLM provider

### Environment Variables

| Variable | Purpose | Default |
|----------|---------|---------|
| `LLM_API_KEY` | LLM provider API key | - |
| `LLM_API_BASE` | LLM API endpoint URL | - |
| `LLM_MODEL` | Model name | - |
| `LMS_API_KEY` | Backend API key for query_api | - |
| `AGENT_API_BASE_URL` | Backend base URL | `http://localhost:42002` |

### Implementation

The tool:
1. Builds the full URL from `AGENT_API_BASE_URL` + `path`
2. Sets `Content-Type: application/json` header
3. Adds `Authorization: Bearer {LMS_API_KEY}` if available
4. Makes the HTTP request using `httpx`
5. Returns JSON string with `status_code` and `body`
6. Handles connection errors gracefully

## Security

Path validation prevents directory traversal attacks:
- All paths are resolved to absolute paths
- Checked against project root using `Path.relative_to()`
- Paths outside project directory are rejected

## Configuration

Environment variables (from `.env.agent.secret` and `.env.docker.secret`):

| Variable | File | Description |
|----------|------|-------------|
| `LLM_API_KEY` | `.env.agent.secret` | API key for LLM provider |
| `LLM_API_BASE` | `.env.agent.secret` | Base URL of LLM API |
| `LLM_MODEL` | `.env.agent.secret` | Model name |
| `LMS_API_KEY` | `.env.docker.secret` | Backend API key |
| `AGENT_API_BASE_URL` | Environment/`.env.docker.secret` | Backend base URL (default: `http://localhost:42002`) |

## Dependencies

- `httpx`: HTTP client for API calls (both LLM and backend)
- `sys`: Command-line argument parsing
- `json`: JSON serialization/deserialization
- `os`: Environment variable access
- `pathlib`: Path manipulation and security validation

## Lessons Learned

### Environment Variable Loading

Initially, I only loaded `.env.agent.secret`. However, the `LMS_API_KEY` for backend authentication is stored in `.env.docker.secret`. The solution was to load both files, with `.env.agent.secret` taking precedence for any conflicts (using `os.environ.setdefault()`).

### Handling null Content

The LLM sometimes returns `content: null` (not missing) when making tool calls. Using `msg.get("content", "")` doesn't handle this case because the key exists with value `null`. The fix was to use `(msg.get("content") or "")` which correctly handles both missing and null values.

### Tool Description Clarity

The LLM needs clear guidance on when to use each tool. The initial system prompt was too vague, causing the agent to use `read_file` for questions that required live API data. Adding explicit examples and a decision tree in the system prompt significantly improved tool selection accuracy.

### Error Handling in query_api

The `query_api` tool must handle various error scenarios gracefully:
- Connection refused (backend not running)
- 401 Unauthorized (missing/wrong API key)
- Invalid JSON responses
- Network timeouts

Each error is caught and returned as a structured JSON response so the LLM can understand what went wrong and potentially retry or explain the issue to the user.

## Benchmark Performance

The agent is tested against 10 local questions plus additional hidden questions from the autochecker. The benchmark covers:
- Wiki lookup questions (use `read_file`)
- Source code questions (use `read_file`)
- Directory listing questions (use `list_files`)
- Data-dependent questions (use `query_api`)
- API behavior questions (use `query_api`)
- Bug diagnosis questions (use `query_api` → `read_file`)
- Reasoning questions (LLM judge with rubric)

Final eval score: _/10 (to be filled after running the benchmark)
