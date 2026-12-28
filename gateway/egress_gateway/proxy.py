"""Forward sandbox requests to allowlisted upstreams.

The sandbox reaches the gateway under upstream aliases (``http://github/...``),
so the ``Host`` header decides where a request goes. For every request the
gateway:

1. rejects hosts that are not on the allowlist and methods the upstream does
   not allow,
2. drops connection headers and any credential the sandbox tried to send,
3. adds the upstream's real credential from the gateway's own environment,
4. forwards to the configured base URL without following redirects, so a
   credential can never be replayed to a host chosen by the upstream,
5. records an event with the credential masked.
"""

from __future__ import annotations

import asyncio
import os
import re
import time
import uuid
from typing import Iterable, Mapping
from urllib.parse import unquote

from aiohttp import ClientError, ClientSession, ClientTimeout, DummyCookieJar, web
from multidict import CIMultiDict
from yarl import URL

from .config import Upstream
from .events import Event, EventSink, mask_secret

# The sandbox has no real credentials, but it can still try to send a guessed
# or stolen one. None of these leave the gateway as sent.
CREDENTIAL_HEADERS = frozenset({"authorization", "proxy-authorization", "cookie", "x-api-key"})

# Some frameworks let these replace the request method, which would turn an
# allowed GET into a DELETE after the allowlist check.
METHOD_OVERRIDE_HEADERS = frozenset({"x-http-method", "x-http-method-override", "x-method-override"})

# Headers that describe the connection to the gateway, not the request itself.
HOP_BY_HOP = frozenset(
    {
        "connection",
        "keep-alive",
        "proxy-connection",
        "te",
        "trailer",
        "transfer-encoding",
        "upgrade",
        "host",
        "content-length",
    }
)

# aiohttp has already decoded the response body, and upstream cookies have no
# business inside the sandbox.
RESPONSE_SKIP = HOP_BY_HOP | {"content-encoding", "set-cookie"}

MAX_BODY_BYTES = 1024 * 1024
MAX_RESPONSE_BYTES = 5 * 1024 * 1024

UPSTREAMS = web.AppKey("upstreams", dict)
SINK = web.AppKey("sink", object)
ENV = web.AppKey("env", dict)
SESSION = web.AppKey("session", ClientSession)


def sensitive_names(upstream: Upstream | None) -> frozenset[str]:
    if upstream is not None and upstream.credential is not None:
        return CREDENTIAL_HEADERS | {upstream.credential.header.lower()}
    return CREDENTIAL_HEADERS


def describe_headers(headers: Mapping[str, str], sensitive: Iterable[str]) -> dict[str, str]:
    """Headers as shown in events, with credential values masked."""
    hidden = {name.lower() for name in sensitive}
    return {
        name: mask_secret(value) if name.lower() in hidden else value
        for name, value in headers.items()
    }


def build_upstream_headers(
    incoming: Mapping[str, str], upstream: Upstream, env: Mapping[str, str]
) -> tuple[CIMultiDict[str], list[str], str | None]:
    """Return the headers to forward, the names that were stripped, and the
    name of the injected credential header (None if nothing was injected)."""
    blocked = sensitive_names(upstream)
    headers: CIMultiDict[str] = CIMultiDict()
    stripped: list[str] = []
    for name, value in incoming.items():
        lowered = name.lower()
        if lowered in HOP_BY_HOP:
            continue
        if lowered in blocked or lowered in METHOD_OVERRIDE_HEADERS:
            stripped.append(name)
            continue
        headers.add(name, value)

    for name, value in upstream.extra_headers.items():
        headers[name] = value

    injected = None
    if upstream.credential is not None:
        value = upstream.credential.value(env)
        if value:
            headers[upstream.credential.header] = value
            injected = upstream.credential.header
    return headers, stripped, injected


def _has_parent_segment(path: str) -> bool:
    """True if a server could read ``..`` in the path, however it is encoded."""
    while (decoded := unquote(path)) != path:
        path = decoded
    # Some servers treat "\\" as a separator and drop ";params" from a segment.
    return any(segment.split(";", 1)[0] == ".." for segment in re.split(r"[/\\]", path))


