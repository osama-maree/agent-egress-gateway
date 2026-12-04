"""HTTP api for the web UI.

/api/chat          POST, runs the agent and streams its events (SSE)
/api/egress        GET, live gateway events (SSE)
/api/egress/recent GET, the last events, for a freshly opened page
/api/info          GET, which agent runtime and model are active, and which upstreams exist
/internal/...      POST, where the gateway reports events; not proxied to the browser
"""

from __future__ import annotations

import asyncio
import hmac
import json
from typing import Any, AsyncIterator, Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from .agent import UPSTREAMS, run_agent
from .events import EventHub
from .langgraph_agent import run_langgraph_agent
from .models import ChatModel, OpenAICompatibleModel, ScriptedModel
from .sandbox import DockerSandbox, Sandbox
from .settings import Settings

SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}

# Two ways to run the same agent. Both yield the same events.
AGENT_RUNNERS = {"builtin": run_agent, "langgraph": run_langgraph_agent}


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=20_000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=50)

    @field_validator("messages")
    @classmethod
    def ends_with_user(cls, messages: list[ChatMessage]) -> list[ChatMessage]:
        if messages[-1].role != "user":
            raise ValueError("the last message must come from the user")
        return messages


def sse(data: Any) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


def create_app(settings: Settings, model: ChatModel, sandbox: Sandbox, hub: EventHub | None = None) -> FastAPI:
    hub = hub or EventHub()
    run = AGENT_RUNNERS[settings.agent_runtime]
    app = FastAPI(title="agent-egress-gateway api", docs_url=None, redoc_url=None)

    @app.get("/api/health")
    async def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/info")
    async def info() -> dict:
        return {
            "runtime": settings.agent_runtime,
            "model": model.name,
            "offline": model.offline,
            "upstreams": UPSTREAMS,
        }

    @app.post("/api/chat")
    async def chat(body: ChatRequest) -> StreamingResponse:
        history = [m.model_dump() for m in body.messages]

        async def stream() -> AsyncIterator[str]:
            async for event in run(history, model, sandbox, settings.max_steps):
                yield sse(event)
            yield sse({"type": "done"})

        return StreamingResponse(stream(), media_type="text/event-stream", headers=SSE_HEADERS)

    @app.get("/api/egress/recent")
    async def recent_egress() -> list[dict]:
        return hub.recent()

    @app.get("/api/egress")
    async def egress(request: Request) -> StreamingResponse:
        async def stream() -> AsyncIterator[str]:
            async with hub.subscribe() as queue:
                yield ": connected\n\n"
                while not await request.is_disconnected():
                    try:
                        event = await asyncio.wait_for(queue.get(), timeout=15)
                    except asyncio.TimeoutError:
                        yield ": keep-alive\n\n"
                        continue
                    yield sse(event)

        return StreamingResponse(stream(), media_type="text/event-stream", headers=SSE_HEADERS)

    @app.post("/internal/gateway-events", status_code=204)
    async def gateway_event(event: dict, x_events_token: str = Header(default="")) -> None:
        # Fail closed: with no token configured, nobody may post events.
        if not settings.events_token or not hmac.compare_digest(x_events_token, settings.events_token):
            raise HTTPException(status_code=401, detail="invalid events token")
        hub.publish(event)

    return app


def build_app() -> FastAPI:
    """Entry point for uvicorn: `uvicorn app.main:build_app --factory`."""
    settings = Settings.from_env()
    model: ChatModel
    if settings.llm_model:
        model = OpenAICompatibleModel(settings.llm_base_url, settings.llm_model, settings.llm_api_key)
    else:
        model = ScriptedModel()
    sandbox = DockerSandbox(settings.sandbox_container, timeout=settings.sandbox_timeout)
    return create_app(settings, model, sandbox)
