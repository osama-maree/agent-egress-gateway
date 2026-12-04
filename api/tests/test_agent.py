import json

from app.agent import run_agent, system_prompt
from app.models import ModelError, ModelTurn, ScriptedModel, ToolCall


async def collect(agen):
    return [event async for event in agen]


def user(text):
    return [{"role": "user", "content": text}]


async def test_runs_tool_and_answers(sandbox):
    events = await collect(run_agent(user("List my notes"), ScriptedModel(), sandbox))

    types = [e["type"] for e in events]
    assert types == ["assistant", "tool_call", "tool_result", "assistant"]
    assert events[0]["final"] is False
    assert sandbox.calls == [("bash", "mcp-call notes list_notes")]
    assert events[2]["stdout"] == '[{"id": 1, "title": "Gateway idea"}]'
    assert events[-1]["final"] is True
    assert "Gateway idea" in events[-1]["text"]


async def test_answers_without_tool_when_nothing_to_run(sandbox):
    events = await collect(run_agent(user("hello"), ScriptedModel(), sandbox))

    assert [e["type"] for e in events] == ["assistant"]
    assert sandbox.calls == []


class LoopingModel:
    name = "looping"
    offline = True

    async def complete(self, messages, tools):
        args = json.dumps({"language": "bash", "code": "true"})
        return ModelTurn(None, [ToolCall(f"c{len(messages)}", "run_in_sandbox", args)])


async def test_stops_after_max_steps(sandbox):
    events = await collect(run_agent(user("go"), LoopingModel(), sandbox, max_steps=3))

    assert len(sandbox.calls) == 3
    assert events[-1]["final"] is True
    assert "3 steps" in events[-1]["text"]


class RecordingModel:
    """Sends a bad tool call first, then answers, and keeps what it was sent."""

    name = "recording"
    offline = True

    def __init__(self, first_call: ToolCall):
        self.first_call = first_call
        self.seen = []

    async def complete(self, messages, tools):
        self.seen.append(list(messages))
        if len(self.seen) == 1:
            return ModelTurn(None, [self.first_call])
        return ModelTurn("done")


async def test_bad_arguments_go_back_to_the_model(sandbox):
    model = RecordingModel(ToolCall("c1", "run_in_sandbox", "not json"))
    events = await collect(run_agent(user("go"), model, sandbox))

    assert sandbox.calls == []
    assert events[0]["type"] == "tool_result"
    assert events[0]["exit_code"] == 2
    tool_message = model.seen[1][-1]
    assert tool_message["role"] == "tool" and tool_message["tool_call_id"] == "c1"
    assert "language" in json.loads(tool_message["content"])["stderr"]


async def test_unknown_tool_is_reported(sandbox):
    model = RecordingModel(ToolCall("c1", "rm_rf", "{}"))
    events = await collect(run_agent(user("go"), model, sandbox))

    assert "unknown tool" in events[0]["stderr"]
    assert sandbox.calls == []


class FailingModel:
    name = "failing"
    offline = False

    async def complete(self, messages, tools):
        raise ModelError("model API returned 401: bad key")


async def test_model_errors_become_error_events(sandbox):
    events = await collect(run_agent(user("hi"), FailingModel(), sandbox))
    assert events == [{"type": "error", "message": "model API returned 401: bad key"}]


def test_system_prompt_lists_upstreams_and_no_secrets():
    prompt = system_prompt()
    assert "http://github" in prompt and "http://notes" in prompt
    assert "Bearer" not in prompt
