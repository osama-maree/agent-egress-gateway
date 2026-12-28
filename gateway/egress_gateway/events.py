"""Request events.

The gateway records one event per request: what the sandbox sent, what was
forwarded upstream (with credentials masked), or why the request was blocked.
Events go to stdout as JSON lines and, when configured, to the api so the UI
can show them live. Publishing never blocks or fails a request.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any, Protocol

from aiohttp import ClientSession, ClientTimeout

log = logging.getLogger(__name__)

Event = dict[str, Any]

# Words that may precede a credential and are safe to show.
AUTH_SCHEMES = frozenset({"basic", "bearer", "digest", "negotiate", "token"})


def mask_secret(value: str) -> str:
    """Hide a credential while keeping it recognisable.

    ``Bearer ghp_abcdefghijklmnop`` becomes ``Bearer ghp_****``. Short values
    are hidden completely. Only a known scheme is kept: in ``session=abc; id=1``
    the part before the space is itself a secret.
    """
    scheme, sep, secret = value.partition(" ")
    if scheme.lower() not in AUTH_SCHEMES:
        scheme, sep, secret = "", "", value
    shown = secret[:4] if len(secret) >= 12 else ""
    return f"{scheme}{sep}{shown}****"


class EventSink(Protocol):
    async def publish(self, event: Event) -> None: ...

    async def close(self) -> None: ...


class StdoutSink:
    async def publish(self, event: Event) -> None:
        sys.stdout.write(json.dumps(event, separators=(",", ":")) + "\n")
        sys.stdout.flush()

    async def close(self) -> None:
        pass


class MemorySink:
    """Keeps events in a list. Used by tests."""

    def __init__(self) -> None:
        self.events: list[Event] = []

    async def publish(self, event: Event) -> None:
        self.events.append(event)

    async def close(self) -> None:
        pass


class HttpSink:
    """Posts each event to the api in the background."""

    def __init__(self, url: str, token: str) -> None:
        self._url = url
        self._headers = {"X-Events-Token": token}
        self._session: ClientSession | None = None
        self._pending: set[asyncio.Task[None]] = set()

    async def publish(self, event: Event) -> None:
        task = asyncio.create_task(self._send(event))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    async def _send(self, event: Event) -> None:
        if self._session is None:
            self._session = ClientSession(timeout=ClientTimeout(total=5))
        try:
            async with self._session.post(self._url, json=event, headers=self._headers) as resp:
                if resp.status >= 400:
                    log.warning("event sink returned HTTP %s", resp.status)
        except Exception as exc:  # the api may be restarting; the event is still in stdout
            log.warning("could not deliver event: %s", exc)

    async def close(self) -> None:
        if self._pending:
            await asyncio.gather(*self._pending, return_exceptions=True)
        if self._session is not None:
            await self._session.close()


class FanoutSink:
    def __init__(self, *sinks: EventSink) -> None:
        self._sinks = sinks

    async def publish(self, event: Event) -> None:
        for sink in self._sinks:
            await sink.publish(event)

    async def close(self) -> None:
        for sink in self._sinks:
            await sink.close()
