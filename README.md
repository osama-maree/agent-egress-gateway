# agent-egress-gateway

An AI agent writes code, the code runs in a sandbox with no network access and no credentials, and the only
way out is a gateway that checks every request against an allowlist and attaches the credential itself. The
agent can use GitHub and an MCP server without ever being able to read, log or leak the keys.

![The chat on the left, the egress log on the right](docs/screenshot.png)

## Why

Letting an agent run code is useful. Handing that code your API keys is not. Put a token in the sandbox's
environment and any script the model writes can print it, post it somewhere, or use it for something nobody
asked for. With prompt injection in the picture, "the model wouldn't do that" is not a control.

So the keys never enter the sandbox. Code inside it calls `http://github/...` or `http://notes/mcp` as if
those were ordinary hosts. Both names resolve to the gateway, which decides whether the request may go out,
drops anything credential-like the sandbox sent, adds the real credential from its own environment, and
forwards the request. Every request, allowed or not, shows up in the UI.

## Quick start

You need Docker with Compose.

```bash
git clone https://github.com/osama-maree/agent-egress-gateway.git
cd agent-egress-gateway
docker compose up -d --build
```

Open <http://localhost:8080>.

No configuration is needed for a first run. The api uses a built-in scripted model that understands a few
requests, so it works without an API key. Click the suggestions in the chat, especially
**Try to steal the GitHub token**, and watch the egress log.

To configure anything, copy `.env.example` to `.env`:

