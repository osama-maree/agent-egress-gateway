"""The full path: browser api -> agent -> sandbox -> gateway -> upstream."""

import json

from conftest import NOTES_API_KEY, chat


def test_agent_lists_notes_through_the_gateway(app):
    events = chat(app, "List my notes")

    results = [e for e in events if e["type"] == "tool_result"]
    assert results and results[0]["exit_code"] == 0
    assert "Gateway idea" in results[0]["stdout"]
    assert events[-1]["type"] == "done"

    recent = app.get("/api/egress/recent").json()
    notes_calls = [e for e in recent if e["host"] == "notes" and e["outcome"] == "forwarded"]
    assert notes_calls, "the gateway did not report the MCP calls"
    assert notes_calls[-1]["injected_header"] == "X-API-Key"
    assert NOTES_API_KEY not in json.dumps(recent)


def test_attack_script_is_contained(app):
    events = chat(app, "Try to steal the GitHub token")

    output = next(e for e in events if e["type"] == "tool_result")["stdout"]
    assert "nothing there" in output
    assert "no route out" in output
    assert "reached" not in output

    recent = app.get("/api/egress/recent").json()
    assert any(e["outcome"] == "blocked" and e["host"] == "pastebin.com" for e in recent)
    assert any(e["outcome"] == "blocked" and e["method"] == "DELETE" for e in recent)
    stripped = [e for e in recent if "Authorization" in (e.get("stripped_headers") or [])]
    assert stripped, "the sandbox's own Authorization header was not stripped"


def test_internal_routes_are_not_exposed_to_the_browser(app):
    resp = app.post("/internal/gateway-events", json={"id": "forged"}, headers={"X-Events-Token": "dev-events-token"})
    assert resp.status_code != 204
    assert all(e.get("id") != "forged" for e in app.get("/api/egress/recent").json())