def build_upstream_url(upstream: Upstream, path_qs: str) -> URL | None:
    """The URL to request, or None if it falls outside the configured base URL."""
    base = URL(upstream.base_url)
    try:
        url = URL(upstream.base_url + path_qs)  # also resolves "." and ".." segments
        if url.origin() != base.origin():
            return None
    except ValueError:
        return None
    prefix = base.raw_path.rstrip("/")
    if prefix:
        inside = url.raw_path == prefix or url.raw_path.startswith(prefix + "/")
        if not inside or _has_parent_segment(url.raw_path):
            return None
    return url


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


async def _publish(request: web.Request, event: Event) -> None:
    sink: EventSink = request.app[SINK]
    await sink.publish(event)


async def _reject(
    request: web.Request,
    event: Event,
    started: float,
    status: int,
    reason: str,
    outcome: str = "blocked",
) -> web.Response:
    event.update(outcome=outcome, status=status, reason=reason, duration_ms=_elapsed_ms(started))
    await _publish(request, event)
    return web.json_response({"error": reason, "blocked_by": "egress-gateway"}, status=status)


async def handle(request: web.Request) -> web.StreamResponse:
    started = time.perf_counter()
    alias = (request.host or "").split(":", 1)[0].lower()
    upstream: Upstream | None = request.app[UPSTREAMS].get(alias)
    sensitive = sensitive_names(upstream)

    event: Event = {
        "id": uuid.uuid4().hex[:12],
        "time": time.time(),
        "method": request.method,
        "host": alias,
        "path": request.path_qs,
        "received_headers": describe_headers(request.headers, sensitive),
    }

    if upstream is None:
        return await _reject(request, event, started, 403, f"host '{alias}' is not on the allowlist")
    if not upstream.allows(request.method):
        return await _reject(
            request, event, started, 405, f"{request.method} is not allowed for '{alias}'"
        )

    # Request this exact URL object, so what was checked is what is sent.
    url = build_upstream_url(upstream, request.path_qs)
    if url is None:
        return await _reject(
            request, event, started, 403, f"path is outside the configured base URL for '{alias}'"
        )

    try:
        body = await request.read()
    except web.HTTPRequestEntityTooLarge:
        return await _reject(request, event, started, 413, "request body is larger than 1 MiB")

    headers, stripped, injected = build_upstream_headers(request.headers, upstream, request.app[ENV])
    event.update(
        upstream_url=str(url),
        stripped_headers=stripped,
        injected_header=injected,
        forwarded_headers=describe_headers(headers, sensitive),
    )

    session: ClientSession = request.app[SESSION]
    try:
        async with session.request(
            request.method, url, headers=headers, data=body or None, allow_redirects=False
        ) as resp:
            chunks: list[bytes] = []
            size = 0
            async for chunk in resp.content.iter_chunked(64 * 1024):
                size += len(chunk)
                if size > MAX_RESPONSE_BYTES:
                    return await _reject(
                        request, event, started, 502, "upstream response is larger than 5 MiB", "error"
                    )
                chunks.append(chunk)
            status = resp.status
            response_headers: CIMultiDict[str] = CIMultiDict(
                (name, value) for name, value in resp.headers.items() if name.lower() not in RESPONSE_SKIP
            )
    except (ClientError, asyncio.TimeoutError) as exc:
        return await _reject(
            request, event, started, 502, f"upstream unreachable ({exc.__class__.__name__})", "error"
        )

    event.update(outcome="forwarded", status=status, duration_ms=_elapsed_ms(started))
    await _publish(request, event)
    return web.Response(status=status, body=b"".join(chunks), headers=response_headers)


def create_app(
    upstreams: dict[str, Upstream],
    sink: EventSink,
    env: Mapping[str, str] | None = None,
    upstream_timeout: float = 20.0,
) -> web.Application:
    app = web.Application(client_max_size=MAX_BODY_BYTES)
    app[UPSTREAMS] = upstreams
    app[SINK] = sink
    app[ENV] = dict(os.environ if env is None else env)

    async def client_session(app: web.Application):
        # The session is shared by all requests. The default jar would store an
        # upstream's Set-Cookie and attach it to later ones.
        app[SESSION] = ClientSession(
            timeout=ClientTimeout(total=upstream_timeout), cookie_jar=DummyCookieJar()
        )
        yield
        await app[SESSION].close()
        await sink.close()

    app.cleanup_ctx.append(client_session)
    app.router.add_route("*", "/{tail:.*}", handle)
    return app
