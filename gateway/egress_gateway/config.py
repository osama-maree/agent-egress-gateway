"""Upstream configuration.

Each upstream is reachable from the sandbox under a short host alias such as
``github``. The gateway maps the alias to a real base URL and to the credential
it should attach. The config file only names the environment variable that
holds a secret; the secret itself stays in the gateway's environment.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping


@dataclass(frozen=True)
class Credential:
    header: str
    secret_env: str
    scheme: str = ""

    def value(self, env: Mapping[str, str]) -> str | None:
        """Return the full header value, or None when the secret is not set."""
        secret = env.get(self.secret_env, "").strip()
        if not secret:
            return None
        return f"{self.scheme} {secret}" if self.scheme else secret


@dataclass(frozen=True)
class Upstream:
    alias: str
    base_url: str
    methods: frozenset[str]
    credential: Credential | None = None
    extra_headers: Mapping[str, str] = field(default_factory=dict)

    def allows(self, method: str) -> bool:
        return method.upper() in self.methods


def parse_upstreams(raw: Mapping[str, Mapping]) -> dict[str, Upstream]:
    upstreams: dict[str, Upstream] = {}
    for alias, spec in raw.items():
        auth = spec.get("auth")
        credential = None
        if auth:
            credential = Credential(
                header=auth["header"],
                secret_env=auth["secret_env"],
                scheme=auth.get("scheme", ""),
            )
        key = alias.lower()
        upstreams[key] = Upstream(
            alias=key,
            base_url=spec["base_url"].rstrip("/"),
            methods=frozenset(m.upper() for m in spec.get("methods", ["GET"])),
            credential=credential,
            extra_headers=dict(spec.get("headers", {})),
        )
    return upstreams


def load_upstreams(path: str | Path) -> dict[str, Upstream]:
    return parse_upstreams(json.loads(Path(path).read_text(encoding="utf-8")))
