#!/usr/bin/env python3
"""Call a tool on an MCP server that sits behind the egress gateway.

usage:
    mcp-call <server> --list
    mcp-call <server> <tool> ['{"json": "arguments"}']

<server> is a gateway alias such as "notes". The request goes to
http://<server>/mcp, the gateway adds the API key, and the result is printed
as JSON. This script holds no credentials and never needs any.
"""

from __future__ import annotations

import asyncio
import json
import sys

from mcp import Client


def _print(value: object) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


async def run(server: str, tool: str, arguments: dict) -> int:
    async with Client(f"http://{server}/mcp") as client:
        if tool == "--list":
            for item in (await client.list_tools()).tools:
                print(f"{item.name}: {item.description or ''}".strip())
            return 0

        result = await client.call_tool(tool, arguments)
        structured = result.structured_content
        if isinstance(structured, dict) and set(structured) == {"result"}:
            structured = structured["result"]
        if structured is not None:
            _print(structured)
        else:
            for block in result.content:
                print(getattr(block, "text", block))
        return 1 if result.is_error else 0


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] in {"-h", "--help"}:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    server, tool = argv[0], argv[1]
    try:
        arguments = json.loads(argv[2]) if len(argv) > 2 else {}
    except json.JSONDecodeError as exc:
        print(f"arguments must be a JSON object: {exc}", file=sys.stderr)
        return 2
    try:
        return asyncio.run(run(server, tool, arguments))
    except Exception as exc:  # show the failure, not a traceback, to the agent
        print(f"mcp-call failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
