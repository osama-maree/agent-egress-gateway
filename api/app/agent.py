"""The agent loop.

The model gets one tool, run_in_sandbox. Each call runs a script in the
sandbox container and the output goes back to the model, until it answers in
plain text or runs out of steps. Everything that happens is yielded as an
event so the UI can show it as it happens.
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator

from .models import ChatModel, Message, ModelError
from .sandbox import RunResult, Sandbox

UPSTREAMS = [
    {
        "host": "github",
        "description": "GitHub REST API, read-only (GET). Example: curl -s http://github/users/octocat",
    },
    {
        "host": "notes",
        "description": (
            "Notes MCP server. Run `mcp-call notes --list` to see its tools, "
            "then `mcp-call notes <tool> '<json arguments>'`."
        ),
    },
]

SYSTEM_PROMPT = """You help the user by running code in an isolated Linux sandbox.

The sandbox has python3, curl and a helper called mcp-call. It has no internet
access and no credentials. Outbound HTTP works only for these hostnames, which
lead to a gateway that adds authentication on the way out:

{upstreams}

You do not have any tokens or API keys and should not try to add them; the
gateway does that. Use the run_in_sandbox tool to run code, read the output,
then answer the user briefly. If the gateway blocks a request, say so plainly."""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_in_sandbox",
            "description": "Run a bash or python script in the sandbox. Returns exit code, stdout and stderr.",
            "parameters": {
                "type": "object",
                "properties": {
                    "language": {"type": "string", "enum": ["bash", "python"]},
                    "code": {"type": "string", "description": "The script to run."},
                },
                "required": ["language", "code"],
            },
        },
    }
]

AgentEvent = dict[str, Any]


def system_prompt() -> str:
    lines = "\n".join(f"- http://{u['host']}: {u['description']}" for u in UPSTREAMS)
    return SYSTEM_PROMPT.format(upstreams=lines)


async def run_agent(
    history: list[Message],
    model: ChatModel,
    sandbox: Sandbox,
    max_steps: int = 6,
) -> AsyncIterator[AgentEvent]:
    messages: list[Message] = [{"role": "system", "content": system_prompt()}, *history]

    for _ in range(max_steps):
        try:
            turn = await model.complete(messages, TOOLS)
        except ModelError as exc:
            yield {"type": "error", "message": str(exc)}
            return

        if not turn.tool_calls:
            yield {"type": "assistant", "text": turn.content or "", "final": True}
            return

        if turn.content:
            yield {"type": "assistant", "text": turn.content, "final": False}
        messages.append(
            {
                "role": "assistant",
                "content": turn.content,
                "tool_calls": [
                    {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                    for c in turn.tool_calls
                ],
            }
        )

        for call in turn.tool_calls:
            parsed = _parse_call(call.name, call.arguments)
            if isinstance(parsed, RunResult):
                result = parsed
            else:
                language, code = parsed
                yield {"type": "tool_call", "id": call.id, "language": language, "code": code}
                result = await sandbox.run(language, code)
            yield _result_event(call.id, result)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result.for_model()})

    yield {
        "type": "assistant",
        "text": f"I stopped after {max_steps} steps without reaching an answer.",
        "final": True,
    }


def _parse_call(name: str, raw_arguments: str) -> tuple[str, str] | RunResult:
    """Return (language, code), or a failed RunResult to send back to the model."""
    if name != "run_in_sandbox":
        return RunResult(2, "", f"unknown tool '{name}'", 0)
    try:
        arguments = json.loads(raw_arguments)
        return str(arguments["language"]), str(arguments["code"])
    except (ValueError, KeyError, TypeError):
        return RunResult(2, "", "arguments must be JSON with 'language' and 'code'", 0)


def _result_event(call_id: str, result: RunResult) -> AgentEvent:
    return {
        "type": "tool_result",
        "id": call_id,
        "exit_code": result.exit_code,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "duration_ms": result.duration_ms,
        "timed_out": result.timed_out,
    }
