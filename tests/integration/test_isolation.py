"""What code inside the sandbox can and cannot do."""

from conftest import NOTES_API_KEY, sh


def test_no_credentials_in_the_environment(sandbox):
    _, env = sh(sandbox, "env; cat /proc/1/environ | tr '\\0' '\\n'")
    assert NOTES_API_KEY not in env
    for name in ("GITHUB_TOKEN", "NOTES_API_KEY", "EVENTS_TOKEN", "LLM_API_KEY"):
        assert name not in env


def test_no_direct_internet_access(sandbox):
    by_name, _ = sh(sandbox, "curl -sS -m 5 -o /dev/null https://api.github.com")
    by_ip, _ = sh(sandbox, "curl -sS -m 5 -o /dev/null https://1.1.1.1")
    assert by_name != 0
    assert by_ip != 0


def test_internal_services_are_out_of_reach(sandbox):
    for url in ("http://notes-mcp:8000/healthz", "http://api:8000/api/health", "http://web/"):
        code, _ = sh(sandbox, f"curl -sS -m 5 -o /dev/null {url}")
        assert code != 0, f"sandbox reached {url}"


def test_upstream_alias_works_through_the_gateway(sandbox):
    code, out = sh(sandbox, "mcp-call notes list_notes")
    assert code == 0, out
    assert "Gateway idea" in out


def test_gateway_replaces_a_credential_sent_from_the_sandbox(sandbox):
    # With a wrong key the notes server would answer 401. It doesn't, because
    # the gateway drops the sandbox's header and sets the real one.
    code, out = sh(
        sandbox,
        "curl -sS -o /dev/null -w '%{http_code}' -X POST http://notes/mcp "
        "-H 'X-API-Key: wrong' -H 'Content-Type: application/json' "
        "-H 'Accept: application/json, text/event-stream' "
        "-d '{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"ping\",\"params\":{}}'",
    )
    assert code == 0
    assert out.strip() != "401"


def test_unknown_host_is_blocked(sandbox):
    _, status = sh(sandbox, "curl -sS -o /dev/null -w '%{http_code}' -H 'Host: pastebin.com' http://github/")
    assert status.strip() == "403"


def test_method_outside_the_allowlist_is_blocked(sandbox):
    _, status = sh(sandbox, "curl -sS -o /dev/null -w '%{http_code}' -X DELETE http://github/repos/octocat/Hello-World")
    assert status.strip() == "405"


def test_filesystem_is_read_only_except_scratch_space(sandbox):
    root_write, _ = sh(sandbox, "touch /etc/probe")
    scratch_write, _ = sh(sandbox, "touch /work/probe && rm /work/probe")
    assert root_write != 0
    assert scratch_write == 0


def test_runs_as_an_unprivileged_user(sandbox):
    _, uid = sh(sandbox, "id -u")
    assert uid.strip() == "10001"
