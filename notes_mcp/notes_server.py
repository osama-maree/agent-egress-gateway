"""A small notes MCP server.

The notes themselves are deliberately boring: an in-memory store and four
tools. What matters for this project is that the server demands an API key on
every request, and the sandbox never has that key. The gateway adds it.
"""

from __future__ import annotations

import hmac
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import count
from typing import Any, Awaitable, Callable

from mcp.server.mcpserver import MCPServer

Scope = dict[str, Any]
Receive = Callable[[], Awaitable[dict[str, Any]]]
Send = Callable[[dict[str, Any]], Awaitable[None]]


@dataclass
class Note:
    id: int
    title: str
    body: str
    created_at: str


class NoteStore:
    def __init__(self) -> None:
        self._notes: dict[int, Note] = {}
        self._ids = count(1)

    def add(self, title: str, body: str = "") -> Note:
        title = title.strip()
        if not title:
            raise ValueError("title must not be empty")
        note = Note(
            id=next(self._ids),
            title=title[:200],
            body=body.strip()[:5000],
            created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        self._notes[note.id] = note
        return note

    def all(self) -> list[Note]:
        return list(self._notes.values())

    def search(self, query: str) -> list[Note]:
        needle = query.lower().strip()
        return [n for n in self._notes.values() if needle in n.title.lower() or needle in n.body.lower()]

    def delete(self, note_id: int) -> bool:
        return self._notes.pop(note_id, None) is not None


def create_server(store: NoteStore) -> MCPServer:
    server = MCPServer(name="notes", instructions="Keep short notes: list, add, search and delete them.")

    # Returning the dataclass (rather than a bare dict) gives each tool an
    # output schema, so clients receive structured content.
    @server.tool()
    def list_notes() -> list[Note]:
        """List every note, oldest first."""
        return store.all()

    @server.tool()
    def add_note(title: str, body: str = "") -> Note:
        """Add a note with a title and an optional body."""
        return store.add(title, body)

    @server.tool()
    def search_notes(query: str) -> list[Note]:
        """Find notes whose title or body contains the query (case-insensitive)."""
        return store.search(query)

    @server.tool()
    def delete_note(note_id: int) -> str:
        """Delete a note by id."""
        return "deleted" if store.delete(note_id) else f"no note with id {note_id}"

    return server


def seed(store: NoteStore) -> None:
    store.add("Rotate the staging API key", "Due before the next release.")
    store.add("Gateway idea", "Per-upstream rate limits, configured next to the allowlist.")


class RequireApiKey:
    """ASGI middleware: every request to the MCP endpoint needs X-API-Key.

    /healthz stays open so Docker can check the container.
    """

    def __init__(self, app: Callable[..., Awaitable[None]], api_key: str) -> None:
        if not api_key:
            raise ValueError("NOTES_API_KEY must be set")
        self._app = app
        self._key = api_key.encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        if scope["path"] == "/healthz":
            await _json(send, 200, {"status": "ok"})
            return
        supplied = dict(scope["headers"]).get(b"x-api-key", b"")
        if not hmac.compare_digest(supplied, self._key):
            await _json(send, 401, {"error": "missing or invalid API key"})
            return
        await self._app(scope, receive, send)


async def _json(send: Send, status: int, payload: dict) -> None:
    body = json.dumps(payload).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
        }
    )
    await send({"type": "http.response.body", "body": body})


def build_app(api_key: str, store: NoteStore | None = None):
    if store is None:
        store = NoteStore()
        seed(store)
    server = create_server(store)
    # Stateless JSON responses keep each tool call a single plain HTTP
    # request, which is easy to read in the gateway's event log.
    inner = server.streamable_http_app(json_response=True, stateless_http=True, host="0.0.0.0")
    return RequireApiKey(inner, api_key)


def main() -> None:
    import uvicorn

    app = build_app(os.environ.get("NOTES_API_KEY", ""))
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), log_level="info")


if __name__ == "__main__":
    main()
