#!/usr/bin/env python3
"""CLI agent that calls an LLM with tools and returns a JSON response."""

import json
import os
import sys
from pathlib import Path

import httpx

# Maximum tool calls per question
MAX_TOOL_CALLS = 10


def load_env() -> None:
    """Load environment variables from .env.agent.secret and .env.docker.secret."""
    # Load from both env files, with .env.agent.secret taking precedence
    env_files = [
        os.path.join(os.path.dirname(__file__), ".env.docker.secret"),
        os.path.join(os.path.dirname(__file__), ".env.agent.secret"),
    ]
    
    for env_file in env_files:
        if os.path.exists(env_file):
            with open(env_file) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, value = line.split("=", 1)
                        os.environ.setdefault(key.strip(), value.strip())


def get_project_root() -> Path:
    """Get the project root directory."""
    return Path(__file__).parent.resolve()


def validate_path(path: str) -> tuple[bool, str]:
    """
    Validate that a path is within the project directory.
    
    Returns (True, resolved_path) if valid, (False, error_message) if invalid.
    """
    project_root = get_project_root()
    
    # Resolve the path (handles ../ and normalizes)
    if os.path.isabs(path):
        resolved = Path(path).resolve()
    else:
        resolved = (project_root / path).resolve()
    
    # Check if the resolved path is within project root
    try:
        resolved.relative_to(project_root)
        return True, str(resolved)
    except ValueError:
        return False, f"Error: Path '{path}' is outside project directory"


def read_file(path: str) -> str:
    """
    Read a file from the project repository.
    
    Args:
        path: Relative path from project root.
    
    Returns:
        File contents as a string, or an error message.
    """
    valid, result = validate_path(path)
    if not valid:
        return result
    
    file_path = Path(result)
    
    if not file_path.exists():
        return f"Error: File '{path}' does not exist"
    
    if not file_path.is_file():
        return f"Error: '{path}' is not a file"
    
    try:
        return file_path.read_text()
    except Exception as e:
        return f"Error reading file: {e}"


def list_files(path: str) -> str:
    """
    List files and directories at a given path.

    Args:
        path: Relative directory path from project root.

    Returns:
        Newline-separated listing of entries, or an error message.
    """
    valid, result = validate_path(path)
    if not valid:
        return result

    dir_path = Path(result)

    if not dir_path.exists():
        return f"Error: Directory '{path}' does not exist"

    if not dir_path.is_dir():
        return f"Error: '{path}' is not a directory"

    try:
        entries = sorted(dir_path.iterdir())
        return "\n".join(entry.name for entry in entries)
    except Exception as e:
        return f"Error listing directory: {e}"


def query_api(method: str, path: str, body: str | None = None) -> str:
    """
    Call the backend API with the given method and path.

    Args:
        method: HTTP method (GET, POST, PUT, DELETE, PATCH)
        path: API endpoint path (e.g., '/items/', '/analytics/completion-rate')
        body: Optional JSON request body for POST/PUT/PATCH requests

    Returns:
        JSON string with status_code and body, or an error message.
    """
    api_base = os.environ.get("AGENT_API_BASE_URL", "http://localhost:42002")
    lms_api_key = os.environ.get("LMS_API_KEY", "")

    url = f"{api_base.rstrip('/')}{path}"
    headers = {
        "Content-Type": "application/json",
    }
    
    # Add authentication header if LMS_API_KEY is available
    if lms_api_key:
        headers["Authorization"] = f"Bearer {lms_api_key}"

    try:
        with httpx.Client(timeout=30.0) as client:
            if method.upper() == "GET":
                response = client.get(url, headers=headers)
            elif method.upper() == "POST":
                response = client.post(url, headers=headers, json=json.loads(body) if body else None)
            elif method.upper() == "PUT":
                response = client.put(url, headers=headers, json=json.loads(body) if body else None)
            elif method.upper() == "DELETE":
                response = client.delete(url, headers=headers)
            elif method.upper() == "PATCH":
                response = client.patch(url, headers=headers, json=json.loads(body) if body else None)
            else:
                return json.dumps({
                    "status_code": 400,
                    "body": {"error": f"Unsupported HTTP method: {method}"}
                })

            # Try to parse response body as JSON
            try:
                response_body = response.json()
            except (json.JSONDecodeError, ValueError):
                response_body = response.text

            return json.dumps({
                "status_code": response.status_code,
                "body": response_body
            })
    except httpx.ConnectError as e:
        return json.dumps({
            "status_code": 0,
            "body": {"error": f"Cannot connect to API at {url}: {e}"}
        })
    except Exception as e:
        return json.dumps({
            "status_code": 0,
            "body": {"error": str(e)}
        })


# Tool definitions for function calling
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the contents of a file from the project repository",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path from project root (e.g., 'wiki/git-workflow.md')"
                    }
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files and directories in a given path",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative directory path from project root (e.g., 'wiki')"
                    }
                },
                "required": ["path"]
            }
        }
    },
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
                        "description": "HTTP method (GET, POST, PUT, DELETE, PATCH)",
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
]

