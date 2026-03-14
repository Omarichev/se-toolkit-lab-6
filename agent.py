#!/usr/bin/env python3
"""CLI agent that calls an LLM and returns a JSON response."""

import json
import os
import sys

import httpx


def load_env() -> None:
    """Load environment variables from .env.agent.secret."""
    env_file = os.path.join(os.path.dirname(__file__), ".env.agent.secret")
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip())


def call_llm(question: str) -> str:
    """Call the LLM API and return the answer."""
    api_base = os.environ["LLM_API_BASE"]
    api_key = os.environ["LLM_API_KEY"]
    model = os.environ["LLM_MODEL"]

    url = f"{api_base}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": question}],
    }

    with httpx.Client(timeout=60.0) as client:
        response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


def main() -> int:
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: uv run agent.py <question>", file=sys.stderr)
        return 1

    load_env()
    question = sys.argv[1]

    print(f"Asking: {question}", file=sys.stderr)

    answer = call_llm(question)

    output = {"answer": answer, "tool_calls": []}
    print(json.dumps(output))

    return 0


if __name__ == "__main__":
    sys.exit(main())
