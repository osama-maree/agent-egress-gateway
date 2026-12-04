import json

import pytest
from aiohttp import web
from yarl import URL

from egress_gateway.config import parse_upstreams
from egress_gateway.events import MemorySink
from egress_gateway.proxy import create_app

TOKEN = "ghp_realtoken1234567890"


@pytest.fixture
def seen():
    """Requests that reached the fake upstream."""
    return []


@pytest.fixture
async def upstream(aiohttp_server, seen):
    async def echo(request: web.Request) -> web.Response:
        body = await request.read()
        seen.append({"method": request.method, "path": request.path_qs, "headers": dict(request.headers)})
        return web.json_response({"path": request.path_qs, "body": body.decode()}, headers={"Set-Cookie": "s=1"})

    async def redirect(request: web.Request) -> web.Response:
        seen.append({"method": request.method, "path": request.path_qs, "headers": dict(request.headers)})
        raise web.HTTPFound("http://elsewhere.invalid/steal")

    app = web.Application()
    app.router.add_get("/redirect", redirect)
    app.router.add_route("*", "/{tail:.*}", echo)
    return await aiohttp_server(app)


@pytest.fixture
def sink():
    return MemorySink()


def make_config(base_url: str) -> dict:
    return parse_upstreams(
        {
            "github": {
                "base_url": base_url,
                "methods": ["GET"],
                "auth": {"header": "Authorization", "scheme": "Bearer", "secret_env": "GITHUB_TOKEN"},
                "headers": {"X-GitHub-Api-Version": "2022-11-28"},
            },
            "notes": {
                "base_url": base_url,
                "methods": ["GET", "POST"],
                "auth": {"header": "X-API-Key", "secret_env": "NOTES_API_KEY"},
            },
        }
    )


@pytest.fixture
async def gateway(aiohttp_client, upstream, sink):
    env = {"GITHUB_TOKEN": TOKEN, "NOTES_API_KEY": "notes-key-abcdefgh"}
    app = create_app(make_config(str(upstream.make_url("/")).rstrip("/")), sink, env=env)
    return await aiohttp_client(app)


async def test_forwards_allowlisted_host_and_injects_credential(gateway, seen, sink):
    resp = await gateway.get("/users/octocat?per_page=1", headers={"Host": "github"})

    assert resp.status == 200
    assert seen[0]["path"] == "/users/octocat?per_page=1"
    assert seen[0]["headers"]["Authorization"] == f"Bearer {TOKEN}"
    assert seen[0]["headers"]["X-GitHub-Api-Version"] == "2022-11-28"

    event = sink.events[0]
    assert event["outcome"] == "forwarded"
    assert event["host"] == "github"
    assert event["injected_header"] == "Authorization"
    assert event["forwarded_headers"]["Authorization"] == "Bearer ghp_****"


async def test_host_alias_is_case_insensitive_and_ignores_port(gateway, seen):
    resp = await gateway.get("/", headers={"Host": "GitHub:80"})
    assert resp.status == 200
    assert len(seen) == 1


async def test_strips_credentials_sent_by_the_sandbox(gateway, seen, sink):
    resp = await gateway.get(
        "/user",
        headers={
            "Host": "github",
            "Authorization": "Bearer guessed-token",
            "Cookie": "session=abc",
            "X-API-Key": "nope",
        },
    )

    assert resp.status == 200
    forwarded = seen[0]["headers"]
    assert forwarded["Authorization"] == f"Bearer {TOKEN}"
    assert "Cookie" not in forwarded
    assert "X-API-Key" not in forwarded
    assert sorted(sink.events[0]["stripped_headers"]) == ["Authorization", "Cookie", "X-API-Key"]


async def test_replaces_custom_credential_header(gateway, seen, sink):
    resp = await gateway.post("/mcp", headers={"Host": "notes", "X-API-Key": "made-up"}, data=b"{}")

    assert resp.status == 200
    assert seen[0]["headers"]["X-API-Key"] == "notes-key-abcdefgh"
    assert sink.events[0]["forwarded_headers"]["X-API-Key"] == "note****"


async def test_passes_request_body_through(gateway, seen):
    resp = await gateway.post("/mcp", headers={"Host": "notes"}, data=b'{"jsonrpc": "2.0"}')
    assert (await resp.json())["body"] == '{"jsonrpc": "2.0"}'


async def test_blocks_unknown_host(gateway, seen, sink):
    resp = await gateway.get("/", headers={"Host": "pastebin.com"})

    assert resp.status == 403
    assert (await resp.json())["blocked_by"] == "egress-gateway"
    assert seen == []
    assert sink.events[0]["outcome"] == "blocked"
    assert "allowlist" in sink.events[0]["reason"]


async def test_blocks_method_not_allowed_for_upstream(gateway, seen, sink):
    resp = await gateway.delete("/repos/octocat/hello-world", headers={"Host": "github"})

    assert resp.status == 405
    assert seen == []
    assert sink.events[0]["outcome"] == "blocked"


async def test_path_cannot_redirect_to_another_host(gateway, upstream, seen, sink):
    root = str(gateway.make_url("/")).rstrip("/")
    base = str(upstream.make_url("/")).rstrip("/")
    for path in ("//evil.example/x", "/@evil.example/x"):
        # Built by hand: the test client refuses scheme-relative paths.
        url = URL(root + path, encoded=True)
        resp = await gateway.session.get(url, headers={"Host": "github"})
        assert resp.status == 200

    # Both requests landed on the configured upstream, not on evil.example.
    assert len(seen) == 2
    assert all(event["upstream_url"].startswith(base + "/") for event in sink.events)


async def test_does_not_follow_redirects(gateway, seen):
    resp = await gateway.get("/redirect", headers={"Host": "github"}, allow_redirects=False)

    assert resp.status == 302
    assert resp.headers["Location"] == "http://elsewhere.invalid/steal"
    assert len(seen) == 1


async def test_drops_upstream_cookies(gateway):
    resp = await gateway.get("/", headers={"Host": "github"})
    assert "Set-Cookie" not in resp.headers


async def test_rejects_large_body(gateway, seen, sink):
    resp = await gateway.post("/mcp", headers={"Host": "notes"}, data=b"x" * (1024 * 1024 + 1))

    assert resp.status == 413
    assert seen == []
    assert sink.events[0]["outcome"] == "blocked"


async def test_forwards_without_credential_when_secret_is_missing(aiohttp_client, upstream, seen, sink):
    app = create_app(make_config(str(upstream.make_url("/")).rstrip("/")), sink, env={})
    client = await aiohttp_client(app)

    resp = await client.get("/users/octocat", headers={"Host": "github", "Authorization": "Bearer x"})

    assert resp.status == 200
    assert "Authorization" not in seen[0]["headers"]
    assert sink.events[0]["injected_header"] is None


async def test_reports_unreachable_upstream(aiohttp_client, sink):
    config = make_config("http://127.0.0.1:9")  # nothing listens on the discard port
    client = await aiohttp_client(create_app(config, sink, env={}, upstream_timeout=2))

    resp = await client.get("/", headers={"Host": "github"})

    assert resp.status == 502
    assert sink.events[0]["outcome"] == "error"


async def test_secret_never_appears_in_events(gateway, sink):
    await gateway.get("/user", headers={"Host": "github", "Authorization": "Bearer guess"})
    await gateway.post("/mcp", headers={"Host": "notes"}, data=b"{}")
    await gateway.get("/", headers={"Host": "unknown"})

    dumped = json.dumps(sink.events)
    assert TOKEN not in dumped
    assert "notes-key-abcdefgh" not in dumped
