"""Running agent code inside the sandbox container.

The api reaches the sandbox through the Docker socket and `docker exec`. That
socket is powerful (it is effectively root on the Docker host), which is why it
lives only in the api container and never in the sandbox. In production you
would swap DockerSandbox for the exec API of a managed sandbox service.
"""

from __future__ import annotations

import asyncio
import json
import threading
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


class Output:
    """The start of one output stream, plus a count of everything it produced.

    The sandbox decides how much a script prints, so the api keeps only what it
    can show and never holds the whole output in memory.
    """

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._max_bytes = limit * 4  # UTF-8 needs at most 4 bytes per character
        self._kept = bytearray()
        self._total = 0

    def add(self, chunk: bytes | None) -> None:
        if chunk:
            self._total += len(chunk)
            self._kept += chunk[: self._max_bytes - len(self._kept)]

    def text(self) -> str:
        text = self._kept.decode("utf-8", errors="replace")
        if len(text) <= self._limit and self._total == len(self._kept):
            return text
        return text[: self._limit] + f"\n... [output cut, {self._total} bytes in total]"


class DockerSandbox:
    def __init__(
        self, container: str, timeout: int = 20, output_limit: int = 8000, grace: float = 5
    ) -> None:
        self._container_name = container
        self._timeout = timeout
        self._output_limit = output_limit
        self._grace = grace
        self._client = None

    def _exec(self, command: list[str]) -> tuple[int, str, str]:
        import docker  # imported lazily so tests and local tooling don't need a daemon

        if self._client is None:
            self._client = docker.from_env()
        api = self._client.api
        exec_id = api.exec_create(self._container_name, command, user="agent", workdir="/work")["Id"]
        stream = api.exec_start(exec_id, stream=True, demux=True)
        stdout, stderr = Output(self._output_limit), Output(self._output_limit)

        # `timeout` cannot reach a process that detached itself (setsid), and
        # such a process can keep the stream open. Closing it ends the read.
        expired = threading.Event()

        def expire() -> None:
            expired.set()
            stream.close()

        timer = threading.Timer(self._timeout + self._grace, expire)
        timer.daemon = True
        timer.start()
        try:
            for out, err in stream:
                stdout.add(out)
                stderr.add(err)
        except Exception:
            if not expired.is_set():  # closing mid-read may raise; that one is ours
                raise
        finally:
            timer.cancel()

        exit_code = 124 if expired.is_set() else api.exec_inspect(exec_id)["ExitCode"]
        return exit_code, stdout.text(), stderr.text()

    async def run(self, language: str, code: str) -> RunResult:
        if language not in COMMANDS:
            return RunResult(2, "", f"unsupported language '{language}', use one of {sorted(COMMANDS)}", 0)

        # `timeout` inside the container kills runaway scripts; exit code 124
        # means the limit was hit.
        command = ["timeout", "--kill-after=2", str(self._timeout), *COMMANDS[language], code]
        started = time.perf_counter()
        try:
            exit_code, stdout, stderr = await asyncio.to_thread(self._exec, command)
        except Exception as exc:  # docker.errors.* or a connection problem
            return RunResult(125, "", f"sandbox unavailable: {exc}", 0)

        return RunResult(
            exit_code=exit_code,
            stdout=stdout,
            stderr=stderr,
            duration_ms=round((time.perf_counter() - started) * 1000),
            timed_out=exit_code == 124,
        )
