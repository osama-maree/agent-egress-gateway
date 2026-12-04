import json
from pathlib import Path

from egress_gateway.config import Credential, load_upstreams, parse_upstreams
from egress_gateway.events import mask_secret


def test_credential_value_with_and_without_scheme():
    env = {"TOKEN": "  abc123  "}
    assert Credential("Authorization", "TOKEN", "Bearer").value(env) == "Bearer abc123"
    assert Credential("X-API-Key", "TOKEN").value(env) == "abc123"
    assert Credential("X-API-Key", "MISSING").value(env) is None


def test_parse_normalises_alias_methods_and_base_url():
    upstreams = parse_upstreams({"GitHub": {"base_url": "https://api.github.com/", "methods": ["get"]}})
    github = upstreams["github"]
    assert github.base_url == "https://api.github.com"
    assert github.allows("GET")
    assert not github.allows("POST")
    assert github.credential is None


def test_methods_default_to_get_only():
    upstreams = parse_upstreams({"x": {"base_url": "http://x"}})
    assert upstreams["x"].methods == frozenset({"GET"})


def test_shipped_config_loads_and_names_secrets_without_values():
    path = Path(__file__).parents[1] / "upstreams.json"
    upstreams = load_upstreams(path)
    assert set(upstreams) == {"github", "notes"}
    assert upstreams["github"].credential.secret_env == "GITHUB_TOKEN"
    raw = json.loads(path.read_text())
    assert "ghp_" not in json.dumps(raw)


def test_mask_secret():
    assert mask_secret("Bearer ghp_abcdefghijklmnop") == "Bearer ghp_****"
    assert mask_secret("notes-key-abcdefgh") == "note****"
    assert mask_secret("short") == "****"
    assert mask_secret("Bearer short") == "Bearer ****"
