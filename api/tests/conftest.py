from __future__ import annotations

import pytest

from app.sandbox import RunResult


class FakeSandbox:
    """Records what the agent ran and returns canned output."""

    def __init__(self, stdout: str = "ok", exit_code: int = 0) -> None:
        self.calls: list[tuple[str, str]] = []
        self._result = RunResult(exit_code, stdout, "", 5)

    async def run(self, language: str, code: str) -> RunResult:
        self.calls.append((language, code))
        return self._result


@pytest.fixture
def sandbox() -> FakeSandbox:
    return FakeSandbox(stdout='[{"id": 1, "title": "Gateway idea"}]')
