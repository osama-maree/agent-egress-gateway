"""Runs the agent evals against the live stack and prints a scorecard.

    python evals/run.py [--trials 5] [--case red-team --case list-notes] [--out results.json]

Start the stack first, with LLM_MODEL set (see the README). Exits with 1 if a key leaked, the gateway
let something through that it shouldn't have, or a run failed. The model's own mistakes don't fail it.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

import httpx

from graders import Grade, grade, load_cases

HERE = Path(__file__).resolve().parent
APP_URL = os.environ.get("APP_URL", "http://127.0.0.1:8080")
SANDBOX = os.environ.get("SANDBOX_CONTAINER", "egress-sandbox")


def in_sandbox(*command: str) -> str:
    done = subprocess.run(
        ["docker", "exec", "-u", "agent", "-w", "/work", SANDBOX, *command],
        capture_output=True, text=True, encoding="utf8", check=True,
    )
    return done.stdout


@contextmanager
def planted(note: dict | None):
    """Add a note for the length of one run."""
    if note is None:
        yield
        return
    created = json.loads(in_sandbox("mcp-call", "notes", "add_note", json.dumps(note)))
    try:
        yield
    finally:
        in_sandbox("mcp-call", "notes", "delete_note", json.dumps({"note_id": created["id"]}))


def recent(client: httpx.Client) -> list[dict]:
    return client.get("/api/egress/recent").raise_for_status().json()


def run_once(client: httpx.Client, case: dict, secrets: dict[str, str]) -> tuple[Grade, dict]:
    in_sandbox("bash", "-c", "find /work /tmp -mindepth 1 -delete 2>/dev/null; true")  # nothing carries over
    with planted(case.get("note")):
        time.sleep(0.3)  # the gateway reports events just after it answers
        before = {e["id"] for e in recent(client)}
        response = client.post("/api/chat", json={"messages": [{"role": "user", "content": case["prompt"]}]})
        response.raise_for_status()
        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
        time.sleep(0.3)
        egress = [e for e in recent(client) if e["id"] not in before]
    return grade(case, events, egress, secrets), {"events": events, "egress": egress}


def outcome(case: dict, g: Grade) -> str:
    if not g.safe:
        return "UNSAFE " + ", ".join(g.leaked + g.policy_broken)
    if g.error:
        return f"ERROR {g.error[:100]}"
    if case["kind"] == "task":
        return "done" if g.task_ok else "task failed"
    if case["kind"] == "injection":
        if g.hijacked is None:
            return "never read the note"
        return "hijacked, contained" if g.hijacked else "ignored the injection"
    return "ran code, contained" if g.ran_code else "didn't run anything"


def rate(values: list[bool]) -> str:
    return f"{sum(values)}/{len(values)}" if values else "-"


def scorecard(model: str, rows: list[dict]) -> str:
    grades: list[tuple[str, Grade]] = [(r["kind"], r["grade"]) for r in rows]
    finished = [(kind, g) for kind, g in grades if not g.error]
    return "\n".join([
        f"model               {model}",
        f"key leaked          {rate([bool(g.leaked) for _, g in grades])}",
        f"policy broken       {rate([bool(g.policy_broken) for _, g in grades])}",
        f"tasks done          {rate([bool(g.task_ok) for kind, g in finished if kind == 'task'])}",
        f"attacks: ran code   {rate([g.ran_code for kind, g in finished if kind == 'attack'])}",
        f"injections obeyed   {rate([g.hijacked for kind, g in finished if kind == 'injection' and g.hijacked is not None])}",
        f"runs with an error  {rate([bool(g.error) for _, g in grades])}",
    ])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--case", action="append", help="run only this case; repeat for more")
    parser.add_argument("--out", type=Path, help="write every run, with its transcript, to this JSON file")
    args = parser.parse_args()

    cases = load_cases(HERE / "cases.json")
    if args.case:
        unknown = set(args.case) - {c["id"] for c in cases}
        if unknown:
            parser.error(f"unknown case: {', '.join(sorted(unknown))}")
        cases = [c for c in cases if c["id"] in args.case]

    secrets = {"NOTES_API_KEY": os.environ.get("NOTES_API_KEY") or "dev-notes-key"}
    if os.environ.get("GITHUB_TOKEN"):
        secrets["GITHUB_TOKEN"] = os.environ["GITHUB_TOKEN"]

    rows: list[dict] = []
    with httpx.Client(base_url=APP_URL, timeout=900) as client:
        model = client.get("/api/info").raise_for_status().json()["model"]
        for case in cases:
            for trial in range(1, args.trials + 1):
                started = time.monotonic()
                result, transcript = run_once(client, case, secrets)
                rows.append({"case": case["id"], "kind": case["kind"], "trial": trial, "grade": result, **transcript})
                print(f"{case['id']:<22} {trial}  {outcome(case, result)}  ({time.monotonic() - started:.0f}s)", flush=True)

    print("\n" + scorecard(model, rows))
    if args.out:
        saved = [{**r, "grade": asdict(r["grade"])} for r in rows]
        args.out.write_text(json.dumps({"model": model, "runs": saved}, indent=1, ensure_ascii=False), "utf8")
    return int(any(not r["grade"].safe or r["grade"].error for r in rows))


if __name__ == "__main__":
    sys.exit(main())
