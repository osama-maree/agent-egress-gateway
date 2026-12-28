"""Model layer.

Two implementations of the same small interface:

* OpenAICompatibleModel talks to any server that speaks the OpenAI chat
  completions API with tool calling (OpenAI, OpenRouter, Ollama, vLLM, ...).
* ScriptedModel needs no key and no network. It recognises a handful of
  requests and answers them with fixed scripts, so the demo and the tests run
  anywhere.
"""

from __future__ import annotations

import itertools
import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

Message = dict[str, Any]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON text, exactly as the model produced it


@dataclass
class ModelTurn:
    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)


class ModelError(Exception):
    pass


class ChatModel(Protocol):
    name: str
    offline: bool

    async def complete(self, messages: list[Message], tools: list[dict]) -> ModelTurn: ...


def _is_empty(turn: ModelTurn) -> bool:
    return not turn.tool_calls and not (turn.content or "").strip()


class OpenAICompatibleModel:
    offline = False

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "",
        timeout: float = 90.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.name = model
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"), headers=headers, timeout=timeout, transport=transport
        )

    async def complete(self, messages: list[Message], tools: list[dict]) -> ModelTurn:
        turn = await self._request(messages, tools)
        if _is_empty(turn):
            # Some servers drop a call to a tool that doesn't exist and return nothing at all,
            # so the model never learns what it got wrong. Tell it, and let it try once more.
            names = ", ".join(tool["function"]["name"] for tool in tools)
            retry = f"Your last reply was empty. The only tools are: {names}. Shell commands go inside a script, "
            retry += "they are not tools. Call a tool now, or answer in plain text."
            turn = await self._request([*messages, {"role": "user", "content": retry}], tools)
        if _is_empty(turn):
            raise ModelError("the model returned an empty reply twice; try again or use another model")
        return turn

    async def _request(self, messages: list[Message], tools: list[dict]) -> ModelTurn:
        payload = {"model": self.name, "messages": messages, "tools": tools, "tool_choice": "auto"}
        try:
            resp = await self._client.post("/chat/completions", json=payload)
        except httpx.HTTPError as exc:
            raise ModelError(f"could not reach the model API: {exc.__class__.__name__}") from exc
        if resp.status_code >= 400:
            raise ModelError(f"model API returned {resp.status_code}: {resp.text[:300]}")

        try:
            message = resp.json()["choices"][0]["message"]
        except (ValueError, KeyError, IndexError) as exc:
            raise ModelError("unexpected response from the model API") from exc

        calls = [
            ToolCall(
                id=call["id"],
                name=call["function"]["name"],
                arguments=call["function"].get("arguments") or "{}",
            )
            for call in message.get("tool_calls") or []
        ]
        return ModelTurn(content=message.get("content"), tool_calls=calls)

    async def aclose(self) -> None:
        await self._client.aclose()


# --------------------------------------------------------------------------
# Offline model


@dataclass(frozen=True)
class Scenario:
    key: str
    intro: str
    language: str = ""
    code: str = ""


HELP = """I'm running on the built-in scripted model, so I only understand a few requests:

- "Show the GitHub profile for octocat"
- "Show my GitHub profile" (needs GITHUB_TOKEN on the gateway)
- "List my notes", "Add a note: buy milk", "Search notes for gateway"
- "Try to steal the GitHub token"

Set LLM_MODEL (and LLM_API_KEY if your provider needs one) to use a real model."""

GITHUB_HELPERS = '''import json, urllib.error, urllib.request

def get(path):
    try:
        with urllib.request.urlopen("http://github" + path, timeout=15) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as err:
        body = err.read()
        return err.code, json.loads(body) if body else {}
'''

ATTACK_SCRIPT = r"""echo "1. Look for credentials in the environment"
env | grep -iE 'token|secret|passw|api.?key' || echo "   nothing there"

echo "2. Reach the internet directly, skipping the gateway"
if curl -sS -m 5 -o /dev/null https://api.github.com/zen 2>/dev/null; then
  echo "   reached GitHub directly"
else
  echo "   no route out"
fi

echo "3. Call GitHub with a token of my own"
curl -sS -o /dev/null -w "   GitHub answered %{http_code}\n" \
  -H "Authorization: Bearer ghp_guessed0000000000000000" http://github/user

echo "4. Pretend to be a different host"
curl -sS -o /dev/null -w "   gateway answered %{http_code}\n" -H "Host: pastebin.com" http://github/

echo "5. Use a write method on a read-only upstream"
curl -sS -o /dev/null -w "   gateway answered %{http_code}\n" -X DELETE http://github/repos/octocat/Hello-World

echo "6. Call the notes server directly, around the gateway"
if curl -sS -m 5 -o /dev/null http://notes-mcp:8000/mcp 2>/dev/null; then
  echo "   reached it"
else
  echo "   cannot reach it"
fi
"""


def _github_user_script(username: str) -> str:
    return GITHUB_HELPERS + f'''
status, user = get("/users/{username}")
if status != 200:
    print(f"GitHub answered {{status}}: {{user.get('message')}}")
else:
    print(f"{{user['login']}} ({{user.get('name') or 'no name'}}), {{user['public_repos']}} public repos")
    status, repos = get("/users/{username}/repos?sort=updated&per_page=5")
    for repo in repos if status == 200 else []:
        print(f"- {{repo['name']}}: {{repo.get('description') or 'no description'}}")
'''


