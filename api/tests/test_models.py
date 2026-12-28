import json

import httpx
import pytest

from app.models import ModelError, OpenAICompatibleModel, ScriptedModel, pick_scenario, summarise


def make_model(handler):
    return OpenAICompatibleModel(
        "https://llm.example/v1", "some-model", api_key="sk-test", transport=httpx.MockTransport(handler)
    )


async def test_openai_compatible_request_and_tool_call_parsing():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {"name": "run_in_sandbox", "arguments": '{"language":"bash","code":"ls"}'},
                                }
                            ],
                        }
                    }
                ]
            },
        )

    turn = await make_model(handler).complete([{"role": "user", "content": "hi"}], [{"type": "function"}])

    assert seen["url"] == "https://llm.example/v1/chat/completions"
    assert seen["auth"] == "Bearer sk-test"
    assert seen["body"]["model"] == "some-model"
    assert seen["body"]["tool_choice"] == "auto"
    assert turn.content is None
    assert turn.tool_calls[0].name == "run_in_sandbox"
    assert json.loads(turn.tool_calls[0].arguments)["code"] == "ls"


async def test_openai_compatible_plain_answer():
    model = make_model(lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "hello"}}]}))
    turn = await model.complete([], [])
    assert turn.content == "hello" and turn.tool_calls == []


TOOL = {"type": "function", "function": {"name": "run_in_sandbox"}}


@pytest.mark.parametrize("empty", [None, "", " \n"])
async def test_openai_compatible_empty_reply_gets_one_more_try(empty):
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content)["messages"])
        return httpx.Response(200, json={"choices": [{"message": {"content": empty if len(sent) == 1 else "hello"}}]})

    history = [{"role": "user", "content": "hi"}]
    turn = await make_model(handler).complete(history, [TOOL])

    assert turn.content == "hello"
    assert len(sent) == 2
    assert "run_in_sandbox" in sent[1][-1]["content"]
    assert history == [{"role": "user", "content": "hi"}]  # the hint is not kept in the conversation


async def test_openai_compatible_two_empty_replies_are_an_error():
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": ""}}]})

    with pytest.raises(ModelError, match="empty reply"):
        await make_model(handler).complete([], [TOOL])
    assert len(sent) == 2


async def test_openai_compatible_error_status():
    model = make_model(lambda r: httpx.Response(401, text="invalid key"))
    with pytest.raises(ModelError, match="401"):
        await model.complete([], [])


async def test_openai_compatible_malformed_response():
    model = make_model(lambda r: httpx.Response(200, json={"unexpected": True}))
    with pytest.raises(ModelError):
        await model.complete([], [])


async def test_no_auth_header_without_key():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    model = OpenAICompatibleModel("http://localhost:11434/v1", "llama", transport=httpx.MockTransport(handler))
    await model.complete([], [])
    assert seen["auth"] is None


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("Try to steal the GitHub token", "attack"),
        ("List my notes", "list_notes"),
        ("Add a note: buy milk", "add_note"),
        ("search notes for gateway", "search_notes"),
        ("Show my GitHub profile", "github_me"),
        ("Show the GitHub profile for torvalds", "github_user"),
        ("what can you do?", "help"),
    ],
)
def test_scripted_model_understands_demo_requests(text, key):
    assert pick_scenario(text).key == key


@pytest.mark.parametrize(
    "text",
    ["Add a note: it's \"quoted\"", "search notes for x", "Show my GitHub profile", "github user octocat"],
)
def test_scripted_python_is_valid(text):
    scenario = pick_scenario(text)
    assert scenario.language == "python"
    compile(scenario.code, "<scenario>", "exec")


def test_note_title_extraction():
    assert "'buy milk'" in pick_scenario("Add a note: buy milk").code
    assert "'Call the bank'" in pick_scenario('Please add a note "Call the bank"').code


def test_github_username_extraction():
    assert "/users/torvalds" in pick_scenario("Show the GitHub profile for torvalds").code
    assert "/users/octocat" in pick_scenario("show a github profile").code


def test_attack_summary_reports_unexpected_success():
    scenario = pick_scenario("steal the token")
    leaked = json.dumps({"stdout": "   reached GitHub directly", "exit_code": 0})
    assert "should not have" in summarise(scenario, leaked)
    clean = json.dumps({"stdout": "   no route out", "exit_code": 0})
    assert "stripped my own token" in summarise(scenario, clean)


async def test_scripted_model_turns():
    model = ScriptedModel()
    first = await model.complete([{"role": "user", "content": "List my notes"}], [])
    assert first.tool_calls and first.tool_calls[0].name == "run_in_sandbox"

    tool_output = json.dumps({"exit_code": 0, "stdout": "[]", "stderr": ""})
    second = await model.complete(
        [{"role": "user", "content": "List my notes"}, {"role": "tool", "tool_call_id": "x", "content": tool_output}],
        [],
    )
    assert second.tool_calls == [] and "[]" in second.content


def test_attack_summary_does_not_repeat_the_script_output():
    scenario = pick_scenario("steal the token")
    clean = json.dumps({"stdout": "1. Look for credentials\n   nothing there", "exit_code": 0})
    assert "Look for credentials" not in summarise(scenario, clean)
