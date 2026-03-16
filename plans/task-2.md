# Task 2: Tools and Agentic Loop

## Implementation Plan

### 1. Tool Definitions

Two tools will be implemented as Python functions:

**`read_file(path: str) -> str`**
- Reads file contents from the project repository
- Validates path security (no ../ traversal outside project)
- Returns file contents or error message

**`list_files(path: str) -> str`**
- Lists files and directories at a given path
- Validates path security
- Returns newline-separated entry names or error message

### 2. Path Security

All paths will be validated using:
```python
def validate_path(path: str) -> tuple[bool, str]:
    project_root = Path(__file__).parent.resolve()
    resolved = (project_root / path).resolve()
    try:
        resolved.relative_to(project_root)
        return True, str(resolved)
    except ValueError:
        return False, "Path outside project directory"
```

This prevents directory traversal attacks by:
- Resolving all paths to absolute paths
- Checking if resolved path is within project root
- Rejecting any path that escapes the project boundary

### 3. Function Calling Schema

Tools will be registered as OpenAI-compatible function schemas:
```python
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read file contents",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"]
            }
        }
    },
    # ... list_files schema
]
```

### 4. Agentic Loop

The main loop will:
1. Send user question + system prompt + tool schemas to LLM
2. Parse response:
   - If `tool_calls` present → execute each tool, append results as `tool` messages
   - If no `tool_calls` → extract answer and source, return JSON
3. Repeat until answer received or max 10 calls reached

```python
def run_agentic_loop(question: str):
    messages = [system_prompt, user_question]
    tool_calls_log = []
    
    for iteration in range(MAX_TOOL_CALLS):
        response = call_llm(messages, tools=TOOLS)
        tool_calls = response.tool_calls
        
        if not tool_calls:
            return response.content, extract_source(), tool_calls_log
        
        for tool_call in tool_calls:
            result = execute_tool(tool_call)
            tool_calls_log.append({...})
            messages.append_tool_result(tool_call.id, result)
```

### 5. System Prompt Strategy

The system prompt will instruct the LLM to:
1. First use `list_files` to discover wiki files
2. Then use `read_file` to find relevant content
3. Provide answer with source reference (`file.md#section`)
4. Limit to 10 tool calls maximum

### 6. Output Format

```json
{
  "answer": "The answer text",
  "source": "wiki/git-workflow.md#resolving-merge-conflicts",
  "tool_calls": [
    {"tool": "list_files", "args": {"path": "wiki"}, "result": "..."},
    {"tool": "read_file", "args": {"path": "wiki/git-workflow.md"}, "result": "..."}
  ]
}
```

### 7. Tests

Two regression tests:
1. **Wiki question test**: Ask "How do you resolve a merge conflict?" → expects `read_file` in tool_calls, `git-workflow.md` in source
2. **Directory listing test**: Ask "What files are in the wiki?" → expects `list_files` in tool_calls

### 8. Error Handling

- Timeout after 60 seconds
- Path validation errors returned as error messages
- Unknown tools return error message
- Max iterations reached returns partial results