# Map function names to actual implementations
TOOL_FUNCTIONS = {
    "read_file": read_file,
    "list_files": list_files,
    "query_api": query_api,
}


def call_llm(messages: list[dict], tools: list[dict] | None = None) -> dict:
    """
    Call the LLM API and return the response.
    
    Args:
        messages: List of message dicts with 'role' and 'content'
        tools: Optional list of tool definitions for function calling
    
    Returns:
        Parsed response data from the LLM
    """
    api_base = os.environ["LLM_API_BASE"]
    api_key = os.environ["LLM_API_KEY"]
    model = os.environ["LLM_MODEL"]

    url = f"{api_base}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    
    payload: dict = {
        "model": model,
        "messages": messages,
    }
    
    if tools:
        payload["tools"] = tools

    with httpx.Client(timeout=60.0) as client:
        response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        return response.json()


def execute_tool(tool_call: dict) -> str:
    """
    Execute a tool call and return the result.
    
    Args:
        tool_call: Dict with 'function' containing 'name' and 'arguments'
    
    Returns:
        Result of the tool execution as a string
    """
    function = tool_call["function"]
    name = function["name"]
    arguments = json.loads(function["arguments"])
    
    if name not in TOOL_FUNCTIONS:
        return f"Error: Unknown tool '{name}'"
    
    tool_func = TOOL_FUNCTIONS[name]
    
    try:
        return tool_func(**arguments)
    except Exception as e:
        return f"Error executing {name}: {e}"


def run_agentic_loop(question: str) -> tuple[str, str, list[dict]]:
    """
    Run the agentic loop: ask LLM, execute tools, repeat until answer.

    Args:
        question: The user's question

    Returns:
        Tuple of (answer, source, tool_calls_list)
    """
    # System prompt to guide the LLM on tool selection
    system_prompt = """You are a helpful assistant that answers questions using available tools.

You have access to three tools:
1. list_files - List files in a directory
2. read_file - Read the contents of a file from the project repository
3. query_api - Call the backend API to fetch data or perform operations

Tool selection guide:
- Use `list_files` to discover files in a directory (e.g., wiki/, backend/app/routers/)
- Use `read_file` to read file contents (wiki documentation, source code, config files like docker-compose.yml)
- Use `query_api` to query the running backend API for:
  - Database contents (item counts, learner data, scores)
  - API behavior (status codes, responses, error messages)
  - Runtime analytics (completion rates, pass rates, top learners)
  - Questions about what the API returns when you make a request

For wiki/documentation questions: use list_files to explore, then read_file to get details
For source code questions: use read_file directly on the code path
For live data, API behavior, or runtime questions: use query_api

When using query_api:
- Use GET for fetching data
- Use POST/PUT/DELETE for modifying data
- The path should start with / (e.g., '/items/', '/analytics/completion-rate')

Format your final answer clearly. For file-based answers, include the source as: filepath.md#section-name

Limit: Do not make more than 10 tool calls."""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question},
    ]
    
    tool_calls_log: list[dict] = []
    source = ""
    
    for iteration in range(MAX_TOOL_CALLS):
        print(f"Iteration {iteration + 1}/{MAX_TOOL_CALLS}", file=sys.stderr)
        
        response = call_llm(messages, tools=TOOLS)
        choice = response["choices"][0]
        message = choice["message"]
        
        # Check if LLM wants to call tools
        tool_calls = message.get("tool_calls")
        
        if not tool_calls:
            # No tool calls - LLM provided final answer
            # Use (content or "") to handle case where content is null (not missing)
            answer = message.get("content") or ""
            
            # Try to extract source from the answer
            # Look for patterns like "wiki/file.md#section" or "filepath.md#section"
            import re
            source_match = re.search(r'(\w+(?:/[\w-]+)*\.md(?:#[\w-]+)?)', answer)
            if source_match:
                source = source_match.group(1)
                if not source.startswith('wiki/'):
                    source = f"wiki/{source}"
            
            return answer, source, tool_calls_log
        
        # Execute tool calls
        for tool_call in tool_calls:
            func = tool_call["function"]
            name = func["name"]
            arguments = func["arguments"]
            
            print(f"Executing tool: {name}({arguments})", file=sys.stderr)
            
            result = execute_tool(tool_call)
            
            # Log the tool call
            tool_calls_log.append({
                "tool": name,
                "args": json.loads(arguments),
                "result": result,
            })
            
            # Add the tool call and result to messages
            messages.append({
                "role": "assistant",
                "content": None,
                "tool_calls": [tool_call],
            })
            
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call["id"],
                "content": result,
            })
    
    # Max iterations reached
    return "Reached maximum tool calls limit. Here's what I found so far.", source, tool_calls_log


def main() -> int:
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: uv run agent.py <question>", file=sys.stderr)
        return 1

    load_env()
    question = sys.argv[1]

    print(f"Asking: {question}", file=sys.stderr)

    answer, source, tool_calls = run_agentic_loop(question)

    output = {
        "answer": answer,
        "source": source,
        "tool_calls": tool_calls,
    }
    print(json.dumps(output))

    return 0


if __name__ == "__main__":
    sys.exit(main())
