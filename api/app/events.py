"""In-memory fan-out of gateway events to connected browsers."""

from __future__ import annotations

import asyncio
from collections import deque
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

Event = dict[str, Any]


class EventHub:
    def __init__(self, keep: int = 200, queue_size: int = 256) -> None:
        self._recent: deque[Event] = deque(maxlen=keep)
        self._queues: set[asyncio.Queue[Event]] = set()
        self._queue_size = queue_size

    def publish(self, event: Event) -> None:
        self._recent.append(event)
        for queue in list(self._queues):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass  # a slow browser misses events rather than slowing everyone down

    def recent(self) -> list[Event]:
        return list(self._recent)

    @asynccontextmanager
    async def subscribe(self) -> AsyncIterator[asyncio.Queue[Event]]:
        queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=self._queue_size)
        self._queues.add(queue)
        try:
            yield queue
        finally:
            self._queues.discard(queue)
