"""LangGraph-specific checks. The shared behaviour is covered in test_agent.py, which runs on both runtimes."""

import json

import httpx

from app.agent import TOOLS
from app.langgraph_agent import run_langgraph_agent
from app.models import OpenAICompatibleModel

SCRIPT = {"language": "bash", "code": "mcp-call notes list_notes"}


async def test_openai_compatible_model_through_the_graph(sandbox):
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        if len(sent) == 1:
            call = {"id": "call_a", "type": "function", "function": {"name": "run_in_sandbox", "arguments": json.dumps(SCRIPT)}}
            message = {"role": "assistant", "content": None, "tool_calls": [call]}
        else:
            message = {"role": "assistant", "content": "You have one note."}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    model = OpenAICompatibleModel("https://llm.example/v1", "some-model", transport=httpx.MockTransport(handler))
    events = [e async for e in run_langgraph_agent([{"role": "user", "content": "notes?"}], model, sandbox)]

    assert [e["type"] for e in events] == ["tool_call", "tool_result", "assistant"]
    assert sandbox.calls == [(SCRIPT["language"], SCRIPT["code"])]
    assert events[-1] == {"type": "assistant", "text": "You have one note.", "final": True}

    # The model sees the same tool in both runtimes.
    tool = sent[0]["tools"][0]["function"]
    expected = TOOLS[0]["function"]
    assert tool["name"] == expected["name"]
    assert tool["description"] == expected["description"]
    assert tool["parameters"]["properties"]["language"]["enum"] == ["bash", "python"]
    assert set(tool["parameters"]["required"]) == {"language", "code"}

    # The second request carries the call and its result in OpenAI format.
    messages = sent[1]["messages"]
    assert messages[0]["role"] == "system"
    call = messages[-2]["tool_calls"][0]
    assert call["id"] == "call_a" and call["type"] == "function"
    assert json.loads(call["function"]["arguments"]) == SCRIPT
    assert messages[-1]["role"] == "tool" and messages[-1]["tool_call_id"] == "call_a"
    assert json.loads(messages[-1]["content"])["stdout"] == '[{"id": 1, "title": "Gateway idea"}]'