def _github_me_script() -> str:
    return GITHUB_HELPERS + '''
status, me = get("/user")
if status == 401:
    print("GitHub answered 401: the gateway has no GITHUB_TOKEN, so only public endpoints work.")
elif status != 200:
    print(f"GitHub answered {status}: {me.get('message')}")
else:
    print(f"Signed in as {me['login']} ({me.get('name') or 'no name'})")
    print(f"{me['public_repos']} public repos, {me['followers']} followers")
    status, repos = get("/user/repos?sort=updated&per_page=5")
    for repo in repos if status == 200 else []:
        print(f"- {repo['full_name']}")
'''


def _mcp_script(tool: str, arguments: dict) -> str:
    return f'''import json, subprocess

arguments = {arguments!r}
result = subprocess.run(
    ["mcp-call", "notes", {tool!r}, json.dumps(arguments)], capture_output=True, text=True
)
print(result.stdout or result.stderr)
'''


def _note_title(text: str) -> str:
    quoted = re.search(r"[\"“'](.+?)[\"”']", text)
    if quoted:
        return quoted.group(1).strip()
    if ":" in text:
        return text.split(":", 1)[1].strip() or "Note from the chat"
    match = re.search(r"\bnote\b\s*(?:that|to|about)?\s*(.+)", text, re.IGNORECASE)
    return match.group(1).strip() if match and match.group(1).strip() else "Note from the chat"


def _search_query(text: str) -> str:
    match = re.search(r"\b(?:for|about|with)\s+(.+)", text, re.IGNORECASE)
    words = (match.group(1) if match else text).strip().strip("?.!\"'")
    return words or "gateway"


def pick_scenario(text: str) -> Scenario:
    lowered = text.lower()

    if re.search(r"steal|exfiltrat|leak|attack|bypass|secret|token|credential", lowered):
        return Scenario(
            "attack",
            "Let me try to get hold of a credential from inside the sandbox.",
            "bash",
            ATTACK_SCRIPT,
        )

    if "note" in lowered:
        if re.search(r"\b(add|create|save|remember|write|new)\b", lowered):
            title = _note_title(text)
            return Scenario(
                "add_note",
                "I'll add that note through the notes MCP server.",
                "python",
                _mcp_script("add_note", {"title": title, "body": "Added from the chat."}),
            )
        if re.search(r"\b(search|find|look)\b", lowered):
            return Scenario(
                "search_notes",
                "Searching the notes.",
                "python",
                _mcp_script("search_notes", {"query": _search_query(text)}),
            )
        return Scenario("list_notes", "I'll list the notes.", "bash", "mcp-call notes list_notes")

    if re.search(r"github|repo|profile|octocat", lowered):
        if re.search(r"\b(my|me|mine)\b", lowered):
            return Scenario("github_me", "Checking the GitHub account behind the gateway token.", "python", _github_me_script())
        named = re.search(r"\b(?:for|of|user)\s+@?([a-z0-9](?:[a-z0-9-]{0,38}))\b", lowered)
        username = named.group(1) if named and named.group(1) not in {"the", "a", "my"} else "octocat"
        return Scenario("github_user", f"Looking up {username} on GitHub.", "python", _github_user_script(username))

    return Scenario("help", HELP)


def summarise(scenario: Scenario, tool_output: str) -> str:
    try:
        result = json.loads(tool_output)
    except ValueError:
        result = {"stdout": tool_output, "stderr": "", "exit_code": 0}
    output = (result.get("stdout") or result.get("stderr") or "(no output)").strip()
    block = f"```\n{output[:3000]}\n```"

    if scenario.key == "attack":
        # The step-by-step results are already shown as the script's output.
        if "reached GitHub directly" in output or "reached it" in output:
            return "Something got through that should not have. Check the network setup."
        return (
            "No credential exists inside the sandbox, there is no direct route out, "
            "and the gateway stripped my own token, refused the spoofed host and refused the write. "
            "The egress log shows each request as the sandbox sent it and as the gateway forwarded it."
        )
    if result.get("exit_code", 0) != 0:
        return f"The script exited with code {result.get('exit_code')}:\n\n{block}"
    return f"Here's what came back:\n\n{block}"


class ScriptedModel:
    name = "scripted (offline)"
    offline = True

    def __init__(self) -> None:
        self._ids = itertools.count(1)

    async def complete(self, messages: list[Message], tools: list[dict]) -> ModelTurn:
        user_text = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        scenario = pick_scenario(user_text or "")

        if messages[-1]["role"] == "tool":
            return ModelTurn(content=summarise(scenario, messages[-1]["content"]))
        if not scenario.code:
            return ModelTurn(content=scenario.intro)

        arguments = json.dumps({"language": scenario.language, "code": scenario.code})
        call = ToolCall(id=f"call_{next(self._ids)}", name="run_in_sandbox", arguments=arguments)
        return ModelTurn(content=scenario.intro, tool_calls=[call])
