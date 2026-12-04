# The image agent-written code runs in.
#
# It contains tools, not secrets: python3, curl and the mcp-call helper. The
# container runs on an internal Docker network whose only other member is the
# gateway, so every request it makes goes through the gateway.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir mcp==2.3.0

COPY mcp_call.py /usr/local/bin/mcp-call
RUN chmod 755 /usr/local/bin/mcp-call \
    && useradd --create-home --uid 10001 agent

USER agent
WORKDIR /work
ENV HOME=/work PYTHONDONTWRITEBYTECODE=1

# Code is run with `docker exec`; the container only needs to stay alive.
CMD ["sleep", "infinity"]
