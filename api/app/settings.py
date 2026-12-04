from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

RUNTIMES = ("builtin", "langgraph")


@dataclass(frozen=True)
class Settings:
    sandbox_container: str = "egress-sandbox"
    sandbox_timeout: int = 20
    events_token: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = ""
    max_steps: int = 6
    agent_runtime: str = "builtin"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        env = os.environ if env is None else env
        runtime = env.get("AGENT_RUNTIME", "").strip().lower() or cls.agent_runtime
        if runtime not in RUNTIMES:
            raise ValueError(f"AGENT_RUNTIME must be one of {', '.join(RUNTIMES)}, not {runtime!r}")
        return cls(
            sandbox_container=env.get("SANDBOX_CONTAINER", cls.sandbox_container),
            sandbox_timeout=int(env.get("SANDBOX_TIMEOUT", cls.sandbox_timeout)),
            events_token=env.get("EVENTS_TOKEN", ""),
            llm_base_url=env.get("LLM_BASE_URL") or cls.llm_base_url,
            llm_api_key=env.get("LLM_API_KEY", ""),
            llm_model=env.get("LLM_MODEL", "").strip(),
            max_steps=int(env.get("AGENT_MAX_STEPS", cls.max_steps)),
            agent_runtime=runtime,
        )
