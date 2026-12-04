import pytest
from mcp import Client
from starlette.testclient import TestClient

from notes_server import NoteStore, build_app, create_server

KEY = "test-notes-key"


@pytest.fixture
def store():
    return NoteStore()


def tool_payload(result):
    """The structured result of a tool call, as a plain value."""
    content = result.structured_content
    return content.get("result", content) if isinstance(content, dict) else content


async def test_tools_round_trip(store):
    async with Client(create_server(store)) as client:
        names = {tool.name for tool in (await client.list_tools()).tools}
        assert names == {"list_notes", "add_note", "search_notes", "delete_note"}

        added = tool_payload(await client.call_tool("add_note", {"title": "Buy milk", "body": "2 litres"}))
        assert added["title"] == "Buy milk"

        listed = tool_payload(await client.call_tool("list_notes", {}))
        assert [n["title"] for n in listed] == ["Buy milk"]

        found = tool_payload(await client.call_tool("search_notes", {"query": "LITRES"}))
        assert len(found) == 1

        deleted = tool_payload(await client.call_tool("delete_note", {"note_id": added["id"]}))
        assert deleted == "deleted"
        assert tool_payload(await client.call_tool("list_notes", {})) == []


def test_store_rejects_empty_title(store):
    with pytest.raises(ValueError):
        store.add("   ")


def test_requires_api_key():
    with TestClient(build_app(KEY)) as client:
        assert client.post("/mcp", json={}).status_code == 401
        assert client.post("/mcp", json={}, headers={"X-API-Key": "wrong"}).status_code == 401


def test_accepts_valid_api_key():
    request = {"jsonrpc": "2.0", "id": 1, "method": "ping", "params": {}}
    headers = {"X-API-Key": KEY, "Accept": "application/json, text/event-stream"}
    with TestClient(build_app(KEY)) as client:
        resp = client.post("/mcp", json=request, headers=headers)
    assert resp.status_code != 401


def test_health_check_needs_no_key():
    with TestClient(build_app(KEY)) as client:
        assert client.get("/healthz").json() == {"status": "ok"}


def test_refuses_to_start_without_a_key():
    with pytest.raises(ValueError):
        build_app("")
