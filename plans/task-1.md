# Task 1: Call an LLM from Code

## LLM Provider and Model

- **Provider**: Qwen Code API (self-hosted on VM)
- **Model**: `coder-model` (Qwen 3.5 Plus)
- **API Endpoint**: `http://10.93.25.174:42005/v1/chat/completions`
- **Authentication**: Bearer token via `LLM_API_KEY` environment variable

## Agent Structure

### Input
- Single command-line argument: the user's question
- Example: `uv run agent.py "What is 2+2?"`

### Processing Flow
1. Parse command-line argument using `sys.argv`
2. Load LLM configuration from `.env.agent.secret`:
   - `LLM_API_KEY` - API key
   - `LLM_API_BASE` - API base URL
   - `LLM_MODEL` - model name
3. Build HTTP POST request to `/v1/chat/completions`:
   ```json
   {
     "model": "coder-model",
     "messages": [{"role": "user", "content": "<user question>"}]
   }
   ```
4. Send request using `httpx` client
5. Parse JSON response and extract `choices[0].message.content`

### Output
- Single JSON line to stdout:
  ```json
  {"answer": "<LLM response>", "tool_calls": []}
  ```
- All debug/progress output goes to stderr
- Exit code 0 on success

### Error Handling
- Timeout after 60 seconds
- Exit with error code if API call fails
- Print errors to stderr

## Dependencies
- `httpx` - HTTP client (already in pyproject.toml)
- `sys` - command-line argument parsing (stdlib)
- `json` - JSON parsing (stdlib)
- `os` - environment variables (stdlib)
