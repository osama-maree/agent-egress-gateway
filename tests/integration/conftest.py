"""Fixtures for tests that run against the live stack (`docker compose up`)."""

from __future__ import annotations

import json
import os

import httpx
import pytest

SANDBOX = os.environ.get("SANDBOX_CONTAINER", "egress-sandbox")
APP_URL = os.environ.get("APP_URL", "http://127.0.0.1:8080")
NOTES_API_KEY = os.environ.get("NOTES_API_KEY") or "dev-notes-key"


@pytest.fixture(scope="session")
def sandbox():
    import docker

    try:
        container = docker.from_env().containers.get(SANDBOX)
    except Exception as exc:
        pytest.skip(f"the stack is not running ({exc.__class__.__name__}); start it with `docker compose up -d`")
    if container.status != "running":
        pytest.skip(f"{SANDBOX} is {container.status}")
    return container


@pytest.fixture(scope="session")
def app():
    with httpx.Client(base_url=APP_URL, timeout=60) as client:
        try:
            client.get("/api/health").raise_for_status()
        except httpx.HTTPError as exc:
            pytest.skip(f"the web app is not reachable at {APP_URL} ({exc.__class__.__name__})")
        yield client


def sh(container, command: str) -> tuple[int, str]:
    """Run a shell command in the sandbox the same way the api does."""
    result = container.exec_run(["bash", "-c", command], user="agent", workdir="/work")
    return result.exit_code, result.output.decode(errors="replace")


def chat(client: httpx.Client, text: str) -> list[dict]:
    resp = client.post("/api/chat", json={"messages": [{"role": "user", "content": text}]})
    resp.raise_for_status()
    return [json.loads(line[6:]) for line in resp.text.splitlines() if line.startswith("data: ")]
