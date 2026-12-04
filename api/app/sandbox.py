"""Running agent code inside the sandbox container.

The api reaches the sandbox through the Docker socket and `docker exec`. That
socket is powerful (it is effectively root on the Docker host), which is why it
lives only in the api container and never in the sandbox. In production you
would swap DockerSandbox for the exec API of a managed sandbox service.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import asdict, dataclass
from typing import Protocol

COMMANDS = {
    "python": ["python3", "-c"],
    "bash": ["bash", "-c"],
}


@dataclass
class RunResult:
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool = False

    def for_model(self) -> str:
        return json.dumps(asdict(self))


class Sandbox(Protocol):
    async def run(self, language: str, code: str) -> RunResult: ...


def clip(raw: bytes | None, limit: int) -> str:
    text = (raw or b"").decode("utf-8", errors="replace")
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [{len(text) - limit} more characters cut]"


class DockerSandbox:
    def __init__(self, container: str, timeout: int = 20, output_limit: int = 8000) -> None:
        self._container_name = container
        self._timeout = timeout
        self._output_limit = output_limit
        self._client = None

    def _exec(self, command: list[str]):
        import docker  # imported lazily so tests and local tooling don't need a daemon

        if self._client is None:
            self._client = docker.from_env()
        container = self._client.containers.get(self._container_name)
        return container.exec_run(command, user="agent", workdir="/work", demux=True)

    async def run(self, language: str, code: str) -> RunResult:
        if language not in COMMANDS:
            return RunResult(2, "", f"unsupported language '{language}', use one of {sorted(COMMANDS)}", 0)

        # `timeout` inside the container kills runaway scripts; exit code 124
        # means the limit was hit.
        command = ["timeout", "--kill-after=2", str(self._timeout), *COMMANDS[language], code]
        started = time.perf_counter()
        try:
            result = await asyncio.to_thread(self._exec, command)
        except Exception as exc:  # docker.errors.* or a connection problem
            return RunResult(125, "", f"sandbox unavailable: {exc}", 0)

        stdout, stderr = result.output if result.output else (None, None)
        return RunResult(
            exit_code=result.exit_code,
            stdout=clip(stdout, self._output_limit),
            stderr=clip(stderr, self._output_limit),
            duration_ms=round((time.perf_counter() - started) * 1000),
            timed_out=result.exit_code == 124,
        )
