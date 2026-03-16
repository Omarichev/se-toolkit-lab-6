# Task 3: The System Agent - Implementation Plan

## Overview

This task extends the Task 2 agent with a new `query_api` tool that allows the LLM to query the deployed backend API. The agent will answer three types of questions:
1. **Wiki questions** - Use `read_file`/`list_files` to read documentation
2. **System facts** - Use `read_file` on source code or `query_api` for runtime info
3. **Data-dependent queries** - Use `query_api` to fetch live data from the backend

## Tool Schema Design

### query_api Tool

```json
{
  "type": "function",
  "function": {
    "name": "query_api",
    "description": "Call the backend API to fetch data or perform operations. Use for questions about database contents, API behavior, status codes, or runtime system state.",
    "parameters": {
      "type": "object",
      "properties": {
        "method": {
          "type": "string",
          "description": "HTTP method (GET, POST, PUT, DELETE, etc.)",
          "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"]
        },
        "path": {
          "type": "string",
          "description": "API endpoint path, e.g., '/items/', '/analytics/completion-rate'"
        },
        "body": {
          "type": "string",
          "description": "Optional JSON request body for POST/PUT/PATCH requests"
        }
      },
      "required": ["method", "path"]
    }
  }
}
```

## Authentication

The `query_api` tool must authenticate with the backend using `LMS_API_KEY`:
- Read from `.env.docker.secret` (or environment variable)
- Include in request headers as `Authorization: Bearer <LMS_API_KEY>`
- This is different from `LLM_API_KEY` which authenticates with the LLM provider

## Environment Variables

The agent will read these from environment (not hardcoded):

| Variable | Purpose | Default |
|----------|---------|---------|
| `LLM_API_KEY` | LLM provider API key | - |
| `LLM_API_BASE` | LLM API endpoint URL | - |
| `LLM_MODEL` | Model name | - |
| `LMS_API_KEY` | Backend API key for query_api | - |
| `AGENT_API_BASE_URL` | Backend base URL | `http://localhost:42002` |

## System Prompt Update

The system prompt will guide the LLM on tool selection:

```
You are a helpful assistant that answers questions using available tools.

Tool selection guide:
1. Use `list_files` to discover files in a directory (e.g., wiki/, backend/app/routers/)
2. Use `read_file` to read file contents (wiki documentation, source code, config files)
3. Use `query_api` to query the running backend API for:
   - Database contents (item counts, learner data)
   - API behavior (status codes, responses)
   - Runtime analytics (completion rates, scores)

For wiki/documentation questions: use list_files → read_file
For source code questions: use read_file directly on the code path
For live data or API behavior questions: use query_api

Always explain your reasoning and cite sources.
```

## Implementation Steps

1. **Add environment variable loading for LMS_API_KEY**
   - Extend `load_env()` to also load `.env.docker.secret`
   - Or load both files, with `.env.agent.secret` taking precedence for conflicts

2. **Add query_api function implementation**
   - Use `httpx` to make HTTP requests
   - Build URL from `AGENT_API_BASE_URL` + path
   - Add `Authorization: Bearer {LMS_API_KEY}` header
   - Return JSON string with `status_code` and `body`

3. **Add query_api to TOOLS schema**
   - Add the function schema to the `TOOLS` list
   - Add function mapping to `TOOL_FUNCTIONS` dict

4. **Update system prompt**
   - Expand to cover all three tool types
   - Provide clear guidance on when to use each

5. **Handle content: null edge case**
   - Use `(msg.get("content") or "")` instead of `msg.get("content", "")`

## Testing Strategy

### Manual Testing
1. Start the backend: `docker compose up -d`
2. Test query_api directly: `uv run agent.py "How many items are in the database?"`
3. Verify the tool is called and returns correct data

### Benchmark Testing
Run `uv run run_eval.py` and iterate:
- If agent doesn't use the right tool → improve system prompt/tool description
- If tool returns error → fix the implementation
- If answer is wrong → check the tool output and LLM reasoning

### Regression Tests
Add 2 new tests to `test_agent.py`:
1. Test that `"What framework does the backend use?"` uses `read_file`
2. Test that `"How many items are in the database?"` uses `query_api`

## Expected Failures and Fixes

| Failure | Likely Cause | Fix |
|---------|--------------|-----|
| Agent doesn't call query_api for data questions | System prompt unclear | Clarify when to use query_api |
| 401 Unauthorized from API | Missing/wrong LMS_API_KEY | Check env loading |
| Connection refused | Wrong AGENT_API_BASE_URL | Default to http://localhost:42002 |
| Agent loops on same tool call | LLM doesn't understand result | Improve result formatting |
| AttributeError on content: null | Using wrong dict access pattern | Use `(msg.get("content") or "")` |

## Benchmark Results (to be filled after first run)

**Note:** Docker is not available in the current WSL environment. To run the benchmark:

1. Open Docker Desktop and enable WSL integration for this distro
2. Start the backend: `docker compose up -d`
3. Wait for the backend to be ready (check `docker ps`)
4. Run the benchmark: `uv run run_eval.py`

Initial score: _/10 (pending Docker setup)

First failures:
- [ ] Question X: [reason]
- [ ] Question Y: [reason]

Iteration strategy:
1. Fix highest-priority failure first
2. Re-run benchmark
3. Document each fix in AGENT.md

## Implementation Status

All code changes are complete:
- [x] `query_api` tool function implemented with authentication
- [x] `query_api` tool schema added to TOOLS
- [x] `TOOL_FUNCTIONS` mapping updated
- [x] System prompt updated with tool selection guidance
- [x] Environment variable loading from both `.env.agent.secret` and `.env.docker.secret`
- [x] `content: null` handling fix applied
- [x] 2 regression tests added to `test_agent.py`
- [x] `AGENT.md` documentation updated (200+ words)

## Lessons Learned (from implementation)

### Environment Variable Loading
The `LMS_API_KEY` for backend authentication is stored in `.env.docker.secret`, not `.env.agent.secret`. The solution was to load both files in order, with `.env.agent.secret` taking precedence for any conflicts (using `os.environ.setdefault()`).

### Handling null Content
The LLM sometimes returns `content: null` (not missing) when making tool calls. Using `msg.get("content", "")` doesn't handle this case because the key exists with value `null`. The fix was to use `(msg.get("content") or "")` which correctly handles both missing and null values.

### Tool Description Clarity
The system prompt needs explicit guidance on when to use each tool. I added a decision tree with examples:
- Wiki/documentation questions → `list_files` → `read_file`
- Source code questions → `read_file`
- Live data/API behavior questions → `query_api`

### Error Handling in query_api
The `query_api` tool handles various error scenarios gracefully:
- Connection refused (backend not running)
- 401 Unauthorized (missing/wrong API key)
- Invalid JSON responses
- Network timeouts

Each error is returned as a structured JSON response so the LLM can understand what went wrong.