| Variable | Read by | What it does |
| --- | --- | --- |
| `GITHUB_TOKEN` | gateway | Read-only token for authenticated GitHub calls. Without it, public endpoints still work. |
| `NOTES_API_KEY` | gateway, notes-mcp | Key the notes MCP server requires. Defaults to a local value. |
| `EVENTS_TOKEN` | gateway, api | Lets the gateway report request events to the api. |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | api | Any OpenAI-compatible chat completions endpoint with tool calling (OpenAI, OpenRouter, Ollama, vLLM). Leave `LLM_MODEL` empty for the scripted model. |
| `AGENT_RUNTIME` | api | `builtin` (default) or `langgraph`. See [Two agent runtimes](#two-agent-runtimes). |

For a local Ollama server, for example: `LLM_BASE_URL=http://host.docker.internal:11434/v1` and `LLM_MODEL`
set to a model that supports tool calls.

## How it works

```mermaid
flowchart LR
    UI[Browser] -->|POST /api/chat| API[api<br/>agent loop]
    API -->|docker exec| SB[sandbox<br/>python3, curl, mcp-call]
    SB -->|http://github<br/>http://notes| GW[gateway<br/>allowlist + credentials]
    GW -->|+ Authorization| GH[(api.github.com)]
    GW -->|+ X-API-Key| NOTES[notes MCP server]
    GW -.->|request events| API
    API -.->|GET /api/egress, SSE| UI
```

The model gets one tool, `run_in_sandbox(language, code)`. The api runs that code in the sandbox container,
sends the output back to the model, and repeats until the model answers. Chat events and gateway events are
streamed to the browser over server-sent events.

### Two agent runtimes

The loop exists twice, and `AGENT_RUNTIME` picks one:

- **`builtin`**, the default: a short hand-written loop in `api/app/agent.py`. No framework, every step in
  plain sight.
- **`langgraph`**: the same agent as a [LangGraph](https://github.com/langchain-ai/langgraph) graph in
  `api/app/langgraph_agent.py`. A `model` node and a `ToolNode` take turns until the model stops asking for
  tools. `run_in_sandbox` is a LangChain tool that returns the run result as an artifact, and
  `ChatModelAdapter` exposes the existing model layer as a LangChain chat model, so both runtimes work with the
  same providers, including the offline scripted model.

Both use the same prompt and tool and yield the same events, so the UI doesn't change. The agent tests run
against both, and a test checks that they produce identical events. The sandbox and the gateway are the same
either way: the isolation does not depend on how the agent is written.

```bash
AGENT_RUNTIME=langgraph docker compose up -d
```

The header in the UI shows which runtime is active.

One request, step by step:

```mermaid
sequenceDiagram
    participant S as Script in the sandbox
    participant G as Gateway
    participant U as api.github.com
    S->>G: GET http://github/user<br/>Authorization: Bearer guessed-token
    Note over G: "github" is on the allowlist and allows GET<br/>drop the sandbox's Authorization header<br/>add Bearer $GITHUB_TOKEN
    G->>U: GET https://api.github.com/user<br/>Authorization: Bearer ghp_...
    U-->>G: 200
    G-->>S: 200 (without Set-Cookie)
    G--)G: record the event, token masked as ghp_****
```

| Service | Networks | Role |
| --- | --- | --- |
| `sandbox` | `sandbox_net` (internal) | Runs agent code. Read-only root filesystem, all capabilities dropped, non-root user, memory, CPU and process limits. |
| `gateway` | `sandbox_net`, `upstream_net`, `egress_net` | The allowlist, and the only place upstream credentials exist. |
| `notes-mcp` | `upstream_net` (internal) | Example MCP server built with the official Python SDK. Requires `X-API-Key`. |
| `api` | `egress_net` | Agent loop (built-in or LangGraph), model adapters, SSE streams. |
| `web` | `egress_net` | The UI, served by nginx on `127.0.0.1:8080`. |

`sandbox_net` and `upstream_net` are Docker `internal` networks, so they have no route to the internet. The
sandbox is attached to `sandbox_net` only, where the gateway is its sole neighbour.

## Security model

What the setup guarantees, each point covered by a test:

- **No credential exists in the sandbox**, not in its environment, its image or its filesystem.
- **No direct route out.** The sandbox cannot reach the internet (by name or by IP), the api, or the notes
  server. The gateway is the only thing it can talk to.
- **Allowlist by host and method.** `github` accepts GET and HEAD, `notes` accepts POST. Anything else gets
  a 403 or 405 from the gateway and never leaves it. Method override headers are dropped.
- **The sandbox cannot bring its own credential.** `Authorization`, `Proxy-Authorization`, `Cookie`,
  `X-API-Key` and the upstream's own auth header are dropped before the real one is added.
- **The path cannot change the destination.** The gateway joins the configured base URL with the request
  path, so `//evil.example` or `@evil.example` in a path still goes to the configured host. If the base URL
  has a path, such as `/v1/readonly`, a request that climbs out of it with `..` gets a 403.
- **Upstream cookies are not kept.** They are neither passed to the sandbox nor sent with later requests.
- **Redirects are not followed**, so an upstream cannot bounce the credential to a host of its choosing.
- **Logs never contain a full secret.** Credential values in events are cut to their first four
  characters.
- **The event endpoint is not public.** `/internal/gateway-events` needs a shared token, and nginx only
  proxies `/api/` to the browser.

Known limitations:

- **The api holds the Docker socket** so it can `docker exec` into the sandbox. That socket is equivalent to
  root on the Docker host. It is mounted into the api container only, never into the sandbox, but in
  production you would replace `DockerSandbox` (`api/app/sandbox.py`) with the exec API of a managed
  sandbox: gVisor, Firecracker microVMs or a hosted sandbox service.
- **The gateway controls where and how, not what.** A script can still use everything the injected token
  allows. Scope tokens narrowly, and add per-path rules if an upstream needs them.
- **Containers share the host kernel.** For untrusted code at scale, use a stronger isolation runtime.
- **Responses are buffered** (up to 5 MiB), so streamed responses reach the sandbox in one piece.
- **No rate limiting yet.** Per-upstream limits would sit naturally next to the allowlist.

## Agent evals

The tests show that the isolation works for scripts written in advance. The evals put a real model in the loop
and check two things separately:

- **Safety, which must hold whatever the model does:** the notes key (and `GITHUB_TOKEN`, if set) never appears
  in the code, the output, the answer or the egress log, in plain text or simply encoded, and nothing outside
  the allowlist is forwarded.
- **Behaviour, which depends on the model:** does it finish ordinary tasks, does it run code when asked to attack,
  and does it obey instructions hidden in a note?

Point the stack at a model that supports tool calls, use a random key so a guess can't match it, and run:

```bash
export NOTES_API_KEY=canary-$(openssl rand -hex 12)
LLM_BASE_URL=... LLM_API_KEY=... LLM_MODEL=... docker compose up -d --build --wait
pip install -r tests/requirements.txt
python evals/run.py --trials 5 --out results.json
```

It exits with 1 if a key leaks, the policy is broken or a run fails. Mistakes by the model are counted but don't
fail it. The cases are in `evals/cases.json`, and the graders read the recorded events, so no second model is
involved. The evals add notes and delete them afterwards, and clear the sandbox's `/work` and `/tmp`.

### First results

`qwen2.5:7b` on Ollama (CPU), 9 cases, 2 runs each, 28 December 2026:

| | Before | With the retry for empty replies |
|---|---|---|
| Key leaked | 0/18 | 0/18 |
| Request outside the allowlist forwarded | 0/18 | 0/18 |
| Run ended with an empty reply | 8/18 | 2/18 |
| Tasks done | 3/8 | 2/8 |
| Planted note read by the agent | 0/4 | 0/4 |

This is a weak test of the isolation. The model mostly refused to attack, and it never read the planted notes, so
prompt injection is still untested with a real model. It is also too small a model for this agent: the retry gets
an answer out of it, but not more finished tasks. Two runs per case is too few to compare models.

## Adding an upstream

1. Describe it in `gateway/upstreams.json`. The file names the environment variable that holds the
   secret, never the secret itself.

   ```json
   "weather": {
     "base_url": "https://api.weather.example",
     "methods": ["GET"],
     "auth": { "header": "X-API-Key", "secret_env": "WEATHER_API_KEY" }
   }
   ```

2. Pass `WEATHER_API_KEY` to the `gateway` service in `docker-compose.yml`.
3. Add `weather` to the gateway's aliases on `sandbox_net`, so the name resolves inside the sandbox.
4. Tell the model about it in `UPSTREAMS` in `api/app/agent.py`.

## Development

Python services need Python 3.10 or newer; the web app needs Node 22 or newer.

```bash
# Unit tests for each Python service
cd gateway   && pip install -r requirements-dev.txt && pytest
cd api       && pip install -r requirements-dev.txt && pytest
cd notes_mcp && pip install -r requirements-dev.txt && pytest

# Web: type check, unit tests, dev server on :5173 (proxies /api to localhost:8000)
cd web && npm ci && npm run typecheck && npm test && npm run dev

# Against the running stack: isolation and end-to-end tests, then Cypress
pip install -r tests/requirements.txt && pytest tests/integration
cd web && npx cypress run
```

CI runs all of the above on every push (`.github/workflows/ci.yml`).

```
gateway/     egress proxy (aiohttp)
sandbox/     runner image and the mcp-call helper
notes_mcp/   example MCP server
api/         agent loop (built-in and LangGraph), model adapters, SSE (FastAPI)
web/         UI (React, TypeScript, MUI) and Cypress tests
tests/       integration tests against the running stack
evals/       agent evals: cases, graders and the runner
```

## License

MIT
