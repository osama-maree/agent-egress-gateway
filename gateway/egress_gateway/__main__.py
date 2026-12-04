import logging
import os

from aiohttp import web

from .config import load_upstreams
from .events import FanoutSink, HttpSink, StdoutSink
from .proxy import create_app

log = logging.getLogger("egress_gateway")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    upstreams = load_upstreams(os.environ.get("UPSTREAMS_FILE", "upstreams.json"))

    for upstream in upstreams.values():
        if upstream.credential is None:
            auth = "no credential"
        elif os.environ.get(upstream.credential.secret_env):
            auth = f"{upstream.credential.header} from ${upstream.credential.secret_env}"
        else:
            auth = f"${upstream.credential.secret_env} is not set, forwarding without credential"
        methods = ",".join(sorted(upstream.methods))
        log.info("%s -> %s [%s] %s", upstream.alias, upstream.base_url, methods, auth)

    sinks = [StdoutSink()]
    events_url = os.environ.get("EVENTS_URL")
    if events_url:
        sinks.append(HttpSink(events_url, os.environ.get("EVENTS_TOKEN", "")))

    app = create_app(upstreams, FanoutSink(*sinks))
    web.run_app(app, host="0.0.0.0", port=int(os.environ.get("PORT", "80")), access_log=None, print=None)


if __name__ == "__main__":
    main()
